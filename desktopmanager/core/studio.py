"""Lichtstudio: Effekt-Ebenen über alle Geräte hinweg, berechnet für jede einzelne LED.

Alle Geräte liegen auf einer gemeinsamen Fläche, gemessen in Tastenbreiten. Eine Szene ist ein Stapel von Ebenen.
Jede Ebene liefert für einen Ort und einen Zeitpunkt eine Farbe mit Deckkraft, die oberste zuletzt.
"""

from __future__ import annotations

import copy
import logging
import math
import threading
import time
from dataclasses import dataclass

from .keys import LOGO_ZONE, boards
from .lighting import EXTRA, rgb

log = logging.getLogger(__name__)

Led = tuple[int, float, float]
Color = tuple[float, float, float]
RAINBOW = ["#ff0000", "#ffd000", "#20ff00", "#00ffd0", "#0060ff", "#a000ff", "#ff0080"]
# Effekt -> (Name, Symbol, Regler, Farben ab Werk). Die Oberfläche baut daraus ihre Auswahl.
EFFECTS = {
    "static": ("Eine Farbe", "drop", (), ["#5ac8fa"]),
    "paint": ("Malen", "key", (), ["#ff453a"]),
    "gradient": ("Verlauf", "sliders", ("size", "angle"), ["#5ac8fa", "#bf5af2"]),
    "wave": ("Welle", "radio", ("speed", "size", "angle"), RAINBOW),
    "wheel": ("Farbrad", "refresh", ("speed",), RAINBOW),
    "cycle": ("Farbkreis", "refresh", ("speed",), RAINBOW),
    "breathe": ("Atmen", "moon", ("speed",), ["#5ac8fa"]),
    "ripple": ("Ringe", "target", ("speed", "size"), ["#5ac8fa", "#bf5af2"]),
    "starlight": ("Sterne", "light", ("speed", "density"), ["#ffffff", "#5ac8fa"]),
    "rain": ("Regen", "download", ("speed", "density"), ["#30d158", "#5ac8fa"]),
    "fire": ("Feuer", "bolt", ("speed", "size"), ["#ff1a00", "#ff7a00", "#ffd60a"]),
    "battery": ("Akkustand", "gauge", (), ["#ff453a", "#ffd60a", "#30d158"]),
}
BLENDS = {"normal": "Normal", "add": "Aufhellen", "multiply": "Abdunkeln"}
LAYER = {"on": True, "speed": 40, "size": 50, "density": 40, "angle": 0, "opacity": 100, "blend": "normal",
         "targets": None, "keys": {}, "source": ""}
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


def defaults() -> dict:
    return {"on": False, "fps": 20, "current": 0, "scenes": scenes(), "places": {}, "skip": []}


# ---- Orte der LEDs ----


def key_leds(board: str, zones: set[int] | None = None) -> list[Led]:
    """Tasten einer gezeichneten Tastatur mit ihrer Mitte. ``zones``: nur diese."""
    plan = boards()[board]
    head = plan["head"]
    found = [(k["zone"], k["x"] + k["w"] / 2, head + k["y"] + k["h"] / 2) for k in plan["keys"]]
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


def around(device: str, leds: list[int], fps: int = 20) -> dict:
    """LEDs auf der Zeichnung verteilt. Wo sie im Gerät wirklich sitzen, verrät es nicht, deshalb nur ungefähr."""
    count = len(leds)
    if device not in SIZES:
        return public([(led, i + 0.5, 0.5) for i, led in enumerate(leds)], "matrix", fps)
    width, height = SIZES[device]
    if device == "mouse":
        few = {1: [(3.1, 6.2)], 2: [(3.1, 2.4), (3.1, 6.2)]}
        spots = few.get(count) or [(3.1 - 2.6 * math.sin(math.tau * (i + 0.5) / count), 4.6 + 4.1 * math.cos(math.tau * (i + 0.5) / count))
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


def _mix(stops: list[Color], at: float, *, closed: bool = False) -> Color:
    count = len(stops)
    if count == 1:
        return stops[0]
    if closed:
        place = (at % 1.0) * count
    else:
        place = max(0.0, min(1.0, at)) * (count - 1)
    index = int(place)
    part = place - index
    first, second = stops[index % count], stops[(index + 1) % count if closed else min(index + 1, count - 1)]
    return (first[0] + (second[0] - first[0]) * part, first[1] + (second[1] - first[1]) * part,
            first[2] + (second[2] - first[2]) * part)


def _noise(*parts: int) -> float:
    """Zufall von 0 bis 1, der bei gleichen Zahlen gleich ausfällt"""
    value = 2166136261
    for part in parts:
        value = ((value ^ (part & 0xFFFFFFFF)) * 16777619) & 0xFFFFFFFF
        value ^= value >> 13
    value = (value * 0x5BD1E995) & 0xFFFFFFFF
    return ((value ^ (value >> 15)) & 0xFFFFFF) / 0xFFFFFF


def _smooth(a: float, b: float, part: float) -> float:
    part = part * part * (3 - 2 * part)
    return a + (b - a) * part


class Painter:
    """Eine Ebene, fertig vorbereitet für viele Bilder"""

    def __init__(self, config: dict, spots: list[Spot], batteries: dict[str, int]):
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
        inside = [spots[i] for i in self.spots]
        self.cx = sum(s.x for s in inside) / len(inside) if inside else 0
        self.cy = sum(s.y for s in inside) / len(inside) if inside else 0
        self.span = max((math.hypot(s.x - self.cx, s.y - self.cy) for s in inside), default=1) or 1
        self.left = min((s.x for s in inside), default=0)
        self.width = max((s.x for s in inside), default=1) - self.left or 1
        self.level = batteries.get(config["source"])

    @property
    def moving(self) -> bool:
        return self.effect in ("wave", "wheel", "cycle", "breathe", "ripple", "starlight", "rain", "fire")

    def color(self, spot: Spot, t: float) -> tuple[Color, float]:
        """Farbe und Deckkraft an einem Ort"""
        stops, beat = self.stops, t * self.speed
        match self.effect:
            case "paint":
                color = self.keys.get(spot.device, {}).get(spot.led)
                return (color, 1.0) if color else (stops[0], 0.0)
            case "gradient":
                along = ((spot.u - 0.5) * self.dx + (spot.v - 0.5) * self.dy) / self.size * 1.75 + 0.5
                return _mix(stops, along), 1.0
            case "wave":
                along = (spot.x * self.dx + spot.y * self.dy) / (22 * self.size)
                return _mix(stops, along - beat * 0.5, closed=True), 1.0
            case "wheel":
                turn = math.atan2((spot.y - self.cy) * 1.6, spot.x - self.cx) / math.tau
                return _mix(stops, turn - beat * 0.5, closed=True), 1.0
            case "cycle":
                return _mix(stops, beat * 0.25, closed=True), 1.0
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
                seed = _noise(spot.led, len(spot.device), int(spot.x * 8))
                life = beat * 0.8 + seed * 7
                turn = int(life)
                if _noise(spot.led, turn, int(spot.x * 8)) > self.density:
                    return stops[0], 0.0
                return stops[int(_noise(turn, spot.led, 7) * len(stops)) % len(stops)], math.sin(math.pi * (life - turn)) ** 2
            case "rain":
                column = int(spot.x)
                seed = _noise(column, 11)
                fall = beat * (0.7 + seed * 0.6) + seed * 9
                turn = int(fall)
                if _noise(column, turn, 3) > 0.25 + self.density * 0.75:
                    return stops[0], 0.0
                behind = (fall - turn) * 11 - spot.y
                return stops[int(_noise(column, turn, 5) * len(stops)) % len(stops)], max(0.0, 1 - behind / 4) if behind >= 0 else 0.0
            case "fire":
                rise = t * (1.5 + self.speed * 4)
                row, part = divmod(spot.y * 0.7 + rise, 1)
                column, side = divmod(spot.x * 0.6, 1)
                row, column = int(row), int(column)
                low = _smooth(_noise(column, row), _noise(column + 1, row), side)
                high = _smooth(_noise(column, row + 1), _noise(column + 1, row + 1), side)
                heat = _smooth(low, high, part) * 0.75 + spot.v * 0.65 * min(1.4, 0.4 + self.size) - 0.12
                return _mix(stops, heat), max(0.0, min(1.0, heat * 1.8))
            case "battery":
                if self.level is None:
                    return stops[0], 0.0
                filled = (spot.x - self.left) / self.width * 100 <= max(1, self.level)
                return _mix(stops, self.level / 100), 1.0 if filled else 0.06
        return stops[0], 1.0


class Scene:
    """Eine Szene auf einer bestimmten Anordnung von Geräten"""

    def __init__(self, layers: list[dict], devices: dict[str, list[Led]], places: dict[str, list[float]], batteries: dict[str, int],
                 sizes: dict[str, list[float]] | None = None):
        self.places = arrange(devices, places, sizes)
        raw = [(device, led, x + self.places[device][0], y + self.places[device][1])
               for device, leds in devices.items() for led, x, y in leds]
        left, top = min((r[2] for r in raw), default=0), min((r[3] for r in raw), default=0)
        width, height = max((r[2] for r in raw), default=1) - left or 1, max((r[3] for r in raw), default=1) - top or 1
        self.spots = [Spot(d, led, x, y, (x - left) / width, (y - top) / height) for d, led, x, y in raw]
        self.order = {device: [led[0] for led in leds] for device, leds in devices.items()}
        self.painters = [Painter(config, self.spots, batteries) for config in layers if config.get("on", True)]

    @property
    def moving(self) -> bool:
        return any(p.moving for p in self.painters)

    def frame(self, t: float) -> dict[str, dict[int, tuple[int, int, int]]]:
        spots = self.spots
        colors: list[Color] = [(0.0, 0.0, 0.0)] * len(spots)
        for painter in self.painters:
            opacity, blend, shade = painter.opacity, painter.blend, painter.color
            for i in painter.spots:
                color, alpha = shade(spots[i], t)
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


def arrange(devices: dict[str, list[Led]], places: dict[str, list[float]],
            sizes: dict[str, list[float]] | None = None) -> dict[str, tuple[float, float]]:
    """Linke obere Ecke je Gerät. Ohne eigene Anordnung stehen sie in Reihen, die großen oben. Später Dazugekommene
    landen rechts neben den schon angeordneten."""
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
    top = 0.0
    for row, length in zip(rows, lengths, strict=True):
        left, tall = (max(lengths) - length) / 2, max((space[d][1] for d in row), default=0)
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
        stored = manager.config.data.setdefault("studio", {})
        for key, value in defaults().items():
            stored.setdefault(key, value)
        self.config = stored
        self.started_at = time.monotonic()
        self._lock = threading.RLock()
        self._wake = threading.Event()
        self._stopping = False
        self._signature: object = None
        self._scene: Scene | None = None
        self._version = 0
        self._shown: dict[str, tuple[float, dict]] = {}

    # Oberfläche

    def change(self, values: dict, *, save: bool = True) -> None:
        with self._lock:
            self.config.update({k: v for k, v in values.items() if k in defaults()})
            if not self.config["scenes"]:
                self.config["scenes"] = scenes()[:1]
            self.config["current"] = max(0, min(len(self.config["scenes"]) - 1, int(self.config["current"])))
            self.config["fps"] = max(5, min(30, int(self.config["fps"])))
            self._version += 1
        if save:
            self.manager.save()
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
                                    {s["id"]: s["caps"]["leds"]["size"] for s in lit})
                self._signature = signature
            return self._scene

    def preview(self) -> dict[str, dict[int, tuple[int, int, int]]]:
        return self.scene().frame(time.monotonic() - self.started_at)

    # Thread

    def stop(self) -> None:
        self._stopping = True
        self._wake.set()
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
        on = {s["id"]: s for s in self._lit() if s["online"] and self.covers(s["id"])} if self.config["on"] else {}
        for device_id in [d for d in self._shown if d not in on]:
            del self._shown[device_id]
            self.manager.show_frame(device_id, None)
        if not on:
            return 1
        scene = self.scene()
        frames = scene.frame(begin - self.started_at)
        for device_id, state in on.items():
            at, last = self._shown.get(device_id, (0.0, None))
            colors = frames.get(device_id)
            if not colors:
                continue
            due = begin - at >= 0.9 / state["caps"]["leds"].get("fps", 20)
            if (colors != last and due) or begin - at >= self.REPEAT:
                self._shown[device_id] = begin, colors
                self.manager.show_frame(device_id, colors)
        return max(0.005, 1 / self.config["fps"] - (time.monotonic() - begin)) if scene.moving else 0.5
