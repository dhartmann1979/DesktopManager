"""Corsair: Akku und Firmware lesen, ohne je etwas zu schreiben."""

import pytest
from test_devices import start, wait  # noqa: F401

from desktopmanager.core import corsair, demo

M75, K57 = "corsair-m75-wireless", "corsair-k57-rgb-wireless"


@pytest.fixture(autouse=True)
def eilig(monkeypatch):
    monkeypatch.setattr(corsair.CorsairWorker, "SEARCH", 0.1)
    monkeypatch.setattr(corsair.CorsairWorker, "INTERVAL", 0.1)


def test_am_kabel(start):  # noqa: F811
    port = demo.CorsairSim({0: 0x2B08})
    _, state, _, _ = start(demo.corsair_node(port, 0x2B08))
    found = wait(lambda: (s := state(M75)) and s["battery"] and s)
    assert found["name"] == "Corsair M75 Wireless" and found["link"] == "cable" and not found["configurable"]
    assert found["battery"]["percent"] == 66 and not found["battery"]["charging"] and found["firmware"] == "5.6.24"
    port.charging = 1
    wait(lambda: state(M75)["battery"]["charging"])


def test_zwei_geraete_am_empfaenger(start):  # noqa: F811
    port = demo.CorsairSim({1: 0x1B6E, 2: 0x2B08}, dongle=True)
    manager, state, _, _ = start(demo.corsair_node(port, 0x2B00))
    wait(lambda: all(state(i) and state(i)["battery"] for i in (M75, K57)))
    assert state(K57)["kind"] == "keyboard" and state(K57)["link"] == "radio" and len(manager.devices()) == 2
    port.asleep.add(2)
    wait(lambda: not state(M75)["online"])
    assert state(K57)["online"] and state(M75)["battery"]["percent"] == 66
    port.asleep.clear()
    wait(lambda: state(M75)["online"])


def test_schlaeft_beim_start_und_ist_bekannt(start):  # noqa: F811
    port = demo.CorsairSim({1: 0x2B08}, dongle=True)
    manager, state, _, _ = start(demo.corsair_node(port, 0x2B00))
    wait(lambda: state(M75))
    manager.stop()
    port.asleep.add(1)
    _, state, _, _ = start(demo.corsair_node(port, 0x2B00))
    assert not wait(lambda: state(M75))["online"]


def test_empfaenger_ohne_liste_und_fremdes_geraet(start):  # noqa: F811
    port = demo.CorsairSim({1: 0x2B08}, dongle=True)
    port.lists = False
    _, state, _, _ = start(demo.corsair_node(port, 0x1BDC), demo.corsair_node(demo.CorsairSim({3: 0x9999}, dongle=True), 0x2B00, "/dev/x"))
    assert wait(lambda: (s := state(M75)) and s["online"] and s)


def test_nur_geraete_mit_bekanntem_rahmen():
    assert corsair.worker_for(None, demo.corsair_node(None, 0x1B2D)) is None
    assert corsair.worker_for(None, demo.corsair_node(None, 0x1BAB)) is None
