"""Schlafende Threads und neue Marken zusammen: Alle Geräte hinter echten Dateideskriptoren"""

import pytest

from test_fix_tempo import rest, rig, wait  # noqa: F401

from desktopmanager.core import corsair, demo, redragon, roccat


@pytest.fixture
def one(rig):  # noqa: F811
    def start(*nodes):
        manager, _, ports, ticks = rig(*nodes)
        found = wait(lambda: next((s for s in manager.devices() if s["configurable"]), None))
        assert rest(ticks, 0.6) <= 1  # im Tray schläft der Thread
        return manager, found["id"], ports, lambda: manager.devices()[0]["settings"]

    return start


def test_redragon_am_kabel(one):
    port = demo.RedragonSim()
    manager, mouse, _, settings = one(demo.redragon_node(port, 0xFC4D))
    manager.submit(mouse, "rate", 1000)
    wait(lambda: settings()["rate"] == 1000, 1)
    port.memory[redragon.BASES[0]] = 3  # DPI-Taste, die Maus meldet sie nicht
    manager.watched = mouse
    wait(lambda: settings()["stage"] == 3, 3)


@pytest.mark.parametrize("vid, pid, port, notice", [
    (0x258A, 0x002F, demo.M690Sim, b"\x07\x11\x01\x03\x08"),
    (0x25A7, 0xFA7E, demo.M719Sim, bytes([9, 10, 0, 0, 0, 2, 1, 2]).ljust(17, b"\0"))])
def test_redragon_am_empfaenger(one, vid, pid, port, notice):
    node = demo.redragon_radio_node(port(), vid, pid)
    manager, mouse, ports, settings = one(node)
    ports[node.path].far.send(notice)
    wait(lambda: settings()["stage"] == 2, 1)
    manager.submit(mouse, "rate", 500)
    wait(lambda: settings()["rate"] == 500, 1)


def test_roccat(one):
    vid, pid = roccat.ROCCAT, 0x2C8B  # Kone XP
    port = demo.RoccatSim(roccat.model_of(vid, pid))
    _, _, ports, settings = one(*demo.roccat_nodes(port, vid, pid))
    port.reports[6][6] = 3
    ports["/dev/demo11"].far.send(b"\x03\0\xb0\x03\0")
    wait(lambda: settings()["stage"] == 3, 1)


def test_corsair_schlaeft(rig):  # noqa: F811
    pid, inside = next(iter(corsair.DONGLES)), next(iter(corsair.MODELS))
    manager, _, _, ticks = rig(demo.corsair_node(demo.CorsairSim({1: inside}, dongle=True), pid))
    wait(lambda: any(s["battery"] for s in manager.devices()))
    assert rest(ticks) == 0
