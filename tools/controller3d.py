"""Gamepads, Joysticks, Schubregler, Lenkräder, Pedale und 3D-Maus, siehe studio3d.py. Aufruf: python tools/controller3d.py [Name ...] [--entwurf]

Braucht zusätzlich ``pip install scikit-image scipy``: Die weichen Gehäuse entstehen aus einem Umriss, der ringsum gerundet und zu den
Griffen hin gebogen wird. Alles ist selbst modelliert, ohne Logos der Hersteller.
"""

from __future__ import annotations

import math
import sys
from collections.abc import Callable
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio3d as s
from kleingeraete3d import TARGET, plate, scene

BLACK, DARK = (0.0105, 0.0107, 0.0115), (0.004, 0.004, 0.0045)
STEP = 0.05  # Feinheit der Gehäuse in Zentimetern


class Shell:
    """Weiches Gehäuse über einem Umriss. ``top(x, y)`` ist die Höhe der Oberseite dort."""

    def __init__(self, half: list, *, thick: float = 1.9, edge: float = 2.3, power: float = 2.3, drop: float = 1.4, mirror: bool = True):
        from scipy.ndimage import gaussian_filter
        from scipy.spatial import cKDTree
        from skimage.draw import polygon

        points = [*half, *[(-x, y) for x, y in half[::-1] if x > 0]] if mirror else half
        self.outline = s.spline([*points[-2:], *points, *points[:2]], 14)[2 * 14 : -2 * 14]
        low, high = self.outline.min(axis=0) - 0.6, self.outline.max(axis=0) + 0.6
        self.low, shape = low, np.ceil((high - low) / STEP).astype(int)
        xs, ys = np.meshgrid(low[0] + np.arange(shape[0]) * STEP, low[1] + np.arange(shape[1]) * STEP, indexing="ij")
        dense = np.vstack([np.linspace(a, b, 8, endpoint=False) for a, b in zip(self.outline, np.roll(self.outline, -1, axis=0), strict=True)])
        away = cKDTree(dense).query(np.column_stack((xs.ravel(), ys.ravel())))[0].reshape(xs.shape)
        inside = np.zeros(xs.shape, bool)
        rows, columns = polygon((self.outline[:, 0] - low[0]) / STEP, (self.outline[:, 1] - low[1]) / STEP, xs.shape)
        inside[rows, columns] = True
        away = np.where(inside, away, -away)
        soft = gaussian_filter(away, 0.35 / STEP)
        blend = np.clip((away - 0.5) / 0.8, 0, 1)
        self.away = away * (1 - blend) + soft * blend
        self.thick, self.edge, self.power = thick, edge, power
        self.base = 2.7 - drop * np.clip((0.5 - ys) / 6, 0, 1) ** 1.6 - 0.25 * (xs / 8) ** 2
        rim = np.clip(1 - self.away / edge, 0, None)
        self.rim = rim
        self.height = self.base + thick * np.clip(1 - rim**power, 0, 1) ** (1 / power)

    def top(self, x: float, y: float) -> float:
        i, j = np.clip((np.array((x, y)) - self.low) / STEP, 0, np.array(self.height.shape) - 1.001)
        a, b, u, v = int(i), int(j), i % 1, j % 1
        h = self.height
        return float((h[a, b] * (1 - u) + h[a + 1, b] * u) * (1 - v) + (h[a, b + 1] * (1 - u) + h[a + 1, b + 1] * u) * v)

    def lean(self, x: float, y: float) -> np.ndarray:
        d = 0.5
        up = np.array(((self.top(x - d, y) - self.top(x + d, y)) / (2 * d), (self.top(x, y - d) - self.top(x, y + d)) / (2 * d), 1))
        return up / np.linalg.norm(up)

    def build(self, name: str, skin, *, holes: list[tuple[float, float, float, float]] = (), grooves: list = (), width: float = 0.035, deep: float = 0.09) -> None:
        """``holes``: runde Mulden (x, y, Radius, Tiefe). ``grooves``: Linien, an denen zwei Teile aufeinandertreffen"""
        from scipy.spatial import cKDTree
        from skimage.measure import marching_cubes

        bottom, roof = float(self.base.min() - self.thick * 0.95 - 0.3), float(self.height.max() + 0.3)
        zs = np.arange(bottom, roof, STEP)
        xs = self.low[0] + np.arange(self.rim.shape[0]) * STEP
        ys = self.low[1] + np.arange(self.rim.shape[1]) * STEP
        rim, base = self.rim[:, :, None] ** self.power, self.base[:, :, None]
        rise = np.abs(zs[None, None, :] - base) / np.where(zs[None, None, :] > base, self.thick, self.thick * 0.8)
        field = ((rim + rise**self.power) ** (1 / self.power) - 1) * self.thick
        gx, gy = np.meshgrid(xs, ys, indexing="ij")
        for x, y, r, depth in holes:
            around = np.hypot(gx - x, gy - y)
            floor = self.top(x, y) - depth
            cut = np.maximum(around[:, :, None] - r, floor - zs[None, None, :])
            field = _smooth_max(field, -cut, 0.09)
        for line in grooves:
            near = cKDTree(s.spline(line, 60)).query(np.column_stack((gx.ravel(), gy.ravel())))[0].reshape(gx.shape)
            cut = np.maximum(near[:, :, None] - width, self.height[:, :, None] - deep - zs[None, None, :])
            field = np.maximum(field, -cut)
        points, faces, _, _ = marching_cubes(field.astype(np.float32), 0, spacing=(STEP,) * 3)
        s.mesh(name, points + (*self.low, bottom), faces[:, ::-1], skin, sharp=50)


def _smooth_max(a, b, k: float):
    h = np.clip(0.5 + 0.5 * (a - b) / k, 0, 1)
    return b * (1 - h) + a * h + k * h * (1 - h)


def mask(name: str, paint: Callable, span: float = 18, dots: int = 2400) -> dict:
    """Farbfläche von oben: ``paint(polygon, line)`` bekommt Zeichenfunktionen in Zentimetern"""
    def draw(canvas, k):
        n = dots * k

        def spot(points):
            return [((x / span + 0.5) * n, (0.5 - y / span) * n) for x, y in points]
        paint(lambda points, fill=255: canvas.polygon(spot(points), fill=fill),
              lambda points, wide, fill=255: canvas.line(spot(points), fill=fill, width=round(wide / span * n), joint="curve"))
    return {"image": s.stencil(name, draw, (dots, dots)), "axes": (0, 1), "centre": (0, 0), "size": (span, span)}


def standing(x: float, y: float, z: float, up) -> Callable:
    """Setzt einen Drehkörper senkrecht zu ``up`` auf die Stelle"""
    up = np.array(up, float) / np.linalg.norm(up)
    side = np.cross((0, 1, 0), up)
    side /= np.linalg.norm(side)
    over = np.cross(up, side)
    return lambda a, b, h: tuple(np.array((x, y, z)) + side * a + over * b + up * h)


def thumbstick(shell: Shell, x: float, y: float, r: float, skin, ring=None, height: float = 0.75, neck=None) -> None:
    place = standing(x, y, shell.top(x, y) - 0.35, (0.4 * x / 20, 0, 1))
    dark = s.skin("Kugel", DARK, 0.5)
    s.lathe("Kugel", [(r * 1.05 * math.sin(t), -0.55 + r * 0.95 * math.cos(t)) for t in np.linspace(0.01, 1.35, 16)], neck or dark, place=place, turns=80, caps=False)
    s.lathe("Hals", [(r * 0.42, 0), (r * 0.42, height)], neck or dark, place=place, turns=60)
    s.lathe("Hut", s.rounded([(0, height - 0.12), (r * 0.8, height - 0.12), (r, height + 0.06), (r, height + 0.2), (r * 0.84, height + 0.27), (r * 0.72, height + 0.16),
                              (0, height + 0.08)], 0.05), skin, place=place, turns=110)
    if ring:
        s.lathe("Rille", s.rounded([(r * 0.93, height + 0.02), (r * 1.015, height + 0.06), (r * 1.015, height + 0.15), (r * 0.93, height + 0.2)], 0.02), ring, place=place, turns=110,
                caps=False)


def button(shell: Shell, x: float, y: float, r: float, skin, *, lift: float = 0.22, text: str = "", colour=(0.7, 0.7, 0.72), ground=BLACK, rough: float = 0.25, size: float = 1.3) -> None:
    if text:
        skin = labelled(f"{text}{x:.1f}", text, (x, y), 2 * r * size, ground, colour, rough)
    z = shell.top(x, y)
    s.lathe("Knopf", s.rounded([(0, -0.4), (r, -0.4), (r, lift * 0.7), (r * 0.86, lift), (0, lift + 0.05)], 0.06), skin, place=standing(x, y, z, (shell.lean(x, y) + (0, 0, 1)) / 2), turns=90)


def labelled(name: str, text: str, centre, size: float, ground, colour, rough: float = 0.3, coat: float = 0.5):
    """Material mit einem Zeichen: Buchstabe oder △ ○ ✕ □ + −"""
    from PIL import ImageFont
    font = str(s.FONTS / "IBMPlexSans-600.ttf")

    def paint(draw, k):
        n, wide = 256 * k, 13 * k
        a, b = n * 0.36, n * 0.64
        if text == "△":
            draw.line([(n / 2, a - n * 0.02), (b + n * 0.03, b - n * 0.02), (a - n * 0.03, b - n * 0.02), (n / 2, a - n * 0.02), (b + n * 0.03, b - n * 0.02)], 255, wide, "curve")
        elif text == "○":
            draw.ellipse((a - n * 0.01, a - n * 0.01, b + n * 0.01, b + n * 0.01), outline=255, width=wide)
        elif text == "✕":
            draw.line([(a, a), (b, b)], 255, wide)
            draw.line([(a, b), (b, a)], 255, wide)
        elif text == "□":
            draw.rectangle((a, a, b, b), outline=255, width=wide)
        elif text in "+−":
            draw.line([(a, n / 2), (b, n / 2)], 255, wide)
            if text == "+":
                draw.line([(n / 2, a), (n / 2, b)], 255, wide)
        else:
            draw.text((n / 2, n / 2), text, 255, ImageFont.truetype(font, round(n * 0.44)), anchor="mm")
    return s.skin(name, ground, rough, coat=coat, picture={"image": s.stencil(f"z{name}", paint, (256, 256)), "axes": (0, 1), "centre": centre, "size": (size, size),
                                                            "colour": colour, "rough": rough})


def cross(shell: Shell, x: float, y: float, reach: float, wide: float, skin, lift: float = 0.3) -> None:
    """Steuerkreuz in einem Stück"""
    a, b = wide / 2, reach
    outline = np.array(s.rounded([(b, 0), (b, a), (a, a), (a, b), (-a, b), (-a, a), (-b, a), (-b, -a), (-a, -a), (-a, -b), (a, -b), (a, -a), (b, -a), (b, 0)], 0.12, 5))
    z = shell.top(x, y)
    rings = [[(x + u * k, y + v * k, z + h) for u, v in outline] for k, h in ((1, -0.4), (1, lift * 0.75), (0.985, lift * 0.94), (0.955, lift))]
    s.loft("Kreuz", rings, skin, sharp=50)


def patch(shell: Shell, name: str, outline: np.ndarray, middle, skin, lift: float = 0.06, sink: float = 0.3) -> None:
    """Flaches Teil, das der Wölbung des Gehäuses folgt"""
    x, y = middle
    size = np.abs(outline).max(axis=0)
    rings = []
    for d, h in ((0, -sink), (0, lift * 0.4), (0.05, lift)):
        rings.append([(x + u * (1 - d / size[0]), y + v * (1 - d / size[1]), shell.top(x + u, y + v) + h) for u, v in outline])
    for k in (0.93, 0.86, 0.78, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1, 0.03):
        rings.append([(x + u * k, y + v * k, shell.top(x + u * k, y + v * k) + lift) for u, v in outline])
    s.loft(name, rings, skin, sharp=50)


def shoulders(half: list, skin, *, z: float = 2.55, r: float = 0.55, back: float = 0.12) -> None:
    """Schultertasten an der Oberkante"""
    for side in (-1, 1):
        path = s.spline([(side * x, y + back, z) for x, y in half], 12)
        s.sweep("Schulter", path, lambda t: s.slab(r, 0.95, 0.4, 8) * max(0.12, 1 - abs(2 * t - 1) ** 3.5) ** 0.5, skin, up=(0, 0, 1))


def pad_scene(to=(0, -1.1, 2.2), size: float = 16.6) -> None:
    """Fast von vorn, wie auf einem Produktfoto, mit hellerem Licht für die dunklen Gehäuse"""
    k = size / 12
    s.floor(0)
    s.lamp("Haupt", (-13 * k, 8 * k, 24 * k), (0, 0, 0), (20 * k, 14 * k), 13000 * k * k)
    s.lamp("Hinten", (3 * k, 28 * k, 13 * k), (0, 0, 0), (32 * k, 7 * k), 15000 * k * k, (0.62, 0.82, 1))
    s.lamp("Rechts", (28 * k, -8 * k, 10 * k), (0, 0, 0), (6 * k, 26 * k), 8000 * k * k, (0.62, 0.82, 1))
    s.lamp("Vorn", (-10 * k, -26 * k, 14 * k), (0, 0, 1), (22 * k, 5 * k), 2600 * k * k)
    s.camera((to[0] - 4.5 * k, to[1] - 21 * k, to[2] + 43 * k), to, lens=116)


# ---- Gamepads ----

def xbox() -> None:
    shell = Shell([(0, 3.45), (2.2, 3.55), (4.2, 3.6), (5.7, 3.0), (6.7, 1.5), (7.25, -0.6), (7.65, -3.0), (7.5, -4.9), (6.7, -5.85), (5.6, -5.6), (4.65, -4.3), (3.75, -3.05), (2.6, -2.5),
                   (1.2, -2.4), (0, -2.4)])
    body = s.skin("Gehäuse", (0.0165, 0.017, 0.018), 0.5, grain=(70, 0.0012))
    shell.build("Gehäuse", body, holes=[(-4.35, 1.35, 1.32, 0.3), (2.15, -1.05, 1.32, 0.3), (-2.15, -1.05, 1.28, 0.16)], grooves=[[(-6.4, 2.7), (-3.4, 2.75), (0, 2.6), (3.4, 2.75), (6.4, 2.7)]])
    black, gloss = s.skin("Stick", BLACK, 0.6, grain=(80, 0.002)), s.skin("Glanz", (0.007, 0.007, 0.0075), 0.16, coat=0.8)
    shoulders([(1.5, 3.45), (3.2, 3.6), (4.7, 3.45), (6.0, 2.6)], gloss)
    s.sweep("Brücke", s.spline([(-1.6, 3.5, 2.7), (0, 3.45, 2.75), (1.6, 3.5, 2.7)], 8), lambda t: s.slab(0.55, 0.6, 0.3, 8), gloss, up=(0, 0, 1))
    thumbstick(shell, -4.35, 1.35, 0.92, black)
    thumbstick(shell, 2.15, -1.05, 0.92, black)
    dish = shell.top(-2.15, -1.05) - 0.16
    s.lathe("Teller", [(1.16 * math.sin(t), 0.42 - 0.34 * math.cos(t)) for t in np.linspace(0.01, 1.5, 14)] + [(1.2, 0.3), (1.2, -0.2)], s.skin("Teller", (0.014, 0.014, 0.0155), 0.3),
            place=standing(-2.15, -1.05, dish, (0, 0, 1)), turns=120, caps=False)
    outer = shell.top
    shell.top = lambda x, y: dish + 0.12 if math.hypot(x + 2.15, y + 1.05) < 1.3 else outer(x, y)
    cross(shell, -2.15, -1.05, 1.0, 0.66, s.skin("Kreuz", (0.014, 0.014, 0.0155), 0.28, coat=0.3), 0.36)
    shell.top = outer
    for text, dx, dy, colour in (("A", 0, -0.92, (0.10, 0.50, 0.10)), ("B", 0.92, 0, (0.55, 0.03, 0.03)), ("X", -0.92, 0, (0.03, 0.16, 0.60)), ("Y", 0, 0.92, (0.62, 0.40, 0.02))):
        button(shell, 4.45 + dx, 1.35 + dy, 0.5, None, text=text, colour=colour, ground=(0.008, 0.008, 0.009), rough=0.15, size=1.15)
    button(shell, 0, 2.05, 0.52, s.skin("Mitte", (0.42, 0.43, 0.45), 0.35), lift=0.1)
    for x, y in ((-1.05, 1.1), (1.05, 1.1), (0, 0.55)):
        button(shell, x, y, 0.24, gloss, lift=0.12)
    pad_scene()


def dualsense() -> None:
    shell = Shell([(0, 3.3), (2.7, 3.35), (4.2, 3.75), (5.7, 3.6), (6.9, 2.6), (7.6, 0.5), (8.0, -2.2), (7.9, -4.8), (7.1, -6.2), (6.05, -6.1), (5.2, -4.8), (4.45, -3.1), (3.5, -2.3),
                   (2.0, -2.05), (0, -2.0)], drop=1.7)
    middle = [(-2.7, 4), (-2.68, 2.2), (-2.62, 0.9), (-3.4, 0.55), (-3.95, -0.4), (-3.95, -1.5), (-3.3, -3.4)]
    ink = mask("ds", lambda area, line: area([*[tuple(p) for p in s.spline(middle, 20)], *[(-x, y) for x, y in s.spline(middle, 20)[::-1]]]))
    body = s.skin("Gehäuse", (0.70, 0.71, 0.73), 0.42, grain=(80, 0.0007), picture=ink | {"colour": (0.0125, 0.0128, 0.0138), "rough": 0.45})
    shell.build("Gehäuse", body, holes=[(-2.6, -0.95, 1.22, 0.22), (2.6, -0.95, 1.22, 0.22)], grooves=[middle, [(-x, y) for x, y in middle]])
    white, black = s.skin("Weiß", (0.66, 0.67, 0.69), 0.3, coat=0.3), s.skin("Stick", (0.012, 0.012, 0.013), 0.6, grain=(80, 0.002))
    touch = np.array(s.rounded([(0, 1.25), (2.72, 1.25), (2.42, -1.2), (-2.42, -1.2), (-2.72, 1.25), (0, 1.25)], 0.45, 10))[:-1]
    patch(shell, "Lichtkante", touch * (1.035, 1.03), (0, 2.0), s.skin("light", (0.40, 0.42, 0.46), 0.4), 0.02)
    patch(shell, "Touchpad", touch, (0, 2.0), s.skin("Touchpad", (0.68, 0.69, 0.71), 0.5, grain=(60, 0.0015)), 0.09)
    shoulders([(3.4, 3.55), (4.6, 3.65), (5.8, 3.2), (6.4, 2.7)], black, r=0.5)
    for x in (-2.6, 2.6):
        thumbstick(shell, x, -0.95, 0.93, black)
    clear = (0.60, 0.61, 0.63)
    for text, dx, dy in (("✕", 0, -0.95), ("○", 0.95, 0), ("□", -0.95, 0), ("△", 0, 0.95)):
        button(shell, 5.25 + dx, 1.45 + dy, 0.46, None, text=text, colour=(0.16, 0.165, 0.175), ground=clear, rough=0.18, size=1.25)
    for turn in range(4):  # vier einzelne Pfeiltasten
        a = math.pi / 2 * turn
        arrow = np.array(s.rounded([(0.28, 0), (0.62, 0.36), (1.18, 0.36), (1.18, -0.36), (0.62, -0.36), (0.28, 0)], 0.12, 5))[:-1]
        middle_x, middle_y = 0.78 * math.cos(a), 0.78 * math.sin(a)
        turned = np.array([((u - 0.78) * math.cos(a) - v * math.sin(a), (u - 0.78) * math.sin(a) + v * math.cos(a)) for u, v in arrow])
        patch(shell, "Pfeil", turned, (-5.25 + middle_x, 1.45 + middle_y), white, 0.2)
    for side in (-1, 1):
        patch(shell, "Pille", np.array([(u * math.cos(side * 0.2) - v * math.sin(side * 0.2), u * math.sin(side * 0.2) + v * math.cos(side * 0.2)) for u, v in s.slab(0.14, 0.36, 0.14)]),
              (side * 3.52, 2.75), white, 0.1)
    patch(shell, "Mitte", s.slab(0.62, 0.36, 0.2), (0, -0.55), s.skin("Knopf", (0.035, 0.036, 0.04), 0.3), 0.1)
    patch(shell, "Stumm", s.slab(0.42, 0.1, 0.09), (0, -1.3), s.skin("Stumm", (0.03, 0.03, 0.034), 0.3), 0.08)
    pad_scene((0, -1.35, 2.2))


def dualshock() -> None:
    shell = Shell([(0, 3.2), (2.6, 3.25), (3.7, 3.6), (5.7, 3.6), (6.8, 2.8), (7.35, 0.8), (7.85, -2.4), (7.85, -4.8), (7.0, -5.8), (6.05, -5.5), (5.3, -3.9), (4.6, -2.7), (3.6, -2.45), (2.4, -2.3),
                   (1.5, -1.75), (0, -1.65)], drop=1.5)
    body = s.skin("Gehäuse", (0.0125, 0.0127, 0.0138), 0.52, grain=(80, 0.001))
    shell.build("Gehäuse", body, holes=[(-2.55, -1.15, 1.25, 0.14), (2.55, -1.15, 1.25, 0.14), (-5.05, 1.3, 1.7, 0.09), (5.05, 1.3, 1.7, 0.09)])
    black, gloss = s.skin("Stick", BLACK, 0.6, grain=(80, 0.002)), s.skin("Tasten", (0.010, 0.010, 0.011), 0.3, coat=0.3)
    touch = s.slab(2.45, 1.3, 0.3, 10)
    patch(shell, "Lichtkante", s.slab(1.5, 0.09, 0.08, 6), (0, 2.95), s.skin("light", (0.40, 0.42, 0.46), 0.4), 0.06)
    patch(shell, "Touchpad", touch, (0, 1.5), s.skin("Touchpad", (0.011, 0.011, 0.012), 0.4, grain=(45, 0.002)), 0.06)
    shoulders([(3.6, 3.45), (4.7, 3.55), (5.7, 3.35), (6.2, 2.9)], gloss, r=0.5)
    for x in (-2.55, 2.55):
        thumbstick(shell, x, -1.15, 0.93, black)
    for text, dx, dy, colour in (("✕", 0, -0.95, (0.16, 0.27, 0.62)), ("○", 0.95, 0, (0.62, 0.08, 0.08)), ("□", -0.95, 0, (0.55, 0.18, 0.40)), ("△", 0, 0.95, (0.05, 0.42, 0.30))):
        button(shell, 5.05 + dx, 1.3 + dy, 0.48, None, text=text, colour=colour, ground=(0.010, 0.010, 0.011), rough=0.3, size=1.2)
    for turn in range(4):
        a = math.pi / 2 * turn
        arrow = np.array(s.rounded([(0.26, 0), (0.6, 0.38), (1.2, 0.38), (1.2, -0.38), (0.6, -0.38), (0.26, 0)], 0.1, 5))[:-1]
        turned = np.array([((u - 0.78) * math.cos(a) - v * math.sin(a), (u - 0.78) * math.sin(a) + v * math.cos(a)) for u, v in arrow])
        patch(shell, "Pfeil", turned, (-5.05 + 0.78 * math.cos(a), 1.3 + 0.78 * math.sin(a)), gloss, 0.2)
    for side in (-1, 1):
        patch(shell, "Pille", s.slab(0.13, 0.32, 0.12), (side * 3.0, 2.35), gloss, 0.1)
    button(shell, 0, -0.75, 0.42, gloss, lift=0.08)
    for y in (0.0, -0.18):
        for x in (-0.5, -0.25, 0, 0.25, 0.5):
            button(shell, x, y - 0.05, 0.045, s.skin("Loch", DARK, 0.9), lift=0.012)
    pad_scene((0, -1.2, 2.2))


def switchpro() -> None:
    shell = Shell([(0, 3.55), (2.5, 3.65), (5.0, 3.45), (6.7, 2.4), (7.4, 0.4), (7.65, -2.4), (7.4, -4.9), (6.5, -5.95), (5.4, -5.5), (4.5, -4.0), (3.5, -2.95), (2.2, -2.6), (0, -2.55)], drop=1.5)
    line = [(-6.2, 3.2), (-5.5, 0.6), (-5.0, -1.4), (-4.4, -3.2), (-3.9, -4.6)]
    ink = mask("sp", lambda area, _: area([*[tuple(p) for p in s.spline(line, 20)], *[(-x, y) for x, y in s.spline(line, 20)[::-1]]]))
    body = s.skin("Griffe", (0.0115, 0.0117, 0.0125), 0.7, grain=(90, 0.0022), picture=ink | {"colour": (0.021, 0.0215, 0.023), "rough": 0.25})
    shell.build("Gehäuse", body, holes=[(-4.45, 1.35, 1.3, 0.28), (2.35, -0.95, 1.3, 0.28)], grooves=[line, [(-x, y) for x, y in line]])
    black, gloss = s.skin("Stick", BLACK, 0.6, grain=(80, 0.002)), s.skin("Tasten", (0.013, 0.013, 0.0145), 0.4)
    shoulders([(2.0, 3.45), (3.6, 3.5), (5.1, 3.2), (6.1, 2.6)], gloss, r=0.52)
    thumbstick(shell, -4.45, 1.35, 0.95, black)
    thumbstick(shell, 2.35, -0.95, 0.95, black)
    cross(shell, -2.35, -0.95, 1.05, 0.72, gloss, 0.26)
    for text, dx, dy in (("B", 0, -0.95), ("A", 0.95, 0), ("Y", -0.95, 0), ("X", 0, 0.95)):
        button(shell, 4.55 + dx, 1.3 + dy, 0.5, None, text=text, colour=(0.62, 0.63, 0.65), ground=(0.013, 0.013, 0.0145), rough=0.35, size=1.15)
    for text, x in (("−", -2.2), ("+", 2.2)):
        button(shell, x, 2.2, 0.3, None, text=text, colour=(0.62, 0.63, 0.65), ground=(0.013, 0.013, 0.0145), rough=0.35, size=1.4, lift=0.1)
    patch(shell, "Foto", s.slab(0.26, 0.26, 0.05), (-1.15, 1.3), gloss, 0.1)
    button(shell, 1.15, 1.3, 0.3, gloss, lift=0.1)
    pad_scene()


def gamepad() -> None:
    """Für alle übrigen Gamepads: gleich hohe Sticks, helles Gehäuse"""
    shell = Shell([(0, 3.4), (2.4, 3.45), (4.6, 3.5), (6.2, 2.8), (7.0, 1.1), (7.4, -1.2), (7.6, -3.4), (7.2, -5.2), (6.2, -5.7), (5.2, -4.9), (4.5, -3.5), (3.7, -2.7), (2.4, -2.4), (0, -2.35)], drop=1.5)
    shell.build("Gehäuse", s.skin("Gehäuse", (0.105, 0.112, 0.125), 0.45, grain=(80, 0.0009)), holes=[(-2.55, -0.95, 1.28, 0.26), (2.55, -0.95, 1.28, 0.26)],
                grooves=[[(-6.6, 2.4), (-3.4, 2.55), (0, 2.45), (3.4, 2.55), (6.6, 2.4)]])
    black, keys = s.skin("Stick", BLACK, 0.6, grain=(80, 0.002)), s.skin("Tasten", (0.013, 0.0135, 0.015), 0.35, coat=0.2)
    shoulders([(1.9, 3.3), (3.4, 3.4), (4.9, 3.2), (6.0, 2.6)], keys, r=0.52)
    metal = s.skin("Ring", (0.35, 0.36, 0.38), 0.25, metal=1)
    for x in (-2.55, 2.55):
        thumbstick(shell, x, -0.95, 0.92, black, metal)
    cross(shell, -4.85, 1.2, 1.05, 0.68, keys, 0.3)
    for number, (dx, dy) in enumerate(((0, 0.92), (0.92, 0), (0, -0.92), (-0.92, 0))):
        button(shell, 4.85 + dx, 1.2 + dy, 0.48, None, text="1234"[number], colour=(0.6, 0.62, 0.65), ground=(0.013, 0.0135, 0.015), size=1.1)
    for x in (-1.3, 1.3):
        patch(shell, "Pille", s.slab(0.34, 0.15, 0.14), (x, 1.5), keys, 0.1)
    button(shell, 0, 1.55, 0.42, keys, lift=0.1)
    pad_scene()


def stadia() -> None:
    """Weiß mit schwarzen Tasten, unter den Sticks leuchtet es orange hervor"""
    shell = Shell([(0, 3.45), (2.4, 3.45), (4.5, 3.3), (6.1, 2.5), (7.1, 0.9), (7.65, -1.3), (7.85, -3.5), (7.5, -5.3), (6.6, -6.0), (5.6, -5.4), (4.7, -4.0), (3.8, -2.95), (2.6, -2.6), (0, -2.55)],
                  drop=1.4)
    white = s.skin("Gehäuse", (0.72, 0.725, 0.735), 0.42, grain=(80, 0.0007))
    shell.build("Gehäuse", white, holes=[(-2.55, -0.75, 1.3, 0.24), (2.55, -0.75, 1.3, 0.24)])
    black, keys = s.skin("Stick", BLACK, 0.6, grain=(80, 0.002)), s.skin("Tasten", (0.011, 0.011, 0.012), 0.35, coat=0.2)
    orange = s.skin("Orange", (0.85, 0.105, 0.012), 0.45)
    shoulders([(2.0, 3.3), (3.5, 3.3), (4.9, 3.0), (6.0, 2.35)], keys, r=0.52)
    for x in (-2.55, 2.55):
        thumbstick(shell, x, -0.75, 0.93, black, neck=orange)
    cross(shell, -4.75, 1.25, 1.05, 0.68, keys, 0.3)
    for text, dx, dy in (("A", 0, -0.95), ("B", 0.95, 0), ("X", -0.95, 0), ("Y", 0, 0.95)):
        button(shell, 4.75 + dx, 1.25 + dy, 0.49, None, text=text, colour=(0.62, 0.63, 0.65), ground=(0.011, 0.011, 0.012), size=1.1)
    for side in (-1, 1):
        patch(shell, "Pille", s.slab(0.36, 0.17, 0.16), (side * 1.75, 2.3), keys, 0.1)
        button(shell, side * 1.25, 1.35, 0.27, keys, lift=0.1)
    button(shell, 0, -0.75, 0.46, keys, lift=0.12)
    pad_scene((0, -1.3, 2.2))


def steam() -> None:
    """Zwei runde Trackpads, ein Stick"""
    shell = Shell([(0, 3.1), (2.0, 3.3), (4.3, 3.9), (6.2, 3.5), (7.4, 1.9), (7.8, -0.6), (7.7, -3.6), (7.2, -5.6), (6.2, -6.2), (5.3, -5.3), (4.6, -3.9), (3.4, -3.2), (1.6, -2.9), (0, -2.85)], drop=1.3)
    shell.build("Gehäuse", s.skin("Gehäuse", (0.0135, 0.0137, 0.015), 0.5, grain=(80, 0.0012)), holes=[(-4.4, 1.1, 2.15, 0.12), (4.4, 1.1, 2.15, 0.12), (-2.0, -1.55, 1.2, 0.24)])
    black, keys = s.skin("Stick", BLACK, 0.6, grain=(80, 0.002)), s.skin("Tasten", (0.013, 0.0135, 0.015), 0.35, coat=0.2)
    shoulders([(2.0, 3.3), (3.6, 3.65), (5.2, 3.65), (6.6, 2.8)], keys, r=0.5)
    dish = s.skin("Fläche", (0.018, 0.0185, 0.02), 0.42, grain=(60, 0.0014))
    for x in (-4.4, 4.4):
        place = standing(x, 1.1, shell.top(x, 1.1) - 0.1, shell.lean(x, 1.1))
        s.lathe("Trackpad", [(2.0 * math.sin(t), 0.30 - 0.30 * math.cos(t)) for t in np.linspace(0.01, 1.45, 18)] + [(2.06, 0.24), (2.06, -0.2)], dish, place=place, turns=140, caps=False)
    s.lathe("Kreis", s.rounded([(1.0, 0.06), (1.08, 0.13), (1.16, 0.06)], 0.02), dish, place=standing(-4.4, 1.1, shell.top(-4.4, 1.1) - 0.08, shell.lean(-4.4, 1.1)), turns=100, caps=False)
    thumbstick(shell, -2.0, -1.55, 0.85, black)
    for text, dx, dy, colour in (("A", 0, -0.72, (0.12, 0.42, 0.10)), ("B", 0.72, 0, (0.55, 0.05, 0.04)), ("X", -0.72, 0, (0.05, 0.18, 0.55)), ("Y", 0, 0.72, (0.58, 0.40, 0.04))):
        button(shell, 2.0 + dx, -1.55 + dy, 0.36, None, text=text, colour=colour, size=1.2)
    button(shell, 0, 0.7, 0.55, s.skin("Mitte", (0.30, 0.31, 0.33), 0.3, metal=1), lift=0.08)
    for x in (-1.35, 1.35):
        patch(shell, "Pille", s.slab(0.36, 0.15, 0.14), (x, 0.7), keys, 0.1)
    pad_scene((0, -1.2, 2.2))


def retro() -> None:
    """Flacher Controller der 16-Bit-Zeit"""
    t = np.linspace(0, 2 * math.pi, 40, endpoint=False)
    left = [(-4.0 + 3.1 * math.cos(a), 3.1 * math.sin(a)) for a in np.linspace(math.radians(52), math.radians(308), 26)]
    outline = [*left, (-0.7, -2.15), (0.7, -2.15), *[(-x, y) for x, y in left[::-1]], (0.7, 2.15), (-0.7, 2.15)]
    shell = Shell(outline, thick=0.75, edge=0.75, power=2.4, drop=0, mirror=False)
    shell.base[:] = 1.0
    shell.height = shell.base + shell.thick * np.clip(1 - shell.rim**shell.power, 0, 1) ** (1 / shell.power)
    disc = [(4.05 + 2.55 * math.cos(a), 2.55 * math.sin(a)) for a in t]
    body = s.skin("Gehäuse", (0.50, 0.50, 0.51), 0.45, grain=(80, 0.0008), picture=mask("re", lambda area, _: area(disc)) | {"colour": (0.21, 0.21, 0.225), "rough": 0.5})
    shell.build("Gehäuse", body, holes=[(-4.05, 0, 1.75, 0.08)])
    dark = s.skin("Kreuz", (0.030, 0.030, 0.034), 0.4)
    cross(shell, -4.05, 0, 1.3, 0.86, dark, 0.34)
    for x, y, colour in ((0, -1.15, (0.55, 0.42, 0.03)), (1.15, 0, (0.50, 0.03, 0.04)), (-1.15, 0, (0.03, 0.30, 0.12)), (0, 1.15, (0.05, 0.10, 0.45))):
        button(shell, 4.05 + x, y, 0.56, s.skin("Taste", colour, 0.28, coat=0.4), lift=0.28)
    for x in (-0.75, 0.55):
        lean = np.array([(u * math.cos(0.7) - v * math.sin(0.7), u * math.sin(0.7) + v * math.cos(0.7)) for u, v in s.slab(0.5, 0.17, 0.16)])
        patch(shell, "Pille", lean, (x, -0.35), dark, 0.18)
    for side in (-1, 1):
        s.sweep("Schulter", s.spline([(side * 2.2, 2.55, 1.0), (side * 4.0, 3.15, 1.0), (side * 5.8, 2.6, 1.0)], 12), lambda t: s.slab(0.36, 0.42, 0.18, 6) * max(0.12, 1 - abs(2 * t - 1) ** 3.5) ** 0.5, dark, up=(0, 0, 1))
    pad_scene((0, 0, 0.8), 15.8)


def joycon() -> None:
    """Zwei schmale Hälften in Rot und Blau"""
    black = s.skin("Stick", BLACK, 0.6, grain=(80, 0.002))
    keys = s.skin("Tasten", (0.013, 0.0135, 0.015), 0.4)
    for side, colour in ((-1, (0.02, 0.30, 0.52)), (1, (0.62, 0.045, 0.045))):
        x0 = side * 3.0
        inner, outer = x0 - side * 1.65, x0 + side * 1.65
        arc = [(outer - side * 1.7 * (1 - math.sin(a)), 4.95 - 1.7 * (1 - math.cos(a))) for a in np.linspace(0, math.pi / 2, 8)]
        outline = [(inner, 4.95), *arc, *[(outer, y) for y in (2, 0, -2)], *[(x, -y) for x, y in arc[::-1]], (inner, -4.95), *[(inner, y) for y in (-4.4, -3, -1, 1, 3, 4.4)]]
        shell = Shell([tuple(p) for p in outline], thick=0.8, edge=0.55, power=2.6, drop=0, mirror=False)
        shell.base[:] = 1.0
        shell.height = shell.base + shell.thick * np.clip(1 - shell.rim**shell.power, 0, 1) ** (1 / shell.power)
        stick, group = (2.2, -0.7) if side < 0 else (-0.9, 2.0)
        shell.build("Gehäuse", s.skin(f"Schale {side}", colour, 0.45, grain=(80, 0.0008)), holes=[(x0, stick, 0.98, 0.25)])
        thumbstick(shell, x0, stick, 0.74, black, height=0.6)
        for text, dx, dy in (("X", 0, 0.72), ("A", 0.72, 0), ("B", 0, -0.72), ("Y", -0.72, 0)):
            button(shell, x0 + dx, group + dy, 0.35, keys if side < 0 else None, text="" if side < 0 else text, colour=(0.6, 0.6, 0.62), size=1.15, lift=0.16)
        patch(shell, "Zeichen", s.slab(0.27, 0.07, 0.03), (x0 - side * 0.95, 3.75), keys, 0.1)
        if side > 0:
            patch(shell, "Zeichen", s.slab(0.07, 0.27, 0.03), (x0 - side * 0.95, 3.75), keys, 0.1)
            button(shell, x0, -2.9, 0.3, keys, lift=0.1)
        else:
            patch(shell, "Foto", s.slab(0.25, 0.25, 0.05), (x0 + 0.5, -2.7), keys, 0.1)
        s.mesh("Schiene", [(inner - side * d, y, z) for d in (0, 0.22) for y in (-4.6, 4.6) for z in (0.7, 1.3)],
               [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], s.skin("Metall", (0.05, 0.05, 0.055), 0.35, metal=1), bevel=0.04)
        s.sweep("Schulter", s.spline([(x0 - side * 1.0, 5.0, 1.1), (x0 + side * 0.4, 4.95, 1.1), (x0 + side * 1.35, 4.1, 1.1)], 12), lambda t: s.slab(0.3, 0.32, 0.15, 6) * max(0.12, 1 - abs(2 * t - 1) ** 3.5) ** 0.5, keys, up=(0, 0, 1))
    pad_scene((0, -0.2, 1), 12.6)


# ---- Stick, Schub, Lenkrad ----

def block(name: str, w: float, d: float, h: float, skin, middle=(0, 0), z: float = 0, r: float = 0.8, top: float = 0.35, slope: float = 0) -> None:
    """Gehäuse mit runden Ecken; ``slope`` zieht die Oberseite ein"""
    plate(name, s.slab(w, d, r, 14), [(0.25, z + 0.02), (0, z + 0.25), (slope * 0.7, z + h - top), (slope + top * 0.3, z + h - top * 0.25), (slope + top, z + h)], skin, middle)


def grip(origin, height: float, skin, trim, red, *, lean=(0, 0.6), size: float = 1.0) -> None:
    """Knüppel mit Daumenplatte, Hutschalter und Abzug"""
    x, y, z = origin
    path = s.spline([(x, y, z), (x, y + 0.1 * lean[1], z + height * 0.22), (x + lean[0] * 0.2, y - 0.35 * lean[1], z + height * 0.5), (x + lean[0] * 0.5, y + 0.15 * lean[1], z + height * 0.75),
                     (x + lean[0], y + lean[1], z + height)], 16)

    def section(t):
        wide = np.interp(t, (0, 0.06, 0.18, 0.42, 0.62, 0.8, 0.93, 1), (1.9, 1.75, 1.25, 1.45, 1.35, 1.6, 1.65, 1.2)) * size
        deep = np.interp(t, (0, 0.06, 0.18, 0.42, 0.62, 0.8, 0.93, 1), (2.1, 1.95, 1.6, 1.9, 1.7, 2.0, 2.0, 1.5)) * size
        a = np.linspace(0, 2 * math.pi, 48, endpoint=False)
        ripple = 0.07 * np.clip(np.sin((t - 0.2) * 38), 0, 1) * (0.2 < t < 0.6)  # Mulden für die Finger auf der Rückseite
        return np.column_stack((np.sign(np.cos(a)) * np.abs(np.cos(a)) ** 0.85 * wide, np.sin(a) * deep * (1 - ripple * (np.sin(a) > 0))))
    s.sweep("Griff", path, section, skin, up=(1, 0, 0), soft=1)
    head = path[-1]
    face = standing(head[0], head[1] - 0.75 * size, head[2] - 0.35 * size, (0, -0.62, 1))
    s.lathe("Platte", s.rounded([(0, -0.5), (1.45 * size, -0.5), (1.5 * size, 0.1), (1.25 * size, 0.38), (0, 0.42)], 0.18), trim, place=face, turns=90, squash=0.95)
    spot = np.array(face(0, 0, 0.36))
    up = np.array((0, -0.62, 1)) / np.linalg.norm((0, -0.62, 1))
    over = np.array(face(0, 1, 0)) - np.array(face(0, 0, 0))
    black = s.skin("Hut", BLACK, 0.5)
    for u, v, r, h, material in ((-0.62, 0.35, 0.34, 0.45, black), (0.62, 0.35, 0.34, 0.45, black), (0, -0.55, 0.36, 0.22, red), (0, 0.72, 0.24, 0.3, black)):
        where = spot + np.array((u, 0, 0)) * size + over * v * size
        s.lathe("Schalter", s.rounded([(0, -0.2), (r * size, -0.2), (r * size, h * 0.8), (r * 0.7 * size, h), (0, h - 0.05)], 0.05), material, place=standing(*where, up), turns=60)
    trigger = path[int(len(path) * 0.72)]
    s.sweep("Abzug", s.spline([trigger + (1.1 * size, 0.4, 0.5), trigger + (1.75 * size, 0.7, -0.3), trigger + (1.6 * size, 0.5, -1.3)], 8), lambda t: s.slab(0.2, 0.42, 0.15), red, up=(0, 1, 0))


def bellows(x: float, y: float, z: float, r: float, skin) -> None:
    """Faltenbalg am Fuß des Knüppels"""
    profile = []
    for i in range(5):
        k = 1 - 0.12 * i
        profile += [(r * k, i * 0.32), (r * (k - 0.17), i * 0.32 + 0.17)]
    s.lathe("Balg", [(r * 1.02, -0.2), *profile, (r * 0.4, 1.65), (0.01, 1.65)], skin, place=lambda a, b, h: (x + a, y + b, z + h), turns=100, caps=False)


def _tints():
    return (s.skin("Gehäuse", (0.0125, 0.0127, 0.0138), 0.5, grain=(70, 0.0012)), s.skin("Griff", (0.0145, 0.0148, 0.016), 0.55, grain=(90, 0.0016)),
            s.skin("Platte", (0.020, 0.0205, 0.022), 0.38), s.skin("Rot", (0.48, 0.02, 0.02), 0.3, coat=0.4), s.skin("Metall", (0.32, 0.33, 0.35), 0.28, metal=1),
            s.skin("Gummi", (0.008, 0.008, 0.009), 0.75))


def joystick() -> None:
    body, hand, trim, red, metal, rubber = _tints()
    block("Fuß", 6.4, 6.0, 2.6, body, r=1.8, slope=0.9)
    s.lathe("Ring", s.rounded([(2.6, 2.5), (2.9, 2.5), (2.9, 2.85), (2.5, 2.9)], 0.05), metal, place=lambda a, b, h: (a, 0.4 + b, h), turns=120, caps=False)
    bellows(0, 0.4, 2.65, 2.45, rubber)
    grip((0, 0.4, 3.9), 12.4, hand, trim, red, lean=(0, 0.8), size=1.12)
    for x, y in ((-4.1, -3.7), (-2.75, -4.0), (2.75, -4.0), (4.1, -3.7)):
        s.lathe("Taste", s.rounded([(0, 2.3), (0.46, 2.3), (0.46, 2.75), (0, 2.8)], 0.08), trim, place=lambda a, b, h, x=x, y=y: (x + a, y + b, h), turns=60)
    block("Schieber", 0.35, 0.85, 0.75, metal, (-4.5, 0.6), 2.2, r=0.12, top=0.1)
    scene(19.5, 0.62, 1.5, 112, (0, 0, 7.6))


def _throttle(x: float, body, hand, trim, red, metal, handles: int = 2) -> None:
    block("Fuß", 4.4, 5.6, 3.0, body, (x, 0), r=0.9, slope=0.5)
    for i in range(handles):
        off = x + (i - (handles - 1) / 2) * 3.0
        block("Schlitz", 0.22, 3.6, 0.12, s.skin("Schlitz", DARK, 0.8), (off, 0.6), 2.95, r=0.1, top=0.03)
        s.sweep("Arm", s.spline([(off, 0.9, 2.6), (off, 1.6, 5.2), (off, 1.9, 7.2)], 10), lambda _: s.slab(0.28, 0.75, 0.12), metal, up=(1, 0, 0))
        path = np.array([(off + t * 2.7 - 1.35, 1.9, 8.1) for t in np.linspace(0, 1, 24)])
        s.sweep("Hebel", path, lambda t: s.slab(1.25 - 0.35 * (2 * t - 1) ** 6, 1.05 - 0.3 * (2 * t - 1) ** 6, 0.75, 8), hand, up=(0, 1, 0), soft=1)
        for k, material in ((-0.6, trim), (0.6, red if i else trim)):
            s.lathe("Taste", s.rounded([(0, 0), (0.32, 0), (0.32, 0.32), (0, 0.36)], 0.06), material, place=standing(off + k, 1.0, 8.75, (0, -0.7, 1)), turns=50)
    for i in range(4):
        for row in (-4.3, -3.2):
            s.lathe("Schalter", s.rounded([(0, 2.7), (0.28, 2.7), (0.17, 3.1), (0.15, 3.65), (0, 3.7)], 0.05), metal, place=lambda a, b, h, i=i, row=row: (x - 2.7 + i * 1.8 + a, row + b + (h - 2.7) * 0.25, h), turns=40)


def throttle() -> None:
    body, hand, trim, red, metal, _ = _tints()
    _throttle(0, body, hand, trim, red, metal)
    scene(16, 0.85, 1.4, 112, (0, 0, 4.4))


def hotas() -> None:
    body, hand, trim, red, metal, rubber = _tints()
    _throttle(-6.0, body, hand, trim, red, metal)
    block("Fuß", 5.0, 5.4, 2.4, body, (5.8, 0), r=1.4, slope=0.7)
    bellows(5.8, 0.3, 2.4, 2.1, rubber)
    grip((5.8, 0.3, 3.5), 10.6, hand, trim, red, lean=(0, 0.7), size=0.98)
    scene(23, 0.7, 1.4, 112, (0, 0, 6.2))


def wheel() -> None:
    """Dreispeichen-Lenkrad auf seinem Fuß, von vorn"""
    leather = s.skin("Leder", (0.0115, 0.0115, 0.012), 0.6, grain=(26, 0.008))
    body, _, trim, red, metal, _ = _tints()
    steel = s.skin("Speiche", (0.20, 0.205, 0.215), 0.32, metal=1, grain=(70, 0.0008))
    stripe = s.skin("Marke", (0.02, 0.16, 0.55), 0.5)
    tilt = math.radians(18)

    def tilted(x, y, d):  # Ebene des Lenkrads: y nach oben, d zum Betrachter
        return (x, -d * math.cos(tilt) + y * math.sin(tilt) - 6, 15 + y * math.cos(tilt) + d * math.sin(tilt))
    a = np.linspace(0, 2 * math.pi, 200, endpoint=False)
    rings = []
    for t in a:
        flat = 1 - 0.05 * max(0, -math.sin(t)) ** 8  # unten leicht abgeflacht
        grip_ = 1.52 + 0.16 * (abs(math.cos(t)) ** 6) + 0.12 * math.exp(-((abs(t - math.pi / 2) % math.pi - 0.95) / 0.12) ** 2)
        rings.append([tilted((13.2 * flat + 0.9 * grip_ * math.cos(b)) * math.cos(t), (13.2 * flat + 0.9 * grip_ * math.cos(b)) * math.sin(t), 0.95 * grip_ * math.sin(b)) for b in np.linspace(0, 2 * math.pi, 30, endpoint=False)])
    s.loft("Kranz", rings, leather, caps=False, closed=True)
    rings = []
    for t in np.linspace(math.pi / 2 - 0.06, math.pi / 2 + 0.06, 8):
        rings.append([tilted((13.2 + 1.48 * math.cos(b)) * math.cos(t), (13.2 + 1.48 * math.cos(b)) * math.sin(t), 1.55 * math.sin(b)) for b in np.linspace(0, 2 * math.pi, 40, endpoint=False)])
    s.loft("Marke", rings, stripe)

    def panel(name, outline, layers, skin):
        s.loft(name, [[tilted(x * k, y * k, d) for x, y in outline] for k, d in layers], skin, sharp=35)
    for angle in (0, math.pi, -math.pi / 2):
        wide = 2.1 if angle > -1 else 1.5
        shape = np.array(s.rounded([(3.0, wide * 1.35), (7.5, wide), (12.6, wide * 1.1), (12.6, -wide * 1.1), (7.5, -wide), (3.0, -wide * 1.35)], 0.3, 6))
        turned = [(x * math.cos(angle) - y * math.sin(angle), x * math.sin(angle) + y * math.cos(angle)) for x, y in shape]
        s.loft("Speiche", [[tilted(x, y, d) for x, y in turned] for d in (-0.5, 0.05)], steel, bevel=0.08)
        for r in (9.7,) if angle > -1 else (7.4, 9.6):
            hole = [(r * math.cos(angle) + 0.75 * math.cos(b), r * math.sin(angle) + 0.75 * math.sin(b)) for b in np.linspace(0, 2 * math.pi, 40, endpoint=False)]
            s.loft("Loch", [[tilted(x, y, d) for x, y in hole] for d in (0, 0.075)], s.skin("Loch", DARK, 0.8))
    hub = s.slab(5.4, 4.6, 2.4, 14) * (1, 1)
    panel("Nabe", hub, [(1, -0.8), (1, 0.7), (0.965, 1.1), (0.9, 1.25)], body)
    s.lathe("Hupe", s.rounded([(0, 1.1), (2.35, 1.1), (2.35, 1.5), (2.0, 1.72), (0, 1.8)], 0.15), trim, place=tilted, turns=110)
    s.lathe("Zierring", s.rounded([(2.35, 1.1), (2.55, 1.2), (2.55, 1.5), (2.35, 1.55)], 0.04), metal, place=tilted, turns=110, caps=False)
    for side in (-1, 1):
        for k, (dx, dy) in enumerate(((0, 0.85), (0.85, 0), (0, -0.85), (-0.85, 0))):
            colour = ((0.05, 0.42, 0.30), (0.62, 0.08, 0.08), (0.16, 0.27, 0.62), (0.55, 0.18, 0.40))[k] if side > 0 else (0.03, 0.03, 0.034)
            s.lathe("Taste", s.rounded([(0, 1.1), (0.4, 1.1), (0.4, 1.55), (0, 1.62)], 0.06), s.skin("Taste", colour, 0.3, coat=0.4),
                    place=lambda a, b, h, x=side * 3.75 + dx, y=1.2 + dy: tilted(x + a, y + b, h), turns=50)
        s.lathe("Taste", s.rounded([(0, 1.1), (0.42, 1.1), (0.42, 1.5), (0, 1.55)], 0.06), red if side > 0 else trim, place=lambda a, b, h, x=side * 3.1: tilted(x + a, -2.4 + b, h), turns=50)
        paddle = np.array(s.rounded([(4.2, -1.6), (9.6, -0.6), (10.4, 2.2), (9.4, 4.3), (4.4, 2.6), (4.2, -1.6)], 0.5, 6))[:-1]
        s.loft("Wippe", [[tilted(side * x, y, d) for x, y in paddle] for d in (-1.9, -1.65)], steel, bevel=0.06)
    s.lathe("Säule", s.rounded([(0, -6.5), (4.4, -6.5), (4.2, -2.6), (3.0, -1.8), (3.0, -0.6), (0, -0.6)], 0.4), body, place=tilted, turns=100)
    block("Gehäuse", 9.6, 5.6, 15.5, body, (0, 3.5), 0, r=2.6, top=2.2, slope=1.4)
    s.floor(0)
    k = 33 / 12
    s.lamp("Haupt", (-14 * k, -16 * k, 22 * k), (0, 0, 12), (20 * k, 14 * k), 9500 * k * k)
    s.lamp("Hinten", (4 * k, 24 * k, 18 * k), (0, 0, 14), (30 * k, 8 * k), 11000 * k * k, (0.62, 0.82, 1))
    s.lamp("Rechts", (28 * k, -10 * k, 10 * k), (0, 0, 12), (6 * k, 24 * k), 7000 * k * k, (0.62, 0.82, 1))
    s.camera((-26, -128, 44), (0, -3, 14.2), lens=121)


def pedals() -> None:
    body, _, _, _, metal, rubber = _tints()
    steel = s.skin("Pedal", (0.33, 0.335, 0.35), 0.3, metal=1, grain=(70, 0.0008))
    block("Platte", 14.5, 10.5, 1.4, body, r=1.6, slope=0.4)
    block("Matte", 12.8, 3.6, 0.12, rubber, (0, -5.9), 1.38, r=0.8, top=0.04)
    for i in range(9):
        block("Rippe", 0.16, 3.0, 0.16, rubber, (-10.4 + i * 2.6, -5.9), 1.46, r=0.1, top=0.05)
    block("Gehäuse", 13.2, 2.6, 6.2, body, (0, 7.0), 1.0, r=1.4, slope=0.8, top=0.8)
    for x, wide, long in ((-7.6, 2.0, 3.6), (0, 2.3, 3.6), (7.6, 1.8, 4.8)):
        s.sweep("Arm", s.spline([(x, 6.0, 3.6), (x, 3.6, 4.6), (x, 1.6, 6.6)], 10), lambda _: s.slab(0.45, 0.65, 0.15), metal, up=(1, 0, 0))
        up = np.array((0, 0.55, 0.84))
        out = np.array((0, -0.84, 0.55))
        middle = np.array((x, 1.2, 6.8))
        outline = s.slab(wide, long, 0.5, 10)
        s.loft("Trittfläche", [[tuple(middle + (u * k, 0, 0) + up * v * k + out * d) for u, v in outline] for k, d in ((1, 0), (1, 0.35), (0.97, 0.45))], steel, sharp=35)
        for row in range(int(long * 2 / 1.25)):
            for column in (-1, 0, 1):
                spot = middle + (column * wide * 0.56, 0, 0) + up * ((row + 0.5) * 1.25 - long + 0.1) + out * 0.42
                s.lathe("Noppe", s.rounded([(0, 0), (0.36, 0), (0.36, 0.12), (0, 0.16)], 0.04), rubber, place=standing(*spot, out), turns=32)
    scene(33, 0.95, 1.1, 112, (0, 0.8, 3.6))


def yoke() -> None:
    """Steuerhorn eines Flugzeugs"""
    body, hand, trim, red, metal, _ = _tints()
    block("Gehäuse", 9.0, 6.5, 8.5, body, (0, 6), r=1.4, slope=0.8, top=1.0)
    z, y = 8.6, -5.5
    s.lathe("Welle", s.rounded([(0, -0.5), (0.9, -0.5), (0.9, 6), (0, 6)], 0.1), metal, place=lambda a, b, h: (a, y + h, z - 2.4 + b), turns=60)
    s.lathe("Flansch", s.rounded([(0, 5.0), (2.0, 5.0), (1.8, 6), (0, 6)], 0.2), trim, place=lambda a, b, h: (a, y + h, z - 2.4 + b), turns=80)
    path = s.spline([(-9.6, y, z + 4.6), (-9.9, y, z + 2.4), (-9.0, y, z - 0.4), (-6.4, y, z - 2.0), (-3.0, y, z - 2.5), (0, y, z - 2.5), (3.0, y, z - 2.5), (6.4, y, z - 2.0), (9.0, y, z - 0.4), (9.9, y, z + 2.4),
                     (9.6, y, z + 4.6)], 16)
    s.sweep("Horn", path, lambda t: s.slab(*(1.25 + 0.35 * (abs(2 * t - 1) > 0.66),) * 2, 0.95, 8) * (0.95 + 0.3 * math.exp(-((t - 0.5) / 0.14) ** 2)), hand, up=(0, 1, 0), soft=1)
    s.lathe("Mitte", s.rounded([(0, -0.2), (1.5, -0.2), (1.5, 0.5), (0, 0.6)], 0.15), trim, place=lambda a, b, h: (a, y - 1.35 - h, z - 2.5 + b), turns=80)
    for side in (-1, 1):
        face = lambda dx, dz, r, h, skin, side=side: s.lathe("Taste", s.rounded([(0, -0.3), (r, -0.3), (r, h), (0, h + 0.04)], 0.06), skin,
                                                            place=lambda a, b, t: (side * 9.55 + dx + a, y - 1.45 - t, z + 3.6 + dz + b), turns=50)
        face(-0.45, 0.55, 0.36, 0.3, red if side < 0 else trim)
        face(0.45, 0.55, 0.36, 0.3, trim)
        face(0, -0.45, 0.44, 0.4, trim)
    scene(26, 0.6, 1.35, 112, (0, 0, 6.6))


def handbrake() -> None:
    body, _, trim, red, metal, rubber = _tints()
    block("Platte", 4.2, 8.5, 0.9, metal, r=0.8, top=0.1)
    block("Lager", 2.4, 4.6, 4.4, body, (0, 1.2), 0.8, r=0.7, slope=0.4)
    path = s.spline([(0, 1.6, 3.6), (0, 0.6, 8.0), (0, -0.9, 13.0), (0, -1.6, 16.0)], 14)
    s.sweep("Stange", path, lambda _: s.circle(0.55, 28), metal, up=(1, 0, 0))
    s.sweep("Griff", path[22:], lambda t: s.circle(1.25 + 0.12 * math.sin(t * 30) * (0.1 < t < 0.9) - 0.4 * (2 * t - 1) ** 12, 40), rubber, up=(1, 0, 0))
    s.lathe("Knopf", s.rounded([(0, 0), (0.8, 0), (0.8, 0.5), (0.5, 0.75), (0, 0.8)], 0.1), red, place=standing(*path[-1], path[-1] - path[-6]), turns=60)
    for x in (-3.1, 3.1):
        for y in (-6.6, 6.6):
            s.lathe("Schraube", s.rounded([(0, 0.85), (0.55, 0.85), (0.55, 1.15), (0, 1.2)], 0.05), trim, place=lambda a, b, h, x=x, y=y: (x + a, y + b, h), turns=40)
    scene(21.5, 0.7, 1.2, 112, (0, 0, 6.4))


def arcade() -> None:
    """Arcade-Stick: Hebel mit Kugel und acht Tasten"""
    body, _, trim, _, metal, _ = _tints()
    face = s.skin("Oberseite", (0.024, 0.025, 0.028), 0.28, coat=0.5)
    block("Kasten", 17.5, 11.0, 5.0, body, r=1.4, slope=0.3, top=0.6)
    plate("Oberseite", s.slab(16.3, 9.8, 1.0, 10), [(0, 4.9), (0.05, 5.06)], face)
    s.lathe("Scheibe", s.rounded([(0, 5.0), (2.0, 5.0), (2.0, 5.2), (0.6, 5.35), (0, 5.35)], 0.06), trim, place=lambda a, b, h: (-9.0 + a, 0.4 + b, h), turns=90)
    s.lathe("Stange", [(0, 5.2), (0.42, 5.2), (0.42, 9.6), (0, 9.6)], metal, place=lambda a, b, h: (-9.0 + a, 0.4 + b, h), turns=50)
    s.lathe("Kugel", [(1.75 * math.sin(t), 10.6 - 1.75 * math.cos(t)) for t in np.linspace(0.01, math.pi - 0.01, 40)], s.skin("Kugel", (0.55, 0.02, 0.025), 0.12, coat=1), place=lambda a, b, h: (-9.0 + a, 0.4 + b, h), turns=90)
    for i, (x, y) in enumerate(((-2.4, 1.0), (1.0, 2.6), (4.8, 2.7), (8.6, 2.2), (-2.7, -2.8), (0.7, -1.2), (4.5, -1.1), (8.3, -1.6))):
        s.lathe("Fassung", s.rounded([(1.35, 5.0), (1.65, 5.0), (1.65, 5.3), (1.35, 5.42)], 0.05), trim, place=lambda a, b, h, x=x, y=y: (x + a, y + b, h), turns=80, caps=False)
        s.lathe("Taste", s.rounded([(0, 5.0), (1.32, 5.0), (1.32, 5.62), (0, 5.72)], 0.12), s.skin("Taste", (0.55, 0.56, 0.58) if i < 4 else (0.55, 0.02, 0.025), 0.22, coat=0.6),
                place=lambda a, b, h, x=x, y=y: (x + a, y + b, h), turns=80)
    for x in (10.6, 12.2, 13.8):
        s.lathe("Knopf", s.rounded([(0, 5.0), (0.5, 5.0), (0.5, 5.35), (0, 5.4)], 0.06), trim, place=lambda a, b, h, x=x: (x + a, 7.8 + b, h), turns=50)
    scene(38, 0.85, 1.1, 112, (0, 0, 4.6))


def spacemouse() -> None:
    """3D-Maus: schwerer Fuß, Lichtring und die große Kappe"""
    base = s.skin("Fuß", (0.030, 0.031, 0.034), 0.3, metal=1, grain=(80, 0.0005))
    rubber = s.skin("Kappe", (0.0115, 0.0117, 0.0125), 0.62, grain=(90, 0.0012))
    metal = s.skin("Zierring", (0.40, 0.41, 0.43), 0.22, metal=1)
    trim = s.skin("Tasten", (0.013, 0.0135, 0.015), 0.4)
    upright = lambda a, b, h: (a, b, h)
    s.lathe("Fuß", s.rounded([(0, 0.03), (3.7, 0.03), (3.9, 0.2), (3.9, 0.95), (3.62, 1.3), (2.55, 1.45), (0, 1.45)], 0.18), base, place=upright, turns=200)
    s.lathe("Licht", s.rounded([(2.35, 1.42), (2.56, 1.42), (2.56, 1.60), (2.35, 1.64)], 0.03), s.skin("light", (0.40, 0.42, 0.46), 0.4), place=upright, turns=160, caps=False)
    s.lathe("Hals", [(2.2, 1.3), (2.2, 2.1)], s.skin("Hals", DARK, 0.6), place=upright, turns=120, caps=False)
    s.lathe("Kappe", s.rounded([(0, 1.95), (2.30, 1.95), (2.52, 2.15), (2.42, 3.2), (2.36, 4.1), (2.62, 4.55), (2.64, 4.85), (2.3, 5.18), (1.6, 5.28), (0, 5.24)], 0.3), rubber, place=upright, turns=200)
    s.lathe("Zierring", s.rounded([(1.72, 5.22), (1.80, 5.31), (1.90, 5.24)], 0.02), metal, place=upright, turns=160, caps=False)
    for side in (-1, 1):  # je eine Taste links und rechts am Fuß
        rings = []
        for t in np.linspace(-0.72, 0.72, 40):
            soft = 0.12 * max(0, (abs(t) - 0.62) / 0.1) ** 2  # Enden abgerundet
            profile = [(2.92 + soft, 1.2), (2.92 + soft, 1.5), (3.0 + soft, 1.56), (3.35, 1.54), (3.62 - soft, 1.42), (3.8 - soft, 1.18), (3.86 - soft, 1.0), (3.7, 0.9)]
            rings.append([(side * q * math.cos(t), q * math.sin(t), h) for q, h in profile])
        s.loft("Taste", rings, trim, sharp=60)
    scene(9.7, 0.72, 1.35, 112, (0, 0, 2.45))


ALL = {f.__name__: f for f in (xbox, dualsense, dualshock, switchpro, gamepad, stadia, steam, retro, joycon, joystick, throttle, hotas, wheel, pedals, yoke, handbrake, arcade, spacemouse)}
LIT = ("dualsense", "dualshock", "spacemouse")

if __name__ == "__main__":
    wanted = [a for a in sys.argv[1:] if not a.startswith("--")] or list(ALL)
    draft = "--entwurf" in sys.argv
    if draft:
        STEP = 0.08
    for name in wanted:
        s.clear()
        ALL[name]()
        target = Path("/tmp/r") / f"{name}.png" if draft else TARGET / f"{name}.png"
        target.parent.mkdir(parents=True, exist_ok=True)
        s.shoot(target, (420, 420) if draft else (1000, 1000), samples=24 if draft else 40)  # sichtbar gleich wie 110, in einem Drittel der Zeit
        s.fade(target)
        if name in LIT and not draft:
            s.glow(TARGET / f"{name}-licht.png", (500, 500))
        print(name)
