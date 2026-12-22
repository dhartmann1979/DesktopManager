"""Roccat und Turtle Beach: Akku, Profil der Mäuse und Licht je Taste."""

import pytest
from test_devices import start, wait  # noqa: F401

from desktopmanager.core import demo, keys, roccat
from desktopmanager.core.hid import Collection, HidNode
from desktopmanager.core.workers import PanelError

MICE = [(roccat.ROCCAT, pid) for pid in roccat.MICE]


def open_panel(vid, pid, **more):
    model = roccat.model_of(vid, pid)
    port = demo.RoccatSim(model, **more)
    panel = roccat.build(port, {}, model, port.light)
    panel.start()
    return panel, port


def by_name(name):
    return next((vid, pid) for vid, pid in [*MICE, *roccat.BOARDS] if roccat.model_of(vid, pid).name == name)


@pytest.mark.parametrize(("vid", "pid"), [*MICE, *roccat.BOARDS])
def test_jedes_modell(start, vid, pid):  # noqa: F811
    port = demo.RoccatSim(roccat.model_of(vid, pid))
    manager, _, _, _ = start(*demo.roccat_nodes(port, vid, pid))
    found = wait(lambda: next((s for s in manager.devices() if s["online"]), None))
    assert len(manager.devices()) == 1 and found["name"].startswith(("Roccat ", "Turtle Beach "))
    assert not [data for data in port.sent if data[0] not in (0x04, 0x08)] and not port.light.frames  # beim Öffnen nur lesen
    leds = found["caps"].get("leds")
    if leds:
        assert len({led[0] for led in leds["list"]}) == len(leds["list"])
    else:
        assert found["battery"] and not found["configurable"] and "Akku" in found["error"]


@pytest.mark.parametrize(("vid", "pid"), [*MICE, *roccat.BOARDS])
def test_alle_regler(vid, pid):
    panel, _ = open_panel(vid, pid)
    for control in panel.controls:
        for value in {"switch": (True, False), "color": ("#010203",), "range": (control.min, control.max)}.get(
                control.type, [option[0] for option in control.options]):
            control.write(control.clean(value))
            assert control.read() == value, control.key


def test_kone_xp(start):  # noqa: F811
    vid, pid = by_name("Kone XP")
    port = demo.RoccatSim(roccat.model_of(vid, pid))
    _, state, ready, send = start(*demo.roccat_nodes(port, vid, pid))
    mouse = "roccat-kone-xp"
    found = ready(mouse)
    assert found["settings"]["stages"] == [400, 800, 1200, 1600, 3200] and found["settings"]["stage"] == 1 and found["firmware"] == "1.23"
    assert send(mouse, "stages", [400, 800, 1200, 1600, 19000])["stages"][4] == 19000
    data = port.reports[6]
    assert data[15:17] == data[25:27] == b"\x7c\x01" and sum(data[:-2]) & 0xFFFF == int.from_bytes(data[-2:], "little")
    assert send(mouse, "light9", "#102030")["light9"] == "#102030" and data[0x26:0x29] == b"\0\0\0"
    assert port.reports[6][0x26 + 9 * 6 : 0x29 + 9 * 6] == b"\x10\x20\x30"
    port.stubborn = True
    assert "nicht übernommen" in send(mouse, "rate", 0)
    port.reports[6][6] = 3
    port.inbox.append(b"\x03\0\xb0\x03\0")
    wait(lambda: state(mouse)["settings"]["stage"] == 3)


def test_unbekanntes_profil_bleibt_unberuehrt():
    vid, pid = by_name("Burst Pro")
    port = demo.RoccatSim(roccat.model_of(vid, pid))
    port.reports[6][1] = 70
    panel = roccat.build(port, {}, port.model)
    panel.start()
    assert not panel.controls and panel.note == roccat.LIGHT_ONLY and not port.sent


def test_licht_der_maeuse():
    panel, port = open_panel(*by_name("Kone Pro"))
    panel.draw({0: (1, 2, 3)})
    panel.draw({1: (4, 5, 6)})
    assert port.direct and port.sent[-1] == b"\x0d\x0b\1\2\3\4\5\6\0\0\0"
    panel.draw(None)
    assert not port.direct and port.sent[-1] == b"\x0e\6\1\0\0\xff"
    sent = len(port.sent)
    panel.close()
    assert len(port.sent) == sent  # schon zurückgegeben
    panel, port = open_panel(*by_name("Kone AIMO"))
    panel.draw({10: (7, 8, 9)})
    assert len(port.sent[-1]) == 46 and port.sent[-1][42:45] == b"\7\x08\x09"
    panel.close()
    assert not port.direct


def test_akku():
    panel, port = open_panel(roccat.ROCCAT, 0x2C8E, percent=64)
    assert panel.battery().percent == 64 and not panel.battery().charging
    port.asleep = True
    with pytest.raises(PanelError):
        panel.battery()
    panel, port = open_panel(*by_name("Kain 200 AIMO"))
    assert panel.battery().percent == 60
    port.inbox.append(b"\7\4\x40\0\0\x43\0\0\0")
    assert panel.poll()["battery"].percent == 20
    port.asleep = True
    with pytest.raises(PanelError):
        panel.battery()


@pytest.mark.parametrize("key", list(roccat.BOARDS))
def test_farbe_je_taste(key):
    panel, port = open_panel(*key)
    model = panel.model
    number, zone, *_ = panel.plan[-1]
    panel.draw({zone: (0x11, 0x22, 0x33)})
    frames = port.light.frames
    assert port.direct and len(frames) == -(-model.frame // 64) and all(len(f) == 65 and f[0] == 0 for f in frames)
    if model.old:
        stream = b"".join(f[1:] for f in frames)
        assert stream[:2] == b"\xa1\1" and int.from_bytes(stream[2:4], "big") == model.frame
        start_of = 4
    else:
        assert [f[1:3] for f in frames] == [bytes([0xA1, i + 1]) for i in range(len(frames))]
        head = 3 if model.frame < 256 else 4
        stream, start_of = b"".join(f[1 + head :] for f in frames), 0
    block, row = divmod(number, model.column)
    base = start_of + block * 3 * model.column + row
    assert [stream[base + i * model.column] for i in range(3)] == [0x11, 0x22, 0x33]
    assert sum(stream[start_of:]) == 0x66
    panel.draw(None)
    assert not port.direct


def test_tastatur_effekt(start):  # noqa: F811
    vid, pid = by_name("Vulcan 120 AIMO")
    port = demo.RoccatSim(roccat.model_of(vid, pid))
    _, _, ready, send = start(*demo.roccat_nodes(port, vid, pid))
    board = "roccat-vulcan-120-aimo"
    leds = ready(board)["caps"]["leds"]
    assert leds["kind"] == "keys" and leds["fps"] == 20 and [keys.zone_of(4), 2.25, 3.75] in leds["list"]
    assert send(board, "color", "#ff0000")["color"] == "#ff0000"
    assert send(board, "effect", 1)["effect"] == 1
    report = next(data for data in reversed(port.sent) if data[0] == 0x0D)
    assert len(report) == 443 and report[1:9] == bytes([0xBB, 1, 0, 1, 6, 0, 69, 0]) and report[9] == 0xFF
    assert sum(report[:-2]) & 0xFFFF == int.from_bytes(report[-2:], "little") and not port.direct


def test_nur_anzeigen(start):  # noqa: F811
    """Modelle, die libratbag übernimmt, bekommen hier keinen Befehl."""
    _, state, _, _ = start(HidNode("/dev/a", 3, 0x1E7D, 0x2E22, "ROCCAT Kone XTD", "usb-1/input0", collections=(Collection(1, 2),)))
    assert not wait(lambda: state("roccat-2e22"))["configurable"]
