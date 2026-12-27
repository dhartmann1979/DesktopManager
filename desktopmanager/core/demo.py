"""Nachgebaute Geräte auf Byte-Ebene: für ``--demo`` und für die Tests."""

from __future__ import annotations

import colorsys
import json
import socket
import struct
import time
from collections import deque
from contextlib import nullcontext
from dataclasses import dataclass, field

from . import (
    apex,
    asus,
    audio,
    bluez,
    corsair,
    headsets,
    hidpp,
    hxsj,
    kludge,
    nari,
    onboard,
    razer,
    razer_ble,
    redragon,
    redragon_radio,
    rescue,
    roccat,
    saiggi,
    sinowealth,
    steelseries,
)
from .hid import BUS_BLUETOOTH, VID_LOGITECH, VID_RAPOO, VID_RAZER, Collection, HidError, HidNode
from .keys import LAMPS, LOGO_ZONE, key_zones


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

    def exclusive(self):
        return nullcontext()

    def close(self) -> None:
        self.closed = True


class RapooSim(SimPort):
    """Eine Maus der 4K-Serie (Report 0xBA) oder der N54-Serie (Report 0x06)."""

    def __init__(self, *, n54: bool = False, generation_b: bool = True, percent: int = 73, drop: tuple[int, ...] = (),
                 side: tuple[int, int] | None = (11, 12), turning: float = 0):
        """``side``: Speicherplätze des Seitenrads für hoch und runter, None: keiner wirkt. ``turning``: Sobald Testtasten
        darin stehen, dreht jemand nach so vielen Sekunden erst hoch und dann runter."""
        super().__init__()
        self.side, self.turning = side, turning
        self.keyboard = RapooKeys(self)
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

        slots = {0x00: "03000100", 0x04: "03000400", 0x08: "03000200", 0x0C: "08000300", 0x10: "08000600",
                 0x14: "03001000", 0x18: "03000800", 0x1C: "07000800", 0x20: "07000800", 0x24: "0bff00ff",
                 0x28: "0bff00ff", 0x2C: "ffffffff", 0x30: "ffffffff", 0x34: "0a000000"}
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


class RapooKeys(SimPort):
    """Die Tastatur-Schnittstelle derselben Maus: meldet die Kürzel, die auf ihren Tasten liegen."""

    # Übliche Tastatur (Report 1: Umschalttasten, sechs Codes) und eine mit einem Bit je Taste (Report 2)
    DESCRIPTOR = bytes.fromhex(
        "05010906a1018501050719e029e71500250175019508810295017508810195067508150026a4001900"
        "29a48100c0" "05010906a101850205071900297715002501750195788102c0")

    def __init__(self, mouse: RapooSim, *, bitmap: bool = False):
        super().__init__()
        self.mouse, self.bitmap = mouse, bitmap
        self.armed_at = 0.0
        self.turned = 0

    def turn(self, up: bool, notches: int = 1) -> None:
        """Dreht das Seitenrad. Eine Taste kommt nur an, wenn auf dem Platz eine liegt."""
        if not self.mouse.side:
            return
        at = 0x600 + 4 * self.mouse.side[0 if up else 1]
        kind, _, mods, key = self.mouse.memory[at : at + 4]
        if kind != 2 or not key:
            return
        for _ in range(notches):
            if self.bitmap:
                self.inbox.extend((b"\2" + (1 << key).to_bytes(15, "little"), b"\2" + bytes(15)))
            else:
                self.inbox.extend((bytes([1, mods, 0, key, 0, 0, 0, 0, 0]), b"\1" + bytes(8)))

    def idle(self) -> None:
        if not self.mouse.turning:
            return
        if any(self.mouse.memory[0x600 + 4 * slot] != 2 for slot in (7, 8, 11, 12)):
            self.armed_at, self.turned = 0.0, 0
            return
        now = time.monotonic()
        self.armed_at = self.armed_at or now
        if self.turned < 2 and now >= self.armed_at + self.mouse.turning * (self.turned + 1):
            self.turned += 1
            self.turn(self.turned == 1, 3)


def _g915_profile(keys: range, lights: str) -> bytes:
    """Ein Werksprofil, abgelesen an einer echten G915. Ohne Prüfsumme, so stehen sie dort."""
    head = b"\1" + bytes(17) + b"\xff" * 10 + bytes.fromhex("3c002c01")
    table = b"".join(bytes([0x80, 2, 0, usage]) for usage in keys) + bytes.fromhex("900d0001900d0002900d0003")
    return head + table + b"\xff" * 144 + bytes.fromhex(lights) + b"\xff" * 3


G915_FACTORY = (
    # Logo und Tasten stehen beim Vorbild andersherum, hier passend zu den Zonen des Simulators
    _g915_profile(range(0x3A, 0x3F), "04ff00000000ff34016408030000000000083464000004ff00000000ff340132080300000000000834320000"),
    _g915_profile(range(0x1E, 0x23), "0a00dcff0bb801640000000a00dcff0bb801640000000a00dcff0bb801320000000a00dcff0bb80132000000"),
    _g915_profile(range(0x23, 0x28), "0300000000001388640000030000000000138864000003000000000013883200000300000000001388320000"),
)


class ProfileMemory:
    """Profilspeicher nach HID++ 0x8100: Sektoren, die am Stück beschrieben werden"""

    def __init__(self, info: bytes, factory: tuple[bytes, ...], *, filled: bool = True):
        self.info, self.size = info, int.from_bytes(info[7:9], "big")
        blank = b"\xff" * self.size
        self.sectors = dict.fromkeys(range(info[6]), blank)
        rom = b"".join(bytes([1, i + 1, 1, 0xFF]) for i in range(len(factory))) + b"\xff\xff\0\0"
        self.sectors[0x100] = rom.ljust(self.size, b"\xff")
        self.sectors |= {0x101 + i: data for i, data in enumerate(factory)}
        if filled:
            entries = b"".join(bytes([0, i + 1, 1, 0xFF]) for i in range(len(factory)))
            self.sectors[0] = onboard.sealed(entries.ljust(self.size, b"\xff"))
            self.sectors |= {i + 1: onboard.sealed(data) for i, data in enumerate(factory)}
        self.open: tuple[int, int] | None = None
        self.got = b""
        self.writes: list[int] = []  # beschriebene Sektoren
        self.fail = 0  # so viele Schreibvorgänge gehen still daneben

    def call(self, function: int, args: bytes) -> bytes | int:
        sector, at = int.from_bytes(args[:2], "big"), int.from_bytes(args[2:4], "big")
        if function == 0:
            return self.info
        if function == 5:
            if sector not in self.sectors or at + 16 > self.size:
                return 2
            return self.sectors[sector][at : at + 16]
        if function == 6:
            if sector not in self.sectors or sector >= 0x100:
                return 5
            self.open, self.got = (sector, int.from_bytes(args[4:6], "big")), b""
            self.sectors[sector] = b"\xff" * self.size  # der Speicher wird vor dem Schreiben gelöscht
            return b""
        if self.open is None:
            return 5
        if function == 7:
            self.got += args[:16]
            return b""
        sector, length = self.open
        self.open = None
        self.writes.append(sector)
        data = self.got[:length]
        if self.fail:
            self.fail -= 1
            data = data[:40] + bytes([data[40] ^ 1]) + data[41:]
        self.sectors[sector] = data
        return b""


class G915Sim(SimPort):
    """Eine G915 hinter einem Empfänger (Gerätenummer 1)."""

    ORDER = (hidpp.NAME, hidpp.FIRMWARE, hidpp.BATTERY_VOLTAGE, hidpp.HOSTS, hidpp.WIRELESS_STATUS, hidpp.DISABLE_KEYS,
             hidpp.G_KEYS, hidpp.M_KEYS, hidpp.BRIGHTNESS, hidpp.REPORT_RATE, hidpp.RGB_EFFECTS, hidpp.PER_KEY,
             hidpp.ONBOARD)
    LABEL = b"G915 KEYBOARD"
    LEDS = (*range(112), *LAMPS.values(), *range(180, 185), LOGO_ZONE)  # so meldet es die echte

    def __init__(self, *, number: int = 1, millivolt: int = 4021):
        super().__init__()
        self.number = number
        self.millivolt = millivolt
        self.online = True
        self.host_mode = False
        self.profile = 1
        self.memory = ProfileMemory(bytes.fromhex("0104010303081000ff36040000000000"), G915_FACTORY)
        self.rate = 1
        self.brightness = 100
        self.diverted = False
        self.m_leds = 1
        self.disabled: set[int] = set()
        self.zones: dict[int, bytes] = {}
        self.keys: dict[int, bytes] = {}
        self.frames = 0  # abgeschlossene Bilder
        self.controlled = False
        self.calls: list[tuple[int, int, bytes]] = []
        self.foreign: list[bytes] = []  # Meldungen, die vor der nächsten Antwort kommen

    def write(self, frame: bytes) -> None:
        if self.gone:
            raise HidError(19, "Gerät getrennt")
        if frame[:3] == bytes([0x10, 0xFF, 0x81]) and frame[3] == 0xF1:  # Firmware des Empfängers
            self.inbox.append(frame[:4] + {1: b"\1\x42\2", 2: b"\2\0\x24"}[frame[4]])
            return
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
            case hidpp.PER_KEY, 0:
                bits = sum(1 << zone for zone in self.LEDS)
                return bytes(args[:2]) + (bits >> args[1] * 112 & (1 << 112) - 1).to_bytes(14, "little")
            case hidpp.PER_KEY, 6:
                for zone in args[3:]:
                    if zone:
                        self.keys[zone] = bytes(args[:3])
                return b""
            case hidpp.PER_KEY, 1:
                for start in range(0, 16, 4):
                    if args[start]:
                        self.keys[args[start]] = bytes(args[start + 1 : start + 4])
                return b""
            case hidpp.PER_KEY, 7:
                self.frames += 1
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
            case hidpp.ONBOARD, _:
                return self.memory.call(function, args)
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


class HidppSim(SimPort):
    """Beliebiges HID++-Gerät: antwortet aus einer Tabelle und merkt sich, was geschrieben wird.

    ``table`` enthält je (Funktion, Unterfunktion) feste Bytes oder eine Funktion der Argumente.
    """

    def __init__(self, table: dict, *, number: int = hidpp.DIRECT, name: str = "", kind: int = 3, receiver: int = 0,
                 pid: int = 0, ids: tuple[int, ...] = ()):
        super().__init__()
        self.number, self.label, self.receiver, self.pid = number, name.encode(), receiver, pid
        self.online, self.old = True, False
        self.registers: dict[int, bytes] = {}
        self.calls: list[tuple[int, int, bytes]] = []
        transports = {1: 0x04, 2: 0x0C, 3: 0x0E}.get(len(ids), 0)
        firmware = bytes([1, 0, 0, 0, 0, 0, transports]) + b"".join(i.to_bytes(2, "big") for i in ids)
        self.table = {
            (hidpp.NAME, 0): bytes([len(self.label)]), (hidpp.NAME, 1): lambda a: self.label[a[0] : a[0] + 16],
            (hidpp.NAME, 2): bytes([kind]), (hidpp.FIRMWARE, 0): firmware,
            (hidpp.FIRMWARE, 1): b"\0RBM\x22\x01\0\x09", **table,
        }
        self.order = list(dict.fromkeys(feature for feature, _ in self.table))

    def write(self, frame: bytes) -> None:
        if self.gone:
            raise HidError(19, "Gerät getrennt")
        report, number, index, second, args = frame[0], frame[1], frame[2], frame[3], frame[4:]
        if report == hidpp.SHORT:
            self._register(number, index, second, args)
        elif number != self.number:
            self._error(number, index, second, 8)
        elif not self.online:
            self._error(number, index, second, 9)
        elif self.old:
            self._error(number, index, second, 1)
        else:
            result = self._root(second >> 4, args) if index == 0 else self._answer(self.order[index - 1], second >> 4, args)
            if isinstance(result, int):
                self.inbox.append(bytes([0x11, number, 0xFF, index, second, result]).ljust(20, b"\0"))
            else:
                self.inbox.append((bytes([0x11, number, index, second]) + result[:16]).ljust(20, b"\0"))

    def _error(self, number: int, index: int, second: int, code: int) -> None:
        self.inbox.append(bytes([0x10, number, 0x8F, index, second, code, 0]))

    def _root(self, function: int, args: bytes) -> bytes:
        if function == 1:
            return bytes([4, 5, args[2]])
        feature = int.from_bytes(args[:2], "big")
        return bytes([self.order.index(feature) + 1 if feature in self.order else 0])

    def _answer(self, feature: int, function: int, args: bytes) -> bytes | int:
        self.calls.append((feature, function, bytes(args)))
        entry = self.table.get((feature, function), 7)
        return entry(args) if callable(entry) else entry

    def _register(self, number: int, action: int, address: int, args: bytes) -> None:
        if number == hidpp.DIRECT and self.receiver and address == 0xF1 and action == hidpp.GET_REGISTER:
            self.inbox.append(bytes([hidpp.SHORT, number, action, address]) + {1: b"\1\5\0", 2: b"\2\0\x09"}[args[0]])
            return
        if number == hidpp.DIRECT and self.receiver and action == hidpp.GET_LONG_REGISTER and address == 0xB5:
            data = self._pairing(args[0])
        elif number == self.number and action == hidpp.GET_REGISTER:
            data = self.registers.get(address)
        elif number == self.number and action == hidpp.SET_REGISTER and address in self.registers:
            self.registers[address] = data = bytes(args)
        else:
            data = None
        if data is None:
            self._error(number, action, address, 2)
        else:
            long = action == hidpp.GET_LONG_REGISTER
            self.inbox.append((bytes([hidpp.LONG if long else hidpp.SHORT, number, action, address]) + data)
                              .ljust(20 if long else 7, b"\0"))

    def _pairing(self, part: int) -> bytes | None:
        bolt = self.receiver == hidpp.BOLT
        if part == (0x50 if bolt else 0x1F) + self.number:
            return (bytes([part, 2]) + self.pid.to_bytes(2, "little") if bolt
                    else bytes([part, 0, 0]) + self.pid.to_bytes(2, "big") + b"\0\0\2")
        if part == (0x60 if bolt else 0x3F) + self.number:
            return bytes([part, 1, len(self.label)] if bolt else [part, len(self.label)]) + self.label[:13]
        return None


def _cell(start: bytes, skip: int = 0):
    """Ein Speicherplatz: (lesen, schreiben). ``skip`` Bytes am Anfang des Schreibens sind Adresse."""
    value = [bytearray(start)]

    def write(args: bytes) -> bytes:
        value[0][:] = args[skip : skip + len(value[0])]
        return b""

    return (lambda args: bytes(value[0])), write


def mx_master() -> HidppSim:
    """Eine MX Master 3S an einem Bolt-Empfänger, für den der Kernel keine eigenen Knoten anlegt."""
    dpi = [1000]
    wheel = [2, 16, 60]
    hires, set_hires = _cell(b"\x02")
    thumb, set_thumb = _cell(b"\0\0")
    keys = {0x50: (0x38, 1, 1), 0x51: (0x39, 1, 1), 0x52: (0x3A, 2, 3), 0x53: (0x3C, 2, 3), 0x56: (0x3E, 2, 3),
            0xC3: (0xA9, 3, 3), 0xC4: (0x9D, 3, 3)}
    order = list(keys)
    mapped = dict.fromkeys(keys, 0)

    def set_dpi(args: bytes) -> bytes:
        dpi[0] = int.from_bytes(args[1:3], "big")
        return bytes(args[:3])

    def set_wheel(args: bytes) -> bytes:
        for place in range(3):
            wheel[place] = args[place] or wheel[place]
        return b""

    def key_info(args: bytes) -> bytes:
        cid = order[args[0]]
        task, group, mask = keys[cid]
        return cid.to_bytes(2, "big") + task.to_bytes(2, "big") + bytes([0x31, 0, group, mask, 1])

    def key_report(args: bytes) -> bytes:
        return args[:2] + b"\0" + mapped[int.from_bytes(args[:2], "big")].to_bytes(2, "big")

    def set_key(args: bytes) -> bytes:
        mapped[int.from_bytes(args[:2], "big")] = int.from_bytes(args[3:5], "big")
        return bytes(args[:5])

    return HidppSim({
        (hidpp.BATTERY_UNIFIED, 1): bytes([62, 8, 0]),
        (hidpp.HOSTS, 0): b"\3\0",
        (hidpp.WIRELESS_STATUS, 0): b"",
        (hidpp.DPI, 1): lambda a: b"\0" + bytes.fromhex("00c8e0321f400000"),
        (hidpp.DPI, 2): lambda a: b"\0" + dpi[0].to_bytes(2, "big") + b"\x03\xe8",
        (hidpp.DPI, 3): set_dpi,
        (hidpp.SMART_SHIFT_2, 0): b"\1", (hidpp.SMART_SHIFT_2, 1): lambda a: bytes(wheel),
        (hidpp.SMART_SHIFT_2, 2): set_wheel,
        (hidpp.HIRES_WHEEL, 1): hires, (hidpp.HIRES_WHEEL, 2): set_hires,
        (hidpp.THUMB_WHEEL, 1): thumb, (hidpp.THUMB_WHEEL, 2): set_thumb,
        (hidpp.REMAP, 0): bytes([len(order)]), (hidpp.REMAP, 1): key_info, (hidpp.REMAP, 2): key_report,
        (hidpp.REMAP, 3): set_key,
    }, number=2, name="MX Master 3S", receiver=hidpp.BOLT, pid=0xB034, ids=(0xB034,))


def headset() -> HidppSim:
    sidetone, set_sidetone = _cell(b"\x1e")
    levels, set_levels = _cell(bytes([2, 1, 0, 0, 3]), 1)
    power, set_power = _cell(b"\x0f")
    bands = b"".join(hz.to_bytes(2, "big") for hz in (60, 230, 910, 3600, 14000))
    zones, set_zone = _cell(bytes(12))
    effects = (0x00, 0x01, 0x03, 0x0A)
    return HidppSim({
        (hidpp.BATTERY_ADC, 0): (3830).to_bytes(2, "big") + b"\1", (hidpp.BATTERY_ADC, 1): power,
        (hidpp.BATTERY_ADC, 2): set_power,
        (hidpp.SIDETONE, 0): sidetone, (hidpp.SIDETONE, 1): set_sidetone,
        (hidpp.EQUALIZER, 0): bytes([5, 12, 0, 0, 0]), (hidpp.EQUALIZER, 1): b"\0" + bands,
        (hidpp.EQUALIZER, 2): levels, (hidpp.EQUALIZER, 3): set_levels,
        (hidpp.LED_EFFECTS, 0): b"\2", (hidpp.LED_EFFECTS, 1): lambda a: bytes([a[0], 0, a[0] + 1, len(effects)]),
        (hidpp.LED_EFFECTS, 2): lambda a: bytes([a[0], a[1], 0, effects[a[1]]]),
        (hidpp.LED_EFFECTS, 3): set_zone, (hidpp.LED_EFFECTS, 7): zones, (hidpp.LED_EFFECTS, 8): b"",
    }, name="G733 Gaming Headset", kind=8)


class RazerSim(SimPort):
    """Ein Razer-Gerät: jede Einstellung ist ein Speicherplatz je Befehlsklasse und Befehl."""

    def __init__(self, pid: int = 0x00AB, *, level: int = 199):
        super().__init__()
        self.model = razer.catalog()[pid]
        self.asleep = False
        self.busy = 0
        self.switch = lambda: None  # Wechsel in den Bootloader
        self.sent: list[bytes] = []
        self.answer = bytes(90)
        stages = b"".join(bytes([i + 1]) + dpi.to_bytes(2, "big") * 2 + b"\0\0" for i, dpi in enumerate((800, 1600, 3200)))
        self.memory = {
            (0x00, 0x01): b"\1\2", (0x07, 0x00): bytes([0, level]), (0x07, 0x04): b"\0\0", (0x07, 0x03): b"\x01\x2c",
            (0x07, 0x01): b"\x26", (0x00, 0x05): b"\1", (0x00, 0x40): b"\0\x08", (0x04, 0x05): b"\1\x06\x40\x06\x40",
            (0x04, 0x01): b"\x3c\x3c", (0x04, 0x06): b"\1\2\3" + stages, (0x02, 0x14): b"\1\0", (0x02, 0x16): b"\1\0",
            (0x02, 0x17): b"\1\1", (0x0F, 0x04): b"\1\0\xc8", (0x03, 0x03): b"\1\0\xc8", (0x0E, 0x04): b"\1\x80",
            (0x05, 0x04): b"\1", (0x00, 0x07): b"\3\0\1", (0x00, 0x13): b"\2\0\0",
        }
        self.missing = {0} if pid in (0x00AA, 0x00AB) else set()  # diese LEDs lehnt die echte Maus ab

    def set_feature(self, data: bytes) -> None:
        if self.gone:
            raise HidError(19, "Gerät getrennt")
        request = bytes(data[1:])
        assert len(request) == 90 and request[88] == razer.checksum(request)
        self.sent.append(request)
        group, command, args = request[6], request[7], request[8:88]
        if (group, command, args[:2]) == (0x00, 0x04, b"\1\0"):
            self.switch()
            raise HidError(19, "Gerät getrennt")
        place = (group, command & 0x7F)
        status = razer.TIMEOUT if self.asleep else razer.OK
        payload = args
        if command & 0x80:
            if place not in self.memory:
                status = razer.UNSUPPORTED
            payload = self.memory.get(place, b"").ljust(80, b"\0")
            if place == (0x0F, 0x04) and args[1] in self.missing:
                status = razer.FAILED
        elif place == (0x0F, 0x04) and args[1] in self.missing:
            status = razer.FAILED
        elif status == razer.OK:
            self.memory[place] = args[: request[5]]
            if place == (0x0F, 0x04):
                self.memory[0x03, 0x03] = args[:3]  # einige Modelle nennen die Helligkeit nur auf dem alten Weg
        self.answer = bytes([status]) + request[1:8] + payload + b"\0\0"

    def get_feature(self, report_id: int, length: int) -> bytes:
        if self.busy:
            self.busy -= 1
            return b"\0" + bytes([razer.BUSY]) + self.answer[1:]
        return b"\0" + self.answer


class RazerLoaderSim(SimPort):
    """Der Bootloader 2.0 von Razer mit eigenem Speicher. Schreiben kann wie bei echtem Flash nur Bits löschen."""

    def __init__(self, pid: int = 0x00AA, leave=lambda: None):
        super().__init__()
        self.pid, self.leave = pid, leave
        self.flash, self.log, self.left = bytearray(b"\x5a" * 0x80000), [], False
        self.busy, self.answer = 0, bytes(91)
        self.flip = self.refuse = None  # Stelle, die falsch ankommt; Befehl, der abgelehnt wird

    def set_feature(self, report: bytes) -> None:
        assert len(report) == 91 and report[0] == 0 and report[7] == rescue.CLASS and report[89] == rescue.checksum(report)
        command, args = report[8], bytes(report[9:89])
        self.log.append(command)
        answer = bytearray(report)
        answer[1] = 3 if command == self.refuse else rescue.DONE
        if command == self.refuse:
            pass
        elif command == rescue.IDENTIFY:
            answer[16:18] = self.pid.to_bytes(2, "big")
        elif command == rescue.ERASE:
            start, end = struct.unpack(">2I", args[:8])
            end = (end + 4095) // 4096 * 4096
            self.flash[start:end] = b"\xff" * (end - start)
            self.busy = 40
        elif command == rescue.PROGRAM:
            size, at = struct.unpack(">BI", args[:5])
            for i, byte in enumerate(args[5 : 5 + size]):
                self.flash[at + i] &= byte
            if self.flip is not None:
                self.flash[self.flip] ^= 1
                self.flip = None
        elif command == rescue.READ:
            size, at = struct.unpack(">BI", args[:5])
            answer[14 : 14 + size] = self.flash[at : at + size]
        elif command == rescue.LEAVE:
            self.left = True
            self.leave()
            raise HidError(19, "Gerät getrennt")
        self.answer = bytes(answer)

    def get_feature(self, report_id: int, length: int) -> bytes:
        if self.busy:
            self.busy -= 1
            return bytes([0, 1, *self.answer[2:]])
        return self.answer


class RazerUsb:
    """Ein Razer-Gerät, das zwischen Betrieb und Bootloader wechselt und sich dabei am USB neu anmeldet"""

    def __init__(self, pid: int = 0x00AB, *, model: int = 0, caught: bool = True, returns: bool = True, path: str = "/dev/demo9"):
        """``model``: was der Bootloader nennt, falls das nicht ``pid`` ist; ``returns``: meldet sich danach zurück"""
        self.pid, self.path, self.caught, self.returns, self.entered = pid, path, caught, returns, False
        self.loader = RazerLoaderSim(model or pid, self._left)
        self.device = RazerSim(pid)
        self.device.switch = self._enter
        self.gone = False

    def _enter(self) -> None:
        self.caught = self.entered = True

    def _left(self) -> None:
        self.caught, self.gone = False, not self.returns

    def nodes(self) -> list[SimNode]:
        if self.gone:
            return []
        if self.caught:
            return [SimNode(self.path, 3, VID_RAZER, rescue.BOOTLOADER, "Razer Bootloader", f"{self.path}/input0", port=self.loader)]
        return [razer_node(self.device, self.path)]


def rescue_package() -> rescue.Package:
    """Ein Updater ohne echte Firmware"""
    return rescue.Package("BasiliskV3Pro_FirmwareUpdater_v3.00.01.exe", tuple(
        rescue.Image("Basilisk V3 Pro", "3.00.01", pid, kind, start, bytes(range(256)) * 8)
        for pid, kind, start in ((0x00AB, "dongle", 0x10000), (0x00AA, "mouse", 0x27000))), True)


class RazerBlueSim:
    """Der Bluetooth-Dienst einer Basilisk V3 Pro, so wie ``bluez.Gatt`` ihn zeigt"""

    def __init__(self):
        self.asleep = False
        self.writes: list[tuple[bytes, bytes]] = []
        self.listener: socket.socket | None = None
        self.head = b""
        self.data = b""
        rows = b"".join(bytes([i + 1]) + dpi.to_bytes(2, "little") * 2 + b"\0\0" for i, dpi in enumerate((800, 1600, 3200)))
        self.memory = {b"\x0b\4\1\0": b"\2\3" + rows, b"\5\4\0\0": b"\x2c\1", b"\5\1\0\1": b"\xb8", b"\5\5\0\1": b"\0", b"\0\1\0\0": b"\3\0\1\0",
                       **{b"\x10\5\1" + bytes([led]): b"\x54" for led in (1, 4, 10)},
                       **{b"\x10\3\0" + bytes([led]): b"\3".ljust(10, b"\0") for led in (1, 4, 10)}}
        self.stubborn = False  # bestätigt Licht, übernimmt es aber nicht

    def open(self) -> razer_ble.BluePort:
        return razer_ble.BluePort(lambda: self)

    def close(self) -> None:
        if self.listener:
            self.listener.close()
        self.listener = None

    def listen(self, uuid: str) -> int:
        assert uuid == razer_ble.NOTIFY
        if self.asleep:
            raise bluez.BusError("Not connected", "org.bluez.Error.NotConnected")
        self.listener, other = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        return other.detach()

    def write(self, uuid: str, data: bytes) -> None:
        assert uuid == razer_ble.WRITE and len(data) <= 20
        if self.asleep:
            raise bluez.BusError("Not connected", "org.bluez.Error.NotConnected")
        if not self.head:
            assert len(data) == 8 and data[2:4] == b"\0\0"
            self.head, self.data = data, b""
        else:
            self.data += data
        if len(self.data) < self.head[1]:
            return
        number, key, self.head = self.head[0], self.head[4:], b""
        place, answer = key[:1] + bytes([key[1] & 0x7F]) + key[2:], b""
        if key[1] & 0x80 and place not in self.memory:
            self._tell(bytes([number, 0, 0, 0, 0, 0, 0, 5]))
            return
        if key[1] & 0x80:
            answer = self.memory[place]
        else:
            self.writes.append((key, self.data))
            if not (self.stubborn and key[:2] == b"\x10\3"):
                self.memory[place] = self.data
        self._tell(bytes([number, len(answer), 0, 0, 0, 0, 0, 2]))
        for at in range(0, len(answer), 20):
            self._tell(answer[at : at + 20])

    def _tell(self, data: bytes) -> None:
        self.listener.send(data)


class Tm025Sim(SimPort):
    """Eine TM-025: nimmt Rahmen im Report 06 an und meldet ihren Stand im Report 04."""

    def __init__(self, *, percent: int = 66):
        super().__init__()
        self.percent, self.stage, self.rate = percent, 2, 0x01
        self.ident = b"\x051010\x01".ljust(32, b"\0")
        self.asleep = False
        self.frames: list[bytes] = []
        self.next_push = 0.0

    def set_feature(self, data: bytes) -> None:
        assert len(data) == 32 and data[0] == 6 and data[4] == (sum(data) - data[4]) & 0xFF
        self.frames.append(bytes(data))
        if self.asleep:
            return
        if data[1] == saiggi.DPI:
            self.stage = data[5]
        elif data[1] == saiggi.RATE:
            self.rate = data[5]
        self.next_push = 0.0

    def get_feature(self, report_id: int, length: int) -> bytes:
        if report_id == 5:
            return self.ident
        return bytes([6, 0 if self.asleep else 1]).ljust(32, b"\0")

    def idle(self) -> None:
        if not self.asleep and time.monotonic() >= self.next_push:
            self.next_push = time.monotonic() + 1
            self.inbox.append(bytes([4, 1, self.stage, self.rate, self.percent, 0, 0, 0, 0, 0x20]))


class AsusSim(SimPort):
    """Eine ASUS-Maus: merkt sich Einstellungen und antwortet im Aufbau ihres Modells."""

    def __init__(self, model: asus.Model, *, percent: int = 75, omni: bool = False):
        super().__init__()
        self.model, self.percent, self.omni = model, percent, omni
        self.asleep = False
        self.sent: list[bytes] = []
        old, step = "old" in model.quirks, model.dpi[2]
        self.pointer = bytearray(64)
        self.pointer[8 if old else 12], self.pointer[10 if old else 14] = 3, 2
        self.stages = [min(model.dpi[1], dpi) // step * step for dpi in (400, 800, 1600, 3200)[: model.stages]]
        self.active, self.count = 1, model.stages
        self.lights = {zone: bytearray([0, model.bright, 0, 120, 255]) for zone in range(3)}
        self.buttons = [code for code, _ in asus.SLOTS]
        self.energy = [2, 0, 1]
        self.lift = self.motion = 0
        self.saved = 0

    def write(self, frame: bytes) -> None:
        report, command = frame[0], frame[1:]
        if self.omni and report == 1:
            assert command[0] == 0xA0
            pid = self.model.omni[0].to_bytes(2, "little")
            self.inbox.append(b"\x01\xa0\0\0\0\x85\x1a\0\0" + pid + bytes(50))
            return
        assert report == self.model.report and len(frame) == (64 if report else 65)
        self.sent.append(bytes(command).rstrip(b"\0"))
        if self.asleep:
            return
        answer = self._answer(command)
        self.inbox.append((bytes([report]) if report else b"") + (bytes(command[:3]) + b"\0" + answer).ljust(63, b"\0"))

    def _answer(self, c: bytes) -> bytes:
        quirks, model = self.model.quirks, self.model
        step = model.dpi[2]
        if c[0] == 0x50:
            self.saved += 1
        elif c[:2] == b"\x12\x07":
            level = self.percent // 25 if "quarter" in quirks else self.percent
            if "carry" in quirks:
                return bytes([self.energy[0], 0, level, 0, 0, 0])
            return bytes([level, self.energy[0], self.energy[2], 0, 0, 0])
        elif c[:2] == b"\x12\0":
            data = bytearray(20)
            data[6 if "carry" in quirks else 7] = self.active + (0 if "stage0" in quirks else 1)
            data[14] = self.count
            return bytes(data)
        elif c[:3] == b"\x12\x04\0" or c[:3] == b"\x12\x04\x02":
            wide = model.xy and c[2] == 2
            packed = b"".join(((d - step) // step).to_bytes(2, "little") * (2 if wide else 1) for d in self.stages)
            return packed if wide else packed + bytes(self.pointer[4 + len(packed) :])
        elif c[:3] == b"\x12\x04\x03":
            return bytes(range(1, 13))
        elif c[:3] == b"\x12\x04\x04":
            return bytes([self.motion])
        elif c[:2] == b"\x12\x05":
            return b"".join(code.to_bytes(2, "little") for code in self.buttons)
        elif c[:2] == b"\x12\x06":
            return bytes([self.lift] if "lift5" in quirks else [0, 0, 0, self.lift])
        elif c[:2] == b"\x12\x03":
            return b"".join(self.lights.values()) if "joined" in quirks else bytes(self.lights[model.zones[c[2]]])
        elif c[:3] == b"\x7d\x20\x02":
            return b"\1"
        elif c[:2] == b"\x51\x31":
            self._pointer(c[2], c[4:])
        elif c[:2] == b"\x51\x28":
            for zone in range(3) if c[2] == 3 else [c[2]]:
                self.lights[zone][:] = c[4:9]
        elif c[:2] == b"\x51\x21":
            source, target = (int.from_bytes(c[i : i + 2], "little") for i in (4, 6))
            self.buttons[[code for code, _ in asus.SLOTS].index(source)] = target
        elif c[:2] == b"\x51\x37":
            self.energy = list(c[4:7])
        elif c[:2] == b"\x51\x35":
            self.lift = c[4] if "lift5" in quirks else c[5]
        return b""

    def _pointer(self, what: int, args: bytes) -> None:
        old = "old" in self.model.quirks
        if what < self.model.stages and not (old and what > 1):
            step = self.model.dpi[2]
            self.stages[what] = int.from_bytes(args[:2], "little") * step + step
        elif what == 9:
            self.active = args[0] - (0 if "stage0" in self.model.quirks else 1)
        elif what == 10:
            self.count = args[0]
        elif what == 0x12:
            self.motion = args[0]
        elif what == 0x0B:
            self.pointer[18:20] = args[:2]
        else:
            place = {2: 8, 3: 10, 4: 12} if old else {4: 12, 5: 14, 6: 16}
            self.pointer[place[what]] = args[0]


class RoccatSim(SimPort):
    """Eine Maus oder Tastatur von Roccat. ``light`` ist der zweite Knoten der Tastaturen."""

    def __init__(self, model: roccat.Mouse | roccat.Board, *, percent: int = 80, layout: int = 1):
        super().__init__()
        self.model, self.percent = model, percent
        self.direct = self.asleep = self.stubborn = False
        self.sent: list[bytes] = []
        self.light = SimLight()
        self.reports = {0x04: bytearray([4, 1, 0, 0]), 0x05: bytearray([5, 4, 2, 0]), 0x09: bytearray([9, 9, 123, 0, 0, 0, layout, 0, 0]),
                        0x0F: bytearray([15, 8, 123, 0, 0, 0, layout, 0])}
        profile = getattr(model, "profile", None)
        if profile:
            data = bytearray(profile.length)
            data[:7] = [6, profile.length, 0, 6, 6, 0x1F, 1]
            for i in range(10):
                data[7 + 2 * i] = (8, 16, 24, 32, 64)[i % 5]
            data[29:33] = [3, 1, 6, 255]
            self.reports[0x06] = data
        if getattr(model, "family", "") == "ultra":
            self.reports |= {0x06: bytearray([6, 31, 0, 0, 0, 31, 2] + [0] * 24), 0x11: bytearray([17, 64] + [0] * 27 + [3] + [0] * 34)}

    def get_feature(self, report: int, length: int) -> bytes:
        if report not in self.reports:
            raise HidError(32, "Broken pipe")
        return bytes(self.reports[report][:length])

    def set_feature(self, data: bytes) -> None:
        self.sent.append(data)
        if data[0] in (0x0E, 0x15):
            self.direct = bool(data[2 if isinstance(self.model, roccat.Board) else 3])
        elif data[0] in (0x06, 0x11) and data[0] in self.reports and not self.stubborn:
            assert data[0] != 0x06 or not self.model.profile or sum(data[:-2]) & 0xFFFF == int.from_bytes(data[-2:], "little")
            self.reports[data[0]] = bytearray(data)
        elif data[0] == 0x08:
            answer = {0x53: b"\7\7\x53\0\0\0" + bytes([not self.asleep]) + b"\x20\0", 0x40: b"\7\4\x40\0\0\x41\0\0\0"}[data[2]]
            self.inbox += [b"\1\0\0\0", answer]

    def write(self, data: bytes) -> None:
        assert data[:2] == b"\0\x90" and len(data) == 65
        answer = bytearray(64)
        answer[0], answer[1] = 0x90, data[2]
        answer[4 if data[2] == 0x70 else 10] = (236 if self.asleep else 60) if data[2] == 0x70 else self.percent
        self.inbox.append(bytes(answer))


class KludgeSim(SimPort):
    """Eine RK-M75: Profil und Farben je Taste, Bilder ohne Speichern. ``mute``: antwortet nur mit einem Status."""

    def __init__(self, identity: bytes = kludge.IDENTITY):
        super().__init__()
        self.identity = identity
        self.switch = lambda: None  # wechselt in den Bootloader
        self.mute = self.stubborn = self.secret = False  # ``secret``: nennt gespeicherte Farben nicht
        self.sent: list[bytes] = []
        self.answer = b""
        self.colors = bytes(3 * kludge.LEDS)
        # Anfang wie an einer echten M75 ausgelesen, siehe docs/PROTOKOLLE.md
        self.profile = bytearray.fromhex("0003030100001304 0b000f200100").ljust(128, b"\0")
        for effect in range(20):
            self.profile[56 + 2 * effect : 58 + 2 * effect] = bytes((15, 0x27))
        self.profile[24] = 20
        self.profile[-2:] = kludge.PROFILE_END

    def set_feature(self, data: bytes) -> None:
        if data == bytes((sinowealth.COMMAND, sinowealth.ENTER, 0, 0, 0, 0)):
            self.switch()
            raise HidError(32, "Broken pipe")
        assert len(data) == kludge.SIZE and data[0] == kludge.REPORT and data[4:6] == b"\1\0"
        self.sent.append(data)
        command, length = data[1], int.from_bytes(data[6:8], "little")
        found = {kludge.INFO: self.identity + bytes((0, 0, 0x50, 0x06)), kludge.PROFILE: bytes(self.profile),
                 kludge.COLORS: bytes(len(self.colors)) if self.secret else self.colors}
        if command in found:
            assert length == len(found[command])
            self.answer = bytes((9, command & 0x7F, 6)).ljust(kludge.SIZE, b"\0") if self.mute else (data[:8] + found[command]).ljust(kludge.SIZE, b"\0")
        elif command == kludge.SET_PROFILE and not self.stubborn:
            assert length == 128 and data[134:136] == kludge.PROFILE_END
            self.profile = bytearray(data[8:136])
        elif command == kludge.SET_COLORS:
            assert length == 378
            self.colors = data[8:386]

    def get_feature(self, report: int, length: int) -> bytes:
        assert (report, length) == (kludge.REPORT, kludge.SIZE)
        return self.answer

    def of(self, command: int) -> list[bytes]:
        return [data for data in self.sent if data[1] == command]


class KludgeRadioSim(SimPort):
    """Der Funk-Empfänger einer RK-M75. ``form``: antwortet nur auf diese Fassung der Frage."""

    def __init__(self, percent: int = 72, *, charging: bool = False, form: int = 1, identity: bytes = kludge.IDENTITY):
        super().__init__()
        self.percent, self.charging, self.form, self.identity = percent, charging, form, identity
        self.asleep = False
        self.profile = bytes(KludgeSim().profile)  # leer: antwortet nur auf die Frage nach dem Akku
        self.taken, self.deaf = b"", 0
        self.sent: list[bytes] = []

    @staticmethod
    def frame(*data: int) -> bytes:
        body = bytes((0x13, *data)).ljust(19, b"\0")
        return body + bytes((sum(body) & 0xFF,))

    def write(self, data: bytes) -> None:
        assert len(data) == 20 and data == self.frame(*data[1:19])
        self.sent.append(data)
        self.inbox.append(self.frame(0x0A, 1, 0, 9, 9))  # fremde Meldung dazwischen
        if self.asleep:
            return
        if data[1] == 0x05:
            self.inbox.append(self.frame(0x85, 1, 0, 6, *self.identity))
        elif data[1] == 0x4A and data[2] == self.form:
            self.inbox.append(self.frame(0xCA, 1, 0, 2, self.percent, 0x10 if self.charging else 1))
        elif data[1] == 0x44 and self.profile:
            for i in range(10):
                part = self.profile[14 * i : 14 * i + 14]
                self.inbox.append(self.frame(0x44, 10, i, len(part), *part))
        elif data[1] == 0x04:
            if self.deaf:  # ein Teil geht verloren
                self.deaf -= 1
                self.inbox.append(self.frame(0x04, 0x80 | data[2], data[3]))
                return
            assert data[2] == 10 and data[3] == len(self.taken) // 14
            self.taken += data[5 : 5 + data[4]]
            self.inbox.append(self.frame(0x04, 10, data[3]))
            if len(self.taken) == 128:
                self.profile, self.taken = self.taken, b""


class SimLight(SimPort):
    def __init__(self) -> None:
        super().__init__()
        self.frames: list[bytes] = []

    def write(self, data: bytes) -> None:
        self.frames.append(data)


class BeyerSim(SimPort):
    """Funk-Adapter von beyerdynamic: spricht nur, wenn das Headset an- oder ausgeht."""


class SteelSeriesSim(SimPort):
    """Eine SteelSeries-Maus: schluckt alles und antwortet nur auf die Fragen nach Akku und Firmware."""

    def __init__(self, pid: int = 0x1838, *, percent: int = 85):
        super().__init__()
        self.pid, self.percent = pid, percent
        self.asleep = False
        self.sent: list[bytes] = []
        self.profile = steelseries.profile(pid)

    def write(self, data: bytes) -> None:
        assert data[0] == 0 and len(data) > 1 and max(data) <= 0xFF
        self.sent.append(bytes(data[1:]))
        battery = self.profile.get("battery_level")
        if battery and not self.asleep and list(data[1 : 1 + len(battery["command"])]) == battery["command"]:
            self.inbox.append(bytes([data[1], self.percent // 5 + 1]).ljust(battery["response_length"], b"\0"))

    set_feature = write


class ApexSim(SimPort):
    """Eine Apex-Tastatur mit OLED: merkt sich das letzte Bild für Tasten und Display."""

    def __init__(self, pid: int = 0x1610, *, firmware: bytes = b"1.11.2"):
        super().__init__()
        self.pid, self.firmware = pid, firmware
        self.model = apex.MODELS[pid]
        self.keys: dict[int, bytes] = {}
        self.screen = b""
        self.brightness, self.own = 7, True
        self.commands: list[int] = []

    def write(self, data: bytes) -> None:
        assert len(data) == 65 and data[0] == 0
        self.commands.append(data[1])
        if data[1] == apex.FIRMWARE:
            self.inbox.append(bytes([apex.FIRMWARE, 0]) + self.firmware.ljust(62, b"\0"))
        elif data[1] == apex.GET_BRIGHTNESS:
            self.inbox.append(bytes([data[1], 0, self.brightness]).ljust(64, b"\0"))
        elif data[1] == apex.SET_BRIGHTNESS:
            self.brightness = data[2]
        elif data[1] in (0x3B, 0x41):
            self.own = True

    def set_feature(self, data: bytes) -> None:
        assert data[0] == 0
        self.commands.append(data[1])
        if data[1] == 0x4B:
            return
        if data[1] == apex.SCREEN and self.model.screen:
            assert len(data) == 643
            self.screen = bytes(data[2:642])
            return
        assert len(data) == self.model.size + 1
        self.own = False
        self.keys = {data[3 + 4 * i]: bytes(data[4 + 4 * i : 7 + 4 * i]) for i in range(data[2])}


class LcdSim(SimPort):
    """G13, G15 oder G510: nur das Display"""

    def __init__(self) -> None:
        super().__init__()
        self.screen = b""

    def write(self, data: bytes) -> None:
        assert len(data) == 992 and data[0] == 3
        self.screen = bytes(data[32:])


class CorsairSim(SimPort):
    """Ein Gerät am Kabel (Platz 0) oder ein Empfänger mit Geräten auf den Plätzen 1 bis 7. Nimmt nur Lesebefehle an."""

    def __init__(self, devices: dict[int, int], *, dongle: bool = False, percent: int = 66):
        super().__init__()
        self.devices, self.dongle, self.percent = devices, dongle, percent
        self.charging, self.lists = 2, True
        self.asleep: set[int] = set()

    def write(self, data: bytes) -> None:
        assert len(data) == 65 and data[0] == 0 and data[1] & 0xF8 == 8 and data[2] == 2, "nur lesen"
        slot, prop = data[1] & 7, data[3]
        if slot in self.asleep:
            return
        known = {}
        if slot in self.devices:
            known = {corsair.BATTERY: self.percent * 10 + 3, corsair.CHARGING: self.charging, corsair.PRODUCT_VID: corsair.VID,
                     corsair.PRODUCT_PID: self.devices[slot], corsair.FIRMWARE: 5 | 6 << 8 | 24 << 16}
        elif self.dongle and slot == 0 and self.lists:
            known = {corsair.CHILDREN: sum(1 << s for s in self.devices if s not in self.asleep)}
        value = known.get(prop)
        self.inbox.append(bytes([slot, 1, 0x36]).ljust(64, b"\0"))  # Meldung, die keine Antwort ist
        self.inbox.append(bytes([slot, 2, 5 if value is None else 0, *(value or 0).to_bytes(4, "little")]).ljust(64, b"\0"))


class HeadsetControlSim:
    """Das Programm HeadsetControl mit Ausgabe im Format der Fassung 4"""

    def __init__(self, vid: int = headsets.STEELSERIES, pid: int = 0x2202):
        self.battery = {"status": "BATTERY_AVAILABLE", "level": 75, "voltage_mv": 3900}
        self.device = {
            "status": "success", "device": "Test", "id_vendor": f"0x{vid:04x}", "id_product": f"0x{pid:04x}",
            "capabilities": ["CAP_BATTERY_STATUS", "CAP_EQUALIZER_PRESET", "CAP_EQUALIZER", *headsets.FEATURES],
            "equalizer": {"bands": 3, "baseline": 0, "step": 0.5, "min": -10, "max": 10},
            "equalizer_presets_count": 2, "equalizer_presets": {"flat": [0, 0, 0], "bass boost": [4, 1, 0]},
            "sidetone": {"level": 64, "device_level": 2}, "equalizer_preset": 1, "noise_filter": 2, "headset_volume": {"level": 77, "device_level": 15},
        }
        self.others: list[dict] = []
        self.orders: list[tuple[str, ...]] = []
        self.refuse = False

    def __call__(self, *args: str) -> dict:
        answer = {"api_version": "1.10", "devices": [self.device | {"battery": self.battery}, *self.others]}
        if args:
            self.orders.append(args)
            answer["actions"] = [{"status": "failure" if self.refuse else "success", "value": 0}]
            if args[-2] == "--sidetone":
                self.device["sidetone"]["level"] = int(args[-1])
        return answer


@dataclass(frozen=True)
class SimNode(HidNode):
    port: SimPort | None = field(default=None, repr=False, compare=False)
    descriptor: bytes = field(default=b"", repr=False)

    def open(self) -> SimPort:
        self.port.closed = False
        return self.port


def rapoo_node(port: RapooSim, pid: int = 0x1225, path: str = "/dev/demo0") -> SimNode:
    vendor = (Collection(0xFF00, 8, frozenset({8}), frozenset({6}), frozenset({8})) if port.n54
              else Collection(0xFF00, 14, frozenset({0xBA, 0xBB}), frozenset({0xBA})))
    return SimNode(path, 3, VID_RAPOO, pid, "Rapoo Gaming Device", "demo/input1", collections=(vendor,), port=port)


def rapoo_nodes(port: RapooSim, pid: int = 0x1225, path: str = "/dev/demo0") -> list[SimNode]:
    """Maus mit Seitenrad: zum Hersteller-Kanal gehört ein zweiter Knoten für Tasten"""
    keys = Collection(1, 6, frozenset({1, 2}))
    return [rapoo_node(port, pid, path),
            SimNode(path + "k", 3, VID_RAPOO, pid, "Rapoo Gaming Device Keyboard", "demo/input0", collections=(keys,),
                    port=port.keyboard, descriptor=RapooKeys.DESCRIPTOR)]


def g915_nodes(port: G915Sim, path: str = "/dev/demo1") -> list[SimNode]:
    hub = "/sys/0003:046D:C547.0001"
    channel = Collection(0xFF00, 2, frozenset({0x11}), frozenset({0x11}))
    return [
        SimNode(path, 3, VID_LOGITECH, 0xC547, "Logitech USB Receiver", "demo/input2", sysfs=hub, collections=(channel,),
                port=port),
        SimNode(path + "c", 3, VID_LOGITECH, 0x407C, "Logitech G915 Keyboard", f"demo/input2:{port.number}",
                sysfs=hub + "/0003:046D:407C.0002", collections=(channel,), port=port),
    ]


def hidpp_node(port: HidppSim, pid: int, path: str, name: str = "") -> SimNode:
    channel = Collection(0xFF00, 2, frozenset({0x10, 0x11}), frozenset({0x10, 0x11}))
    return SimNode(path, 3, VID_LOGITECH, pid, name or port.label.decode(), f"{path}/input2", collections=(channel,), port=port)


def razer_blue_node(port: RazerBlueSim, path: str = "/dev/demo5b") -> SimNode:
    return SimNode(path, BUS_BLUETOOTH, razer_ble.VID_BLUETOOTH, 0x00AC, "BSK V3 PRO", uniq="00:00:00:00:00:01",
                   collections=(Collection(1, 2, frozenset({1})),), port=port.open())


def razer_node(port: RazerSim, path: str = "/dev/demo5") -> SimNode:
    return SimNode(path, 3, VID_RAZER, port.model.pid, f"Razer {port.model.name}", f"{path}/input{port.model.index}",
                   collections=(Collection(1, 2),), port=port)


def saiggi_node(port: Tm025Sim, path: str = "/dev/demo7") -> SimNode:
    channel = Collection(saiggi.PAGE, 0, frozenset({4}), frozenset(), frozenset({5, 6}))
    return SimNode(path, 3, 0x04F3, 0x026D, "2.4G Wireless Receiver", f"{path}/input1", collections=(channel,), port=port)


def asus_node(port: AsusSim, path: str = "/dev/demo10") -> SimNode:
    return SimNode(path, 3, asus.VID, port.model.pid, port.model.name, f"{path}/input{port.model.interface}",
                   collections=(Collection(0xFF01, 1),), port=port)


class RedragonSim(SimPort):
    """Speicher einer Redragon mit Holtek-Chip. Schreiben ohne Sitzung gilt wie beim Vorbild nur für das Profil."""

    def __init__(self, pid: int = 0xFC4D):
        super().__init__()
        self.model, self.memory, self.answer = redragon.MODELS[pid], bytearray(0x800), b""
        self.open, self.committed = False, set()
        for p, (base, keys) in enumerate(zip(redragon.BASES, redragon.KEYS, strict=True)):
            self.memory[redragon.POLL + 2 * p] = 2
            for i, code in enumerate(list(self.model.dpi.values())[:50:10]):
                self.memory[base + 2 + 6 * i : base + 7 + 6 * i] = bytes([1, *code, *code])
            for i, slot in enumerate(self.model.slots):
                self.memory[keys + slot : keys + slot + 4] = bytes([0x81 + min(i, 4), 0, 0, 0])
            if self.model.light and not self.model.blocks:
                mode, kind, _ = self.model.light[redragon.STATIC]
                self.memory[redragon.LIGHT + 8 * p : redragon.LIGHT + 8 * p + 8] = bytes([1, 255, 0, 0, mode, 4, kind, 2])
        if self.model.blocks:
            self.memory[redragon.EFFECT] = 0x10
            for address in range(0x448, 0x470, 8):
                self.memory[address : address + 8] = bytes([1, 255, 0, 0, 1, 4, 1, 2])

    def set_feature(self, data: bytes) -> None:
        assert len(data) == 16 and data[0] == redragon.REPORT
        command, address, size = data[1], int.from_bytes(data[2:4], "little"), data[4]
        if command == redragon.READ:
            self.answer = bytes([2, 8, data[2], self.model.reply + data[3], size, 0, 0xFA, 0xFA]) + self.memory[address : address + size]
        elif command == redragon.WRITE:
            assert self.open or address == redragon.PROFILE
            self.memory[address : address + size] = data[8 : 8 + size]
            self.committed.clear()
        elif command == redragon.COMMIT:
            self.committed.add(data[3])
        else:
            assert command == redragon.SESSION
            self.open = data[2] == 0

    def get_feature(self, report: int, length: int) -> bytes:
        return self.answer.ljust(length, b"\0")


def redragon_node(port: RedragonSim, pid: int, path: str = "/dev/demo13") -> SimNode:
    return SimNode(path, 3, redragon.VID, pid, "USB Gaming Mouse", f"{path}/input2",
                   collections=(Collection(redragon.PAGE, 1, features=frozenset({2, 3})),), port=port)


class M690Sim(SimPort):
    """Report 5 nimmt Befehle an, Report 8 liefert den zuletzt verlangten Block."""

    def __init__(self, radio: bool = True, ident: bytes = b"2945", percent: int = 64):
        super().__init__()
        self.banks = (0x21, 0x22) if radio else (0x11, 0x12)
        self.radio, self.ident, self.percent, self.linked, self.last, self.writes = radio, ident, percent, True, 0, 0
        config, keys = bytearray(154), bytearray(88)
        config[:4], config[9], config[0x0A], config[0x0B], config[152] = bytes([8, self.banks[0], 0, 0]), 0x13, 4, 0x25, 0xA5
        for i, index in enumerate((2, 4, 8, 13, 24)):
            config[0x0D + 2 * i] = index
        config[0x45], config[0x46], config[0x48], config[0x4C] = 1, 0x32, 0x30, 0x32
        config[0x66:0x69] = b"\xff\0\0"
        keys[:4] = bytes([8, self.banks[1], 0, 0])
        for place, (_, data) in zip((1, 2, 3, 4, 5, 6, 7, 8), redragon_radio.M690.actions, strict=False):
            keys[4 + 4 * place : 8 + 4 * place] = data
        self.blocks = dict(zip(self.banks, (config, keys), strict=True))

    def set_feature(self, data: bytes) -> None:
        if data[0] == 5:
            assert len(data) == 8 and data[1] in (0x01, 0x80, 0x90, *self.banks)
            self.last = data[1]
            return
        block = self.blocks[data[1]]
        assert len(data) == 520 and data[3] == len(block) - 8 and self.linked
        assert data[152 if len(block) == 154 else 88] == 0xA5
        block[4:] = data[4 : len(block)]
        self.writes += 1

    def get_feature(self, report: int, length: int) -> bytes:
        if report == 8:
            return bytes(self.blocks[self.last]).ljust(length, b"\0")
        value = {0x01: self.ident, 0x80: bytes([self.linked]), 0x90: bytes([1, self.percent] if self.radio else [0, 2])}[self.last]
        return (bytes([5, self.last]) + value).ljust(8, b"\0")


class M719Sim(SimPort):
    """Pakete zu 17 Byte mit der Quersumme 0x55 und ein Speicher, dessen Einträge alle eine Prüfsumme tragen"""

    def __init__(self, tenths: int = 7):
        super().__init__()
        self.memory, self.tenths, self.linked, self.busy = bytearray(0x200), tenths, True, 1
        maker = redragon_radio.M719
        stages = [(0x0C + 4 * i, (*[maker.TABLE[dpi][0]] * 2, maker.TABLE[dpi][1])) for i, dpi in enumerate((400, 800, 1600, 3200, 6400))]
        keys = [(place, tuple(data)) for (_, place), (_, data) in zip(maker.names, maker.actions, strict=False)]
        for address, values in ((0, (1,)), (2, (5,)), (4, (1,)), *stages, *keys, (0xA0, (2, 255, 0, 0, 0x96, 0xFF))):
            self.memory[address : address + len(values) + 1] = bytes([*values, (0x55 - sum(values)) & 0xFF])

    def set_feature(self, data: bytes) -> None:
        assert len(data) == 17 and data[0] == 8 and sum(data) & 0xFF == 0x55
        command, address, size = data[1], int.from_bytes(data[3:5], "big"), data[5]
        assert command in (1, 3, 4, 7, 8)
        if not self.linked and command != 3:
            return
        status, reply = 0, b""
        if command == 3:
            reply, size = bytes([self.linked]), 1
        elif command == 4:
            reply, size = bytes([self.tenths, 0]), 2
        elif command == 8:
            reply = bytes(self.memory[address : address + size])
        elif command == 7:
            assert sum(data[6 : 6 + size]) & 0xFF == 0x55
            status, self.busy = self.busy, 0
            if not status:
                self.memory[address : address + size] = data[6 : 6 + size]
        body = (bytes([9, command, status]) + address.to_bytes(2, "big") + bytes([size]) + reply).ljust(16, b"\0")
        self.inbox.append(body + bytes([(0x55 - sum(body)) & 0xFF]))


class NariSim(SimPort):
    """Antwortet auf Report FF. Jede zweite Abfrage liefert zuerst die alte Kopie wie der echte Adapter."""

    def __init__(self, percent: int = 80, *, extras: bool = False):
        super().__init__()
        self.values = {(0x12, 0x05): bytes([3, 5, 2, 0x0F, 0x28, percent]), (0, 0x81): b"\x60\xb4\xc8", (0x12, 0x41): bytes([1, 15, 0]), (0x07, 0x02): b"1310"}
        if extras:
            self.values |= {(0x02, 0x20): bytes([1, 50, 0]), (0x12, 0x70): bytes([1, 0, 255, 0]), (0x12, 0x71): bytes([200])}
        self.on, self.stale, self.answer, self.writes = True, 1, b"", []

    def set_feature(self, data: bytes) -> None:
        assert len(data) == 64 and data[:3] == b"\xff\x0a\0" and data[3] in (0xFD, 0xFF) and data[6] == 0xF1
        area, command, body = data[5], data[8], data[9 : 8 + data[7]]
        self.answer, self.stale = b"", 1
        if not self.on:
            return
        if data[3] == 0xFF:
            self.writes.append((area, command))
            if (area, command) == (0x0E, 0x01):
                self.values[0, 0x81] = b"\x60\xb4" + body[2:3]
            else:
                assert (area, command) in self.values
                self.values[area, command] = body
        elif (area, command) in self.values:
            value = self.values[area, command]
            self.answer = bytes([0xFF, 0x0F, 5, 0xFE, area, 4, 0x1F, len(value) + 2, command]) + value

    def get_feature(self, report: int, length: int) -> bytes:
        assert report == 0xFF
        if self.stale or not self.answer:
            self.stale = 0
            return b"\xff\x01".ljust(length, b"\0")
        return self.answer.ljust(length, b"\0")


def nari_node(port: NariSim, pid: int = 0x051E, path: str = "/dev/demo15") -> SimNode:
    return SimNode(path, 3, VID_RAZER, pid, f"Razer Razer {nari.MODELS[pid][0]}", f"{path}/input3",
                   collections=(Collection(nari.PAGE, 1, features=frozenset({nari.REPORT})),), port=port)


class Light2Sim(SimPort):
    def __init__(self) -> None:
        super().__init__()
        self.data = bytearray.fromhex("04a001010102a5017f000808001010001818003030004040008080114040000000020200a502010a010000ff00000000000000000000000000000000000000")
        self.data = self.data.ljust(64, b"\0")

    def write(self, frame: bytes) -> None:
        assert len(frame) == 64 and frame[:3] == b"\x04\xa0\x01" and frame[3] in (1, 2)
        if frame[3] == 2:
            assert frame[4:7] == b"\x01\x02\xa5" and frame[36] == 0xA5
            self.data[4:] = frame[4:]
        self.inbox.append(frame[:4] + bytes(self.data[4:]))


class Sgk3Sim(SimPort):
    def __init__(self) -> None:
        super().__init__()
        self.settings = bytearray.fromhex("aa550215000000000000005000000000") + bytes([*range(1, 16), 0, 16, 18, 20]) + bytes(9)
        self.config, self.open, self.busy = bytearray(3 * 0x2A), False, 1
        for base in range(0, 126, 0x2A):
            self.config[base : base + 8] = bytes([6, 5, 4, 0, 0, 255, 0, 0])

    def write(self, frame: bytes) -> None:
        assert len(frame) == 64 and frame[0] == 4 and sum(frame[3:]) == int.from_bytes(frame[1:3], "little")
        command, size, address = frame[3], frame[4], int.from_bytes(frame[5:7], "little")
        if self.busy:
            self.busy = 0
            self.inbox.append(frame[:7] + b"\xfe" + bytes(56))
            return
        data = b""
        if command in (1, 2):
            self.open = command == 1
        elif command == 3:
            data = bytes(self.settings[:size])
        elif command == 4:
            self.settings[:size] = frame[8 : 8 + size]
        elif command == 5:
            data = bytes(self.config[address : address + size])
        else:
            assert command == 6 and self.open
            self.config[address : address + size] = frame[8 : 8 + size]
        self.inbox.append(frame[:7] + b"\x01" + data.ljust(56, b"\0"))


class BlindSim(SimPort):
    """Nimmt Feature-Reports an und verrät nichts, wie Drakonia und Skiller Pro+"""

    def __init__(self) -> None:
        super().__init__()
        self.sent: list[bytes] = []

    def set_feature(self, data: bytes) -> None:
        assert len(data) == 8 and data[0] == 7
        self.sent.append(data)


def sharkoon_node(vid: int, pid: int, port, path: str = "/dev/demo16") -> SimNode:
    page = Collection(0xFF1C, 0x92, inputs=frozenset({4}), outputs=frozenset({4}), features=frozenset({7}))
    return SimNode(path, 3, vid, pid, "Gaming Device", f"{path}/input1", collections=(page,), port=port)


class X600Sim(SimPort):
    """Speicher einer echten HXSJ X600 aus den Prüfdaten von x600-linux-config (MIT)"""

    IMAGE = ("45F80638FF000304050709010701040300020506FF007FFFFFFF00FF00FF00FF0000FFFF000000FFFFFFFF00FFFFFF7805FAC63900FFFFFFFFFFFFFFFEFFFFFF"
             "0101000104000102000108000110000500000700000800001000000101000104000301920108000110000500000700000800000A000047FFFEFFFFFFFFFFFE99")

    def __init__(self) -> None:
        super().__init__()
        self.memory, self.place, self.phase, self.answer, self.uploads = bytearray.fromhex(self.IMAGE).ljust(258, b"\xff"), 0, "", b"", 0
        self.fresh = bytearray()

    def set_feature(self, data: bytes) -> None:
        assert len(data) == 8 and data[0] == 4
        command, body = data[1], bytes(6)
        if command == 4:
            self.place, self.phase = 0, "read" if data[4] == 0xFF else "ready"
        elif command == 5 and self.phase == "read":
            body, self.place = bytes(self.memory[self.place : self.place + 6]), self.place + 6
        elif command == 6:
            self.phase, self.fresh = "write", bytearray()
        elif command == 7:
            assert self.phase == "write"
            body = data[2:8]
            self.fresh += body
        elif command == 8 and self.phase == "write":
            assert len(self.fresh) == 258 and self.fresh[0x2F] == hxsj.checksum(self.fresh[:0x2F]) and self.fresh[0x76] == hxsj.checksum(self.fresh[0x40:0x76])
            self.memory, self.phase, self.uploads = self.fresh, "", self.uploads + 1
        else:
            assert command in (1, 2, 3, 5, 8)
        self.answer = b"\x04" + body + b"\xcc"

    def get_feature(self, report: int, length: int) -> bytes:
        assert (report, length) == (4, 8)
        return self.answer


def x600_node(port: X600Sim, path: str = "/dev/demo17") -> SimNode:
    return SimNode(path, 3, hxsj.VID, hxsj.PID, "Gaming mouse", f"{path}/input1", collections=(Collection(0xFF00, 1, features=frozenset({4})),), port=port)


def redragon_radio_node(port, vid: int = 0x258A, pid: int = 0x002F, path: str = "/dev/demo14") -> SimNode:
    kind, _ = redragon_radio.KINDS[vid, pid]
    pages = (Collection(kind.PAGE, 1, inputs=frozenset({9}), features=frozenset({5, 8})),)
    return SimNode(path, 3, vid, pid, "Wireless Receiver", f"{path}/input1", collections=pages, port=port)


def roccat_nodes(port: RoccatSim, vid: int, pid: int, path: str = "/dev/demo11") -> list[SimNode]:
    board = isinstance(port.model, roccat.Board)
    nodes = [SimNode(path, 3, vid, pid, port.model.name, f"{path}/input{1 if board else port.model.interface}",
                     collections=(Collection(0xFF01, 1, features=frozenset({4, 6, 9, 0x0D, 0x0E, 0x11})),), port=port)]
    if board:
        nodes.append(SimNode(path + "b", 3, vid, pid, port.model.name, f"{path}/input{port.model.led_interface}",
                             collections=(Collection(0xFF00, 1, frozenset({0}), frozenset({0})),), port=port.light))
    return nodes


def kludge_nodes(port: KludgeSim, path: str = "/dev/demo18") -> list[SimNode]:
    name = "SINO WEALTH Gaming KB"
    return [SimNode(path, 3, kludge.VID, kludge.PID, name, f"{path}/input0", collections=(Collection(1, 6, frozenset({0}), frozenset({0})),), port=SimPort()),
            SimNode(path + "b", 3, kludge.VID, kludge.PID, name, f"{path}/input1",
                    collections=(Collection(1, 6, frozenset({1})), Collection(0xFF02, 1, features=frozenset({kludge.REPORT})),
                                 Collection(0xFF00, 1, features=frozenset({sinowealth.COMMAND, sinowealth.TRANSFER}))), port=port)]


def kludge_program(version: int = 0x5000, pid: int = kludge.PID) -> bytes:
    """Ein erfundenes Programm mit echtem USB-Descriptor"""
    about = bytes((0x12, 1, 0x10, 1, 0, 0, 0, 8)) + struct.pack("<3H", kludge.VID, pid, version)
    return (b"\x02\x12\x34" + about + bytes(i * 7 % 251 for i in range(9000)) + bytes((version & 255,)) * 50).ljust(sinowealth.SIZE, b"\0")


class KludgeLoaderSim(SimPort):
    """Der Bootloader von Sinowealth. Den Einsprung hält er getrennt und zeigt ihn beim Lesen vorn. Schreiben löscht nur Bits.

    ``fail``: Befehl und wie oft er scheitert, ``flip``: Stellen, die je Durchgang einmal falsch ankommen."""

    def __init__(self, usb):
        super().__init__()
        self.usb, self.log = usb, []
        self.flash = bytearray(usb.program)
        self.entry, self.enabled, self.open_ = bytes(self.flash[:3]), True, False
        self.at = 0
        self.fail: dict[int, int] = {}
        self.flip: list[int] = []

    def _maybe(self, code: int) -> None:
        if self.fail.get(code, 0):
            self.fail[code] -= 1
            raise HidError(32, "Broken pipe")

    def set_feature(self, report: bytes) -> None:
        code = report[1]
        self.log.append(code)
        self._maybe(code)
        if report[0] == sinowealth.TRANSFER:
            assert code == sinowealth.WRITE_PAGE and len(report) == sinowealth.PAGE + 2
            for i, byte in enumerate(report[2:]):
                self.flash[self.at + i] &= byte
            if self.at == 0 and report[2] == 2:
                self.entry = bytes(report[2:5])
            self.at += sinowealth.PAGE
            return
        assert report[0] == sinowealth.COMMAND and len(report) == 6
        if code == sinowealth.ERASE:
            self.flash[:] = b"\xff" * len(self.flash)
            self.entry, self.enabled, self.open_ = b"\xff" * 3, False, True
        elif code == sinowealth.ENABLE:
            self.enabled = self.open_ = True
        elif code in (sinowealth.READ, sinowealth.WRITE):
            assert report[2:] == b"\0\0\0\xf0"
            self.at = 0
            if code == sinowealth.WRITE and self.flip:
                self.flash[self.flip.pop()] = 0
        elif code == sinowealth.REBOOT:
            self.usb.restart()
            raise HidError(19, "Gerät getrennt")

    def get_feature(self, report_id: int, length: int) -> bytes:
        assert (report_id, length) == (sinowealth.TRANSFER, sinowealth.PAGE + 2)
        self._maybe(sinowealth.READ_PAGE)
        page = bytearray(self.flash[self.at : self.at + sinowealth.PAGE]) if self.open_ else bytearray(sinowealth.PAGE)
        if self.at == 0 and self.open_:
            page[:3] = self.entry
        self.at += sinowealth.PAGE
        return bytes((sinowealth.TRANSFER, sinowealth.READ_PAGE)) + page


class KludgeUsb:
    """Eine RK-M75, die zwischen Betrieb und Bootloader wechselt und sich dabei am USB neu anmeldet"""

    def __init__(self, program: bytes = b"", *, path: str = "/dev/demo18"):
        self.program, self.path, self.caught, self.stays = program or kludge_program(), path, False, False
        self.device, self.loader = KludgeSim(), KludgeLoaderSim(self)
        self.device.switch = self._enter

    def _enter(self) -> None:
        """Eine echte M75 blieb danach auch nach dem Umstecken im Bootloader: Umschalten nimmt dem Programm die Freigabe."""
        self.caught = not self.stays
        self.loader.enabled = self.loader.enabled and self.stays

    def restart(self) -> None:
        """Auch Abziehen und Anstecken: Ohne freigegebenes Programm bleibt sie im Bootloader."""
        self.caught = not self.loader.enabled

    def nodes(self) -> list[SimNode]:
        if self.caught:
            return [SimNode(self.path, 3, *sinowealth.BOOT, "SINO WEALTH USB KEYBOARD", f"{self.path}/input0",
                            collections=(Collection(0xFF00, 1, features=frozenset({sinowealth.COMMAND, sinowealth.TRANSFER})),), port=self.loader)]
        return kludge_nodes(self.device, self.path)


def kludge_radio_nodes(port: KludgeRadioSim, pid: int = 0x0148, path: str = "/dev/demo19") -> list[SimNode]:
    return [SimNode(path, 3, kludge.VID, pid, "SINO WEALTH Gaming KB", f"{path}/input0", collections=(Collection(1, 6, frozenset({0}), frozenset({0})),), port=SimPort()),
            SimNode(path + "b", 3, kludge.VID, pid, "SINO WEALTH Gaming KB", f"{path}/input1",
                    collections=(Collection(0xFF02, 2, frozenset({0x13}), frozenset({0x13})),), port=port)]


def corsair_node(port: CorsairSim, pid: int, path: str = "/dev/demo11") -> SimNode:
    return SimNode(path, 3, corsair.VID, pid, "Corsair Gaming Device", f"{path}/input{corsair.INTERFACE}",
                   collections=(Collection(0xFF42, 1),), port=port)


def headset_node(pid: int = 0x2202, path: str = "/dev/demo12", vid: int = headsets.STEELSERIES, name: str = "SteelSeries Arctis Nova 7",
                 interface: int = 3) -> SimNode:
    return SimNode(path, 3, vid, pid, name, f"{path[:11]}/input{interface}", collections=(Collection(0xFFC0, 1),), port=SimPort())


def beyer_node(port: BeyerSim, path: str = "/dev/demo9") -> SimNode:
    return SimNode(path, 3, 0x2E50, 0x002F, "beyerdynamic MMX 200 wireless", f"{path}/input3",
                   collections=(Collection(0xFF55, 1, frozenset({0x55, 0x07})),), port=port)


def steelseries_node(port: SteelSeriesSim, path: str = "/dev/demo8") -> SimNode:
    return SimNode(path, 3, steelseries.VID, port.pid, port.profile["name"], f"{path}/input{port.profile['endpoint']}",
                   collections=(Collection(0xFFC0, 1),), port=port)


def apex_node(port: ApexSim, path: str = "/dev/demo10") -> SimNode:
    return SimNode(path, 3, steelseries.VID, port.pid, f"SteelSeries {port.model.name}", f"{path}/input{port.model.interface}",
                   collections=(Collection(apex.PAGE, 1, features=frozenset({0})),), port=port)


def lcd_node(port: LcdSim, pid: int = 0xC22D, path: str = "/dev/demo11") -> SimNode:
    return SimNode(path, 3, VID_LOGITECH, pid, "G510 Gaming Keyboard", f"{path}/input1",
                   collections=(Collection(0xFF00, 0, outputs=frozenset({3})),), port=port)


def _sound(name: str, card: str, bus: str, **properties) -> dict:
    return {"name": name, "mute": False, "volume": {"front-left": {"value_percent": "62%"}}, "description": name,
            "properties": {"device.name": card, "device.bus": bus, **properties}}


class DemoFilter:
    """Equalizer auf dem Rechner, der sich nur merkt, was er zeigen soll"""

    def __init__(self, sink: str, channels: list[str]):
        self.place, self.shown, self.stopped = (sink, channels), None, False

    def show(self, gains: list[float]) -> None:
        self.shown = list(gains)

    def stop(self) -> None:
        self.stopped = True


class DemoAudio(audio.Audio):
    """Soundserver mit einem Headset an Bluetooth und dem eingebauten Klang des Rechners"""

    def __init__(self, config, changed, report):
        super().__init__(config, changed, report)
        headset = {"device.description": "MMX 150 wireless", "device.form_factor": "headset"}
        self.sound = {
            "sinks": [_sound("bluez_output.1", "bluez_card.1", "bluetooth", **headset), _sound("alsa_output.pci", "alsa_card.pci", "pci")],
            "sources": [_sound("bluez_input.1", "bluez_card.1", "bluetooth", **headset), _sound("alsa_input.pci", "alsa_card.pci", "pci")],
            "cards": [{"name": "bluez_card.1", "active_profile": "a2dp-sink", "profiles": {
                "off": {"description": "Aus"}, "a2dp-sink": {"description": "Musik (AAC)"},
                "headset-head-unit": {"description": "Sprechen und Hören (mSBC)"}, "a2dp-ldac": {"description": "LDAC", "available": False}}}],
        }
        self.default = "alsa_output.pci"
        self.orders: list[tuple[str, ...]] = []

    _supported = staticmethod(lambda server: True)

    def _filter(self, headset: audio.Headset) -> DemoFilter:
        return DemoFilter(headset.sink["name"], headset.channels)

    def _pactl(self, *args: str) -> str:
        match args:
            case ("-f", "json", "info"):
                return json.dumps({"default_sink_name": self.default})
            case ("-f", "json", "list", what):
                return json.dumps(self.sound[what])
        self.orders.append(args)
        command, name, *rest = args
        kind, _, what = command.removeprefix("set-").partition("-")
        if kind == "default":
            self.default = name if what == "sink" else self.default
            return ""
        entry = next(e for e in self.sound[kind + "s"] if e["name"] == name)
        if what == "volume":
            entry["volume"]["front-left"]["value_percent"] = rest[0]
        elif what == "mute":
            entry["mute"] = rest[0] == "1"
        else:
            entry["active_profile"] = rest[0]
        return ""

    def _watch(self) -> None:
        while not self.stopping:
            self._work(1)


class DemoFwupd:
    """Update-Dienst zum Ausprobieren: ein Empfänger mit Update, ein Gerät auf dem neuesten Stand"""

    def __init__(self):
        self.version = "MPR05.00_B0009"

    def available(self) -> bool:
        return True

    def refresh(self) -> None:
        time.sleep(1)

    def has_source(self) -> bool:
        return True

    def devices(self) -> list[dict]:
        new = "MPR05.01_B0010"
        base = {"vendor": "logitech", "updatable": True, "problem": ""}
        return [
            {**base, "id": "a" * 40, "name": "Bolt Receiver", "version": self.version, "pids": ["c548"],
             "update": new if self.version != new else "", "minutes": 1},
        ]

    def install(self, device_id: str) -> None:
        time.sleep(4)
        self.version = "MPR05.01_B0010"

    def reinstall(self, device_id: str) -> None:
        time.sleep(4)

    def install_file(self, device_id: str, path: str) -> None:
        time.sleep(4)


class DemoSource:
    """App-Updates im Demo-Modus: Es gibt nie eine neue Version, und nichts geht ins Netz."""

    @staticmethod
    def kind() -> str:
        return "installed"

    @staticmethod
    def staged() -> str:
        return ""

    @staticmethod
    def latest() -> None:
        time.sleep(1)


def demo_nodes() -> list[SimNode]:
    office = RapooSim(percent=58)
    return [
        *rapoo_nodes(RapooSim(turning=2.5)), *g915_nodes(G915Sim()), hidpp_node(mx_master(), hidpp.BOLT, "/dev/demo3", "Logitech USB Receiver"),
        hidpp_node(headset(), 0x0AB5, "/dev/demo4", "G733 Gaming Headset"), razer_node(RazerSim()),
        rapoo_node(office, 0x1870, "/dev/demo6"), saiggi_node(Tm025Sim()), steelseries_node(SteelSeriesSim()),
        apex_node(ApexSim()),
        asus_node(AsusSim(asus.find(0x1A68))),
    ]


def fill_demo(config, history) -> None:
    """Beispielwerte, damit die Demo etwas zu zeigen hat."""
    zones = [*key_zones(False), *LAMPS.values()]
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
    config.device("razer-basilisk-v3-pro")["lighting"] = {"source": "app", "effect": "wave", "color": "#44d62c"}
    config.device("logitech-0ab5")["lighting"] = {"source": "app", "effect": "static", "color": "#bf5af2", "logo": "#5ac8fa"}
    now = time.time()
    samples = (("rapoo-vt0-pro-4k-b", 73, 0.35), ("logitech-g915", 84, 0.9), ("logitech-b034", 62, 0.1),
               ("logitech-0ab5", 53, 1.4), ("razer-basilisk-v3-pro", 78, 0.6),
               ("asus-rog-keris-wireless-aimpoint", 75, 0.3), ("saiggi-tm-025", 66, 0.5), ("steelseries-aerox-3-wireless", 85, 0.4))
    for device_id, end, rate in samples:
        for step in range(60, 0, -2):
            history.add(device_id, min(100, round(end + rate * step)), False, now - step * 3600)
