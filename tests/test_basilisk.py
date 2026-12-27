"""Basilisk V3 Pro: am Kabel, am Empfänger und über Bluetooth dieselbe Maus"""

import os
import select
import shutil
import socket
import struct
import subprocess
import threading
import time

import pytest

from desktopmanager.core import bluez, demo, power, razer, razer_ble
from desktopmanager.core.config import Config, History
from desktopmanager.core.lighting import EXTRA
from desktopmanager.core.manager import Manager, _merge_system
from desktopmanager.core.razer_ble import BlueDevice

MOUSE = "razer-basilisk-v3-pro"


def wait(check, seconds=6.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if found := check():
            return found
        time.sleep(0.02)
    raise AssertionError("Zeit um")


@pytest.fixture
def start():
    managers = []

    def run(*nodes):
        manager = Manager(Config(), History(), scan=lambda: list(nodes), system=False)
        managers.append(manager)
        manager.start()
        return manager, lambda: next((s for s in manager.devices() if s["id"] == MOUSE), None)

    yield run
    for manager in managers:
        manager.stop()


def blue():
    sim = demo.RazerBlueSim()
    return BlueDevice(sim.open(), razer_ble.MODELS[0x00AC], sleep=lambda s: None), sim


# ---- Kabel und Empfänger ----

@pytest.mark.parametrize("pid", [0x00AA, 0x00AB])
def test_abgelehnte_zone_sperrt_die_maus_nicht(pid, start):
    """Die echte Maus lehnt die Helligkeit für „alle LEDs“ ab. Bis 1.6.0 galt sie deshalb als getrennt."""
    _, state = start(demo.razer_node(demo.RazerSim(pid)))
    found = wait(lambda: (s := state()) and s["configurable"] and s)
    assert found["online"] and found["settings"]["brightness"] == 200
    assert found["firmware"] == "3.00.01"
    assert found.get("receiver_firmware", "") == ("2.00.00" if pid == 0x00AB else "")


def test_eine_zone_weniger_ist_kein_fehler_alle_abgelehnt_schon():
    port = demo.RazerSim(0x00AA)
    mouse = razer.RazerDevice(port, port.model, sleep=lambda s: None)
    port.missing = {10}
    mouse.set_brightness(90)
    assert mouse.brightness() == 90
    port.missing = {1, 4, 10}
    with pytest.raises(razer.RazerError):
        mouse.brightness()


def test_ohne_helligkeit_bleibt_der_rest_einstellbar(start):
    port = demo.RazerSim(0x00AA)
    port.missing = {1, 4, 10}
    _, state = start(demo.razer_node(port))
    found = wait(lambda: (s := state()) and s["configurable"] and s)
    assert "brightness" not in found["caps"] and found["settings"]["stages"] == [800, 1600, 3200]


def test_der_empfaenger_nennt_seine_version_auch_wenn_die_maus_schlaeft(start):
    port = demo.RazerSim(0x00AB)
    port.memory[7, 0] = b"\0\0"
    manager, state = start(demo.razer_node(port))
    found = wait(lambda: (s := state()) and s.get("receiver_firmware") and s)
    assert not found["online"] and found["receiver_firmware"] == "2.00.00"
    assert manager.receivers()[0]["firmware"] == "2.00.00"


# ---- Bluetooth ----

def test_bluetooth_liest_und_schreibt():
    mouse, sim = blue()
    assert mouse.battery().percent == 72 and not mouse.battery().charging
    assert mouse.stages() == ([800, 1600, 3200], 1)
    mouse.set_stages([400, 1600, 3200, 6400], 3)
    key, data = sim.writes[-1]
    assert key == b"\x0b\x04\1\0" and len(data) == 38
    assert data[:9] == bytes([4, 4, 1]) + struct.pack("<2H", 400, 400) + b"\0\0" and data[30:38] == bytes([5]) + struct.pack("<2H", 3200, 3200) + b"\0\0\0"
    assert mouse.stages() == ([400, 1600, 3200, 6400], 3)
    mouse.set_stages([900], 0)
    assert mouse.stages() == ([900], 0)
    assert mouse.brightness() == 0x54
    mouse.set_brightness(200)
    assert mouse.brightness() == 200
    idle, = mouse.controls()
    assert idle.read() == 5
    idle.write(10)
    assert sim.writes[-1] == (b"\5\4\0\0", b"\x58\2")


def test_tabelle_der_echten_maus_bleibt_beim_schreiben_gleich():
    """So antwortet eine echte Basilisk V3 Pro. Beim Umschalten der Stufe ändert sich nur das erste Byte."""
    mouse, sim = blue()
    real = bytes.fromhex("0505012c012c0100000258025802000003b004b0040000046009600900000 5c012c01200".replace(" ", ""))
    sim.memory[b"\x0b\4\1\0"] = real
    assert mouse.stages() == ([300, 600, 1200, 2400, 4800], 4)
    mouse.set_stages([300, 600, 1200, 2400, 4800], 3)
    assert sim.writes[-1][1] == b"\4" + real[1:] + b"\0\0"


def test_bluetooth_licht():
    mouse, sim = blue()
    light = {"effect": "static", "color": "#102030", "logo": "#ff0000"}
    mouse.show(light)
    assert sim.writes == [(b"\x10\3\0\x0a", b"\1\0\0\1\x10\x20\x30\0\0\0"), (b"\x10\3\0\4", b"\1\0\0\1\xff\0\0\0\0\0"),
                          (b"\x10\3\0\1", b"\1\0\0\1\x10\x20\x30\0\0\0")]
    mouse.show({**light, "effect": "off"})
    assert sim.writes[-1][1] == b"\1\0\0\1" + bytes(6)
    mouse.show({**light, "effect": "cycle", "zones": {"scroll": {"effect": "wave", "direction": 7}}})
    assert [data for _, data in sim.writes[-3:]] == [b"\3" + bytes(9), b"\3" + bytes(9), b"\4\2\x28" + bytes(7)]
    sim.stubborn = True  # bestätigen reicht nicht
    with pytest.raises(razer.RazerError, match="nicht übernommen"):
        mouse.show(light)


def test_bluetooth_im_lichtstudio():
    mouse, sim = blue()
    assert [led[0] for led in mouse.leds["list"]] == [EXTRA + i for i in range(13)]
    mouse.forget()
    colors = {EXTRA: (255, 0, 0), EXTRA + 1: (0, 255, 0)} | {EXTRA + i: (0, 0, 110) for i in range(2, 7)}
    mouse.frame(colors)
    assert {key[3]: data[4:7] for key, data in sim.writes} == {10: b"\0\0\x32", 4: b"\0\xff\0", 1: b"\xff\0\0"}
    mouse.frame(colors | {EXTRA: (9, 9, 9)})  # nur was sich ändert
    assert len(sim.writes) == 4
    assert mouse.restore() and [data for _, data in sim.writes[-3:]] == [b"\3" + bytes(9)] * 3
    assert not mouse.restore()


def test_bluetooth_licht_kommt_nach_dem_einschalten_wieder(start):
    sim = demo.RazerBlueSim()
    manager, state = start(demo.razer_blue_node(sim))
    wait(lambda: (s := state()) and s["configurable"])
    assert not [key for key, _ in sim.writes if key[0] == 0x10]  # nichts gewählt, nichts geschrieben
    manager.submit(MOUSE, "lighting", {"source": "app", "effect": "static", "color": "#00ff00"})
    green = b"\1\0\0\1\0\xff\0\0\0\0"
    wait(lambda: sim.memory[b"\x10\3\0\1"] == green)
    sim.asleep = True
    sim.listener.close()
    worker = next(w for w in manager.workers.values() if MOUSE in w.devices)
    worker.next_check = 0
    worker.wake.set()
    wait(lambda: not state()["online"])
    sim.memory |= {b"\x10\3\0" + bytes([led]): b"\3" + bytes(9) for led in (1, 4, 10)}
    sim.asleep, worker.next_check = False, 0
    worker.wake.set()
    wait(lambda: sim.memory[b"\x10\3\0\1"] == green and sim.memory[b"\x10\3\0\x0a"] == green)


@pytest.mark.parametrize("wired", [True, False])
def test_licht_aus_und_an_auch_unter_dem_lichtstudio(start, wired):
    sim = demo.RazerSim(0x00AA) if wired else demo.RazerBlueSim()
    manager, state = start(demo.razer_node(sim) if wired else demo.razer_blue_node(sim))
    levels = (lambda: {sim.memory[0x0F, 0x04][2]}) if wired else (lambda: {sim.memory[b"\x10\5\1" + bytes([led])][0] for led in (1, 4, 10)})
    wait(lambda: (s := state()) and s["configurable"])
    before = levels()
    try:
        manager.studio.change({"on": True})
        worker = next(w for w in manager.workers.values() if MOUSE in w.devices)
        wait(lambda: worker.painting)
        manager.toggle_light(MOUSE)
        wait(lambda: state()["settings"]["dark"] and not worker.painting)
        assert levels() == {0} and not manager.studio.covers(MOUSE)
        manager.toggle_light(MOUSE)
        wait(lambda: not state()["settings"]["dark"] and worker.painting)
        assert levels() == before
        manager.studio.change({"on": False})
        wait(lambda: not worker.painting)
        manager.toggle_light(MOUSE)
        wait(lambda: state()["settings"]["dark"])
        manager.studio.change({"on": True})  # das Studio malt nie im Dunkeln
        wait(lambda: worker.painting and not state()["settings"]["dark"])
        assert levels() == before
    finally:
        manager.studio.change({"on": False})


def test_eigene_senkrechte_aufloesung_bleibt():
    mouse, sim = blue()
    raw = bytearray(sim.memory[b"\x0b\4\1\0"])
    raw[5:7] = struct.pack("<H", 700)
    sim.memory[b"\x0b\4\1\0"] = bytes(raw)
    mouse.set_stages([800, 1600, 5000], 0)
    assert sim.writes[-1][1][3:7] == struct.pack("<2H", 800, 700)


def test_bluetooth_reisst_ab_und_kommt_wieder():
    mouse, sim = blue()
    mouse.battery()
    sim.listener.close()
    assert mouse.battery().percent == 72
    sim.asleep = True
    with pytest.raises(razer.Asleep):
        mouse.battery()
    sim.asleep = False
    assert mouse.battery().percent == 72


def test_eine_maus_auf_drei_wegen(start):
    port = demo.RazerSim(0x00AB)
    port.memory[7, 0] = b"\0\0"  # der Empfänger steckt, die Maus ist aber über Bluetooth verbunden
    sim = demo.RazerBlueSim()
    nodes = [demo.razer_node(port), demo.razer_blue_node(sim)]
    manager, state = start(*nodes)
    found = wait(lambda: (s := state()) and s["configurable"] and s)
    assert found["link"] == "bluetooth" and found["usb"] == "068e:00ac" and found["firmware"] == "3.00.01"
    assert [s["id"] for s in manager.devices()] == [MOUSE]
    manager.submit(MOUSE, "stage", 2)
    wait(lambda: state()["settings"]["stage"] == 2)
    manager.submit(MOUSE, "lighting", {"source": "app", "effect": "static", "color": "#00ff00"})
    wait(lambda: any(key == b"\x10\3\0\1" for key, _ in sim.writes))


def test_akku_von_linux_landet_bei_derselben_maus():
    reply = {"data": [{"/org/bluez/hci0/dev_1": {
        "org.bluez.Device1": {"Connected": {"data": True}, "Alias": {"data": "BSK V3 PRO"}, "Icon": {"data": "input-mouse"},
                              "Modalias": {"data": "usb:v068Ep00ACd0001"}},
        "org.bluez.Battery1": {"Percentage": {"data": 71}}}}]}
    battery, = power.parse_bluez(reply)
    assert (battery.vendor, battery.kind, battery.pid) == ("razer", "mouse", 0x00AC)
    from desktopmanager.core.workers import razer_id
    assert razer_id(battery) == MOUSE
    devices = {MOUSE: {"id": MOUSE, "vendor": "razer", "usb": "1532:00aa", "access": True, "battery": {"percent": 50, "charging": True}}}
    _merge_system(devices, battery, razer_id(battery))
    alone = {}
    _merge_system(alone, battery, razer_id(battery))
    assert alone[MOUSE]["name"] == "Razer Basilisk V3 Pro"
    assert list(devices) == [MOUSE] and devices[MOUSE]["battery"] == {"percent": 71, "charging": True}


# ---- D-Bus ----

def test_dbus_werte_hin_und_zurueck():
    signature = "ybnqiuxtdsoga{sv}a(yv)aay"
    values = [1, True, -2, 3, -4, 5, -6, 7, 0.5, "äh", "/a/b", "a{sv}", {"x": ("ay", b"\1\2"), "y": ("s", "z")}, [(1, ("q", 9))], [b"", b"abc"]]
    found, end = bluez.unpack(signature, bytes(data := bluez.pack(signature, values)))
    assert found == [*values[:12], {"x": b"\1\2", "y": "z"}, [(1, 9)], [b"", b"abc"]] and end == len(data)


class FakeBluez(threading.Thread):
    """Gibt sich an einem eigenen D-Bus als BlueZ aus. Geprüft wird damit auch, dass der echte Bus unsere Nachrichten annimmt."""

    def __init__(self, address):
        super().__init__(daemon=True)
        self.bus, self.sim, self.stop, self.resolved = bluez.Bus(address), demo.RazerBlueSim(), False, 0
        assert self.bus.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "RequestName", "su", "org.bluez", 0) == [1]

    def objects(self):
        self.resolved += 1
        root = "/org/bluez/hci0/dev_1"

        def mark(uuid):
            return {"org.bluez.GattCharacteristic1": {"UUID": ("s", uuid)}}

        return {root: {"org.bluez.Device1": {"Address": ("s", "AA:BB:CC:DD:EE:FF"), "Connected": ("b", True),
                                             "ServicesResolved": ("b", self.resolved > 1), "Modalias": ("s", "usb:v068Ep00ACd0100")}},
                root + "/service1/char1": mark(razer_ble.WRITE), root + "/service1/char2": mark(razer_ble.NOTIFY)}

    def run(self):
        while not self.stop:
            message = self.bus.receive(0.1)
            if not message or message[0] != bluez.CALL:
                continue
            _, head, body, _ = message
            answer, fds = self.answer(head, body)
            fields = {bluez.REPLY_TO: ("u", head[bluez.SERIAL]), bluez.DESTINATION: ("s", head[bluez.SENDER])}
            if not fds:
                self.bus.serial += 1
                self.bus.send(bluez.REPLY, fields, answer[0], answer[1])
                continue
            self.bus.serial += 1
            fields |= {bluez.SIGNATURE: ("g", answer[0]), bluez.FDS: ("u", 1)}
            content = bluez.pack(*answer)
            data = bluez.pack("yyyyuua(yv)", [ord("l"), bluez.REPLY, 0, 1, len(content), self.bus.serial, list(fields.items())])
            socket.send_fds(self.bus.socket, [bytes(data) + bytes(-len(data) % 8) + bytes(content)], fds)
            os.close(fds[0])

    def answer(self, head, body):
        match head[bluez.MEMBER]:
            case "GetManagedObjects":
                return ("a{oa{sa{sv}}}", [self.objects()]), []
            case "AcquireNotify":
                return ("hq", [0, 23]), [self.sim.listen(razer_ble.NOTIFY)]
            case "WriteValue":
                assert body[1] == {"type": "request"}
                self.sim.write(razer_ble.WRITE, body[0])
                return ("", []), []
        return ("ay", [b""]), []


@pytest.mark.skipif(not shutil.which("dbus-daemon"), reason="dbus-daemon fehlt")
@pytest.mark.parametrize("uniq", ["aa:bb:cc:dd:ee:ff", ""])
def test_ueber_einen_echten_dbus(uniq):
    daemon = subprocess.Popen(["dbus-daemon", "--session", "--nofork", "--print-address"], stdout=subprocess.PIPE, text=True)
    service = None
    try:
        assert select.select([daemon.stdout], [], [], 5)[0]
        address = daemon.stdout.readline().strip()
        service = FakeBluez(address)
        service.start()
        port = razer_ble.BluePort(lambda: bluez.Gatt(uniq, ((0x068E, 0x00AC),), address=address))
        mouse = BlueDevice(port, razer_ble.MODELS[0x00AC])
        assert mouse.battery().percent == 72 and mouse.firmware() == "3.00.01"
        mouse.set_stages([500, 1000], 1)
        assert mouse.stages() == ([500, 1000], 1)
        with pytest.raises(razer.RazerError, match="kennt diese"):
            port.ask(b"\x01\x82\0\0")
        service.sim.close()  # Maus weg
        assert mouse.battery().percent == 72
        port.close()
    finally:
        if service:
            service.stop = True
            service.join(2)
            service.bus.close()
        daemon.terminate()
        daemon.wait()


def test_kein_dbus():
    port = razer_ble.BluePort(lambda: bluez.Gatt("", (), address="unix:path=/gibt/es/nicht"))
    with pytest.raises(razer.Asleep):
        port.ask(b"\5\x81\0\1")


# ---- Zonen ----


def test_jede_zone_mit_eigenem_effekt(start):
    sim = demo.RazerSim(0x00AA)
    manager, now = start(demo.razer_node(sim))
    state = wait(lambda: (s := now()) and s["configurable"] and s)
    assert [z["key"] for z in state["caps"]["zones"]] == ["strip", "logo", "scroll"]
    sim.sent.clear()
    manager.submit(state["id"], "lighting", {"source": "app", "effect": "static", "color": "#0000ff", "logo": "#0000ff",
                                             "zones": {"strip": {"effect": "wave", "direction": 6}, "logo": {"color": "#ff0000"}}})
    wait(lambda: sum(r[6:8] == b"\x0f\2" for r in sim.sent) >= 3)
    shown = {r[9]: bytes(r[10:17]) for r in sim.sent if r[6:8] == b"\x0f\2"}
    assert shown[10][:2] == b"\4\2" and shown[4] == b"\1\0\0\1\xff\0\0" and shown[1] == b"\1\0\0\1\0\0\xff"
    manager.submit(state["id"], "zone_brightness", {"logo": 20})
    wait(lambda: any(r[6:8] == b"\x0f\4" for r in sim.sent))
    assert {r[9]: r[10] for r in sim.sent if r[6:8] == b"\x0f\4"} == {4: 20}


def test_atmen_mit_zwei_und_zufaelligen_farben():
    """Bytes wie im Treiber von OpenRazer, je Bauform"""
    light = {"effect": "breathe", "color": "#010203", "logo": "#010203", "color2": "#040506", "speed": 50, "direction": 1}
    for proto, both, chance in (("ext", b"\1\5\2\2\0\2\1\2\3\4\5\6", b"\1\5\2"), ("mouse", b"\1\5\3\2\1\2\3\4\5\6", b"\1\5\3\3"),
                                ("std", b"\3\2\1\2\3\4\5\6", b"\3\3")):
        for mode, wanted in (("dual", both), ("random", chance)):
            sim = demo.RazerSim(0x00AA)
            device = razer.RazerDevice(sim, razer.catalog()[0x00AA], sleep=lambda s: None)
            device._show_zone({"zone": "all", "led": 5, "proto": proto, "effects": {"breath": 31}}, {**light, "mode": mode}, 1)
            assert sim.sent[0][8:28] == wanted.ljust(20, b"\0")


def test_bluetooth_zonen():
    mouse, sim = blue()
    mouse.show({"effect": "static", "color": "#0000ff", "logo": "#0000ff", "zones": {"scroll": {"effect": "off"}, "strip": {"color": "#00ff00"}}})
    assert {key[3]: data[4:7] for key, data in sim.writes} == {10: b"\0\xff\0", 4: b"\0\0\xff", 1: b"\0\0\0"}
    mouse.set_zone_brightness("logo", 9)
    assert mouse.zone_brightness() == {"strip": 0x54, "logo": 9, "scroll": 0x54}
