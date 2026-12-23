"""Fehler der Logitech-Seite, jeder am Simulator nachgestellt."""

import time

import pytest

from desktopmanager.core import controls, demo, hidpp
from desktopmanager.core.config import Config, History
from desktopmanager.core.manager import Manager, _merge_system
from desktopmanager.core.power import SystemBattery

KEYBOARD, MOUSE = "logitech-g915", "logitech-b034"


def wait(check, seconds=6):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if result := check():
            return result
        time.sleep(0.01)
    raise AssertionError("Zeit abgelaufen")


class Rig:
    def __init__(self, nodes, prepare=lambda config: None):
        self.messages = []
        config = Config()
        prepare(config)
        self.manager = Manager(config, History(), scan=lambda: list(nodes), system=False,
                               message=lambda *m: self.messages.append(m))
        self.manager.start()

    def state(self, device_id):
        return next((s for s in self.manager.devices() if s["id"] == device_id), None)

    def ready(self, device_id):
        return wait(lambda: (s := self.state(device_id)) and s["configurable"] and s["online"] and s)

    def send(self, device_id, key, value):
        self.messages.clear()
        self.manager.submit(device_id, key, value)
        return wait(lambda: next((m for m in self.messages if m[:2] == (device_id, key)), None))[2]

    def unit(self):
        return next(u for w in self.manager.workers.values() for u in w.units.values())


@pytest.fixture
def start():
    rigs = []

    def run(*nodes, **more):
        rigs.append(Rig(nodes, **more))
        return rigs[-1]

    yield run
    for rig in rigs:
        rig.manager.stop()


def bolt(port):
    return demo.hidpp_node(port, hidpp.BOLT, "/dev/bolt", "Logitech USB Receiver")


def sent(port, feature, function):
    return [args for f, n, args in port.calls if (f, n) == (feature, function)]


def sim(table, **more):
    device = hidpp.HidppDevice(hidpp.Channel(port := demo.HidppSim(table, **more)), hidpp.DIRECT)
    device.discover()
    return device, port


def connection(pid, *, link=True):
    """Meldung des Empfängers (0x41): Gerät 2 ist da oder weg"""
    return bytes([0x10, 2, 0x41, 0x10, 0x02 if link else 0x42]) + pid.to_bytes(2, "little")


# ---- Regler ----

def test_lange_dpi_liste_geht_ueber_zwei_antworten():
    """Je Antwort 13 Byte Liste: Der siebte Wert ist zerschnitten (Bytes aus Solaars Test für 0x2202)."""
    pages = [bytes.fromhex("0000000064E0100084E02000C4E02000"), bytes.fromhex("000001E4E0400124E0400164E06001C4"), bytes(16)]
    device, _ = sim({(hidpp.DPI_EXTENDED, 2): lambda a: pages[a[2]]})
    values = controls._dpi_values(device, hidpp.DPI_EXTENDED, 2, 0, 3)
    assert values == [0x64, 0x74, 0x84, 0xA4, 0xC4, 0xE4, 0x124, 0x164, 0x1C4]


# ---- Suche und Laden ----

def test_stummer_empfaenger_wirft_die_maus_nicht_hinaus(start):
    port = demo.mx_master()
    answer, asked = port._register, []

    def mute(number, action, address, args):
        if address == 0xF1:
            asked.append(1)
        else:
            answer(number, action, address, args)

    port._register = mute
    rig = start(bolt(port))
    rig.ready(MOUSE)
    assert len(asked) == 1  # der Worker lief durch und wurde nicht neu gestartet


# ---- Akku ----

def test_akku_beim_laden_faellt_nicht_auf_null(start):
    """0x1000 nennt den Stand nur beim Entladen, sonst steht dort 0 (Linux, hid-logitech-hidpp.c)."""
    battery = [bytes([55, 50, 0])]
    port = demo.HidppSim({(hidpp.BATTERY_LEVEL, 0): lambda a: battery[0]}, name="MX Alt")
    rig = start(demo.hidpp_node(port, 0xB012, "/dev/a"))
    assert rig.ready("logitech-b012")["battery"]["percent"] == 55
    index = port.order.index(hidpp.BATTERY_LEVEL) + 1
    port.inbox.append(bytes([0x11, 0xFF, index, 0, 0, 0, 1]).ljust(20, b"\0"))
    state = wait(lambda: (s := rig.state("logitech-b012"))["battery"]["charging"] and s)
    assert state["battery"]["percent"] == 55
    port.inbox.append(bytes([0x11, 0xFF, index, 0, 0, 0, 3]).ljust(20, b"\0"))
    assert wait(lambda: (b := rig.state("logitech-b012")["battery"])["full"] and b)["percent"] == 100


def test_unbekannter_akkustand_beim_laden_bleibt_leer(start):
    port = demo.HidppSim({(hidpp.BATTERY_LEVEL, 0): bytes([0, 0, 1])}, name="MX Alt")
    assert start(demo.hidpp_node(port, 0xB012, "/dev/a")).ready("logitech-b012")["battery"] is None


def test_kernel_null_beim_laden_zaehlt_nicht():
    known = {"percent": 55, "charging": True, "full": False, "millivolt": None, "at": 0}
    devices = {"m": {"id": "m", "vendor": "logitech", "access": True, "online": True, "battery": dict(known)}}
    system = SystemBattery("b", "x", "logitech", "mouse", 0, True, False, 0xB012)
    _merge_system(devices, system, "m")
    assert devices["m"]["battery"] == known


def test_volles_headset():
    battery = hidpp.parse_adc(b"\x0f\xa0\x07")
    assert battery.full and not battery.charging and battery.percent == 100
    assert hidpp.parse_adc(b"\x0f\x00\x03").charging


# ---- Eine Funktion versagt ----

FAILING = [(hidpp.BATTERY_VOLTAGE, 0), (hidpp.HOSTS, 0), (hidpp.BRIGHTNESS, 0), (hidpp.BRIGHTNESS, 1),
           (hidpp.REPORT_RATE, 0), (hidpp.REPORT_RATE, 1), (hidpp.RGB_EFFECTS, 0), (hidpp.ONBOARD, 4), (hidpp.ONBOARD, 5),
           (hidpp.FIRMWARE, 0), (hidpp.DISABLE_KEYS, 3), (hidpp.M_KEYS, 1)]


@pytest.mark.parametrize("broken", FAILING)
def test_eine_kaputte_funktion_haelt_die_tastatur_nicht_auf(start, broken):
    port = demo.G915Sim()
    call = port._call
    port._call = lambda feature, function, args: 5 if (feature, function) == broken else call(feature, function, args)

    def prepare(config):
        config.device(KEYBOARD).update(disabled_keys=[57], g_keys={"enabled": True, "layer": 1, "map": {}},
                                       lighting={"source": "app", "effect": "static", "color": "#00ff00"})

    rig = start(*demo.g915_nodes(port), prepare=prepare)
    caps = rig.ready(KEYBOARD)["caps"]
    assert caps["g_keys"] == 5 and wait(lambda: port.diverted)
    if broken[0] != hidpp.RGB_EFFECTS:
        wait(lambda: port.zones.get(0, b"")[:4] == b"\x01\x00\xff\x00")


def test_ein_kaputter_regler_haelt_die_maus_nicht_auf(start):
    """Der Regler antwortet beim Bauen, danach nicht mehr."""
    port = demo.mx_master()
    read, count = port.table[hidpp.THUMB_WHEEL, 1], []

    def once(args):
        count.append(1)
        return read(args) if len(count) == 1 else 5

    port.table[hidpp.THUMB_WHEEL, 1] = once
    rig = start(bolt(port))
    state = rig.ready(MOUSE)
    assert "thumb_invert" not in [c["key"] for c in state["caps"]["controls"]] and state["settings"]["dpi"] == 1000


def test_kaputter_nachbar_macht_aus_erfolg_keinen_fehler(start):
    port = demo.mx_master()
    rig = start(bolt(port))
    rig.ready(MOUSE)
    port.table[hidpp.THUMB_WHEEL, 1] = 5
    assert rig.send(MOUSE, "smartshift", 20) == ""
    port.table[hidpp.DPI, 3](bytes([0, 0x07, 0xD0]))
    port.inbox.append(bytes([0x11, 2, port.order.index(hidpp.DPI) + 1, 0]).ljust(20, b"\0"))
    wait(lambda: rig.state(MOUSE)["settings"]["dpi"] == 2000)


# ---- Aufwachen ----

def lit(config):
    config.device(KEYBOARD)["lighting"] = {"source": "app", "effect": "static", "color": "#00ff00", "idle_minutes": 1}


def test_aufwachen_stellt_nur_einmal_wieder_her(start):
    """Empfänger (0x41) und Tastatur (0x1D4B) melden dasselbe Aufwachen kurz nacheinander."""
    port = demo.G915Sim()
    rig = start(*demo.g915_nodes(port), prepare=lit)
    rig.ready(KEYBOARD)
    wait(lambda: port.zones)
    time.sleep(0.2)
    port.calls.clear()
    index = port.ORDER.index(hidpp.WIRELESS_STATUS) + 1
    port.foreign.append(bytes([0x11, 1, index, 0, 1, 1, 1]).ljust(20, b"\0"))  # kommt mitten im Laden
    port.inbox.append(bytes([0x10, 1, 0x41, 0x0D, 0x01, 0x7C, 0x40]))
    wait(lambda: sent(port, hidpp.RGB_EFFECTS, 1))
    time.sleep(0.5)
    assert len(sent(port, hidpp.ONBOARD, 5)) == 4 and len(sent(port, hidpp.FIRMWARE, 0)) <= 3  # Nummer, Fassung und einmal alle Teile


def test_aufwachen_vergisst_dunkel_und_gedrueckte_tasten(start):
    port = demo.G915Sim()
    rig = start(*demo.g915_nodes(port), prepare=lit)
    rig.ready(KEYBOARD)
    unit = rig.unit()
    port.push(hidpp.RGB_EFFECTS, 1, b"\0")
    wait(lambda: unit.dim_at)
    unit.pressed = 2  # G2 war gedrückt, als die Tastatur wegging
    port.push(hidpp.WIRELESS_STATUS, 0, b"\1\1\1")
    wait(lambda: unit.dim_at is None)  # sonst geht das Licht mitten im Tippen aus
    assert unit.pressed == 0
    port.push(hidpp.RGB_EFFECTS, 1, b"\0")
    wait(lambda: unit.dim_at)
    unit.dim_at = time.monotonic()
    wait(lambda: unit.dimmed and port.zones[0][0] == 0)
    port.push(hidpp.WIRELESS_STATUS, 0, b"\1\1\1")
    wait(lambda: port.zones[0][0] == 1)
    port.push(hidpp.RGB_EFFECTS, 1, b"\0")
    wait(lambda: unit.dim_at)  # sonst bleibt das Licht in der nächsten Pause an


# ---- Host-Modus ----

def gaming_mouse():
    """Eine Maus, deren DPI im Host-Modus ein anderer Wert ist als im Profil."""
    mode, host_dpi = [1], [800]

    def set_mode(args):
        mode[0] = args[0]
        return b""

    def set_dpi(args):
        host_dpi[0] = int.from_bytes(args[1:3], "big")
        return b""

    port = demo.HidppSim({
        (hidpp.ONBOARD, 1): set_mode, (hidpp.ONBOARD, 2): lambda a: bytes(mode), (hidpp.ONBOARD, 4): b"\0\1",
        (hidpp.ONBOARD, 5): lambda a: b"\0\1\1" if a[3] == 0 else b"\xff\xff",
        (hidpp.DPI, 1): lambda a: b"\0" + bytes.fromhex("0064e06464000000"),
        (hidpp.DPI, 2): lambda a: b"\0" + (host_dpi[0] if mode[0] == 2 else 1600).to_bytes(2, "big") * 2,
        (hidpp.DPI, 3): set_dpi,
    }, name="PRO X")
    return port, mode, host_dpi


def test_gewaehlte_dpi_gelten_auch_wenn_das_profil_zufaellig_gleich_ist(start):
    port, mode, host_dpi = gaming_mouse()

    def prepare(config):
        config.device("logitech-c094").update(direct=True, controls={"dpi": 1600})

    rig = start(demo.hidpp_node(port, 0xC094, "/dev/kabel"), prepare=prepare)
    rig.ready("logitech-c094")
    wait(lambda: mode == [2] and host_dpi == [1600])
    wait(lambda: rig.state("logitech-c094")["settings"]["dpi"] == 1600)


def test_abtastrate_der_tastatur_ueberlebt_den_schlaf(start):
    port = demo.G915Sim()
    rig = start(*demo.g915_nodes(port), prepare=lit)
    rig.ready(KEYBOARD)
    wait(lambda: port.zones)
    assert rig.send(KEYBOARD, "rate", 250) == "" and port.rate == 4
    port.rate, port.host_mode = 1, False  # Schlaf: wieder das eigene Profil
    port.push(hidpp.WIRELESS_STATUS, 0, b"\1\1\1")
    wait(lambda: port.rate == 4)
    wait(lambda: rig.state(KEYBOARD)["settings"]["rate"] == 250)


def test_beenden_gibt_auch_nach_einem_fehler_frei(start):
    port = demo.G915Sim()
    rig = start(*demo.g915_nodes(port), prepare=lit)
    rig.ready(KEYBOARD)
    wait(lambda: port.zones and port.host_mode)
    call = port._call
    port._call = lambda feature, function, args: 5 if (feature, function) == (hidpp.RGB_EFFECTS, 5) else call(
        feature, function, args)
    rig.manager.stop()
    assert not port.host_mode


def test_m_tasten_ohne_auftrag_aendern_nichts(start):
    """Solange die App die G-Tasten nicht steuert, gehören auch M1 bis M3 der Tastatur."""
    port = demo.G915Sim()
    rig = start(*demo.g915_nodes(port))
    rig.ready(KEYBOARD)
    port.push(hidpp.M_KEYS, 0, b"\2")
    time.sleep(0.3)
    assert sent(port, hidpp.M_KEYS, 1) == [] and "g_keys" not in rig.manager.config.device(KEYBOARD)


# ---- Mehrere Geräte an einem Empfänger ----

class Hub(demo.SimPort):
    """Zwei Mäuse hinter einem Bolt-Empfänger"""

    def __init__(self, *devices):
        super().__init__()
        self.devices = devices
        for device in devices:
            device.inbox = self.inbox

    def write(self, frame):
        paired = frame[1] == hidpp.DIRECT and frame[2] == hidpp.GET_LONG_REGISTER
        number = frame[4] & 0x0F if paired else frame[1]
        next((d for d in self.devices if d.number == number), self.devices[0]).write(frame)


def test_zwei_gleiche_maeuse_sind_zwei_geraete(start):
    first, second = demo.mx_master(), demo.mx_master()
    second.number = 3
    rig = start(demo.hidpp_node(Hub(first, second), hidpp.BOLT, "/dev/bolt", "Logitech USB Receiver"))
    rig.ready(MOUSE)
    twin = rig.ready(MOUSE + "-3")
    assert twin["name"] == "Logitech MX Master 3S (3)"
    assert rig.send(MOUSE + "-3", "dpi", 1600) == ""
    assert sent(second, hidpp.DPI, 3) and not sent(first, hidpp.DPI, 3)
    assert rig.state(MOUSE)["settings"]["dpi"] == 1000
    assert "-3" not in "".join(rig.manager.config.data["aliases"].values())


def test_neues_geraet_auf_altem_platz_erbt_nichts(start):
    port = demo.mx_master()
    rig = start(bolt(port), prepare=lambda c: c.device(MOUSE).update(controls={"dpi": 1600}))
    rig.ready(MOUSE)
    wait(lambda: sent(port, hidpp.DPI, 3))
    port.calls.clear()
    port.pid, port.label = 0xB042, b"MX Master 4"
    port.table[hidpp.NAME, 0] = bytes([len(port.label)])
    port.table[hidpp.FIRMWARE, 0] = bytes(16)
    port.table[hidpp.DPI, 3](bytes([0, 0x03, 0xE8]))
    port.inbox.append(connection(0xB042))
    assert rig.ready("logitech-b042")["name"] == "Logitech MX Master 4"
    assert not rig.state(MOUSE)["online"] and sent(port, hidpp.DPI, 3) == []
    assert "nicht erreichbar" in rig.send(MOUSE, "dpi", 800)  # steht noch in der Liste


def test_frisch_gekoppeltes_geraet_erscheint_sofort(start):
    port = demo.mx_master()
    pairing, paired = port._pairing, []
    port._pairing = lambda part: pairing(part) if paired else None
    rig = start(bolt(port))
    wait(lambda: rig.manager.workers and next(iter(rig.manager.workers.values())).next_pairing)
    time.sleep(0.2)
    paired.append(1)
    port.inbox.append(connection(0xB034))
    rig.ready(MOUSE)


# ---- Profile und Rad ----

def test_werksprofile_wenn_der_speicher_leer_ist():
    """Leeres Verzeichnis im Speicher: Dann gelten die Profile im ROM (wie in Solaar)."""
    rom = [b"\x01\x01\x01\0", b"\x01\x02\x01\0", b"\xff\xff\xff\xff"]
    device, _ = sim({(hidpp.ONBOARD, 5): lambda a: rom[a[3] // 4] if a[0] == 1 else b"\xff\xff\xff\xff"})
    assert device.onboard_profiles() == [0x101, 0x102]


def test_rasterkraft_nennt_die_betriebsart():
    """Die MX Master 4 übernimmt die Kraft nur zusammen mit der Betriebsart (Solaar, ScrollRatchetTorque)."""
    port = demo.mx_master()
    device = hidpp.HidppDevice(hidpp.Channel(port), 2)
    device.discover()
    next(c for c in controls.build(device) if c.key == "wheel_force").write(40)
    assert sent(port, hidpp.SMART_SHIFT_2, 2)[-1][:3] == bytes([2, 0, 40])


# ---- Zwei gleiche Geräte ----

def exemplar(number, path, **more):
    port = demo.HidppSim({}, name="G502", **more)
    head = port.table[hidpp.FIRMWARE, 0]
    port.table[hidpp.FIRMWARE, 0] = head[:1] + bytes.fromhex(number) + head[5:]
    return demo.hidpp_node(port, 0xC08B, path)


def test_zwei_gleiche_geraete_bleiben_zwei(start):
    base = "logitech-c08b"
    first, second = exemplar("00000001", "/dev/a"), exemplar("00000002", "/dev/b")
    nodes = [first]
    rig = start(*nodes, prepare=lambda config: config.device(base).update(marke=1, profiles={"a": {}}, profile_write={"1": "00"}))
    rig.ready(base)
    rig.manager.scan_nodes = lambda: [first, second]
    rig.manager.rescan()
    twin = rig.ready(f"{base}-b2")
    config = rig.manager.config
    assert twin["name"].endswith(" (2)") and rig.state(base)["online"] and len(rig.manager.devices()) == 2
    assert config.data["units"] == {"00000002": f"{base}-b2"} and config.data["devices"][f"{base}-b2"] == {"marke": 1}

    again = start(exemplar("00000002", "/dev/b"), prepare=lambda c: c.data["units"].update(config.data["units"]))
    assert again.ready(f"{base}-b2")  # auch allein und nach einem Neustart


def test_dasselbe_geraet_an_zwei_knoten_bleibt_eines(start):
    rig = start(exemplar("00000001", "/dev/a"), exemplar("00000001", "/dev/b"))
    rig.ready("logitech-c08b")
    time.sleep(0.3)
    assert len(rig.manager.devices()) == 1 and not rig.manager.config.data["units"]


# ---- Helligkeit ----

def test_helligkeit_kommt_nach_dem_ruhezustand_zurueck(start):
    port = demo.G915Sim()
    rig = start(*demo.g915_nodes(port))
    rig.ready(KEYBOARD)
    assert rig.send(KEYBOARD, "brightness", 40) == "" and port.brightness == 40
    port.brightness = 100  # ohne Ruhezustand gilt, was die Tastatur sagt
    rig.unit().ready, rig.unit().next_check = False, 0
    wait(lambda: rig.state(KEYBOARD)["settings"]["brightness"] == 100)
    assert port.brightness == 100
    rig.manager.resumed_at = time.monotonic()
    rig.unit().ready, rig.unit().next_check = False, 0
    for worker in rig.manager.workers.values():
        worker.wake.set()
    wait(lambda: port.brightness == 40 and rig.state(KEYBOARD)["settings"]["brightness"] == 40)


# ---- Licht aus ----

def glowing(port):
    """Mit dem Aus-Effekt zeigt die G915 die zuletzt einzeln gesetzten Farben."""
    return port.zones[0][0] == 0 and any(any(color) for color in port.keys.values())


@pytest.mark.parametrize("way", ["schalter", "studio", "leerlauf"])
def test_licht_aus_macht_auch_eine_animation_dunkel(start, way):
    port = demo.G915Sim()
    rig = start(*demo.g915_nodes(port))
    rig.ready(KEYBOARD)
    if way == "leerlauf":
        rig.send(KEYBOARD, "lighting", {"source": "app", "effect": "static", "idle_minutes": 5})
    rig.manager.studio.change({"on": True})
    wait(lambda: port.frames > 5 and glowing(port))
    if way == "schalter":
        rig.manager.toggle_light(KEYBOARD)
    elif way == "studio":
        rig.manager.studio.change({"on": False})
    else:
        rig.unit().dim_at = time.monotonic()
    wait(lambda: not any(any(color) for color in port.keys.values()))
    time.sleep(0.3)
    assert not glowing(port)
