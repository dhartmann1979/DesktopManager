"""D-Bus-Schnittstelle der laufenden App. Darüber reden die GNOME-Erweiterung und eigene Skripte mit ihr."""

from __future__ import annotations

import json
import logging

from . import __version__
from .qt import QtCore, QtDBus, Slot
from .tray import chosen

log = logging.getLogger(__name__)

NAME, PATH = "de.tafkardarso.DesktopManager", "/de/tafkardarso/DesktopManager"
INTERFACE = f"{NAME}1"
HOSTS = {"gnome": "org.gnome.Shell", "plasma": "org.kde.plasmashell"}  # Desktop -> Name des Prozesses, in dem die Anzeige läuft


def summary(device: dict) -> dict:
    """Was von außen zu sehen ist: Akku und die schnellen Regler, nicht die ganze Einrichtung."""
    settings, caps, battery = device["settings"], device["caps"], device["battery"]
    ready = device["configurable"] and device["access"]
    light = settings.get("lighting") or {}
    result = {key: device[key] for key in ("id", "name", "vendor", "kind", "link", "online", "access", "configurable", "hours_left")}
    result["firmware"] = device["firmware"]
    result["battery"] = {key: battery[key] for key in ("percent", "charging", "full", "level") if key in battery} if battery else None
    result["stages"] = settings["stages"][: settings["stage_count"]] if ready and "stages" in settings else []
    result["stage"] = settings.get("stage", 0)
    result["light"] = not (light["source"] == "app" and light["effect"] == "off") if ready and "off" in caps.get("effects", ()) else None
    limits = caps.get("brightness")
    result["brightness"] = {"value": settings["brightness"], "min": limits[0], "max": limits[1]} if ready and limits and "brightness" in settings else None
    return result


class Service(QtCore.QObject):
    """Meldet jede Änderung und nimmt nur DPI-Stufe, Helligkeit und Licht an. Alles andere stellt man in der App ein."""

    def __init__(self, backend):
        super().__init__()
        self.backend = backend
        self._last = ""
        self.bus = QtDBus.QDBusConnection.sessionBus() if QtDBus else None
        backend.devicesChanged.connect(self._announce)
        backend.appChanged.connect(self._announce)
        if self.bus:
            self.watcher = QtDBus.QDBusServiceWatcher(self)
            self.watcher.setConnection(self.bus)
            self.watcher.setWatchMode(QtDBus.QDBusServiceWatcher.WatchModeFlag.WatchForUnregistration)
            self.watcher.serviceUnregistered.connect(self._left)

    def start(self) -> bool:
        if not self.bus or not self.bus.isConnected():
            return False
        if not self.bus.registerObject(PATH, INTERFACE, self, QtDBus.QDBusConnection.RegisterOption.ExportAllSlots):
            return False
        if not self.bus.registerService(NAME):
            log.warning("D-Bus-Name %s ist schon vergeben", NAME)
            return False
        return True

    def stop(self) -> None:
        if self.bus and self.bus.isConnected():
            self.bus.unregisterService(NAME)
            self.bus.unregisterObject(PATH)

    def _announce(self) -> None:
        if not self.bus or not self.bus.isConnected():
            return
        text = self.GetState()
        if text != self._last:
            self._last = text
            # Als exportiertes Qt-Signal ginge es unter dem Klassennamen hinaus statt unter INTERFACE
            signal = QtDBus.QDBusMessage.createSignal(PATH, INTERFACE, "StateChanged")
            signal.setArguments([text])
            self.bus.send(signal)

    def _device(self, device_id: str) -> dict | None:
        return next((summary(d) for d in self.backend.devices if d["id"] == device_id), None)

    @Slot(result=str)
    def GetState(self) -> str:
        shown = [d for d in self.backend.devices if not d["id"].startswith("notebook-") and (d["battery"] or d["configurable"] or not d["access"])]
        panel = [d["id"] for d in chosen([d for d in shown if d["battery"]], self.backend.app["tray"])]
        return json.dumps({"version": __version__, "devices": [summary(d) for d in shown], "panel": panel})

    @Slot(str, bool)
    def SetPanel(self, desk: str, on: bool) -> None:
        """Erweiterung oder Widget zeigt die Akkustände selbst. Solange braucht die App keine Icons im Tray."""
        host = HOSTS.get(desk)
        if not host or on and not self.bus.interface().isServiceRegistered(host).value():
            return
        self.watcher.addWatchedService(host)
        self.backend.setPanel(desk, on)

    def _left(self, host: str) -> None:
        for desk, name in HOSTS.items():
            if name == host:
                self.backend.setPanel(desk, False)

    @Slot()
    def Quit(self) -> None:
        self.backend.quitRequested.emit()

    @Slot(str, int)
    def SetStage(self, device_id: str, stage: int) -> None:
        device = self._device(device_id)
        if device and 0 <= stage < len(device["stages"]):
            self.backend.submit(device_id, "stage", stage)

    @Slot(str, int, bool)
    def SetBrightness(self, device_id: str, value: int, live: bool) -> None:
        """``live``: Der Regler ist noch in Bewegung."""
        limits = (self._device(device_id) or {}).get("brightness")
        if limits:
            self.backend.submit(device_id, "brightness", max(limits["min"], min(limits["max"], value)), live=live)

    @Slot(str, bool)
    def SetLight(self, device_id: str, on: bool) -> None:
        device = self._device(device_id)
        if device and device["light"] not in (None, on):
            self.backend.toggleLight(device_id)

    @Slot(str)
    def Open(self, device_id: str) -> None:
        """Öffnet das Fenster, mit Kennung gleich beim Gerät."""
        self.backend.openRequested.emit(device_id)
