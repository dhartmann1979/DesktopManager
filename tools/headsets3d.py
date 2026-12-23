"""Headsets nach echten Vorbildern, siehe studio3d.py. Aufruf: python tools/headsets3d.py [Name ...] [--entwurf]"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio3d as s

TARGET = Path(__file__).resolve().parent.parent / "desktopmanager/assets/devices"


def lights(tint=(0.55, 0.78, 1.0)) -> None:
    s.lamp("Haupt", (18, -30, 34), (0, 0, 6), (22, 16), 15000)
    s.lamp("Kante links", (-34, -14, 16), (0, 0, 4), (7, 34), 12000, (0.9, 0.95, 1))
    s.lamp("Kante hinten", (4, 34, 26), (0, 0, 7), (30, 8), 20000, tint)
    s.lamp("Kante rechts", (30, 26, 6), (4, 0, 2), (6, 30), 12000, tint)
    s.lamp("Vorne tief", (26, -26, -4), (4, 0, 0), (16, 8), 4000)


def mmx100() -> None:
    """beyerdynamic MMX 100 wireless: runde Muscheln mit schräger Kante, Velours, oranger Ring, einteilige Gabel"""
    black = s.skin("Kunststoff", (0.010, 0.010, 0.011), 0.42, gloss=0.5, grain=(60, 0.0012))
    band = s.skin("Ring", (0.085, 0.086, 0.09), 0.36, metal=0.2, grain=(60, 0.0008))
    leather = s.skin("Leder", (0.012, 0.012, 0.013), 0.55, grain=(14, 0.012))
    velour = s.skin("Velours", (0.006, 0.006, 0.0065), 1, sheen=0.22, gloss=0.05, grain=(26, 0.35))
    orange = s.skin("Orange", (0.95, 0.16, 0.012), 0.45)
    dark = s.skin("Innen", (0.004, 0.004, 0.004), 0.9)
    steel = s.skin("Stahl", (0.09, 0.09, 0.095), 0.3, metal=0.8)
    foam = s.skin("Schaum", (0.008, 0.008, 0.008), 1, sheen=0.2, gloss=0.05, grain=(16, 0.09))

    def relief(draw, k):  # zwei breite Bahnen, die sich unten links treffen
        n = 1024 * k
        draw.line([(0.13 * n, 0.27 * n), (0.40 * n, 0.70 * n)], 255, int(0.085 * n))
        draw.line([(0.10 * n, 0.87 * n), (1.02 * n, 0.50 * n)], 255, int(0.085 * n))
    mark = s.stencil("deckel", relief, (1024, 1024))
    lid = s.skin("Deckel", (0.040, 0.041, 0.044), 0.46, metal=0.15, grain=(90, 0.0012),
                 picture={"image": mark, "axes": (1, 2), "centre": (0, 0), "size": (6.7, 6.7), "colour": (0.004, 0.004, 0.005), "rough": 0.16, "depth": 0.05})

    for side in (1, -1):
        def cup(a, b, h, side=side):  # a nach vorn/hinten, b nach oben, h nach außen; oben leicht nach außen gekippt
            lean = math.radians(4)
            return side * (h * math.cos(lean) + b * math.sin(lean)), a, b * math.cos(lean) - h * math.sin(lean) * 0.4

        tall = 1.05
        s.lathe("Muschel", s.rounded([(0, 6.18), (4.34, 6.18), (4.34, 6.46), (3.36, 7.55), (3.30, 7.62), (3.30, 7.50), (0, 7.50)], [0, .1, .32, .10, .03, .05, 0]),
                black, place=cup, squash=tall)
        s.lathe("Deckel", s.rounded([(0, 7.3), (3.25, 7.3), (3.25, 7.60), (0, 7.68)], 0.06), lid, place=cup, squash=tall)
        s.lathe("Ring", s.rounded([(0, 4.89), (4.30, 4.89), (4.32, 6.18), (0, 6.18)], 0.05), band, place=cup, squash=tall)
        s.lathe("Orange", s.rounded([(0, 4.80), (4.36, 4.80), (4.36, 4.89), (0, 4.89)], 0.02), orange, place=cup, squash=tall)

        def pad(a, b, h, cup=cup):  # unten dicker als oben
            return cup(a, b, h - (4.8 - h) * (-b * 0.055))
        outline = s.slab(1.02, 1.45, 0.75, 14)
        rings = []
        for t in np.linspace(0, 2 * math.pi, 220, endpoint=False):
            rings.append([pad((3.22 + u) * math.cos(t), (3.22 + u) * tall * math.sin(t), 3.38 + v) for u, v in outline])
        s.loft("Polster", rings, velour, closed=True, sharp=80)
        s.lathe("Innen", [(0, 4.3), (3, 4.3), (3, 4.8), (0, 4.8)], dark, place=cup, squash=tall)

        # Gabel: Bogen um die Muschel, oben außen, an den Enden zum Ring hin
        arc = []
        for t in np.radians(np.linspace(-14, 167, 90)):
            lift = max(0.0, math.sin(t))
            r = 4.72 + 0.30 * lift ** 6
            arc.append(cup(r * math.cos(t), r * tall * math.sin(t), 5.45 + 0.95 * lift ** 1.4))
        s.sweep("Gabel", np.array(arc), lambda t: s.slab(0.62 + 0.16 * math.sin(math.pi * t), 0.20 + 0.10 * math.sin(math.pi * t) ** 4, 0.12), black,
                up=(side, 0, 0), bevel=0.05)
        # Hals: fließt aus dem Bogen in den runden Stiel
        neck = s.spline([cup(0, 5.0, 6.42), cup(0, 5.4, 6.45), cup(0, 5.9, 6.42), cup(0, 6.4, 6.38), cup(0, 6.75, 6.34)], 12)

        def flare(t):
            k = max(0.0, 1 - t * 2.1) ** 2.4
            return s.slab(0.50 + 1.75 * k, 0.48 + 0.12 * k, 0.46)
        s.sweep("Hals", neck, flare, black, up=(0, 1, 0), sharp=60)
        s.sweep("Fuge", s.spline([cup(0, 6.30, 6.39), cup(0, 6.36, 6.385)], 4), lambda t: s.circle(0.505), dark, up=(0, 1, 0))
        s.sweep("Schiene", s.spline([cup(0, 6.6, 6.35), cup(0, 8.0, 6.22)], 6), lambda t: s.slab(0.34, 0.22, 0.1), steel, up=(0, 1, 0))

    def model(draw, k):
        for i, letter in enumerate("MMX100"):
            small = i > 2
            font = ImageFont.truetype(str(s.FONTS / "IBMPlexSans-600.ttf"), (74 if small else 104) * k)
            tile = Image.new("L", (128 * k, 128 * k))
            ImageDraw.Draw(tile).text((64 * k, 64 * k), letter, 255, font, anchor="mm")
            draw._image.paste(tile.rotate(90), (0, int((900 - 150 * i + (40 if small else 0) * (i - 2)) * k)))
    # Aufdruck „MMX 100“ auf dem hellen Ring
    lean = math.radians(4)
    text = s.skin("Modell", (0.085, 0.086, 0.09), 0.36, metal=0.2, picture={"image": s.stencil("modell", model, (128, 1100)), "axes": (0, 2),
                  "centre": (5.5, -0.9), "size": (0.95, 7.6), "colour": (0.012, 0.012, 0.012), "rough": 0.4})
    rows = [[(h * math.cos(lean) + b * math.sin(lean), a, b * math.cos(lean) - h * math.sin(lean) * 0.4) for h in (5.0, 6.1)
             for a, b in [(4.324 * math.cos(t), 4.324 * 1.05 * math.sin(t))]] for t in np.radians(np.linspace(130, 235, 80))]
    s.mesh("Modell", [p for row in rows for p in row], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(79)], text)

    # Bügel: Schale außen, Polster innen
    low, middle, radius = -4, 7.35, 7.7
    angles = np.radians(np.linspace(low, 180 - low, 160))

    def arch(r):
        return np.array([(r * math.cos(a) * (1 + 0.02 * math.sin(a)), 0, middle + r * 0.985 * math.sin(a)) for a in angles])

    def ends(t, sharpness=0.022):  # läuft an beiden Enden rund aus
        k = min(t, 1 - t) / sharpness
        return 1 if k >= 1 else math.sqrt(max(1e-3, 1 - (1 - k) ** 2))
    s.sweep("Schale", arch(radius), lambda t: s.slab(1.42 * (0.90 + 0.10 * ends(t)), 0.17 * ends(t), 0.12), black, sharp=60)
    s.sweep("Naht", arch(radius - 0.17), lambda t: s.slab(1.36 * (0.9 + 0.1 * ends(t)), 0.05, 0.04), dark, sharp=60)

    def cushion(t):
        e = ends(t, 0.035)
        fat = (0.50 + 0.34 * math.sin(math.pi * t) ** 1.5) * e
        pts = s.slab(1.42 * (0.85 + 0.15 * e), fat, min(0.62, fat), 12)
        return pts
    s.sweep("Polster oben", np.array([p for p in arch(radius - 0.80)]), cushion, leather, sharp=80)

    def name(draw, k):
        draw.text((512 * k, 128 * k), "beyerdynamic", 255, ImageFont.truetype(str(s.FONTS / "IBMPlexSans-600.ttf"), 150 * k), anchor="mm")
    word = s.skin("Schrift", (0.010, 0.010, 0.011), 0.42, picture={"image": s.stencil("wort", name, (1024, 256)), "axes": (1, 2), "centre": (0, 8.35),
                                                                 "size": (2.35, 0.59), "colour": (0.55, 0.55, 0.56), "rough": 0.5})

    def sign(draw, k):  # die zwei Schwünge des Zeichens
        draw.line([(40 * k, 60 * k), (118 * k, 176 * k), (150 * k, 190 * k)], 255, 24 * k, joint="curve")
        draw.line([(60 * k, 232 * k), (150 * k, 190 * k), (262 * k, 70 * k)], 255, 24 * k, joint="curve")
    logo = s.skin("Zeichen", (0.010, 0.010, 0.011), 0.42, picture={"image": s.stencil("zeichen", sign, (300, 300)), "axes": (1, 2), "centre": (0, 9.3),
                                                                  "size": (1.5, 1.5), "colour": (0.95, 0.16, 0.012), "rough": 0.45})
    s.sweep("Schild oben", np.array([arch(radius + 0.172)[i] for i in range(12, 33)]), lambda t: s.slab(1.0, 0.004, 0.002), logo)
    plate = [arch(radius + 0.172)[i] for i in range(2, 13)]
    s.sweep("Schild", np.array(plate), lambda t: s.slab(1.25, 0.004, 0.002), word)

    # Mikrofon an der linken Muschel
    way = s.spline([(5.45, -3.0, -3.0), (5.35, -4.1, -3.9), (5.0, -5.4, -4.9), (4.2, -7.0, -5.75), (2.9, -8.5, -6.0), (1.6, -9.5, -5.6), (0.9, -10.0, -4.9)], 40)
    s.sweep("Sockel", way[:75], lambda t: s.circle(0.62 - 0.30 * min(1, t * 1.05) ** 0.7), black)
    s.sweep("Kragen", way[74:80], lambda t: s.circle(0.36), black, bevel=0.04)
    ribs = way[78:]
    fine = s.spline(ribs[::6], 40)
    s.sweep("Schwanenhals", fine, lambda t: s.circle(0.215 + 0.03 * math.cos(t * 2 * math.pi * 62), 20), steel, sharp=80)
    tip, ahead = way[-1], np.array((-0.55, -0.35, 0.75))
    ahead /= np.linalg.norm(ahead)
    s.sweep("Mikrofon Hals", np.array([tip - ahead * 0.35, tip + ahead * 0.2, tip + ahead * 0.75]), lambda t: s.circle(0.30 + 0.12 * t), black)
    face = np.array((-0.80, 0.52, -0.28))
    face /= np.linalg.norm(face)
    centre = tip + ahead * 1.15
    u = np.cross(face, (0, 0, 1)); u /= np.linalg.norm(u); v = np.cross(u, face)

    def capsule(a, b, h):
        return centre + u * a + v * b + face * h
    s.lathe("Kapsel", s.rounded([(0, -0.62), (0.50, -0.62), (0.80, -0.15), (0.80, 0.15), (0, 0.15)], 0.12), black, place=capsule, turns=80)
    s.lathe("Schaum", s.rounded([(0, 0.05), (0.84, 0.05), (0.90, 0.75), (0, 0.95)], 0.42, 12), foam, place=capsule, turns=120, sharp=80)

    s.floor(-6.6)
    lights()
    s.camera((46 * math.cos(math.radians(-33)) + 0.4, 46 * math.sin(math.radians(-33)) - 1.8, 13.5), (0.4, -2.0, 3.9), lens=60)


def tilted(side: int, degrees: float = 4):
    """Lage einer Muschel: a nach hinten, b nach oben, h nach außen; oben leicht nach außen gekippt"""
    lean = math.radians(degrees)
    return lambda a, b, h: (side * (h * math.cos(lean) + b * math.sin(lean)), a, b * math.cos(lean) - h * math.sin(lean) * 0.4)


def view(angle: float = -33, height: float = 13.5, to=(0.4, -2.0, 3.9), lens: float = 60) -> None:
    turn = math.radians(angle)
    s.camera((46 * math.cos(turn) + 0.4, 46 * math.sin(turn) - 1.8, height), to, lens=lens)


def cushion(name: str, put, outline: np.ndarray, middle: float, wide: float, fat: float, skin) -> None:
    """Ohrpolster: Wulst entlang eines geschlossenen Umrisses"""
    ahead = np.roll(outline, -1, 0) - np.roll(outline, 1, 0)
    ahead /= np.linalg.norm(ahead, axis=1)[:, None]
    out = np.column_stack((ahead[:, 1], -ahead[:, 0]))
    section = s.slab(wide, fat, min(wide, fat) * 0.75, 12)
    s.loft(name, [[put(*(p + n * u), middle + v) for u, v in section] for p, n in zip(outline, out, strict=True)], skin, closed=True, sharp=80)


def solid(name: str, put, layers: list[tuple[np.ndarray, float]], skin, **more) -> None:
    """Körper aus übereinanderliegenden Umrissen"""
    s.loft(name, [[put(a, b, h) for a, b in outline] for outline, h in layers], skin, **more)


def bar(points: np.ndarray, radius: float, steps: int = 10) -> np.ndarray:
    """Vieleck mit runden Ecken als geschlossener Umriss"""
    out = []
    n = len(points)
    for i in range(n):
        a, b, c = (np.array(points[k % n], float) for k in (i - 1, i, i + 1))
        p = b + (a - b) / np.linalg.norm(a - b) * radius
        q = b + (c - b) / np.linalg.norm(c - b) * radius
        out += [(1 - t) ** 2 * p + 2 * t * (1 - t) * b + t * t * q for t in np.linspace(0, 1, steps)]
    return np.array(out)


def even(outline: np.ndarray, count: int = 240) -> np.ndarray:
    """Umriss mit gleichmäßig verteilten, geglätteten Punkten"""
    closed = np.vstack((outline, outline[:1]))
    along = np.concatenate(([0], np.cumsum(np.linalg.norm(np.diff(closed, axis=0), axis=1))))
    out = np.column_stack([np.interp(np.linspace(0, along[-1], count, endpoint=False), along, closed[:, k]) for k in (0, 1)])
    for _ in range(160):
        out = (np.roll(out, 1, 0) + 2 * out + np.roll(out, -1, 0)) / 4
    return out


def nari() -> None:
    """Razer Nari Essential: runde Muscheln mit Lochblech, zwei Metallbügel, schwebendes Kopfband"""
    black = s.skin("Kunststoff", (0.011, 0.011, 0.012), 0.40, grain=(60, 0.0010))
    gloss = s.skin("Glanz", (0.007, 0.007, 0.008), 0.22)
    metal = s.skin("Metall", (0.040, 0.041, 0.045), 0.38, metal=0.7)
    leather = s.skin("Leder", (0.010, 0.010, 0.011), 0.5, grain=(12, 0.012))
    cloth = s.skin("Stoff", (0.007, 0.007, 0.008), 0.95, sheen=0.25, grain=(40, 0.05))
    dark = s.skin("Innen", (0.002, 0.002, 0.002), 0.9)

    def holes(draw, k):
        n = 1400 * k
        step = 0.0165 * n
        for j in range(70):
            for i in range(70):
                x, y = (i + 0.5 * (j % 2)) * step, j * step * 0.866
                draw.ellipse((x - step * 0.33, y - step * 0.33, x + step * 0.33, y + step * 0.33), 255)
    grid = s.skin("Lochblech", (0.045, 0.046, 0.05), 0.35, metal=0.6, picture={"image": s.stencil("loch", holes, (1400, 1400)), "axes": (1, 2),
                  "centre": (0, 0), "size": (8.6, 8.6), "colour": (0.001, 0.001, 0.001), "rough": 0.9, "depth": 0.05})
    for side in (1, -1):
        cup = tilted(side)
        s.lathe("Muschel", s.rounded([(0, 4.7), (4.45, 4.7), (4.72, 5.2), (4.72, 6.1), (4.35, 6.75), (4.05, 6.80), (4.05, 6.55), (0, 6.55)], [0, .1, .25, .3, .12, .05, .05, 0]), black, place=cup)
        s.lathe("Lochblech", s.rounded([(0, 6.4), (3.98, 6.4), (3.98, 6.62), (2.55, 7.02), (0, 7.02)], [0, .02, .05, .05, 0]), grid, place=cup)
        s.lathe("Reif", s.rounded([(0, 6.9), (2.62, 6.9), (2.62, 7.18), (2.30, 7.22), (2.24, 7.10), (0, 7.10)], [0, .03, .06, .04, .03, 0]), metal, place=cup)
        s.lathe("Deckel", s.rounded([(0, 7.0), (2.20, 7.0), (2.20, 7.13), (0, 7.17)], 0.03), black, place=cup)
        ring = np.array([(3.40 * math.cos(t), 3.40 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 200, endpoint=False)])
        cushion("Polster", cup, ring[::-1], 3.45, 1.10, 1.30, leather)
        cushion("Stoff", cup, ring[::-1] * 0.86, 2.95, 0.78, 0.86, cloth)
        s.lathe("Innen", [(0, 4.3), (3, 4.3), (3, 4.8), (0, 4.8)], dark, place=cup)
        arc = [cup(4.98 * math.cos(t), 4.98 * math.sin(t), 5.45) for t in np.radians(np.linspace(-12, 192, 100))]
        s.sweep("Gabel", np.array(arc), lambda t: s.slab(0.70, 0.17, 0.08), metal, up=(side, 0, 0), sharp=50)
        block = s.slab(1.85, 1.05, 0.22)
        solid("Block", lambda a, b, h, cup=cup: cup(a, b + 5.95, h), [(block * 0.97, 5.0), (block, 5.12), (block, 6.35), (block * 0.95, 6.5)], black, sharp=50)
        solid("Fuge", lambda a, b, h, cup=cup: cup(a, b + 5.35, h), [(s.slab(0.75, 0.28, 0.08), 6.4), (s.slab(0.75, 0.28, 0.08), 6.52)], gloss, sharp=40)

    middle, radius = 7.1, 7.35
    angles = np.radians(np.linspace(-6, 186, 160))
    for y in (-1.22, 1.22):
        path = np.array([(radius * math.cos(a), y, middle + 1.05 * radius * math.sin(a)) for a in angles])
        s.sweep("Bügel", path, lambda t: s.slab(0.56, 0.13, 0.09), metal, sharp=50)
    low = np.radians(np.linspace(14, 166, 120))
    path = np.array([(6.75 * math.cos(a), 0, middle - 0.55 + 0.90 * 6.75 * math.sin(a)) for a in low])

    def strap(t):
        e = min(1, min(t, 1 - t) / 0.05)
        e = math.sqrt(max(0.02, 1 - (1 - e) ** 2))
        return s.slab(2.05 * (0.75 + 0.25 * e), 0.42 * e, 0.36 * e)
    s.sweep("Kopfband", path, strap, leather, sharp=80)
    for side in (1, -1):
        for y in (-0.45, 0.45):
            s.sweep("Zug", s.spline([(side * 6.62, y, 7.9), (side * 6.75, y, 7.2), (side * 6.8, y, 6.4)], 8), lambda t: s.circle(0.10, 12), black)
    way = s.spline([(5.7, -4.55, -1.2), (5.75, -5.6, 0.4), (5.7, -6.0, 2.6), (5.5, -5.6, 4.8), (5.3, -4.9, 6.2)], 30)
    s.sweep("Schwanenhals", way, lambda t: s.circle(0.23), black)
    s.sweep("Mikrofon", s.spline([way[-1], way[-1] + (-0.1, 0.35, 0.9), way[-1] + (-0.15, 0.75, 1.9)], 10), lambda t: s.slab(0.38, 0.34, 0.2), black, sharp=60)
    s.floor(-6.0)
    lights((0.72, 0.88, 0.95))
    view(-33, 13.0, (0.4, -0.6, 4.6), 66)


def g733() -> None:
    """Logitech G733: kantige Muscheln mit Lichtstreifen, einteiliger Bügel mit Schlitz, gemustertes Stoffband"""
    black = s.skin("Kunststoff", (0.011, 0.011, 0.012), 0.42, grain=(60, 0.0010))
    gloss = s.skin("Glanz", (0.006, 0.006, 0.007), 0.14)
    cloth = s.skin("Netzstoff", (0.009, 0.009, 0.010), 0.95, sheen=0.25, grain=(9, 0.05))
    dark = s.skin("Innen", (0.003, 0.003, 0.003), 0.9)
    light = s.skin("light", (0.5, 0.52, 0.55), 0.3)

    def dashes(draw, k):
        rng = np.random.default_rng(3)
        for row in range(26):
            x = int(rng.integers(0, 40))
            while x < 1600:
                long = int(rng.choice((8, 14, 60, 120)))
                if rng.random() < 0.62:
                    draw.rectangle((x * k, (row * 20 + 4) * k, (x + long) * k, (row * 20 + 13) * k), int(rng.integers(90, 255)))
                x += long + int(rng.integers(8, 40))
    band = s.skin("Band", (0.010, 0.010, 0.011), 0.95, sheen=0.2, picture={"image": s.stencil("band", dashes, (1600, 520)), "axes": (0, 1), "centre": (0, 0),
                  "size": (14, 4.4), "colour": (0.28, 0.28, 0.29), "rough": 0.95})
    shape = np.array([(-2.9, 3.2), (-1.4, 4.5), (2.5, 4.5), (3.6, 3.4), (3.6, -2.6), (2.2, -4.5), (-2.0, -4.5), (-3.6, -2.7), (-3.6, 1.2)])
    outer = bar(shape, 0.8)
    inner = np.column_stack((outer[:, 0] * 0.72 + 0.25, outer[:, 1] * 0.80))
    for side in (1, -1):
        cup = tilted(side, 3)
        solid("Muschel", cup, [(outer * 0.97, 4.5), (outer, 4.62), (outer, 5.35), (inner * 1.02, 6.45), (inner, 6.52)], gloss, sharp=22)
        cushion("Polster", cup, even(bar(shape * (0.80, 0.80), 1.5))[::-1], 3.35, 0.84, 1.35, cloth)
        solid("Innen", cup, [(outer * 0.6, 4.2), (outer * 0.6, 4.6)], dark)
        # Lichtstreifen an der vorderen Kante
        line = s.spline([cup(-1.9, 4.25, 5.55), cup(-2.75, 3.25, 5.62), cup(-3.42, 1.3, 5.62), cup(-3.42, -2.5, 5.62)], 12)
        s.sweep("Streifen", line, lambda t: s.slab(0.10, 0.07, 0.05), light, up=(side, 0, 0))
        # Schenkel: breite Platte, die schräg über die Muschel läuft
        leg = bar(np.array([(-1.75, 8.9), (2.4, 8.9), (2.7, 5.2), (2.5, -0.6), (0.9, -2.7), (-0.8, -2.7), (-1.4, 4.0)]), 0.42)
        solid("Schenkel", lambda a, b, h, cup=cup: cup(a, b, h - max(0.0, b - 4.5) * 0.02), [(leg * 0.985 + (0.02, 0.03), 6.52), (leg, 6.58), (leg, 6.86), (leg * 0.98 + (0.03, 0.05), 6.95)], black, sharp=40)

    middle, radius = 7.9, 7.28
    angles = np.radians(np.linspace(1, 179, 160))
    for y, wide in ((-1.35, 0.42), (2.0, 0.42)):
        path = np.array([(radius * math.cos(a), 0.45 + (y - 0.45) * (0.86 + 0.14 * math.sin(a)), middle + 1.0 * radius * math.sin(a)) for a in angles])
        s.sweep("Bügel", path, lambda t, wide=wide: s.slab(wide, 0.20, 0.12), black, sharp=50)
    low = np.radians(np.linspace(22, 158, 120))
    s.sweep("Kopfband", np.array([(7.0 * math.cos(a), 0.35, middle - 0.9 + 0.95 * 6.75 * math.sin(a)) for a in low]), lambda t: s.slab(1.75, 0.09, 0.08), band, sharp=60)
    for side in (1, -1):
        s.sweep("Halter", s.spline([(side * 6.5, 0.35, 9.75), (side * 6.75, 0.35, 8.9), (side * 6.9, 0.35, 7.9)], 8), lambda t: s.slab(1.9, 0.13, 0.12), black, sharp=60)
    way = s.spline([(5.6, -2.9, -3.2), (5.4, -4.6, -4.3), (4.6, -6.8, -5.0), (3.4, -8.6, -4.6), (2.6, -9.7, -3.9)], 24)
    s.sweep("Mikrofonarm", way, lambda t: s.slab(0.42 - 0.12 * t, 0.22, 0.14), black, up=(0, 0, 1), sharp=60)
    s.sweep("Mikrofon", s.spline([way[-1], way[-1] + (-0.5, -0.8, 0.55), way[-1] + (-1.1, -1.7, 1.25)], 10), lambda t: s.slab(0.46, 0.26, 0.16), gloss, up=(0, 0, 1), sharp=60)
    s.floor(-5.9)
    lights()
    view(-36, 13.5, (0.4, -1.6, 4.7), 62)


def studio() -> None:
    """Studio-Hörer wie die DT- und MMX-300-Reihe: runde Muscheln, graues Velours, Metallgabel, genietetes Kopfband"""
    black = s.skin("Kunststoff", (0.012, 0.012, 0.013), 0.45, grain=(60, 0.0014))
    disc = s.skin("Scheibe", (0.018, 0.018, 0.019), 0.3)
    steel = s.skin("Stahl", (0.30, 0.31, 0.33), 0.28, metal=1)
    leather = s.skin("Leder", (0.012, 0.012, 0.013), 0.5, grain=(12, 0.012))
    velour = s.skin("Velours", (0.115, 0.118, 0.125), 1, sheen=0.45, gloss=0.05, grain=(26, 0.35))
    dark = s.skin("Innen", (0.003, 0.003, 0.003), 0.9)
    foam = s.skin("Schaum", (0.008, 0.008, 0.008), 1, sheen=0.2, gloss=0.05, grain=(16, 0.09))
    for side in (1, -1):
        cup = tilted(side)
        s.lathe("Muschel", s.rounded([(0, 4.7), (4.45, 4.7), (4.5, 5.3), (4.25, 5.9), (3.5, 6.5), (3.0, 6.95), (0, 6.95)], [0, .1, .2, .3, .3, .15, 0]), black, place=cup)
        s.lathe("Scheibe", s.rounded([(0, 6.8), (2.7, 6.8), (2.7, 7.05), (2.2, 7.15), (0, 7.22)], 0.06), disc, place=cup)
        s.lathe("Zierring", s.rounded([(0, 6.8), (2.95, 6.8), (2.95, 7.02), (0, 7.02)], 0.04), steel, place=cup)
        ring = np.array([(3.32 * math.cos(t), 3.32 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 200, endpoint=False)])
        cushion("Polster", cup, ring[::-1], 3.55, 1.12, 1.25, velour)
        s.lathe("Innen", [(0, 4.3), (3, 4.3), (3, 4.8), (0, 4.8)], dark, place=cup)
        arc = [cup(4.86 * math.cos(t), 4.86 * math.sin(t), 5.35) for t in np.radians(np.linspace(-4, 184, 100))]
        s.sweep("Gabel", np.array(arc), lambda t: s.slab(0.46, 0.12, 0.08), steel, up=(side, 0, 0), sharp=50)
        for sign in (1, -1):
            s.lathe("Achse", s.rounded([(0, 4.55), (0.42, 4.55), (0.42, 5.02), (0, 5.02)], 0.06), steel, turns=48,
                    place=lambda a, b, h, cup=cup, sign=sign: cup(sign * h, b, 5.35 + a))
        s.sweep("Schiene", s.spline([cup(0, 4.8, 5.5), cup(0, 6.2, 5.9), cup(0, 8.6, 6.25)], 8), lambda t: s.slab(0.42, 0.09, 0.06), steel, up=(0, 1, 0), sharp=50)
        solid("Halter", lambda a, b, h, cup=cup: cup(a, b + 7.35, h), [(s.slab(0.95, 1.05, 0.35) * 0.94, 5.6), (s.slab(0.95, 1.05, 0.35), 5.75), (s.slab(0.95, 1.05, 0.35), 6.65), (s.slab(0.95, 1.05, 0.35) * 0.92, 6.78)], black, sharp=60)
    middle, radius = 7.5, 7.0
    angles = np.radians(np.linspace(4, 176, 180))
    s.sweep("Stahlband", np.array([(radius * math.cos(a), 0, middle + 1.02 * radius * math.sin(a)) for a in angles]), lambda t: s.slab(0.75, 0.07, 0.05), steel, sharp=50)

    def band(t):
        e = math.sqrt(max(0.03, 1 - (1 - min(1, min(t, 1 - t) / 0.04)) ** 2))
        seam = 1 - 0.13 * math.exp(-((t * 13) % 1 - 0.5) ** 2 / 0.0035)
        return s.slab(1.55 * (0.8 + 0.2 * e), 0.62 * e * seam, 0.55 * e * seam, 10)
    angles = np.radians(np.linspace(17, 163, 320))
    s.sweep("Kopfband", np.array([(6.72 * math.cos(a), 0, middle + 1.02 * 6.72 * math.sin(a)) for a in angles]), band, leather, sharp=80)
    way = s.spline([(5.4, -3.6, -2.6), (5.3, -4.8, -3.8), (4.7, -6.6, -5.0), (3.4, -8.2, -5.3), (2.2, -9.2, -4.9)], 40)
    s.sweep("Sockel", way[:44], lambda t: s.circle(0.6 - 0.28 * t), black)
    s.sweep("Schwanenhals", way[42:], lambda t: s.circle(0.20 + 0.025 * math.cos(t * 2 * math.pi * 60), 20), black, sharp=80)
    s.sweep("Schaum", np.array([way[-1] + (way[-1] - way[-4]) / np.linalg.norm(way[-1] - way[-4]) * k for k in np.linspace(-0.2, 2.0, 24)]),
            lambda t: s.circle(0.78 * math.sqrt(max(0.004, 1 - abs(2 * t - 1) ** 3.2))), foam, sharp=80)
    s.floor(-6.0)
    lights()
    view(-33, 13.5, (0.4, -1.9, 4.3), 62)


DEVICES = {"mmx100": mmx100, "nari": nari, "headset": g733, "headphones": studio}
LIT = {"headset"}


def main() -> None:
    draft = "--entwurf" in sys.argv
    for name in [a for a in sys.argv[1:] if not a.startswith("--")] or DEVICES:
        s.clear()
        DEVICES[name]()
        size = (700, 700) if draft else (1000, 1000)
        folder = Path("/tmp/r") if draft else TARGET
        s.shoot(folder / f"{name}.png", size, samples=40 if draft else 110)
        s.fade(folder / f"{name}.png")
        if name in LIT:
            s.glow(folder / f"{name}-licht.png", (500, 500), samples=32 if draft else 128)


if __name__ == "__main__":
    main()
