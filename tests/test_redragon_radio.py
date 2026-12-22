"""Funkmäuse von Redragon: jeder Wert gegen eine nachgebaute Maus"""

import pytest
from test_devices import start, wait  # noqa: F401

from desktopmanager.core import demo
from desktopmanager.core.panel import Asleep
from desktopmanager.core.redragon_radio import M690, M719
from desktopmanager.core.workers import PanelError


def build(kind, port, radio=True):
    found = kind(port, {}, radio=radio, sleep=lambda _: None)
    found.start()
    return found


@pytest.mark.parametrize("kind", [M690, M719])
def test_jeder_wert_kommt_an(kind):
    found = build(kind, demo.M690Sim() if kind is M690 else demo.M719Sim())
    controls = {c.key: c for c in found.controls}
    first, last = f"button_{found.names[0][1]}", f"button_{found.names[-1][1]}"
    for key, control in controls.items():
        if control.group == "Tasten":
            controls[last if key == first else first].write(0)
        elif control.group == "Beleuchtung" and key != "effect":
            controls["effect"].write(2)
        values = ["#10ff20"] if control.type == "color" else range(control.min, control.max + 1) if control.type == "range" else [
            option[0] for option in control.options if option[0] != -1]
        for value in values:
            control.write(value)
            assert control.read() == value, (key, value)
    for key in (first, last):
        with pytest.raises(ValueError, match="Linksklick"):
            for other in controls.values():
                if other.group == "Tasten" and other.key != key:
                    other.write(1)
            controls[key].write(0)
            controls[key].write(1)


def test_dpi_m690():
    found = build(M690, demo.M690Sim())
    assert found.stages() == ([500, 1000, 2000, 3200, 8000], 1)
    for i in range(0, len(found.labels) - 4, 4):
        found.set_stages(found.labels[i : i + 5], 4)
        assert found.stages() == (found.labels[i : i + 5], 4)
    with pytest.raises(ValueError):
        found.set_stages([800], 0)
    other = build(M690, demo.M690Sim(ident=b"2876"))
    assert other.title == "Redragon M910-KS" and 750 in other.labels and 800 not in other.labels


def test_dpi_m719():
    found = build(M719, demo.M719Sim())
    assert found.stages() == ([400, 800, 1600, 3200, 6400], 1)
    values = list(M719.TABLE)
    assert len(values) == 74 and values[-1] == 10000
    for i in range(0, len(values) - 4, 4):
        found.set_stages(values[i : i + 5], 0)
        assert found.stages() == (values[i : i + 5], 0)
    found.set_stages([400, 800], 1)
    assert found.stages() == ([400, 800], 1)
    found.set_stages([400, 800, 1600], 2)
    assert found.stages() == ([400, 800, 1600], 2)


def test_fremde_maus_wird_nicht_beschrieben():
    port = demo.M690Sim(ident=b"9999")
    with pytest.raises(PanelError):
        build(M690, port)
    assert not port.writes
    port = demo.M719Sim()
    port.memory[0x0C] ^= 1
    with pytest.raises(PanelError):
        build(M719, port)


def test_schlafende_maus():
    for kind, port in ((M690, demo.M690Sim()), (M719, demo.M719Sim())):
        port.linked = False
        with pytest.raises(Asleep):
            build(kind, port)


def test_kabel():
    found = build(M690, demo.M690Sim(radio=False), radio=False)
    assert found.battery().full and found.stages()[1] == 1


@pytest.mark.parametrize("vid, pid, name, percent", [(0x258A, 0x002F, "m690-pro", 64), (0x25A7, 0xFA7E, "m719-rgb-pro", 70)])
def test_in_der_app(start, vid, pid, name, percent):  # noqa: F811
    port = demo.M690Sim() if vid == 0x258A else demo.M719Sim()
    _, state, ready, send = start(demo.redragon_radio_node(port, vid, pid))
    found = ready(f"redragon-{name}")
    assert found["battery"]["percent"] == percent and found["link"] == "radio"
    assert send(f"redragon-{name}", "rate", 500)["rate"] == 500
    if vid == 0x258A:
        port.inbox.append(b"\x07\x11\x01\x03\x08")
    else:
        port.inbox.append(bytes([9, 10, 0, 0, 0, 2, 1, 2]).ljust(17, b"\0"))
    wait(lambda: state(f"redragon-{name}")["settings"]["stage"] == 2)
