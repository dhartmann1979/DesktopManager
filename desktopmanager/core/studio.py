"""Lichtstudio: Effekt-Ebenen über alle Geräte hinweg, berechnet für jede einzelne LED.

Alle Geräte liegen auf einer gemeinsamen Fläche, gemessen in Tastenbreiten. Eine Szene ist ein Stapel von Ebenen.
Jede Ebene liefert für einen Ort und einen Zeitpunkt eine Farbe mit Deckkraft, die oberste zuletzt.
"""

from __future__ import annotations

import copy
import logging
import math
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

from . import listen, strokes
from . import load as measure
from .effects import LETTERS, MAKERS, VOLUME_SHOWN, mix, noise, read_picture, smooth
from .keys import LOGO_ZONE, boards
from .lighting import EXTRA, rgb

log = logging.getLogger(__name__)

Led = tuple[int, float, float]
Color = tuple[float, float, float]
RAINBOW = ["#ff0000", "#ffd000", "#20ff00", "#00ffd0", "#0060ff", "#a000ff", "#ff0080"]
# Effekt -> (Name, Symbol, Regler, Farben ab Werk). Die Oberfläche baut daraus ihre Auswahl.
EFFECTS = {
    "static": ("Eine Farbe", "drop", (), ["#5ac8fa"]),
    "paint": ("Malen", "pen", (), ["#ff453a"]),
    "gradient": ("Verlauf", "sliders", ("size", "angle"), ["#5ac8fa", "#bf5af2"]),
    "wave": ("Welle", "wave", ("speed", "size", "angle"), RAINBOW),
    "wheel": ("Farbrad", "wheel", ("speed",), RAINBOW),
    "cycle": ("Farbkreis", "cycle", ("speed",), RAINBOW),
    "breathe": ("Atmen", "moon", ("speed",), ["#5ac8fa"]),
    "ripple": ("Ringe", "ripple", ("speed", "size"), ["#5ac8fa", "#bf5af2"]),
    "starlight": ("Sterne", "star", ("speed", "density"), ["#ffffff", "#5ac8fa"]),
    "rain": ("Regen", "rain", ("speed", "density"), ["#30d158", "#5ac8fa"]),
    "fire": ("Feuer", "flame", ("speed", "size"), ["#ff1a00", "#ff7a00", "#ffd60a"]),
    "fireworks": ("Feuerwerk", "fireworks", ("speed", "size", "density"), ["#ff3355", "#ffd60a", "#30d1ff", "#7dff5a", "#d06bff"]),
    "meteor": ("Meteore", "meteor", ("speed", "size", "density", "angle"), ["#ffffff", "#ffb300"]),
    "snow": ("Schnee", "snow", ("speed", "density"), ["#ffffff", "#cfe8ff"]),
    "bubbles": ("Blasen", "bubbles", ("speed", "size", "density"), ["#5ac8fa", "#bf5af2"]),
    "lightning": ("Blitze", "bolt", ("speed", "density"), ["#cfe4ff"]),
    "warp": ("Warpsprung", "target", ("speed", "density"), ["#ffffff", "#8fc7ff"]),
    "plasma": ("Plasma", "drop", ("speed", "size"), ["#ff0080", "#7a00ff", "#00c8ff", "#00ff9d"]),
    "spiral": ("Spirale", "spiral", ("speed", "size"), RAINBOW),
    "radar": ("Radar", "radar", ("speed", "size"), ["#1fff6a", "#eaffd0"]),
    "scanner": ("Scanner", "scanner", ("speed", "size", "angle"), ["#ff1a1a"]),
    "snake": ("Schlange", "snake", ("speed", "size"), ["#c8ff3a", "#1f7a1a", "#ff3b30"]),
    "levels": ("Pegel", "levels", ("speed", "size"), ["#30d158", "#ffd60a", "#ff453a"]),
    "heartbeat": ("Herzschlag", "heart", ("speed",), ["#ff1744"]),
    "police": ("Blaulicht", "bell", ("speed",), ["#0040ff", "#0040ff"]),
    "stripes": ("Streifen", "stripes", ("speed", "size", "angle"), ["#ffffff", "#e4002b"]),
    "text": ("Laufschrift", "text", ("speed", "text"), ["#ffffff"]),
    "picture": ("Bild", "display", ("speed", "size", "picture"), ["#ffffff"]),
    "shield": ("Sternenschild", "shield", ("size",), ["#e0001a", "#ffffff", "#0033d6"]),
    "touch": ("Tastendruck", "key", ("speed", "size"), ["#ffffff"]),
    "splash": ("Tippwelle", "ripple", ("speed", "size"), ["#5ac8fa", "#bf5af2", "#ff375f"]),
    "spectrum": ("Musikpegel", "levels", ("size",), ["#30d158", "#ffd60a", "#ff453a"]),
    "pulse": ("Musikpuls", "sound", ("size",), ["#ff2d55", "#bf5af2", "#0a84ff", "#64d2ff"]),
    "aurora": ("Nordlicht", "wave", ("speed", "size"), ["#00ffa3", "#19c7ff", "#7a3cff"]),
    "orbit": ("Umlauf", "cycle", ("speed", "size"), ["#00e5ff", "#ff2d9b"]),
    "chase": ("Perlenkette", "scanner", ("speed", "size", "density"), ["#5ac8fa", "#ffffff"]),
    "kaleido": ("Kaleidoskop", "wheel", ("speed", "size"), ["#ff0080", "#7a00ff", "#00c8ff", "#ffd000"]),
    "blobs": ("Lavalampe", "drop", ("speed", "size", "density"), ["#7a0030", "#ff2d00", "#ffb300"]),
    "clouds": ("Nebel", "snow", ("speed", "size"), ["#0b1a3a", "#3f6fd8", "#c7e0ff"]),
    "wipe": ("Farbwechsel", "stripes", ("speed", "size", "angle"), ["#ff375f", "#ffd60a", "#30d158", "#0a84ff"]),
    "surf": ("Brandung", "wave", ("speed", "size", "angle"), ["#c9a66b", "#0a6fa8", "#e8fbff"]),
    "candle": ("Kerzenlicht", "flame", ("speed", "size"), ["#3a0c00", "#ff6a00", "#ffd27a"]),
    "dancefloor": ("Tanzfläche", "grid", ("speed", "size", "density"), ["#ff2d9b", "#00e5ff", "#ffe600", "#7dff00", "#a14bff"]),
    "circuit": ("Leiterbahnen", "chip", ("speed", "size", "density"), ["#00ffb0", "#00a8ff"]),
    "glitch": ("Störung", "bolt", ("speed", "size", "density"), ["#ff0050", "#00f0ff", "#ffffff"]),
    "cores": ("CPU und Speicher", "levels", (), ["#30d158", "#ffd60a", "#ff453a", "#0a84ff"]),
    "volume": ("Lautstärke", "sound", (), ["#30d158", "#ffd60a", "#ff453a"]),
    "battery": ("Akkustand", "gauge", (), ["#ff453a", "#ffd60a", "#30d158"]),
}
GROUPS = {
    "Grundlagen": ("static", "paint", "gradient", "text", "picture", "shield", "battery"),
    "Bewegung": ("wave", "wheel", "cycle", "breathe", "ripple", "spiral", "plasma", "stripes", "scanner", "snake",
                 "orbit", "chase", "wipe", "kaleido"),
    "Natur": ("starlight", "aurora", "clouds", "rain", "snow", "surf", "fire", "candle", "bubbles", "blobs", "meteor", "lightning"),
    "Reagiert": ("touch", "splash", "spectrum", "pulse"),
    "Rechner": ("cores", "volume"),
    "Besonderes": ("fireworks", "warp", "radar", "circuit", "dancefloor", "glitch", "levels", "heartbeat", "police"),
}
TYPED, HEARD, MEASURED = ("touch", "splash"), ("spectrum", "pulse"), ("cores", "volume")
BLENDS = {"normal": "Normal", "add": "Aufhellen", "multiply": "Abdunkeln"}
LAYER = {"on": True, "speed": 40, "size": 50, "density": 40, "angle": 0, "opacity": 100, "blend": "normal",
         "targets": None, "keys": {}, "source": "", "text": "", "picture": None}
GAP, LABEL = 1.8, 2.4  # Abstand zwischen Geräten, die noch niemand angeordnet hat, und Platz für ihre Namen


def layer(effect: str, **values) -> dict:
    return {**copy.deepcopy(LAYER), "effect": effect, "colors": list(EFFECTS[effect][3]), **values}


def scenes() -> list[dict]:
    """Fertige Szenen zum Loslegen"""
    return [
        {"name": "Polarlicht", "layers": [
            layer("wave", colors=["#00ffa3", "#0a84ff", "#7a3cff"], speed=25, size=80, angle=20),
            layer("starlight", colors=["#ffffff"], speed=30, density=12, opacity=70, blend="add")]},
        {"name": "Regenbogen", "layers": [layer("wave", speed=45, size=70)]},
        {"name": "Glut", "layers": [layer("static", colors=["#2a0500"]), layer("fire", speed=55)]},
        {"name": "Tiefsee", "layers": [
            layer("gradient", colors=["#001b4d", "#003a66"], angle=90), layer("ripple", speed=30, size=40),
            layer("starlight", colors=["#5ac8fa"], speed=20, density=15, blend="add")]},
        {"name": "Datenregen", "layers": [layer("static", colors=["#001a08"]), layer("rain", colors=["#30ff6a"], speed=50)]},
    ]


CM = 1 / 1.905  # Tastenbreiten je Zentimeter, eine Taste misst 19,05 mm
DESK = {"width": 160, "depth": 80, "snap": 2}  # Schreibtisch und Raster in Zentimetern, 0: ohne Raster
DESK_ROOM = {"width": (60, 300), "depth": (40, 150), "snap": (0, 10)}


def _number(value, low: float, high: float, fallback: float) -> float:
    return max(low, min(high, value)) if isinstance(value, (int, float)) and math.isfinite(value) else fallback


def _is_color(value) -> bool:
    return isinstance(value, str) and re.fullmatch(r"#(..)?[0-9a-fA-F]{6}", value) is not None


def _clean_layer(raw) -> dict | None:
    if not isinstance(raw, dict) or raw.get("effect") not in EFFECTS:
        return None
    found = {**copy.deepcopy(LAYER), **{k: v for k, v in raw.items() if k in LAYER}, "effect": raw["effect"]}
    colors = raw.get("colors")
    found["colors"] = [c for c in colors if _is_color(c)][:8] if isinstance(colors, list) else []
    found["colors"] = found["colors"] or list(EFFECTS[found["effect"]][3])
    for key, high in (("speed", 100), ("size", 100), ("density", 100), ("opacity", 100), ("angle", 360)):
        found[key] = _number(found[key], 0, high, LAYER[key])
    found["on"], found["source"] = bool(found["on"]), str(found["source"] or "")
    found["text"] = found["text"][:80] if isinstance(found["text"], str) else ""
    found["picture"] = read_picture(found["picture"])
    found["blend"] = found["blend"] if found["blend"] in BLENDS else "normal"
    if not isinstance(found["targets"], dict) or not all(v is None or isinstance(v, list) for v in found["targets"].values()):
        found["targets"] = None
    keys = found["keys"] if isinstance(found["keys"], dict) else {}
    found["keys"] = {device: {str(led): color for led, color in leds.items() if str(led).isdigit() and _is_color(color)}
                     for device, leds in keys.items() if isinstance(leds, dict)}
    return found


def clean(raw) -> dict:
    """Macht aus gespeicherten Einstellungen welche, mit denen sich rechnen lässt, auch wenn etwas fehlt oder beschädigt ist."""
    raw, usual = raw if isinstance(raw, dict) else {}, defaults()
    found = {**usual, **{k: v for k, v in raw.items() if k in usual}}
    listed = found["scenes"] if isinstance(found["scenes"], list) else []
    found["scenes"] = [
        {"name": str(s.get("name") or "Szene"), "layers": [layer for raw_layer in s["layers"] if (layer := _clean_layer(raw_layer))]}
        for s in listed if isinstance(s, dict) and isinstance(s.get("layers"), list)] or usual["scenes"][:1]
    found["on"] = bool(found["on"])
    found["fps"] = int(_number(found["fps"], 5, 30, usual["fps"]))
    found["current"] = int(_number(found["current"], 0, len(found["scenes"]) - 1, 0))
    found["skip"] = [d for d in found["skip"] if isinstance(d, str)] if isinstance(found["skip"], list) else []
    places = found["places"] if isinstance(found["places"], dict) else {}
    found["places"] = {d: [float(v) for v in at] for d, at in places.items()
                       if isinstance(at, (list, tuple)) and len(at) == 2 and all(isinstance(v, (int, float)) and math.isfinite(v) for v in at)}
    turns = found["turns"] if isinstance(found["turns"], dict) else {}
    found["turns"] = {d: turn for d, raw_turn in turns.items() if (turn := round(_number(raw_turn, -3600, 3600, 0)) % 360)}
    levels = found["levels"] if isinstance(found["levels"], dict) else {}
    found["levels"] = {d: level for d, raw_level in levels.items() if (level := round(_number(raw_level, 0, 100, 100))) < 100}
    vivid = found["vivid"] if isinstance(found["vivid"], dict) else {}
    found["vivid"] = {d: round(value) for d, value in vivid.items() if isinstance(value, (int, float)) and 0 <= value <= 100}
    desk = found["desk"] if isinstance(found["desk"], dict) else {}
    found["desk"] = {key: _number(desk.get(key), low, high, DESK[key]) for key, (low, high) in DESK_ROOM.items()}
    return found


def defaults() -> dict:
    return {"on": False, "fps": 20, "current": 0, "scenes": scenes(), "places": {}, "turns": {}, "desk": dict(DESK), "skip": [], "levels": {}, "vivid": {}}


# ---- Orte der LEDs ----


def key_leds(board: str, zones: set[int] | None = None) -> list[Led]:
    """Tasten einer gezeichneten Tastatur mit ihrer Mitte. ``zones``: nur diese."""
    plan = boards()[board]
    head = plan["head"]
    found = [(k["zone"], k["x"] + k["w"] / 2, head + k["y"] + k["h"] / 2) for k in plan["keys"] + plan["lamps"]]
    if head:
        found.append((LOGO_ZONE, 0.5, 0.4))
    return [led for led in found if zones is None or led[0] in zones or led[0] == LOGO_ZONE]


def matrix_leds(rows: int, columns: int) -> list[Led]:
    """LEDs ohne bekannte Lage als Raster, eine einzelne Reihe als Streifen"""
    return [(EXTRA + row * columns + column, column + 0.5, row + 0.5) for row in range(rows) for column in range(columns)]


def public(leds: list[Led], kind: str, fps: int = 20) -> dict:
    """So steht es in ``caps["leds"]``. ``size`` ist der Platz, den die Zeichnung braucht."""
    return {"kind": kind, "fps": fps, "size": list(extent(leds)), "list": [[led, round(x, 3), round(y, 3)] for led, x, y in leds]}


SIZES = {"mouse": (6.2, 9.2), "mousemat": (17.0, 11.0), "headset": (7.0, 7.0)}


def settle(leds: dict, kind: str, form: str) -> dict:
    found = _settle(leds, kind, form)
    return {**found, "vivid": leds["vivid"]} if "vivid" in leds else found


@lru_cache(maxsize=128)
def curve(vivid: int) -> bytes:
    """Farbkraft 0 bis 100 als Kennlinie. Manche Geräte geben jeden Wert linear an ihre LEDs. Schwache Anteile leuchten dann zu hell und
    die Farbe wirkt blass. 60 entspricht dem üblichen Gamma 2,2. Schwarz und volle Werte bleiben gleich."""
    return bytes(round(255 * (value / 255) ** (1 + vivid / 50)) for value in range(256))


def _settle(leds: dict, kind: str, form: str) -> dict:
    """Bringt Angaben anderer Geräteklassen auf die Zeichnung: ``size`` und Orte, die zu ihr passen."""
    if "size" in leds:
        return leds
    found = [tuple(led) for led in leds["list"]]
    if leds["kind"] == "keys":
        known = {led: (x, y) for led, x, y in key_leds(form)}
        return public([(led, *known.get(led, (x, y))) for led, x, y in found], "keys", leds["fps"])
    if kind == "mouse" and all(0 <= x <= 1 and 0 <= y <= 4.4 for _, x, y in found):
        width, height = SIZES["mouse"]
        placed = [(led, 0.5 + x * (width - 1), 0.8 + y * (height - 1.6) / 4) for led, x, y in found]
        return {**public(placed, "mouse", leds["fps"]), "size": [width, height]}
    left, top = min(x for _, x, _ in found), min(y for _, _, y in found)
    return public([(led, x - left + 0.5, y - top + 0.5) for led, x, y in found], "matrix", leds["fps"])


MOUSE_SPOTS = {"wheel": (3.1, 1.9), "logo": (3.1, 6.7), "thumb": (0.9, 4.4)}


def _mouse_plan(plan: list[str]) -> list[tuple[float, float]]:
    """Orte nach einer Liste wie ``["wheel", "logo", "strip:11"]``. Streifen laufen außen herum, vorn bleibt eine Lücke."""
    spots = []
    for part in plan:
        name, _, count = part.partition(":")
        if name in MOUSE_SPOTS:
            spots.append(MOUSE_SPOTS[name])
            continue
        count = int(count or 1)
        for i in range(count):
            place = (i + 0.5) / count
            turn = {"strip": 0.42 - 0.84 * place, "left": 0.42 - 0.38 * place, "right": 0.38 * place - 0.42}[name]  # 0 hinten, 0,5 vorn
            spots.append((3.1 - 2.6 * math.sin(math.tau * turn), 4.6 + 4.1 * math.cos(math.tau * turn)))
    return spots


def around(device: str, leds: list[int], fps: int = 20, plan: list[str] | None = None) -> dict:
    """LEDs auf der Zeichnung verteilt. Wo sie im Gerät wirklich sitzen, verrät es nicht, deshalb nur ungefähr.
    ``plan``: welche LED zu welchem Teil der Maus gehört, falls bekannt"""
    count = len(leds)
    if device not in SIZES:
        return public([(led, i + 0.5, 0.5) for i, led in enumerate(leds)], "matrix", fps)
    width, height = SIZES[device]
    if device == "mouse":
        few = {1: [(3.1, 6.2)], 2: [(3.1, 2.4), (3.1, 6.2)]}
        spots = _mouse_plan(plan) if plan else few.get(count) or [(3.1 - 2.6 * math.sin(math.tau * (i + 0.5) / count), 4.6 + 4.1 * math.cos(math.tau * (i + 0.5) / count))
                                   for i in range(count)]
    elif device == "headset":
        spots = [(0.9 if i % 2 == 0 else 6.1, 4.2 + (i // 2) * 0.9) for i in range(count)]
    else:  # Streifen links, unten und rechts um die Matte
        left, bottom = height - 1, width - 1
        way = [(i + 0.5) / count * (2 * left + bottom) for i in range(count)]
        spots = [(0.5, 0.5 + w) if w < left else (0.5 + w - left, height - 0.5) if w < left + bottom
                 else (width - 0.5, height - 0.5 - (w - left - bottom)) for w in way]
    found = public([(led, x, y) for led, (x, y) in zip(leds, spots, strict=True)], device, fps)
    return {**found, "size": [width, height]}


# ---- Rechnen ----


@dataclass(frozen=True)
class Spot:
    """Eine LED auf der gemeinsamen Fläche. ``u`` und ``v`` laufen von 0 bis 1 über alle Geräte."""

    device: str
    led: int
    x: float
    y: float
    u: float
    v: float


class Painter:
    """Eine Ebene, fertig vorbereitet für viele Bilder"""

    def __init__(self, config: dict, spots: list[Spot], batteries: dict[str, int],
                 boards: frozenset[str] = frozenset(), taps: Callable[[float], list] = strokes.typing,
                 sound: Callable[[float], listen.Sound] = listen.dancing, load: Callable[[float], measure.Load] = measure.imagined):
        config = {**LAYER, **config}
        self.effect = config["effect"] if config["effect"] in EFFECTS else "static"
        colors = [c for c in config.get("colors") or [] if isinstance(c, str)] or EFFECTS[self.effect][3]
        self.stops: list[Color] = [tuple(float(v) for v in rgb(c)) for c in colors]
        self.opacity = max(0, min(100, config["opacity"])) / 100
        self.blend = config["blend"]
        speed = max(1, min(100, config["speed"])) / 100
        self.speed = 0.04 + speed * speed * 1.6  # Umläufe je Sekunde
        self.size = 0.15 + max(1, min(100, config["size"])) / 100 * 1.6
        self.density = max(1, min(100, config["density"])) / 100
        angle = math.radians(config["angle"])
        self.dx, self.dy = math.cos(angle), math.sin(angle)
        self.keys = {device: {int(led): tuple(float(v) for v in rgb(color)) for led, color in keys.items()}
                     for device, keys in config["keys"].items()}
        targets = config["targets"]
        chosen = None if targets is None else {d: None if leds is None else set(leds) for d, leds in targets.items()}
        self.spots = [
            i for i, s in enumerate(spots)
            if chosen is None or (s.device in chosen and (chosen[s.device] is None or s.led in chosen[s.device]))]
        self.inside = inside = [spots[i] for i in self.spots]
        self.boards, self.taps, self.sound, self.load = boards, taps, sound, load  # Geräte mit Buchstabentasten, Tastendrücke, Musik, Auslastung
        self.text, self.picture = config["text"], config["picture"]
        self.cx = sum(s.x for s in inside) / len(inside) if inside else 0
        self.cy = sum(s.y for s in inside) / len(inside) if inside else 0
        self.span = max((math.hypot(s.x - self.cx, s.y - self.cy) for s in inside), default=1) or 1
        left, top = min((s.x for s in inside), default=0), min((s.y for s in inside), default=0)
        self.box = left, top, max((s.x for s in inside), default=1) - left, max((s.y for s in inside), default=1) - top
        self.at = MAKERS[self.effect](self) if self.effect in MAKERS else lambda t: lambda spot: self.color(spot, t)
        self.levels: dict[str, tuple[int, float, float]] = {}  # Akkustand, linker Rand und Breite je Gerät
        if self.effect == "battery":
            for device in {s.device for s in inside}:
                across = [s.x for s in inside if config["source"] or s.device == device]
                if (level := batteries.get(config["source"] or device)) is not None:
                    self.levels[device] = level, min(across), max(across) - min(across) or 1

    @property
    def moving(self) -> bool:
        if self.effect in TYPED:  # steht still, bis jemand tippt
            return self.taps is strokes.typing or any(age < self.at.life for _, age, _ in self.taps(time.monotonic()))
        if self.effect in MEASURED and self.load is not measure.imagined:  # ändert sich nur zweimal je Sekunde
            return self.effect == "volume" and self.load(time.monotonic()).turned < VOLUME_SHOWN
        if self.effect == "picture":
            return bool(self.picture) and len(self.picture["frames"]) > 1
        if self.effect == "shield":
            return False
        return self.effect in MAKERS or self.effect in ("wave", "wheel", "cycle", "breathe", "ripple", "starlight", "rain", "fire")

    def color(self, spot: Spot, t: float) -> tuple[Color, float]:
        """Farbe und Deckkraft an einem Ort"""
        stops, beat = self.stops, t * self.speed
        match self.effect:
            case "paint":
                color = self.keys.get(spot.device, {}).get(spot.led)
                return (color, 1.0) if color else (stops[0], 0.0)
            case "gradient":
                along = ((spot.u - 0.5) * self.dx + (spot.v - 0.5) * self.dy) / self.size * 1.75 + 0.5
                return mix(stops, along), 1.0
            case "wave":
                along = (spot.x * self.dx + spot.y * self.dy) / (22 * self.size)
                return mix(stops, along - beat * 0.5, closed=True), 1.0
            case "wheel":
                turn = math.atan2((spot.y - self.cy) * 1.6, spot.x - self.cx) / math.tau
                return mix(stops, turn - beat * 0.5, closed=True), 1.0
            case "cycle":
                return mix(stops, beat * 0.25, closed=True), 1.0
            case "breathe":
                part = beat * 0.6
                color = stops[int(part) % len(stops)]
                return color, 0.5 - 0.5 * math.cos(math.tau * part)
            case "ripple":
                reach = self.span + 3
                gone = beat * 0.5
                turn = int(gone)
                away = abs(math.hypot(spot.x - self.cx, spot.y - self.cy) - (gone - turn) * reach)
                return stops[turn % len(stops)], max(0.0, 1 - away / (1 + 2.5 * self.size))
            case "starlight":
                seed = noise(spot.led, len(spot.device), int(spot.x * 8))
                life = beat * 0.8 + seed * 7
                turn = int(life)
                if noise(spot.led, turn, int(spot.x * 8)) > self.density:
                    return stops[0], 0.0
                return stops[int(noise(turn, spot.led, 7) * len(stops)) % len(stops)], math.sin(math.pi * (life - turn)) ** 2
            case "rain":
                column = int(spot.x)
                seed = noise(column, 11)
                fall = beat * (0.7 + seed * 0.6) + seed * 9
                turn = int(fall)
                if noise(column, turn, 3) > 0.25 + self.density * 0.75:
                    return stops[0], 0.0
                behind = (fall - turn) * 11 - spot.y
                return stops[int(noise(column, turn, 5) * len(stops)) % len(stops)], max(0.0, 1 - behind / 4) if behind >= 0 else 0.0
            case "fire":
                rise = t * (1.5 + self.speed * 4)
                row, part = divmod(spot.y * 0.7 + rise, 1)
                column, side = divmod(spot.x * 0.6, 1)
                row, column = int(row), int(column)
                low = smooth(noise(column, row), noise(column + 1, row), side)
                high = smooth(noise(column, row + 1), noise(column + 1, row + 1), side)
                heat = smooth(low, high, part) * 0.75 + spot.v * 0.65 * min(1.4, 0.4 + self.size) - 0.12
                return mix(stops, heat), max(0.0, min(1.0, heat * 1.8))
            case "battery":
                if spot.device not in self.levels:
                    return stops[0], 0.0
                level, left, width = self.levels[spot.device]
                return mix(stops, level / 100), 1.0 if (spot.x - left) / width * 100 <= max(1, level) else 0.06
        return stops[0], 1.0


class Scene:
    """Eine Szene auf einer bestimmten Anordnung von Geräten"""

    def __init__(self, layers: list[dict], devices: dict[str, list[Led]], places: dict[str, list[float]], batteries: dict[str, int],
                 sizes: dict[str, list[float]] | None = None, taps: Callable[[float], list] = strokes.typing,
                 sound: Callable[[float], listen.Sound] = listen.dancing, turns: dict[str, float] | None = None,
                 desk: dict[str, float] | None = None, load: Callable[[float], measure.Load] = measure.imagined):
        self.places = arrange(devices, places, sizes, desk)
        raw = [(device, led, x + self.places[device][0], y + self.places[device][1])
               for device, leds in devices.items()
               for led, x, y in turned(leds, (sizes or {}).get(device) or extent(leds), (turns or {}).get(device, 0))]
        left, top = min((r[2] for r in raw), default=0), min((r[3] for r in raw), default=0)
        width, height = max((r[2] for r in raw), default=1) - left or 1, max((r[3] for r in raw), default=1) - top or 1
        self.spots = [Spot(d, led, x, y, (x - left) / width, (y - top) / height) for d, led, x, y in raw]
        self.order = {device: [led[0] for led in leds] for device, leds in devices.items()}
        boards = frozenset(device for device, leds in self.order.items() if LETTERS <= set(leds))
        self.painters = [Painter(config, self.spots, batteries, boards, taps, sound, load) for config in layers if config.get("on", True)]

    @property
    def moving(self) -> bool:
        return any(p.moving for p in self.painters)

    @property
    def typed(self) -> bool:
        """Braucht die Szene Tastendrücke?"""
        return any(p.effect in TYPED for p in self.painters)

    @property
    def heard(self) -> bool:
        """Braucht die Szene Musik?"""
        return any(p.effect in HEARD for p in self.painters)

    @property
    def measured(self) -> bool:
        """Braucht die Szene Auslastung oder Lautstärke?"""
        return any(p.effect in MEASURED for p in self.painters)

    def frame(self, t: float) -> dict[str, dict[int, tuple[int, int, int]]]:
        spots = self.spots
        colors: list[Color] = [(0.0, 0.0, 0.0)] * len(spots)
        for painter in self.painters:
            opacity, blend, shade = painter.opacity, painter.blend, painter.at(t)
            for i in painter.spots:
                color, alpha = shade(spots[i])
                alpha *= opacity
                if alpha <= 0:
                    continue
                r, g, b = colors[i]
                if blend == "add":
                    colors[i] = r + color[0] * alpha, g + color[1] * alpha, b + color[2] * alpha
                elif blend == "multiply":
                    colors[i] = (r * (1 - alpha + alpha * color[0] / 255), g * (1 - alpha + alpha * color[1] / 255),
                                 b * (1 - alpha + alpha * color[2] / 255))
                else:
                    colors[i] = r + (color[0] - r) * alpha, g + (color[1] - g) * alpha, b + (color[2] - b) * alpha
        found: dict[str, dict[int, tuple[int, int, int]]] = {device: {} for device in self.order}
        for spot, (r, g, b) in zip(spots, colors, strict=True):
            found[spot.device][spot.led] = min(255, round(r)), min(255, round(g)), min(255, round(b))
        return found


def extent(leds: list[Led]) -> tuple[float, float]:
    return max((x for _, x, _ in leds), default=0) + 0.5, max((y for _, _, y in leds), default=0) + 0.5


def turned(leds: list[Led], size: tuple[float, float] | list[float], turn: float) -> list[Led]:
    """Die LEDs eines Geräts, das um ``turn`` Grad im Uhrzeigersinn um seine Mitte gedreht liegt"""
    if not turn:
        return leds
    sin, cos, across, down = math.sin(math.radians(turn)), math.cos(math.radians(turn)), size[0] / 2, size[1] / 2
    return [(led, across + (x - across) * cos - (y - down) * sin, down + (x - across) * sin + (y - down) * cos) for led, x, y in leds]


def arrange(devices: dict[str, list[Led]], places: dict[str, list[float]], sizes: dict[str, list[float]] | None = None,
            desk: dict[str, float] | None = None) -> dict[str, tuple[float, float]]:
    """Linke obere Ecke je Gerät. Ohne eigene Anordnung stehen sie in Reihen, die großen oben, und mitten auf dem Schreibtisch,
    wenn es einen gibt. Später Dazugekommene landen rechts neben den schon angeordneten."""
    space = {d: (sizes or {}).get(d) or extent(leds) for d, leds in devices.items()}
    found = {d: (float(places[d][0]), float(places[d][1])) for d in devices if d in places}
    new = sorted((d for d in devices if d not in found), key=lambda d: (-space[d][0], d))
    if found:
        edge = max(found[d][0] + space[d][0] + GAP for d in found)
        for device in new:
            found[device] = edge, 0.0
            edge += space[device][0] + GAP
        return found
    room = max(34.0, math.sqrt(3.2 * sum((w + GAP) * (h + LABEL) for w, h in space.values())))
    rows: list[list[str]] = [[]]
    for device in new:
        if rows[-1] and sum(space[d][0] + GAP for d in rows[-1]) + space[device][0] > room:
            rows.append([])
        rows[-1].append(device)
    lengths = [sum(space[d][0] + GAP for d in row) - GAP for row in rows]
    top = side = 0.0
    if desk:
        tall = sum(max((space[d][1] for d in row), default=0) + LABEL for row in rows) - LABEL
        side, top = max(0.0, (desk["width"] * CM - max(lengths)) / 2), max(0.0, (desk["depth"] * CM - tall) / 2)
    for row, length in zip(rows, lengths, strict=True):
        left, tall = side + (max(lengths) - length) / 2, max((space[d][1] for d in row), default=0)
        for device in row:
            found[device] = left, top + (tall - space[device][1]) / 2
            left += space[device][0] + GAP
        top += tall + LABEL
    return found


# ---- Betrieb ----


class Studio(threading.Thread):
    """Rechnet die Bilder und reicht sie an die Geräte weiter. Die Vorschau zeigt dieselben Bilder."""

    REPEAT = 5  # Sekunden, nach denen auch ein stehendes Bild noch einmal ankommt

    def __init__(self, manager):
        super().__init__(name="lichtstudio", daemon=True)
        self.manager = manager
        self.config = manager.config.data["studio"] = clean(manager.config.data.get("studio"))
        self.changed = lambda: None  # für die Oberfläche, kommt auch aus anderen Threads
        self._covered: set[str] = set()
        self.started_at = time.monotonic()
        self._lock = threading.RLock()
        self._wake = threading.Event()
        self._stopping = False
        self._signature: object = None
        self._scene: Scene | None = None
        self._version = 0
        self._shown: dict[str, tuple[float, dict]] = {}
        self.strokes = strokes.Strokes(manager.readable_nodes, self.wake) if manager.use_system else None
        self.listener = listen.Listener() if manager.use_system else None
        self.watcher = measure.Watcher(self.wake) if manager.use_system else None

    # Oberfläche

    def change(self, values: dict, *, save: bool = True) -> None:
        with self._lock:
            self.config.update(clean({**self.config, **values}))
            self._version += 1
        if save:
            self.manager.save()
            self.changed()
        self._wake.set()

    def covers(self, device_id: str) -> bool:
        """Bestimmt das Studio gerade das Licht dieses Geräts?"""
        return self.config["on"] and device_id not in self.config["skip"] and not self._stopping

    def _lit(self) -> list[dict]:
        return [s for s in self.manager.snapshot if s["caps"].get("leds")]

    def scene(self) -> Scene:
        """Die gewählte Szene, neu gebaut nur bei Änderungen"""
        lit = self._lit()
        with self._lock:
            batteries = {s["id"]: s["battery"]["percent"] for s in self.manager.snapshot if s["battery"]}
            signature = self._version, [(s["id"], len(s["caps"]["leds"]["list"])) for s in lit], batteries
            if signature != self._signature:
                devices = {s["id"]: [tuple(led) for led in s["caps"]["leds"]["list"]] for s in lit}
                self._scene = Scene(self.config["scenes"][self.config["current"]]["layers"], devices, self.config["places"], batteries,
                                    {s["id"]: s["caps"]["leds"]["size"] for s in lit}, self._taps, self._sound, self.config["turns"], self.config["desk"], self._load)
                self._signature = signature
            return self._scene

    def _taps(self, t: float) -> list[tuple[int, float, int]]:
        return self.strokes.recent() if self.strokes else strokes.typing(t)

    def _sound(self, t: float) -> listen.Sound:
        return self.listener.now if self.listener else listen.dancing(t)

    def _load(self, t: float) -> measure.Load:
        return self.watcher.now if self.watcher else measure.imagined(t)

    def _attend(self, scene: Scene) -> None:
        """Tasten, Klicks und Musik nur so lange verfolgen, wie die Szene sie braucht"""
        if scene.typed and self.strokes:
            self.strokes.use()
        if scene.heard and self.listener:
            self.listener.use()
        if scene.measured and self.watcher:
            self.watcher.use()

    def wake(self) -> None:
        self._wake.set()

    def _dimmed(self, frames: dict[str, dict]) -> dict[str, dict[int, tuple[int, int, int]]]:
        """Die Helligkeit je Gerät. Sie gilt für alle Szenen, das Licht aus Spielen bleibt davon unberührt."""
        levels = self.config["levels"]
        return {device: {led: tuple(round(part * levels[device] / 100) for part in color) for led, color in colors.items()} if device in levels else colors
                for device, colors in frames.items()}

    def _tuned(self, frames: dict[str, dict], devices: list[dict]) -> dict[str, dict]:
        """Farbkraft je Gerät. Sie gleicht nur die LEDs aus, deshalb zeigt die Vorschau sie nicht."""
        curves = {s["id"]: curve(vivid) for s in devices if (vivid := self.config["vivid"].get(s["id"], s["caps"]["leds"].get("vivid", 0)))}
        return {device: {led: tuple(curves[device][part] for part in color) for led, color in colors.items()} if device in curves else colors
                for device, colors in frames.items()}

    def preview(self) -> dict[str, dict[int, tuple[int, int, int]]]:
        scene = self.scene()
        self._attend(scene)
        frames = self._dimmed(scene.frame(time.monotonic() - self.started_at))
        if play := self.manager.games.current():
            frames |= self.manager.games.frames(play[1], [s for s in self._lit() if self.manager.games.covers(s)])
        return frames

    # Thread

    def stop(self) -> None:
        self._stopping = True
        self._wake.set()
        if self.strokes:
            self.strokes.stop()
        if self.listener:
            self.listener.stop()
        if self.watcher:
            self.watcher.stop()
        if self.is_alive():
            self.join(timeout=2)

    def run(self) -> None:
        while not self._stopping:
            try:
                pause = self.step()
            except Exception:
                log.exception("Lichtstudio")
                pause = 2
            self._wake.wait(pause)
            self._wake.clear()

    def step(self) -> float:
        """Ein Bild an alle Geräte. Gibt zurück, wie lange bis zum nächsten Zeit ist."""
        begin = time.monotonic()
        lit = self._lit()
        play = None if self._stopping else self.manager.games.current()  # Spiele gehen vor
        played = {s["id"] for s in lit if play and self.manager.games.covers(s)}
        covered = played | {s["id"] for s in lit if self.covers(s["id"])}
        on = {s["id"]: s for s in lit if s["online"] and s["id"] in covered}
        for device_id in self._covered - covered:
            self.manager.show_frame(device_id, None)
        self._covered = covered
        for device_id in [d for d in self._shown if d not in on]:  # aus oder eingeschlafen: danach von vorn
            del self._shown[device_id]
        if not on:
            return 1 if self.config["on"] or play else 60  # ``change`` und die Spiele wecken
        frames, moving, usual = {}, False, set(on) - played
        if usual:
            scene = self.scene()
            self._attend(scene)
            frames, moving = self._dimmed(scene.frame(begin - self.started_at)), scene.moving
        if played:
            frames |= self.manager.games.frames(play[1], [on[d] for d in played & set(on)])
            moving = moving or play[0].moving
        frames = self._tuned(frames, list(on.values()))
        for device_id, state in on.items():
            at, last = self._shown.get(device_id, (0.0, None))
            colors = frames.get(device_id)
            if not colors:
                continue
            due = begin - at >= 0.9 / state["caps"]["leds"].get("fps", 20)
            if (colors != last and due) or begin - at >= self.REPEAT:
                self._shown[device_id] = begin, colors
                self.manager.show_frame(device_id, colors)
        if not moving and self._wake.is_set():  # das Spiel hat schon neue Farben, auf die Bildrate warten
            self._stopping or time.sleep(1 / self.config["fps"])
        return max(0.005, 1 / self.config["fps"] - (time.monotonic() - begin)) if moving else 0.5
