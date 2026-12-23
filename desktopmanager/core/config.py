"""Einstellungen, Vorlagen und Akku-Verlauf im Home-Verzeichnis."""

from __future__ import annotations

import copy
import fcntl
import json
import os
import shutil
import sys
import time
from pathlib import Path

from .. import APP_ID, APP_NAME

OLD_ID, OLD_PRESET, FIRST_PRESET = "rapoodesktop", "Vor RapooDesktop", f"Vor {APP_NAME}"  # hieß bis Dezember 2026 so

DEFAULTS = {
    "theme": "n8",
    "tray": {"style": "number", "per_device": True},
    "warn": {"enabled": True, "percent": 15},
    "release_on_quit": True,
    "updates": "auto",  # auto: laden und beim nächsten Start einspielen, notify: nur melden, off: nie nachsehen
    "analog_headset": "",  # Headset am Klinkenanschluss, das sich nicht selbst zu erkennen gibt
    "devices": {},
    "presets": {},
    "aliases": {},  # Produkt-ID -> Gerät, damit Kabel, Funk und Bluetooth als ein Gerät erscheinen
}


def _dir(variable: str, fallback: str) -> Path:
    base = os.environ.get(variable)
    parent = Path(base) if base else Path.home() / fallback
    folder = parent / APP_ID
    if not folder.exists() and (parent / OLD_ID).is_dir():
        shutil.copytree(parent / OLD_ID, folder)
    return folder


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(text)
    temporary.replace(path)


class Config:
    def __init__(self, path: Path | None = None):
        self.path = path or _dir("XDG_CONFIG_HOME", ".config") / "config.json"
        self.data = copy.deepcopy(DEFAULTS)
        try:
            stored = json.loads(self.path.read_text())
        except FileNotFoundError:
            return
        except (OSError, ValueError):
            # Beschädigte Datei aufheben statt überschreiben
            self.path.replace(self.path.with_suffix(".defekt"))
            return
        for key, value in stored.items():
            if isinstance(value, dict) and isinstance(DEFAULTS.get(key), dict):
                self.data[key].update(value)
            else:
                self.data[key] = value
        for presets in self.data["presets"].values():
            if OLD_PRESET in presets:
                presets.setdefault(FIRST_PRESET, presets.pop(OLD_PRESET))
        old_autostart = autostart_file(OLD_ID)
        if path is None and old_autostart.exists():
            old_autostart.unlink()
            set_autostart(True)

    def save(self) -> None:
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
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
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
                self._cache[device_id] = json.loads((self.folder / f"akku-{device_id}.json").read_text())
            except (OSError, ValueError):
                self._cache[device_id] = []
        return self._cache[device_id]

    def add(self, device_id: str, percent: int, charging: bool, now: float | None = None) -> None:
        now = now or time.time()
        points = self.points(device_id)
        if points and points[-1][1:] == [percent, charging]:
            return
        points.append([int(now), percent, charging])
        points[:] = [p for p in points if p[0] > now - self.KEEP]
        _write(self.folder / f"akku-{device_id}.json", json.dumps(points))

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


def set_autostart(on: bool) -> None:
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
