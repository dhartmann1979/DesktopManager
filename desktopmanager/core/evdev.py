"""Liest Achsen und Tasten eines Eingabegeräts aus ``/dev/input/event*`` und lässt es kurz rütteln.

Gelesen wird nur, solange die Seite eines Controllers offen ist. Das Gerät bleibt dabei für Spiele frei.
"""

from __future__ import annotations

import os
import socket
import struct
import sys
import time
from collections import deque
from dataclasses import dataclass
from statistics import median

if sys.platform != "win32":
    import fcntl

EV_SYN, EV_KEY, EV_ABS, EV_FF, EV_REL = 0, 1, 3, 0x15, 2
SYN_REPORT, SYN_DROPPED = 0, 3
FF_RUMBLE, FF_CONSTANT = 0x50, 0x52
EVENT = struct.Struct("llHHi")
BTN_MISC = 0x100
SPACENAV = "run/spnav.sock"
KEY_BYTES = 0x300 // 8


def _ioc(way: int, number: int, size: int) -> int:
    return way << 30 | size << 16 | ord("E") << 8 | number


@dataclass
class Axis:
    code: int
    value: int = 0
    min: int = 0
    max: int = 0
    fuzz: int = 0
    flat: int = 0
    resolution: int = 0


class Node:
    """Ein geöffneter Eingang mit seinem augenblicklichen Stand"""

    def __init__(self, path: str, axes: list[int], ways: list[int] = ()):
        self.fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        try:
            self.axes = {code: self._axis(code) for code in axes}
            self.axes |= {code: Axis(code, 0, -350, 350) for code in ways if code not in self.axes}  # so weit geht die Kappe einer 3D-Maus
            self.keys = self._held()
        except OSError:
            self.close()
            raise
        self.gaps: deque[float] = deque(maxlen=400)  # Abstände zwischen zwei Meldungen in Sekunden
        self._last = 0.0
        self._lost = False
        self._ways, self._moved = set(ways), 0.0

    def close(self) -> None:
        if self.fd >= 0:
            os.close(self.fd)
            self.fd = -1

    def _axis(self, code: int) -> Axis:
        data = fcntl.ioctl(self.fd, _ioc(2, 0x40 + code, 24), bytes(24))
        return Axis(code, *struct.unpack("6i", data))

    def _held(self) -> set[int]:
        data = fcntl.ioctl(self.fd, _ioc(2, 0x18, KEY_BYTES), bytes(KEY_BYTES))
        return {byte * 8 + bit for byte, bits in enumerate(data) if bits for bit in range(8) if bits >> bit & 1}

    def poll(self) -> bool:
        """Holt alles ab, was seit dem letzten Mal ankam. True, wenn sich etwas geändert hat."""
        changed = False
        while True:
            try:
                data = os.read(self.fd, EVENT.size * 256)
            except BlockingIOError:
                return self._rest() or changed
            for seconds, micros, kind, code, value in EVENT.iter_unpack(data):
                changed |= self._take(seconds + micros / 1e6, kind, code, value)

    def _rest(self) -> bool:
        """Wege melden nur Bewegung. Kommt nichts mehr, steht die Kappe wieder in der Mitte."""
        if not self._moved or time.monotonic() - self._moved < 0.15:
            return False
        self._moved = 0.0
        for code in self._ways:
            self.axes[code].value = 0
        return True

    def _take(self, at: float, kind: int, code: int, value: int) -> bool:
        if kind == EV_SYN:
            if code == SYN_DROPPED:
                self._lost = True
            elif self._lost:  # Meldungen gingen verloren, also den Stand neu lesen
                self._lost, self._last = False, 0.0
                self.axes |= {axis: self._axis(axis) for axis in self.axes if axis not in self._ways}
                self.keys = self._held()
                return True
            else:
                if self._last and 0 < at - self._last < 0.1:  # längere Pausen heißen nur: niemand bewegt etwas
                    self.gaps.append(at - self._last)
                self._last = at
            return False
        if self._lost:
            return False
        if kind == EV_ABS and code in self.axes:
            self.axes[code].value = value
            return True
        if kind == EV_REL and code in self._ways:
            self.axes[code].value, self._moved = value, time.monotonic()
            return True
        if kind == EV_KEY:
            self.keys.add(code) if value else self.keys.discard(code)
            return True
        return False

    @property
    def rate(self) -> int:
        """Meldungen je Sekunde, gemessen in Bewegung. 0: noch zu wenig gesehen"""
        return round(1 / median(self.gaps)) if len(self.gaps) >= 50 else 0


class Spacenav:
    """Der Dienst spacenavd behält die 3D-Maus für sich und gibt ihre Bewegungen über einen Socket weiter (Protokoll 0: acht Zahlen)."""

    rate = 0  # der Dienst fasst Meldungen zusammen

    def __init__(self, path):
        self.socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM | socket.SOCK_CLOEXEC)
        try:
            self.socket.connect(str(path))
        except OSError:
            self.close()
            raise
        self.socket.setblocking(False)
        self.axes = {code: Axis(code, 0, -350, 350) for code in range(6)}
        self.keys: set[int] = set()
        self._rest = b""

    def close(self) -> None:
        self.socket.close()

    def poll(self) -> bool:
        changed = False
        while True:
            try:
                data = self.socket.recv(4096)
            except BlockingIOError:
                return changed
            if not data:
                raise OSError("spacenavd hat die Verbindung beendet.")
            data = self._rest + data
            whole = len(data) // 32 * 32
            self._rest = data[whole:]
            for kind, *values in struct.iter_unpack("8i", data[:whole]):
                changed = True
                if kind == 0:
                    for code, value in enumerate(values[:6]):
                        self.axes[code].value = value
                elif kind in (1, 2):
                    (self.keys.add if kind == 1 else self.keys.discard)(BTN_MISC + values[0])


def shake(path: str, *, strong: int = 0, weak: int = 0, push: int = 0, milliseconds: int = 400) -> None:
    """Kurze Vibration (0 bis 100 je Motor) oder ein kurzer Zug am Lenkrad (``push`` von -100 bis 100)"""
    fd = os.open(path, os.O_RDWR | os.O_CLOEXEC)
    try:
        if push:
            kind, body = FF_CONSTANT, struct.pack("h4H", round(abs(push) * 327.67), 0, 0, 0, 0)
        else:
            kind, body = FF_RUMBLE, struct.pack("2H", round(strong * 655.35), round(weak * 655.35))
        direction = 0x4000 if push >= 0 else 0xC000
        effect = bytearray(struct.pack("HhHHHHH2x", kind, -1, direction, 0, 0, milliseconds, 0) + body.ljust(32, b"\0"))
        fcntl.ioctl(fd, _ioc(1, 0x80, len(effect)), effect, True)
        number = struct.unpack_from("h", effect, 2)[0]
        os.write(fd, EVENT.pack(0, 0, EV_FF, number, 1))
        time.sleep(milliseconds / 1000 + 0.05)
        os.write(fd, EVENT.pack(0, 0, EV_FF, number, 0))
        fcntl.ioctl(fd, _ioc(1, 0x81, 4), number)
    finally:
        os.close(fd)  # der Kernel nimmt damit auch jede übrige Wirkung zurück
