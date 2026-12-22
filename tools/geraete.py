"""Rendert die Mäuse von oben: aus den Pfaden in shapes.js wird ein Höhenbild, daraus Licht, Glanz und Schatten.

Aufruf: python tools/geraete.py [Form ...]   (braucht numpy, scipy und Pillow, nur zum Neuzeichnen)
Ergebnis: desktopmanager/assets/devices/<form>.png im Feld 240 x 400, 2,5-fach.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from desktopmanager.qt import QtCore, QtGui, QtQml  # noqa: E402

try:
    from PyQt6.QtSvg import QSvgRenderer
except ImportError:
    from PySide6.QtSvg import QSvgRenderer

W, H, SCALE, OUT = 240, 400, 4, 2.5
SHAPES = ROOT / "desktopmanager/qml/components/shapes.js"
TARGET = ROOT / "desktopmanager/assets/devices"

# Grundfarbe, Rauheit, Glanz
MATERIAL = {
    "shell": ((0.012, 0.014, 0.020), 0.36, 1.0), "button": ((0.014, 0.016, 0.023), 0.32, 1.1),
    "rubber": ((0.009, 0.010, 0.013), 0.7, 0.55), "silver": ((0.24, 0.26, 0.30), 0.26, 2.0),
    "wheel": ((0.020, 0.022, 0.028), 0.55, 1.0), "dark": ((0.004, 0.004, 0.006), 0.8, 0.2),
    "white": ((0.62, 0.64, 0.68), 0.45, 0.9),
}


def load() -> dict:
    engine = QtQml.QJSEngine()
    source = SHAPES.read_text().replace(".pragma library", "")
    found = engine.evaluate(source + "\nJSON.stringify(Object.keys(shapes).map(k => [k, Object.assign({}, shapes[k], { areas: areas(k) })]))")
    if found.isError():
        raise SystemExit(f"shapes.js: {found.toString()}")
    return dict(json.loads(found.toString()))


def mask(path: str, stroke: float = 0) -> np.ndarray:
    """Pfad als Deckung 0 bis 1 im Rechenraster"""
    style = f'fill="none" stroke="#fff" stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round"' if stroke else 'fill="#fff"'
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}"><path d="{path}" {style}/></svg>'
    image = QtGui.QImage(W * SCALE, H * SCALE, QtGui.QImage.Format.Format_RGBA8888)
    image.fill(0)
    painter = QtGui.QPainter(image)
    painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    QSvgRenderer(QtCore.QByteArray(svg.encode())).render(painter)
    painter.end()
    bits = image.constBits()
    data = np.frombuffer(bits.asstring(image.sizeInBytes()) if hasattr(bits, "asstring") else bits, np.uint8)
    return data.reshape(H * SCALE, W * SCALE, 4)[..., 3].astype(np.float32) / 255


def inflate(shape: np.ndarray, step: int = 4) -> np.ndarray:
    """Aufgeblasene Fläche: außen 0, innen glatt gewölbt bis 1"""
    small = shape[step // 2::step, step // 2::step] > 0.5
    index = -np.ones(small.shape, int)
    index[small] = np.arange(small.sum())
    ys, xs = np.nonzero(small)
    rows, cols, values = [np.arange(len(ys))], [np.arange(len(ys))], [np.full(len(ys), 4.0)]
    for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
        there = index[np.clip(ys + dy, 0, small.shape[0] - 1), np.clip(xs + dx, 0, small.shape[1] - 1)]
        ok = there >= 0
        rows.append(np.arange(len(ys))[ok]); cols.append(there[ok]); values.append(np.full(ok.sum(), -1.0))
    solved = spsolve(coo_matrix((np.concatenate(values), (np.concatenate(rows), np.concatenate(cols)))).tocsc(), np.ones(len(ys)))
    field = np.zeros(small.shape)
    field[small] = solved
    # Am Rand wächst das Feld gleichmäßig mit dem Abstand. Dort wird nur dieses Verhältnis vergrößert, so bleibt die Kante glatt.
    near = nd.distance_transform_edt(small) - 0.5
    ratio = np.where(small, field / np.maximum(near, 0.5), 0)
    ratio = ratio[tuple(nd.distance_transform_edt(~small, return_distances=False, return_indices=True))]
    ratio = nd.zoom(nd.gaussian_filter(ratio, 5), step, order=1)
    inner = nd.gaussian_filter(nd.zoom(field, step, order=1), step * 0.9)
    far = nd.gaussian_filter(nd.distance_transform_edt(shape > 0.5).astype(np.float32), 1.5)
    blend = np.clip(far / (7 * step), 0, 1)
    blend = blend * blend * (3 - 2 * blend)
    field = nd.gaussian_filter(ratio * far / step * (1 - blend) + inner * blend, 2.5) * (shape > 0.02)
    return np.sqrt(np.clip(field / field.max(), 0, None)).astype(np.float32)


def bump(part: np.ndarray, height: float, edge: float) -> np.ndarray:
    """Aufgesetztes Teil mit runder Kante; ``edge`` in Zeichnungseinheiten"""
    inside = nd.distance_transform_edt(part > 0.5) / (edge * SCALE)
    t = np.clip(inside, 0, 1)
    return nd.gaussian_filter(np.sqrt(1 - (1 - t) ** 2).astype(np.float32) * height, 1.2)


def box(value, low, high, soft):
    """Weiche Leuchtfläche: 1 zwischen low und high"""
    a = np.clip((value - low + soft) / (2 * soft), 0, 1)
    b = np.clip((high + soft - value) / (2 * soft), 0, 1)
    a, b = a * a * (3 - 2 * a), b * b * (3 - 2 * b)
    return a * b


def render(shape: dict) -> Image.Image:
    body = mask(shape["body"])
    areas = {int(k): v for k, v in shape["areas"].items()}
    look = shape.get("look", {})
    unit = SCALE
    dome = look.get("dome", 74.0)
    height = inflate(body) * dome * unit
    if "hump" in shape:  # Rücken über einer flachen Daumenablage
        height = height * 0.30 + inflate(mask(shape["hump"])) * dome * 0.80 * unit
    colour = np.empty((*body.shape, 3), np.float32); colour[:] = MATERIAL[look.get("shell", "shell")][0]
    rough = np.full(body.shape, MATERIAL["shell"][1], np.float32)
    gloss = np.full(body.shape, MATERIAL["shell"][2], np.float32)
    shade = np.ones(body.shape, np.float32)

    def paint(part, material):
        nonlocal colour, rough, gloss
        base, r, g = MATERIAL[material]
        colour = colour * (1 - part[..., None]) + np.array(base, np.float32) * part[..., None]
        rough = rough * (1 - part) + r * part
        gloss = gloss * (1 - part) + g * part

    def groove(path, width=1.5, depth=1.6, dark=0.8):
        nonlocal height, shade
        line = mask(path, width)
        height = height - nd.gaussian_filter(line, 1.0) * depth * unit
        shade = shade * (1 - dark * nd.gaussian_filter(line, 0.7)) * (1 - 0.25 * nd.gaussian_filter(line, 5))

    # Mulden und Flächen aus anderem Material (Daumenablage, Griffflächen)
    for part in shape.get("parts", []):
        area = mask(part["d"]) * body
        if part.get("dip"):
            height = height - nd.gaussian_filter(area, part.get("soft", 5) * unit) * part["dip"] * unit
        if part.get("rise"):
            height = height + bump(area, part["rise"] * unit, part.get("edge", 4))
        paint(area, part.get("material", "rubber"))
        if part.get("texture"):
            yy, xx = np.mgrid[0:body.shape[0], 0:body.shape[1]] / unit
            pitch = part["texture"]
            dots = np.cos((xx + yy) * 2 * np.pi / pitch) * np.cos((xx - yy) * 2 * np.pi / pitch)
            height = height + np.clip(dots, 0, 1) * 0.32 * unit * nd.gaussian_filter(area, 3)
        if part.get("seam", True):
            groove(part["d"], 1.2, 1.0, 0.7)
    # Haupttasten
    for button in (0, 1):
        area = mask(areas[button])
        paint(area, look.get("button", "button"))
        height = height + bump(area, 1.6 * unit, 4)
        groove(areas[button], 1.5, 1.8, 0.85)
    if shape.get("lines"):
        groove(shape["lines"], 1.1, 0.8, 0.5)
    # Seitentasten, DPI, zusätzliche Knöpfe
    for button in (7, 8, 5, 6):
        if button in areas and not (button == 6 and look.get("one_dpi")):
            area = mask(areas[button])
            paint(area, look.get("side", "rubber") if button in (7, 8) else look.get("dpi", "button"))
            height = height + bump(area, 3.4 * unit, 3)
            groove(areas[button], 1.5, 1.4, 0.9)
    grid = shape.get("grid")
    for i in range(12 if grid else 0):
        x = grid["x"] + (i % 3) * grid["dx"] + (i // 3) * grid["skew"]
        y = grid["y"] + (i // 3) * grid["dy"]
        path = f"M{x + 2} {y}h8.5a2 2 0 0 1 2 2l-1.5 19a2 2 0 0 1-2 2h-8.5a2 2 0 0 1-2-2l1.5-19a2 2 0 0 1 2-2z"
        area = mask(path)
        paint(area, "button")
        height = height + bump(area, 3 * unit, 3)
        groove(path, 1.3, 1.2, 0.9)

    def roller(x, y, w, h, angle, rise, along=True):
        """Rad in einem Schacht: Zylinder, dessen Achse quer zur Laufrichtung liegt"""
        nonlocal height, shade
        a = np.deg2rad(angle)
        yy, xx = np.mgrid[0:body.shape[0], 0:body.shape[1]].astype(np.float32) / unit
        u = (xx - x) * np.cos(a) + (yy - y) * np.sin(a)
        v = -(xx - x) * np.sin(a) + (yy - y) * np.cos(a)

        def plate(half_w, half_h, radius):
            q = np.hypot(np.maximum(np.abs(u) - half_w + radius, 0), np.maximum(np.abs(v) - half_h + radius, 0)) - radius
            return np.clip(0.5 - q * unit, 0, 1)

        well = plate(w / 2 + 2.6, h / 2 + 3.4, (w / 2 + 2.6) * 0.9)
        wheel = plate(w / 2, h / 2, w * 0.36)
        paint(well, "dark")
        level = nd.gaussian_filter(height, 6 * unit)
        height = np.where(well > 0.5, level - 5 * unit, height)
        roll = np.sqrt(np.clip(1 - (v / (h / 2 + 0.5)) ** 2, 0, 1))
        crown = np.sqrt(np.clip(1 - (np.abs(u) / (w / 2)) ** 3, 0, 1))
        turn = np.arcsin(np.clip(v / (h / 2), -1, 1))
        ribs = np.cos(turn * look.get("ribs", 26)) * 0.5 + 0.5
        height = np.where(wheel > 0.5, level + (rise * roll + 1.6 * crown + 0.55 * ribs * (np.abs(u) < w * 0.36)) * unit - 1.5 * unit, height)
        paint(wheel, "wheel")
        shade = shade * (1 - 0.92 * well * (1 - wheel)) * (1 - wheel * (0.55 * (1 - roll) + 0.28 * (1 - ribs)))

    x = shape.get("wheelX", 120)
    roller(x, shape["wheel"], 17, 46, look.get("tilt", 0), 7)
    if "sideWheel" in shape:
        s = shape["sideWheel"]
        roller(s["x"], s["y"], s["w"], s["h"], s["angle"], 4)

    # Oberfläche: Normalen, feines Korn
    rng = np.random.default_rng(8)
    grain = nd.gaussian_filter(rng.standard_normal(body.shape), 0.9) * 0.10
    smooth = nd.gaussian_filter(height, 0.8) + grain
    gy, gx = np.gradient(smooth)
    normal = np.dstack((-gx, -gy, np.ones_like(gx)))
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    nx, ny, nz = normal[..., 0], normal[..., 1], normal[..., 2]
    # Spiegelrichtung bei Blick von oben
    rx, ry, rz = 2 * nz * nx, 2 * nz * ny, 2 * nz * nz - 1
    soft = 0.05 + rough * 0.55
    windows = (1.10 * box(rx, -0.86, -0.42, soft * 0.7) * box(ry, -0.75, 0.45, soft)     # große Leuchtfläche links
               + 0.70 * box(rx, 0.60, 0.90, soft * 0.6) * box(ry, -0.6, 0.6, soft)        # Streifen rechts
               + 0.60 * box(ry, -0.95, -0.50, soft * 0.8) * box(rx, -0.4, 0.5, soft)      # vorne oben
               + 0.05 * np.clip(rz, 0, 1))
    fresnel = 0.045 + 0.955 * np.clip(1 - nz, 0, 1) ** 4.2
    key = np.clip(nx * -0.45 + ny * -0.50 + nz * 0.74, 0, 1)
    fill = np.clip(nx * 0.62 + ny * 0.1 + nz * 0.55, 0, 1)
    occlusion = np.clip(1 + (smooth - nd.gaussian_filter(smooth, 3.0 * unit)) / (9 * unit), 0.45, 1.12)
    occlusion *= np.clip(1 + (smooth - nd.gaussian_filter(smooth, 1.2 * unit)) / (4 * unit), 0.5, 1.15)
    diffuse = (0.20 + 1.15 * key + 0.22 * fill)[..., None] * colour
    metal = np.clip((colour.mean(axis=2) - 0.3) * 4, 0, 1)
    tint = np.array((0.90, 0.95, 1.06), np.float32)
    shine = (windows * gloss * (fresnel * (1 - 0.45 * rough) * 1.7 + 0.030 + metal * 0.30))[..., None] * tint
    linear = (diffuse * (1 - 0.35 * metal[..., None]) + shine) * (occlusion * shade)[..., None]
    if shape.get("logo"):  # aufgedruckte Teile
        linear += (mask(shape["logo"]) * 0.22 * shade)[..., None] * tint
    linear = linear * look.get("exposure", 1.9)
    linear = linear * (1 + linear * 0.12) / (1 + linear)  # sanftes Ausklingen heller Stellen
    srgb = np.where(linear <= 0.0031308, linear * 12.92, 1.055 * np.clip(linear, 1e-6, None) ** (1 / 2.4) - 0.055)
    # Kante antialiased, darunter ein weicher Bodenschatten
    alpha = nd.gaussian_filter(body, 0.7)
    ground = nd.shift(nd.gaussian_filter(body, 5 * unit), (4 * unit, 1.2 * unit), order=1) * 0.55
    total = alpha + ground * (1 - alpha)
    rgb = np.clip(srgb, 0, 1) * (alpha / np.maximum(total, 1e-4))[..., None]
    rgba = np.dstack((rgb, total))
    image = Image.fromarray((np.clip(rgba, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")
    return image.convert("RGBa").resize((round(W * OUT), round(H * OUT)), Image.LANCZOS).convert("RGBA")


def main() -> None:
    shapes = load()
    TARGET.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[1:] or shapes:
        render(shapes[name]).save(TARGET / f"{name}.png", optimize=True)
        print(name, (TARGET / f"{name}.png").stat().st_size // 1024, "KB")


if __name__ == "__main__":
    app = QtGui.QGuiApplication([*sys.argv[:1], "-platform", "offscreen"])
    main()
