"""Fehler der Logitech-Seite, jeder am Simulator nachgestellt."""

import time

import pytest

from desktopmanager.core import controls, demo, hidpp
from desktopmanager.core.config import Config, History
from desktopmanager.core.hid import VID_LOGITECH, Collection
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
