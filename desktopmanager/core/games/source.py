"""Ein Spiel oder Programm, das gerade Licht schickt"""

from __future__ import annotations

import math
import threading
import time
from collections.abc import Callable

from .frame import Frame

HOST = "127.0.0.1"


class Source:
    api = ""

    def __init__(self, name: str, silence: float = math.inf):
        self.name = name or "Spiel"
        self.silence = silence  # Sekunden ohne Lebenszeichen, nach denen das Licht zurückkehrt
        self.seen = self.changed_at = time.monotonic()
        self.lock = threading.Lock()
        self._closed = False
        self.notify: Callable[[], None] = lambda: None

    def touch(self, *, changed: bool = False) -> None:
        self.seen = time.monotonic()
        if changed:
            self.changed_at = self.seen
            self.notify()

    def close(self) -> None:
        self._closed = True
        self.notify()

    @property
    def gone(self) -> bool:
        return self._closed or time.monotonic() - self.seen > self.silence

    @property
    def moving(self) -> bool:
        return False

    def frame(self, t: float) -> Frame:
        raise NotImplementedError
