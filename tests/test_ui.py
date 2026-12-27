"""Lädt jede Seite mit der Demo und prüft, dass QML keine Fehler meldet."""

import json
import os
import time

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_QUICK_BACKEND"] = "software"
qt = pytest.importorskip("desktopmanager.qt")

from desktopmanager import tray as tray_module

QtCore, QtGui, QtQml, QtWidgets = qt.QtCore, qt.QtGui, qt.QtQml, qt.QtWidgets
MOUSE, KEYBOARD = "rapoo-vt0-pro-4k-b", "logitech-g915"
APEX = "steelseries-apex-pro"
OFFICE, HEADSET, RAZER = "logitech-b034", "logitech-0ab5", "razer-basilisk-v3-pro"
PAGES = [("Studio", ""), ("Templates", ""), ("Screen", APEX), ("KeyLight", APEX), ("Overview", ""), ("Settings", ""), ("About", ""), ("Updates", ""), ("Service", ""), ("MousePower", MOUSE), ("MouseButtons", MOUSE),
         ("MouseSensor", MOUSE), ("MousePresets", MOUSE), ("KeyLight", KEYBOARD), ("KeyMacros", KEYBOARD),
         ("KeyGame", KEYBOARD), ("Profiles", KEYBOARD), ("KeyLink", KEYBOARD),
         ("Controls", OFFICE), ("KeyLink", OFFICE), ("Controls", HEADSET), ("Tone", HEADSET), ("KeyLight", HEADSET), ("KeyLink", HEADSET),
         ("Controls", RAZER), ("KeyLight", RAZER), ("KeyLink", RAZER),
         ("Controls", "audio-beyerdynamic-mmx-150-wireless"), ("KeyLink", "audio-beyerdynamic-mmx-150-wireless"), ("Controls", "saiggi-tm-025"), ("KeyLink", "saiggi-tm-025"), ("Controls", "steelseries-aerox-3-wireless"),
         # direkter Wechsel zwischen den Geräten
         ("MouseButtons", MOUSE), ("KeyLight", KEYBOARD), ("MousePower", MOUSE),
         ("KeyLight", RAZER), ("KeyLight", KEYBOARD), ("Controls", HEADSET), ("Controls", RAZER)]


@pytest.fixture(scope="module")
def ui(oberflaeche):
    application, backend, window, messages = oberflaeche.application, oberflaeche.backend, oberflaeche.window, oberflaeche.messages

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

    spin(lambda: sum(d["configurable"] for d in backend.devices) == 19 and len(backend.devices) == 20)
    return backend, open_page, spin, messages


def items(item):
    yield item
    for child in item.childItems():
        yield from items(child)


def device(backend, device_id):
    return next(d for d in backend.devices if d["id"] == device_id)


@pytest.mark.parametrize("theme", ["tafkardarso", "n8", "daylight"])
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


def test_regler_wirken_beim_ziehen(ui, monkeypatch):
    """Während der Bewegung geht immer nur ein Wert auf einmal hinaus, am Ende gilt der letzte."""
    backend, _, spin, _ = ui
    spin(lambda: not backend._pending)
    sent, submit = [], backend.manager.submit
    monkeypatch.setattr(backend.manager, "submit", lambda *a, live=False: (sent.append((a[2], live)), submit(*a, live=live)))
    backend._sent.clear()
    for value in range(10, 40):
        backend.set(MOUSE, "sleep", str(value), True)
    assert device(backend, MOUSE)["settings"]["sleep"] == 39 and sent == [(10, True)]
    spin(lambda: not backend._waiting and not backend._pending)
    assert sent == [(10, True), (39, True)]
    backend.set(MOUSE, "sleep", "40", False)
    spin(lambda: not backend._pending)
    assert sent[-1] == (40, False) and device(backend, MOUSE)["settings"]["sleep"] == 40


def test_schieber_meldet_schon_beim_ziehen(ui):
    from PyQt6 import QtCore, QtTest

    backend, open_page, spin, _ = ui
    device_id = "audio-beyerdynamic-mmx-150-wireless"
    open_page("Controls", device_id)
    window = next(w for w in QtGui.QGuiApplication.topLevelWindows() if w.property("deviceId") == device_id)
    end = time.monotonic() + 0.4
    spin(lambda: time.monotonic() > end)
    slide = next(i for i in items(window.contentItem()) if i.property("label") == "Lautstärke" and i.property("dragging") is not None and i.isVisible())

    def at(part):
        return slide.mapToScene(QtCore.QPointF(10 + part * (slide.width() - 20), slide.height() - 12)).toPoint()

    QtTest.QTest.mousePress(window, QtCore.Qt.MouseButton.LeftButton, QtCore.Qt.KeyboardModifier.NoModifier, at(0.2))
    for step in range(21, 81):
        QtTest.QTest.mouseMove(window, at(step / 100))
    volume = lambda: backend.manager.audio.headsets[0].sink["volume"]["front-left"]["value_percent"]
    spin(lambda: volume() == "80%")
    assert slide.property("dragging")
    QtTest.QTest.mouseMove(window, at(0.3))
    QtTest.QTest.mouseRelease(window, QtCore.Qt.MouseButton.LeftButton, QtCore.Qt.KeyboardModifier.NoModifier, at(0.3))
    spin(lambda: volume() == "30%" and not backend._pending)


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
    silent = {APEX, "pad-046d-c24f", "pad-044f-0402"}  # am Kabel und ohne Akku
    assert set(tray.icons) == {d["id"] for d in backend.devices if d["id"] not in silent and not d["id"].startswith("notebook-")} and len(tray.icons) == 13
    assert "73 %" in tray.icons[MOUSE].toolTip()
    backend.setApp("tray", '{"per_device": false}')
    assert set(tray.icons) == {"app"}
    backend.setApp("tray", '{"per_device": true}')
    texts = [a.text() for a in tray.menus[MOUSE].actions()]
    assert any("73 %" in t for t in texts) and "Beenden" in texts


def test_symbole_in_den_einstellungen_ordnen(ui):
    backend, _, _, _ = ui

    def shown():
        return [(d["id"], d["on"]) for d in json.loads(backend.iconsJson)]

    before = [name for name, _ in shown()]
    backend.moveIcon(before[3], 0)
    backend.showIcon(before[0], False)
    assert shown()[:2] == [(before[3], True), (before[0], False)] and len(shown()) == len(before)
    backend.showIcon(before[0], True)
    backend.moveIcon(before[3], 3)
    assert shown() == [(name, True) for name in before]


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
    updates.reinstallFirmware(row["fwupd"])
    assert not state()["flashing"]  # nie ohne geöffnetes Service-Menü
    updates.openService()
    updates.installFirmware(row["fwupd"])
    updates.closeService()  # die Seite zu verlassen, bricht nichts ab
    assert state()["flashing"] == row["fwupd"]
    spin(lambda: not any(d["vendor"] == "logitech" and not d["id"].startswith("pad-") for d in backend.devices))  # niemand funkt dazwischen
    spin(lambda: not state()["flashing"] and not state()["searching"], 12)
    assert not state()["result"]["failed"] and not any(r["state"] == "update" for r in state()["rows"])
    spin(lambda: device(backend, OFFICE)["configurable"])


def window_of():
    return next(w for w in QtGui.QGuiApplication.topLevelWindows() if w.property("deviceId") is not None)


def find(name, value):
    return next(i for i in items(window_of().contentItem()) if i.property(name) == value)


def test_getipptes_uebersteht_neue_geraetedaten(ui):
    backend, open_page, _, _ = ui
    open_page("KeyMacros", KEYBOARD)
    find("title", "G-Tasten").setProperty("chosen", 3)
    field = find("placeholderText", "zum Beispiel firefox --private-window")
    field.setProperty("text", "halb getippt")
    devices = json.loads(json.dumps(backend._real))
    next(d for d in devices if d["id"] == MOUSE)["battery"]["percent"] -= 1
    backend._take(devices)
    open_page("KeyMacros", KEYBOARD)
    assert field.property("text") == "halb getippt"


def test_tastaturbild_steht_bei_verborgenem_fenster(ui):
    backend, open_page, spin, _ = ui
    open_page("KeyLight", KEYBOARD)
    before = device(backend, KEYBOARD)["settings"]["lighting"]
    backend.set(KEYBOARD, "lighting", json.dumps({**before, "source": "app", "effect": "wave"}))
    art = next(i for i in items(window_of().contentItem()) if i.metaObject().className().startswith("KeyboardArt") and i.isVisible())
    spin(lambda: art.property("moving"))
    window_of().hide()
    spin(lambda: not art.property("moving"))
    window_of().show()
    spin(lambda: art.property("moving"))
    backend.set(KEYBOARD, "lighting", json.dumps(before))
    spin(lambda: not backend._pending)


def test_tray_zeigt_geraet_ohne_einstellungen(ui):
    backend, open_page, _, _ = ui
    open_page("Overview", "")
    display_only = next(d["id"] for d in backend.devices if not d["configurable"])
    window_of().setProperty("wantedDevice", display_only)
    assert find("title", "Übersicht").property("chosen") == display_only


def test_alte_vorlage_gilt_als_aktiv(ui):
    backend, open_page, spin, _ = ui
    spin(lambda: not backend._pending)
    backend.savePreset(MOUSE, "Alt")
    backend.app["presets"][MOUSE]["Alt"]["buttons"]["6"] = [8, 0, 6, 0]
    backend.presetsChanged.emit()
    open_page("MousePresets", MOUSE)
    card = next(i for i in items(window_of().contentItem()) if i.property("name") == "Alt" and i.property("liftBase") is not None)
    assert card.property("current")
    backend.deletePreset(MOUSE, "Alt")


def test_formen_ragen_nicht_aus_der_navigation(ui):
    """Der Software-Renderer schneidet Formen nicht zu, deshalb müssen sie außerhalb der Rollfläche unsichtbar sein."""
    _, open_page, _, _ = ui
    window = window_of()
    size = window.width(), window.height()
    window.resize(980, 640)
    open_page("Controls", "asus-rog-keris-wireless-aimpoint")
    open_page("Controls", "audio-beyerdynamic-mmx-150-wireless")  # gleich viele Seiten: gleiche Höhe, andere Lage
    nav = next(i for i in items(window.contentItem()) if i.metaObject().className().startswith("DeviceNav"))
    view = next(i for i in items(nav) if i.property("contentY") is not None)
    shapes = [i for i in items(view) if i.metaObject().className() == "QQuickShape"]
    outside = [i for i in shapes if i.mapToItem(view, QtCore.QPointF(0, 0)).y() > view.height()]
    inside = [i for i in shapes if 0 <= i.mapToItem(view, QtCore.QPointF(0, 0)).y() < view.height() - 40]
    assert outside and all(i.opacity() == 0 for i in outside) and all(i.opacity() > 0 for i in inside)
    window.resize(*size)


def test_equalizer_folgt_beim_ziehen_und_speichert_kurven(ui):
    from PyQt6 import QtCore, QtTest

    backend, open_page, spin, _ = ui
    device_id = "audio-beyerdynamic-mmx-150-wireless"
    open_page("Tone", device_id)
    window = next(w for w in QtGui.QGuiApplication.topLevelWindows() if w.property("deviceId") == device_id)
    end = time.monotonic() + 0.4
    spin(lambda: time.monotonic() > end)
    curve = next(i for i in items(window.contentItem()) if i.objectName() == "curve")
    left, none = QtCore.Qt.MouseButton.LeftButton, QtCore.Qt.KeyboardModifier.NoModifier

    def at(value):
        margin, head, foot = curve.property("margin"), curve.property("head"), curve.property("foot")
        x = margin + (curve.width() - margin) * 0.25  # drittes von zehn Bändern
        return curve.mapToScene(QtCore.QPointF(x, foot - (value + 12) / 24 * (foot - head))).toPoint()

    shown = lambda: next(iter(backend.manager.audio.filters.values())).shown if backend.manager.audio.filters else None
    QtTest.QTest.mousePress(window, left, none, at(0))
    for step in range(1, 7):
        QtTest.QTest.mouseMove(window, at(step))
    spin(lambda: shown() and shown()[2] == 6)
    QtTest.QTest.mouseMove(window, at(-3))
    QtTest.QTest.mouseRelease(window, left, none, at(-3))
    spin(lambda: shown() == [0, 0, -3, 0, 0, 0, 0, 0, 0, 0] and not backend._pending)
    view = next(i for i in items(window.contentItem()) if i.isVisible() and i.property("title") == "Equalizer" and i.property("contentY") is not None)
    next(i for i in items(view) if i.property("placeholderText")).setProperty("text", "Test")
    QtCore.QMetaObject.invokeMethod(view, "store")
    assert backend.app["equalizer"]["curves"]["Test"][2] == [125, -3]
    next(i for i in items(view) if i.property("name") == "Mehr Bass" and i.property("points") is not None).apply.emit()
    spin(lambda: shown()[0] == 6 and not backend._pending)


def test_profil_im_geraet_bearbeiten(ui):
    """Name, Taste und Licht landen im Speicher der Tastatur, das Ziehen eines Reglers schreibt noch nichts."""
    backend, open_page, spin, messages = ui
    keyboard = lambda: device(backend, KEYBOARD)["settings"]
    window = next(w for w in QtGui.QGuiApplication.topLevelWindows() if w.property("deviceId") is not None)
    open_page("Profiles", KEYBOARD)
    spin(lambda: "profiles" in keyboard() and "profile" not in keyboard())
    page = next(i for i in items(window.contentItem()) if i.property("title") == "Profile" and i.property("contentY") is not None)
    messages.clear()

    def call(name, *args):
        QtCore.QMetaObject.invokeMethod(page, name, *(QtCore.Q_ARG("QVariant", a) for a in args))
        spin(lambda: "profile" not in keyboard())

    call("choose", 1)
    call("edit", {"name": "Arbeit", "keys": {"0": {"type": "media", "usage": 0xCD}}})
    assert keyboard()["profiles"][1]["name"] == "Arbeit" and keyboard()["profiles"][1]["keys"][0] == {"type": "media", "usage": 0xCD}
    call("paint", {"effect": "static", "color": "#ff0000"})
    assert keyboard()["profiles"][1]["lights"][0]["effect"] == "static"
    call("job", {"do": "clear"})
    assert keyboard()["profiles"][1]["state"] == "empty" and not page.property("readable")
    assert [m for m in messages if "qml" in m.lower()] == []
