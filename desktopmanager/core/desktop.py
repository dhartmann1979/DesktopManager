"""Einstellungen für Zeigegeräte, die der Desktop verwaltet: GNOME und Cinnamon über gsettings, KDE Plasma über KWin.

Unter Wayland darf nur der Desktop selbst solche Geräte einstellen. Deshalb gibt es hier für jeden einen eigenen Weg, und
angeboten wird nur, was er auf Nachfrage wirklich kennt.
"""

from __future__ import annotations

import ast
import configparser
import os
import re
import subprocess
from pathlib import Path

from .bluez import Bus, BusError
from .controls import Control
from .inputs import Input
from .workers import PanelError

# Druckkurven des Stifts, von weich nach hart, wie in den Einstellungen von GNOME
CURVES = (([0, 75, 25, 100], "Sehr weich"), ([0, 50, 50, 100], "Weich"), ([0, 25, 75, 100], "Etwas weicher"), ([0, 0, 100, 100], "Normal"),
          ([25, 0, 100, 75], "Etwas härter"), ([50, 0, 100, 50], "Hart"), ([75, 0, 100, 25], "Sehr hart"))
OWN = [99, "Eigene Kurve"]
PROFILE = (("default", "Standard"), ("adaptive", "Mit Beschleunigung"), ("flat", "Gleichmäßig"))
PEN_ACTIONS = (("default", "Standard"), ("middle", "Mittelklick"), ("right", "Rechtsklick"), ("back", "Zurück"), ("forward", "Vorwärts"),
               ("switch-monitor", "Bildschirm wechseln"), ("show-on-screen-help", "Hilfe zeigen"), ("keybinding", "Tastenkürzel"))
OFF_HINT = "Ausgeschaltet kommst du nur noch mit Trackpoint, Maus oder Tastatur weiter."
SPEED = {"min": -100, "max": 100, "step": 5, "unit": "%"}
SCROLL = {"min": 10, "max": 300, "step": 10, "unit": "%"}

# Schlüssel in gsettings, Karte, Text, Hinweis, dann Auswahl oder Bereich mit Teiler oder nichts für einen Schalter
GNOME = {
    "touchpad": (
        ("send-events", "Zeiger", "Touchpad", OFF_HINT,
         (("enabled", "An"), ("disabled-on-external-mouse", "Aus, wenn eine Maus steckt"), ("disabled", "Aus"))),
        ("speed", "Zeiger", "Geschwindigkeit", "", (SPEED, 100)),
        ("accel-profile", "Zeiger", "Beschleunigung", "", PROFILE),
        ("disable-while-typing", "Zeiger", "Beim Tippen sperren", "Verhindert Sprünge, wenn der Handballen das Touchpad berührt.", None),
        ("disable-while-typing-timeout", "Zeiger", "Danach gesperrt für", "", ({"min": 100, "max": 2000, "step": 50, "unit": "ms"}, 1)),
        ("natural-scroll", "Scrollen", "Inhalt folgt den Fingern", "Wie auf dem Handy. Ausgeschaltet bewegst du die Bildlaufleiste.", None),
        ("scroll-speed", "Scrollen", "Tempo beim Scrollen", "", (SCROLL, 100)),
        ("two-finger-scrolling-enabled", "Scrollen", "Mit zwei Fingern", "", None),
        ("edge-scrolling-enabled", "Scrollen", "Am rechten Rand", "", None),
        ("tap-to-click", "Klicken", "Antippen klickt", "", None),
        ("tap-button-map", "Klicken", "Mit 2 und 3 Fingern", "",
         (("default", "Standard"), ("lrm", "Rechts, Mitte"), ("lmr", "Mitte, Rechts"))),
        ("tap-and-drag", "Klicken", "Antippen und ziehen", "", None),
        ("tap-and-drag-lock", "Klicken", "Beim Ziehen kurz absetzen", "Der Finger darf neu ansetzen, ohne loszulassen.", None),
        ("click-method", "Klicken", "Rechtsklick durch", "",
         (("default", "Standard"), ("fingers", "Zwei Finger"), ("areas", "Untere rechte Ecke"), ("none", "Keine"))),
        ("middle-click-emulation", "Klicken", "Links und rechts zugleich ist Mittelklick", "", None),
        ("left-handed", "Klicken", "Haupttaste", "", (("mouse", "Wie bei der Maus"), ("right", "Links"), ("left", "Rechts"))),
    ),
    "pointingstick": (
        ("speed", "Zeiger", "Geschwindigkeit", "", (SPEED, 100)),
        ("accel-profile", "Zeiger", "Beschleunigung", "", PROFILE),
        ("scroll-method", "Scrollen", "Scrollen mit der mittleren Taste", "Taste halten und den Trackpoint kippen.",
         (("default", "Standard"), ("on-button-down", "An"), ("none", "Aus"))),
    ),
    "keyboard": (
        ("repeat", "Tastatur", "Gehaltene Taste wiederholen", "", None),
        ("delay", "Tastatur", "Pause bis zur Wiederholung", "", ({"min": 100, "max": 2000, "step": 50, "unit": "ms"}, 1)),
        ("repeat-interval", "Tastatur", "Abstand der Wiederholungen", "Je kleiner, desto schneller.",
         ({"min": 10, "max": 200, "step": 5, "unit": "ms"}, 1)),
        ("numlock-state", "Tastatur", "Num-Taste an", "", None),
    ),
    "tablet": (
        ("mapping", "Tablet", "Der Stift bewegt den Zeiger", "", (("absolute", "Wie auf Papier"), ("relative", "Wie eine Maus"))),
        ("keep-aspect", "Tablet", "Seitenverhältnis des Bildschirms halten", "Kreise bleiben rund. Dafür bleibt ein Rand des Tablets frei.", None),
        ("left-handed", "Tablet", "Tablet um 180° gedreht", "Für die Bedienung mit links.", None),
    ),
    "tablet.stylus": (
        ("button-action", "Stift", "Untere Taste", "", PEN_ACTIONS),
        ("secondary-button-action", "Stift", "Obere Taste", "", PEN_ACTIONS),
        ("tertiary-button-action", "Stift", "Dritte Taste", "", PEN_ACTIONS),
    ),
}

# Eigenschaft in KWin, Karte, Text, Hinweis, dann Bereich mit Teiler, Auswahl aus Schaltern oder nichts; zuletzt, woran KWin die Funktion erkennt
_KWIN_POINTER = (
    ("pointerAcceleration", "Zeiger", "Geschwindigkeit", "", (SPEED, 100), "supportsPointerAcceleration"),
    ("acceleration", "Zeiger", "Beschleunigung", "", (("pointerAccelerationProfileAdaptive", "Mit Beschleunigung"),
                                                         ("pointerAccelerationProfileFlat", "Gleichmäßig")), "supportsPointerAccelerationProfileFlat"),
    ("naturalScroll", "Scrollen", "Inhalt folgt den Fingern", "", None, "supportsNaturalScroll"),
    ("scrollFactor", "Scrollen", "Tempo beim Scrollen", "", (SCROLL, 100), "supportsNaturalScroll"),
    ("leftHanded", "Klicken", "Haupttaste rechts", "Für die Bedienung mit links.", None, "supportsLeftHanded"),
    ("middleEmulation", "Klicken", "Links und rechts zugleich ist Mittelklick", "", None, "supportsMiddleEmulation"),
)
KWIN = {
    "touchpad": (
        ("enabled", "Zeiger", "Touchpad an", OFF_HINT, None, "supportsDisableEvents"),
        ("disableEventsOnExternalMouse", "Zeiger", "Aus, wenn eine Maus steckt", "", None, "supportsDisableEventsOnExternalMouse"),
        ("disableWhileTyping", "Zeiger", "Beim Tippen sperren", "", None, "supportsDisableWhileTyping"),
        *_KWIN_POINTER,
        ("scrolling", "Scrollen", "Scrollen", "", (("scrollTwoFinger", "Mit zwei Fingern"), ("scrollEdge", "Am rechten Rand")), "supportsScrollEdge"),
        ("tapToClick", "Klicken", "Antippen klickt", "", None, "tapFingerCount"),
        ("lmrTapButtonMap", "Klicken", "Zwei Finger tippen ist Mittelklick", "", None, "supportsLmrTapButtonMap"),
        ("tapAndDrag", "Klicken", "Antippen und ziehen", "", None, "tapFingerCount"),
        ("tapDragLock", "Klicken", "Beim Ziehen kurz absetzen", "", None, "tapFingerCount"),
        ("clicking", "Klicken", "Rechtsklick durch", "", (("clickMethodClickfinger", "Zwei Finger"), ("clickMethodAreas", "Untere rechte Ecke")),
         "supportsClickMethodClickfinger"),
    ),
    "pointingstick": (
        *_KWIN_POINTER,
        ("scrollOnButtonDown", "Scrollen", "Scrollen mit der mittleren Taste", "Taste halten und den Trackpoint kippen.", None, "supportsScrollOnButtonDown"),
    ),
    "keyboard": (),
    "tablet": (
        ("tabletToolIsRelative", "Tablet", "Zeiger wie mit einer Maus bewegen", "", None, "tabletTool"),
        ("mapToWorkspace", "Tablet", "Über alle Bildschirme", "", None, "tabletTool"),
        ("leftHanded", "Tablet", "Tablet um 180° gedreht", "Für die Bedienung mit links.", None, "supportsLeftHanded"),
        ("pressureRangeMin", "Stift", "Malt ab", "Anteil des vollen Drucks.", ({"max": 90, "step": 5, "unit": "%"}, 100), "supportsPressureRange"),
        ("pressureRangeMax", "Stift", "Volle Stärke bei", "", ({"min": 10, "step": 5, "unit": "%"}, 100), "supportsPressureRange"),
    ),
}


def _choice(key: str, group: str, label: str, hint: str, options: list, now: int, write) -> Control:
    return Control(key, "choice", group, label, lambda: now, write, hint, options=options)


def _range(key: str, group: str, label: str, hint: str, span: dict, now: int, write) -> Control:
    return Control(key, "range", group, label, lambda: now, write, hint, **span)


class Plain:
    """Ein Desktop, der solche Einstellungen nicht anbietet"""

    name = ""

    def controls(self, role: str, device: Input) -> list[Control]:
        return []

    def idle(self) -> float | None:
        """Sekunden seit der letzten Eingabe oder None, wenn der Desktop das nicht verrät"""
        return None

    def close(self) -> None:
        pass


class _Session(Plain):
    """Verbindung zum D-Bus der Anmeldung. Sie entsteht erst, wenn jemand sie braucht."""

    def __init__(self):
        self._bus: Bus | None = None

    def _call(self, *args) -> list:
        if self._bus is None:
            self._bus = Bus(os.environ.get("DBUS_SESSION_BUS_ADDRESS") or f"unix:path=/run/user/{os.getuid()}/bus")
        try:
            return self._bus.call(*args, timeout=2)
        except BusError as error:
            if not error.name or error.name == "timeout":  # die Verbindung taugt nichts mehr, der nächste Aufruf öffnet eine neue
                self.close()
            raise

    def close(self) -> None:
        if self._bus:
            self._bus.close()
            self._bus = None


class Gnome(_Session):
    """GNOME und seine Verwandten. ``prefix`` ist die Stelle in gsettings, ``shell`` der Fensterverwalter am D-Bus."""

    def __init__(self, name: str = "GNOME", prefix: str = "org.gnome.desktop.peripherals", shell: str = "org.gnome.Mutter"):
        super().__init__()
        self.name, self.prefix, self.shell = name, prefix, shell
        self._ranges: dict[tuple[str, str], str] = {}

    @staticmethod
    def _run(*args: str) -> str:
        try:
            run = subprocess.run(["gsettings", *args], capture_output=True, text=True, timeout=5, check=False)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise PanelError("gsettings antwortet nicht.") from error
        if run.returncode:
            raise PanelError(f"Der Desktop hat abgelehnt: {run.stderr.strip()}")
        return run.stdout

    def _values(self, place: str) -> dict[str, str]:
        try:
            lines = self._run("list-recursively", place).splitlines()
        except PanelError:  # dieses Schema gibt es hier nicht
            return {}
        return {parts[1]: parts[2] for line in lines if len(parts := line.split(" ", 2)) == 3}

    def _range(self, place: str, key: str) -> str:
        known = place.partition(":")[0], key
        if known not in self._ranges:
            try:
                self._ranges[known] = self._run("range", place, key)
            except PanelError:
                self._ranges[known] = ""
        return self._ranges[known]

    def _table(self, role: str, places: list[str]) -> list[Control]:
        """Regler aus der Tabelle. Bei mehreren Stellen zählt der Stand der ersten, geschrieben werden alle."""
        found = []
        values = self._values(places[0])
        for key, group, label, hint, form in GNOME[role]:
            if key not in values:
                continue
            now = values[key]

            def put(text: str, key=key) -> None:
                for place in places:
                    self._run("set", place, key, text)

            name = key.replace("-", "_")
            if form is None:
                found.append(Control(name, "switch", group, label, lambda now=now: now == "true", lambda v, put=put: put(str(bool(v)).lower()), hint))
            elif isinstance(form[0], dict):
                span, scale = dict(form[0]), form[1]
                if limits := re.match(r"range d (\S+) (\S+)", self._range(places[0], key)):
                    span["min"], span["max"] = max(span["min"], round(float(limits[1]) * scale)), min(span["max"], round(float(limits[2]) * scale))
                number = round(float(now.split()[-1]) * scale)
                write = (lambda v, put=put, scale=scale: put(str(v / scale))) if scale > 1 else (lambda v, put=put: put(str(v)))
                found.append(_range(name, group, label, hint, span, number, write))
            else:
                can = self._range(places[0], key)
                nick = now.strip("'")
                options = [[i, text] for i, (word, text) in enumerate(form) if f"'{word}'" in can and (word != "keybinding" or word == nick)]
                chosen = next((i for i, (word, _) in enumerate(form) if word == nick), None)
                if chosen is not None and len(options) > 1:
                    found.append(_choice(name, group, label, hint, options, chosen, lambda v, put=put, form=form: put(f"'{form[v][0]}'")))
        return found

    def controls(self, role: str, device: Input) -> list[Control]:
        if role != "tablet":
            return self._table(role, [f"{self.prefix}.{role}"])
        base, card = "/" + self.prefix.replace(".", "/"), f"{device.vid:04x}:{device.pid:04x}"
        place = f"{self.prefix}.tablet:{base}/tablets/{card}/"
        found = []
        if not device.direct:  # auf dem Bildschirm selbst gibt es nichts zuzuordnen
            found = self._table("tablet", [place])
            if output := self._output(place):
                found.insert(1, output)
        styli = [f"{self.prefix}.tablet.stylus:{base}/stylus/{pen}/" for pen in (*_pens(card), f"default-{card}")]
        for key, label in (("pressure-curve", "Druck der Spitze"), ("eraser-pressure-curve", "Druck des Radierers")):
            if control := self._curve(styli, key, label):
                found.append(control)
        return found + self._table("tablet.stylus", styli)

    def _curve(self, places: list[str], key: str, label: str) -> Control | None:
        try:
            now = ast.literal_eval(self._values(places[0])[key])
        except (KeyError, ValueError, SyntaxError):
            return None
        options = [[i, text] for i, (_, text) in enumerate(CURVES)]
        chosen = next((i for i, (curve, _) in enumerate(CURVES) if curve == now), OWN[0])

        def write(value: int) -> None:
            if value != OWN[0]:
                for place in places:
                    self._run("set", place, key, str(CURVES[value][0]))

        return _choice(key.replace("-", "_"), "Stift", label, "", options + ([OWN] if chosen == OWN[0] else []), chosen, write)

    def _output(self, place: str) -> Control | None:
        """Auf welchen Bildschirm das Tablet zeigt. GNOME merkt sich Hersteller, Modell und Nummer des Bildschirms."""
        try:
            screens = self._screens()
            now = ast.literal_eval(self._values(place)["output"])[:3]
        except (BusError, OSError, KeyError, ValueError, SyntaxError, IndexError):
            return None
        if len(screens) < 2:
            return None
        chosen = next((i for i, (ids, _) in enumerate(screens, 1) if ids == now), 0)

        def write(value: int) -> None:
            ids = screens[value - 1][0] if value else ["", "", ""]
            self._run("set", place, "output", "[" + ", ".join("'" + part.replace("\\", "\\\\").replace("'", "\\'") + "'" for part in ids) + "]")

        return _choice("output", "Tablet", "Zeichnet auf", "", [[0, "Automatisch"]] + [[i, name] for i, (_, name) in enumerate(screens, 1)], chosen, write)

    def _screens(self) -> list[tuple[list[str], str]]:
        base = f"{self.shell}.DisplayConfig"
        monitors = self._call(base, "/" + base.replace(".", "/"), base, "GetCurrentState")[1]
        return [(list(ids[1:4]), str(more.get("display-name") or ids[0])) for ids, _, more in monitors]

    def idle(self) -> float | None:
        base = f"{self.shell}.IdleMonitor"
        try:
            return self._call(base, "/" + base.replace(".", "/") + "/Core", base, "GetIdletime")[0] / 1000
        except (BusError, OSError):
            return None


def _pens(card: str) -> list[str]:
    """Nummern der Stifte, die GNOME an diesem Tablet schon gesehen hat. Stifte ohne Nummer teilen sich eine Einstellung."""
    base = os.environ.get("XDG_CACHE_HOME")
    known = configparser.ConfigParser(interpolation=None)
    try:
        known.read((Path(base) if base else Path.home() / ".cache") / "gnome-control-center/wacom/devices")
        styli = known.get(card, "Styli", fallback="")
    except (configparser.Error, OSError, UnicodeDecodeError):
        return []
    return [pen for pen in styli.split(";") if re.fullmatch(r"[0-9a-f]+", pen) and int(pen, 16) > 1]


class KWin(_Session):
    name = "KDE Plasma"
    SERVICE, FACE = "org.kde.KWin", "org.kde.KWin.InputDevice"
    PROPERTIES = "org.freedesktop.DBus.Properties"

    def _values(self, event: str) -> dict:
        try:
            return self._call(self.SERVICE, f"/org/kde/KWin/InputDevice/{event}", self.PROPERTIES, "GetAll", "s", self.FACE)[0]
        except (BusError, OSError):
            return {}

    def controls(self, role: str, device: Input) -> list[Control]:
        event = next(iter(device.events), "")
        values = self._values(event) if event and KWIN[role] else {}
        found = []

        def put(name: str, value) -> None:
            kind = "b" if isinstance(value, bool) else "s" if isinstance(value, str) else "d"
            try:
                self._call(self.SERVICE, f"/org/kde/KWin/InputDevice/{event}", self.PROPERTIES, "Set", "ssv", self.FACE, name, (kind, value))
            except (BusError, OSError) as error:
                raise PanelError(f"KDE Plasma hat abgelehnt: {error}") from error

        for name, group, label, hint, form, needs in KWIN[role]:
            picks = form is not None and not isinstance(form[0], dict)
            if not values.get(needs) or (form[0][0] if picks else name) not in values:
                continue
            if form is None:
                found.append(Control(name, "switch", group, label, lambda now=values[name]: bool(now), lambda v, name=name: put(name, bool(v)), hint))
            elif not picks:
                scale = form[1]
                found.append(_range(name, group, label, hint, form[0], round(values[name] * scale), lambda v, name=name, scale=scale: put(name, v / scale)))
            else:
                chosen = next((i for i, (one, _) in enumerate(form) if values.get(one)), 0)
                found.append(_choice(name, group, label, hint, [[i, text] for i, (_, text) in enumerate(form)], chosen,
                                     lambda v, form=form: put(form[v][0], True)))
        return found


def current() -> Plain:
    names = os.environ.get("XDG_CURRENT_DESKTOP", "").upper().split(":")
    if "KDE" in names:
        return KWin()
    if "X-CINNAMON" in names or "CINNAMON" in names:
        return Gnome("Cinnamon", "org.cinnamon.desktop.peripherals", "org.cinnamon.Muffin")
    if {"GNOME", "UNITY", "BUDGIE", "PANTHEON", "GNOME-CLASSIC"} & set(names):
        return Gnome()
    return Plain()
