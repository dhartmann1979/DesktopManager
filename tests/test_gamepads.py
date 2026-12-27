"""Erkennung, Akku, Einstellungen und Live-Werte von Spielgeräten, mit nachgebauten Dateien des Kernels."""

import copy
import os
import queue
import socket
import struct
import threading
import time

import pytest

from desktopmanager.core import art, evdev, gamepads, inputs, wake
from desktopmanager.core.config import DEFAULTS
from desktopmanager.core.demo_gamepads import DEVICES, PAD_KEYS, SONY, SPACE, STICKS, USB, WHEEL, XBOX, block, fill

DUALSENSE, XPAD, G29, SPACEMOUSE = "pad-054c-0ce6-123456", "pad-045e-0b12", "pad-046d-c24f", "pad-256f-c63a-345678"
NOTHING = {"data": [{}]}


class Settings:
    def __init__(self):
        self.data = copy.deepcopy(DEFAULTS)
        self.saved = 0

    def save(self):
        self.saved += 1


class Rig:
    def __init__(self, root, devices=DEVICES, bluez=lambda: NOTHING):
        self.root, self.config = fill(root, devices), Settings()
        self.told, self.answers = [], []
        self.pads = gamepads.Gamepads(self.config, lambda: self.told.append(1), lambda *answer: self.answers.append(answer), lambda: True, root=root, bluez=bluez)
        self.pads.refresh()

    def pad(self, device_id):
        return next(pad for pad in self.pads.pads if pad.id == device_id)

    def order(self, *job, live=False):
        self.pads.submit(*job, live)
        self.pads._work(1)
        self.pads.refresh()
        return self.answers[-1][2]


@pytest.fixture
def rig(tmp_path):
    return Rig(tmp_path)


def only(tmp_path, *devices):
    return Rig(tmp_path, devices).pads.pads


# ---- Was zählt und was nicht ----


def test_nur_echte_spielgeraete_und_jedes_nur_einmal(rig):
    assert [(pad.name, pad.kind, pad.form, pad.link) for pad in rig.pads.pads] == [
        ("Sony DualSense", "gamepad", "dualsense", "bluetooth"),
        ("Microsoft Xbox Wireless Controller (Series X|S)", "gamepad", "xbox", "cable"),
        ("Logitech G29", "wheel", "wheel", "cable"),
        ("Thrustmaster HOTAS Warthog Joystick", "joystick", "joystick", "cable"),
        ("3Dconnexion SpaceMouse Wireless BT", "spacemouse", "spacemouse", "bluetooth")]


def test_virtuelle_eingaben_fallen_ueberall_weg(rig):
    names = {device.name for device in inputs.read(rig.root)}
    assert "spacenavd virtual keyboard" not in names and "Microsoft X-Box 360 pad 0" not in names
    assert "DualSense Wireless Controller" in names  # Bluetooth liegt zwar unter „virtual“, ist aber echt


@pytest.mark.parametrize("device", [
    block("HDA Intel PCH Headphone", 0, 0, 0, "/devices/pci0000:00/sound/card0", 5),
    block("Lenovo ThinkPad Thunderbolt 3 Dock USB Audio", 3, 0x17EF, 0x3083, f"{USB}/1-9/1-9:1.0/0003:17EF:3083.0001", 5, keys=(113, 114, 115, 164)),
    block("DELL Monitor Consumer Control", 3, 0x413C, 1, f"{USB}/1-9/1-9:1.0/0003:413C:0001.0001", 5, keys=(113, 114, 115), axes=(0x20,)),
    block("Gaming Keyboard System Control", 3, 0x1111, 1, f"{USB}/1-9/1-9:1.0/0003:1111:0001.0001", 5, keys=(0x120, 0x121, 0x122), axes=(0, 1)),
    block("Tastatur mit Drehrad", 3, 0x1111, 2, f"{USB}/1-9/1-9:1.0/0003:1111:0002.0001", 5, keys=(*range(1, 128), 0x120, 0x121), axes=(0, 1, 3)),
    block("Wacom Intuos Pen", 3, 0x056A, 0x374, f"{USB}/1-9/1-9:1.0/0003:056A:0374.0001", 5, keys=(320, 330, 331), axes=(0, 1, 24)),
    block("QEMU USB Tablet", 3, 0x0627, 1, f"{USB}/1-9/1-9:1.0/0003:0627:0001.0001", 5, keys=(272, 273, 274), axes=(0, 1)),
    block("CadMouse", 3, 0x256F, 0xC650, f"{USB}/1-9/1-9:1.0/0003:256F:C650.0001", 5, axes=range(6), keys=(0x100,)),
    block("Power Button", 0x19, 0, 1, "/devices/LNXSYSTM:00/LNXPWRBN:00", 5, keys=(116,)),
    block("Lenovo Motion Sensors", 3, 0x1111, 3, f"{USB}/1-9/1-9:1.0/0003:1111:0003.0001", 5, axes=range(6), props=0x40),
])
def test_keine_spielgeraete(tmp_path, device):
    assert only(tmp_path, device) == []


@pytest.mark.parametrize(("name", "keys", "axes", "kind", "form"), [
    ("Generic USB Gamepad", PAD_KEYS, STICKS, "gamepad", "gamepad"),
    ("ACME X-Box One pad", PAD_KEYS, STICKS, "gamepad", "xbox"),
    ("ACME Thing", PAD_KEYS, STICKS, "gamepad", "gamepad"),
    ("ACME Flight Thing", range(0x120, 0x12C), (0, 1, 5, 6), "joystick", "joystick"),
    ("ACME T.Flight HOTAS", range(0x120, 0x12C), (0, 1, 5, 6), "joystick", "hotas"),
    ("ACME Throttle Quadrant", range(0x120, 0x12C), (0, 1, 2, 3, 4), "throttle", "throttle"),
    ("ACME Rudder Pedals", (), (3, 4, 5), "pedals", "pedals"),
    ("ACME Racing Wheel", range(0x120, 0x12C), (0, 1, 2), "wheel", "wheel"),
    ("ACME Yoke", range(0x120, 0x12C), (0, 1, 2), "yoke", "yoke"),
    ("ACME Handbrake", (0x120, 0x121), (0,), "handbrake", "handbrake"),
    ("ACME Arcade Stick", range(0x120, 0x12C), (0, 1), "arcade", "arcade"),
])
def test_unbekannte_modelle_nach_namen_und_achsen(tmp_path, name, keys, axes, kind, form):
    pad, = only(tmp_path, block(name, 3, 0x1234, 0x5678, f"{USB}/1-9/1-9:1.0/0003:1234:5678.0001", 5, keys=keys, axes=axes))
    assert (pad.name, pad.kind, pad.form) == (name, kind, form)


def test_pedale_ohne_tasten_aus_der_liste(tmp_path):
    pad, = only(tmp_path, block("Thrustmaster TFRP", 3, 0x044F, 0xB679, f"{USB}/1-9/1-9:1.0/0003:044F:B679.0001", 5, axes=(0, 1, 2)))
    assert pad.kind == "pedals" and pad.name == "Thrustmaster TFRP Ruderpedale"


def test_zwei_gleiche_am_funkempfaenger_und_ein_joystick_mit_zwei_eingaengen(tmp_path):
    def dongle(n):
        return block("Xbox 360 Wireless Receiver", 3, 0x045E, 0x0719, f"{USB}/1-7/1-7:1.{n}", 60 + n, keys=PAD_KEYS, axes=STICKS)

    def stick(n):
        return block("VKB Gladiator", 3, 0x231D, 0x0200, f"{USB}/1-8/1-8:1.{n}/0003:231D:0200.000{n}", 70 + n, keys=range(0x120, 0x130), axes=(0, 1))
    for port in ("1-7", "1-8"):
        (tmp_path / f"sys{USB}/{port}").mkdir(parents=True)
        (tmp_path / f"sys{USB}/{port}/bMaxPower").write_text("100mA")
    assert [(pad.id, pad.link) for pad in only(tmp_path, dongle(0), dongle(2), stick(0), stick(1))] == [
        ("pad-045e-0719", "radio"), ("pad-045e-0719-2", "radio"), ("pad-231d-0200", "cable")]


def test_liste_nennt_nur_arten_und_bilder_die_es_gibt():
    models, ignored = gamepads.catalog()
    assert len(models) > 800 and not ignored & models.keys()
    for name, kind, form in models.values():
        assert kind in gamepads.KINDS and form not in ("chip", "") and name == name.strip()
    assert art.of("other", "", "") == "chip"


# ---- Akku ----


def test_akku_in_prozent_und_in_stufen(rig):
    battery = rig.pad(DUALSENSE).battery
    assert (battery["percent"], battery["charging"], battery["full"]) == (75, False, False) and "level" not in battery
    battery = rig.pad(XPAD).battery
    assert battery["level"] == "Hoch"  # das Gerät nennt keine Zahl, also zeigt auch niemand eine
    assert rig.pad(G29).battery is None and rig.pad(SPACEMOUSE).battery["percent"] == 64


@pytest.mark.parametrize(("files", "expected"), [
    ({"capacity": "0", "status": "Unknown"}, None), ({"capacity": "100", "status": "Full"}, (100, False, True)), ({"capacity": "40", "status": "Charging"}, (40, True, False)),
    ({"capacity_level": "Unknown", "status": "Unknown"}, None), ({"capacity": "50", "status": "Discharging", "present": "0"}, None)])
def test_sonderfaelle_des_kernels(tmp_path, files, expected):
    folder = tmp_path / "power_supply/x"
    folder.mkdir(parents=True)
    for name, text in files.items():
        (folder / name).write_text(text)
    battery = gamepads.kernel_battery(tmp_path)
    assert (battery and (battery["percent"], battery["charging"], battery["full"])) == expected


def test_akku_aus_meldungen_von_8bitdo():
    report = bytearray(34)
    report[0], report[14] = 4, 0x80 | 55
    assert (gamepads.eightbitdo(bytes(report))["percent"], gamepads.eightbitdo(bytes(report))["charging"]) == (55, True)
    report[14] = 101
    assert gamepads.eightbitdo(bytes(report)) is None and gamepads.eightbitdo(bytes(20)) is None
    report[0], report[14] = 9, 50
    assert gamepads.eightbitdo(bytes(report)) is None


def test_akku_von_bluez_nur_fuer_dieses_geraet_und_nicht_staendig(tmp_path):
    calls = []

    def bluez():
        calls.append(1)
        return {"data": [{"/a": {"org.bluez.Device1": {"Address": {"data": "E4:17:D8:00:00:01"}}, "org.bluez.Battery1": {"Percentage": {"data": 85}}},
                          "/b": {"org.bluez.Device1": {"Address": {"data": "E4:17:D8:00:00:02"}}, "org.bluez.Battery1": {"Percentage": {"data": 5}}}}]}
    rig = Rig(tmp_path, (block("8BitDo Pro 2", 5, 0x2DC8, 0x6006, "/devices/virtual/misc/uhid/0005:2DC8:6006.0001", 5, keys=PAD_KEYS, axes=STICKS, uniq="e4:17:d8:00:00:01"),), bluez)
    rig.pads.refresh()
    assert rig.pads.pads[0].battery["percent"] == 85 and len(calls) == 1


def test_stadia_controller(tmp_path):
    """Belegung aus SDL (testevdev.c). Direkt nach dem ersten Koppeln fehlt die Kennung, dann zählt der Name."""
    keys, axes = (114, 115, 164, *PAD_KEYS, *range(0x2C0, 0x2C4)), (0, 1, 2, 5, 9, 10, 0x10, 0x11)
    address = "d4:3a:2c:00:00:01"
    known = {"data": [{"/a": {"org.bluez.Device1": {"Address": {"data": address.upper()}}, "org.bluez.Battery1": {"Percentage": {"data": 87}}}}]}
    for number, (vid, pid) in enumerate(((0x18D1, 0x9400), (0, 0))):
        rig = Rig(tmp_path / str(number), (block("Stadia12AB-3c4d", 5, vid, pid, "/devices/virtual/misc/uhid/0005:18D1:9400.0001", 5, keys=keys, axes=axes,
                                                 forces=(0x50, 0x60), uniq=address),), lambda: known)
        rig.pads.refresh()
        [pad] = rig.pads.pads
        assert (pad.name, pad.form, pad.id, pad.battery["percent"]) == ("Google Stadia Controller", "stadia", "pad-18d1-9400-000001", 87)
        assert [label for _, label in gamepads.buttons(pad)][-6:] == ["L3", "R3", "Assistant", "Aufnahme", "R2", "L2"]
        assert {axis["code"]: axis["role"] for axis in gamepads.axes(pad)} == {0: "left", 1: "left", 2: "right", 5: "right", 9: "r2", 10: "l2", 0x10: "hat", 0x11: "hat"}
        assert len(pad.shake()) == 2
    [pad] = only(tmp_path / "usb", block("Google LLC Stadia Controller rev. A", 3, 0x18D1, 0x9400, f"{USB}/1-9/1-9:1.0/0003:18D1:9400.0002", 6, keys=keys, axes=axes))
    assert pad.battery is None and dict(pad.facts)["Akku"] == "nur über Bluetooth zu lesen"


# ---- Angaben, Achsen, Tasten ----


def test_alles_was_der_rechner_weiss(rig):
    facts = dict(rig.pad(DUALSENSE).facts)
    assert facts["Firmware"] == "0x0100008b" and facts["Treiber"] == "playstation" and "10 %" in facts["Akku"]
    facts = dict(rig.pad(G29).facts)
    assert facts["Abfrage laut USB"] == "bis 1000 Hz" and facts["Version laut USB"] == "89.00" and facts["Strombedarf laut USB"] == "100 mA"
    assert facts["Kraft-Effekte"] == "Zug, Rückstellung" and facts["Modus"] == "native: Logitech G29 Driving Force"
    assert "nur in Stufen" in dict(rig.pad(XPAD).facts)["Akku"]


def test_achsen_und_tasten_heissen_wie_auf_dem_geraet(rig):
    def names(device_id):
        return [label for _, label in gamepads.buttons(rig.pad(device_id))]
    assert names(DUALSENSE)[:4] == ["Kreuz", "Kreis", "Dreieck", "Quadrat"] and names(XPAD)[:5] == ["Teilen", "A", "B", "X", "Y"]
    assert names(G29)[0] == "1" and len(names(G29)) == 25 and names(SPACEMOUSE) == ["1", "2"]
    assert [axis["label"] for axis in gamepads.axes(rig.pad(G29))][:4] == ["Lenkung", "Kupplung", "Gas", "Bremse"]
    assert [axis["role"] for axis in gamepads.axes(rig.pad(DUALSENSE))] == ["left", "left", "l2", "right", "right", "r2", "hat", "hat"]


# ---- Einstellungen ----


def read(rig, folder, name):
    return (rig.root / f"sys{folder}/{name}").read_text()


def test_licht_und_spielerleuchten(rig):
    assert rig.pad(DUALSENSE).state()["settings"] == {"pad_color": "#0040ff", "pad_light": 100, "pad_player": 1}
    assert rig.order(DUALSENSE, "pad_color", "#ff8000") == ""
    assert read(rig, SONY, "leds/input43:rgb:indicator/multi_intensity") == "255 128 0"
    assert rig.order(DUALSENSE, "pad_player", 2) == ""
    assert [read(rig, SONY, f"leds/input43:white:player-{n}/brightness") for n in range(1, 6)] == list("01010")
    assert rig.pad(DUALSENSE).state()["settings"] == {"pad_color": "#ff8000", "pad_light": 100, "pad_player": 2}
    assert rig.config.data["pads"][DUALSENSE] == {"pad_color": "#ff8000", "pad_player": 2} and rig.config.saved == 2


def test_lenkrad(rig):
    assert rig.order(G29, "pad_range", 540, live=True) == "" and read(rig, WHEEL, "range") == "540" and rig.config.saved == 0
    assert rig.order(G29, "pad_gain", 50) == "" and read(rig, WHEEL, "gain") == "32768" and rig.config.saved == 1
    assert rig.order(G29, "pad_range", 5000) == "" and read(rig, WHEEL, "range") == "900"
    assert rig.order(G29, "pad_combine", 7) != ""
    assert rig.order(G29, "pad_gibt_es_nicht", 1) == "Diese Einstellung gibt es gerade nicht."


def test_werte_gelten_wieder_nach_dem_anstecken(rig):
    rig.order(XPAD, "pad_logo", 5)
    light = rig.root / f"sys{XBOX}/leds/gip0.0:white:status/brightness"
    light.write_text("20")
    rig.pads.refresh()
    assert light.read_text() == "20"  # solange es steckt, darf auch ein anderes Programm etwas ändern
    listing = rig.root / "proc/bus/input/devices"
    before = listing.read_text()
    listing.write_text("")
    rig.pads.refresh()
    listing.write_text(before)
    rig.pads.refresh()
    assert light.read_text() == "5"


@pytest.mark.skipif(os.geteuid() == 0, reason="root darf alles schreiben")
def test_ohne_recht_steht_der_name_unter_gesperrt(rig):
    (rig.root / f"sys{WHEEL}/range").chmod(0o444)
    rig.pads.refresh()
    assert "Lenkwinkel" in rig.pad(G29).locked


def test_ohne_recht_steht_der_name_unter_gesperrt_nachgestellt(rig, monkeypatch):
    allowed = os.access
    monkeypatch.setattr(gamepads.os, "access", lambda path, mode: "range" not in str(path) and allowed(path, mode))
    rig.pads.refresh()
    state = rig.pad(G29).state()
    assert state["caps"]["locked"] == ["Lenkwinkel"] and "pad_range" not in state["settings"]


def test_leuchtring_der_xbox_360(tmp_path):
    folder = f"{USB}/1-6"
    for name, text in {"bMaxPower": "500mA", "leds/xpad0/brightness": "3", "leds/xpad0/max_brightness": "255"}.items():
        path = tmp_path / f"sys{folder}/{name}"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    place = tmp_path / f"sys{folder}/1-6:1.0"
    place.mkdir(parents=True)
    (place / "driver").symlink_to("/sys/bus/usb/drivers/xpad")
    pad, = only(tmp_path, block("Microsoft X-Box 360 pad", 3, 0x045E, 0x028E, f"{folder}/1-6:1.0", 5, keys=PAD_KEYS, axes=STICKS, forces=(0x50,)))
    assert pad.state()["settings"] == {"pad_ring": 7} and pad.battery is None


# ---- In der Liste ----


def test_eintraege_die_nur_anzeigen_weichen(rig):
    def entry(name, configurable, usb):
        return {"id": name, "vendor": "logitech", "kind": "other", "name": "G29", "usb": usb, "configurable": configurable, "battery": None, "caps": {"controls": [1]}, "settings": {"a": 1}}
    devices = {"logitech-c24f": entry("logitech-c24f", False, "046d:c24f"), "logitech-c08b": entry("logitech-c08b", True, "046d:c08b")}
    owners = gamepads.merge(devices, rig.pads.pads)
    assert "logitech-c24f" not in devices and "logitech-c08b" in devices and owners[G29] == G29
    devices = {"logitech-c24f": entry("logitech-c24f", True, "046d:c24f")}
    owners = gamepads.merge(devices, rig.pads.pads)
    wheel = devices["logitech-c24f"]
    assert owners["logitech-c24f"] == G29 and G29 not in devices
    assert wheel["kind"] == "wheel" and wheel["settings"]["a"] == 1 and wheel["settings"]["pad_range"] == 900 and len(wheel["caps"]["controls"]) == 8


def test_zwei_gleiche_bleiben_zwei(tmp_path):
    def pad(n):
        return block("DualSense Wireless Controller", 5, 0x054C, 0x0CE6, f"/devices/virtual/misc/uhid/0005:054C:0CE6.000{n}", 50 + n, keys=PAD_KEYS, axes=STICKS, uniq=f"a0:ab:51:00:00:0{n}")
    devices = {}
    gamepads.merge(devices, only(tmp_path, pad(1), pad(2)))
    assert len(devices) == 2


# ---- Schlafen und aufwachen ----


def test_thread_schlaeft_bis_der_kernel_etwas_meldet(tmp_path):
    rig = Rig(tmp_path)
    rig.pads.watched = lambda: False
    rounds = queue.Queue()
    find = rig.pads.find
    rig.pads.find = lambda: rounds.put(1) or find()
    rig.pads.start()
    rounds.get(timeout=5)
    with pytest.raises(queue.Empty):
        rounds.get(timeout=0.5)
    rig.pads.look(0.05)
    rounds.get(timeout=5)
    rig.pads.stop()
    assert not rig.pads.is_alive()


def test_meldung_des_kernels():
    plug = b"add@/devices/x/input/input43\0ACTION=add\0SUBSYSTEM=input\0NAME=\"DualSense\"\0"
    assert [kind for kind, _ in wake._meaning(plug)] == ["input"]
    assert wake._meaning(b"add@/devices/x/input/input43/event43\0ACTION=add\0SUBSYSTEM=input\0DEVNAME=input/event43\0") == []


# ---- Live ----


@pytest.fixture
def wire(monkeypatch):
    """Ein Eingang als Rohr: Der Test schreibt Meldungen hinein, die Klasse liest sie."""
    out, into = os.pipe2(os.O_NONBLOCK)
    state = {"axes": {0: (128, 0, 255, 0, 15, 0)}, "keys": {0x130}}
    monkeypatch.setattr(evdev.os, "open", lambda *_: out)

    def ioctl(fd, request, data, *_):
        number = request & 0xFF
        if number == 0x18:
            bits = bytearray(len(data))
            for key in state["keys"]:
                bits[key // 8] |= 1 << key % 8
            return bytes(bits)
        return struct.pack("6i", *state["axes"][number - 0x40])
    monkeypatch.setattr(evdev.fcntl, "ioctl", ioctl)
    yield state, lambda *events: os.write(into, b"".join(evdev.EVENT.pack(*event) for event in events))
    os.close(into)


def test_live_werte_und_rate(wire):
    _, send = wire
    node = evdev.Node("x", [0])
    assert node.axes[0].value == 128 and node.keys == {0x130} and not node.poll() and node.rate == 0
    send((0, 0, 3, 0, 200), (0, 0, 1, 0x131, 1), (0, 0, 1, 0x130, 0), (0, 0, 0, 0, 0))
    assert node.poll() and node.axes[0].value == 200 and node.keys == {0x131}
    for turn in range(60):
        send((10, turn * 4000, 3, 0, turn), (10, turn * 4000, 0, 0, 0))
    node.poll()
    assert node.rate == 250
    node.close()


def test_live_liest_nach_verlorenen_meldungen_neu(wire):
    state, send = wire
    node = evdev.Node("x", [0])
    state["axes"][0], state["keys"] = (77, 0, 255, 0, 0, 0), {0x133}
    send((0, 0, 0, 3, 0), (0, 0, 3, 0, 1), (0, 0, 0, 0, 0))
    assert node.poll() and node.axes[0].value == 77 and node.keys == {0x133}
    node.close()


def test_wege_einer_3d_maus_kehren_zur_mitte_zurueck(wire):
    _, send = wire
    node = evdev.Node("x", [], [0, 1])
    send((0, 0, 2, 1, -120), (0, 0, 0, 0, 0))
    assert node.poll() and node.axes[1].value == -120
    node._moved = time.monotonic() - 1
    assert node.poll() and node.axes[1].value == 0
    node.close()


def test_3d_maus_ueber_spacenavd(rig):
    path = rig.root / evdev.SPACENAV
    path.parent.mkdir()
    server = socket.socket(socket.AF_UNIX)
    server.bind(str(path))
    server.listen()
    threads = []
    threading.Thread(target=lambda: threads.append(server.accept()[0])).start()
    reader = rig.pads.open(SPACEMOUSE)
    while not threads:
        time.sleep(0.01)
    data = struct.pack("8i", 0, 10, -20, 30, 1, 2, 3, 16) + struct.pack("8i", 1, 1, 0, 0, 0, 0, 0, 0)
    threads[0].send(data[:40])
    threads[0].send(data[40:])
    end = time.monotonic() + 2
    while not reader.keys and time.monotonic() < end:
        reader.poll()
    assert [reader.axes[code].value for code in range(6)] == [10, -20, 30, 1, 2, 3] and reader.keys == {0x101}
    threads[0].close()
    with pytest.raises(OSError, match="spacenavd"):
        reader.poll()
    reader.close()
    server.close()


def test_vibration_schickt_eine_begrenzte_wirkung(tmp_path, monkeypatch):
    file = tmp_path / "event"
    file.write_bytes(b"")
    orders = []

    def ioctl(fd, request, data, *_):
        orders.append((request & 0xFF, request >> 16 & 0x3FFF, bytes(data) if isinstance(data, bytearray) else data))
        if isinstance(data, bytearray):
            struct.pack_into("h", data, 2, 3)
    monkeypatch.setattr(evdev.fcntl, "ioctl", ioctl)
    evdev.shake(str(file), strong=50, milliseconds=10)
    number, size, effect = orders[0]
    assert (number, size) == (0x80, 48)  # struct ff_effect auf 64-Bit-Systemen
    assert struct.unpack_from("HhHHHHH", effect) == (0x50, -1, 0x4000, 0, 0, 10, 0) and struct.unpack_from("2H", effect, 16) == (32768, 0)
    assert orders[1][0] == 0x81 and orders[1][2] == 3
    played = [event[2:] for event in evdev.EVENT.iter_unpack(file.read_bytes())]
    assert played == [(0x15, 3, 1), (0x15, 3, 0)]


def test_ordner_im_nachbau_passen_zu_den_geraeten():
    assert all(any(folder in device for device in DEVICES) for folder in (SONY, XBOX, WHEEL, SPACE))
