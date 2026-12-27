"""Geführte Prüfung der Tastenbeleuchtung: Eine Leuchte geht an, der Mensch drückt die Taste darüber."""

from __future__ import annotations

import json
import time

from .core.keys import boards, zone_of
from .core.strokes import Strokes
from .qt import Property, QtCore, QtGui, Signal, Slot

FN = zone_of(0x65)
SETTLE = 0.12  # Sekunden, bis die Leuchte sicher gewechselt hat. Ein Druck davor gilt noch der alten


class _Presses(Strokes):
    """Gibt jeden Druck sofort weiter und merkt sich nichts."""

    def __init__(self, nodes, told):
        super().__init__(nodes)
        self.told = told

    def press(self, zone: int) -> None:
        self.told(zone)


class KeyCheck(QtCore.QObject):
    changed = Signal()
    _pressed = Signal(int)  # kommt aus dem Thread, der die Tastatur liest

    def __init__(self, backend):
        super().__init__()
        self.backend, self.manager = backend, backend.manager
        self.device, self.plan = "", {}
        self.found: dict[int, int] = {}  # Leuchte -> Zone der Taste, 0: nichts leuchtete
        self.order: list[int] = []
        self.steps: list[int] = []  # für „Zurück“
        self.note, self.lit_at = "", 0.0
        self.result: dict | None = None
        self.listener: _Presses | None = None
        self._pressed.connect(self._heard)
        self._timer = QtCore.QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)

    # ---- Ablauf ----

    def _state(self) -> dict | None:
        return next((d for d in self.backend.devices if d["id"] == self.device and d["online"]), None)

    @Slot(str)
    def start(self, device_id: str) -> None:
        self.stop()
        self.device = device_id
        device = self._state()
        if not device or not device["caps"].get("key_check"):
            self.device = ""
            return
        self.plan = device["caps"]["key_check"]
        keys = boards()[self.plan["board"]]["keys"]
        self.labels = {key["zone"]: key["label"] or "Leertaste" for key in keys}
        self.found, self.steps, self.order, self.note, self.result = {}, [], list(self.plan["first"]), "", None
        if self.manager.use_system:
            vid, pid = (int(part, 16) for part in device["usb"].split(":"))
            self.listener = _Presses(lambda: [n for n in self.manager.readable_nodes() if (n.vid, n.pid) == (vid, pid)], self._pressed.emit)
        self._timer.start()
        self._tick()
        self._light()

    def _tick(self) -> None:
        if not self._state():
            self.stop()
            self.note = "Die Tastatur ist nicht mehr da. Die Prüfung wurde beendet, gespeichert ist nichts."
            self.changed.emit()
        elif self.listener:
            self.listener.use()

    def _light(self) -> None:
        self.manager.submit(self.device, "lamp", self.order[len(self.steps)])
        self.lit_at = time.monotonic()
        self.changed.emit()

    def _heard(self, zone: int) -> None:
        if self.device and time.monotonic() - self.lit_at >= SETTLE:
            self.press(zone)

    @Slot(int)
    def press(self, zone: int) -> None:
        """Diese Taste leuchtet: gedrückt auf der Tastatur oder angeklickt im Bild. 0 heißt, dass nichts leuchtet."""
        if not self.device:
            return
        if zone and zone not in self.labels:
            self.note = "Diese Taste kennt der Plan nicht. Drück die, die leuchtet."
            self.changed.emit()
            return
        led = self.order[len(self.steps)]
        self.found[led] = zone
        self.steps.append(led)
        self.note = f"Erkannt: {self.labels[zone]}" if zone else "Dort sitzt keine Leuchte"
        if len(self.steps) == len(self.plan["first"]) and self._missing():
            self.order = [*self.plan["first"], *self.plan["rest"]]
        if len(self.steps) >= len(self.order) or (len(self.steps) >= len(self.plan["first"]) and not self._missing()):
            self.finish()
        else:
            self._light()

    def _missing(self) -> list[int]:
        return [zone for zone in self.labels if zone not in self.found.values()]

    @Slot()
    def back(self) -> None:
        if self.device and self.steps:
            del self.found[self.steps.pop()]
            self.note = ""
            self._light()

    @Slot()
    def finish(self) -> None:
        """Speichert, was geprüft ist. Für den Rest gilt weiter der Plan des Herstellers."""
        if not self.device or not self.found:
            self.stop()
            return
        base = {int(led): zone for led, zone in self.plan["base"].items()}
        moved = [led for led, zone in self.found.items() if zone != base.get(led, 0)]
        self.result = {"count": len(self.found), "moved": len(moved), "missing": [self.labels[z] for z in self._missing()] if len(self.steps) >= len(self.plan["first"]) else [],
                       "text": " ".join(f"{led}:{zone}" for led, zone in sorted(self.found.items()))}
        self.manager.submit(self.device, "keymap", {str(led): zone for led, zone in self.found.items()})
        self.stop()

    @Slot()
    def stop(self) -> None:
        self._timer.stop()
        if self.device:
            self.manager.submit(self.device, "lamp", None)
        if self.listener:
            self.listener.stop()
            self.listener = None
        self.device = ""
        self.changed.emit()

    @Slot(str)
    def reset(self, device_id: str) -> None:
        self.stop()
        self.result = None
        self.manager.submit(device_id, "keymap", {})

    @Slot()
    def copy(self) -> None:
        if self.result:
            QtGui.QGuiApplication.clipboard().setText(self.result["text"])
            self.backend.toast.emit("Ergebnis kopiert", False)

    @Property(str, notify=changed)
    def json(self) -> str:
        at = len(self.steps)
        guess = self.plan.get("base", {}).get(str(self.order[at]), 0) if self.device else 0
        return json.dumps({"device": self.device, "at": at + 1, "of": len(self.order) if self.device else 0, "guess": guess, "silent": guess == FN, "note": self.note,
                           "done": sorted({z for z in self.found.values() if z}) if self.device else [], "result": self.result})
