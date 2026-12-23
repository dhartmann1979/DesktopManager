"""Fotostudio für die Gerätebilder: Netze, Materialien, Licht und Kamera in Blender (bpy), gerechnet mit Cycles.

Nur zum Neuzeichnen nötig: Python 3.13 mit ``pip install bpy numpy pillow``. Maße in Zentimetern, z zeigt nach oben.
"""

from __future__ import annotations

import math
import tempfile
from collections.abc import Callable
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from PIL import Image

FONTS = Path(__file__).resolve().parent.parent / "desktopmanager/assets/fonts"
CACHE = Path(tempfile.mkdtemp(prefix="studio3d-"))


def clear() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


# ---- Netze ----

def mesh(name: str, points, faces, skin, *, smooth: bool = True, bevel: float = 0, soft: int = 0, sharp: float = 40):
    data = bpy.data.meshes.new(name)
    data.from_pydata([tuple(map(float, p)) for p in points], [], [tuple(map(int, f)) for f in faces])
    data.validate()
    item = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(item)
    data.materials.append(skin)
    if smooth:
        data.polygons.foreach_set("use_smooth", [True] * len(data.polygons))
        data.set_sharp_from_angle(angle=math.radians(sharp))
    if bevel:
        mod = item.modifiers.new("Kante", "BEVEL")
        mod.width, mod.segments, mod.limit_method, mod.angle_limit = bevel, 4, "ANGLE", math.radians(sharp)
        mod.harden_normals = True
    if soft:
        mod = item.modifiers.new("Glatt", "SUBSURF")
        mod.levels = mod.render_levels = soft
    return item


def loft(name: str, rings: list, skin, *, caps: bool = True, closed: bool = False, **more):
    """Haut über eine Folge gleich langer Ringe"""
    count = len(rings[0])
    points = [p for ring in rings for p in ring]
    faces = []
    steps = len(rings) if closed else len(rings) - 1
    for i in range(steps):
        a, b = i * count, (i + 1) % len(rings) * count
        faces += [(a + k, a + (k + 1) % count, b + (k + 1) % count, b + k) for k in range(count)]
    if caps and not closed:
        faces += [tuple(range(count))[::-1], tuple(range((len(rings) - 1) * count, len(rings) * count))]
    return mesh(name, points, faces, skin, **more)


def lathe(name: str, profile: list[tuple[float, float]], skin, *, place: Callable, turns: int = 180, squash: float = 1, **more):
    """Drehkörper: ``profile`` sind Paare (Radius, Höhe auf der Achse); ``place`` setzt (a, b, Höhe) in den Raum"""
    rings = []
    for radius, height in profile:
        angle = np.linspace(0, 2 * math.pi, turns, endpoint=False)
        rings.append([place(radius * math.cos(a), radius * squash * math.sin(a), height) for a in angle])
    return loft(name, rings, skin, **more)


def rounded(profile: list[tuple[float, float]], radius: float | list[float], steps: int = 6) -> list[tuple[float, float]]:
    """Rundet die inneren Ecken eines Linienzugs"""
    out = [profile[0]]
    for i in range(1, len(profile) - 1):
        r = radius[i] if isinstance(radius, list) else radius
        a, b, c = (np.array(profile[k], float) for k in (i - 1, i, i + 1))
        to, on = a - b, c - b
        cut = min(r, np.linalg.norm(to) * 0.49, np.linalg.norm(on) * 0.49)
        p, q = b + to / np.linalg.norm(to) * cut, b + on / np.linalg.norm(on) * cut
        for t in np.linspace(0, 1, steps):
            out.append(tuple((1 - t) ** 2 * p + 2 * t * (1 - t) * b + t * t * q))
    return [*out, profile[-1]]


def slab(w: float, h: float, r: float, steps: int = 8) -> np.ndarray:
    """Umriss eines Rechtecks mit runden Ecken, w und h sind halbe Maße"""
    r = min(r, w, h)
    out = []
    for cx, cy, start in ((w - r, h - r, 0), (r - w, h - r, 90), (r - w, r - h, 180), (w - r, r - h, 270)):
        for t in np.radians(np.linspace(start, start + 90, steps)):
            out.append((cx + r * math.cos(t), cy + r * math.sin(t)))
    return np.array(out)


def spline(points, count: int = 16) -> np.ndarray:
    """Weiche Linie durch alle Punkte (Catmull-Rom)"""
    p = np.array(points, float)
    p = np.vstack((2 * p[0] - p[1], p, 2 * p[-1] - p[-2]))
    out = []
    for i in range(1, len(p) - 2):
        for t in np.linspace(0, 1, count, endpoint=False):
            out.append(0.5 * (2 * p[i] + (p[i + 1] - p[i - 1]) * t + (2 * p[i - 1] - 5 * p[i] + 4 * p[i + 1] - p[i + 2]) * t * t
                              + (3 * p[i] - p[i - 1] - 3 * p[i + 1] + p[i + 2]) * t ** 3))
    return np.array([*out, p[-2]])


def sweep(name: str, path: np.ndarray, section: Callable[[float], np.ndarray], skin, *, up=(0, 1, 0), **more):
    """Zieht einen Querschnitt entlang einer Linie; ``section(t)`` liefert Paare (quer, hoch) für t von 0 bis 1"""
    path = np.array(path, float)
    way = np.gradient(path, axis=0)
    way /= np.linalg.norm(way, axis=1)[:, None]
    along = np.concatenate(([0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))))
    rings = []
    side = np.array(up, float)
    for i, (p, d) in enumerate(zip(path, way, strict=True)):
        side = side - d * (side @ d)  # nimmt die Lage vom vorigen Schritt mit, so verdreht sich nichts
        side /= np.linalg.norm(side)
        out = np.cross(d, side)
        rings.append([p + side * u + out * v for u, v in section(along[i] / along[-1])])
    return loft(name, rings, skin, **more)


def circle(r: float, count: int = 32) -> np.ndarray:
    a = np.linspace(0, 2 * math.pi, count, endpoint=False)
    return np.column_stack((np.cos(a) * r, np.sin(a) * r))


# ---- Materialien ----

def skin(name: str, colour, rough: float = 0.4, *, metal: float = 0, coat: float = 0, sheen: float = 0, gloss: float = 0.5,
         grain: tuple[float, float] | None = None, glow: float = 0, picture: dict | None = None):
    """``grain``: Körnung (Feinheit, Tiefe). ``picture``: Aufdruck mit image, colour, rough, axes, size, centre, depth"""
    found = bpy.data.materials.new(name)
    tree = found.node_tree
    shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    put = shader.inputs
    put["Base Color"].default_value = (*colour, 1)
    put["Roughness"].default_value = rough
    put["Metallic"].default_value = metal
    put["Specular IOR Level"].default_value = gloss
    put["Coat Weight"].default_value = coat
    put["Coat Roughness"].default_value = 0.12
    put["Sheen Weight"].default_value = sheen
    put["Sheen Roughness"].default_value = 0.45
    if glow:
        put["Emission Color"].default_value = (*colour, 1)
        put["Emission Strength"].default_value = glow
    where = tree.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    normal = None
    if grain:
        noise = tree.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = grain[0], 6
        tree.links.new(where, noise.inputs["Vector"])
        bump = tree.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 1, grain[1]
        tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        normal = bump
    if picture:
        split, join = tree.nodes.new("ShaderNodeSeparateXYZ"), tree.nodes.new("ShaderNodeCombineXYZ")
        tree.links.new(where, split.inputs[0])
        for slot, (axis, middle, size) in enumerate(zip(picture["axes"], picture["centre"], picture["size"], strict=True)):
            step = tree.nodes.new("ShaderNodeMath")
            step.operation = "MULTIPLY_ADD"
            step.inputs[1].default_value, step.inputs[2].default_value = 1 / size, 0.5 - middle / size
            tree.links.new(split.outputs[axis], step.inputs[0])
            tree.links.new(step.outputs[0], join.inputs[slot])
        source = tree.nodes.new("ShaderNodeTexImage")
        source.image, source.extension = bpy.data.images.load(str(picture["image"])), "CLIP"
        source.image.colorspace_settings.name = "Non-Color"
        tree.links.new(join.outputs[0], source.inputs[0])
        for key, base, over in (("Base Color", (*colour, 1), (*picture.get("colour", colour), 1)), ("Roughness", rough, picture.get("rough", rough))):
            mix = tree.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA" if key == "Base Color" else "FLOAT"
            inputs = [i for i in mix.inputs if i.enabled]
            inputs[1].default_value, inputs[2].default_value = base, over
            tree.links.new(source.outputs["Color"], inputs[0])
            tree.links.new(next(o for o in mix.outputs if o.enabled), put[key])
        if picture.get("depth"):
            bump = tree.nodes.new("ShaderNodeBump")
            bump.invert = True
            bump.inputs["Distance"].default_value = picture["depth"]
            tree.links.new(source.outputs["Color"], bump.inputs["Height"])
            if normal:
                tree.links.new(normal.outputs[0], bump.inputs["Normal"])
            normal = bump
    if normal:
        tree.links.new(normal.outputs[0], put["Normal"])
    return found


def stencil(name: str, paint: Callable, size: tuple[int, int]) -> Path:
    """Maske für einen Aufdruck, ``paint`` bekommt ein ImageDraw"""
    from PIL import ImageDraw
    image = Image.new("L", (size[0] * 2, size[1] * 2))
    paint(ImageDraw.Draw(image), 2)
    path = CACHE / f"{name}.png"
    image.resize(size, Image.LANCZOS).save(path)
    return path


# ---- Licht, Kamera, Bild ----

def lamp(name: str, at, to, size: tuple[float, float], power: float, colour=(1, 1, 1)) -> None:
    data = bpy.data.lights.new(name, "AREA")
    data.shape, data.size, data.size_y, data.energy, data.color = "RECTANGLE", *size, power, colour
    item = bpy.data.objects.new(name, data)
    item.location = at
    item.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(item)


def camera(at, to, *, lens: float = 90, ortho: float = 0, up: float = 0) -> None:
    data = bpy.data.cameras.new("Kamera")
    data.lens, data.clip_end = lens, 1000
    if ortho:
        data.type, data.ortho_scale = "ORTHO", ortho
    item = bpy.data.objects.new("Kamera", data)
    item.location = at
    item.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(item)
    bpy.context.scene.camera = item


def floor(z: float) -> None:
    """Unsichtbarer Boden, der nur den Schatten auffängt"""
    item = mesh("Boden", [(-90, -90, z), (90, -90, z), (90, 90, z), (-90, 90, z)], [(0, 1, 2, 3)], skin("Boden", (0.2, 0.2, 0.2), 1))
    item.is_shadow_catcher = True


def shoot(target: Path, size: tuple[int, int], *, samples: int = 160, world: float = 0.05, exposure: float = 0) -> None:
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("Raum")
    ground = next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND")
    ground.inputs[0].default_value, ground.inputs[1].default_value = (0.75, 0.85, 1, 1), world
    scene.render.engine = "CYCLES"
    scene.cycles.device, scene.cycles.samples = "CPU", samples
    scene.cycles.use_denoising, scene.cycles.adaptive_threshold = True, 0.015
    scene.cycles.max_bounces = 6
    scene.render.film_transparent = True
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = exposure
    scene.render.image_settings.file_format, scene.render.image_settings.color_mode = "PNG", "RGBA"
    scene.render.filepath = str(target)
    bpy.ops.render.render(write_still=True)


def glow(target: Path, size: tuple[int, int], *, samples: int = 96, strength: float = 1) -> None:
    """Zweites Bild nur mit dem Licht der Teile, deren Material ``light`` heißt: weiß, Deckung nach Helligkeit. Es liegt auch auf der Umgebung."""
    scene = bpy.context.scene
    for item in list(bpy.data.objects):
        if item.type == "LIGHT":
            bpy.data.objects.remove(item)
    ground = next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND")
    ground.inputs[1].default_value = 0
    for found in bpy.data.materials:
        shader = next((n for n in found.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if shader and found.name.startswith("light"):
            shader.inputs["Emission Color"].default_value = (1, 1, 1, 1)
            shader.inputs["Emission Strength"].default_value = 9 * strength
        elif shader:  # helle Flächen, damit der Schein auch auf Schwarz zu sehen ist
            shader.inputs["Roughness"].default_value = max(0.35, shader.inputs["Roughness"].default_value)
    scene.cycles.samples = samples
    scene.view_settings.view_transform, scene.view_settings.look = "Standard", "None"
    scene.view_settings.exposure = 0.6
    scene.render.filepath = str(CACHE / "licht.png")
    bpy.ops.render.render(write_still=True)
    lit = np.asarray(Image.open(CACHE / "licht.png").convert("RGBA")).astype(float)
    level = lit[..., :3].max(axis=2) * lit[..., 3] / 255
    white = np.full((*level.shape, 3), 255.0)
    Image.fromarray(np.dstack((white, level)).round().astype(np.uint8), "RGBA").resize(size, Image.LANCZOS).save(target, optimize=True)


def fade(target: Path, border: float = 0.09, shadow: float = 0.7) -> None:
    """Der Schatten läuft vor dem Bildrand aus"""
    image = np.asarray(Image.open(target).convert("RGBA")).astype(float)
    rows, cols = image.shape[:2]
    ys, xs = np.mgrid[0:rows, 0:cols]
    rim = np.clip(np.minimum(np.minimum(xs, cols - 1 - xs) / cols, np.minimum(ys, rows - 1 - ys) / rows) / border, 0, 1)
    weak = np.clip((250 - image[..., 3]) / 40, 0, 1) * (image[..., :3].max(axis=2) < 30)  # nur Schatten, keine Kanten
    image[..., 3] *= 1 - weak * (1 - shadow * rim * rim * (3 - 2 * rim))
    Image.fromarray(image.round().astype(np.uint8), "RGBA").save(target, optimize=True)

