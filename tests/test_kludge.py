"""Royal Kludge RK-M75: jeder Report gegen eine nachgebaute Tastatur"""

import time
from datetime import datetime

import pytest
from test_devices import start, wait  # noqa: F401
from test_small_brands import try_all

from desktopmanager.core import art, brands, demo, keys, kludge, power
from desktopmanager.core.hid import HidError
from desktopmanager.core.panel import Asleep
from desktopmanager.core.workers import PanelError

BOARD = "royalkludge-rk-m75"


def opened(memory=None, **more):
    port = demo.KludgeSim(**more)
    panel = kludge.RkM75(port, {} if memory is None else memory, sleep=lambda _: None, loudness=lambda: 42)
    panel.start()
    return panel, port


def control(panel, key):
    return next(c for c in panel.controls if c.key == key)


def test_alle_regler():
    panel, port = opened()
    assert panel.firmware() == "V5006"
    before = bytes(port.profile)
    try_all(panel)
    changed = {i for i, (a, b) in enumerate(zip(before, port.profile, strict=True)) if a != b}
    assert changed <= {9, 10, 11, 15, 17, 24, *range(56, 96)}  # alles andere bleibt, wie es war


def test_helligkeit_tempo_und_farbe_gelten_je_effekt():
    panel, port = opened()
    control(panel, "effect").write(3)
    for key, value in (("brightness", 20), ("speed", 5), ("tint", 2)):
        control(panel, key).write(value)
    assert port.profile[62:64] == bytes((20, 0x42)) and port.profile[64:66] == bytes((15, 0x27))
    control(panel, "effect").write(0)
    with pytest.raises(ValueError):
        control(panel, "brightness").write(5)
    port.profile[5], port.profile[10] = 1, 3  # gemeinsame Werte für alle Effekte
    control(panel, "speed").write(1)
    assert port.profile[7] == 0 and port.profile[63] == 0x42


def test_gleicher_wert_wird_nicht_noch_einmal_gespeichert():
    panel, port = opened()
    control(panel, "effect").write(panel._effect())
    assert not port.of(kludge.SET_PROFILE)


def test_fremde_tastatur_und_seltsame_antworten():
    port = demo.KludgeSim(identity=bytes((3, 0, 0, 0, 0, 0xA7)))  # die M75 mit ANSI-Tasten
    panel = kludge.RkM75(port, {}, sleep=lambda _: None)
    with pytest.raises(PanelError):
        panel.start()
    assert [data[1] for data in port.sent] == [kludge.INFO]
    panel, port = opened()
    port.stubborn = True
    with pytest.raises(PanelError, match="nicht übernommen"):
        control(panel, "win_lock").write(True)
    port.stubborn, port.mute, port.sent = False, True, []
    with pytest.raises(PanelError):
        control(panel, "win_lock").write(True)
    assert not port.of(kludge.SET_PROFILE)
    port.mute, port.profile[126] = False, 0
    with pytest.raises(PanelError, match="unbekannten Aufbau"):
        control(panel, "win_lock").write(True)
    assert not port.of(kludge.SET_PROFILE)


def test_bild_speichern_ohne_gegenlesen():
    """Die Firmware V5008 nimmt gespeicherte Farben an, nennt sie aber nicht."""
    panel, port = opened()
    port.secret = True
    panel.draw({keys.zone_of(0x04): (4, 5, 6)})
    panel.draw(None)
    control(panel, "effect").write(kludge.PICTURE)
    assert port.colors[9] == 4 and port.profile[10] == kludge.PICTURE


def test_tastenplan():
    for table in (kludge.KEYS, kludge.SHIFTED):
        assert len(table) == len(set(table.values())) == 82 and max(table.values()) == 95
        assert kludge.SPARE not in table.values()
    # Stichproben aus der Gerätedatei von RK (Dev/01AC/KB.ini)
    wanted = {0x29: 0, 0x45: 78, 0x4C: 84, 0x35: 1, 0x2A: 79, 0x4A: 91, 0x14: 8, 0x30: 74, 0x28: 81, 0x4B: 92, 0x04: 9, 0x34: 69, 0x32: 75, 0x4E: 93,
              0x1D: 10, 0x38: 64, 0x64: 76, 0xE5: 82, 0x52: 88, 0x2C: 35, 0xE6: 53, 0x65: 59, 0xE4: 65, 0x50: 83, 0x51: 89, 0x4F: 95}
    assert {usage: kludge.KEYS[usage] for usage in wanted} == wanted
    assert [kludge.SHIFTED[u] for u in (0x64, 0x1D, 0x38, 0xE5, 0x52)] == [10, 16, 70, 76, 82]


def test_farbe_je_taste():
    panel, port = opened()
    panel.draw({keys.zone_of(0x1D): (1, 2, 3)})
    panel.draw({keys.zone_of(0x04): (4, 5, 6)})
    frame = port.sent[-1]
    assert frame[:8] == bytes.fromhex("0908000001007a01")
    assert frame[8 + 30 : 8 + 33] == b"\1\2\3" and frame[8 + 27 : 8 + 30] == b"\4\5\6" and sum(frame[8:]) == 22
    control(panel, "row").write(1)
    panel.draw({})
    assert port.sent[-1][8 + 48 : 8 + 51] == b"\1\2\3" and not any(port.sent[-1][8 + 30 : 8 + 33])
    panel.draw({zone: (0, 0, 0) for zone in panel.colors})
    assert sum(port.sent[-1][8:]) == 1  # nie ganz schwarz
    assert not port.of(kludge.SET_COLORS) and not port.of(kludge.SET_PROFILE)


def test_bild_bleibt_stehen_bis_es_endet(monkeypatch):
    panel, port = opened()
    panel.watched = False
    now = [100.0]
    monkeypatch.setattr(kludge.time, "monotonic", lambda: now[0])
    panel.draw({1: (9, 9, 9)})
    assert panel.due() == 100.25
    panel.poll(0)
    assert len(port.of(kludge.FRAME)) == 1
    now[0] = 100.3
    panel.poll(0)
    assert len(port.of(kludge.FRAME)) == 2
    panel.draw(None)
    now[0] = 101
    panel.poll(0)
    assert len(port.of(kludge.FRAME)) == 2 and panel.due() == float("inf")


def test_bild_in_der_tastatur_speichern():
    panel, port = opened()
    control(panel, "effect").write(kludge.PICTURE)
    assert not port.of(kludge.SET_COLORS) and port.profile[9:12] == bytes((1, 19, 0x20))  # ohne Bild nur umschalten
    panel.draw({keys.zone_of(0x04): (4, 5, 6)})
    panel.draw(None)
    control(panel, "effect").write(kludge.PICTURE)
    assert (port.colors[9], port.colors[126 + 9], port.colors[252 + 9]) == (4, 5, 6) and sum(port.colors) == 15
    control(panel, "effect").write(kludge.PICTURE)
    assert len(port.of(kludge.SET_COLORS)) == 1


def test_werte_fuer_das_display(monkeypatch):
    data = kludge.status(42, datetime(2026, 12, 27, 21, 5, 9))  # ein Sonntag
    assert data[:8] == bytes.fromhex("090b000001000e00")
    assert data[8:22] == bytes((42, 0, 0, 0xEA, 7, 12, 27, 21, 5, 9, 0, 0, 0, 0)) and len(data) == 520
    panel, port = opened()
    panel.watched = False
    panel.poll(0)
    assert not port.of(kludge.STATUS)  # ab Werk aus
    control(panel, "status").write(True)
    panel.poll(0)
    panel.poll(0)
    assert len(port.of(kludge.STATUS)) == 1 and port.sent[-1][8] == 42


def test_lautstaerke(monkeypatch):
    text = "Volume: front-left: 40000 /  61% / -12.87 dB,   front-right: 41000 /  63% / -12.2 dB\n        balance 0.02\n"
    monkeypatch.setattr(kludge.subprocess, "run", lambda *_, **__: type("Run", (), {"stdout": text}))
    assert kludge.volume() == 63

    def missing(*_, **__):
        raise FileNotFoundError

    monkeypatch.setattr(kludge.subprocess, "run", missing)
    assert kludge.volume() == 0


def test_stecker_gezogen():
    panel, port = opened()

    def gone(_):
        raise HidError(19, "weg")

    port.set_feature = gone
    with pytest.raises(HidError):
        panel.draw({1: (1, 1, 1)})


def test_in_der_app(start):  # noqa: F811
    assert brands.of(kludge.VID, kludge.PID, "SINO WEALTH Gaming KB") == "royalkludge"
    assert art.of("royalkludge", "keyboard", kludge.NAME) == "m75"
    port = demo.KludgeSim()
    manager, state, ready, send = start(*demo.kludge_nodes(port))
    found = ready(BOARD)
    assert found["name"] == "Royal Kludge RK-M75" and found["kind"] == "keyboard" and found["firmware"] == "V5006"
    leds = found["caps"]["leds"]
    drawn = {key["zone"] for key in keys.boards()["m75"]["keys"]}
    assert leds["kind"] == "keys" and len(leds["list"]) == 82
    assert {led[0] for led in leds["list"]} == drawn  # jede gezeichnete Taste leuchtet und keine sonst
    assert len({tuple(led[1:]) for led in leds["list"]}) == 82
    assert send(BOARD, "effect", 2)["effect"] == 2
    manager.show_frame(BOARD, {keys.zone_of(0x04): (1, 2, 3)})
    wait(lambda: len(port.of(kludge.FRAME)) > 2)  # hält sich von selbst
    assert send(BOARD, "speed", 5)["speed"] == 5
    manager.show_frame(BOARD, None)
    time.sleep(0.2)
    count = len(port.of(kludge.FRAME))
    time.sleep(0.5)
    assert len(port.of(kludge.FRAME)) == count
    port.profile[10] = 6  # mit Fn an der Tastatur umgestellt
    manager.watched, manager.watched_at = BOARD, time.monotonic()
    wait(lambda: state(BOARD)["settings"]["effect"] == 6, 8)


def test_falsche_tastatur_in_der_app(start):  # noqa: F811
    port = demo.KludgeSim(identity=bytes(6))
    _, state, _, _ = start(*demo.kludge_nodes(port))
    found = wait(lambda: (s := state(BOARD)) and s["error"] and s)
    assert not found["configurable"] and "RK-M75" in found["error"]


# ---- Funk-Empfänger ----

def test_akkufrage_wie_im_programm_von_rk():
    assert kludge.radio_frame(0x4A) == bytes.fromhex("134a01" + "00" * 16 + "5e")
    frame = demo.KludgeRadioSim.frame
    assert kludge.radio_battery(frame(0xCA, 1, 0, 2, 64, 1)) == kludge.Battery(64, False)
    assert kludge.radio_battery(frame(0x4A, 1, 0, 2, 64, 0x10)).charging
    assert kludge.radio_battery(bytes.fromhex("130a010004055e") + bytes(12) + b"\x85").percent == 94  # Mitschnitt aus Battery Hub
    for wrong in (frame(0xCA, 1, 0, 2, 0, 1), frame(0xCA, 1, 0, 2, 101, 1), frame(0x0A, 1, 0, 4, 2, 0), frame(0x88, 1, 0, 2, 50)):
        assert kludge.radio_battery(wrong) is None


def test_schlafende_tastatur_wird_in_ruhe_gelassen(monkeypatch):
    monkeypatch.setattr(kludge.RkRadio, "PATIENCE", 0.02)
    port = demo.KludgeRadioSim(form=0)
    panel = kludge.RkRadio(port, {})
    panel.start()
    assert panel.title == kludge.NAME and panel.battery().percent == 72
    port.asleep, port.sent = True, []
    for _ in range(10):
        with pytest.raises(PanelError):
            panel.battery()
    assert len(port.sent) == 6  # dreimal gefragt, dann Ruhe
    port.asleep = False
    port.inbox.append(port.frame(0x0A, 1, 0, 4, 5, 55, 0x10))
    assert panel.poll(0)["battery"] == kludge.Battery(55, True)
    assert panel.battery().percent == 72
    port.inbox.append(port.frame(0x0A, 1, 0, 4, 2, 0))
    assert panel.poll(0) == {"online": False}
    port.inbox.append(b"\x13" + bytes(18) + b"\x99")  # falsche Prüfsumme
    assert panel.poll(0) == {}


@pytest.mark.parametrize("pid, identity, name", [(0x0148, kludge.IDENTITY, kludge.NAME), (0x0150, bytes((6, 0, 0, 0, 0, 0x2C)), "Royal Kludge Tastatur")])
def test_akku_in_der_app(start, pid, identity, name):  # noqa: F811
    port = demo.KludgeRadioSim(identity=identity)
    _, state, _, _ = start(*demo.kludge_radio_nodes(port, pid))
    found = wait(lambda: (s := state("royalkludge-funk")) and s["online"] and s["battery"] and s)
    assert found["name"] == name and found["battery"]["percent"] == 72 and found["link"] == "radio"
    assert found["configurable"] == (identity == kludge.IDENTITY)
    port.inbox.append(port.frame(0x0A, 1, 0, 4, 5, 71, 0))
    wait(lambda: state("royalkludge-funk")["battery"]["percent"] == 71)
    assert {data[1] for data in port.sent} == ({0x05, 0x4A, 0x44} if found["configurable"] else {0x05, 0x4A})


def test_licht_ueber_funk(monkeypatch):
    monkeypatch.setattr(kludge.RkRadio, "PATIENCE", 0.02)
    port = demo.KludgeRadioSim()
    before = port.profile
    panel = kludge.RkRadio(port, {})
    panel.start()
    controls = {c.key: c for c in panel.controls}
    assert "Lichtstudio" in panel.note and panel.leds() is None and "row" not in controls and not panel.dark()
    port.sent, port.deaf = [], 1  # der erste Teil kommt beim zweiten Mal an
    controls["effect"].write(6)
    assert controls["effect"].read() == 6 and [i for i in range(128) if port.profile[i] != before[i]] == [kludge.EFFECT]
    assert [data[3] for data in port.sent if data[1] == 4] == [0, *range(10)]
    controls["brightness"].write(5)
    assert controls["brightness"].read() == 5
    panel.hidden["dark"]({"off": True})
    assert panel.dark() and controls["effect"].read() == 0
    panel.hidden["dark"]({"off": False})
    assert not panel.dark() and controls["effect"].read() == 6
    port.deaf = 9
    with pytest.raises(PanelError, match="nicht angenommen"):
        controls["effect"].write(1)
    port.deaf, port.asleep = 0, True
    with pytest.raises(Asleep):
        controls["effect"].write(1)


def test_empfaenger_ohne_einstellungen_zeigt_nur_den_akku(monkeypatch):
    monkeypatch.setattr(kludge.RkRadio, "PATIENCE", 0.02)
    for profile in (b"", bytes(128)):  # keine Antwort, unbekannter Aufbau
        port = demo.KludgeRadioSim()
        port.profile = profile
        panel = kludge.RkRadio(port, {})
        panel.start()
        assert panel.controls == [] and panel.dark() is None and "nur den Akkustand" in panel.note
        assert not [data for data in port.sent if data[1] == 4]


def test_licht_ueber_funk_in_der_app(start):  # noqa: F811
    port = demo.KludgeRadioSim()
    manager, state, _, _ = start(*demo.kludge_radio_nodes(port, 0x0150))
    wait(lambda: (s := state("royalkludge-funk")) and s["configurable"])
    manager.submit("royalkludge-funk", "effect", 3)
    wait(lambda: port.profile[kludge.EFFECT] == 3 and state("royalkludge-funk")["settings"]["effect"] == 3)


def test_namen_ueber_bluetooth():
    assert brands.named("RK-M75 BT5.0") == brands.named("RK61") == "royalkludge"
    reply = {"data": [{"/org/bluez/hci0/dev_1": {
        "org.bluez.Device1": {"Connected": {"data": True}, "Alias": {"data": "RK-M75RGB"}, "Icon": {"data": "input-keyboard"},
                              "Modalias": {"data": "usb:v046DpB35Ad0011"}},  # so meldet sich eine echte, mit der Nummer von Logitech
        "org.bluez.Battery1": {"Percentage": {"data": 100}}}}]}
    battery, = power.parse_bluez(reply)
    assert (battery.vendor, battery.name, battery.kind, battery.pid, battery.percent) == ("royalkludge", kludge.NAME, "keyboard", 0, 100)
    assert not brands.named("Workstation 75") and brands.named("ROG Strix") == "asus"


# ---- Geführte Tastenprüfung ----

def test_eine_leuchte_geht_vor_und_das_ergebnis_gilt():
    panel, port = opened()
    panel.draw({keys.zone_of(0x1D): (1, 2, 3)})
    panel.hidden["lamp"](7)
    frame = port.sent[-1]
    assert frame[1] == kludge.FRAME and frame[8 + 21 : 8 + 24] == b"\xff\xff\xff" and sum(frame[8:]) == 766
    count = len(port.sent)
    panel.draw({keys.zone_of(0x1D): (4, 4, 4)})  # das Lichtstudio malt weiter, zu sehen ist die Prüfung
    assert len(port.sent) == count
    panel.hidden["lamp"](None)
    assert port.sent[-1][8 + 30 : 8 + 33] == b"\4\4\4"
    # Y sitzt in Wahrheit auf 16, unter 10 ist nichts
    panel.hidden["keymap"]({"16": keys.zone_of(0x1D), "10": 0, "200": 5, "3": 9999})
    assert panel.memory["keymap"] == {"16": keys.zone_of(0x1D), "10": 0}
    panel.draw({})
    assert port.sent[-1][8 + 48 : 8 + 51] == b"\4\4\4" and not any(port.sent[-1][8 + 30 : 8 + 33])
    assert panel.key_check()["checked"] == 2 and panel.key_check()["moved"] == 1
    panel.hidden["keymap"]({})
    assert "keymap" not in panel.memory and panel._lamps() == {led: keys.zone_of(usage) for usage, led in kludge.KEYS.items()}


def test_pruefung_kennt_jede_leuchte_genau_einmal():
    assert sorted(kludge.CHECK_FIRST + kludge.CHECK_REST) == list(range(126))
    assert kludge.CHECK_FIRST[:3] == [0, 12, 18] and {70, 76} <= set(kludge.CHECK_FIRST)


def test_pruefung_in_der_app(start):  # noqa: F811
    port = demo.KludgeSim()
    manager, state, ready, _ = start(*demo.kludge_nodes(port))
    ready(BOARD)
    manager.submit(BOARD, "lamp", 9)
    wait(lambda: port.of(kludge.FRAME) and port.of(kludge.FRAME)[-1][8 + 27] == 255)
    manager.submit(BOARD, "lamp", None)
    manager.submit(BOARD, "keymap", {"9": keys.zone_of(0x16)})
    wait(lambda: state(BOARD)["caps"]["key_check"]["checked"] == 1)
    assert manager.config.device(BOARD)["memory"]["keymap"] == {"9": keys.zone_of(0x16)}


# ---- Licht an und aus ----

def test_licht_aus_und_wieder_wie_vorher(start):  # noqa: F811
    port = demo.KludgeSim()
    manager, state, ready, send = start(*demo.kludge_nodes(port))
    assert ready(BOARD)["caps"]["switch"]
    manager.studio.change({"on": False})
    wait(lambda: not manager.studio.covers(BOARD))
    send(BOARD, "effect", 6)
    before = bytes(port.profile)
    manager.toggle_light(BOARD)
    wait(lambda: state(BOARD)["settings"]["dark"] and port.profile[10] == 0)
    manager.toggle_light(BOARD)
    wait(lambda: not state(BOARD)["settings"]["dark"])
    assert bytes(port.profile) == before
    # Von Hand auf „Aus“ gestellt: Einschalten nimmt den ersten Effekt
    send(BOARD, "effect", 0)
    assert state(BOARD)["settings"]["dark"]
    manager.toggle_light(BOARD)
    wait(lambda: port.profile[10] == 1)


def test_licht_aus_haelt_auch_das_lichtstudio_an(start):  # noqa: F811
    port = demo.KludgeSim()
    manager, state, ready, _ = start(*demo.kludge_nodes(port))
    ready(BOARD)
    manager.studio.change({"on": True})
    wait(lambda: port.of(kludge.FRAME))
    manager.toggle_light(BOARD)
    wait(lambda: state(BOARD)["settings"]["dark"])
    assert manager.studio.config["skip"] == [BOARD]
    time.sleep(0.4)
    count = len(port.of(kludge.FRAME))
    time.sleep(0.5)
    assert len(port.of(kludge.FRAME)) == count
    manager.toggle_light(BOARD)
    wait(lambda: len(port.of(kludge.FRAME)) > count and not state(BOARD)["settings"]["dark"])
    assert manager.studio.config["skip"] == [] and port.profile[10]
