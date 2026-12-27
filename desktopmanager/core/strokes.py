"""Tastendrücke und Mausklicks für das Licht: liest an Tastaturen und Mäusen mit, welche Taste gerade gedrückt wurde.

Mitgelesen wird nur, solange das Lichtstudio eine Ebene zeigt, die darauf reagiert. Gemerkt wird je Druck nur die Lage
der Taste, für wenige Sekunden und nur im Arbeitsspeicher. Nichts davon wird gespeichert, protokolliert oder verschickt.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

from .effects import CLICKS, KEEP, noise
from .keys import LAMPS, MEDIA, zone_of
from .wake import Wake

log = logging.getLogger(__name__)

KEYBOARD, CONSUMER, BUTTONS = 0x07, 0x0C, 0x09
PACE = 0.025  # So oft wird nach Klicks gesehen. Mäuse melden sich bis zu achttausendmal je Sekunde, das soll niemanden wecken
LAMP_USAGES = {MEDIA[name][1]: zone for name, zone in LAMPS.items() if name in MEDIA}
TWICE = 0.03  # Funk-Empfänger melden denselben Druck manchmal auf zwei Wegen


@dataclass(frozen=True)
class Field:
    """Ein Stück eines Input-Reports: ``count`` Werte zu je ``size`` Bit ab Bit ``start``"""

    start: int
    size: int
    count: int
    page: int
    usages: tuple[int, ...]  # bei einzelnen Schaltern einer je Wert
    first: int  # sonst: Taste zum kleinsten Wert
    low: int
    single: bool


def fields(descriptor: bytes) -> dict[int, list[Field]]:
    """Wo in den Input-Reports Tasten und Medientasten stehen, nach Report-ID"""
    found: dict[int, list[Field]] = {}
    ends: dict[int, int] = {}
    stack, state = [], {"page": 0, "size": 0, "count": 0, "id": 0, "low": 0}
    usages: list[int] = []
    least = most = None
    pos = 0
    while pos < len(descriptor):
        prefix = descriptor[pos]
        if prefix == 0xFE:
            pos += 3 + (descriptor[pos + 1] if pos + 1 < len(descriptor) else 0)
            continue
        length = (0, 1, 2, 4)[prefix & 3]
        value = int.from_bytes(descriptor[pos + 1 : pos + 1 + length], "little")
        pos += 1 + length
        match prefix & 0xFC:
            case 0x04:
                state["page"] = value
            case 0x14:
                state["low"] = value
            case 0x74:
                state["size"] = value
            case 0x94:
                state["count"] = value
            case 0x84:
                state["id"] = value
            case 0xA4:
                stack.append(dict(state))
            case 0xB4 if stack:
                state = stack.pop()
            case 0x08:
                usages.append(value & 0xFFFF)
            case 0x18:
                least = value & 0xFFFF
            case 0x28:
                most = value & 0xFFFF
            case 0x80:
                report, size, count = state["id"], state["size"], state["count"]
                start = ends.get(report, 0)
                ends[report] = start + size * count
                single = bool(value & 2)
                if not value & 1 and state["page"] in (KEYBOARD, CONSUMER, BUTTONS) and 0 < size <= 32 and count <= 1024:
                    listed = usages or (list(range(least, most + 1)) if single and least is not None and most is not None else [])
                    if not single or listed:
                        found.setdefault(report, []).append(Field(
                            start, size, count, state["page"], tuple(listed[:count]) if single else (), least or 0, state["low"], single))
        if prefix & 0x0C == 0:  # Input, Output, Feature und Collections verbrauchen die lokalen Angaben
            usages, least, most = [], None, None
    return found


def held(report: bytes, plan: dict[int, list[Field]]) -> tuple[int, set[tuple[int, int]]] | None:
    """Report-ID und die gedrückten Tasten darin als (Usage-Seite, Usage)"""
    number = 0
    if 0 not in plan:
        if not report or report[0] not in plan:
            return None
        number, report = report[0], report[1:]
    bits, room, down = int.from_bytes(report, "little"), len(report) * 8, set()
    for part in plan[number]:
        for index in range(part.count):
            at = part.start + index * part.size
            if at + part.size > room:
                break
            value = bits >> at & (1 << part.size) - 1
            if not value:
                continue
            if part.single:
                if index < len(part.usages):
                    down.add((part.page, part.usages[index]))
            elif value >= part.low:
                down.add((part.page, part.first + value - part.low))
    if down & {(KEYBOARD, 1), (KEYBOARD, 2), (KEYBOARD, 3)}:  # zu viele Tasten auf einmal, die Tastatur weiß nicht welche
        return None
    return number, down


def zone(page: int, usage: int) -> int | None:
    if page == CONSUMER:
        return LAMP_USAGES.get(usage)
    if page == BUTTONS:
        return 2000 + usage if 2000 + usage in CLICKS else None
    if usage == 0x31:  # die Rautetaste neben Enter, viele ISO-Tastaturen melden sie wie den Backslash der US-Tastatur
        usage = 0x32
    return zone_of(usage) if 4 <= usage <= 0xA4 or 0xE0 <= usage <= 0xE7 else None


class Strokes:
    """Die letzten Tastendrücke. ``use`` hält das Mitlesen am Laufen, ohne neue Aufrufe endet es nach ``IDLE`` Sekunden."""

    IDLE = 3.0
    AGAIN = 5.0  # Sekunden bis zur nächsten Suche nach Tastaturen

    def __init__(self, nodes: Callable[[], list], pressed: Callable[[], None] = lambda: None, sysfs: str = "/sys/class/hidraw"):
        self.nodes, self.pressed, self.sysfs = nodes, pressed, sysfs
        self._last: deque[tuple[int, float, int]] = deque(maxlen=40)
        self._count = 0
        self._until = 0.0
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._wake = Wake()

    @property
    def active(self) -> bool:
        return self._thread is not None

    def use(self) -> None:
        with self._lock:
            self._until = time.monotonic() + self.IDLE
            if self._thread is None:
                self._thread = threading.Thread(target=self._run, name="tastendruck", daemon=True)
                self._thread.start()

    def stop(self) -> None:
        with self._lock:
            self._until, thread = 0.0, self._thread
        self._wake.set()
        if thread and thread is not threading.current_thread():
            thread.join(timeout=2)

    def press(self, zone: int) -> None:
        now = time.monotonic()
        if any(z == zone and now - at < TWICE for z, at, _ in self._last):
            return
        self._count += 1
        self._last.append((zone, now, self._count))
        self.pressed()

    def recent(self) -> list[tuple[int, float, int]]:
        """[(Zone, Sekunden seit dem Druck, laufende Nummer)]"""
        now = time.monotonic()
        while self._last and now - self._last[0][1] > KEEP:
            self._last.popleft()
        return [(zone, now - at, number) for zone, at, number in tuple(self._last)]

    # Thread

    def _run(self) -> None:
        opened: dict[str, tuple[int, dict, dict]] = {}  # Schlüssel des Knotens -> Datei, Aufbau, gedrückte Tasten je Report
        try:
            seen, again = None, 0.0
            while True:
                with self._lock:
                    left = self._until - time.monotonic()
                    if left <= 0:
                        self._thread = None
                        return
                there = sorted(name for name in os.listdir("/dev") if name.startswith("hidraw"))
                if there != seen or time.monotonic() >= again:  # auch ohne Änderung, die Zugriffsrechte kommen etwas später
                    seen, again = there, time.monotonic() + self.AGAIN
                    self._open(opened)
                mice = any(self._mouse(plan) for _, plan, _ in opened.values())
                if self._wake.wait(min(left, PACE) if mice else left, *(fd for fd, plan, _ in opened.values() if not self._mouse(plan))):
                    continue
                for key, (fd, plan, down) in list(opened.items()):
                    if not self._read(fd, plan, down):
                        os.close(fd)
                        del opened[key]
        except Exception:
            log.exception("Tastendrücke für das Licht")
            with self._lock:
                self._thread = None
        finally:
            for fd, _, _ in opened.values():
                os.close(fd)
            self._last.clear()

    @staticmethod
    def _mouse(plan: dict) -> bool:
        return any(part.page == BUTTONS for parts in plan.values() for part in parts)

    def _open(self, opened: dict) -> None:
        nodes = {n.key: n for n in self.nodes() if any((c.page, c.usage) in ((1, 6), (1, 2)) for c in n.collections)}
        for key in [k for k in opened if k not in nodes]:
            os.close(opened.pop(key)[0])
        for key, node in nodes.items():
            if key in opened:
                continue
            try:
                with open(f"{self.sysfs}/{os.path.basename(node.path)}/device/report_descriptor", "rb") as file:
                    plan = fields(file.read())
                if plan:
                    opened[key] = os.open(node.path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC), plan, {}
            except OSError as error:
                log.info("Tastendrücke von %s: %s", node.name, error.strerror)

    def _read(self, fd: int, plan: dict, down: dict) -> bool:
        """Alles, was da ist. False: Das Gerät ist weg."""
        while True:
            try:
                report = os.read(fd, 256)
            except BlockingIOError:
                return True
            except OSError:
                return False
            if not report:
                return False
            if (found := held(report, plan)) is None:
                continue
            number, now = found
            for page, usage in sorted(now - down.get(number, set())):
                if (led := zone(page, usage)) is not None:
                    self.press(led)
            down[number] = now


def typing(t: float) -> list[tuple[int, float, int]]:
    """Gedachtes Tippen für die Galerie und die Vorführung"""
    pace, found = 0.21, []
    for number in range(int(t / pace), int((t - KEEP) / pace), -1):
        if noise(number, 77) < 0.75:
            if noise(number, 9) > 0.8:
                found.append((2001 if noise(number, 6) < 0.7 else 2002, t - number * pace, number))
                continue
            found.append((1 + int(noise(number, 31) * 26) if noise(number, 5) < 0.85 else 41, t - number * pace, number))
    return found[::-1]
