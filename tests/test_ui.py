"""Lädt jede Seite mit der Demo und prüft, dass QML keine Fehler meldet."""

import json
import os
import time

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_QUICK_BACKEND"] = "software"
qt = pytest.importorskip("desktopmanager.qt")

from desktopmanager import app as app_module
from desktopmanager import tray as tray_module
from desktopmanager.backend import Backend
from desktopmanager.core.demo import DemoFwupd, DemoSource
from desktopmanager.displays import Displays
from desktopmanager.studio import StudioBridge
from desktopmanager.updates import Updates

QtCore, QtGui, QtQml, QtWidgets = qt.QtCore, qt.QtGui, qt.QtQml, qt.QtWidgets
MOUSE, KEYBOARD = "rapoo-vt0-pro-4k-b", "logitech-g915"
APEX = "steelseries-apex-pro"
OFFICE, HEADSET, RAZER = "logitech-b034", "logitech-0ab5", "razer-basilisk-v3-pro"
PAGES = [("Studio", ""), ("Screen", APEX), ("KeyLight", APEX), ("Overview", ""), ("Settings", ""), ("About", ""), ("Updates", ""), ("MousePower", MOUSE), ("MouseButtons", MOUSE),
         ("MouseSensor", MOUSE), ("MousePresets", MOUSE), ("KeyLight", KEYBOARD), ("KeyMacros", KEYBOARD),
         ("KeyGame", KEYBOARD), ("KeyLink", KEYBOARD),
         ("Controls", OFFICE), ("KeyLink", OFFICE), ("Controls", HEADSET), ("KeyLight", HEADSET), ("KeyLink", HEADSET),
         ("Controls", RAZER), ("KeyLight", RAZER), ("KeyLink", RAZER),
         ("Controls", "audio-beyerdynamic-mmx-150-wireless"), ("KeyLink", "audio-beyerdynamic-mmx-150-wireless"), ("Controls", "saiggi-tm-025"), ("KeyLink", "saiggi-tm-025"), ("Controls", "steelseries-aerox-3-wireless"),
         # direkter Wechsel zwischen den Geräten
         ("MouseButtons", MOUSE), ("KeyLight", KEYBOARD), ("MousePower", MOUSE),
         ("KeyLight", RAZER), ("KeyLight", KEYBOARD), ("Controls", HEADSET), ("Controls", RAZER)]


@pytest.fixture(scope="module")
def ui():
    application = QtWidgets.QApplication.instance() or QtWidgets.QApplication(["test"])
    messages = []
    QtCore.qInstallMessageHandler(lambda kind, context, text: messages.append(text))
    backend = Backend(app_module._manager(True), demo=True)
    engine = QtQml.QQmlApplicationEngine()
    engine.rootContext().setContextProperty("backend", backend)
    updates = Updates(backend, fwupd=DemoFwupd(), app=DemoSource)
    engine.rootContext().setContextProperty("updates", updates)
    backend.updates = updates
    backend.studio, backend.displays = StudioBridge(backend), Displays(backend)
    engine.rootContext().setContextProperty("studio", backend.studio)
    engine.rootContext().setContextProperty("displays", backend.displays)
    engine.load(QtCore.QUrl.fromLocalFile(str(app_module.PACKAGE / "qml/Main.qml")))
    assert engine.rootObjects(), messages
    window = engine.rootObjects()[0]
    window.show()
    backend.manager.start()

    def spin(check, seconds=8):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            application.processEvents()
            if check():
                return
            time.sleep(0.01)
        raise AssertionError("Zeit abgelaufen")

    def open_page(page, device_id):
        QtCore.QMetaObject.invokeMethod(window, "open", QtCore.Q_ARG("QVariant", page), QtCore.Q_ARG("QVariant", device_id))
        end = time.monotonic() + 0.15
        spin(lambda: time.monotonic() > end)

    spin(lambda: sum(d["configurable"] for d in backend.devices) == 10 and len(backend.devices) == 11)
    yield backend, open_page, spin, messages
    backend.manager.changed = lambda devices: None
    backend.manager.message = lambda *_: None
    backend.manager.stop()
    QtCore.qInstallMessageHandler(None)


def device(backend, device_id):
    return next(d for d in backend.devices if d["id"] == device_id)


@pytest.mark.parametrize("theme", ["n8", "daylight"])
def test_alle_seiten_ohne_fehler(ui, theme):
    backend, open_page, _, messages = ui
    backend.setApp("theme", json.dumps(theme))
    messages.clear()
    for page, device_id in PAGES:
        open_page(page, device_id)
    problems = [m for m in messages if "qml" in m.lower() and "propagateSizeHints" not in m]
    assert problems == []


def test_gleiche_seite_anderes_geraet(ui):
    backend, open_page, _, _ = ui

    def items(item):
        yield item
        for child in item.childItems():
            yield from items(child)

    for device_id in ("saiggi-tm-025", "steelseries-aerox-3-wireless", "razer-basilisk-v3-pro"):
        open_page("Controls", device_id)
        window = next(w for w in QtGui.QGuiApplication.topLevelWindows() if w.property("deviceId") == device_id)
        page = next(i for i in items(window.contentItem()) if i.property("title") == "Funktionen")
        shown = page.property("stages")
        assert (shown.toVariant() if hasattr(shown, "toVariant") else shown) == device(backend, device_id)["settings"]["stages"]


def test_werte_erscheinen_sofort_und_bleiben(ui):
    backend, _, spin, _ = ui
    backend.set(MOUSE, "sleep", "33")
    assert device(backend, MOUSE)["settings"]["sleep"] == 33
    spin(lambda: not backend._pending)
    assert device(backend, MOUSE)["settings"]["sleep"] == 33


def test_abgelehnter_wert_springt_zurueck(ui):
    backend, _, spin, _ = ui
    toasts = []
    backend.toast.connect(lambda text, failed: toasts.append((text, failed)))
    before = device(backend, MOUSE)["settings"]["angle"]
    backend.set(MOUSE, "angle", "99")
    spin(lambda: toasts)
    assert toasts[0][1] and device(backend, MOUSE)["settings"]["angle"] == before


def test_vorlagen(ui):
    backend, _, spin, _ = ui
    spin(lambda: not backend._pending)
    backend.savePreset(MOUSE, " Test ")
    backend.set(MOUSE, "lift", "7")
    spin(lambda: not backend._pending)
    backend.applyPreset(MOUSE, "Test")
    spin(lambda: device(backend, MOUSE)["settings"]["lift"] == 1)
    backend.deletePreset(MOUSE, "Test")
    assert "Test" not in json.loads(backend.presetsJson)[MOUSE]


def test_tray(ui):
    backend, _, _, _ = ui
    tray = tray_module.Tray(backend, QtGui.QIcon())
    assert set(tray.icons) == {d["id"] for d in backend.devices if d["id"] != APEX} and len(tray.icons) == 10
    assert "73 %" in tray.icons[MOUSE].toolTip()
    backend.setApp("tray", '{"per_device": false}')
    assert set(tray.icons) == {"app"}
    backend.setApp("tray", '{"per_device": true}')
    texts = [a.text() for a in tray.menus[MOUSE].actions()]
    assert any("73 %" in t for t in texts) and "Beenden" in texts


def test_warnung_nur_einmal(ui):
    backend, _, _, _ = ui
    tray = tray_module.Tray(backend, QtGui.QIcon())
    shown = []
    for item in tray.icons.values():
        item.showMessage = lambda *args: shown.append(args[0])
    low = {**device(backend, MOUSE), "battery": {"percent": 12, "charging": False}}
    for _ in range(3):
        tray._warn(low)
    tray._warn({**low, "battery": {"percent": 40, "charging": True}})
    tray._warn(low)
    assert len(shown) == 2


def test_tastenkuerzel_codes(ui):
    backend = ui[0]
    assert backend.usageOf(30 + 8) == 0x04 and backend.usageOf(9999) == 0


def test_firmware_update(ui):
    backend, _, spin, _ = ui
    updates = backend.updates
    def state():
        return json.loads(updates.json)["firmware"]

    updates.checkFirmware(True)
    spin(lambda: not state()["searching"] and any(r["state"] == "update" for r in state()["rows"]))
    row = next(r for r in state()["rows"] if r["state"] == "update")
    assert row["receiver"] and row["usb"] == "046d:c548" and row["version"] == "MPR05.00_B0009"
    updates.installFirmware("f" * 40)
    assert not state()["flashing"]  # nur, was fwupd selbst gemeldet hat
    updates.installFirmware(row["fwupd"])
    assert state()["flashing"] == row["fwupd"]
    spin(lambda: not any(d["vendor"] == "logitech" for d in backend.devices))  # niemand funkt dazwischen
    spin(lambda: not state()["flashing"] and not state()["searching"], 12)
    assert not state()["result"]["failed"] and not any(r["state"] == "update" for r in state()["rows"])
    spin(lambda: device(backend, OFFICE)["configurable"])
