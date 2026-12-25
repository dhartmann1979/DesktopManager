"""Eingebaute Geräte: Tastatur im Notebook mit Licht und Sondertasten, Trackpoint, Touchpad und Stift-Digitizer.

Drei Quellen gehören zusammen: der Kernel (Licht und Empfindlichkeit in ``/sys``), UPower (schaltet das Tastaturlicht ohne
Systemrechte) und der Desktop (Tempo, Scrollen, Antippen, siehe ``desktop.py``).
"""

from __future__ import annotations

import logging
import os
import queue
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path

from . import desktop, inputs
from .bluez import Bus, BusError
from .controls import FN_LABEL, Control
from .inputs import Input
from .workers import PanelError

log = logging.getLogger(__name__)
WATCHED, IDLE = 2, 60  # Sekunden zwischen zwei Blicken bei offenem und geschlossenem Fenster
UPOWER, UPOWER_LIGHT = "org.freedesktop.UPower", "org.freedesktop.UPower.KbdBacklight"
LEVELS = {1: ("Aus", "An"), 2: ("Aus", "Gedimmt", "Hell"), 3: ("Aus", "Niedrig", "Mittel", "Hell")}
PAUSES = [[0, "Nie"], [10, "Nach 10 s"], [30, "Nach 30 s"], [60, "Nach 1 min"], [300, "Nach 5 min"]]
TIMEOUTS = (5, 10, 15, 30, 60, 300, 900)
UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400}
GROUPS = ("Beleuchtung", "Tastatur", "Zeiger", "Scrollen", "Klicken", "Tablet", "Stift")

# Dateien des Treibers: Karte, Text, Hinweis und beim Schieberegler der Bereich
STICK_FILES = {
    "sensitivity": ("Zeiger", "Empfindlichkeit", "Wie stark der Trackpoint auf leichten Druck reagiert.", {"min": 1, "max": 255}),
    "speed": ("Zeiger", "Höchsttempo", "", {"min": 1, "max": 255}),
    "inertia": ("Zeiger", "Gegenschub beim Loslassen", "Bremst den Zeiger, sobald der Druck nachlässt.", {"min": 1, "max": 255}),
    "press_to_select": ("Klicken", "Antippen des Trackpoints klickt", "", None),
    "fn_lock": ("Tastatur", "FnLock", "Vertauscht die F-Tasten mit ihren aufgedruckten Funktionen, wie Fn und Esc.", None),
}


def _text(path: Path) -> str:
    try:
        return path.read_text().strip()
    except OSError:
        return ""


def _number(path: Path) -> int | None:
    text = _text(path)
    return int(text) if re.fullmatch(r"-?\d+", text) else None


def _write(path: Path, text: str) -> None:
    try:
        path.write_text(text)
    except OSError as error:
        raise PanelError(f"Der Treiber hat abgelehnt: {error.strerror}") from error


def _changeable(path: Path) -> bool:
    return os.access(path, os.W_OK)


@dataclass
class Built:
    """Ein eingebautes Gerät mit allem, was sich gerade einstellen lässt"""

    id: str
    kind: str  # keyboard, trackpoint, touchpad, tablet
    name: str
    link: str
    controls: list[Control]
    note: str
    keys: list[str] = field(default_factory=list)
    locked: list[str] = field(default_factory=list)  # gibt es, braucht aber erst die udev-Regel

    def state(self) -> dict:
        return {"id": self.id, "vendor": "other", "kind": self.kind, "name": self.name, "access": True, "online": True,
                "configurable": True, "battery": None, "firmware": "", "error": "", "usb": "", "link": self.link,
                "caps": {"controls": [c.public() for c in self.controls], "note": self.note, "keys": self.keys, "locked": self.locked, "effects": []},
                "settings": {c.key: c.read() for c in self.controls}}


class Backlight:
    """Tastaturlicht als LED des Kernels. Fehlt das Recht zum Schreiben, übernimmt UPower."""

    def __init__(self, path: Path, call: Callable):
        self.path, self.call = path, call
        self.max = _number(path / "max_brightness") or 1
        self._place: str | None = None

    @property
    def level(self) -> int:
        return _number(self.path / "brightness") or 0

    @property
    def place(self) -> str:
        """Objekt dieser LED in UPower oder nichts"""
        if self._place is None:
            self._place = self._find()
        return self._place

    def _find(self) -> str:
        base = "/org/freedesktop/UPower/KbdBacklight"
        try:
            text = self.call(UPOWER, base, "org.freedesktop.DBus.Introspectable", "Introspect")[0]
            children = [f"{base}/{name}" for name in re.findall(r'<node name="([^"/]+)"', text)]
            for child in children:
                native = self.call(UPOWER, child, "org.freedesktop.DBus.Properties", "Get", "ss", UPOWER_LIGHT, "NativePath")[0]
                if native.rsplit("/", 1)[-1] == self.path.name:
                    return child
            # Ältere Fassungen kennen nur eine Leuchte und nennen sie nicht. Dann muss wenigstens der Stand passen
            if not children and UPOWER_LIGHT in text and self.call(UPOWER, base, UPOWER_LIGHT, "GetMaxBrightness")[0] == self.max:
                return base
        except (BusError, OSError) as error:
            log.info("Kein Tastaturlicht in UPower: %s", error)
        return ""

    @property
    def usable(self) -> bool:
        return _changeable(self.path / "brightness") or bool(self.place)

    def set(self, level: int) -> None:
        if _changeable(self.path / "brightness"):
            _write(self.path / "brightness", str(level))
            return
        try:
            self.call(UPOWER, self.place, UPOWER_LIGHT, "SetBrightness", "i", level)
        except (BusError, OSError) as error:
            self._place = None  # nach einem Neustart von UPower neu suchen
            raise PanelError(f"UPower hat abgelehnt: {error}") from error


class Notebook(threading.Thread):
    """Hält den Stand der eingebauten Geräte aktuell und ruft ``changed`` bei Änderungen auf."""

    def __init__(self, config, changed, report, watched=lambda: False, *, root: Path = Path("/"), surface: desktop.Plain | None = None):
        super().__init__(name="notebook", daemon=True)
        self.config, self.changed, self.report, self.watched, self.root = config, changed, report, watched, root
        self.surface = surface or desktop.current()
        self.devices: list[Built] = []
        self.jobs: queue.Queue = queue.Queue()
        self.stopping = False
        self.model, self.portable = inputs.model(root), inputs.portable(root)
        self.lights: dict[str, Backlight] = {}
        self._bus: Bus | None = None
        self._restored: set[str] = set()
        self._unsaved = False
        self._shown: list[dict] = []
        self._dimmed: dict[str, int] = {}  # Licht, das wegen der Pause aus ist, mit der Stufe davor

    @property
    def kept(self) -> dict:
        return self.config.data["notebook"]

    # ---- D-Bus des Systems ----

    def _call(self, *args) -> list:
        if self._bus is None:
            self._bus = Bus()
        try:
            return self._bus.call(*args, timeout=2)
        except BusError as error:
            if not error.name or error.name == "timeout":
                self._bus.close()
                self._bus = None
            raise

    # ---- Suche ----

    def find(self) -> list[Built]:
        found = inputs.read(self.root)
        devices = [self._keyboard(found)] if self.portable else []
        inside = f"Eingebaut in: {self.model}." if self.model else ""
        shared = {"touchpad": "Touchpads", "trackpoint": "Trackpoints"}
        for device in found:
            if device.stick:
                kind, role, name = "trackpoint", "pointingstick", "TrackPoint" if "trackpoint" in device.name.lower() else "Zeigestift"
            elif device.pen:
                kind, role, name = "tablet", "tablet", inputs.tablet_name(device)
            elif device.touchpad and inputs.ours(device):
                kind, role, name = "touchpad", "touchpad", "Touchpad" if device.inside else device.name
            else:
                continue
            slug = f"notebook-{kind}" + (f"-{device.vid:04x}-{device.pid:04x}" if kind == "tablet" or not device.inside else "")
            if any(d.id == slug for d in devices):
                continue
            controls, locked = self._files(self.root / "sys" / device.device.lstrip("/")) if kind == "trackpoint" else ([], [])
            controls += self.surface.controls(role, device)
            note = [f"{device.name}.", inside if device.inside and self.portable else ""]
            if not self.surface.name:
                note.append("Tempo und Gesten verwaltet dein Desktop. Die App kennt dafür GNOME, Cinnamon und KDE Plasma.")
            elif kind == "tablet":
                note.append("Neue Stifte lernt GNOME auf seiner eigenen Seite „Grafiktablett“ kennen, wenn du sie dort einmal aufsetzt."
                            if isinstance(self.surface, desktop.Gnome) else "")
            elif not isinstance(self.surface, desktop.KWin):
                note.append(f"Was {self.surface.name} verwaltet, gilt für alle {shared[kind]} am Rechner.")
            devices.append(Built(slug, kind, name, device.link, _sorted(controls), " ".join(filter(None, note)), locked=locked))
        return devices

    def _keyboard(self, found: list[Input]) -> Built:
        controls, locked = [], []
        lights = {}
        for path in sorted((self.root / "sys/class/leds").glob("*kbd_backlight*")):
            if "046D" not in str(path.resolve()).upper():  # die gehört zu einer Tastatur von Logitech
                lights[path.name] = self.lights.get(path.name) or Backlight(path, self._call)
        self.lights = lights
        for number, light in enumerate(lights.values(), 1):
            more, shut = self._light(light, "" if len(lights) == 1 else f"_{number}", "" if len(lights) == 1 else f" {number}")
            controls += more
            locked += shut
        if any(light.usable for light in lights.values()) and self.surface.idle() is not None:
            controls.append(Control("light_idle", "choice", "Beleuchtung", "In Pausen ausschalten", lambda: self.kept["idle"], self._set_idle,
                                    "Beim nächsten Tastendruck geht das Licht wieder an. Dafür muss die App laufen.", options=PAUSES))
        for path in sorted((self.root / "sys/bus/platform/devices").glob("*/fn_lock")):
            more, shut = self._files(path.parent, ("fn_lock",))
            controls += more
            locked += shut
        apple = self.root / "sys/module/hid_apple/parameters/fnmode"
        if self.model.startswith("Apple") and (mode := _number(apple)) is not None:
            if _changeable(apple):
                controls.append(Control("fnmode", "switch", "Tastatur", FN_LABEL, lambda: mode != 2, lambda v: _write(apple, "1" if v else "2")))
            else:
                locked.append(FN_LABEL)
        board = next((d for d in found if d.bus == inputs.I8042 and "keyboard" in d.name.lower()), Input("", 0, 0, 0))
        controls += self.surface.controls("keyboard", board)
        note = f"Eingebaut in: {self.model}." if self.model else "Die Tastatur in deinem Notebook."
        if not lights:
            note += " Ein Tastaturlicht meldet der Kernel hier nicht."
        return Built("notebook-keyboard", "keyboard", "Notebook-Tastatur", "builtin", _sorted(controls), note, inputs.special(found), locked)

    def _light(self, light: Backlight, tail: str, number: str) -> tuple[list[Control], list[str]]:
        controls, locked = [], []
        level = self._dimmed.get(light.path.name, light.level)
        if light.usable:
            name, text = f"light{tail}", f"Tastaturlicht{number}"
            if light.max in LEVELS:
                options = [[i, label] for i, label in enumerate(LEVELS[light.max])]
                controls.append(Control(name, "choice", "Beleuchtung", text, lambda: level, partial(self._set_light, light), options=options))
            else:
                controls.append(Control(name, "range", "Beleuchtung", text, lambda: level, partial(self._set_light, light), max=light.max,
                                        step=max(1, light.max // 20), unit=f"von {light.max}", names={"0": "aus"}))
        else:
            locked.append(f"Tastaturlicht{number}")
        for file, make in (("multi_intensity", self._color), ("stop_timeout", self._timeout), ("als_enabled", self._sensor)):
            path = light.path / file
            if (control := make(path, tail, number, light.max)) and _changeable(path):
                controls.append(control)
            elif control:
                locked.append(control.label)
        return controls, locked

    def _set_light(self, light: Backlight, level: int) -> None:
        self._dimmed.pop(light.path.name, None)
        light.set(level)

    def _color(self, path: Path, tail: str, number: str, full: int) -> Control | None:
        order = _text(path.with_name("multi_index")).split()
        now = _text(path).split()
        if sorted(order) != ["blue", "green", "red"] or len(now) != 3 or not all(part.isdigit() for part in now):
            return None
        parts = dict(zip(order, now, strict=True))
        color = "#" + "".join(f"{min(255, round(int(parts[name]) * 255 / full)):02x}" for name in ("red", "green", "blue"))

        def write(value: str) -> None:
            new = {name: round(int(value[at : at + 2], 16) * full / 255) for name, at in (("red", 1), ("green", 3), ("blue", 5))}
            _write(path, " ".join(str(new[name]) for name in order))
            self._keep(path, _text(path))

        self._restore(path)
        return Control(f"light_color{tail}", "color", "Beleuchtung", f"Farbe{number}", lambda: color, write)

    def _timeout(self, path: Path, tail: str, number: str, full: int) -> Control | None:
        match = re.fullmatch(r"(\d+)([smhd])", _text(path))
        if not match:
            return None
        now = int(match[1]) * UNITS[match[2]]
        options = [[s, f"{s} s" if s < 60 else f"{s // 60} min" if s < 3600 else f"{s // 3600} h"] for s in sorted({*TIMEOUTS, now})]
        return Control(f"light_timeout{tail}", "choice", "Beleuchtung", f"Licht nach dem Tippen{number}", lambda: now, lambda v: _write(path, f"{v}s"),
                       "Diese Zeit hält sich das Notebook selbst. Manche Modelle runden sie.", options=options)

    def _sensor(self, path: Path, tail: str, number: str, full: int) -> Control | None:
        now = _number(path)
        return None if now is None else Control(f"light_sensor{tail}", "switch", "Beleuchtung", f"Nach dem Umgebungslicht{number}",
                                                lambda: now == 1, lambda v: _write(path, str(int(v))))

    # ---- Dateien des Treibers ----

    def _files(self, folder: Path, names=tuple(STICK_FILES)) -> tuple[list[Control], list[str]]:
        controls, locked = [], []
        for name in names:
            group, label, hint, span = STICK_FILES[name]
            path = folder / name
            if _number(path) is None:
                continue
            if not _changeable(path):
                locked.append(label)
                continue
            self._restore(path)

            def write(value, path=path) -> None:
                _write(path, str(int(value)))
                self._keep(path, str(int(value)))

            now = _number(path) or 0
            controls.append(Control(f"driver_{name}", "switch", group, label, lambda now=now: now == 1, write, hint) if span is None else
                            Control(f"driver_{name}", "range", group, label, lambda now=now: now, write, hint, **span))
        return controls, locked

    def _keep(self, path: Path, text: str) -> None:
        """Der Treiber vergisst diese Werte beim Neustart, also merkt die App sie sich."""
        self.kept["saved"][str(path)] = text
        self._restored.add(str(path))
        self._unsaved = True

    def _restore(self, path: Path) -> None:
        if str(path) in self._restored or not _changeable(path):
            return
        self._restored.add(str(path))
        saved = self.kept["saved"].get(str(path))
        if isinstance(saved, str) and re.fullmatch(r"\d+( \d+){0,2}", saved) and saved != _text(path):
            try:
                _write(path, saved)
            except PanelError as error:
                log.info("%s: %s", path, error)

    # ---- Licht in Pausen ----

    def _set_idle(self, seconds: int) -> None:
        self.kept["idle"] = seconds
        self._unsaved = True
        if not seconds:
            self._brighten()

    def _brighten(self) -> None:
        for name, level in list(self._dimmed.items()):
            del self._dimmed[name]
            if (light := self.lights.get(name)) and not light.level:  # sonst hat inzwischen jemand die Taste gedrückt
                try:
                    light.set(level)
                except PanelError as error:
                    log.info("Tastaturlicht: %s", error)

    def _dim(self) -> None:
        """Schaltet das Licht nach der gewählten Pause aus und bei der nächsten Eingabe wieder ein"""
        limit = self.kept["idle"]
        if not limit or not self.lights or (idle := self.surface.idle()) is None:
            return
        if idle < limit:
            self._brighten()
            return
        for name, light in self.lights.items():
            if name not in self._dimmed and (level := light.level) and light.usable:
                try:
                    light.set(0)
                    self._dimmed[name] = level
                except PanelError as error:
                    log.info("Tastaturlicht: %s", error)

    def _tick(self) -> float:
        """Sekunden bis zum nächsten Blick auf die Pause. Solange das Licht aus ist, zählt jeder Moment."""
        if not self.kept["idle"] or not self.lights:
            return IDLE
        if self._dimmed:
            return 0.5
        idle = self.surface.idle()
        if idle is None:
            return IDLE
        left = self.kept["idle"] - idle
        return max(0.5, left) if left > 0 else 5  # von Hand ausgeschaltet, dann gibt es nichts zu tun

    # ---- Thread ----

    def refresh(self) -> None:
        self.devices = self.find()
        if (shown := [device.state() for device in self.devices]) != self._shown:
            self._shown = shown
            self.changed()

    def run(self) -> None:
        due = 0.0
        while not self.stopping:
            try:
                if time.monotonic() >= due:
                    self.refresh()
                    due = time.monotonic() + (WATCHED if self.watched() else IDLE)
                self._dim()
                wait = min(self._tick(), max(0.05, due - time.monotonic()))
            except Exception:
                log.exception("Eingebaute Geräte")
                wait, due = IDLE, 0.0
            self._work(wait)
            due = min(due, time.monotonic() + WATCHED) if self.watched() else due
        self._brighten()
        self.surface.close()
        if self._bus:
            self._bus.close()

    def _work(self, seconds: float) -> None:
        """Wartet auf Aufträge und liest danach einmal neu, damit die Oberfläche den wirklichen Stand zeigt."""
        try:
            jobs = [self.jobs.get(timeout=seconds)]
        except queue.Empty:
            return
        while not self.jobs.empty():
            jobs.append(self.jobs.get_nowait())
        orders = [job for job in jobs if job]
        answers = []
        for place, (device_id, name, value, live) in enumerate(orders):
            if any(later[:2] == (device_id, name) for later in orders[place + 1 :]):
                answers.append((device_id, name, ""))
                continue
            try:
                device = next(d for d in self.devices if d.id == device_id)
                control = next(c for c in device.controls if c.key == name)
                control.write(control.clean(value))
                if self._unsaved and not live:
                    self._save()
                answers.append((device_id, name, ""))
            except StopIteration:
                answers.append((device_id, name, "Diese Einstellung gibt es gerade nicht."))
            except (PanelError, ValueError) as error:
                answers.append((device_id, name, str(error)))
        if not self.stopping:
            self.refresh()
        for answer in answers:
            self.report(*answer)

    def _save(self) -> None:
        try:
            self.config.save()
            self._unsaved = False
        except OSError as error:
            raise PanelError(f"Einstellungen nicht gespeichert: {error.strerror}") from error

    def look(self) -> None:
        """Sieht sofort nach, etwa weil das Fenster aufgeht"""
        self.jobs.put(None)

    def submit(self, device_id: str, name: str, value, live: bool = False) -> None:
        self.jobs.put((device_id, name, value, live))

    def stop(self) -> None:
        self.stopping = True
        self.jobs.put(None)
        if self.is_alive():  # das Licht soll nicht aus bleiben
            self.join(timeout=4)


def _sorted(controls: list[Control]) -> list[Control]:
    return sorted(controls, key=lambda control: GROUPS.index(control.group))


def merge(devices: dict[str, dict], built: list[Built]) -> set[str]:
    """Hängt die eingebauten Geräte an die Liste an. Liefert ihre Kennungen."""
    for device in built:
        devices[device.id] = device.state()
    return {device.id for device in built}
