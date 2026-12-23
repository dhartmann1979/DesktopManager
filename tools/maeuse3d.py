"""Mäuse von oben: Das Höhenbild aus geraete.py wird ein Netz und in studio3d.py fotografiert.

Aufruf: python tools/maeuse3d.py [Form ...] [--entwurf]
"""

from __future__ import annotations

import sys
from pathlib import Path

import bpy
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import geraete as g
import studio3d as s

SCALE = 0.1  # eine Einheit der Zeichnung in Zentimetern
STEP = 2


def attribute(data, name, kind, values) -> None:
    layer = data.attributes.new(name, kind, "POINT")
    layer.data.foreach_set("color" if kind == "FLOAT_COLOR" else "value", values.astype(np.float32).ravel())


def material(grain: float):
    found = s.skin("Maus", (0, 0, 0), 0.4, grain=(38, grain))
    tree = found.node_tree
    shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    for name, slot in (("Farbe", "Base Color"), ("Rau", "Roughness"), ("Metall", "Metallic")):
        node = tree.nodes.new("ShaderNodeAttribute")
        node.attribute_name = name
        tree.links.new(node.outputs["Color" if name == "Farbe" else "Fac"], shader.inputs[slot])
    return found


def fade(target: Path, shape: dict) -> None:
    """Der Schatten läuft vor dem Bildrand aus, das Gehäuse bleibt unberührt"""
    image = np.asarray(Image.open(target).convert("RGBA")).astype(np.float32)
    rows, cols = image.shape[:2]
    body = np.asarray(Image.fromarray((g.mask(shape["body"]) * 255).astype(np.uint8)).resize((cols, rows), Image.LANCZOS)) / 255
    ys, xs = np.mgrid[0:rows, 0:cols]
    rim = np.minimum(np.minimum(xs, cols - 1 - xs), np.minimum(ys, rows - 1 - ys)) / cols * g.W
    keep = np.clip(rim / 12, 0, 1)
    image[..., 3] *= np.maximum(keep * keep * (3 - 2 * keep), np.clip(body * 1.5, 0, 1))
    Image.fromarray((image + 0.5).clip(0, 255).astype(np.uint8), "RGBA").save(target, optimize=True)


def build(shape: dict) -> None:
    look = shape.get("look", {})
    got = g.relief(shape)
    cut = slice(STEP // 2, None, STEP)
    body, height = got["body"][cut, cut], got["height"][cut, cut]
    rows, cols = body.shape
    ys, xs = np.mgrid[0:rows, 0:cols]
    unit = g.SCALE / STEP
    solid = body > 0.5
    z = np.where(solid, height * look.get("tall", 0.62) + 14, 0)
    points = np.column_stack(((xs.ravel() / unit - g.W / 2) * SCALE, (g.H / 2 - ys.ravel() / unit) * SCALE, z.ravel() * SCALE))
    keep = solid[:-1, :-1] & solid[1:, :-1] & solid[:-1, 1:] & solid[1:, 1:]
    a = (ys[:-1, :-1] * cols + xs[:-1, :-1])[keep]
    used = np.zeros(rows * cols, bool)
    faces = np.column_stack((a, a + cols, a + cols + 1, a + 1))
    used[faces.ravel()] = True
    number = np.cumsum(used) - 1
    data = bpy.data.meshes.new("Maus")
    data.from_pydata(points[used], [], number[faces])
    for polygon_name in ("use_smooth",):
        data.polygons.foreach_set(polygon_name, [True] * len(data.polygons))
    colour = got["colour"][cut, cut].reshape(-1, 3)[used]
    printed = got["printed"][cut, cut].ravel()[used, None]
    if got["logo"] is not None:
        printed = np.maximum(printed, got["logo"][cut, cut].ravel()[used, None])
    shade = np.clip(got["shade"][cut, cut].ravel()[used, None], 0.15, 1)
    light = colour.mean(axis=1)
    colour = colour * shade * look.get("tone", 0.75) * (1 - printed) + 0.35 * printed
    attribute(data, "Farbe", "FLOAT_COLOR", np.column_stack((colour, np.ones(len(colour)))))
    attribute(data, "Rau", "FLOAT", np.clip(got["rough"][cut, cut].ravel()[used] * 1.05, 0.12, 1))
    attribute(data, "Metall", "FLOAT", np.clip((light - 0.06) * 6, 0, 0.9))
    data.materials.append(material(look.get("skin", 0.004)))
    item = bpy.data.objects.new("Maus", data)
    bpy.context.collection.objects.link(item)

    ball = shape.get("sphere")
    if ball:  # polierte Kugel in ihrer Fassung
        spot = (round(ball["y"] * unit), round((ball["x"] + ball["r"] + 6) * unit))
        bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=64, radius=ball["r"] * SCALE,
                                             location=((ball["x"] - g.W / 2) * SCALE, (g.H / 2 - ball["y"]) * SCALE, z[spot] * SCALE - ball["r"] * SCALE * 0.35))
        item = bpy.context.object
        item.data.polygons.foreach_set("use_smooth", [True] * len(item.data.polygons))
        item.data.materials.append(s.skin("Kugel", ball["colour"], 0.12, coat=1))

    s.floor(0)
    s.lamp("Haupt", (-26, 16, 34), (0, 0, 0), (26, 20), 26000)
    s.lamp("Vorne", (4, 44, 16), (0, 8, 2), (30, 8), 16000, (0.7, 0.85, 1))
    s.lamp("Rechts", (44, -4, 13), (6, 0, 2), (8, 40), 15000, (0.7, 0.85, 1))
    s.lamp("Links tief", (-42, -8, 9), (-6, 0, 2), (6, 34), 12000)
    s.camera((0, 0, 100), (0, 0, 0), ortho=g.H * SCALE)


def main() -> None:
    draft = "--entwurf" in sys.argv
    shapes = g.load()
    for name in [a for a in sys.argv[1:] if not a.startswith("--")] or shapes:
        s.clear()
        build(shapes[name])
        target = Path(f"/tmp/r/{name}.png") if draft else g.TARGET / f"{name}.png"
        s.shoot(target, (480, 800) if draft else (720, 1200), samples=40 if draft else 110)
        fade(target, shapes[name])


if __name__ == "__main__":
    app = g.QtGui.QGuiApplication([*sys.argv[:1], "-platform", "offscreen"])
    main()
