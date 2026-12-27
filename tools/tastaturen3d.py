"""Tastaturen von oben: Platte, Kappen, runde Tasten und Rolle nach dem Plan aus core/keys.py, fotografiert in studio3d.py.

Rund um die Kappen ist das Bild durchscheinend. Darunter liegt in der App das Licht der Tasten.
Aufruf: python tools/tastaturen3d.py [Form ...] [--entwurf]
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import studio3d as s

from desktopmanager.core.keys import boards

TARGET = HERE.parent / "desktopmanager/assets/keyboard"
PAD = 0.35  # Rand der Platte in Tastenbreiten, dieselbe Zahl steht in KeyboardArt.qml
RIM = 0.25  # Platz für den Schatten
WIDTH = 2400


def cap(key: dict, head: float, skins: dict, flat: bool) -> None:
    """Kappe mit schrägen Flanken und einer flachen Mulde. Vorn (unten) ist die Flanke breiter, wie beim Blick auf den Tisch."""
    gap = 0.045
    x0, x1 = key["x"] + gap, key["x"] + key["w"] - gap
    y0, y1 = head + key["y"] + gap, head + key["y"] + key["h"] - gap
    low, top = 0.02, 0.30 if flat else 0.42
    outline = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    if key.get("iso"):  # oben links ragt die Taste weiter hinaus
        step = head + key["y"] + 1 - gap
        outline = [(x0 - 0.25, y0), (x1, y0), (x1, y1), (x0, y1), (x0, step), (x0 - 0.25, step)]

    def ring(inset: float, z: float, radius: float, rise: float = 0) -> list:
        out = []
        n = len(outline)
        for i, (x, y) in enumerate(outline):
            before, after = np.array(outline[i - 1]), np.array(outline[(i + 1) % n])
            here = np.array((x, y))
            a, b = here - before, after - here
            a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
            inward = np.array((-a[1], a[0])) + np.array((-b[1], b[0]))
            shift = inward * inset
            shift[1] += -rise if y > (y0 + y1) / 2 else 0
            p = here + shift
            turn = a[0] * b[1] - a[1] * b[0]
            for t in np.linspace(0, 1, 7):  # runde Ecke
                q = (1 - t) ** 2 * (p - a * radius) + 2 * t * (1 - t) * p + t * t * (p + b * radius)
                out.append((q[0], -q[1], z))
            del turn
        return out
    side, front = (0.075, 0.035) if flat else (0.13, 0.05)
    rings = [ring(0, low, 0.07), ring(0.004, low + 0.05, 0.07), ring(side - 0.012, top - 0.02, 0.075, front), ring(side, top - 0.003, 0.07, front),
             ring(side + 0.03, top, 0.06, front)]
    tone = key.get("cap", "")
    s.loft("Kappe", rings, skins["cap" + tone], sharp=50)
    # Mulde: eine quer gewölbte Fläche
    w, h = x1 - x0 - 2 * side - 0.05, y1 - y0 - 2 * side - front - 0.05
    if not key.get("iso"):
        cx, cy = (x0 + x1) / 2, (y0 + y1 - front) / 2
        n = 14
        points, faces = [], []
        for j in range(n + 1):
            for i in range(n + 1):
                u, v = 2 * i / n - 1, 2 * j / n - 1
                k = min(w, 1.0) / w
                bend = max(0.0, (abs(u) - (1 - k)) / k)
                points.append((cx + u * w / 2, -(cy + v * h / 2), top + 0.0012 - 0.020 * (1 - bend ** 2) * (1 - v ** 4)))
        for j in range(n):
            faces += [(j * (n + 1) + i, (j + 1) * (n + 1) + i, (j + 1) * (n + 1) + i + 1, j * (n + 1) + i + 1) for i in range(n)]
        s.mesh("Mulde", points, faces, skins["top" + tone])


def build(form: str) -> tuple[float, float]:
    plan = boards()[form]
    metal = form.startswith("g915")
    cols = max(k["x"] + k["w"] for k in plan["keys"])
    rows = plan["head"] + max(k["y"] + k["h"] for k in plan["keys"])
    skins = {
        "cap": s.skin("Kappe", (0.0070, 0.0074, 0.0082), 0.42, gloss=0.34, grain=(60, 0.0004)),
        "top": s.skin("Mulde", (0.0085, 0.0089, 0.0098), 0.50, gloss=0.30, grain=(60, 0.0006)),
        "round": s.skin("Rund", (0.006, 0.006, 0.007), 0.5, gloss=0.3),
        "dark": s.skin("Schacht", (0.002, 0.002, 0.003), 0.7),
        "roll": s.skin("Rolle", (0.09, 0.095, 0.105), 0.3, metal=1),
        "glass": s.skin("Glas", (0.002, 0.002, 0.003), 0.12, gloss=0.8),
        "badge": s.skin("Feld", (0.010, 0.011, 0.013), 0.55),
    }
    painted = any(k.get("cap") for k in plan["keys"])  # Kappen in mehreren Farben
    for tone, colour in (("black", (0.011, 0.0115, 0.0125)), ("grey", (0.058, 0.059, 0.063)), ("beige", (0.50, 0.385, 0.315))):
        for part, lift in (("cap", 1), ("top", 1.06)):
            skins[part + tone] = s.skin(f"{part} {tone}", tuple(c * lift for c in colour), 0.55, gloss=0.25, grain=(60, 0.0005))
    if metal:  # gebürstetes, dunkel eloxiertes Aluminium
        rng = np.random.default_rng(8)
        lines = rng.standard_normal((900, 260))
        lines = np.repeat(lines, 8, axis=1)
        for _ in range(3):
            lines = (lines + np.roll(lines, 1, 1) + np.roll(lines, 5, 1) + np.roll(lines, 11, 1)) / 2
        lines = np.clip(128 + 34 * lines / lines.std(), 0, 255).astype(np.uint8)
        path = s.CACHE / "gebuerstet.png"
        Image.fromarray(lines).save(path)
        plate = s.skin("Platte", (0.030, 0.037, 0.046), 0.40, metal=0.85, picture={"image": path, "axes": (0, 1), "centre": (cols / 2, -rows / 2),
                       "size": (cols + 1, rows + 1), "colour": (0.064, 0.076, 0.092), "rough": 0.30})
    else:
        plate = s.skin("Platte", (0.048, 0.049, 0.052) if painted else (0.012, 0.013, 0.015), 0.55, grain=(90, 0.0006))
    if painted:
        skins["roll"] = skins["topbeige"]
    corner = 0.12 if metal else 0.24
    middle = np.array((cols / 2, -rows / 2))
    outline = s.slab(cols / 2 + PAD, rows / 2 + PAD, corner)
    s.loft("Platte", [[(*(middle + p * k), z) for p in outline] for k, z in ((1, -0.5), (1, -0.02), (0.9988, 0))], plate, sharp=30)
    for key in plan["keys"]:
        cap(key, plan["head"], skins, metal)
    for part in plan["extras"]:
        cx, cy = part["x"] + part["w"] / 2, part["y"] + part["h"] / 2
        if part["kind"] == "round":
            r = part["w"] / 2

            def put(a, b, h, cx=cx, cy=cy):
                return cx + a, -cy + b, h
            s.lathe("Rand", [(0, 0.004), (r, 0.004)], skins["dark"], place=put, turns=64, caps=False)
            s.lathe("Knopf", s.rounded([(0, 0), (r - 0.03, 0), (r - 0.04, 0.16), (r - 0.10, 0.19), (0, 0.175)], 0.03), skins["round"], place=put, turns=64)
        elif part["kind"] == "knob":
            r = part["w"] / 2

            def put(a, b, h, cx=cx, cy=cy):
                return cx + a, -cy + b, h
            s.lathe("Rand", [(0, 0.004), (r, 0.004)], skins["dark"], place=put, turns=96, caps=False)
            s.lathe("Knopf", s.rounded([(0, 0), (r - 0.05, 0), (r - 0.07, 0.52), (r - 0.12, 0.58), (0, 0.57)], 0.03), skins["roll"], place=put, turns=96)
        elif part["kind"] == "screen":
            w = part["w"] / 2
            s.loft("Display", [[(cx + x, -cy + y, z) for x, y in s.slab(w * k, w * k, 0.10)] for k, z in ((1, 0.0), (1, 0.03), (0.97, 0.045))], skins["glass"], sharp=30)
        elif part["kind"] == "roller":
            w, h = part["w"], part["h"] + PAD
            top = -PAD
            s.loft("Schacht", [[(cx + x, -(top + h / 2) + y, z) for x, y in s.slab(w / 2 + 0.10, h / 2 + 0.05, 0.10)] for z in (0.0, 0.012)], skins["dark"])
            r = h * 0.44
            fine = 160
            ring = [(1 - 0.028 * (0.5 + 0.5 * math.cos(i / fine * 2 * math.pi * 40))) * r for i in range(fine)]
            rolls = []
            for x in (-w / 2 + 0.16, w / 2 - 0.16):
                rolls.append([(cx + x, -(top + h * 0.52) + q * math.cos(i / fine * 2 * math.pi), 0.02 + q * math.sin(i / fine * 2 * math.pi)) for i, q in enumerate(ring)])
            s.loft("Rolle", rolls, skins["roll"], sharp=60)
            for x in (-w / 2 + 0.10, w / 2 - 0.10):
                s.loft("Kappe Rolle", [[(cx + x + d, -(top + h * 0.52) + r * 1.02 * math.cos(t), 0.02 + r * 1.02 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 64, endpoint=False)]
                                       for d in (-0.05, 0.05)], skins["roll"], sharp=30)
    return cols, rows


def glow(form: str, size: tuple[int, int], unit: float) -> np.ndarray:
    """Wie viel vom Licht der Tasten durchkommt: nah an der Kappe am meisten"""
    plan = boards()[form]
    ys, xs = np.mgrid[0:size[1], 0:size[0]].astype(np.float32) / unit - (PAD + RIM)
    best = np.full(xs.shape, 9, np.float32)
    for key in plan["keys"]:
        boxes = [(key["x"], key["y"], key["w"], key["h"])] + ([(key["x"] - 0.25, key["y"], 1, 1)] if key.get("iso") else [])
        for x, y, w, h in boxes:
            y += plan["head"]
            dx = np.maximum(np.abs(xs - x - w / 2) - w / 2 + 0.045 + 0.07, 0)
            dy = np.maximum(np.abs(ys - y - h / 2) - h / 2 + 0.045 + 0.07, 0)
            best = np.minimum(best, np.hypot(dx, dy) - 0.07)
    return np.where(best <= 0, 0, 0.88 * np.exp(-np.maximum(best, 0) / 0.075))


def signs(form: str, size: tuple[int, int], unit: float) -> tuple[np.ndarray, np.ndarray]:
    """Zeichen der runden Tasten: aufgedruckte und ausgesparte, durch die das Licht der App scheint"""
    k = 4
    printed, cut = (Image.new("L", (size[0], round(unit * 3)), 0) for _ in range(2))
    for part in boards()[form]["extras"]:
        if part["kind"] != "round" or not part["icon"]:
            continue
        edge = round(part["w"] * unit)
        tile = Image.new("L", (edge * k, edge * k), 0)
        draw = ImageDraw.Draw(tile)
        scale = edge * k / 2 * 0.056

        def at(points, m=edge * k / 2, f=scale):
            return [(m + x * f, m + y * f) for x, y in points]

        def line(points, wide=1.7, draw=draw, at=at, f=scale):
            spots = at(points)
            draw.line(spots, 255, round(wide * f), joint="curve")
            for x, y in (spots[0], spots[-1]):
                draw.ellipse((x - wide * f / 2, y - wide * f / 2, x + wide * f / 2, y + wide * f / 2), 255)

        def fill(points, draw=draw, at=at):
            draw.polygon(at(points), 255)

        def round_line(cx, cy, r, start, end, wide=1.7, line=line):
            line([(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))) for a in np.linspace(start, end, 40)], wide)

        def tip(x, to, fill=fill):
            fill([(x, -6), (to, 0), (x, 6)])

        def bar(x, fill=fill):
            fill([(x, -6), (x + 2.4, -6), (x + 2.4, 6), (x, 6)])
        match part["icon"]:
            case "lightspeed":  # Funkbögen mit Blitz
                for r in (5.2, 9.0, 12.6):
                    round_line(0, 6.4, r, -138, -112, 1.5)
                    round_line(0, 6.4, r, -68, -42, 1.5)
                fill([(1.8, -7.5), (-3.0, 1.2), (-0.3, 1.2), (-1.6, 7.5), (3.2, -1.6), (0.5, -1.6)])
            case "bluetooth":
                line([(-4, -4), (4, 4), (0, 8), (0, -8), (4, -4), (-4, 4)], 1.5)
            case "game":  # Steuerknüppel
                line([(0, -6.5), (0, 1.5)], 3.4)
                line([(-7.5, 3.5), (0, 0.4), (7.5, 3.5), (0, 7.2), (-7.5, 3.5)], 1.5)
            case "light":
                round_line(0, 0, 3.4, 0, 360)
                for i in range(8):
                    c, w = math.cos(i * math.pi / 4), math.sin(i * math.pi / 4)
                    line([(c * 6.2, w * 6.2), (c * 8.4, w * 8.4)])
            case "prev":
                bar(-8.4); tip(1.0, -6); tip(8, 1.0)
            case "next":
                tip(-8, -1.0); tip(-1.0, 6); bar(6)
            case "play":
                tip(-8, 0.5); bar(2.0); bar(5.8)
            case "mute":
                fill([(-8, -2.6), (-5, -2.6), (-1, -6.5), (-1, 6.5), (-5, 2.6), (-8, 2.6)])
                line([(3, -3), (8, 3)]); line([(8, -3), (3, 3)])
        spot = (round((PAD + RIM + part["x"]) * unit), round((PAD + RIM + part["y"]) * unit))
        (cut if part["zone"] else printed).paste(tile.resize((edge, edge), Image.LANCZOS), spot)
    full = np.zeros((2, size[1], size[0]), np.float32)
    for target, source in zip(full, (printed, cut), strict=True):
        source = np.asarray(source)[: size[1]]
        target[: source.shape[0]] = source / 255
    return full[0], full[1]


def main() -> None:
    draft = "--entwurf" in sys.argv
    for form in [a for a in sys.argv[1:] if not a.startswith("--")] or boards():
        s.clear()
        cols, rows = build(form)
        middle = (cols / 2, -rows / 2, 0)
        s.lamp("Decke", (cols * 0.30, 5.5, 20), middle, (cols * 0.75, 7), 4300, (0.93, 0.97, 1))
        s.lamp("Oben", (cols / 2, 9, 4.5), middle, (cols * 1.3, 2), 3600, (0.75, 0.88, 1))
        s.lamp("Vorne", (cols * 0.7, -rows - 9, 14), middle, (cols, 4), 1800)
        s.lamp("Rechts", (cols + 10, -rows / 2, 7), middle, (3, 10), 1500, (0.75, 0.88, 1))
        margin = PAD + RIM
        width = 1400 if draft else WIDTH
        unit = width / (cols + 2 * margin)
        size = (width, round((rows + 2 * margin) * unit))
        s.camera((cols / 2, -rows / 2, 40), (cols / 2, -rows / 2, 0), ortho=cols + 2 * margin)
        target = Path(f"/tmp/r/{form}.png") if draft else TARGET / f"{form}.png"
        s.shoot(target, size, samples=40 if draft else 160)
        image = np.asarray(Image.open(target).convert("RGBA")).astype(np.float32)
        printed, cut = signs(form, size, unit)
        image[..., :3] += (np.array((205, 210, 220)) - image[..., :3]) * printed[..., None]
        image[..., 3] *= (1 - glow(form, size, unit)) * (1 - cut)
        Image.fromarray(np.clip(image + 0.5, 0, 255).astype(np.uint8), "RGBA").save(target, optimize=not draft)


if __name__ == "__main__":
    main()
