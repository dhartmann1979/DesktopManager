"""Redragon mit Holtek-Chip: jeder Wert jedes Modells gegen einen nachgebauten Speicher"""

import pytest
from test_devices import start, wait  # noqa: F401

from desktopmanager.core import demo, redragon
from desktopmanager.core.workers import PanelError


def mouse(pid):
    port = demo.RedragonSim(pid)
    found = redragon.RedragonMouse(port, {}, pid, sleep=lambda _: None)
    found.start()
    return port, found


@pytest.mark.parametrize("pid", redragon.MODELS)
def test_jeder_wert_kommt_an(pid):
    port, found = mouse(pid)
    for control in found.controls:
        values = ["#10ff20"] if control.type == "color" else range(control.min, control.max + 1) if control.type == "range" else [
            option[0] for option in control.options if option[0] != redragon.OWN]
        if control.key == "effect":
            values = [*values, 0]
        if control.key == "color":
            next(c for c in found.controls if c.key == "effect").write(list(found.model.light).index(redragon.STATIC))
        if control.group == "Tasten":  # sonst bliebe kein Linksklick übrig
            next(c for c in found.controls if c.key == ("button_8" if control.key == "button_0" else "button_0")).write(0)
        for value in values:
            control.write(value)
            assert control.read() == value, (control.key, value)
            assert not port.open and port.committed == {1, 2, 4, 8, 16}


def test_dpi():
    for pid in redragon.MODELS:
        _, found = mouse(pid)
        values = list(found.model.dpi)
        for start_at in range(0, len(values) - 4, 5):
            found.set_stages(values[start_at : start_at + 5], 3)
            assert found.stages() == (values[start_at : start_at + 5], 3)
    # Gemessene Werte aus der Quelle: 500, 1000, 2000, 3000, 6200 DPI beim M908
    assert [redragon.WIDE[d] for d in (400, 500, 1000, 2000, 3000, 3200, 6200, 6400, 12400)] == [
        (9, 0), (11, 0), (22, 0), (45, 0), (67, 0), (72, 0), (140, 0), (72, 1), (140, 1)]
    assert redragon.M612[8000] == (106, 1) and len(redragon.M612) == 146


def test_in_der_app(start):  # noqa: F811
    port = demo.RedragonSim()
    manager, state, ready, send = start(demo.redragon_node(port, 0xFC4D))
    manager.watched = "*"
    found = ready("redragon-m908-impact")
    assert found["name"] == "Redragon M908 Impact" and found["settings"]["rate"] == 500 and found["caps"]["fixed_stages"]
    assert send("redragon-m908-impact", "rate", 1000)["rate"] == 1000
    assert "Linksklick" in send("redragon-m908-impact", "button_0", 1)
    port.memory[redragon.BASES[0]] = 3  # DPI-Taste an der Maus
    wait(lambda: state("redragon-m908-impact")["settings"]["stage"] == 3)


def test_fremder_speicher_bleibt_unberuehrt():
    port = demo.RedragonSim()
    port.memory[redragon.PROFILE] = 9
    before = bytes(port.memory)
    with pytest.raises(PanelError):
        redragon.RedragonMouse(port, {}, 0xFC4D, sleep=lambda _: None).start()
    assert bytes(port.memory) == before
