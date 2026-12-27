"""Brücke zwischen Gerätschicht und Oberfläche. Mit QML werden nur JSON-Texte ausgetauscht."""

from __future__ import annotations

import copy
import json
import logging
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

from . import __version__, desk
from .core import audio, brands, equalizer, looks
from .core import config as config_module
from .core.actions import VirtualKeyboard
from .core.keys import KEYS, MEDIA, MODIFIERS, boards
from .core.manager import Manager
from .qt import BINDING, Property, QtCore, Signal, Slot
from .theme import THEMES
from .tray import STYLES, candidates, move

PACKAGE = Path(__file__).resolve().parent
RULE_DEVICES = PACKAGE / "data/70-desktopmanager.rules"
RULE_NOTEBOOK = PACKAGE / "data/70-desktopmanager-notebook.rules"
RULE_PADS = PACKAGE / "data/70-desktopmanager-gamepad.rules"
RULE_UINPUT = PACKAGE / "data/70-desktopmanager-uinput.rules"
INSTALL_RULE = (
    'install -m644 "$1" "/etc/udev/rules.d/$(basename "$1")" && '
    'rm -f "/etc/udev/rules.d/$(basename "$1" | sed s/desktopmanager/rapoodesktop/)" && udevadm control --reload && '
    "{ modprobe uinput 2>/dev/null || true; } && udevadm trigger --subsystem-match=hidraw --subsystem-match=misc && "
    "{ udevadm trigger --subsystem-match=usb --attr-match=idVendor=0603 || true; } && "
    "{ case \"$1\" in *-notebook.rules) udevadm trigger --subsystem-match=serio --subsystem-match=hid --subsystem-match=platform "
    "--subsystem-match=leds --subsystem-match=module;; *-gamepad.rules) udevadm trigger --subsystem-match=hid --subsystem-match=leds --subsystem-match=input;; esac; } && "
    "udevadm settle --timeout=5"
)

_MOUSE_ACTIONS = [
    ("Mausklicks", [("Linksklick", [3, 0, 1, 0]), ("Rechtsklick", [3, 0, 2, 0]), ("Mittelklick", [3, 0, 4, 0]),
                    ("Zurück", [3, 0, 8, 0]), ("Vorwärts", [3, 0, 16, 0])]),
    ("DPI", [("DPI höher", [8, 0, 5, 0]), ("DPI niedriger", [8, 0, 6, 0]), ("DPI reihum", [8, 0, 3, 0]),
             ("Sniper (DPI halten)", [9, 0, 1, 0])]),
    ("Medien", [(label, [4, 0, usage >> 8, usage & 0xFF]) for label, usage, _ in MEDIA.values()]),
    ("Sonstiges", [("Abtastrate umschalten", [10, 0, 0, 0]), ("Keine Funktion", [7, 0, 0, 0])]),
]
_WHEEL_ACTIONS = [
    ("Mausrad", [("Werkseinstellung", [0xFF] * 4), ("Scrollen", [0x0B, 0xFF, 0, 0xFF]), ("Scrollen, umgekehrt", [0x0B, 0xFF, 1, 0xFF]),
                 ("Seitlich scrollen", [0x0C, 0xFF, 0, 0xFF]), ("Seitlich, umgekehrt", [0x0C, 0xFF, 1, 0xFF])]),
]


_SIDE_ACTIONS = [
    ("Seitenrad", [("Seitlich scrollen (Werk)", [0xFF] * 4), ("Seitlich, umgekehrt", [0x0C, 0xFF, 1, 0xFF]),
                   ("Hoch und runter scrollen", [0x0B, 0xFF, 0, 0xFF]), ("Hoch und runter, umgekehrt", [0x0B, 0xFF, 1, 0xFF])]),
]


def _choices(groups) -> list[dict]:
    return [{"group": group, "label": label, "bytes": data} for group, entries in groups for label, data in entries]


class Backend(QtCore.QObject):
    devicesChanged = Signal()
    appChanged = Signal()
    presetsChanged = Signal()
    looksChanged = Signal()
    iconsChanged = Signal()
    toast = Signal(str, bool)  # Text, Fehler
    openRequested = Signal(str)
    quitRequested = Signal()
    _incoming = Signal(object)
    _reported = Signal(str, str, str)

    def __init__(self, manager: Manager, *, demo: bool = False):
        super().__init__()
        self.manager = manager
        self.demo = demo
        self.devices: list[dict] = []
        self._real: list[dict] = []
        self._pending: dict[tuple[str, str], list] = {}  # noch nicht bestätigte Werte
        self._waiting: dict[tuple[str, str], object] = {}  # neuester Wert eines Reglers, der gerade bewegt wird
        self._sent: dict[tuple[str, str], float] = {}
        self._json = "[]"
        self._process: QtCore.QProcess | None = None
        self._desk = None if demo else desk.state()
        self.panels: set[str] = set()  # Desktops, deren Leiste die Akkustände gerade selbst zeigt
        self._icons = "[]"
        self.devicesChanged.connect(self._sort_icons)
        self.appChanged.connect(self._sort_icons)
        self._incoming.connect(self._take)
        self._reported.connect(self._done)
        manager.changed = self._incoming.emit
        manager.message = self._reported.emit

    # ---- Zustand ----

    @property
    def app(self) -> dict:
        return self.manager.config.data

    def _take(self, devices: list[dict]) -> None:
        self._real = devices
        # Verschwindet ein Gerät mitten im Schreiben, bestätigt niemand mehr die offenen Werte
        present = {device["id"] for device in devices}
        self._pending = {key: entry for key, entry in self._pending.items() if key[0] in present}
        self._refresh()

    def _refresh(self) -> None:
        devices = copy.deepcopy(self._real)
        for device in devices:
            if device["battery"]:
                device["battery"].pop("at", None)
            shown = {place: value for place, (value, _) in self._pending.items()} | self._waiting
            for (device_id, key), value in shown.items():
                if device_id == device["id"]:
                    # Rapoo fasst die Stufen unter „dpi“ zusammen, bei anderen ist es ein einzelner Wert
                    device["settings"].update(value if key == "dpi" and isinstance(value, dict) else {key: value})
        text = json.dumps(devices)
        if text != self._json:
            self.devices, self._json = devices, text
            self.devicesChanged.emit()

    def submit(self, device_id: str, key: str, value, *, live: bool = False) -> None:
        """``live``: Der Regler ist noch in Bewegung. Dann geht immer nur ein Wert auf einmal ans Gerät."""
        if live:
            self._waiting[device_id, key] = value
            self._refresh()
            self._next(device_id, key)
            return
        self._waiting.pop((device_id, key), None)
        self._send(device_id, key, value, live=False)

    def _next(self, device_id: str, key: str) -> None:
        """Schickt den neuesten Wert, sobald der vorige angekommen ist und die Pause des Geräts um ist."""
        place = (device_id, key)
        if place not in self._waiting or place in self._pending:
            return
        gap = next((d.get("gap", 0) for d in self._real if d["id"] == device_id), 0)
        left = self._sent.get(place, 0) + gap / 1000 - time.monotonic()
        if left > 0:
            QtCore.QTimer.singleShot(int(left * 1000) + 1, lambda: self._next(device_id, key))
        else:
            self._send(device_id, key, self._waiting.pop(place), live=True)

    def _send(self, device_id: str, key: str, value, *, live: bool) -> None:
        self._sent[device_id, key] = time.monotonic()
        if key != "preset":
            count = self._pending.get((device_id, key), [None, 0])[1]
            self._pending[device_id, key] = [value, count + 1]
            self._refresh()
        self.manager.submit(device_id, key, value, live=live)

    def _done(self, device_id: str, key: str, text: str) -> None:
        entry = self._pending.get((device_id, key))
        if entry:
            entry[1] -= 1
            if entry[1] <= 0:
                del self._pending[device_id, key]
        if text:
            self._waiting.pop((device_id, key), None)
            self.toast.emit(text, True)
        elif key == "preset":
            self.toast.emit("Vorlage übernommen", False)
        self.presetsChanged.emit()
        self._next(device_id, key)
        self._refresh()

    @Property(str, notify=devicesChanged)
    def devicesJson(self) -> str:
        return self._json

    @Property(str, notify=appChanged)
    def appJson(self) -> str:
        return json.dumps({key: self.app[key] for key in ("theme", "tray", "warn", "release_on_quit", "updates", "analog_headset", "equalizer")}
                          | {"autostart": config_module.autostart(), "own_frame": self.own_frame(), "desk": self._desk and self._desk | {"live": bool(self.panels)}})

    def _sort_icons(self) -> None:
        settings = self.app["tray"]
        text = json.dumps([{"id": d["id"], "name": d["name"], "kind": d["kind"], "on": d["id"] not in settings["hidden"]} for d in candidates(self.devices, settings)])
        if text != self._icons:
            self._icons = text
            self.iconsChanged.emit()

    @Property(str, notify=iconsChanged)
    def iconsJson(self) -> str:
        """Geräte, die ein Symbol in der Leiste haben können, in der gewählten Reihenfolge"""
        return self._icons

    @Slot(str, int)
    def moveIcon(self, device_id: str, place: int) -> None:
        settings = self.app["tray"]
        self._store_icons("order", move(settings["order"], [d["id"] for d in candidates(self.devices, settings)], device_id, place))

    @Slot(str, bool)
    def showIcon(self, device_id: str, on: bool) -> None:
        self._store_icons("hidden", [n for n in self.app["tray"]["hidden"] if n != device_id] + ([] if on else [device_id]))

    def _store_icons(self, key: str, names: list[str]) -> None:
        if names != self.app["tray"][key]:
            self.app["tray"][key] = names
            self.manager.save()
            self.appChanged.emit()

    def embedded(self) -> bool:
        return bool(self._desk and self._desk["on"])

    def setPanel(self, name: str, on: bool) -> None:
        if (name in self.panels) != on:
            self.panels.symmetric_difference_update({name})
            self.appChanged.emit()

    def own_frame(self) -> bool:
        """Zeichnet die App ihren Fensterrahmen selbst? GNOME überlässt das den Programmen."""
        wanted = self.app["frame"]
        return wanted == "own" or (wanted == "auto" and "GNOME" in os.environ.get("XDG_CURRENT_DESKTOP", "").upper())

    @Property(str, notify=presetsChanged)
    def presetsJson(self) -> str:
        return json.dumps(self.app["presets"])

    @Property(str, constant=True)
    def staticJson(self) -> str:
        """Was sich zur Laufzeit nicht ändert."""
        return json.dumps({
            "version": __version__, "windows": sys.platform == "win32", "themes": THEMES, "tray_styles": STYLES, "demo": self.demo,
            "boards": boards(), "analog_headsets": audio.ANALOG, "sounds": equalizer.PRESETS, "lettering": {b.key: b.lettering for b in brands.BRANDS.values()},
            "keys": {usage: label for usage, (label, _) in KEYS.items()},
            "modifiers": {bit: label for bit, (label, _, _) in MODIFIERS.items()},
            "media": {name: label for name, (label, _, _) in MEDIA.items()},
            "consumers": [{"label": label, "value": usage} for label, usage, _ in MEDIA.values()],
            "mouse_actions": _choices(_MOUSE_ACTIONS), "wheel_actions": _choices(_WHEEL_ACTIONS),
            "side_actions": _choices(_SIDE_ACTIONS),
            "system": f"{platform.system()} {platform.release()} · Python {platform.python_version()} · "
                      f"{BINDING} {QtCore.qVersion()}",
        })

    # ---- Aufrufe aus der Oberfläche ----

    @Slot(str, str, str, bool)
    def set(self, device_id: str, key: str, value: str, live: bool = False) -> None:
        self.submit(device_id, key, json.loads(value), live=live)

    @Slot(str, bool)
    def checkSideWheel(self, device_id: str, start: bool) -> None:
        """Startet die geführte Prüfung des Seitenrads oder bricht sie ab. Der Stand steht am Gerät."""
        self.manager.submit(device_id, "side_wheel", "start" if start else "cancel")

    @Slot(str, str)
    def setApp(self, key: str, value: str) -> None:
        parsed = json.loads(value)
        if key == "autostart":
            try:
                config_module.set_autostart(parsed)
            except OSError as error:
                self.toast.emit(f"Autostart nicht geändert: {error.strerror}", True)
        elif key == "desk":
            self._embed(parsed)
            return
        elif isinstance(self.app.get(key), dict):
            self.app[key].update(parsed)
        else:
            self.app[key] = parsed
        if key == "analog_headset" and self.manager.audio:
            self.manager.audio.jobs.put(None)
        self.manager.save()
        self.appChanged.emit()

    def _embed(self, on: bool) -> None:
        """Erweiterung für GNOME oder Plasma einrichten oder entfernen"""
        try:
            text = desk.embed(on)
        except ValueError as error:  # etwas ist noch zu tun, der Text sagt es
            self.toast.emit(str(error), True)
        except (OSError, subprocess.CalledProcessError) as error:
            logging.getLogger(__name__).error("Desktop: %s", error)
            self.toast.emit("Das Einrichten im Desktop hat nicht geklappt", True)
        else:
            self.toast.emit(text, False)
        self._desk = desk.state()
        self.appChanged.emit()

    @Slot()
    def openLook(self) -> None:
        """Dorthin, wo der Desktop das Tafkardarso-Design schaltet"""
        try:
            desk.look()
        except OSError as error:
            self.toast.emit(str(error), True)

    @Slot(str)
    def toggleLight(self, device_id: str) -> None:
        self.manager.toggle_light(device_id)

    @Slot(str, str)
    def savePreset(self, device_id: str, name: str) -> None:
        if name.strip() == config_module.FIRST_PRESET:
            self.toast.emit(f"„{config_module.FIRST_PRESET}“ ist für den gesicherten Ausgangszustand reserviert", True)
            return
        self.manager.save_preset(device_id, name.strip())
        self.presetsChanged.emit()
        self.toast.emit(f"Vorlage „{name.strip()}“ gespeichert", False)

    @Slot(str, str)
    def deletePreset(self, device_id: str, name: str) -> None:
        self.manager.delete_preset(device_id, name)
        self.presetsChanged.emit()

    @Slot(str, str)
    def applyPreset(self, device_id: str, name: str) -> None:
        self.submit(device_id, "preset", copy.deepcopy(self.app["presets"][device_id][name]))

    # ---- Lichtvorlagen ----

    def _device(self, device_id: str) -> dict | None:
        return next((d for d in self.devices if d["id"] == device_id), None)

    @Slot(str, result=str)
    def looks(self, device_id: str) -> str:
        """Eigene und fertige Lichter, passend für dieses Gerät"""
        caps = (self._device(device_id) or {}).get("caps", {})
        return json.dumps(looks.own(self.app["looks"], caps) + looks.ready(caps) if caps.get("effects") else [])

    @Slot(str, str)
    def saveLook(self, device_id: str, name: str) -> None:
        device, name = self._device(device_id), name.strip()[:24]
        kept = looks.keep(device["settings"].get("lighting") or {}) if device and name else None
        if kept:
            self.app["looks"][name] = kept
            self.manager.save()
            self.looksChanged.emit()
            self.toast.emit(f"Lichtvorlage „{name}“ gespeichert", False)

    @Slot(str)
    def deleteLook(self, name: str) -> None:
        if self.app["looks"].pop(name, None):
            self.manager.save()
            self.looksChanged.emit()

    @Slot(str)
    def shareLight(self, device_id: str) -> None:
        """Überträgt das Licht eines Geräts auf alle anderen derselben Marke."""
        source = self._device(device_id)
        kept = looks.keep(source["settings"].get("lighting") or {}) if source else None
        others = [d for d in self.devices if kept and d["id"] != device_id and d["vendor"] == source["vendor"] and d["caps"].get("effects")]
        for device in others:
            light = looks.own({"": kept}, device["caps"])[0]["light"]
            self.submit(device["id"], "lighting", {**(device["settings"].get("lighting") or {}), **light, "source": "app"})

    @Slot(str, result=str)
    def history(self, device_id: str) -> str:
        return json.dumps(self.manager.history.points(device_id))

    @Slot(int, result=int)
    def usageOf(self, scan_code: int) -> int:
        """HID-Code zum Scancode eines Qt-Tastenereignisses (unter Linux Linux-Code + 8)."""
        return next((usage for usage, (_, code) in KEYS.items() if code == scan_code - 8), 0)

    @Slot(result=bool)
    def canSendKeys(self) -> bool:
        return VirtualKeyboard.allowed()

    @Slot(str)
    def watch(self, device_id: str) -> None:
        """Was gerade zu sehen ist, fragt die Geräteschicht öfter ab."""
        self.manager.watched = device_id

    @Slot()
    def rescan(self) -> None:
        self.manager.rescan()

    @Slot(bool)
    def installRule(self, uinput: bool) -> None:
        """Richtet den Gerätezugriff ein. Das Kennwort fragt das System ab, nicht die App."""
        self._install(RULE_UINPUT if uinput else RULE_DEVICES)

    @Slot()
    def unlockNotebook(self) -> None:
        """Gibt Trackpoint, FnLock und Tastaturlicht eingebauter Geräte frei."""
        self._install(RULE_NOTEBOOK)

    @Slot()
    def unlockPads(self) -> None:
        """Gibt Licht von Controllern, Lenkrad-Einstellungen und 3D-Mäuse frei."""
        self._install(RULE_PADS)

    def _install(self, rule: Path) -> None:
        if self._process is not None:
            return
        self._process = QtCore.QProcess(self)
        self._process.finished.connect(lambda code, *_: self._rule_done(code))
        self._process.errorOccurred.connect(lambda _: self._rule_done(127))
        self._process.start("pkexec", ["sh", "-c", INSTALL_RULE, "sh", str(rule)])

    def _rule_done(self, code: int) -> None:
        if self._process is None:
            return
        self._process.deleteLater()
        self._process = None
        if code == 0:
            self.toast.emit("Zugriff eingerichtet", False)
            self.manager.rescan()
            if self.manager.notebook:
                self.manager.notebook.look()
            if self.manager.gamepads:
                self.manager.gamepads.look()
            self.appChanged.emit()
        elif code != 126:  # 126: Kennwortabfrage abgebrochen
            self.toast.emit("Einrichten hat nicht geklappt. Die Schritte von Hand stehen in der README.", True)
