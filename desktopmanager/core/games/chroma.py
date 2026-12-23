"""Razer Chroma SDK: die REST-Schnittstelle, die Spiele auf 127.0.0.1:54235 erwarten.

Aufbau nach Razers Beschreibung (assets.razerzone.com/dev_portal/REST/html/index.html): Ein Spiel meldet sich an, bekommt
eine Sitzung und schickt je Geräteart einen Effekt. Ohne Lebenszeichen endet die Sitzung nach 15 Sekunden. Die
Nachbildung der DLL in tools/bruecke schickt dieselben Effekte über ``bridge``.
"""

from __future__ import annotations

import itertools
import math
import uuid

from . import frame as f
from .frame import BLACK, Color, Frame, bgr
from .source import Source

PORT = 54235
SILENCE = 15
DEVICES = {"keyboard": "keyboard", "mouse": "mouse", "mousepad": "mousemat", "headset": "headset", "keypad": "keypad", "chromalink": "link"}
VERSION = {"core": "3.37.01", "device": "3.37.01", "version": "3.37.01"}
INVALID, NOT_FOUND = 87, 1168  # Fehlernummern von Windows, wie das SDK sie meldet
MAX_EFFECTS = 2000

# Zeile und Spalte im Raster 6 × 22 -> HID-Code
GRID: dict[tuple[int, int], int] = {
    (0, 1): 0x29, **{(0, 3 + i): 0x3A + i for i in range(12)}, (0, 15): 0x46, (0, 16): 0x47, (0, 17): 0x48,
    (1, 1): 0x35, **{(1, 2 + i): 0x1E + i for i in range(10)}, (1, 12): 0x2D, (1, 13): 0x2E, (1, 14): 0x2A, (1, 15): 0x49, (1, 16): 0x4A,
    (1, 17): 0x4B, (1, 18): 0x53, (1, 19): 0x54, (1, 20): 0x55, (1, 21): 0x56,
    (2, 1): 0x2B, **{(2, 2 + i): u for i, u in enumerate((0x14, 0x1A, 0x08, 0x15, 0x17, 0x1C, 0x18, 0x0C, 0x12, 0x13, 0x2F, 0x30, 0x31))},
    (2, 15): 0x4C, (2, 16): 0x4D, (2, 17): 0x4E, (2, 18): 0x5F, (2, 19): 0x60, (2, 20): 0x61, (2, 21): 0x57,
    (3, 1): 0x39, **{(3, 2 + i): u for i, u in enumerate((0x04, 0x16, 0x07, 0x09, 0x0A, 0x0B, 0x0D, 0x0E, 0x0F, 0x33, 0x34, 0x32, 0x28))},
    (3, 18): 0x5C, (3, 19): 0x5D, (3, 20): 0x5E,
    (4, 1): 0xE1, **{(4, 2 + i): u for i, u in enumerate((0x64, 0x1D, 0x1B, 0x06, 0x19, 0x05, 0x11, 0x10, 0x36, 0x37, 0x38))}, (4, 14): 0xE5,
    (4, 16): 0x52, (4, 18): 0x59, (4, 19): 0x5A, (4, 20): 0x5B, (4, 21): 0x58,
    (5, 1): 0xE0, (5, 2): 0xE3, (5, 3): 0xE2, (5, 7): 0x2C, (5, 11): 0xE6, (5, 12): 0xE7, (5, 13): 0x65, (5, 14): 0xE4,
    (5, 15): 0x50, (5, 16): 0x51, (5, 17): 0x4F, (5, 19): 0x62, (5, 20): 0x63,
    **{(1 + i, 0): f.G_KEY + 1 + i for i in range(5)}, (0, 20): f.LOGO,
}


def _strip(count: int) -> list[tuple[float, float]]:
    """Rund um ein Mauspad, von rechts oben unten herum nach links oben"""
    spots = []
    for i in range(count):
        way = (i + 0.5) / count * 3
        spots.append((1.0, way) if way < 1 else (2 - way, 1.0) if way < 2 else (0.0, 3 - way))
    return spots


def _mouse_leds() -> dict[int, tuple[float, float]]:
    """Die alte Zählung: Rad, Logo, Licht und 14 LEDs am Rand"""
    return {1: f.WHEEL, 2: f.BADGE, 3: (0.5, 0.5), **{4 + i: (0.0, (i + 1) / 8) for i in range(7)}, **{11 + i: (1.0, (i + 1) / 8) for i in range(7)}}


def _numbers(raw, count: int) -> list[int]:
    if not isinstance(raw, list) or len(raw) < count or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in raw[:count]):
        raise ValueError("Farben fehlen")
    return [int(v) for v in raw[:count]]


def _table(raw, rows: int, columns: int) -> list[list[int]]:
    if not isinstance(raw, list) or len(raw) < rows:
        raise ValueError("Zeilen fehlen")
    return [_numbers(row, columns) for row in raw[:rows]]


def _spread(table: list[list[int]]) -> list[f.Cell]:
    rows, columns = len(table), len(table[0])
    return [((x + 0.5) / columns, (y + 0.5) / rows, bgr(value)) for y, row in enumerate(table) for x, value in enumerate(row)]


class Effect:
    """Ein geprüfter Effekt. ``still`` steht fest, die übrigen bewegen sich."""

    def __init__(self, device: str, raw: dict):
        name, param = str(raw.get("effect", "")).removeprefix("CHROMA_"), raw.get("param")
        self.device, self.name, self.led = device, name, None
        self.keys: dict[int, Color] = {}
        self.cells: list[f.Cell] = []
        self.colors: list[Color] = []
        if name == "NONE":
            self.name, self.colors = "STATIC", [BLACK]
        elif name in ("STATIC", "BREATHING", "BLINKING", "REACTIVE"):
            if not isinstance(param, dict):
                raise ValueError("Farbe fehlt")
            given = [param[k] for k in ("color", "color1", "color2") if k in param]
            if not given and name != "BREATHING":
                raise ValueError("Farbe fehlt")
            self.colors = [bgr(v) for v in _numbers(given, len(given))]
            if name == "REACTIVE":  # leuchtet nur beim Tippen, und Tastendrücke liest DesktopManager nicht mit
                self.name, self.colors = "STATIC", [BLACK]
        elif name in ("CUSTOM", "CUSTOM2", "CUSTOM_KEY"):
            self._custom(name, param)
            self.name = "CUSTOM"
        elif name not in ("SPECTRUMCYCLING", "WAVE"):
            raise ValueError("Unbekannter Effekt")
        if device == "mouse" and isinstance(param, dict) and isinstance(param.get("led"), int) and param["led"] in _mouse_leds():
            self.led = param["led"]

    def _custom(self, name: str, param) -> None:
        match self.device:
            case "keyboard":
                over = None
                if isinstance(param, dict):
                    over, param = _table(param["key"], 6, 22) if "key" in param else None, param.get("color")
                table = _table(param, 6, 22) if not (isinstance(param, list) and len(param) == 8) else _table(param, 8, 24)
                small = len(table) == 6
                self.cells = _spread(table)
                for (row, column), usage in GRID.items():
                    value = table[row][column] if small else table[row + 1][column + 1]
                    if over and over[row][column] & 0x01000000:
                        value = over[row][column]
                    self.keys[usage] = bgr(value)
            case "mouse" if name == "CUSTOM2":
                self.cells = _spread(_table(param, 9, 7))
            case "mouse":
                colors = _numbers(param, 30)
                self.cells = [(*spot, bgr(colors[led])) for led, spot in _mouse_leds().items()]
            case "mousepad":
                colors = _numbers(param, 20 if name == "CUSTOM2" else 15)
                self.cells = [(*spot, bgr(c)) for spot, c in zip(_strip(len(colors)), colors, strict=True)]
            case "headset":
                colors = _numbers(param, 5)
                self.cells = [(0.13, 0.65, bgr(colors[0])), (0.87, 0.65, bgr(colors[1]))]
            case "keypad":
                self.cells = _spread(_table(param, 4, 5))
            case _:
                colors = _numbers(param, 5)
                self.cells = [((i + 0.5) / 5, 0.5, bgr(c)) for i, c in enumerate(colors)]

    @property
    def moving(self) -> bool:
        return self.name not in ("STATIC", "CUSTOM")

    def color(self, t: float, u: float) -> Color:
        match self.name:
            case "SPECTRUMCYCLING":
                return f.hue(t / 6)
            case "WAVE":
                return f.hue(u - t / 3)
            case "BLINKING":
                return self.colors[0] if int(t * 2) % 2 == 0 else BLACK
            case "BREATHING":
                turn = int(t / 3)
                color = self.colors[turn % len(self.colors)] if self.colors else f.hue(turn * 0.381)
                return f.mix(BLACK, color, 0.5 - 0.5 * math.cos(math.tau * t / 3))
        return self.colors[0]


class Session(Source):
    """Ein angemeldetes Spiel"""

    api = "Razer Chroma"

    def __init__(self, name: str = "", silence: float = SILENCE):
        super().__init__(name, silence)
        self.shown: dict[str, Effect] = {}
        self.leds: dict[int, Effect] = {}  # einzeln gefärbte LEDs der Maus
        self.stored: dict[str, Effect] = {}

    def show(self, effect: Effect) -> None:
        if effect.led is not None:
            self.leds[effect.led] = effect
        else:
            if effect.device == "mouse":
                self.leds.clear()
            self.shown[effect.device] = effect
        self.touch(changed=True)

    def keep(self, effect: Effect) -> str:
        while len(self.stored) >= MAX_EFFECTS:
            self.stored.pop(next(iter(self.stored)))
        name = str(uuid.uuid4())
        self.stored[name] = effect
        return name

    @property
    def moving(self) -> bool:
        return any(e.moving for e in (*self.shown.values(), *self.leds.values()))

    def frame(self, t: float) -> Frame:
        found = Frame()
        for name, effect in self.shown.items():
            kind = DEVICES[name]
            cells = effect.cells or [((i + 0.5) / 12, 0.5, effect.color(t, i / 12)) for i in range(12)]
            if kind == "keyboard":
                found.keys, found.cells = effect.keys, cells
            else:
                found.areas[kind] = cells
        if self.leds:
            places = _mouse_leds()
            found.areas["mouse"] = [c for c in found.areas.get("mouse", []) if self.shown["mouse"].cells] + [
                (*places[led], e.color(t, 0)) for led, e in self.leds.items()]
        return found


class Rest:
    """Beantwortet die Anfragen. ``answer`` bekommt Methode, Pfad und Inhalt und liefert Status und Antwort."""

    def __init__(self, games):
        self.games = games
        self.sessions: dict[int, Session] = {}
        self._numbers = itertools.count(1)

    def answer(self, method: str, path: str, body) -> tuple[int, object]:
        parts = [p for p in path.split("/") if p]
        if parts[:2] == ["razer", "chromasdk"]:
            if method == "GET":
                return 200, VERSION
            if method == "POST":
                return self._open(body)
            return 405, {"result": INVALID}
        if len(parts) < 2 or not parts[0].startswith("sid=") or parts[1] != "chromasdk":
            return 404, {"result": NOT_FOUND}
        number = parts[0][4:]
        session = self.sessions.get(int(number)) if number.isdigit() else None
        if session is None or session.gone:
            return 404, {"result": NOT_FOUND}
        session.touch()
        return self._session(session, int(number), method, parts[2] if len(parts) > 2 else "", body)

    def _open(self, body) -> tuple[int, object]:
        title = body.get("title") if isinstance(body, dict) else None
        self.sessions = {n: s for n, s in self.sessions.items() if not s.gone}
        if len(self.sessions) >= 50:
            return 503, {"result": INVALID}
        number = 50000 + next(self._numbers)
        self.sessions[number] = session = Session(str(title or "Spiel")[:80])
        self.games.add(session)
        return 200, {"sessionid": number, "uri": f"http://localhost:{self.games.ports['chroma']}/sid={number}/chromasdk"}

    def _session(self, session: Session, number: int, method: str, what: str, body) -> tuple[int, object]:
        if what == "" and method == "DELETE":
            session.close()
            self.sessions.pop(number, None)
            return 200, {"result": 0}
        if what == "heartbeat" and method == "PUT":
            session.tick = getattr(session, "tick", 0) + 1
            return 200, {"tick": session.tick}
        if what == "effect" and method in ("PUT", "DELETE") and isinstance(body, dict):
            names = body["ids"] if isinstance(body.get("ids"), list) else [body.get("id")]
            results = []
            for name in names[:MAX_EFFECTS]:
                effect = session.stored.get(name) if isinstance(name, str) else None
                if effect and method == "PUT":
                    session.show(effect)
                elif effect:
                    del session.stored[name]
                results.append({"id": name, "result": 0 if effect else NOT_FOUND})
            return 200, {"results": results} if "ids" in body else {"result": results[0]["result"]}
        if what not in DEVICES or method not in ("PUT", "POST") or not isinstance(body, dict):
            return 404, {"result": NOT_FOUND}
        several = isinstance(body.get("effects"), list)
        results = []
        for raw in body["effects"][:MAX_EFFECTS] if several else [body]:
            try:
                effect = Effect(what, raw)
            except (ValueError, TypeError, AttributeError, KeyError):
                results.append({"result": INVALID})
                continue
            if method == "PUT":
                session.show(effect)
                results.append({"result": 0})
            else:
                results.append({"id": session.keep(effect), "result": 0})
        return 200, {"results": results} if several else results[0]
