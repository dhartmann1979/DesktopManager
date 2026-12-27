"""Tastendrücke für das Licht: Reports verstehen, nur bei Bedarf mitlesen, aufblitzen und abklingen"""

import os
import time
from types import SimpleNamespace

import pytest

from desktopmanager.core import strokes, studio, templates
from desktopmanager.core.hid import HidNode, parse_descriptor

# Übliche Tastatur: Umschalttasten als Bits, ein leeres Byte, sechs Tasten
BOOT = bytes.fromhex("05010906a101050719e029e71500250175019508810295017508810105081901290595057501910295017503910105071900"
                     "29ff150026ff0095067508810 0c0".replace(" ", ""))
# Report 1: ein Bit je Taste, Report 3: Medientasten als Liste
BITS = bytes.fromhex("05010906a1018501050719e029e7150025017501950881021900299f95a08102c0"
                     "050c0901a1018503150026ff0319002aff03751095018100c0")


def wait(check, seconds=3.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if check():
            return True
        time.sleep(0.01)
    return False


def test_usual_report():
    plan = strokes.fields(BOOT)
    assert strokes.held(bytes([0x02, 0, 0x04, 0x1A, 0, 0, 0, 0]), plan) == (0, {(7, 0xE1), (7, 0x04), (7, 0x1A)})
    assert strokes.held(bytes(8), plan) == (0, set())
    assert strokes.held(bytes([0, 0, 1, 1, 1, 1, 1, 1]), plan) is None  # zu viele Tasten auf einmal


def test_one_bit_per_key_and_media():
    plan = strokes.fields(BITS)
    report = bytearray(22)
    report[0] = 1
    report[2 + 0x16 // 8] |= 1 << 0x16 % 8
    assert strokes.held(bytes(report), plan) == (1, {(7, 0x16)})
    assert strokes.held(b"\x03\xcd\x00", plan) == (3, {(12, 0xCD)})
    assert strokes.held(b"\x11\xff\x0a", plan) is None  # fremder Report, etwa HID++
    assert strokes.held(b"\x01\x02", plan) == (1, {(7, 0xE1)})  # zu kurz ist kein Fehler


@pytest.mark.parametrize(("page", "usage", "zone"), [(7, 4, 1), (7, 0xE1, 105), (12, 0xCD, 155), (12, 0x1234, None), (7, 0, None)])
def test_zones(page, usage, zone):
    assert strokes.zone(page, usage) == zone


@pytest.fixture
def typed(tmp_path):
    """Eine Tastatur, deren Knoten eine Pipe ist"""
    path, folder = tmp_path / "hidraw7", tmp_path / "sys/hidraw7/device"
    os.mkfifo(path)
    folder.mkdir(parents=True)
    (folder / "report_descriptor").write_bytes(BOOT)
    keep = os.open(path, os.O_RDWR | os.O_NONBLOCK)
    node = HidNode(str(path), 3, 0x046D, 0xC33E, "Tastatur", collections=tuple(parse_descriptor(BOOT)))
    mouse = HidNode(str(tmp_path / "hidraw8"), 3, 0x046D, 1, "Maus")
    told = []
    reader = strokes.Strokes(lambda: [mouse, node], lambda: told.append(1), str(tmp_path / "sys"))
    yield SimpleNamespace(reader=reader, told=told, send=lambda *keys: os.write(keep, bytes([0, 0, *keys]).ljust(8, b"\0")))
    reader.stop()
    os.close(keep)


def test_reads_only_while_used(typed, monkeypatch):
    monkeypatch.setattr(strokes.Strokes, "IDLE", 0.4)
    assert not typed.reader.active
    typed.reader.use()
    typed.send(0x04)
    assert wait(lambda: typed.reader.recent())
    typed.send(0x04, 0x05)  # A bleibt gehalten und zählt nicht noch einmal
    assert wait(lambda: len(typed.reader.recent()) == 2)
    assert [zone for zone, _, _ in typed.reader.recent()] == [1, 2] and len(typed.told) == 2
    assert wait(lambda: not typed.reader.active)
    assert wait(lambda: not typed.reader.recent())  # danach ist nichts mehr davon da


def test_stop_ends_at_once(typed):
    typed.reader.use()
    begin = time.monotonic()
    typed.reader.stop()
    assert not typed.reader.active and time.monotonic() - begin < 1


def flash(taps, **more):
    keys = studio.key_leds("full")
    return studio.Scene([studio.layer("static", colors=["#000040"]), studio.layer("touch", colors=["#ffd60a"], **more)],
                        {"k": keys, "m": [(1, 0.5, 0.5)]}, {}, {}, taps=lambda t: taps)


def test_flash_fades_and_hits_only_the_key():
    now = flash([(1, 0.0, 1)], size=1).frame(0)
    assert now["k"][1] == (255, 214, 10)
    assert now["k"][2] == now["k"][19] == now["m"][1] == (0, 0, 64)  # auch nicht die Maus, deren LED zufällig 1 heißt
    later = flash([(1, 0.2, 1)], size=1, speed=40).frame(0)["k"][1]
    assert 0 < later[0] < 255
    assert flash([(1, 2.4, 1)], size=1).frame(0)["k"][1] == (0, 0, 64)
    assert flash([(1, 0.0, 1)], size=1).moving and not flash([], size=1).moving
    assert flash([(1, 0.0, 1)], size=70).frame(0)["k"][19][0] > 0  # große Blitze strahlen auf die Nachbarn


def test_shield_shows_star_and_rings():
    keys = studio.Scene([studio.layer("shield")], {"k": studio.key_leds("full")}, {}, {}).frame(0)["k"]
    red, white, blue = (224, 0, 26), (255, 255, 255), (0, 51, 214)
    assert keys[7] == white and keys[41] == blue  # G im Stern, Leertaste in der Mitte
    assert set(keys.values()) == {red, white, blue}


def test_template_flash_color_can_be_chosen():
    entry = next(t for t in templates.catalog() if t["name"] == "Sternenschild")
    assert [layer["effect"] for layer in entry["layers"]] == ["shield", "scanner", "touch"]
    assert studio.clean({"scenes": [{"name": "x", "layers": entry["layers"]}]})["scenes"][0]["layers"] == entry["layers"]


def test_studio_listens_only_with_a_touch_layer():
    keys = studio.key_leds("full")
    state = {"id": "k", "online": True, "battery": None, "caps": {"leds": studio.public(keys, "keys")}}
    config = SimpleNamespace(data={})
    manager = SimpleNamespace(config=config, use_system=True, readable_nodes=list, snapshot=[state], save=lambda: None,
                              show_frame=lambda *_: None, games=SimpleNamespace(current=lambda: None, covers=lambda _: False))
    light = studio.Studio(manager)
    light.config["on"] = True
    light.step()
    assert not light.strokes.active
    light.change({"scenes": [{"name": "x", "layers": [studio.layer("touch")]}], "current": 0})
    light.step()
    assert light.strokes.active
    light.stop()
    assert not light.strokes.active


# Von echten Geräten abgelesen: G915 am Kabel und der LIGHTSPEED-Empfänger C547
G915 = bytes.fromhex("05010906a101050719e029e7150025017501950881029505050819012905910295017503910395707501050719042973810295051987298b"
                     "81029503199029928102c0")
C547 = bytes.fromhex("05010906a1018501050719e029e7150025017501950881029505050819012905910295017503910395707501050719042973810295051987"
                     "298b81029503199029928102c0050c0901a101850395027510150126ff0219012aff028100c005010980a1018504950175021501250309820981"
                     "09838100750115002501099b810675058103c0")


@pytest.mark.parametrize(("descriptor", "number"), [(G915, 0), (C547, 1)])
def test_real_logitech_reports(descriptor, number):
    plan = strokes.fields(descriptor)
    for usage in (0x04, 0x28, 0x39, 0x53, 0x64, 0x87, 0x90):
        bit = 8 + (usage - 4 if usage <= 0x73 else 112 + usage - 0x87 if usage <= 0x8B else 117 + usage - 0x90)
        report = bytearray(17)
        report[0], report[bit // 8] = 0x02, report[bit // 8] | 1 << bit % 8
        found = strokes.held((bytes([number]) if number else b"") + bytes(report), plan)
        assert found == (number, {(7, 0xE1), (7, usage)}), hex(usage)
    if number:
        assert strokes.held(bytes([3, 0xCD, 0, 0xE9, 0]), plan) == (3, {(12, 0xCD), (12, 0xE9)})


def test_rautetaste_meldet_sich_auf_zwei_arten():
    assert strokes.zone(strokes.KEYBOARD, 0x31) == strokes.zone(strokes.KEYBOARD, 0x32) == strokes.zone_of(0x32)
