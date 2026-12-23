"""Sharkoon, HXSJ und Razer Nari: jeder Wert gegen nachgebaute Geräte"""

import pytest
from test_devices import start  # noqa: F401

from desktopmanager.core import brands, demo, hxsj, nari, sharkoon
from desktopmanager.core.panel import Asleep
from desktopmanager.core.workers import PanelError


def try_all(found) -> None:
    for control in found.controls:
        values = ["#10ff20"] if control.type == "color" else [True, False] if control.type == "switch" else (
            range(control.min, control.max + 1) if control.type == "range" else [option[0] for option in control.options if option[0] != -1])
        for value in values:
            control.write(value)
            assert control.read() == value, (control.key, value)


def quiet(kind, port, *args, **more):
    found = kind(port, {}, *args, sleep=lambda _: None, **more)
    found.start()
    return found


def test_light2():
    port = demo.Light2Sim()
    found = sharkoon.Light2(port, {})
    found.start()
    assert found.stages()[0] == [400, 800, 1200, 2400, 3200, 6400, 16000]
    try_all(found)
    found.set_stages([50, 12800, 16000], 2)
    assert found.stages() == ([50, 12800, 16000], 2)
    # Lücken in der Liste: eingeschaltet sind Platz 1, 3 und 7, gewählt ist Platz 7
    port.data[7], port.data[8] = 6, 0b1000101
    assert found.stages()[1] == 2
    port.inbox.append(b"\x04\xa2\x02\x02".ljust(64, b"\0"))
    assert found.poll() == {"stage": 1}
    port.data[36] = 0
    with pytest.raises(PanelError):
        found.start()


def test_sgk3():
    port = demo.Sgk3Sim()
    found = sharkoon.Sgk3(port, {})
    found.start()
    try_all(found)
    assert not port.open
    assert next(c for c in found.controls if c.key == "profile").read() == 2
    assert port.config[0:8] == bytes([6, 5, 4, 0, 0, 255, 0, 0])  # Profil 1 blieb unberührt


def test_drakonia_verwuerfelt_wie_das_original():
    # Vorgerechnete Reports aus mx3000control
    for plain, wanted in (("03010000000000", "3a2bb7cf33a7b2"), ("04014000000000", "3a2db7d733a7b2"), ("05010006000000", "6a2bb7df33a7b2"),
                          ("00000000000000", "3a23b7b733a7b2")):
        assert sharkoon.Drakonia.scramble(bytes.fromhex(plain)).hex() == wanted
    port = demo.BlindSim()
    found = sharkoon.Drakonia(port, {})
    try_all(found)
    next(c for c in found.controls if c.key == "color").write("#112233")
    assert port.sent[-1] == b"\x07" + sharkoon.Drakonia.scramble(b"\x0a\x22\x11\x33\0\0\0")


def test_skiller_pro():
    port = demo.BlindSim()
    found = quiet(sharkoon.SkillerPro, port)
    controls = {c.key: c for c in found.controls}
    try_all(found)
    controls["profile"].write(2)
    controls["effect"].write(0)
    controls["brightness"].write(7)
    controls["tint"].write(3)
    assert port.sent[-1] == bytes([7, 0x0A, 2, 7, 4, 0, 3, 0])
    controls["effect"].write(12)
    assert port.sent[-1] == bytes([7, 0x0A, 2, 12, 4, 0, 3, 0])


def test_x600():
    port = demo.X600Sim()
    found = quiet(hxsj.X600, port)
    assert found.stages() == ([1200, 1600, 2000, 3200, 4800, 800], 5)
    assert next(c for c in found.controls if c.key == "button_0_2").read() == 1
    try_all(found)
    for i in range(7):
        values = list(hxsj.DPI[i : i + 6])
        found.set_stages(values, i % 6)
        assert found.stages() == (values, i % 6)
    before = port.uploads
    found.set_stages(*found.stages())
    assert port.uploads == before  # nichts geändert, nichts geschrieben
    port.memory[0x2F] ^= 1
    with pytest.raises(PanelError):
        found.start()


def test_nari_essential():
    port = demo.NariSim(50)
    found = quiet(nari.Nari, port, 0x051E)
    battery = found.battery()
    assert (battery.percent, battery.charging, battery.millivolt) == (50, False, 3880)
    assert [c.key for c in found.controls] == ["sidetone", "sleep"]
    assert found.controls[0].read() == 8
    try_all(found)
    assert set(port.writes) == {(0x0E, 0x01), (0x12, 0x41)}
    assert port.values[0x12, 0x41][1:] == bytes([15, 0]) and found.firmware() == "1.3.1.0"
    port.values[0x12, 0x05] = bytes([5, 3, 9, 0x10, 0x80, 80])
    assert found.battery().charging
    port.values[0x12, 0x05] = bytes([6, 5, 6, 0x10, 0x88, 100])
    assert found.battery().full
    port.values[0x12, 0x05] = bytes([3, 5, 1, 0, 0, 0])
    with pytest.raises(Asleep):
        found.battery()


def test_nari_ultimate():
    port = demo.NariSim(extras=True)
    found = quiet(nari.Nari, port, 0x051A)
    assert [c.key for c in found.controls] == ["sidetone", "sleep", "haptics", "effect", "color", "brightness"]
    try_all(found)


@pytest.mark.parametrize("make, name, vendor", [
    (lambda: demo.nari_node(demo.NariSim()), "razer-nari-essential", "razer"),
    (lambda: demo.sharkoon_node(0x2EA8, 0x2203, demo.Light2Sim()), "sharkoon-light-200", "sharkoon"),
    (lambda: demo.sharkoon_node(0x0C45, 0x8513, demo.Sgk3Sim()), "sharkoon-skiller-mech-sgk3", "sharkoon"),
    (lambda: demo.sharkoon_node(0x04D9, 0xA067, demo.BlindSim()), "sharkoon-drakonia", "sharkoon"),
    (lambda: demo.sharkoon_node(0x04D9, 0xA096, demo.BlindSim()), "sharkoon-skiller-pro", "sharkoon"),
    (lambda: demo.x600_node(demo.X600Sim()), "hxsj-x600", "hxsj"),
])
def test_in_der_app(start, make, name, vendor):  # noqa: F811
    node = make()
    assert brands.wanted(node.vid, node.pid) and brands.of(node.vid, node.pid, "") == vendor
    _, _, ready, _ = start(node)
    state = ready(name)
    assert state["vendor"] == vendor
    if vendor == "razer":
        assert state["battery"]["percent"] == 80 and state["link"] == "radio"


def test_webcams_mit_derselben_kennung_bleiben_aussen_vor():
    assert not brands.wanted(0x0C45, 0x6366) and not brands.wanted(0x1BCF, 0x2B8A)
