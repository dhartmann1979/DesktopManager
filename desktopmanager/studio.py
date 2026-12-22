"""Brücke zwischen dem Lichtstudio und der Oberfläche"""

from __future__ import annotations

import copy
import json

from .core import studio as core
from .qt import Property, QtCore, Signal, Slot


class StudioBridge(QtCore.QObject):
    changed = Signal()
    _outside = Signal()  # Tray oder G-Taste, auch aus anderen Threads
    STEPS = 30  # so viele Schritte lassen sich zurücknehmen

    def __init__(self, backend):
        super().__init__()
        self.studio = backend.manager.studio
        self._before: list[dict] = []
        self._resting = copy.deepcopy(self._scenes())
        self._places = ""
        backend.devicesChanged.connect(self._devices)
        self.manager = backend.manager
        self._outside.connect(self.changed)
        self.studio.changed = self._outside.emit

    def _scenes(self) -> dict:
        return {key: self.studio.config[key] for key in ("scenes", "current")}

    def _devices(self) -> None:
        places = json.dumps(self.studio.scene().places)
        if places != self._places:
            self._places = places
            self.changed.emit()

    @Property(str, notify=changed)
    def json(self) -> str:
        return json.dumps({**self.studio.config, "places": self.studio.scene().places, "undo": bool(self._before)})

    @Property(str, constant=True)
    def staticJson(self) -> str:
        return json.dumps({
            "effects": [{"key": key, "label": name, "icon": icon, "controls": controls, "colors": colors}
                        for key, (name, icon, controls, colors) in core.EFFECTS.items()],
            "blends": [{"value": key, "label": label} for key, label in core.BLENDS.items()],
            "layer": core.LAYER, "templates": core.scenes(),
        })

    def _read(self, text: str) -> dict:
        values = json.loads(text)
        if values.get("places"):  # die Seite kennt nur die Plätze verbundener Geräte
            values["places"] = {**self.studio.config["places"], **values["places"]}
        return values

    @Slot(str)
    def set(self, values: str) -> None:
        """Übernimmt Änderungen und merkt sich den Stand davor."""
        values = self._read(values)
        back = [d for d in self.studio.config["skip"] if d not in values["skip"]] if "skip" in values else []
        self.studio.change(values)
        for device_id in back:
            self.manager.wake_light(device_id)
        now = self._scenes()
        if now["scenes"] != self._resting["scenes"]:
            self._before = [*self._before, self._resting][-self.STEPS :]
        self._resting = copy.deepcopy(now)
        self.changed.emit()

    @Slot(str)
    def tryOut(self, values: str) -> None:
        """Zeigt einen Wert schon während des Ziehens, ohne ihn zu speichern."""
        self.studio.change(self._read(values), save=False)

    @Slot()
    def undo(self) -> None:
        if self._before:
            self._resting = self._before.pop()
            self.studio.change(copy.deepcopy(self._resting))
            self.changed.emit()

    @Slot(result=str)
    def frame(self) -> str:
        """Das aktuelle Bild: {Gerät: {LED: Farbe}}, dasselbe, das die Geräte bekommen"""
        return json.dumps({device: {led: "#" + bytes(color).hex() for led, color in colors.items()}
                           for device, colors in self.studio.preview().items()})
