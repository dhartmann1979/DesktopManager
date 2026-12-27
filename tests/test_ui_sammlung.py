"""Firmware-Sammlung, Lichtvorlagen und Schreibtisch in der echten Oberfläche. Jede QML-Meldung gilt als Fehler."""

import importlib
import json
import os
import time
from types import SimpleNamespace

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_QUICK_BACKEND"] = "software"
qt = pytest.importorskip("desktopmanager.qt")
from desktopmanager.core import depot as core
from desktopmanager.core import studio as light

QtCore = qt.QtCore
QTest = importlib.import_module(qt.BINDING + ".QtTest").QTest
LEFT, PLAIN = QtCore.Qt.MouseButton.LeftButton, QtCore.Qt.KeyboardModifier.NoModifier
RAZER, KEYBOARD = "razer-basilisk-v3-pro", "logitech-g915"


def walk(item):
    yield item
    for child in item.childItems():
        yield from walk(child)


@pytest.fixture
def ui(oberflaeche, tmp_path):
    window, application, backend = oberflaeche.window, oberflaeche.application, oberflaeche.backend

    def spin(check, seconds=15):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            application.processEvents()
            if found := check():
                return found
            time.sleep(0.005)
        raise AssertionError("Zeit abgelaufen")

    def open_page(name, device=""):
        QtCore.QMetaObject.invokeMethod(window, "open", QtCore.Q_ARG("QVariant", name), QtCore.Q_ARG("QVariant", device))
        for _ in range(20):
            application.processEvents()

    def find(kind, **wanted):
        return [i for i in walk(window.contentItem()) if i.metaObject().className().startswith(kind) and i.isVisible() and all(i.property(k) == v for k, v in wanted.items())]

    def press(text):
        spin(lambda: find("Pill", text=text))[0].clicked.emit()

    backend.depot.store.folder = tmp_path / "firmware"
    spin(lambda: {RAZER, KEYBOARD} <= {d["id"] for d in backend.devices if d["configurable"]})
    oberflaeche.messages.clear()
    yield SimpleNamespace(window=window, backend=backend, spin=spin, open=open_page, find=find, press=press, messages=oberflaeche.messages)
    assert [m for m in oberflaeche.messages if ".qml" in m] == []


def device(ui, name):
    return next(d for d in ui.backend.devices if d["id"] == name)


def test_sammlung_laden_und_loeschen(ui, monkeypatch):
    ui.open("Service")
    ui.backend.updates.openService()
    depot = ui.backend.depot
    rows = json.loads(depot.json)["rows"]
    mine = [r for r in rows if r["device"]]
    assert any(r["vendor"] == "razer" and "Basilisk V3 Pro" in r["name"] for r in mine)
    entry = depot.entries[next(r["id"] for r in mine if r["vendor"] == "razer")]

    def fetch(self, wanted, say=lambda done, total: None):
        path = self.path(wanted)
        path.parent.mkdir(parents=True, exist_ok=True)
        say(5, 10)
        path.write_bytes(b"MZ")
        return path

    monkeypatch.setattr(core.Depot, "fetch", fetch)
    depot.load(entry.id)
    ui.spin(lambda: not depot.waiting)
    row = next(r for r in json.loads(depot.json)["rows"] if r["id"] == entry.id)
    assert row["stored"] and not row["usable"] and row["contents"].startswith("Das ist kein Updater")
    ui.press("Geladen (1)")
    ui.spin(lambda: len(ui.find("DepotRow")) == 1)
    depot.remove(entry.id)
    assert not depot.store.has(entry)
    ui.spin(lambda: not ui.find("DepotRow"))
    ui.press("Logitech")
    ui.spin(lambda: len(ui.find("DepotRow")) == 8)
    ui.open("Overview")
    ui.spin(lambda: not ui.backend.updates.service)  # wer die Seite verlässt, schließt das Menü


def test_fehler_beim_laden_werden_gemeldet(ui, monkeypatch):
    depot, told = ui.backend.depot, []
    ui.backend.updates.toast.connect(lambda text, failed: told.append((text, failed)))

    def fetch(self, wanted, say=None):
        raise core.FirmwareError("kein Netz")

    monkeypatch.setattr(core.Depot, "fetch", fetch)
    depot.loadAll(json.dumps(list(depot.entries)[:3]))
    ui.spin(lambda: not depot.waiting and told)
    assert told[-1] == ("3 von 3 Dateien ließen sich nicht laden. kein Netz", True)


def test_datei_ueber_fwupd_einspielen(ui, monkeypatch):
    depot, updates, calls = ui.backend.depot, ui.backend.updates, []
    entry = next(e for e in core.catalog() if e.way == "fwupd" and e.vendor == "steelseries")
    known = {"id": "b" * 40, "vendor": "steelseries", "name": "Maus", "version": "1.0", "pids": [], "guids": list(entry.guids), "updatable": True, "update": "", "minutes": 1, "problem": ""}
    monkeypatch.setattr(updates.fwupd, "install_file", lambda *args: calls.append(args), raising=False)
    ui.spin(lambda: not updates.searching)
    before, updates.known = updates.known, [known]
    try:
        path = depot.store.path(entry)
        path.parent.mkdir(parents=True)
        path.write_bytes(b"cab")
        row = next(r for r in json.loads(depot.json)["rows"] if r["id"] == entry.id)
        assert row["usable"] and row["device"] == "Maus"
        depot.use(entry.id)
        assert not updates.flashing  # erst das Service-Menü
        updates.openService()
        depot.use(entry.id)
        ui.spin(lambda: not updates.flashing and calls)
        assert calls == [("b" * 40, str(path))]
        assert updates.result["text"] == f"Maus hat jetzt Version {entry.version}"
    finally:
        updates.known = before
        updates.closeService()
    ui.spin(lambda: not updates.searching)


def test_lichtvorlage_waehlen_speichern_uebertragen(ui):
    ui.open("KeyLight", RAZER)
    tiles = ui.spin(lambda: ui.find("LooksCard"))
    looks = json.loads(ui.backend.looks(RAZER))
    assert len(looks) >= 45 and tiles
    fire = next(look for look in looks if look["name"] == "Feuer und Eis")
    ui.press("Zweifarbig")
    point = ui.spin(lambda: [i for i in walk(ui.window.contentItem()) if i.isVisible() and i.property("text") == "Feuer und Eis"])[0]
    page = ui.find("LooksCard")[0].parentItem()
    while not page.metaObject().className().startswith("KeyLight"):
        page = page.parentItem()
    page.setProperty("contentY", point.mapToItem(page, QtCore.QPointF(0, 0)).y() + page.property("contentY") - 300)
    ui.spin(lambda: 0 < point.mapToScene(QtCore.QPointF(5, 5)).y() < ui.window.height())
    QTest.mouseClick(ui.window, LEFT, PLAIN, point.mapToScene(QtCore.QPointF(point.width() / 2, 4)).toPoint())
    ui.spin(lambda: device(ui, RAZER)["settings"]["lighting"]["zones"] == fire["light"]["zones"])
    ui.backend.saveLook(RAZER, " Meins ")
    kept = json.loads(ui.backend.looks(RAZER))[0]
    assert kept["name"] == "Meins" and kept["own"] and kept["light"]["zones"] == fire["light"]["zones"]
    # Auf einer Tastatur ohne diese Zonen bleibt der Grundeffekt
    other = json.loads(ui.backend.looks(KEYBOARD))[0]
    assert other["light"]["zones"] == {} and other["light"]["color"] == fire["light"]["color"]
    ui.backend.deleteLook("Meins")
    assert not json.loads(ui.backend.looks(RAZER))[0]["own"]
    ui.backend.shareLight(RAZER)  # ohne zweites Gerät der Marke geschieht nichts


def test_schreibtisch(ui):
    studio = ui.backend.studio
    ui.open("Studio")
    page = next(i for i in walk(ui.window.contentItem()) if i.property("title") == "Lichtstudio" and i.isVisible())
    page.setProperty("tool", "move")
    stage = ui.spin(lambda: ui.find("StudioStage"))[0]
    studio.set(json.dumps({"places": {RAZER: [40, 10], KEYBOARD: [10, 20]}, "desk": {"width": 200, "depth": 90, "snap": 5}}))
    ui.spin(lambda: json.loads(studio.json)["places"][RAZER] == [40, 10])
    page.setProperty("contentY", 200)
    ui.spin(lambda: ui.find("StudioStage"))
    unit, cm = stage.property("unit"), light.CM

    def at(x, y):
        return stage.mapToScene(QtCore.QPointF(stage.property("shiftX") + x * unit, stage.property("shiftY") + y * unit)).toPoint()

    size = device(ui, RAZER)["caps"]["leds"]["size"]
    start = at(40 + size[0] / 2, 10 + size[1] / 2)
    QTest.mousePress(ui.window, LEFT, PLAIN, start)
    QTest.mouseMove(ui.window, start + QtCore.QPoint(40, 30))
    QTest.mouseMove(ui.window, start + QtCore.QPoint(60, 40))
    QTest.mouseRelease(ui.window, LEFT, PLAIN, start + QtCore.QPoint(60, 40))
    x, y = ui.spin(lambda: (p := json.loads(studio.json)["places"][RAZER]) != [40, 10] and p)
    assert round(x / cm / 5, 6) == round(x / cm / 5) and round(y / cm / 5, 6) == round(y / cm / 5)
    assert stage.property("picked") == RAZER
    ui.press("15° rechts")
    ui.spin(lambda: json.loads(studio.json)["turns"].get(RAZER) == 15)
    QTest.keyClick(ui.window, QtCore.Qt.Key.Key_R)
    ui.spin(lambda: json.loads(studio.json)["turns"].get(RAZER) == 30)
    # Weit über den Rand hinaus: Das Gerät bleibt auf dem Tisch
    x, y = json.loads(studio.json)["places"][RAZER]
    start = at(x + size[0] / 2, y + size[1] / 2)
    QTest.mousePress(ui.window, LEFT, PLAIN, start)
    QTest.mouseMove(ui.window, start + QtCore.QPoint(50, 50))
    QTest.mouseMove(ui.window, QtCore.QPoint(ui.window.width() - 2, ui.window.height() - 2))
    QTest.mouseRelease(ui.window, LEFT, PLAIN, QtCore.QPoint(ui.window.width() - 2, ui.window.height() - 2))
    ui.spin(lambda: json.loads(studio.json)["places"][RAZER] != [x, y])
    x, y = json.loads(studio.json)["places"][RAZER]
    assert x + size[0] / 2 < 200 * cm and y + size[1] / 2 < 90 * cm
    ui.press("Gerade")
    ui.spin(lambda: RAZER not in json.loads(studio.json)["turns"] or json.loads(studio.json)["turns"][RAZER] == 0)
    ui.press("Anordnung zurücksetzen")
    ui.spin(lambda: json.loads(studio.json)["places"][RAZER][0] != x)
