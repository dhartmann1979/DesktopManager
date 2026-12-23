"""Seite „Spiele“: Zustand der Schnittstellen und die gefundenen Spiele für die Oberfläche"""

from __future__ import annotations

import json

from .qt import Property, QtCore, Signal, Slot


class GamesBridge(QtCore.QObject):
    changed = Signal()
    _outside = Signal()  # kommt auch aus anderen Threads
    _told = Signal(str, bool)

    def __init__(self, backend):
        super().__init__()
        self.manager, self.games = backend.manager, backend.manager.games
        self._outside.connect(self.changed)
        self._told.connect(backend.toast)
        self.games.changed = self._outside.emit
        self.games.library.report = self._told.emit

    @Property(str, notify=changed)
    def json(self) -> str:
        return json.dumps(self.games.state())

    @Slot(str)
    def set(self, values: str) -> None:
        self.games.change(json.loads(values))
        self.manager.save()

    @Slot()
    def scan(self) -> None:
        self.games.library.scan()

    @Slot(str, bool)
    def prepare(self, game: str, on: bool) -> None:
        self.games.library.switch(game, on)

    @Slot()
    def demo(self) -> None:
        self.games.demo()
