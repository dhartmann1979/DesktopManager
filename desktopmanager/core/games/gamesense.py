"""SteelSeries GameSense: Spiele melden Ereignisse mit Werten und binden daran Farben, alles als JSON über HTTP.

Quelle: github.com/SteelSeries/gamesense-sdk. Die Adresse lesen Spiele aus ``coreProps.json`` in ihrem Windows-Verzeichnis,
die Datei legt ``proton`` dort ab. Bildschirme, Vibration und GoLisp-Skripte fehlen.
"""

from __future__ import annotations

import json
import math
import re
import time

from .. import keys as hid
from . import frame as f
from .chroma import _strip
from .frame import BLACK, Color, Frame
from .source import Source

SILENCE = 15
NAME = re.compile(r"[A-Z0-9_-]{1,64}")
NUMBERS = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen",
           "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty", "twenty-one", "twenty-two", "twenty-three", "twenty-four")
KINDS = {"keyboard": "keyboard", "rgb-per-key-zones": "keyboard", "mouse": "mouse", "headset": "headset", "indicator": "other"}

SINGLE = {
    **{chr(97 + i): 0x04 + i for i in range(26)}, **{f"keyboard-{(i + 1) % 10}": 0x1E + i for i in range(10)},
    **{f"f{i + 1}": 0x3A + i for i in range(12)}, **{f"keypad-{(i + 1) % 10}": 0x59 + i for i in range(10)},
    **{f"m{i}": f.G_KEY + max(1, i) for i in range(6)}, "logo": f.LOGO,
    "return": 0x28, "escape": 0x29, "backspace": 0x2A, "tab": 0x2B, "spacebar": 0x2C, "caps": 0x39, "dash": 0x2D, "equal": 0x2E,
    "l-bracket": 0x2F, "r-bracket": 0x30, "backslash": 0x31, "pound": 0x32, "semicolon": 0x33, "quote": 0x34, "backquote": 0x35,
    "comma": 0x36, "period": 0x37, "slash": 0x38, "printscreen": 0x46, "scrolllock": 0x47, "pause": 0x48, "insert": 0x49, "home": 0x4A,
    "pageup": 0x4B, "delete": 0x4C, "end": 0x4D, "pagedown": 0x4E, "rightarrow": 0x4F, "leftarrow": 0x50, "downarrow": 0x51, "uparrow": 0x52,
    "keypad-num-lock": 0x53, "keypad-divide": 0x54, "keypad-times": 0x55, "keypad-minus": 0x56, "keypad-plus": 0x57, "keypad-enter": 0x58,
    "keypad-period": 0x63, "l-ctrl": 0xE0, "l-shift": 0xE1, "l-alt": 0xE2, "l-win": 0xE3, "r-ctrl": 0xE4, "r-shift": 0xE5, "r-alt": 0xE6,
    "r-win": 0xE7, "win-menu": 0x65,
}
_ROWS = {"q-row": (0x14, 0x1A, 0x08, 0x15, 0x17, 0x1C, 0x18, 0x0C, 0x12, 0x13), "a-row": (0x04, 0x16, 0x07, 0x09, 0x0A, 0x0B, 0x0D, 0x0E, 0x0F, 0x33),
         "z-row": (0x1D, 0x1B, 0x06, 0x19, 0x05, 0x11, 0x10, 0x36, 0x37, 0x38)}
GROUPS = {
    "function-keys": tuple(range(0x3A, 0x46)), "number-keys": tuple(range(0x1E, 0x28)), **_ROWS,
    "macro-keys": tuple(f.G_KEY + i for i in range(1, 6)), "all-macro-keys": tuple(f.G_KEY + i for i in range(1, 6)),
    "nav-cluster": (0x46, 0x47, 0x48, 0x49, 0x4A, 0x4B, 0x4C, 0x4D, 0x4E), "arrows": (0x4F, 0x50, 0x51, 0x52),
    "keypad": tuple(range(0x53, 0x64)), "keypad-nums": tuple(range(0x59, 0x62)),
}
GROUPS["all"] = tuple(sorted({*hid.KEYS, *range(0xE0, 0xE8), *GROUPS["macro-keys"], f.LOGO}))
GROUPS["main-keyboard"] = tuple(u for u in GROUPS["all"] if u < f.G_KEY and not 0x3A <= u <= 0x63 and u != 0x29)


def _color(raw) -> Color:
    return tuple(max(0, min(255, int(raw[part]))) for part in ("red", "green", "blue"))


def _pick(ranges, value: float, key: str):
    """Der Eintrag, in dessen Bereich der Wert fällt. Alles andere als eine Liste gilt immer."""
    if not isinstance(ranges, list):
        return ranges
    return next((r.get(key) for r in ranges if r["low"] <= value <= r["high"]), None)


def shade(raw, value: float) -> Color:
    if isinstance(raw, list):
        raw = _pick(raw, value, "color")
    elif value == 0 and isinstance(raw, dict) and "gradient" not in raw:
        return BLACK
    if raw is None:
        return BLACK
    if "gradient" in raw:
        return f.mix(_color(raw["gradient"]["zero"]), _color(raw["gradient"]["hundred"]), value / 100)
    return _color(raw)


class Game(Source):
    api = "SteelSeries GameSense"

    def __init__(self, name: str):
        super().__init__(name, SILENCE)
        self.handlers: dict[str, list[dict]] = {}
        self.values: dict[str, tuple[float, dict, float]] = {}  # Ereignis -> Wert, Beigaben, Zeit des Eintreffens

    @property
    def moving(self) -> bool:
        return any("rate" in h for event in self.values for h in self.handlers.get(event, []))

    def frame(self, t: float) -> Frame:
        found = Frame()
        with self.lock:
            now, values, handlers = time.monotonic(), dict(self.values), {e: list(h) for e, h in self.handlers.items()}
        owned = {}  # Tasten je Ereignis, für „partial-bitmap“
        for event, bound in handlers.items():
            owned[event] = {k for h in bound if event in values for k in _keys(h)}
        ordered = sorted(values, key=lambda e: not any(str(h.get("mode", "")).endswith("bitmap") for h in handlers.get(e, [])))
        for event in ordered:
            value, extra, at = values[event]
            for handler in handlers.get(event, []):
                try:
                    self._apply(found, handler, value, extra, now - at, owned)
                except (KeyError, TypeError, ValueError, IndexError, AttributeError):
                    continue
        return found

    def _apply(self, found: Frame, handler: dict, value: float, extra: dict, since: float, owned: dict) -> None:
        mode, device = handler.get("mode", "color"), handler["device-type"]
        if mode in ("bitmap", "partial-bitmap"):
            grid = extra["bitmap"]
            kept = {k for e in extra.get("excluded-events") or handler.get("excluded-events") or [] for k in owned.get(e, ())}
            for usage, (u, v) in f.spots().items():
                if usage not in kept:
                    r, g, b = grid[min(5, int(v * 6)) * 22 + min(21, int(u * 22))]
                    found.keys[usage] = int(r) & 255, int(g) & 255, int(b) & 255
            return
        color = _color(extra[handler["context-frame-key"]]) if mode == "context-color" else shade(handler["color"], value)
        if not _on(handler.get("rate"), value, since):
            color = BLACK
        if KINDS.get(device) == "keyboard":
            keys = _keys(handler)
            lit = math.ceil(len(keys) * value / 100) if mode == "percent" else int(value) if mode == "count" else len(keys)
            for i, usage in enumerate(keys):
                found.keys[usage] = color if i < lit else BLACK
            return
        kind = KINDS.get(device)
        zone = str(handler.get("zone", "one"))
        if kind == "mouse":
            spots = {"wheel": f.WHEEL, "logo": f.BADGE}
            _put(found, kind, spots.get(zone, (0.5, 0.5)), color)
        elif kind:
            _put(found, kind, (0.5, 0.5), color)
        elif match := re.fullmatch(r"rgb-(\d+)-zone|rgb-zoned-device", device):
            count = int(match[1] or 1)
            place = NUMBERS.index(zone) if zone in NUMBERS else 0
            _put(found, "mouse", [f.WHEEL, f.BADGE, (0.0, 0.5), (1.0, 0.5)][place % 4], color)
            _put(found, "headset", ((0.13, 0.65), (0.87, 0.65))[place % 2] if count > 1 else (0.5, 0.65), color)
            _put(found, "mousemat", _strip(max(count, place + 1))[place], color)
            _put(found, "other", (0.5, 0.5), color)


def _put(found: Frame, kind: str, spot: tuple[float, float], color: Color) -> None:
    cells = found.areas.setdefault(kind, [])
    cells[:] = [c for c in cells if c[:2] != spot]
    cells.append((*spot, color))


def _keys(handler: dict) -> tuple[int, ...]:
    if isinstance(handler.get("custom-zone-keys"), list):
        return tuple(k for k in handler["custom-zone-keys"] if isinstance(k, int))
    if KINDS.get(handler.get("device-type")) != "keyboard":
        return ()
    zone = str(handler.get("zone", "all"))
    return GROUPS.get(zone) or ((SINGLE[zone],) if zone in SINGLE else ())


def _on(rate, value: float, since: float) -> bool:
    """Blinken: gleich lang an und aus, auf Wunsch nur ein paar Mal"""
    if not isinstance(rate, dict):
        return True
    beat = _pick(rate.get("frequency", 0), value, "frequency") or 0
    limit = _pick(rate.get("repeat_limit", 0), value, "repeat_limit") or 0
    if beat <= 0:
        return True
    gone = since * beat
    return False if limit and gone >= limit else gone % 1 < 0.5


class Engine:
    """Beantwortet die Anfragen der Spiele"""

    def __init__(self, games):
        self.games = games
        self.known: dict[str, Game] = {}

    def answer(self, method: str, path: str, body) -> tuple[int, object]:
        what = path.strip("/")
        if method != "POST" or not isinstance(body, dict):
            return 404, {"error": "Unbekannte Anfrage"}
        if what == "multiple_game_events":
            for entry in body.get("events", [])[:200] if isinstance(body.get("events"), list) else []:
                self.answer("POST", "game_event", {"game": body.get("game"), **entry} if isinstance(entry, dict) else None)
            return 200, {"multiple_game_events": body.get("events")}
        name, event = body.get("game"), body.get("event")
        if not isinstance(name, str) or not NAME.fullmatch(name):
            return 400, {"error": "Game string not specified"}
        if what in ("remove_game", "stop_game"):
            if game := self.known.get(name):
                game.values.clear()
                if what == "remove_game":
                    game.close()
                    del self.known[name]
                game.touch(changed=True)
            return 200, {what: {"game": name}}
        game = self._game(name)
        game.touch()
        if what == "game_metadata":
            game.name = str(body.get("game_display_name") or game.name)[:80]
            wait = body.get("deinitialize_timer_length_ms")
            if isinstance(wait, (int, float)) and 1000 <= wait <= 60000:
                game.silence = wait / 1000
            return 200, {what: body}
        if what == "game_heartbeat":
            return 200, {what: {"game": name}}
        if not isinstance(event, str) or not NAME.fullmatch(event):
            return 400, {"error": "Game or event string not specified"}
        return self._event(game, what, event, body)

    def _event(self, game: Game, what: str, event: str, body: dict) -> tuple[int, object]:
        match what:
            case "register_game_event":
                with game.lock:
                    game.handlers.setdefault(event, [])
            case "bind_game_event":
                handlers = [_handler(h) for h in body["handlers"][:200]] if isinstance(body.get("handlers"), list) else []
                if not (handlers := [h for h in handlers if h]):
                    return 400, {"error": "One or more handlers must be specified for binding"}
                with game.lock:
                    game.handlers[event] = handlers
            case "remove_game_event":
                with game.lock:
                    game.handlers.pop(event, None)
                    game.values.pop(event, None)
            case "game_event":
                data = body.get("data")
                if isinstance(data, str):
                    try:
                        data = json.loads(data)
                    except ValueError:
                        data = None
                if not isinstance(data, dict):
                    return 400, {"error": "GameEvent data member is empty"}
                value, extra = data.get("value", 1), data.get("frame")
                value = float(value) if isinstance(value, (int, float)) and math.isfinite(value) else 1.0
                with game.lock:
                    if len(game.values) < 500 or event in game.values:
                        game.values[event] = value, extra if isinstance(extra, dict) else {}, time.monotonic()
                game.touch(changed=True)
            case _:
                return 404, {"error": "Unbekannte Anfrage"}
        return 200, {what: body}

    def _game(self, name: str) -> Game:
        game = self.known.get(name)
        if game is None or game.gone:  # die Bindungen bleiben, auch wenn das Spiel eine Weile still war
            fresh = Game(game.name if game else name.replace("_", " ").title())
            if game:
                fresh.handlers, fresh.silence = game.handlers, game.silence
            elif len(self.known) >= 100:
                self.known.pop(next(iter(self.known)))
            self.known[name] = game = fresh
            self.games.add(game)
        return game


def _handler(raw) -> dict | None:
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            return None
    return raw if isinstance(raw, dict) and isinstance(raw.get("device-type"), str) else None
