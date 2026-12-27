"""Auslastung und Lautstärke für das Licht: jeder Prozessorkern, der Arbeitsspeicher und der Regler der Tonausgabe.

Gelesen wird nur, solange eine Szene damit läuft oder zu sehen ist, und nichts davon wird gespeichert.
"""

from __future__ import annotations

import logging
import math
import os
import subprocess
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, replace

from .effects import noise, smooth

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Load:
    cores: tuple[float, ...] = (0.0,)  # je Kern von 0 bis 1
    memory: float = 0.0
    volume: float = 0.0
    turned: float = math.inf  # Sekunden, seit jemand an der Lautstärke gedreht hat


def cores(text: str) -> list[tuple[int, int]]:
    """Je Kern alle Takte und die untätigen, aus ``/proc/stat``"""
    found = []
    for line in text.splitlines():
        name, *values = line.split()
        if name.startswith("cpu") and name != "cpu":
            numbers = [int(v) for v in values[:8]]
            found.append((sum(numbers), numbers[3] + numbers[4]))
    return found


def memory(text: str) -> float:
    found = {line.split(":")[0]: int(line.split()[1]) for line in text.splitlines() if ":" in line}
    return 1 - found["MemAvailable"] / found["MemTotal"]


def volume() -> int | None:
    """Lautstärke der Standardausgabe in Prozent, stumm ist 0. None ohne Soundserver"""
    try:
        def ask(what: str) -> str:
            return subprocess.run(["pactl", what, "@DEFAULT_SINK@"], capture_output=True, text=True, timeout=2, check=False, env={**os.environ, "LC_ALL": "C"}).stdout

        found = [int(word[:-1]) for word in ask("get-sink-volume").split() if word.endswith("%") and word[:-1].isdigit()]
        return None if not found else 0 if "yes" in ask("get-sink-mute") else min(100, max(found))
    except (OSError, subprocess.TimeoutExpired):
        return None


class Watcher:
    """``use`` hält das Messen am Laufen, ohne neue Aufrufe endet es nach ``IDLE`` Sekunden."""

    IDLE = 3.0
    PACE = 0.4

    def __init__(self, turned: Callable[[], None] = lambda: None, loudness: Callable[[], int | None] = volume, proc: str = "/proc"):
        self.turned, self.loudness, self.proc = turned, loudness, proc
        self._now, self._turned_at = Load(), -math.inf
        self._last: list[tuple[int, int]] = []
        self._loud: int | None = None
        self._until = 0.0
        self._lock = threading.Lock()
        self._end = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def active(self) -> bool:
        return self._thread is not None

    @property
    def now(self) -> Load:
        return replace(self._now, turned=time.monotonic() - self._turned_at)

    def use(self) -> None:
        with self._lock:
            self._until = time.monotonic() + self.IDLE
            if self._thread is None:
                self._end.clear()
                self._thread = threading.Thread(target=self._run, name="auslastung", daemon=True)
                self._thread.start()

    def stop(self) -> None:
        with self._lock:
            self._until, thread = 0.0, self._thread
        self._end.set()
        if thread and thread is not threading.current_thread():
            thread.join(timeout=5)

    def _run(self) -> None:
        try:
            while True:
                with self._lock:
                    if time.monotonic() >= self._until:
                        self._thread = None
                        return
                self.measure()
                self._end.wait(self.PACE)
        except Exception:
            log.exception("Auslastung für das Licht")
            with self._lock:
                self._thread = None
        finally:
            self._loud = None  # was sich in der Pause geändert hat, zählt nicht als Drehen

    def measure(self) -> None:
        shares, used = self._now.cores, self._now.memory
        try:
            with open(f"{self.proc}/stat") as file:
                fresh = cores(file.read())
            with open(f"{self.proc}/meminfo") as file:
                used = memory(file.read())
            if len(fresh) == len(self._last):
                shares = tuple(max(0.0, min(1.0, 1 - (idle - before) / (total - then))) if total > then else 0.0
                               for (total, idle), (then, before) in zip(fresh, self._last, strict=True))
            self._last = fresh
        except (OSError, ValueError, KeyError, IndexError, ZeroDivisionError):
            log.debug("Auslastung nicht lesbar", exc_info=True)
        loud, before = self.loudness(), self._loud
        self._loud = loud
        self._now = Load(shares or (0.0,), used, (loud or 0) / 100)
        if loud is not None and before is not None and loud != before:
            self._turned_at = time.monotonic()
            self.turned()


def imagined(t: float) -> Load:
    """Gedachte Werte für die Galerie und die Vorführung"""
    step, part = int(t), t % 1
    shares = tuple(smooth(noise(i, step, 41), noise(i, step + 1, 41), part) ** 1.4 for i in range(12))
    around = t % 9
    return Load(shares, 0.55 + 0.1 * math.sin(t * 0.2), 0.3 + 0.5 * noise(int(t / 9), 5) + 0.05 * int(min(around, 2) * 4) / 2, around if around < 5 else math.inf)
