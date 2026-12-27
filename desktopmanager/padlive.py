"""Zeigt Sticks, Trigger, Pedale und Tasten eines Spielgeräts, während man sie bewegt. Liest nur, solange die Seite offen ist."""

from __future__ import annotations

import errno

from .qt import BINDING, Property, QtCore, Signal, Slot

VALUES = "QVariantMap" if BINDING == "PyQt6" else "QVariant"
FRAME = 16  # Millisekunden zwischen zwei Bildern
RETRY = 1500


def share(axis) -> float:
    """Lage zwischen kleinstem und größtem Wert, 0 bis 1"""
    return (axis.value - axis.min) / (axis.max - axis.min) if axis.max > axis.min else 0.5


class PadLive(QtCore.QObject):
    changed = Signal()
    stateChanged = Signal()

    def __init__(self, backend):
        super().__init__()
        self.manager = backend.manager
        self.device, self.reader, self._error, self._rate = "", None, "", 0
        self._axes: dict[str, dict] = {}
        self._keys: list[int] = []
        self._timer = QtCore.QTimer(self)
        self._timer.timeout.connect(self._tick)

    @Property(VALUES, notify=changed)
    def axes(self):
        return self._axes

    @Property("QVariantList", notify=changed)
    def keys(self):
        return self._keys

    @Property(int, notify=changed)
    def rate(self):
        return self._rate

    @Property(str, notify=stateChanged)
    def error(self):
        return self._error

    @Slot(str)
    def start(self, device_id: str) -> None:
        self.stop()
        self.device = device_id
        self._open()

    @Slot()
    def stop(self) -> None:
        self._timer.stop()
        self.device = ""
        self._release()

    def _release(self) -> None:
        if self.reader:
            self.reader.close()
        self.reader = None

    def _open(self) -> None:
        pads, owner = self.manager.gamepads, self.manager._pad_keys.get(self.device, self.device)
        try:
            if not pads:
                raise OSError("Hier gibt es keine Live-Anzeige.")
            self.reader = pads.open(owner)
        except OSError as error:
            self._fail("rights" if error.errno in (errno.EACCES, errno.EPERM) else error.strerror or str(error))
            return
        self._say("")
        self._show()
        self._timer.start(FRAME)

    def _fail(self, text: str) -> None:
        self._release()
        self._say(text)
        self._timer.start(RETRY)  # vielleicht kommt es wieder, etwa nach dem Aufwachen

    def _say(self, text: str) -> None:
        if text != self._error:
            self._error = text
            self.stateChanged.emit()

    def _tick(self) -> None:
        if self.reader is None:
            self._open()
            return
        try:
            if self.reader.poll():
                self._show()
        except OSError:
            self._fail("Das Gerät ist nicht mehr da.")

    def _show(self) -> None:
        reader = self.reader
        self._axes = {str(code): {"at": share(axis), "raw": axis.value, "min": axis.min, "max": axis.max, "flat": axis.flat}
                      for code, axis in reader.axes.items()}
        self._keys, self._rate = sorted(reader.keys), reader.rate
        self.changed.emit()
