"""Razer, SteelSeries, Saiggi und beyerdynamic: Fehler, die beim Durchsehen gegen die Quellen auffielen."""

import time

import pytest
from test_devices import start, wait  # noqa: F401

from desktopmanager.core import beyer, demo, razer, saiggi, steelseries


def device(pid):
    port = demo.RazerSim(pid)
    return razer.RazerDevice(port, port.model, sleep=lambda s: None), port


def frames(port):
    """Kennung, Größe, Klasse und Befehl, Daten ohne Nullen am Ende"""
    return [f"{r[1]:02x} {r[5]:02x} {r[6:8].hex()} {r[8:88].rstrip(bytes(1)).hex()}" for r in port.sent]


def light(effect, **extra):
    return {"effect": effect, "color": "#aabbcc", "logo": "#aabbcc", "speed": 70, "direction": 1, **extra}


# ---- Razer: Befehle je Modell, verglichen mit dem Treiber von OpenRazer ----

@pytest.mark.parametrize("pid, step, expected", [
    (0x0241, lambda d: d.firmware(), "ff 02 0081 "),  # Tastaturen nennen ihre Firmware nur unter FF
    (0x0290, lambda d: d.firmware(), "ff 02 0081 "),
    (0x006F, lambda d: d.firmware(), "3f 02 0081 "),
    (0x0086, lambda d: d._rate().read(), "ff 01 0085 "),
    (0x0086, lambda d: d._rate().write(500), "1f 01 0005 02"),
    (0x0044, lambda d: d._rate().read(), "ff 01 0085 "),
    (0x002F, lambda d: d.dpi(), "ff 07 0485 01"),
    (0x0099, lambda d: d.dpi(), "1f 07 0485 "),
    (0x0244, lambda d: d.show(light("breathe")), "3f 09 0f02 010502010001aabbcc"),
    (0x00A4, lambda d: d.show(light("wave")), "ff 06 0f02 0100040128"),
    (0x00B4, lambda d: next(c for c in d.controls() if c.key == "low_battery").write(15), "ff 01 0701 26"),
])
def test_razer_kennung(pid, step, expected):
    subject, port = device(pid)
    step(subject)
    assert frames(port) == [expected]


@pytest.mark.parametrize("pid", [0x0062, 0x0083, 0x0094, 0x0095, 0x009C, 0x00B4, 0x00B8, 0x00B9, 0x00D3, 0x00D4, 0x00E0])
def test_razer_mit_batterien(pid):
    """Mäuse mit AA-Batterien kennen die Frage nach dem Laden nicht."""
    subject, port = device(pid)
    del port.memory[7, 4]
    assert subject.battery().percent == 78 and not subject.battery().charging


# ---- Razer: Helligkeit ----

@pytest.mark.parametrize("pid, read, write", [
    (0x0F08, ["ff 03 0383 0105"], ["3f 03 0f04 010040"]),
    (0x0282, ["ff 03 0383 0105"], ["1f 03 0f04 010540"]),
    (0x026A, ["ff 02 0e84 01"], ["ff 02 0e04 0140"]),  # Book 13 zählt als Notebook
    (0x00F1, ["ff 03 0f84 010f"], ["ff 03 0f04 010040"]),
    (0x00D3, ["1f 03 0f84 01"], ["3f 03 0f04 010040"]),
    (0x0F1F, ["3f 03 0f84 011a"], [f"3f 03 0f04 01{led:02x}40" for led in range(0x1A, 0x20)]),  # sechs Kanäle
    (0x00A4, [], ["ff 03 0f04 010040"]),  # lässt sich nicht auslesen
    (0x0C04, [], ["3f 03 0f04 010040"]),
])
def test_razer_helligkeit(pid, read, write):
    subject, port = device(pid)
    subject.brightness()
    assert frames(port) == read
    port.sent.clear()
    subject.set_brightness(0x40)
    assert [f for f in frames(port) if " 0004 " not in f] == write
    assert subject.brightness() == 0x40


def test_razer_helligkeit_wird_gemerkt(start):  # noqa: F811
    """Eine Matte ohne auslesbare Helligkeit erscheint trotzdem und zeigt nach dem Neustart den letzten Wert."""
    mat, port = "razer-firefly-v2", demo.RazerSim(0x0C04)
    del port.memory[0x0F, 4], port.memory[3, 3]
    manager, _, ready, send = start(demo.razer_node(port))
    assert ready(mat)["settings"]["brightness"] == 255
    assert send(mat, "brightness", 70)["brightness"] == 70
    port.asleep = True
    assert "nicht erreichbar" in send(mat, "brightness", 90)
    manager.stop()
    port.asleep = False
    _, _, ready, _ = start(demo.razer_node(port))
    assert ready(mat)["settings"]["brightness"] == 70


@pytest.mark.parametrize("pid", [0x02A7, 0x02CF, 0x02EA])
def test_razer_licht_im_aktiven_profil(pid):
    """Die Huntsman V3 Pro zeigt nur, was im gerade gewählten Profil steht."""
    subject, port = device(pid)
    port.memory[5, 4] = b"\3"
    subject.show(light("static"))
    subject.set_brightness(0x40)
    assert frames(port) == ["1f 01 0584 ", "1f 09 0f02 030501000001aabbcc", "1f 01 0584 ", "1f 03 0f04 030540"]
    del port.memory[5, 4]
    port.sent.clear()
    subject.show(light("static"))
    assert frames(port)[-1] == "1f 09 0f02 010501000001aabbcc"


# ---- Razer: Zubehör und alte Geräte ----

@pytest.mark.parametrize("pid, wanted", [(0x0C04, True), (0x0F0D, True), (0x0F26, False), (0x00A4, False), (0x0099, False)])
def test_razer_zubehoer_braucht_treibermodus(pid, wanted):
    """Matten und Sockel zeigen eigene Farben erst im Treibermodus, andere dürfen ihn nicht bekommen."""
    subject, port = device(pid)
    subject.brightness()
    assert not any(" 0004 " in f for f in frames(port))  # Lesen stellt nichts um
    subject.show(light("cycle"))
    subject.set_brightness(9)
    assert frames(port).count("3f 02 0004 03") == 2 * wanted


def test_razer_orochi_2011_bekommt_keine_befehle():
    """Diese Maus hat ein eigenes Protokoll, die Befehle der anderen passen nicht."""
    assert not razer.catalog()[0x0013].configurable


def test_razer_verbindung():
    links = {pid: model.link for pid, model in razer.catalog().items()}
    assert {links[pid] for pid in (0x0083, 0x009C, 0x00B8, 0x00B9, 0x006F, 0x0072)} == {"radio"}
    assert links[0x0070] == links[0x0073] == "cable"


# ---- Razer im laufenden Betrieb ----

BASILISK = "razer-basilisk-v3-pro"


def test_razer_licht_bleibt_nach_fehlschlag(start):  # noqa: F811
    port = demo.RazerSim(0x00AB)
    manager, state, ready, send = start(demo.razer_node(port))
    ready(BASILISK)
    assert send(BASILISK, "lighting", light("static", source="app"))["lighting"]["effect"] == "static"
    port.asleep = True
    assert isinstance(send(BASILISK, "lighting", light("spectrum", source="app")), str)
    assert manager.config.device(BASILISK)["lighting"]["effect"] == "static"
    assert state(BASILISK)["settings"]["lighting"]["effect"] == "static"


def test_razer_faengt_sich_wieder(start, monkeypatch):  # noqa: F811
    """Drei Fehler beim Start dürfen das Gerät nicht bis zum Neustecken lahmlegen."""
    port = demo.RazerSim(0x00AB)
    stages = port.memory.pop((0x04, 0x06))
    manager, state, ready, _ = start(demo.razer_node(port))
    wait(lambda: state(BASILISK))
    worker = next(iter(manager.workers.values()))
    monkeypatch.setattr(worker, "INTERVAL", 0.3)

    def failed(count):
        worker.next_check = 0
        return worker.failures >= count

    wait(lambda: failed(3))
    assert wait(lambda: state(BASILISK)["error"])
    port.memory[0x04, 0x06] = stages
    worker.next_check = min(worker.next_check, time.monotonic() + 0.3)
    assert ready(BASILISK)["error"] == ""


def busy(port, monkeypatch):
    """Eine Maus in Bewegung: 1000 Meldungen je Sekunde"""
    began, seen = time.monotonic(), [0]

    def read(timeout):
        if (time.monotonic() - began) * 1000 <= seen[0]:
            if not timeout:
                return None
            time.sleep(0.001)
        seen[0] += 1
        return bytes(8)

    monkeypatch.setattr(port, "read", read)


@pytest.mark.parametrize("node", [
    lambda: demo.razer_node(demo.RazerSim(0x0084)),
    lambda: demo.steelseries_node(demo.SteelSeriesSim(0x1702)),
])
def test_bewegen_kostet_keine_rechenzeit(start, monkeypatch, node):  # noqa: F811
    node = node()
    busy(node.port, monkeypatch)
    manager, *_ = start(node)
    worker = wait(lambda: next(iter(manager.workers.values()), None))
    rounds, tick = [0], worker.tick

    def counted():
        rounds[0] += 1
        tick()

    worker.tick = counted
    time.sleep(1)
    assert 3 <= rounds[0] <= 20


# ---- SteelSeries: Kabel, Empfänger, aus und wieder an ----

AEROX = "steelseries-aerox-3-wireless"


def test_steelseries_kabel_und_empfaenger(start):  # noqa: F811
    """Am Kabel Geändertes gilt auch über den Empfänger, sonst schreibt der nächste Klick alte Stufen zurück."""
    radio, cable = demo.SteelSeriesSim(0x1838), demo.SteelSeriesSim(0x183A)
    nodes = [demo.steelseries_node(radio)]
    manager, state, ready, send = start(*nodes)
    assert ready(AEROX)["link"] == "radio"
    manager.scan_nodes = lambda: [demo.steelseries_node(cable, "/dev/demo11"), *nodes]
    manager.rescan()
    wait(lambda: state(AEROX)["link"] == "cable")
    ready(AEROX)
    assert send(AEROX, "stages", [500, 1500, 2500])["stages"] == [500, 1500, 2500]
    manager.scan_nodes = lambda: nodes
    manager.rescan()
    wait(lambda: state(AEROX)["link"] == "radio" and state(AEROX)["settings"]["stages"] == [500, 1500, 2500])
    assert send(AEROX, "stage", 1)["stages"] == [500, 1500, 2500]


def test_steelseries_ausgeschaltet(start):  # noqa: F811
    port = demo.SteelSeriesSim()
    manager, state, ready, send = start(demo.steelseries_node(port))
    ready(AEROX)
    port.asleep = True
    port.sent.clear()
    assert "schläft" in send(AEROX, "z1_color", "#ff8000")
    battery = bytes(port.profile["battery_level"]["command"])
    assert all(data.startswith(battery) for data in port.sent)
    assert "z1_color" not in manager.config.device(AEROX)["memory"] and not state(AEROX)["online"]
    port.asleep = False
    next(iter(manager.workers.values())).next_check = 0
    ready(AEROX)
    assert send(AEROX, "z1_color", "#ff8000")["z1_color"] == "#ff8000"


def test_steelseries_schlaf_wird_bemerkt(start):  # noqa: F811
    port = demo.SteelSeriesSim()
    manager, state, ready, _ = start(demo.steelseries_node(port))
    ready(AEROX)
    port.asleep = True
    worker = next(iter(manager.workers.values()))
    worker.next_check = 0
    wait(lambda: not state(AEROX)["online"])
    port.asleep = False
    wait(lambda: state(AEROX)["online"], 8)  # nicht erst nach fünf Minuten


# ---- Saiggi ----

SAIGGI = "saiggi-tm-025"


def test_saiggi_anderer_sensor(start, monkeypatch):  # noqa: F811
    """Welcher Sensor drinsteckt, meldet die Maus oft erst, wenn sie schon in der App steht."""
    port = demo.Tm025Sim()
    monkeypatch.setattr(port, "idle", lambda: None)
    _, state, ready, send = start(demo.saiggi_node(port))
    assert ready(SAIGGI)["caps"]["dpi"] == [100, 8000, 100]
    port.inbox.append(bytes([4, 1, 2, 1, 66, 0, 0, 0, 0, 0x06]))
    wait(lambda: state(SAIGGI)["caps"]["dpi"] == [100, 12800, 100])
    assert send(SAIGGI, "stages", [400, 12800])["stages"] == [400, 12800]


def test_saiggi_schlaf_wird_angezeigt(start):  # noqa: F811
    port = demo.Tm025Sim()
    manager, state, ready, _ = start(demo.saiggi_node(port))
    ready(SAIGGI)
    wait(lambda: state(SAIGGI)["battery"])
    port.asleep = True
    port.inbox.append(bytes([4, 0, 0, 0, 0, 0, 0, 0, 0, 0]))
    wait(lambda: not state(SAIGGI)["online"])
    next(iter(manager.workers.values())).next_check = 0
    time.sleep(0.4)
    now = state(SAIGGI)
    assert not now["online"] and now["battery"]["percent"] == 66 and now["settings"]["stage"] == 2
    port.asleep = False
    wait(lambda: state(SAIGGI)["online"])


def test_beyer_meldung_ohne_namen():
    """Der Adapter schickt den Namen nicht immer mit, die Meldung ist dann an Byte 1 zu erkennen."""
    assert beyer.linked(bytes([0x55, 0x6B, 1]).ljust(32, b"\0")) is False
    assert beyer.linked(bytes([0x55, 0x6B, 0]).ljust(32, b"\0")) is True
    assert beyer.linked(bytes([0x55, 0x10, 1]).ljust(32, b"\0")) is None
