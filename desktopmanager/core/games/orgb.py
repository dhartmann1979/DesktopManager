"""Server für Programme, die OpenRGB ansprechen, etwa Artemis oder Mods mit eigener Beleuchtung.

Er zeigt die Geräte von DesktopManager so, wie es der Server von OpenRGB täte (Protokoll Fassung 4). Beide brauchen
Anschluss 6742, deshalb ist er ab Werk ausgeschaltet und läuft nicht neben OpenRGB.
"""

from __future__ import annotations

import math
import socketserver
import struct

from .. import openrgb
from ..keys import KEYS, MODIFIERS
from ..openrgb import COLORS_LED, HEADER, KINDS, MAGIC, NO_LED, PER_LED, UPDATE_LEDS, Mode
from .frame import Color, Frame, address, bgr
from .source import Source

VERSION = 4
UPDATE_ONE = 1052
LIMIT = 1024 * 1024
TYPES = {kind: number for number, kind in KINDS.items()}


def _text(value: str) -> bytes:
    raw = value.encode()[:200] + b"\0"
    return struct.pack("<H", len(raw)) + raw


def _label(device: dict, led: int) -> str:
    """So nennt OpenRGB Tasten; Programme suchen danach"""
    if device["caps"]["leds"]["kind"] == "keys":
        usage = address(led)
        names = {u: label for u, (label, _) in KEYS.items()} | {u: label for label, _, u in MODIFIERS.values()}
        if usage in names:
            return f"Key: {names[usage]}"
    return f"LED {led}"


def _matrix(leds: dict) -> bytes:
    """Raster mit der Nummer der LED auf jedem Feld"""
    wide, high = (max(1, math.ceil(side)) for side in leds["size"])
    cells = [NO_LED] * (wide * high)
    for number, (_, x, y) in enumerate(leds["list"]):
        place = min(high - 1, int(y)) * wide + min(wide - 1, int(x))
        if cells[place] == NO_LED:
            cells[place] = number
    return struct.pack(f"<HII{len(cells)}I", 8 + 4 * len(cells), high, wide, *cells)


def describe(device: dict, colors: dict[int, Color], version: int) -> bytes:
    """Ein Gerät im Aufbau von OpenRGB: ein Modus „Direct“ und eine Zone mit allen LEDs"""
    leds = device["caps"]["leds"]
    count, flat = len(leds["list"]), leds["size"][1] <= 1
    data = struct.pack("<i", TYPES.get(device["kind"], 11)) + _text(device["name"])  # 11: Sonstiges
    if version >= 1:
        data += _text("DesktopManager")
    data += _text(device["name"]) + _text("") + _text("") + _text(f"DesktopManager: {device['id']}")
    data += struct.pack("<Hi", 1, 0) + Mode("Direct", 0, PER_LED, [0, 0, 0], [0, 0, 0], [0, 0], 0, COLORS_LED, []).pack(version)
    data += struct.pack("<H", 1) + _text("LEDs") + struct.pack("<IIII", 1 if flat else 2, count, count, count)
    data += struct.pack("<H", 0) if flat else _matrix(leds)
    if version >= 4:
        data += struct.pack("<H", 0)
    data += struct.pack("<H", count) + b"".join(_text(_label(device, led)) + struct.pack("<I", 0) for led, _, _ in leds["list"])
    data += struct.pack("<H", count) + b"".join(struct.pack("<BBBx", *colors.get(led, (0, 0, 0))) for led, _, _ in leds["list"])
    return struct.pack("<I", len(data) + 4) + data


class Remote(Source):
    api = "OpenRGB"

    def __init__(self, name: str):
        super().__init__(name)
        self.colors: dict[str, dict[int, Color]] = {}

    def frame(self, t: float) -> Frame:
        with self.lock:
            return Frame(direct={device: dict(colors) for device, colors in self.colors.items()})


class Client(socketserver.BaseRequestHandler):
    """Ein verbundenes Programm. Als Quelle zählt es erst, wenn es Farben schickt."""

    def handle(self) -> None:
        self.version, self.name, self.source = 0, "OpenRGB-Programm", None
        self.request.settimeout(None)
        self.devices = self._lit()
        try:
            while head := self._take(HEADER.size):
                magic, index, packet, size = HEADER.unpack(head)
                if magic != MAGIC or size > LIMIT:
                    return
                self._answer(index, packet, self._take(size) if size else b"")
        except (OSError, struct.error, EOFError):
            pass
        finally:
            if self.source:
                self.source.close()

    def _take(self, size: int) -> bytes:
        found = b""
        while len(found) < size:
            part = self.request.recv(size - len(found))
            if not part:
                if found:
                    raise EOFError
                return b""
            found += part
        return found

    def _lit(self) -> list[dict]:
        return [d for d in self.server.games.devices() if d["caps"].get("leds")]

    def _send(self, index: int, packet: int, data: bytes) -> None:
        self.request.sendall(HEADER.pack(MAGIC, index, packet, len(data)) + data)

    def _answer(self, index: int, packet: int, data: bytes) -> None:
        match packet:
            case openrgb.COUNT:
                self.devices = self._lit()
                self._send(0, packet, struct.pack("<I", len(self.devices)))
            case openrgb.PROTOCOL:
                self.version = min(VERSION, struct.unpack_from("<I", data)[0])
                self._send(0, packet, struct.pack("<I", VERSION))
            case openrgb.CLIENT_NAME:
                self.name = data.rstrip(b"\0").decode(errors="replace")[:80] or self.name
            case 150:  # Profile: keine
                self._send(0, packet, struct.pack("<IH", 6, 0))
            case openrgb.DATA if index < len(self.devices):
                version = min(VERSION, struct.unpack_from("<I", data)[0]) if len(data) >= 4 else 0
                device = self.devices[index]
                shown = self.source.colors.get(device["id"], {}) if self.source else {}
                self._send(index, packet, describe(device, shown, version))
            case openrgb.UPDATE_LEDS | 1051 | 1052 if index < len(self.devices):
                self._paint(self.devices[index], packet, data)
            case _:
                pass  # Moduswechsel: „Direct“ ist der einzige

    def _paint(self, device: dict, packet: int, data: bytes) -> None:
        leds = [led for led, _, _ in device["caps"]["leds"]["list"]]
        if packet == UPDATE_ONE:
            place, color = struct.unpack_from("<iI", data)
            found = {leds[place]: bgr(color)} if 0 <= place < len(leds) else {}
        else:
            start = 4 if packet == UPDATE_LEDS else 8
            count = min(struct.unpack_from("<H", data, start)[0], (len(data) - start - 2) // 4)
            found = {led: bgr(c) for led, c in zip(leds, struct.unpack_from(f"<{count}I", data, start + 2))}
        if self.source is None or self.source.gone:
            self.source = Remote(self.name)
            self.server.games.add(self.source)
        with self.source.lock:
            self.source.colors.setdefault(device["id"], {}).update(found)
        self.source.touch(changed=True)

