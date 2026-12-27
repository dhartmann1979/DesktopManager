"""Seite „Updates“: Firmware der RK-M75 schreiben, an einer nachgebauten Tastatur"""

import json
import time

import pytest

pytest.importorskip("desktopmanager.qt")
from desktopmanager.core import demo, sinowealth
from desktopmanager.core.rescue import Package

LOADER = sinowealth.Loader


def test_tastatur_aktualisieren(oberflaeche, tmp_path, monkeypatch):
    bridge, manager, messages = oberflaeche.backend.rescue, oberflaeche.backend.manager, oberflaeche.messages
    monkeypatch.setattr(sinowealth, "Loader", lambda port, sleep, journal: LOADER(port, lambda _: None, journal))
    monkeypatch.setattr(sinowealth, "reachable", lambda: access[0])
    access, usb, scan = [False], demo.KludgeUsb(), manager.scan_nodes

    def spin(check, seconds=20):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            oberflaeche.application.processEvents()
            if found := check():
                return found
            time.sleep(0.01)
        raise AssertionError("Zeit abgelaufen: " + bridge.json)

    def row():
        return next((t for t in json.loads(bridge.json)["targets"] if t["kind"] == "keyboard" and t["name"].endswith("RK-M75")), None)

    monkeypatch.setattr(bridge, "folder", tmp_path)
    told = []
    oberflaeche.backend.updates.toast.connect(lambda text, failed: told.append((text, failed)))
    messages.clear()
    manager.scan_nodes = lambda: [n for n in scan() if n.vid != 0x258A] + usb.nodes()
    try:
        manager.rescan()
        bridge.package = Package("V5008.exe", (sinowealth.program(demo.kludge_program(0x5008)),), True)
        first = spin(row)
        assert first["rule"] and not first["image"]  # erst der Zugriff, dann das Update
        oberflaeche.backend.depot._ready()
        assert told[-1][0].endswith("zuerst auf „Zugriff einrichten“.") and not told[-1][1]
        bridge.write(first["key"])
        assert not oberflaeche.backend.updates.flashing
        access[0] = True
        target = spin(lambda: (r := row()) and r["image"] and r)
        oberflaeche.backend.depot._ready()
        assert "Geschrieben ist noch nichts" in told[-1][0]
        bridge.write(target["key"])
        assert not oberflaeche.backend.updates.flashing  # erst das Service-Menü
        oberflaeche.backend.updates.openService()
        bridge.write(target["key"])
        assert oberflaeche.backend.updates.flashing == "rescue"
        spin(lambda: not oberflaeche.backend.updates.flashing, 40)
        result = json.loads(bridge.json)["result"]
        assert not result["failed"] and "V5008" in result["text"] and "wieder gemeldet" in result["text"]
        assert len(list(tmp_path.glob("01ac-V5000-*.bin"))) == 1 and not usb.caught
        bridge.package = None  # die Sicherung ist ohne Dateifenster zu haben
        spare = sinowealth.spare
        monkeypatch.setattr(sinowealth, "spare", lambda folder, pid, _: spare(folder, pid, "V5008"))
        assert spin(row)["backup"] == "V5000"
        bridge.pick_backup("V5000")
        assert spin(lambda: (r := row()) and r["image"] and r)["image"] == "V5000"
        oberflaeche.backend.updates.closeService()  # zurückholen geht ohne
        usb.device.switch()  # hängt nur im Bootloader, ohne angefangenes Update
        bridge.package = None
        manager.rescan()
        caught = spin(lambda: next((r for r in json.loads(bridge.json)["targets"] if r["stuck"] and r["kind"] == "keyboard"), None))
        assert caught["restart"] and not caught["image"]
        bridge.restart(caught["key"])
        spin(lambda: not oberflaeche.backend.updates.flashing, 40)
        assert "Neu gestartet" in json.loads(bridge.json)["result"]["text"] and not usb.caught
        assert [m for m in messages if "qml" in m.lower() and "propagateSizeHints" not in m] == []
    finally:
        oberflaeche.backend.updates.closeService()
        bridge.package, manager.scan_nodes = None, scan
        manager.rescan()
