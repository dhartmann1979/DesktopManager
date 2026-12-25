"""Musik für das Licht: hört mit, was der Rechner gerade abspielt, und macht daraus Pegel je Tonhöhe.

Aufgenommen wird die Ausgabe des Rechners, nicht das Mikrofon, und nur, solange eine Szene mit einem Musikeffekt läuft oder
zu sehen ist. Vom Ton bleiben nur zwölf Zahlen im Arbeitsspeicher. Nichts davon wird gespeichert oder verschickt.
"""

from __future__ import annotations

import array
import cmath
import logging
import math
import os
import select
import shutil
import subprocess
import threading
import time
from itertools import pairwise

from .effects import noise, smooth

log = logging.getLogger(__name__)

RATE, SIZE, HOP = 12000, 512, 480  # Hertz, Länge eines Ausschnitts und neue Werte je Bild
BANDS = 12
EDGES = [2 + round((SIZE / 2 - 3) * (math.pow(60, i / BANDS) - 1) / 59) for i in range(BANDS + 1)]
WINDOW = [0.5 - 0.5 * math.cos(math.tau * i / SIZE) for i in range(SIZE)]
FLOOR = 0.004  # leiser gilt als Stille
COMMAND = ("parec", "--device=@DEFAULT_MONITOR@", "--raw", "--format=s16le", f"--rate={RATE}", "--channels=1", "--latency-msec=30",
           "--client-name=DesktopManager", "--stream-name=Licht zur Musik")
Sound = tuple[list[float], float]  # Pegel von tief nach hoch und der Bass, alles von 0 bis 1
SILENCE: Sound = ([0.0] * BANDS, 0.0)


def _fft(values: list) -> list[complex]:
    count = len(values)
    if count == 1:
        return values
    even, odd = _fft(values[::2]), _fft(values[1::2])
    turned = [o * w for o, w in zip(odd, _turns(count), strict=True)]
    return [e + o for e, o in zip(even, turned, strict=True)] + [e - o for e, o in zip(even, turned, strict=True)]


_TURNS: dict[int, list[complex]] = {}


def _turns(count: int) -> list[complex]:
    if count not in _TURNS:
        _TURNS[count] = [cmath.exp(-1j * math.tau * i / count) for i in range(count // 2)]
    return _TURNS[count]


def bands(samples: list[float]) -> list[float]:
    """Stärke in zwölf Tonbereichen, für ``SIZE`` Werte von -1 bis 1"""
    found = _fft([v * w for v, w in zip(samples, WINDOW, strict=True)])
    return [max(abs(v) for v in found[low : max(low + 1, high)]) * 4 / SIZE for low, high in pairwise(EDGES)]


class Meter:
    """Macht aus Stärken ruhige Pegel: schnell hinauf, langsam hinab und unabhängig von der Lautstärke"""

    def __init__(self) -> None:
        self.levels, self.top, self.bass = [0.0] * BANDS, FLOOR, 0.0

    def feed(self, samples: list[float]) -> Sound:
        raw = [v * (1 + 0.35 * i) for i, v in enumerate(bands(samples))]  # hohe Töne sind von Natur aus schwächer
        self.top = max(FLOOR, max(raw), self.top * 0.995)
        for i, value in enumerate(raw):
            wanted = math.sqrt(value / self.top) if value > FLOOR / 4 else 0.0
            self.levels[i] = wanted if wanted > self.levels[i] else self.levels[i] * 0.82 + wanted * 0.18
        low = max(self.levels[:3]) ** 2
        self.bass = min(low, self.bass + 0.45) if low > self.bass else self.bass * 0.86 + low * 0.14  # weich, damit nichts flackert
        return list(self.levels), self.bass


class Listener:
    """``use`` hält das Mithören am Laufen, ohne neue Aufrufe endet es nach ``IDLE`` Sekunden."""

    IDLE = 3.0
    AGAIN = 5.0

    def __init__(self, command: tuple[str, ...] = COMMAND):
        self.command = command
        self.now: Sound = SILENCE
        self._until = 0.0
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None

    @property
    def active(self) -> bool:
        return self._thread is not None

    @property
    def possible(self) -> bool:
        return shutil.which(self.command[0]) is not None

    def use(self) -> None:
        with self._lock:
            self._until = time.monotonic() + self.IDLE
            if self._thread is None and self.possible:
                self._thread = threading.Thread(target=self._run, name="musik", daemon=True)
                self._thread.start()

    def stop(self) -> None:
        with self._lock:
            self._until, thread = 0.0, self._thread
        if thread and thread is not threading.current_thread():
            thread.join(timeout=2)

    def _wanted(self) -> bool:
        with self._lock:
            if time.monotonic() < self._until:
                return True
            self._thread = None
            return False

    def _run(self) -> None:
        try:
            while self._wanted():
                try:
                    self._hear()
                except OSError as error:
                    log.info("Musik für das Licht: %s", error)
                self.now = SILENCE
                again = time.monotonic() + self.AGAIN  # der Soundserver ist weg oder startet neu
                while time.monotonic() < again and time.monotonic() < self._until:
                    time.sleep(0.1)
        except Exception:
            log.exception("Musik für das Licht")
            with self._lock:
                self._thread = None

    def _hear(self) -> None:
        program = subprocess.Popen(self.command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        meter, samples, rest = Meter(), [0.0] * SIZE, b""
        try:
            while time.monotonic() < self._until:
                if not select.select([program.stdout], [], [], 0.3)[0]:
                    self.now = SILENCE  # manche Soundserver schicken bei Stille gar nichts
                    continue
                data = os.read(program.stdout.fileno(), 65536)
                if not data:
                    return
                rest += data
                if len(rest) < HOP * 2:
                    continue
                even = len(rest) & ~1
                fresh, rest = array.array("h", rest[max(0, even - SIZE * 2) : even]), rest[even:]
                samples = (samples + [v / 32768 for v in fresh])[-SIZE:]
                self.now = meter.feed(samples)
        finally:
            program.kill()
            program.wait()
            program.stdout.close()


def dancing(t: float) -> Sound:
    """Gedachte Musik für die Galerie und die Vorführung: ein ruhiger Takt mit wechselnden Tönen"""
    beat = t * 1.8
    bass = math.exp(-(beat % 1) * 3.2)
    step, part = int(t * 5), t * 5 % 1
    levels = [smooth(noise(i, step, 3), noise(i, step + 1, 3), part) * (0.95 - 0.035 * i) for i in range(BANDS)]
    return [max(bass * 0.95, levels[0]), max(bass * 0.8, levels[1]), *levels[2:]], bass
