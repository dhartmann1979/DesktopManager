"""Nachgebaute Geräte auf Byte-Ebene: für ``--demo`` und für die Tests."""

from __future__ import annotations

import colorsys
import time
from collections import deque
from dataclasses import dataclass, field

from . import hidpp
from .hid import VID_LOGITECH, VID_RAPOO, Collection, HidError, HidNode
from .keys import key_zones


class SimPort:
    """Gemeinsames Verhalten: Meldungen kommen aus einer Warteschlange."""

    def __init__(self) -> None:
        self.inbox: deque[bytes] = deque()
        self.closed = False
        self.gone = False

    def read(self, timeout: float) -> bytes | None:
        if self.gone:
            raise HidError(19, "Gerät getrennt")
        if not self.inbox:
            self.idle()
        if not self.inbox and timeout > 0:
            time.sleep(min(timeout, 0.05))
        return self.inbox.popleft() if self.inbox else None

    def idle(self) -> None: ...

    def close(self) -> None:
        self.closed = True


class RapooSim(SimPort):
    """Eine Maus der 4K-Serie (Report 0xBA) oder der N54-Serie (Report 0x06)."""

    def __init__(self, *, n54: bool = False, generation_b: bool = True, percent: int = 73, drop: tuple[int, ...] = ()):
        super().__init__()
        self.n54 = n54
        self.high = 0xB0 if generation_b and not n54 else 0xA0
        self.percent = percent
        self.charging = False
        self.asleep = False
        self.drop = set(drop)  # Nummern der Rahmen, die der Empfänger verschluckt
        self.frames: list[bytes] = []
        self.writes: list[tuple[int, bytes]] = []
        self.answer = b"\0" * 32
        self.busy = 0
        self.next_push = 0.0
        self.memory = bytearray(0x2600)
        for profile in range(8):
            self._factory(0x600 + 0x400 * profile, generation_b)

    def _factory(self, base: int, generation_b: bool) -> None:
        def put(offset: int, data: bytes) -> None:
            self.memory[base + offset : base + offset + len(data)] = data

        slots = {0x00: "03000100", 0x04: "03000400", 0x08: "03000200", 0x0C: "08000500", 0x10: "08000600",
                 0x14: "03001000", 0x18: "03000800", 0x1C: "07000800", 0x20: "07000800", 0x24: "0bff00ff",
                 0x28: "0bff00ff", 0x34: "0a000000"}
        for offset, data in slots.items():
            put(offset, bytes.fromhex(data))
        stages = b"".join(v.to_bytes(2, "little") for v in (800, 1600, 2400, 3200, 5000, 12000, 26000))
        put(0x280, bytes([0x01 if self.n54 else 0x82, 3 if self.n54 else 0, 0x01, 0, 1, 1, 0, 0]))
        put(0x288, stages + bytes([4, 0, 1, 0, 0, 0]))
        flags = 0b11 if not self.n54 else 0
        put(0x2C0, bytes([4, 6, 10, flags, 0, 0, 1, 0]) + stages + bytes([4, 0]))
        put(0x2D8, bytes([0, 1, 0, 0]))

    # ---- Schnittstelle wie HidrawPort ----

    def set_output(self, frame: bytes) -> None:
        assert not self.n54 and frame[0] == 0xBA and len(frame) == 32
        self._frame(frame)

    def write(self, frame: bytes) -> None:
        assert self.n54 and frame[0] == 0x06 and len(frame) == 33
        self._frame(frame)

    def _frame(self, frame: bytes) -> None:
        if self.gone:
            raise HidError(19, "Gerät getrennt")
        number = len(self.frames)
        self.frames.append(frame)
        if number in self.drop:
            return
        command, args = frame[2], frame[3:]
        self.busy = 1 if not self.asleep else 10**9
        if command == self.high | 4:
            address = int.from_bytes(args[1:5], "little")
            self._reply(b"\x01\0\0\0" + self.memory[address : address + args[0]])
        elif command == self.high | 5:
            address, data = int.from_bytes(args[1:5], "little"), args[5 : 5 + args[0]]
            self.memory[address : address + len(data)] = data
            self.writes.append((address, bytes(data)))
            self._reply(b"\x01")
        elif command == self.high | 0xA and not self.n54:
            self._reply(bytes([1, 2 if self.charging else 1, self.percent]))
        elif command == self.high | 3:
            self._reply(b"\x01" + (145).to_bytes(4, "little"))
        else:
            self.busy = 0
            self._reply(b"\0")

    def _reply(self, data: bytes) -> None:
        self.answer = bytes(data).ljust(31, b"\0")

    def _get(self) -> bytes:
        if self.busy:
            self.busy -= 1
            return b"\x02".ljust(31, b"\0")
        return self.answer

    def get_input(self, report_id: int, length: int) -> bytes:
        return b"\xba" + self._get()

    def get_feature(self, report_id: int, length: int) -> bytes:
        return b"\x08" + self._get()

    def idle(self) -> None:
        if time.monotonic() < self.next_push:
            return
        self.next_push = time.monotonic() + 3
        if self.n54:
            report = bytearray(16)
            report[0], report[1], report[8] = 0x07, 2 if self.charging else 1, self.percent
            report[12] = self.memory[0x10C]
            self.inbox.append(bytes(report))
        else:
            self.inbox.append(bytes([0xBB, 0, 0, not self.asleep, 0, 2 if self.charging else 1, self.percent, 0, 0]))


class G915Sim(SimPort):
    """Eine G915 hinter einem Empfänger (Gerätenummer 1)."""

    ORDER = (hidpp.NAME, hidpp.FIRMWARE, hidpp.BATTERY_VOLTAGE, hidpp.HOSTS, hidpp.WIRELESS_STATUS, hidpp.DISABLE_KEYS,
             hidpp.G_KEYS, hidpp.M_KEYS, hidpp.BRIGHTNESS, hidpp.REPORT_RATE, hidpp.RGB_EFFECTS, hidpp.PER_KEY,
             hidpp.ONBOARD)
    LABEL = b"G915 KEYBOARD"

    def __init__(self, *, number: int = 1, millivolt: int = 4021):
        super().__init__()
        self.number = number
        self.millivolt = millivolt
        self.online = True
        self.host_mode = False
        self.profile = 1
        self.rate = 1
        self.brightness = 100
        self.diverted = False
        self.m_leds = 1
        self.disabled: set[int] = set()
        self.zones: dict[int, bytes] = {}
        self.keys: dict[int, bytes] = {}
        self.controlled = False
        self.calls: list[tuple[int, int, bytes]] = []
        self.foreign: list[bytes] = []  # Meldungen, die vor der nächsten Antwort kommen

    def write(self, frame: bytes) -> None:
        if self.gone:
            raise HidError(19, "Gerät getrennt")
        assert frame[0] == 0x11 and len(frame) == 20
        self.inbox.extend(self.foreign)
        self.foreign.clear()
        number, index, function, software = frame[1], frame[2], frame[3] >> 4, frame[3] & 0x0F
        if number != self.number:
            return
        if not self.online:
            self.inbox.append(bytes([0x10, number, 0x8F, index, frame[3], 0x09, 0]))
            return
        result = self._root(function, frame[4:]) if index == 0 else self._call(self.ORDER[index - 1], function, frame[4:])
        if isinstance(result, int):
            self.inbox.append(bytes([0x11, number, 0xFF, index, frame[3], result]).ljust(20, b"\0"))
        else:
            self.inbox.append((bytes([0x11, number, index, function << 4 | software]) + result).ljust(20, b"\0"))

    def _root(self, function: int, args: bytes) -> bytes:
        if function == 1:
            return bytes([4, 5, args[2]])
        feature = int.from_bytes(args[:2], "big")
        return bytes([self.ORDER.index(feature) + 1 if feature in self.ORDER else 0])

    def _call(self, feature: int, function: int, args: bytes) -> bytes | int:
        self.calls.append((feature, function, bytes(args)))
        match feature, function:
            case hidpp.NAME, 0:
                return bytes([len(self.LABEL)])
            case hidpp.NAME, 1:
                return self.LABEL[args[0] : args[0] + 16]
            case hidpp.NAME, 2:
                return b"\0"
            case hidpp.FIRMWARE, 0:
                return b"\1"
            case hidpp.FIRMWARE, 1:
                return b"\0MPK\x18\x02\0\x18"
            case hidpp.BATTERY_VOLTAGE, 0:
                return self.millivolt.to_bytes(2, "big") + b"\0"
            case hidpp.HOSTS, 0:
                return b"\x02\0"
            case hidpp.DISABLE_KEYS, 1:
                self.disabled |= {b for b in args if b}
                return b""
            case hidpp.DISABLE_KEYS, 3:
                self.disabled.clear()
                return b""
            case hidpp.G_KEYS, 2:
                self.diverted = bool(args[0])
                return b""
            case hidpp.M_KEYS, 1:
                self.m_leds = args[0]
                return b""
            case hidpp.BRIGHTNESS, 0:
                return (100).to_bytes(2, "big") + b"\0\0\0\0"
            case hidpp.BRIGHTNESS, 1:
                return self.brightness.to_bytes(2, "big")
            case hidpp.BRIGHTNESS, 2:
                self.brightness = int.from_bytes(args[:2], "big")
                return b""
            case hidpp.REPORT_RATE, 0:
                return bytes([0b10001011])
            case hidpp.REPORT_RATE, 1:
                return bytes([self.rate])
            case hidpp.REPORT_RATE, 2:
                if not self.host_mode:
                    return 5
                self.rate = args[0]
                return b""
            case hidpp.RGB_EFFECTS, _:
                return self._rgb(function, args)
            case hidpp.PER_KEY, 6:
                for zone in args[3:]:
                    if zone:
                        self.keys[zone] = bytes(args[:3])
                return b""
            case hidpp.PER_KEY, 7:
                return b""
            case hidpp.ONBOARD, 1:
                self.host_mode = args[0] == 2
                return b""
            case hidpp.ONBOARD, 2:
                return bytes([2 if self.host_mode else 1])
            case hidpp.ONBOARD, 3:
                self.profile = int.from_bytes(args[:2], "big")
                return b""
            case hidpp.ONBOARD, 4:
                return self.profile.to_bytes(2, "big")
            case hidpp.ONBOARD, 5:
                index = args[3] // 4
                return bytes([0, index + 1, 1, 0]) if index < 3 else b"\xff\xff"
        return 7

    EFFECT_IDS = (0x00, 0x01, 0x0A, 0x03, 0x04, 0x0B)

    def _rgb(self, function: int, args: bytes) -> bytes | int:
        if function == 0:
            if args[0] == 0xFF:
                return b"\xff\xff\x02"
            if args[1] == 0xFF:
                return bytes([args[0], 0xFF, 0, args[0] + 1, len(self.EFFECT_IDS)])
            return bytes([args[0], args[1], 0, self.EFFECT_IDS[args[1]]])
        if function == 1:
            self.zones[args[0]] = bytes([self.EFFECT_IDS[args[1]]]) + bytes(args[2:12])
            return b""
        if function == 5:
            self.controlled = bool(args[1])
            return b""
        return 7

    def push(self, feature: int, function: int, data: bytes) -> None:
        index = self.ORDER.index(feature) + 1
        self.inbox.append((bytes([0x11, self.number, index, function << 4]) + data).ljust(20, b"\0"))


@dataclass(frozen=True)
class SimNode(HidNode):
    port: SimPort | None = field(default=None, repr=False, compare=False)

    def open(self) -> SimPort:
        self.port.closed = False
        return self.port


def rapoo_node(port: RapooSim, pid: int = 0x1225, path: str = "/dev/demo0") -> SimNode:
    vendor = (Collection(0xFF00, 8, frozenset({8}), frozenset({6}), frozenset({8})) if port.n54
              else Collection(0xFF00, 14, frozenset({0xBA, 0xBB}), frozenset({0xBA})))
    return SimNode(path, 3, VID_RAPOO, pid, "Rapoo Gaming Device", "demo/input1", collections=(vendor,), port=port)


def g915_nodes(port: G915Sim, path: str = "/dev/demo1") -> list[SimNode]:
    hub = "/sys/0003:046D:C547.0001"
    channel = Collection(0xFF00, 2, frozenset({0x11}), frozenset({0x11}))
    return [
        SimNode(path, 3, VID_LOGITECH, 0xC547, "Logitech USB Receiver", "demo/input2", sysfs=hub, collections=(channel,),
                port=port),
        SimNode(path + "c", 3, VID_LOGITECH, 0x407C, "Logitech G915 Keyboard", f"demo/input2:{port.number}",
                sysfs=hub + "/0003:046D:407C.0002", collections=(channel,), port=port),
    ]


def demo_nodes() -> list[SimNode]:
    return [rapoo_node(RapooSim()), *g915_nodes(G915Sim())]


def fill_demo(config, history) -> None:
    """Beispielwerte, damit die Demo etwas zu zeigen hat."""
    zones = key_zones(False)
    keys = {
        str(zone): "#" + "".join(f"{round(c * 255):02x}" for c in colorsys.hsv_to_rgb(0.52 + 0.4 * i / len(zones), 0.75, 1))
        for i, zone in enumerate(zones)
    }
    config.device("logitech-g915").update({
        "lighting": {"source": "app", "effect": "keys", "color": "#1b2a6b", "keys": keys, "logo": "#ffd60a"},
        "g_keys": {"enabled": True, "layer": 0, "map": {"0": {
            "1": {"type": "media", "name": "play"}, "2": {"type": "keys", "mods": 5, "usage": 0x17},
            "3": {"type": "command", "command": "gnome-calculator"}, "4": {"type": "dpi"},
        }}},
        "disabled_keys": [0xE3],
    })
    now = time.time()
    for device_id, end, rate in (("rapoo-vt0-pro-4k-b", 73, 0.35), ("logitech-g915", 84, 0.9)):
        for step in range(60, 0, -2):
            history.add(device_id, min(100, round(end + rate * step)), False, now - step * 3600)
