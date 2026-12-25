"""Mauspad, Touchpad, Tastenfeld, Trackpoint, Stift-Tablet und Empfänger, siehe studio3d.py. Aufruf: python tools/kleingeraete3d.py [Name ...] [--entwurf]"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio3d as s

TARGET = Path(__file__).resolve().parent.parent / "desktopmanager/assets/devices"


def at(points: np.ndarray, z: float, k: float = 1, middle=(0, 0)) -> list:
    return [(middle[0] + x * k, middle[1] + y * k, z) for x, y in points]


def plate(name: str, outline: np.ndarray, layers: list[tuple[float, float]], skin, middle=(0, 0), **more) -> None:
    """Flacher Körper: ``layers`` sind Paare aus Einzug in Zentimetern und Höhe"""
    size = np.abs(outline).max(axis=0)
    rings = [[(middle[0] + x * (1 - d / size[0]), middle[1] + y * (1 - d / size[1]), z) for x, y in outline] for d, z in layers]
    s.loft(name, rings, skin, sharp=35, **more)


def scene(size: float, height: float = 0.75, power: float = 1, lens: float = 112, to=(0, 0, 0)) -> None:
    """Licht und Blick schräg von vorn, passend zur Breite des Geräts"""
    k = size / 12
    s.floor(0)
    s.lamp("Haupt", (-14 * k, 10 * k, 24 * k), (0, 0, 0), (20 * k, 14 * k), 9000 * k * k * power)
    s.lamp("Hinten", (4 * k, 30 * k, 12 * k), (0, 0, 0), (30 * k, 6 * k), 9000 * k * k * power, (0.62, 0.82, 1))
    s.lamp("Rechts", (30 * k, -4 * k, 9 * k), (0, 0, 0), (5 * k, 26 * k), 6000 * k * k * power, (0.62, 0.82, 1))
    s.camera((to[0] - 8 * k, to[1] - 34 * k, to[2] + 34 * k * height), to, lens=lens)


def mousemat() -> None:
    def lines(draw, k):  # Höhenlinien, Ton in Ton
        n = 1400 * k
        ys, xs = np.mgrid[0:n // 4, 0:n // 4] / (n / 4)
        level = np.sin(xs * 5.1 + 2.2 * np.sin(ys * 3.4)) + np.cos(ys * 4.3 + 1.7 * np.sin(xs * 3.9 + 1)) + 0.5 * np.sin((xs + ys) * 7)
        near = np.abs(level * 3 - np.round(level * 3))
        from PIL import Image
        draw._image.paste(Image.fromarray((np.clip(1.4 - near / 0.055, 0, 1) * 255).astype(np.uint8)).resize((n, n), Image.LANCZOS), (0, 0))
    cloth = s.skin("Stoff", (0.012, 0.013, 0.015), 0.95, sheen=0.12, grain=(30, 0.02), picture={
        "image": s.stencil("linien", lines, (1400, 1400)), "axes": (0, 1), "centre": (0, 0), "size": (36, 27), "colour": (0.05, 0.055, 0.062), "rough": 0.8})
    edge = s.skin("Rand", (0.010, 0.010, 0.012), 0.5)
    outline = s.slab(17.5, 12.5, 1.6, 20)
    plate("Matte", outline, [(0, 0.05), (0, 0.32), (0.08, 0.38)], cloth)
    ring = np.array(at(outline, 0.2))
    s.loft("Lichtkante", [[(x * (1 + (0.16 + r * math.cos(t)) / 17.5), y * (1 + (0.16 + r * math.cos(t)) / 12.5), z + r * math.sin(t)) for x, y, z in ring]
                          for r in (0.20,) for t in np.linspace(0, 2 * math.pi, 14, endpoint=False)], s.skin("light", (0.35, 0.36, 0.39), 0.4), caps=False, closed=True)
    plate("Kästchen", s.slab(2.6, 0.9, 0.35), [(0, 0.05), (0, 0.95), (0.12, 1.08)], edge, (0, 12.6))
    scene(37, 0.80, 1.3, 108)


def touchpad() -> None:
    body = s.skin("Alu", (0.075, 0.078, 0.085), 0.32, metal=1)
    glass = s.skin("Glas", (0.010, 0.011, 0.013), 0.16, coat=0.6)
    outline = s.slab(6.6, 6.6, 1.0, 16)
    plate("Fuß", outline, [(0.3, 0.05), (0, 0.25), (0, 0.72), (0.06, 0.80)], body)
    plate("Fläche", s.slab(6.3, 6.3, 0.8, 16), [(0, 0.7), (0, 0.815), (0.05, 0.84)], glass)
    s.sweep("Licht", np.array([(x, -6.64, 0.42) for x in np.linspace(-3.4, 3.4, 12)]), lambda t: s.slab(0.05, 0.05, 0.03), s.skin("light", (0.4, 0.42, 0.45), 0.3), up=(0, 0, 1))
    scene(15, 0.86)


def keypad() -> None:
    from PIL import ImageFont
    shell = s.skin("Kunststoff", (0.011, 0.011, 0.012), 0.42, grain=(50, 0.001))
    rubber = s.skin("Gummi", (0.007, 0.007, 0.008), 0.8, grain=(12, 0.012))
    caps = s.skin("Kappe", (0.010, 0.0105, 0.012), 0.45, grain=(60, 0.0006))
    light = s.skin("light", (0.30, 0.31, 0.34), 0.5)
    metal = s.skin("Rad", (0.12, 0.125, 0.135), 0.3, metal=1)
    plate("Gehäuse", s.slab(6.0, 4.9, 1.1, 14), [(0.4, 0.05), (0, 0.4), (0, 1.35), (0.25, 1.6)], shell, (0, 2.6))
    plate("Ablage", s.slab(5.6, 4.4, 2.0, 16), [(0.4, 0.05), (0, 0.4), (0.1, 1.2), (0.9, 1.75), (2.2, 1.9)], rubber, (-0.2, -6.3))
    plate("Lichtfeld", s.slab(5.1, 4.1, 0.4), [(0, 1.5), (0, 1.66)], light, (0, 2.7))
    font = str(s.FONTS / "IBMPlexSans-600.ttf")

    def key(x, y, w, text):
        put = {"axes": (0, 1), "centre": (x, y + 0.08), "size": (1.5, 1.5), "colour": (0.6, 0.62, 0.66), "rough": 0.5,
               "image": s.stencil(f"t{text}", lambda draw, k: draw.text((128 * k, 128 * k), text, 255, ImageFont.truetype(font, 84 * k), anchor="mm"), (256, 256))}
        top = s.skin(f"Kappe {text}", (0.010, 0.0105, 0.012), 0.45, picture=put) if text else caps
        plate("Taste", s.slab(w / 2 - 0.09, 0.86, 0.22, 8), [(0, 1.7), (0.02, 1.9), (0.17, 2.5), (0.24, 2.55)], top, (x, y))
    number = 0
    for row in range(4):
        for column in range(5):
            if (row, column) == (3, 4):
                continue
            number += 1
            key(-4.0 + column * 2.0, 5.75 - row * 2.0, 2.0, f"{number:02d}")
    s.lathe("Rad", s.rounded([(0, -0.5), (0.95, -0.5), (0.95, 0.5), (0, 0.5)], 0.12), metal, place=lambda a, b, h: (4.0 + h, -0.25 + a, 1.75 + b), turns=60)
    plate("Daumen", s.slab(1.5, 1.9, 0.8, 12), [(0.3, 0.3), (0, 0.8), (0, 1.5), (0.2, 1.75)], shell, (6.9, -2.2))
    s.lathe("Stick", s.rounded([(0, 1.6), (0.95, 1.6), (0.85, 2.15), (0.6, 2.2), (0, 2.12)], 0.12), rubber, place=lambda a, b, h: (6.9 + a, -2.2 + b, h), turns=80)
    scene(17.5, 0.95, 1, 112, (0.6, -2.2, 0.6))


def trackpoint() -> None:
    """Der rote Knopf zwischen G, H und B"""
    from PIL import ImageFont
    deck = s.skin("Deck", (0.012, 0.012, 0.013), 0.5, grain=(60, 0.0006))
    red = s.skin("Kappe rot", (0.42, 0.008, 0.012), 0.62, grain=(60, 0.004))
    font = str(s.FONTS / "IBMPlexSans-600.ttf")
    plate("Rahmen", s.slab(4.3, 3.2, 0.5, 14), [(0.25, 0), (0, 0.2), (0, 0.55), (0.08, 0.62)], deck)

    def key(x, y, text):
        put = {"axes": (0, 1), "centre": (x - 0.38, y + 0.36), "size": (1.1, 1.1), "colour": (0.62, 0.64, 0.68), "rough": 0.5,
               "image": s.stencil(f"tp{text}", lambda draw, k: draw.text((128 * k, 128 * k), text, 255, ImageFont.truetype(font, 100 * k), anchor="mm"), (256, 256))}
        top = s.skin(f"Taste {text}", (0.013, 0.0135, 0.015), 0.42, grain=(60, 0.0006), picture=put)
        plate(f"T{text}", s.slab(0.86, 0.86, 0.17, 8), [(0, 0.5), (0, 0.80), (0.05, 0.86), (0.12, 0.84)], top, (x, y))
    for y, start, row in ((1.95, -2.40, "TZUI"), (0.0, -2.88, "FGHJ"), (-1.95, -1.92, "VBN")):
        for column, text in enumerate(row):
            key(start + column * 1.92, y, text)
    s.lathe("Knopf", s.rounded([(0, 0.7), (0.42, 0.7), (0.52, 1.25), (0.46, 1.42), (0.2, 1.36), (0, 1.35)], 0.07), red,
            place=lambda a, b, h: (a, -0.98 + b, h), turns=90)
    scene(9.6, 1.0, 1.1, 112, (0, -0.1, 0.4))


def tablet() -> None:
    """Tablet mit Stift"""
    body = s.skin("Gehäuse", (0.012, 0.012, 0.013), 0.5, grain=(60, 0.0008))
    field = s.skin("Fläche", (0.018, 0.019, 0.021), 0.72, grain=(90, 0.0012))
    mark = s.skin("light", (0.45, 0.47, 0.5), 0.4)
    grey = s.skin("Schaft", (0.030, 0.031, 0.034), 0.42)
    nib = s.skin("Spitze", (0.10, 0.105, 0.11), 0.4)
    plate("Tablet", s.slab(9.6, 6.6, 0.9, 16), [(0.4, 0.05), (0, 0.3), (0, 0.55), (0.18, 0.75)], body)
    plate("Aktiv", s.slab(9.0, 5.2, 0.3, 8), [(0, 0.70), (0.03, 0.775)], field, (0, -0.85))
    for x in (-8.1, 8.1):  # Ecken der aktiven Fläche
        for y in (-5.2, 3.5):
            sx, sy = (1 if x < 0 else -1), (1 if y < 0 else -1)
            plate("Ecke", s.slab(0.45, 0.045, 0.03), [(0, 0.76), (0.01, 0.79)], mark, (x + sx * 0.4, y))
            plate("Ecke", s.slab(0.045, 0.45, 0.03), [(0, 0.76), (0.01, 0.79)], mark, (x, y + sy * 0.4))
    for x in (-3.6, -1.2, 1.2, 3.6):
        plate("Taste", s.slab(0.95, 0.28, 0.24, 10), [(0, 0.7), (0.02, 0.86), (0.08, 0.89)], grey, (x, 5.45))
    # Stift, schräg auf die Fläche gesetzt
    tip, lean = np.array([-2.6, -2.0, 0.8]), np.array([0.62, 0.42, 0.66])
    lean = lean / np.linalg.norm(lean)
    side = np.cross(lean, (0, 0, 1))
    side /= np.linalg.norm(side)
    over = np.cross(side, lean)

    def place(a, b, h):
        return tuple(tip + lean * h + side * a + over * b)
    s.lathe("Mine", s.rounded([(0, 0), (0.07, 0.05), (0.1, 0.5), (0, 0.5)], 0.02), nib, place=place, turns=40)
    s.lathe("Schaft", s.rounded([(0, 0.35), (0.14, 0.35), (0.52, 2.0), (0.62, 4.5), (0.5, 12.6), (0.34, 13.6), (0, 13.6)], 0.18), grey, place=place, turns=90)
    s.lathe("Ring", s.rounded([(0.3, 11.1), (0.555, 11.1), (0.55, 11.25), (0.3, 11.25)], 0.02), mark, place=place, turns=90)
    scene(24, 0.85, 1.2, 108, (0.3, 0.6, 2.2))


def chip() -> None:
    """USB-Empfänger"""
    shell = s.skin("Kunststoff", (0.012, 0.012, 0.013), 0.32, grain=(90, 0.0004))
    steel = s.skin("Stahl", (0.50, 0.51, 0.54), 0.24, metal=1)
    dark = s.skin("Innen", (0.004, 0.004, 0.004), 0.8)
    gold = s.skin("Gold", (0.75, 0.48, 0.16), 0.25, metal=1)
    blue = s.skin("Zunge", (0.02, 0.02, 0.022), 0.5)

    def tube(name, w, h, y0, y1, skin, r, inset=0.0, z=0.85):
        ring = s.slab(w, h, r, 10)
        rows = [(1 - inset, y0), (1, y0 + 0.06), (1, y1 - 0.06), (1 - inset, y1)] if inset else [(1, y0), (1, y1)]
        s.loft(name, [[(x * k, y, z + v * k) for x, v in ring] for k, y in rows], skin, sharp=40)
    tube("Körper", 0.98, 0.52, -0.2, 1.7, shell, 0.26, 0.09)
    tube("Kragen", 0.72, 0.32, -0.34, -0.15, dark, 0.06)
    tube("Stecker", 0.60, 0.225, -1.5, -0.2, steel, 0.05)
    tube("Öffnung", 0.555, 0.18, -1.503, -1.45, dark, 0.03)
    s.loft("Zunge", [[(x, y, 0.93 + v) for x, v in s.slab(0.50, 0.06, 0.02)] for y in (-1.506, -1.2)], blue, sharp=30)
    for x in (-0.36, -0.12, 0.12, 0.36):
        plate("Kontakt", s.slab(0.055, 0.14, 0.02), [(0, 0.80), (0, 0.872)], gold, (x, -1.42))
    for x in (-0.27, 0.27):
        plate("Loch", s.slab(0.11, 0.13, 0.02), [(0, 1.05), (0, 1.077)], dark, (x, -0.98))
    plate("Licht", s.slab(0.30, 0.035, 0.03), [(0, 1.3), (0, 1.375)], s.skin("light", (0.45, 0.47, 0.5), 0.3), (0, 1.25))
    scene(2.7, 0.62, 1, 96, (0, 0.1, 0.8))
    s.floor(0.3)


DEVICES = {f.__name__: f for f in (mousemat, touchpad, keypad, trackpoint, tablet, chip)}


def main() -> None:
    draft = "--entwurf" in sys.argv
    folder = Path("/tmp/r") if draft else TARGET
    for name in [a for a in sys.argv[1:] if not a.startswith("--")] or DEVICES:
        s.clear()
        DEVICES[name]()
        size = (500, 500) if draft else (1000, 1000)
        s.shoot(folder / f"{name}.png", size, samples=40 if draft else 110)
        s.fade(folder / f"{name}.png")
        if name == "trackpoint":  # an ihm leuchtet nichts
            continue
        s.glow(folder / f"{name}-licht.png", (500, 500), samples=32 if draft else 48)


if __name__ == "__main__":
    main()
