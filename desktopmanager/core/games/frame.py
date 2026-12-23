"""Ein Bild aus einem Spiel und wie es auf die eigenen Geräte kommt.

Jede Schnittstelle übersetzt ihre Sprache in ein ``Frame``. Tasten heißen darin nach ihrem HID-Code, alles andere liegt
auf einer Fläche von 0 bis 1. ``render`` sucht für jede LED eines Geräts die passende Farbe heraus.
"""

from __future__ import annotations

import colorsys
import re
from dataclasses import dataclass, field
from functools import lru_cache

from ..keys import G_ZONE, LAMPS, LOGO_ZONE, boards
from ..lighting import EXTRA

Color = tuple[int, int, int]
Cell = tuple[float, float, Color]
BLACK: Color = (0, 0, 0)

G_KEY = 0x1000  # + Nummer der G-Taste
LOGO = 0x2000
MEDIA_KEY = {name: 0x3000 + zone for name, zone in LAMPS.items()}

# Umrandung einer Maus, wie Chroma und OpenRGB sie zählen: Streifen links, unten und rechts
WHEEL, BADGE = (0.5, 0.25), (0.5, 0.82)


@dataclass
class Frame:
    keys: dict[int, Color] = field(default_factory=dict)
    cells: list[Cell] = field(default_factory=list)  # Tastatur als Fläche, für LEDs ohne eigene Taste
    areas: dict[str, list[Cell]] = field(default_factory=dict)  # Geräteart -> Farben auf ihrer Fläche
    base: Color | None = None  # gilt überall, wo sonst nichts steht
    direct: dict[str, dict[int, Color]] = field(default_factory=dict)  # fertige Farben je Gerät

    def __bool__(self) -> bool:
        return bool(self.keys or self.cells or self.areas or self.direct or self.base is not None)

    def mood(self) -> Color:
        """Grundton für Geräte, an die das Spiel nicht denkt: der Mittelwert aller Farben, die leuchten"""
        if self.base is not None:
            return self.base
        lit = [c for c in (*self.keys.values(), *(c for _, _, c in self.cells), *(c for a in self.areas.values() for _, _, c in a)) if any(c)]
        if not lit:
            return BLACK
        return tuple(round(sum(c[i] for c in lit) / len(lit)) for i in range(3))


def bgr(value) -> Color:
    """COLORREF: Rot steht im niedrigsten Byte"""
    value = int(value)
    return value & 0xFF, value >> 8 & 0xFF, value >> 16 & 0xFF


def rgb(value) -> Color:
    value = int(value)
    return value >> 16 & 0xFF, value >> 8 & 0xFF, value & 0xFF


def mix(a: Color, b: Color, part: float) -> Color:
    part = max(0.0, min(1.0, part))
    return tuple(round(x + (y - x) * part) for x, y in zip(a, b, strict=True))


def hue(turn: float) -> Color:
    return tuple(round(v * 255) for v in colorsys.hsv_to_rgb(turn % 1, 1, 1))


def address(zone: int) -> int:
    """LED der Tastatur -> Taste"""
    if zone == LOGO_ZONE:
        return LOGO
    if zone in LAMPS.values():
        return 0x3000 + zone
    if G_ZONE <= zone < G_ZONE + 20:
        return G_KEY + zone - G_ZONE + 1
    return zone + 120 if 104 <= zone <= 111 else zone + 3


@lru_cache(maxsize=1)
def spots() -> dict[int, tuple[float, float]]:
    """Mitte jeder Taste auf einer großen Tastatur, von 0 bis 1"""
    keys = boards()["full"]["keys"]
    wide, high = max(k["x"] + k["w"] for k in keys), max(k["y"] + k["h"] for k in keys)
    return {address(k["zone"]): ((k["x"] + k["w"] / 2) / wide, (k["y"] + k["h"] / 2) / high) for k in keys}


def nearest(cells: list[Cell], u: float, v: float) -> Color:
    return min(cells, key=lambda c: (c[0] - u) ** 2 + (c[1] - v) ** 2)[2]


@lru_cache(maxsize=4096)
def key_at(u: float, v: float) -> int:
    """Taste, die dort auf einer großen Tastatur liegt"""
    return min(spots().items(), key=lambda s: (s[1][0] - u) ** 2 + ((s[1][1] - v) / 3) ** 2)[0]


def render(frame: Frame, device: dict) -> dict[int, Color]:
    """Farbe für jede LED eines Geräts aus dem ``snapshot`` des Managers"""
    if device["id"] in frame.direct:
        return dict(frame.direct[device["id"]])
    leds = device["caps"]["leds"]
    wide, high = (max(1e-6, side) for side in leds["size"])
    rest = frame.base or BLACK
    found: dict[int, Color] = {}
    if device["kind"] == "keyboard" and (frame.keys or frame.cells):
        for led, x, y in leds["list"]:
            u, v = x / wide, y / high
            key = key_at(round(u, 3), round(v, 3)) if led >= EXTRA else address(led)
            if key in frame.keys:
                found[led] = frame.keys[key]
            else:
                found[led] = nearest(frame.cells, u, v) if frame.cells else rest
        return found
    cells = frame.areas.get(device["kind"])
    if not cells:
        mood = frame.mood()
        return {led: mood for led, _, _ in leds["list"]}
    return {led: nearest(cells, x / wide, y / high) for led, x, y in leds["list"]}


def nice(name: str) -> str:
    """Programmdatei -> lesbarer Name"""
    return re.sub(r"(-Win64-Shipping|[-_ ]?(x64|win64|dx1[12]))?\.exe$", "", name, flags=re.IGNORECASE) or name
