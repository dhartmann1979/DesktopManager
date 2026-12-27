"""Seite „Updates“: ein Razer-Empfänger im Bootloader wird gefunden, benannt und gerettet"""

import json
import os
import time

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_QUICK_BACKEND"] = "software"
qt = pytest.importorskip("desktopmanager.qt")
QtCore = qt.QtCore


def texts(item):
    if item.isVisible() and isinstance(item.property("text"), str):
        yield item.property("text")
    for child in item.childItems():
        yield from texts(child)


@pytest.fixture
def page(oberflaeche):
    window, application = oberflaeche.window, oberflaeche.application
    bridge = oberflaeche.backend.rescue

    def spin(check, seconds=15):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            application.processEvents()
            if found := check():
                return found
            time.sleep(0.01)
        raise AssertionError("Zeit abgelaufen: " + bridge.json)

    spin(lambda: any(d["vendor"] == "razer" for d in oberflaeche.backend.devices))
    QtCore.QMetaObject.invokeMethod(window, "open", QtCore.Q_ARG("QVariant", "Updates"), QtCore.Q_ARG("QVariant", ""))
    yield oberflaeche, bridge, spin, lambda: list(texts(window.contentItem()))
    bridge.demo(False)


def test_retten(page):
    ui, bridge, spin, shown = page
    ui.messages.clear()
    assert "Updater wählen" not in shown() and "Zum Service-Menü" in shown()
    bridge.demo(True)
    target = spin(lambda: next((t for t in json.loads(bridge.json)["targets"] if t["stuck"] and t["image"]), None))
    assert target["name"] == "Empfänger von Razer Basilisk V3 Pro" and target["kind"] == "dongle"
    spin(lambda: "Retten" in shown())
    assert ui.window.property("news") is True
    # Auch der laufende Empfänger der Demo steht zur Wahl, aber hinter dem hängenden
    assert [t["stuck"] for t in json.loads(bridge.json)["targets"]] == [True, False]

    assert "Neu schreiben" not in shown()  # laufende Geräte nur im Service-Menü
    running = next(t for t in json.loads(bridge.json)["targets"] if not t["stuck"])
    assert running["image"]
    bridge.write(running["key"])
    bridge.write("gibt es nicht")
    assert not ui.backend.updates.flashing
    bridge.write(target["key"])
    assert ui.backend.updates.flashing == "rescue" and not bridge.idle.is_set()
    bridge.write(target["key"])  # ein zweiter Klick ändert nichts
    spin(lambda: not ui.backend.updates.flashing)
    result = json.loads(bridge.json)["result"]
    assert not result["failed"] and "3.00.01" in result["text"] and "wieder gemeldet" in result["text"]
    assert bridge.idle.is_set() and len(list(bridge.folder.glob("00ab-*.bin"))) >= 1
    spin(lambda: not json.loads(bridge.json)["waiting"])
    spin(lambda: any(d["vendor"] == "razer" and d["online"] for d in ui.backend.devices), 20)
    assert [m for m in ui.messages if "qml" in m.lower() and "propagateSizeHints" not in m] == []


def press(ui, text):
    def pills(item):
        if item.metaObject().className().startswith("Pill") and item.isVisible() and item.property("text") == text:
            yield item
        for child in item.childItems():
            yield from pills(child)

    found = next(pills(ui.window.contentItem()))
    assert found.property("enabled")
    found.clicked.emit()


def tick(ui, start):
    def switches(item):
        if item.metaObject().className().startswith("Switch8") and item.isVisible() and item.property("label").startswith(start):
            yield item
        for child in item.childItems():
            yield from switches(child)

    next(switches(ui.window.contentItem())).toggled.emit(True)


def test_schranke_vor_dem_schreiben(page):
    ui, _, spin, shown = page
    updates, tried = ui.backend.updates, []
    updates.fwupd.version = "MPR05.00_B0009"  # ein anderer Test hat das Update der Demo vielleicht schon eingespielt
    press(ui, "Zum Service-Menü")
    spin(lambda: "Achtung! Hier können Geräte kaputtgehen" in shown())
    assert not {"Firmware-Sammlung", "Aktualisieren", "Updater wählen"} & set(shown()) and not updates.service
    with pytest.raises(AssertionError):
        press(ui, "Service-Menü öffnen")
    tick(ui, "Ich habe das gelesen")
    press(ui, "Service-Menü öffnen")
    spin(lambda: {"Firmware-Sammlung", "Updater wählen", "Service-Menü ist offen"} <= set(shown()) and updates.service)
    spin(lambda: "Aktualisieren" in shown())
    install, updates.fwupd.install = updates.fwupd.install, tried.append
    try:
        press(ui, "Aktualisieren")
        spin(lambda: any("wirklich überschreiben?" in text for text in shown()))
        with pytest.raises(AssertionError):
            press(ui, "Jetzt schreiben")
        press(ui, "Nichts schreiben")
        assert not any("wirklich überschreiben?" in text for text in shown()) and not updates.flashing
        press(ui, "Aktualisieren")
        with pytest.raises(AssertionError):  # die Zustimmung gilt jedes Mal neu
            press(ui, "Jetzt schreiben")
        tick(ui, "Das Kabel sitzt fest")
        press(ui, "Jetzt schreiben")
        spin(lambda: tried and not updates.flashing and not updates.searching)
    finally:
        updates.fwupd.install = install
    press(ui, "Service-Menü schließen")
    spin(lambda: not updates.service)
    ui.messages[:] = [m for m in ui.messages if "qml" in m.lower() and "propagateSizeHints" not in m]
    assert ui.messages == []


def test_falsche_datei_wird_erklaert(page, tmp_path):
    _, bridge, spin, shown = page
    bridge.demo(True)
    spin(lambda: "Gerät zurückholen" in shown())
    (tmp_path / "x.exe").write_bytes(b"MZ")
    bridge.load(str(tmp_path / "x.exe"))
    spin(lambda: any("kein Updater von Razer" in text for text in shown()))
    assert json.loads(bridge.json)["file"] is None
