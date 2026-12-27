"""Einstellungen, Vorlagen und Akku-Verlauf im Home-Verzeichnis."""

from __future__ import annotations

import copy
import json
import logging
import os
import shutil
import sys
import threading
import time
from pathlib import Path

from .. import APP_ID, APP_NAME

WINDOWS = sys.platform == "win32"
if WINDOWS:
    from . import winsys
else:
    import fcntl

log = logging.getLogger(__name__)

OLD_ID, OLD_PRESET, FIRST_PRESET = "rapoodesktop", "Vor RapooDesktop", f"Vor {APP_NAME}"  # hieß bis Dezember 2026 so

DEFAULTS = {
    "theme": "tafkardarso",
    "design": 2,  # fehlt in Dateien aus der Zeit, als N8 die Vorgabe war
    "frame": "auto",  # Fensterrahmen: own mit runden Ecken, system, auto: own unter GNOME
    # order: Kennungen von links nach rechts, hidden: ohne Symbol, limit: höchstens so viele, 0 für alle
    "tray": {"style": "number", "per_device": True, "order": [], "hidden": [], "limit": 0},
    "warn": {"enabled": True, "percent": 15},
    "release_on_quit": True,
    "updates": "auto",  # auto: laden und beim nächsten Start einspielen, notify: nur melden, off: nie nachsehen
    "analog_headset": "",  # Headset am Klinkenanschluss, das sich nicht selbst zu erkennen gibt
    "devices": {},
    "presets": {},
    "looks": {},  # eigene Lichtvorlagen nach Namen, siehe looks.py
    "equalizer": {"headsets": {}, "curves": {}},  # Kurven auf dem Rechner je Headset, eigene Klangbilder nach Namen
    "notebook": {"idle": 0, "saved": {}},  # Pause bis zum Abschalten des Tastaturlichts (Sekunden), Werte, die ein Neustart vergisst
    "pads": {},  # Licht und Lenkrad-Einstellungen je Spielgerät, weil Treiber sie beim Abstecken vergessen
    "units": {},  # zweites Exemplar eines Modells: Nummer im Gerät -> eigene Kennung
    "aliases": {},  # Produkt-ID -> Gerät, damit Kabel, Funk und Bluetooth als ein Gerät erscheinen
}


def _dir(variable: str, fallback: str) -> Path:
    base = os.environ.get(variable) or WINDOWS and os.environ.get("APPDATA" if variable == "XDG_CONFIG_HOME" else "LOCALAPPDATA")
    parent = Path(base) if base else Path.home() / fallback
    folder = parent / APP_ID
    if not folder.exists() and (parent / OLD_ID).is_dir():
        try:
            shutil.copytree(parent / OLD_ID, folder)
        except OSError as error:
            log.error("Einstellungen nicht übernommen: %s", error)
            shutil.rmtree(folder, ignore_errors=True)  # beim nächsten Start noch einmal von vorn
    return folder


def lock_file(file) -> None:
    """Sperrt eine offene Datei bis zum Schließen. OSError, wenn ein anderes Programm sie hält."""
    if WINDOWS:
        winsys.lock(file)
    else:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(text)
    temporary.replace(path)


class Config:
    def __init__(self, path: Path | None = None):
        self.path = path or _dir("XDG_CONFIG_HOME", ".config") / "config.json"
        self.data = copy.deepcopy(DEFAULTS)
        self._saving = threading.Lock()
        try:
            stored = json.loads(self.path.read_text())
            if not isinstance(stored, dict):
                raise ValueError("kein Objekt")  # noqa: TRY004
        except FileNotFoundError:
            return
        except (OSError, ValueError):
            # Beschädigte Datei aufheben statt überschreiben
            try:
                self.path.replace(self.path.with_suffix(".defekt"))
            except OSError as error:
                log.error("Einstellungen nicht lesbar: %s", error)
            return
        for key, value in stored.items():
            default = DEFAULTS.get(key, value)
            if not isinstance(value, type(default)):
                continue  # falscher Typ: Vorgabe behalten
            if key in DEFAULTS and isinstance(value, dict):
                inner = {"devices": dict, "presets": dict, "pads": dict, "units": str, "aliases": str}
                self.data[key].update({k: v for k, v in value.items() if isinstance(v, inner.get(key) or type(default.get(k, v)))})
            else:
                self.data[key] = value
        if "design" not in stored and self.data["theme"] == "n8":
            self.data["theme"] = DEFAULTS["theme"]  # war die alte Vorgabe. Wer N8 danach wieder wählt, behält es
        for presets in self.data["presets"].values():
            for name in [name for name, preset in presets.items() if not isinstance(preset, dict)]:
                del presets[name]
            if OLD_PRESET in presets:
                presets.setdefault(FIRST_PRESET, presets.pop(OLD_PRESET))
        old_autostart = autostart_file(OLD_ID)
        if path is None and old_autostart.exists():
            try:
                old_autostart.unlink()
                set_autostart(True)
            except OSError as error:
                log.error("Autostart nicht übernommen: %s", error)

    def save(self) -> None:
        with self._saving:  # auch der Ton speichert aus seinem eigenen Thread
            _write(self.path, json.dumps(self.data, ensure_ascii=False))

    def device(self, device_id: str) -> dict:
        return self.data["devices"].setdefault(device_id, {})


class Journal:
    """Merkzettel für einen vorübergehenden Eingriff in ein Gerät. Er überlebt Absturz und Stromausfall.

    Wer eingreift, hält ihn mit ``hold`` fest. Das gilt auch zwischen zwei Programmen und endet mit dem Prozess, damit
    niemand etwas „repariert“, das gerade noch läuft.
    """

    def __init__(self, folder: Path, name: str):
        self.path = folder / f"{name}.json"
        self._lock = None

    @property
    def pending(self) -> bool:
        return self.path.exists()

    @property
    def held(self) -> bool:
        return self._lock is not None

    def hold(self) -> bool:
        if self._lock:
            return False
        self.path.parent.mkdir(parents=True, exist_ok=True)
        lock = self.path.with_suffix(".lock").open("w")
        try:
            lock_file(lock)
        except OSError:
            lock.close()
            return False
        self._lock = lock
        return True

    def release(self) -> None:
        if self._lock:
            self._lock.close()
            self._lock = None

    def write(self, data: dict) -> None:
        temporary = self.path.with_suffix(".tmp")
        with temporary.open("w") as file:
            json.dump(data, file)
            file.flush()
            os.fsync(file.fileno())
        temporary.replace(self.path)
        if WINDOWS:  # kennt das für Ordner nicht
            return
        folder = os.open(self.path.parent, os.O_RDONLY)
        try:
            os.fsync(folder)
        finally:
            os.close(folder)

    def read(self) -> dict:
        """Leer bei einer beschädigten Datei. Lässt sie sich nur gerade nicht lesen, kommt ein OSError."""
        try:
            data = json.loads(self.path.read_text())
        except (FileNotFoundError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def clear(self) -> None:
        self.path.unlink(missing_ok=True)


class History:
    """Akku-Verlauf je Gerät. Gespeichert wird bei Änderung, höchstens 14 Tage."""

    KEEP = 14 * 86400

    def __init__(self, folder: Path | None = None):
        self.folder = folder or _dir("XDG_STATE_HOME", ".local/state")
        self._cache: dict[str, list[list]] = {}

    def points(self, device_id: str) -> list[list]:
        """[Zeitpunkt, Prozent, lädt] – älteste zuerst"""
        if device_id not in self._cache:
            try:
                stored = json.loads((self.folder / f"akku-{device_id}.json").read_text())
                self._cache[device_id] = [[int(at), int(percent), bool(charging)] for at, percent, charging in stored]
            except (OSError, ValueError, TypeError):
                self._cache[device_id] = []
        return self._cache[device_id]

    def add(self, device_id: str, percent: int, charging: bool, now: float | None = None) -> None:
        now = now or time.time()
        points = self.points(device_id)
        if points and points[0][0] <= now < points[-1][0]:  # die Uhr ging vor und wurde gestellt
            points[:] = [p for p in points if p[0] <= now]
        if points and points[-1][1:] == [percent, charging]:
            return
        points.append([int(now), percent, charging])
        points[:] = [p for p in points if p[0] > now - self.KEEP]
        try:
            _write(self.folder / f"akku-{device_id}.json", json.dumps(points))
        except OSError as error:  # voll oder schreibgeschützt: der Verlauf gilt dann nur bis zum Beenden
            log.warning("Akku-Verlauf nicht gespeichert: %s", error)

    def hours_left(self, device_id: str) -> float | None:
        """Schätzt die Restlaufzeit aus dem Verbrauch seit dem letzten Laden. Braucht 3 Prozent Unterschied."""
        run: list[list] = []
        for point in reversed(self.points(device_id)):
            if point[2] or (run and point[1] < run[-1][1]):
                break
            run.append(point)
        if len(run) < 2:
            return None
        used, hours = run[-1][1] - run[0][1], (run[0][0] - run[-1][0]) / 3600
        return run[0][1] * hours / used if used >= 3 and hours > 0 else None


def autostart_file(app: str = APP_ID) -> Path:
    base = os.environ.get("XDG_CONFIG_HOME")
    return (Path(base) if base else Path.home() / ".config") / "autostart" / f"{app}.desktop"


def autostart() -> bool:
    return winsys.autostart() if WINDOWS else autostart_file().exists()


def set_autostart(on: bool) -> None:
    if WINDOWS:
        winsys.set_autostart(on)
        return
    path = autostart_file()
    if not on:
        path.unlink(missing_ok=True)
        return
    launcher = Path.home() / ".local/bin" / APP_ID
    if launcher.exists():
        command = f'"{launcher}"'
    else:
        root = Path(__file__).resolve().parents[2]
        command = f'env "PYTHONPATH={root}" "{sys.executable}" -m {APP_ID}'
    _write(path, f"[Desktop Entry]\nType=Application\nName={APP_NAME}\nIcon={APP_ID}\nExec={command} --tray\n"
                 "X-GNOME-Autostart-enabled=true\n")
