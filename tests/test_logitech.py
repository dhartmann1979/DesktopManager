import pytest

from desktopmanager.core import hidpp
from desktopmanager.core.demo import G915Sim
from desktopmanager.core.keys import key_zones, layout
from desktopmanager.core.lighting import Lighting, effect_params


@pytest.fixture
def pair():
    port = G915Sim()
    device = hidpp.HidppDevice(hidpp.Channel(port), 1)
    device.discover()
    return device, port


def test_grunddaten(pair):
    device, _ = pair
    assert device.name() == "G915 KEYBOARD" and device.kind() == "keyboard"
    assert device.firmware() == "MPK 18.02"
    assert device.report_rates() == [1, 2, 4, 8] and device.report_rate() == 1
    assert device.onboard_profiles() == [1, 2, 3] and device.host() == (2, 0)
    assert device.brightness_range() == (0, 100)


def test_akku(pair):
    battery = pair[0].battery()
    assert 80 <= battery.percent <= 90 and not battery.charging and battery.millivolt == 4021
    assert hidpp.parse_voltage(bytes([0x10, 0x5A, 0x81])).full
    assert hidpp.parse_voltage(bytes([0x0F, 0x00, 0x80])).charging
    assert hidpp.percent_from_voltage(3000) == 0 and hidpp.percent_from_voltage(4300) == 100
    assert hidpp.parse_unified(bytes([64, 8, 1])).charging


def test_antworten_anderer_programme_stoeren_nicht(pair):
    device, port = pair
    port.foreign += [bytes([0x11, 1, 3, 0x0B]).ljust(20, b"\x55"), bytes([0x11, 1, 7, 0x00, 4]).ljust(20, b"\0")]
    assert device.battery().millivolt == 4021
    assert [e.index for e in device.channel.events] == [7]


def test_fehler(pair):
    device, port = pair
    with pytest.raises(hidpp.HidppError, match="nicht erlaubt"):
        device.set_report_rate(2)
    port.online = False
    assert not device.ping()
    with pytest.raises(hidpp.Unreachable):
        device.battery()


def test_licht_je_taste(pair):
    device, port = pair
    light = Lighting(device)
    light.discover()
    assert light.available == ["off", "static", "breathe", "cycle", "wave", "ripple", "keys"]
    light.take_control()
    light.show({"source": "app", "effect": "keys", "color": "#000010", "keys": {"5": "#ff0000"}, "logo": "#ffd60a"})
    assert port.host_mode and port.controlled
    assert port.keys[5] == b"\xff\0\0" and port.keys[6] == b"\0\0\x10" and port.keys[210] == b"\xff\xd6\x0a"
    assert set(key_zones(False)) <= set(port.keys)
    light.release()
    assert not port.controlled


def test_medientasten_leuchten_mit(pair):
    device, port = pair
    light = Lighting(device)
    light.discover()
    light.show({"source": "app", "effect": "keys", "color": "#000010", "keys": {"155": "#ff0000"}})
    assert port.keys[155] == b"\xff\0\0"
    assert all(port.keys[zone] == b"\0\0\x10" for zone in (153, 156, 157, 158))
    port.keys.clear()
    light.key_zones -= {155}  # nicht gemeldet, also auch nicht angesprochen
    light.show({"source": "app", "effect": "keys", "color": "#000010", "keys": {"155": "#ff0000"}})
    assert 155 not in port.keys and 156 in port.keys


def test_effekte(pair):
    device, port = pair
    light = Lighting(device)
    light.discover()
    light.show({"effect": "breathe", "color": "#112233", "speed": 100})
    assert port.zones[0][:6] == b"\x0a\x11\x22\x33" + (1000).to_bytes(2, "big")
    light.show({"effect": "off"})
    assert port.zones[0][0] == 0 and port.zones[1][0] == 0
    assert effect_params(0x03, "#000000", 1, 1)[5:7] == (20000).to_bytes(2, "big")


def test_gesperrte_tasten(pair):
    device, port = pair
    device.set_disabled_keys(list(range(4, 24)))
    assert port.disabled == set(range(4, 24))
    device.set_disabled_keys([])
    assert not port.disabled


@pytest.mark.parametrize("tkl, count", [(False, 110), (True, 88)])
def test_tastaturplan(tkl, count):
    keys = layout(tkl)
    assert len(keys) == count and len({k["zone"] for k in keys}) == count
    cells = [(k["x"], k["y"], k["x"] + k["w"], k["y"] + k["h"]) for k in keys]
    for i, a in enumerate(cells):
        for b in cells[i + 1 :]:
            assert a[2] <= b[0] + 1e-6 or b[2] <= a[0] + 1e-6 or a[3] <= b[1] + 1e-6 or b[3] <= a[1] + 1e-6 or (
                {13.75} & {a[0], b[0]} or {15.15} & {a[0], b[0]})  # die Enter-Taste ragt in zwei Reihen


def test_alle_teile_mit_stand(pair):
    device, _ = pair
    assert device.parts()[0] == ["Firmware", "MPK 18.02.B0018"]
    # Bootloader, Hardware, Funkteil und etwas Unbekanntes
    answers = [b"\0MPK\x18\x02\0\x09", b"\x01BL1\x05\x00\0\x02", b"\x02\x07", b"\x05S1 \x02\x01\0\0", b"\x0eXYZ\x01\x01\0\x01"]
    device.call = lambda feature, function, params=b"", **_: (answers[params[0]] if function else bytes([len(answers)])).ljust(16, b"\0")
    assert device.parts() == [["Firmware", "MPK 18.02.B0009"], ["Bootloader", "BL1 05.00.B0002"], ["Hardware", "7"], ["Funk", "S1 02.01"]]
    assert not device.flashable
    device.features[hidpp.DFU[0]] = 9
    assert device.flashable
