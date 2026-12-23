"""Rendert Headsets, Mauspad, Touchpad, Tastenfeld und Empfänger als PNG mit Tiefe, Material und weichem Licht.

Aufruf: python tools/geraete3d.py [Name ...] [--entwurf]
Jedes Gerät besteht aus Teilen, die ihren Abstand zu einem Punkt kennen. Strahlen tasten sich daran entlang. Was
leuchten kann, landet zusätzlich als weiße Maske in ``<name>-licht.png``; die Oberfläche färbt sie zur Laufzeit ein.
"""

from __future__ import annotations

import os
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import pairwise
from multiprocessing import get_context
from pathlib import Path

import numpy as np
from PIL import Image

TARGET = Path(__file__).resolve().parent.parent / "desktopmanager/assets/devices"
SIZE, FINE = 600, 3  # Kantenlänge und Überabtastung
FAR = 12.0
F = np.float32


# ---- Formen. Alle nehmen Koordinatenfelder und geben den Abstand zurück ----

def norm(*parts):
    return np.sqrt(sum(p * p for p in parts))


def box(x, y, z, hx, hy, hz, r=0.0):
    qx, qy, qz = np.abs(x) - hx + r, np.abs(y) - hy + r, np.abs(z) - hz + r
    inner = np.minimum(np.maximum(np.maximum(qx, qy), qz), 0)
    return norm(np.maximum(qx, 0), np.maximum(qy, 0), np.maximum(qz, 0)) + inner - r


def rect(x, y, hx, hy, r=0.0):
    qx, qy = np.abs(x) - hx + r, np.abs(y) - hy + r
    return norm(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r


def oval(y, z, a, b, n=2.0):
    """Superellipse mit den Halbachsen a und b, n = 2 ist eine Ellipse"""
    ay, az = np.abs(y) / a + 1e-6, np.abs(z) / b + 1e-6
    if n == 2.0:
        f = np.sqrt(ay * ay + az * az)
        gy, gz = ay / f / a, az / f / b
    else:
        f = (ay ** n + az ** n) ** (1 / n)
        gy, gz = (ay / f) ** (n - 1) / a, (az / f) ** (n - 1) / b
    return (f - 1) / np.sqrt(gy * gy + gz * gz)


def prism(flat, x, h, r=0.0):
    """Zieht einen flachen Umriss auf die Dicke 2h, Kanten mit Radius r"""
    a, b = flat + r, np.abs(x) - h + r
    return norm(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - r


def smooth(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def turn(a, b, degrees):
    c, s = F(np.cos(np.radians(degrees))), F(np.sin(np.radians(degrees)))
    return c * a + s * b, c * b - s * a


def curve(points, count=14):
    """Weiche Linie durch alle Punkte (Catmull-Rom)"""
    p = np.array(points, F)
    p = np.vstack((2 * p[0] - p[1], p, 2 * p[-1] - p[-2]))
    out = []
    for i in range(1, len(p) - 2):
        for t in np.linspace(0, 1, count, endpoint=False):
            out.append(0.5 * (2 * p[i] + (p[i + 1] - p[i - 1]) * t + (2 * p[i - 1] - 5 * p[i] + 4 * p[i + 1] - p[i + 2]) * t * t
                              + (3 * p[i] - p[i - 1] - 3 * p[i + 1] + p[i + 2]) * t ** 3))
    return np.array([*out, p[-2]], F)


def tube(x, y, z, line, radius, ribs=0.0, step=0.05):
    """Schlauch entlang einer Linie; ``radius`` darf vom Anfang zum Ende wechseln"""
    best, along = np.full_like(x, 1e9), np.zeros_like(x)
    done = 0.0
    r0, r1 = radius if isinstance(radius, tuple) else (radius, radius)
    whole = float(np.linalg.norm(np.diff(line, axis=0), axis=1).sum())
    for a, b in pairwise(line):
        d = b - a
        length = float(np.sqrt((d * d).sum()))
        px, py, pz = x - a[0], y - a[1], z - a[2]
        t = np.clip((px * d[0] + py * d[1] + pz * d[2]) / (length * length), 0, 1)
        dist = (px - t * d[0]) ** 2 + (py - t * d[1]) ** 2 + (pz - t * d[2]) ** 2
        near = dist < best
        best = np.where(near, dist, best)
        along = np.where(near, done + t * length, along)
        done += length
    r = r0 + (r1 - r0) * along / whole
    if ribs:
        r = r - ribs * (0.5 + 0.5 * np.cos(along * (2 * np.pi / step)))
    return np.sqrt(best) - r


# ---- Oberflächen ----

@dataclass(frozen=True)
class Material:
    colour: tuple[float, float, float]
    rough: float = 0.4
    gloss: float = 1.0
    metal: float = 0.0
    sheen: float = 0.0  # heller Flaum am Rand, für Stoff und Velours
    bump: Callable | None = None  # Höhe der Feinstruktur
    light: bool = False
    printed: Callable | None = None  # Aufdruck: Faktor auf die Farbe


_RNG = np.random.default_rng(8)
_NOISE = _RNG.standard_normal((48, 48, 48)).astype(F)


def noise(x, y, z):
    """Glattes Rauschen, etwa -1 bis 1"""
    ix, iy, iz = np.floor(x), np.floor(y), np.floor(z)
    fx, fy, fz = x - ix, y - iy, z - iz
    fx, fy, fz = (f * f * (3 - 2 * f) for f in (fx, fy, fz))
    ix, iy, iz = (i.astype(np.int32) for i in (ix, iy, iz))
    total = 0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                w = (fx if a else 1 - fx) * (fy if b else 1 - fy) * (fz if c else 1 - fz)
                total = total + w * _NOISE[(ix + a) % 48, (iy + b) % 48, (iz + c) % 48]
    return total


def grain(scale, depth):
    return lambda x, y, z: noise(x * scale, y * scale, z * scale) * depth


def leather(x, y, z):
    return noise(x * 88, y * 88, z * 88) * 0.00020 + noise(x * 12 + 4, y * 9, z * 12) * 0.0005


def fluff(x, y, z):
    return noise(x * 70, y * 70, z * 70) * 0.0010 + noise(x * 22, y * 22, z * 22) * 0.0012


def weave(x, y, z):
    return (np.sin(x * 210) * np.sin(y * 210) + np.sin(z * 210) * np.sin(y * 210 + 1.6)) * 0.0008


def cloth(x, y, z):
    return np.sin(x * 260) * np.sin(z * 260) * 0.0004 + noise(x * 90, y * 90, z * 90) * 0.0002


def contours(x, y, z):
    """Höhenlinien, Ton in Ton aufgedruckt"""
    level = (noise(x * 1.7 + 5, y * 0 + 3.5, z * 1.7 + 9) + 0.4 * noise(x * 3.1, y * 0 + 7.5, z * 3.1)) * 4.5
    slope = np.abs(level - np.round(level))
    return 1 + 1.5 * np.clip(1 - slope / 0.085, 0, 1)


def brushed(x, y, z):
    return noise(x * 9, y * 9, z * 160) * 0.00012


PLASTIC = Material((0.030, 0.034, 0.045), 0.34, 1.35, bump=grain(120, 0.00012))
SHELL = Material((0.044, 0.050, 0.066), 0.25, 1.6, bump=grain(120, 0.00008))
SATIN = Material((0.018, 0.020, 0.028), 0.16, 1.7)
RUBBER = Material((0.016, 0.018, 0.023), 0.62, 0.7, bump=grain(100, 0.00018))
LEATHER = Material((0.022, 0.024, 0.030), 0.46, 1.4, sheen=0.05, bump=leather)
CLOTH = Material((0.032, 0.036, 0.047), 0.9, 0.25, sheen=0.22, bump=weave)
MAT = Material((0.026, 0.030, 0.040), 0.9, 0.2, sheen=0.10, bump=cloth, printed=contours)
VELOUR = Material((0.150, 0.158, 0.175), 1.0, 0.05, sheen=0.55, bump=fluff)
FOAM = Material((0.014, 0.015, 0.019), 1.0, 0.1, sheen=0.16, bump=fluff)
METAL = Material((0.44, 0.47, 0.52), 0.30, 1.0, metal=1.0, bump=brushed)
CHROME = Material((0.50, 0.53, 0.58), 0.14, 1.0, metal=1.0)
GOLD = Material((0.80, 0.55, 0.22), 0.2, 1.0, metal=1.0)
GLASS = Material((0.020, 0.023, 0.032), 0.10, 1.5)
BLACK = Material((0.004, 0.004, 0.006), 0.9, 0.2)
LIGHT = Material((0.30, 0.32, 0.36), 0.35, 0.8, light=True)


@dataclass
class Part:
    shape: Callable
    skin: Material
    centre: tuple[float, float, float]
    reach: float
    fold: bool = False  # links und rechts gleich


@dataclass
class Scene:
    parts: list[Part]
    yaw: float
    pitch: float
    middle: tuple[float, float, float]
    span: float  # sichtbare Breite in der Mitte
    floor: float
    shadow: float = 0.62
    away: float = 7.0
    exposure: float = 1.55
    basis: tuple = field(init=False)

    def __post_init__(self):
        a, b = np.radians(self.yaw), np.radians(self.pitch)
        back = np.array((np.sin(a) * np.cos(b), np.sin(b), np.cos(a) * np.cos(b)))  # vom Gerät zum Auge
        right = np.array((np.cos(a), 0, -np.sin(a)))
        self.basis = tuple(v.astype(F) for v in (right, np.cross(back, right), back))

    def distance(self, x, y, z, which=False, only=None):
        """Kleinster Abstand. Teile, deren Hüllkugel weiter weg ist als der bisher beste Wert, entfallen."""
        best = np.full(x.shape, 1e3, F)
        index = np.zeros(x.shape, np.int16)
        lower = []
        for part in self.parts:
            px = np.abs(x) if part.fold else x
            cx, cy, cz = part.centre
            lower.append(norm(px - cx, y - cy, z - cz) - part.reach)
        for i in np.argsort([low.mean() if low.size else 0 for low in lower]):
            part = self.parts[i]
            if only is not None and part.skin.light != only:
                continue
            at = np.flatnonzero(lower[i] < best)
            if not at.size:
                continue
            px = x[at]
            d = part.shape(np.abs(px) if part.fold else px, y[at], z[at]).astype(F)
            near = d < best[at]
            best[at[near]] = d[near]
            index[at[near]] = i
        return (best, index) if which else best


def march(scene, o, d, start, stop, steps=90, eps=0.0012):
    """Weg bis zur Oberfläche, unendlich wenn nichts im Weg steht"""
    t = start.copy()
    alive = np.arange(t.size)
    hit = np.full(t.size, np.inf, F)
    for _ in range(steps):
        p = [o[k][alive] + d[k][alive] * t[alive] for k in range(3)]
        dist = scene.distance(*p)
        done = dist < eps
        hit[alive[done]] = t[alive[done]]
        t[alive] += np.maximum(dist * 0.86, eps * 0.6)
        alive = alive[~done & (t[alive] < stop[alive])]
        if not alive.size:
            break
    return hit


def shade(scene, o, d, reach, softness, steps=30, start=0.02):
    """Anteil des Lichts, der ankommt: 1 frei, 0 verdeckt"""
    light = np.ones(o[0].shape, F)
    t = np.full(o[0].shape, start, F)
    alive = np.arange(light.size)
    for _ in range(steps):
        if not alive.size:
            break
        p = [o[k][alive] + d[k][alive] * t[alive] for k in range(3)]
        dist = scene.distance(*p)
        light[alive] = np.minimum(light[alive], np.clip(0.5 + 0.5 * dist / (softness * t[alive]), 0, 1))
        t[alive] += np.clip(np.abs(dist) * 0.7, 0.02, 0.25)
        alive = alive[(light[alive] > 0.01) & (t[alive] < reach)]
    return light * light * (3 - 2 * light)


def window(value, low, high, soft):
    def edge(v):
        v = np.clip(v, 0, 1)
        return v * v * (3 - 2 * v)
    return edge((value - low) / soft + 0.5) * edge((high - value) / soft + 0.5)


def studio(rx, ry, rz, rough):
    """Was sich spiegelt: Leuchtflächen links oben, rechts und als Kante hinten. Achsen der Kamera."""
    soft = 0.06 + rough * 0.75
    wide = 1 / (1 + rough * 0.5)
    left = 2.7 * window(rx, -0.92, -0.38, soft) * window(ry, -0.25, 0.80, soft) * window(rz, -0.5, 1.2, 0.5)
    right = 1.6 * window(rx, 0.66, 0.95, soft * 0.7) * window(ry, -0.6, 0.7, soft)
    top = 1.9 * window(ry, 0.62, 0.96, soft * 0.8) * window(rx, -0.55, 0.65, soft)
    back = 0.9 * window(rz, -1.1, -0.45, soft) * window(ry, -0.35, 0.9, soft)
    return (left + right + top + back) * wide + 0.05 + 0.10 * np.clip(ry, 0, 1)


def unit(x, y, z):
    n = np.maximum(norm(x, y, z), 1e-9)
    return x / n, y / n, z / n


def strip(args):
    """Rechnet einen Streifen des Bildes: Farbe vormultipliziert, Deckung, Lichtmaske"""
    scene, size, rows = args
    right, up, back = scene.basis
    ys, xs = np.mgrid[rows[0]:rows[1], 0:size].astype(F)
    u = ((xs + 0.5) / size - 0.5).ravel() * scene.span
    v = (0.5 - (ys + 0.5) / size).ravel() * scene.span
    eye = np.array(scene.middle, F) + back * scene.away
    d = unit(*(right[k] * u + up[k] * v - back[k] * scene.away for k in range(3)))
    o = [np.full(u.shape, eye[k], F) for k in range(3)]
    count = u.size
    colour, alpha, glow = np.zeros((count, 3), F), np.zeros(count, F), np.zeros(count, F)

    ground = np.where(d[1] < -1e-4, (scene.floor - o[1]) / np.minimum(d[1], -1e-4), FAR * 9)
    hit = march(scene, o, d, np.full(count, scene.away - 2.6, F), np.minimum(ground, scene.away + 4).astype(F))
    seen = np.flatnonzero(np.isfinite(hit))
    if seen.size:
        colour[seen], glow[seen] = surface(scene, [a[seen] for a in o], [a[seen] for a in d], hit[seen])
        alpha[seen] = 1

    # Boden: nur Schatten und der Schein der Lichter, sonst durchsichtig
    free = np.flatnonzero(~np.isfinite(hit) & (ground < scene.away + 4))
    if free.size:
        rim = 0.5 - np.maximum(np.abs(u), np.abs(v))[free] / scene.span  # am Bildrand muss alles auslaufen
        rim = np.clip(rim / 0.09, 0, 1) ** 1.5
        p = [o[k][free] + d[k][free] * ground[free] for k in range(3)]
        p[1] = np.full(free.size, scene.floor + 0.002, F)
        dark = np.zeros(free.size, F)
        lights = ((0.0, 1.0, 0.0, 0.42), (-0.45, 0.85, 0.30, 0.34), (0.35, 0.9, 0.25, 0.24))
        for lx, ly, lz, share in lights:
            sun = unit(*(np.full(free.size, right[k] * lx + (k == 1) * ly + back[k] * lz, F) for k in range(3)))
            dark += share * (1 - shade(scene, p, sun, 2.6, 0.55, 40, 0.03))
        mid = np.array(scene.middle, F)
        fade = np.clip(1.25 - norm(p[0] - mid[0], p[2] - mid[2]) / (scene.span * 0.52), 0, 1)
        alpha[free] = np.clip(dark, 0, 1) * scene.shadow * np.minimum(fade * 2, 1) * rim
        if any(part.skin.light for part in scene.parts):
            far = scene.distance(*p, only=True)
            glow[free] = 0.34 * np.exp(-np.maximum(far, 0) / 0.10) * np.minimum(fade * 2, 1) * rim
    return rows[0], np.dstack([c.reshape(-1, size) for c in (*colour.T, alpha, glow)])


def surface(scene, o, d, t):
    right, up, back = scene.basis
    p = [o[k] + d[k] * t for k in range(3)]
    _, index = scene.distance(*p, which=True)
    count = t.size
    n = [np.zeros(count, F) for _ in range(3)]
    fields = {key: np.zeros(count, F) for key in ("rough", "gloss", "metal", "sheen", "light")}
    albedo = np.zeros((count, 3), F)
    tetra = ((1, -1, -1), (-1, -1, 1), (-1, 1, -1), (1, 1, 1))
    for i in np.unique(index):
        part, at = scene.parts[i], np.flatnonzero(index == i)
        q = [a[at] for a in p]
        for sx, sy, sz in tetra:
            e = 0.0018
            x, y, z = q[0] + sx * e, q[1] + sy * e, q[2] + sz * e
            value = part.shape(np.abs(x) if part.fold else x, y, z)
            if part.skin.bump:
                value = value - part.skin.bump(x, y, z)
            for k, sign in enumerate((sx, sy, sz)):
                n[k][at] += sign * value
        for key, store in fields.items():
            store[at] = getattr(part.skin, key)
        albedo[at] = part.skin.colour
        if part.skin.printed:
            albedo[at] *= part.skin.printed(*q)[:, None]
    n = list(unit(*n))
    lift = [p[k] + n[k] * 0.012 for k in range(3)]

    def axes(v):
        return tuple(v[0] * a[0] + v[1] * a[1] + v[2] * a[2] for a in (right, up, back))

    facing = -(n[0] * d[0] + n[1] * d[1] + n[2] * d[2])
    rays = [d[k] + 2 * facing * n[k] for k in range(3)]
    facing = np.clip(facing, 0, 1)
    ny = axes(n)[1]
    # Umgebungsverdeckung
    open_sky = np.zeros(count, F)
    for far, share in ((0.03, 0.30), (0.09, 0.30), (0.22, 0.25), (0.5, 0.15)):
        open_sky += share * np.clip(scene.distance(*(p[k] + n[k] * far for k in range(3))) / far, 0, 1)
    open_sky = 0.12 + 0.88 * open_sky * np.clip(0.55 + (p[1] - scene.floor) * 0.9, 0, 1)
    # Hauptlicht links oben vorn, Aufheller rechts, Kantenlicht von hinten
    diffuse = np.zeros(count, F)
    for (lx, ly, lz), power, soft in (((-0.55, 0.70, 0.55), 1.25, 0.22), ((0.80, 0.25, 0.45), 0.34, 0.5), ((0.1, 0.6, -0.8), 0.45, 0.4)):
        sun = unit(*(np.full(count, right[k] * lx + up[k] * ly + back[k] * lz, F) for k in range(3)))
        lit = np.clip((n[0] * sun[0] + n[1] * sun[1] + n[2] * sun[2] + 0.12) / 1.12, 0, 1)
        at = np.flatnonzero(lit > 0.01)
        lit[at] *= shade(scene, [a[at] for a in lift], [a[at] for a in sun], 2.4, soft)
        diffuse += power * lit
    diffuse += (0.22 + 0.18 * ny) * open_sky
    # Nahe Leuchtflächen: Auch ebene Flächen zeigen so einen Verlauf
    place = axes([p[k] - scene.middle[k] for k in range(3)])
    mirror = studio(*(a + 0.30 * b for a, b in zip(axes(rays), place, strict=True)), fields["rough"])
    free = shade(scene, lift, rays, 1.6, 0.45, 12, 0.03)
    mirror *= (0.18 + 0.82 * free) * (0.35 + 0.65 * open_sky)
    edge = (1 - facing) ** 5
    base = 0.045 + (1 - 0.045) * edge * (1 - 0.72 * fields["rough"])
    spec = mirror * fields["gloss"] * base * (1.25 - fields["rough"])
    metal = fields["metal"][:, None]
    tint = np.array((0.92, 0.96, 1.05), F)
    linear = albedo * diffuse[:, None] * (1 - 0.88 * metal) + spec[:, None] * tint * (1 - metal)
    linear += metal * albedo * (mirror * (0.75 + 0.6 * edge))[:, None]
    fuzz = fields["sheen"] * (1 - facing) ** 2.2 * (0.25 + 0.75 * np.clip(diffuse, 0, 1.2)) * open_sky
    linear += fuzz[:, None] * (0.10 + albedo) * tint
    linear *= scene.exposure
    linear = linear * (1 + linear * 0.12) / (1 + linear)
    srgb = np.where(linear <= 0.0031308, linear * 12.92, 1.055 * np.clip(linear, 1e-6, None) ** (1 / 2.4) - 0.055)
    glow = np.zeros(count, F)
    if fields["light"].any() or any(part.skin.light for part in scene.parts):
        step = 0.02
        far = scene.distance(*lift, only=True)
        ahead = scene.distance(*(lift[k] + n[k] * step for k in range(3)), only=True)
        toward = np.clip(0.45 + 0.75 * (far - ahead) / step, 0, 1)
        glow = 0.62 * np.exp(-np.maximum(far, 0) / 0.055) * toward
        glow = np.where(fields["light"] > 0, 1.0, glow)
    return np.clip(srgb, 0, 1), glow


def render(scene: Scene, fine: int = FINE, size: int = SIZE) -> tuple[Image.Image, Image.Image | None]:
    big = size * fine
    rows = 40
    jobs = [(scene, big, (y, min(big, y + rows))) for y in range(0, big, rows)]
    with get_context("fork").Pool(min(4, os.cpu_count() or 1), _JOBS.extend, (jobs,)) as pool:  # Formen lassen sich nur vererben
        stripes = sorted(pool.imap_unordered(_job, range(len(jobs))), key=lambda s: s[0])
    whole = np.vstack([s[1] for s in stripes])
    whole[..., :3] *= whole[..., 3:4]
    small = whole.reshape(size, fine, size, fine, 5).mean(axis=(1, 3))
    alpha = small[..., 3:4]
    rgb = small[..., :3] / np.maximum(alpha, 1e-4)
    image = Image.fromarray((np.clip(np.dstack((rgb, alpha)), 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")
    light = None
    if any(part.skin.light for part in scene.parts):
        glow = (np.clip(small[..., 4], 0, 1) * 255 + 0.5).astype(np.uint8)
        light = Image.merge("RGBA", (*[Image.new("L", (size, size), 255)] * 3, Image.fromarray(glow)))
    return image, light


_JOBS: list = []


def _job(index: int):
    return strip(_JOBS[index])


# ---- Geräte ----

def bow(x, y, radius, middle):
    """Abstand zur Mittellinie eines Bügels: oben Halbkreis, darunter gerade Schenkel"""
    return np.where(y > middle, norm(x, y - middle), np.abs(x)) - radius


def headset() -> Scene:
    """Gaming-Headset: ovale Muscheln mit Lichtring, Kunststoffbügel, Stoffband darunter"""
    cx, cy = 0.93, -0.50

    def cup(x, y, z):  # Achse nach außen, leicht nach innen geneigt
        u, v = turn(x - cx, y - cy, -5)
        u, w = turn(u, z, 7)
        return u, v, w

    def shell(x, y, z):
        u, v, w = cup(x, y, z)
        edge = oval(v, w, 0.585, 0.455, 2.35)
        body = prism(edge, u, 0.135, 0.085)
        dome = norm(np.maximum(edge + 0.16, 0), u + 0.02) - 0.20
        body = smooth(body, np.maximum(dome, edge + 0.05), 0.05)
        return np.maximum(body, -(np.maximum(np.abs(u + 0.045) - 0.007, np.abs(edge) - 0.014)))  # Fuge

    def plate(x, y, z):
        u, v, w = cup(x, y, z)
        edge = oval(v, w, 0.355, 0.255, 2.35)
        return prism(edge, u - 0.10, 0.085, 0.022)

    def grid(x, y, z):  # gelochtes Feld in der Deckplatte
        u, v, w = cup(x, y, z)
        edge = oval(v, w, 0.255, 0.165, 2.35)
        a, b = w / 0.050, v / 0.0433
        row = np.round(b)
        shift = (row % 2) * 0.5
        hole = norm((a - shift - np.round(a - shift)) * 0.050, (b - row) * 0.0433) - 0.0155
        return np.maximum(prism(edge, u - 0.10, 0.094, 0.008), -np.maximum(hole, 0.165 - u))

    def ring(x, y, z):
        u, v, w = cup(x, y, z)
        edge = oval(v, w, 0.375, 0.275, 2.35)
        return prism(np.abs(edge) - 0.017, u - 0.10, 0.083, 0.010)

    def pad(x, y, z):
        u, v, w = cup(x, y, z)
        edge = oval(v, w, 0.440, 0.310, 2.35)
        seam = 0.010 * np.exp(-((u + 0.245) / 0.012) ** 2)
        return norm(np.maximum(np.abs(edge) - 0.035, 0), np.maximum(np.abs(u + 0.225) - 0.045, 0)) - 0.105 + seam

    def inner(x, y, z):
        u, v, w = cup(x, y, z)
        return prism(oval(v, w, 0.44, 0.31, 2.35), u + 0.16, 0.02)

    def band(x, y, z):
        off = bow(x, y, 0.955, 0.24)
        width = 0.105 + 0.075 * np.clip((y - 0.1) / 1.0, 0, 1)
        return np.maximum(rect(off, z, 0.028, width, 0.024), -0.02 - y)

    def rim(x, y, z):  # schmale Auflage auf dem Bügel
        off = bow(x, y, 0.955, 0.24)
        width = 0.050 + 0.045 * np.clip((y - 0.1) / 1.0, 0, 1)
        return np.maximum(rect(off - 0.024, z, 0.014, width, 0.010), 0.38 - y)

    def strap(x, y, z):
        off = oval(x, y - 0.17, 0.930, 0.790)
        sag = 0.012 * np.cos(np.clip(z / 0.16, -1.5, 1.5) * 1.5)
        width = 0.085 + 0.070 * np.clip((y - 0.2) / 0.45, 0, 1)
        return np.maximum(rect(off + sag, z, 0.018, width, 0.016), 0.17 - y)

    def slider(x, y, z):
        off = np.abs(x) - 0.957
        d = rect(off, z, 0.044, 0.120, 0.035)
        d = prism(d, y - 0.10, 0.150, 0.03)
        return np.maximum(d, -box(off - 0.05, y - 0.12, z, 0.012, 0.085, 0.030, 0.008))

    def fork(x, y, z):  # Gabel um die obere Hälfte der Muschel
        u, v, w = cup(x, y, z)
        edge = oval(v, w, 0.640, 0.510, 2.35)
        d = rect(edge, u + 0.005, 0.028, 0.062, 0.024)
        return np.maximum(d, -0.10 - v)

    def pivot(x, y, z):
        u, v, w = cup(x, y, z)
        return prism(norm(v + 0.07, u + 0.005) - 0.075, np.abs(w) - 0.475, 0.065, 0.02)

    def wheel(x, y, z):  # Lautstärkerad hinten an der Muschel
        u, v, w = cup(x, y, z)
        angle = np.arctan2(v + 0.30, w + 0.36)
        return prism(norm(v + 0.30, w + 0.36) - 0.085 + 0.004 * np.cos(angle * 26), u + 0.01, 0.030, 0.008)

    arm = curve([(0.96, -0.66, 0.36), (0.965, -0.76, 0.56), (0.90, -0.83, 0.80), (0.72, -0.87, 1.00), (0.50, -0.88, 1.10)], 6)
    tip = arm[-1]
    way = arm[-1] - arm[-3]
    way = way / np.linalg.norm(way)

    def boom(x, y, z):
        return tube(x, y, z, arm, (0.036, 0.026), 0.0028, 0.034)

    def socket(x, y, z):
        return tube(x, y, z, arm[:4], (0.062, 0.050))

    def foam(x, y, z):
        px, py, pz = x - tip[0] - way[0] * 0.07, y - tip[1] - way[1] * 0.07, z - tip[2] - way[2] * 0.07
        t = np.clip(px * way[0] + py * way[1] + pz * way[2], -0.075, 0.075)
        return norm(px - t * way[0], py - t * way[1], pz - t * way[2]) - 0.078

    c = (cx, cy, 0)
    return Scene([
        Part(shell, SHELL, c, 0.66, True), Part(plate, PLASTIC, c, 0.44, True), Part(grid, SATIN, c, 0.36, True),
        Part(ring, LIGHT, c, 0.45, True), Part(pad, LEATHER, (cx - 0.22, cy, 0), 0.64, True),
        Part(inner, CLOTH, (cx - 0.2, cy, 0), 0.5, True),
        Part(band, PLASTIC, (0.5, 0.65, 0), 0.95, True), Part(rim, SATIN, (0.45, 0.8, 0), 0.75, True),
        Part(strap, CLOTH, (0.45, 0.56, 0), 0.72, True),
        Part(slider, SHELL, (0.957, 0.10, 0), 0.22, True), Part(fork, PLASTIC, (cx, cy + 0.25, 0), 0.72, True),
        Part(pivot, SHELL, (cx, cy - 0.05, 0), 0.6, True), Part(wheel, RUBBER, (cx, cy - 0.3, -0.36), 0.16),
        Part(boom, RUBBER, (0.80, -0.80, 0.72), 0.62), Part(socket, SHELL, (0.96, -0.72, 0.46), 0.25),
        Part(foam, FOAM, tuple(tip), 0.25),
    ], yaw=36, pitch=10, middle=(0.0, -0.02, 0.16), span=2.72, floor=-1.10)


def headphones() -> Scene:
    """Studio-Hörer: runde Muscheln, Veloursposter, Metallgabeln, gepolsterter Bügel"""
    cx, cy = 0.90, -0.46

    def cup(x, y, z):
        u, v = turn(x - cx, y - cy, -4)
        u, w = turn(u, z, 6)
        return u, v, w

    def shell(x, y, z):
        u, v, w = cup(x, y, z)
        r = norm(v, w)
        body = prism(r - 0.490, u, 0.115, 0.050)
        body = smooth(body, prism(r - 0.400, u - 0.10, 0.080, 0.060), 0.030)
        return np.maximum(body, -np.maximum(np.abs(u - 0.035) - 0.006, np.abs(r - 0.49) - 0.013))

    def cap(x, y, z):  # Metallring und Deckel mit feinen Rillen
        u, v, w = cup(x, y, z)
        r = norm(v, w)
        return prism(np.abs(r - 0.318) - 0.016, u - 0.12, 0.072, 0.008)

    def lid(x, y, z):
        u, v, w = cup(x, y, z)
        r = norm(v, w)
        groove = 0.0035 * np.cos(r * 2 * np.pi / 0.028) * (r > 0.13)
        return prism(r - 0.300, u - 0.12 - 0.02 * (1 - (r / 0.3) ** 2), 0.066, 0.012) + groove

    def pad(x, y, z):
        u, v, w = cup(x, y, z)
        r = norm(v, w)
        return norm(np.maximum(np.abs(r - 0.365) - 0.040, 0), np.maximum(np.abs(u + 0.205) - 0.035, 0)) - 0.108

    def inner(x, y, z):
        u, v, w = cup(x, y, z)
        return prism(norm(v, w) - 0.36, u + 0.15, 0.02)

    def fork(x, y, z):
        u, v, w = cup(x, y, z)
        r = norm(v, w)
        d = rect(r - 0.545, u - 0.01, 0.013, 0.048, 0.010)
        return np.maximum(d, -0.02 - v)

    def pivot(x, y, z):
        u, v, w = cup(x, y, z)
        return prism(norm(v, u - 0.01) - 0.055, np.abs(w) - 0.525, 0.052, 0.012)

    def rail(x, y, z):  # Schiene zwischen Gabel und Bügel
        off = np.abs(x) - 0.945
        d = box(off, y - 0.17, z, 0.011, 0.19, 0.050, 0.008)
        notch = np.maximum(np.abs((y / 0.034) - np.round(y / 0.034)) * 0.034 - 0.005, np.abs(z) - 0.022)
        return np.maximum(d, -np.maximum(notch, 0.006 - off))

    def holder(x, y, z):
        off = np.abs(x) - 0.948
        return box(off, y - 0.36, z, 0.040, 0.120, 0.085, 0.032)

    def screw(x, y, z):
        off = np.abs(x) - 0.988
        r = norm(y - 0.33, z)
        return np.maximum(prism(r - 0.036, off, 0.010, 0.004), -np.maximum(np.abs(z) - 0.005, 0.003 - off))

    def cushion(x, y, z):  # Bügelpolster mit Nähten quer
        angle = np.arctan2(x, y - 0.36)
        off = norm(x, y - 0.36) - 0.900
        fat = 0.052 + 0.016 * np.cos(np.clip(angle / 1.25, -1, 1) * np.pi / 2)
        rows = angle / 0.31
        seam = np.abs(rows - np.round(rows)) * 0.31 * 0.9
        fat = fat - 0.012 * np.exp(-(seam / 0.013) ** 2)
        end = np.maximum(np.abs(angle) - 1.24, 0) * 0.9  # läuft rund aus
        return norm(np.maximum(np.abs(off + 0.012) - 0.020, 0), np.maximum(np.abs(z) - 0.105, 0), end) - fat

    def spine(x, y, z):  # Metallband auf dem Polster
        angle = np.arctan2(x, y - 0.36)
        off = norm(x, y - 0.36) - 0.968
        return np.maximum(rect(off, z, 0.012, 0.060, 0.008), np.abs(angle) * 0.95 - 1.50)

    arm = curve([(0.92, -0.62, 0.40), (0.95, -0.72, 0.58), (0.90, -0.80, 0.80), (0.72, -0.84, 0.99), (0.50, -0.85, 1.08)], 6)
    tip = arm[-1]
    way = arm[-1] - arm[-3]
    way = way / np.linalg.norm(way)

    def boom(x, y, z):
        return tube(x, y, z, arm, 0.021, 0.0035, 0.026)

    def socket(x, y, z):
        return tube(x, y, z, arm[:5], (0.058, 0.036))

    def capsule(x, y, z):
        px, py, pz = x - tip[0] - way[0] * 0.05, y - tip[1] - way[1] * 0.05, z - tip[2] - way[2] * 0.05
        t = np.clip(px * way[0] + py * way[1] + pz * way[2], -0.08, 0.08)
        return norm(px - t * way[0], py - t * way[1], pz - t * way[2]) - 0.070

    c = (cx, cy, 0)
    return Scene([
        Part(shell, PLASTIC, c, 0.56, True), Part(cap, METAL, (cx + 0.12, cy, 0), 0.36, True), Part(lid, SATIN, (cx + 0.1, cy, 0), 0.34, True),
        Part(pad, VELOUR, (cx - 0.2, cy, 0), 0.56, True), Part(inner, CLOTH, (cx - 0.15, cy, 0), 0.4, True),
        Part(fork, METAL, (cx, cy + 0.25, 0), 0.65, True), Part(pivot, CHROME, c, 0.62, True),
        Part(rail, METAL, (0.945, 0.17, 0), 0.22, True), Part(holder, PLASTIC, (0.948, 0.36, 0), 0.17, True),
        Part(screw, CHROME, (0.988, 0.33, 0), 0.05, True),
        Part(cushion, LEATHER, (0.45, 0.80, 0), 0.80, True), Part(spine, METAL, (0.45, 0.80, 0), 0.80, True),
        Part(boom, RUBBER, (0.80, -0.76, 0.72), 0.62), Part(socket, PLASTIC, (0.94, -0.70, 0.52), 0.28),
        Part(capsule, FOAM, tuple(tip), 0.24),
    ], yaw=36, pitch=10, middle=(0.0, 0.08, 0.16), span=2.72, floor=-0.99)


def mousemat() -> Scene:
    """Breites Mauspad mit leuchtender Kante und Anschlussleiste"""
    def outline(x, z):
        return rect(x, z, 1.50, 0.80, 0.11)

    def top(x, y, z):
        return prism(outline(x, z) + 0.022, y - 0.014, 0.028, 0.012)

    def sole(x, y, z):
        return prism(outline(x, z) + 0.012, y + 0.030, 0.014, 0.005)

    def edge(x, y, z):
        return prism(np.abs(outline(x, z) + 0.012) - 0.017, y - 0.006, 0.020, 0.012)

    def stitch(x, y, z):  # Naht am Rand
        d = np.abs(outline(x, z) + 0.052) - 0.009
        wave = np.cos((x + z) * 2 * np.pi / 0.036) * 0.0035
        return prism(d, y - 0.041, 0.005, 0.004) + wave

    def hub(x, y, z):
        return box(x + 0.95, y - 0.035, z + 0.79, 0.24, 0.062, 0.080, 0.028)

    def button(x, y, z):
        return prism(norm(x + 0.84, z + 0.79) - 0.030, y - 0.100, 0.006, 0.003)

    def lamp(x, y, z):
        return box(x + 1.02, y - 0.097, z + 0.79, 0.075, 0.006, 0.009, 0.004)

    return Scene([
        Part(top, MAT, (0, 0, 0), 1.72), Part(sole, RUBBER, (0, 0, 0), 1.72), Part(edge, LIGHT, (0, 0, 0), 1.74),
        Part(stitch, RUBBER, (0, 0.04, 0), 1.72), Part(hub, SHELL, (-0.95, 0.035, -0.79), 0.28),
        Part(button, CHROME, (-0.84, 0.1, -0.79), 0.05), Part(lamp, LIGHT, (-1.02, 0.097, -0.79), 0.09),
    ], yaw=-20, pitch=40, middle=(0, 0.22, 0.02), span=3.42, floor=-0.045, away=7.5, exposure=1.8)


def touchpad() -> Scene:
    """Flaches Glas auf einem Aluminiumkeil"""
    def local(x, y, z):
        y, z = turn(y, z, 5)
        return x, y, z

    def body(x, y, z):
        x, y, z = local(x, y, z)
        return prism(rect(x, z, 1.02, 0.78, 0.13), y, 0.050, 0.016)

    def glass(x, y, z):
        x, y, z = local(x, y, z)
        d = prism(rect(x, z, 0.985, 0.745, 0.10), y - 0.046, 0.010, 0.006)
        line = np.minimum(np.abs(z - 0.44), np.maximum(np.abs(x), 0.44 - z))  # Tastenfelder am unteren Rand
        return np.maximum(d, -np.maximum(line - 0.004, 0.050 - y))

    def wedge(x, y, z):
        return box(x, y + 0.045, z + 0.60, 0.90, 0.075, 0.10, 0.03)

    def lamp(x, y, z):
        x, y, z = local(x, y, z)
        return box(x, y - 0.056, z - 0.36, 0.10, 0.003, 0.007, 0.003)

    return Scene([
        Part(body, METAL, (0, 0, 0), 1.32), Part(glass, GLASS, (0, 0.046, 0), 1.28), Part(wedge, RUBBER, (0, -0.045, -0.60), 0.96),
        Part(lamp, LIGHT, (0, 0.025, 0.36), 0.14),
    ], yaw=-24, pitch=40, middle=(0, 0.14, 0.02), span=2.62, floor=-0.122, exposure=1.6)


def keypad() -> Scene:
    """Tastenfeld für eine Hand: 4 × 5 Tasten, Daumenblock und Handballenauflage"""
    pitch = 0.272
    cols, rows = 5, 4

    def deck(x, y, z):  # Tastenfeld fällt nach vorn ab
        y, z = turn(y - 0.13, z + 0.30, 6.3)
        return x + 0.12, y, z

    def outline(x, z):
        main = rect(x + 0.12, z + 0.02, 0.79, 0.98, 0.20)
        thumb = rect(*turn(x - 0.74, z - 0.30, 14), 0.25, 0.40, 0.17)
        return smooth(main, thumb, 0.16)

    def body(x, y, z):
        top = 0.16 - 0.10 * np.clip((z + 0.05) / 0.9, -0.9, 1)
        flat = outline(x, z)
        d = prism(flat, y + 0.02 - top / 2, 0.095 + top / 2, 0.055) * 0.92
        a, b, c = deck(x, y, z)
        return np.maximum(d, -box(a, b - 0.10, c, 0.705, 0.10, 0.568, 0.05))

    def tray(x, y, z):  # leuchtet zwischen den Tasten
        a, b, c = deck(x, y, z)
        return box(a, b - 0.005, c, 0.70, 0.012, 0.56, 0.01)

    def keys(x, y, z):
        a, b, c = deck(x, y, z)
        i = np.clip(np.round(a / pitch), -(cols // 2), cols // 2)
        j = np.clip(np.round(c / pitch - 0.5), -rows // 2, rows // 2 - 1)
        a, c = a - i * pitch, c - (j + 0.5) * pitch
        h = b - 0.145
        slope = 0.032 * np.clip(h + 0.06, -0.02, 0.2) / 0.12
        cap = box(a, h, c, 0.118 - slope, 0.075, 0.118 - slope, 0.026) * 0.9
        return np.maximum(cap, -(norm(a, (h - 0.675)) - 0.61))

    def rest(x, y, z):  # weiche Auflage
        px, py, pz = (x + 0.12) / 0.66, (y - 0.120) / 0.105, (z - 0.70) / 0.245
        n = 2.8
        f = (np.abs(px) ** n + np.abs(py) ** n + np.abs(pz) ** n + 1e-6) ** (1 / n)
        return (f - 1) * 0.085

    def stick(x, y, z):
        px, pz = x - 0.80, z - 0.20
        r = norm(px, pz)
        stem = prism(r - 0.045, y - 0.27, 0.10, 0.01)
        head = prism(r - 0.105, y - 0.36, 0.026, 0.020)
        return np.minimum(stem, np.maximum(head, 0.25 - norm(px, y - 0.625, pz)))

    def collar(x, y, z):
        r = norm(x - 0.80, z - 0.20)
        return norm(r - 0.135, y - 0.215) - 0.022

    def bar(x, y, z):  # Daumentaste
        a, c = turn(x - 0.76, z - 0.52, 14)
        return box(a, y - 0.195, c, 0.155, 0.030, 0.060, 0.024)

    def wheel(x, y, z):
        a, c = x - 0.84, z + 0.08
        angle = np.arctan2(y - 0.18, c)
        return prism(norm(y - 0.18, c) - 0.085 + 0.004 * np.cos(angle * 24), a, 0.038, 0.012)

    return Scene([
        Part(body, SHELL, (0.05, 0.08, 0), 1.32), Part(tray, LIGHT, (-0.12, 0.13, -0.30), 0.92),
        Part(keys, PLASTIC, (-0.12, 0.23, -0.30), 0.98), Part(rest, LEATHER, (-0.12, 0.12, 0.70), 0.76),
        Part(stick, RUBBER, (0.80, 0.28, 0.20), 0.18), Part(collar, METAL, (0.80, 0.215, 0.20), 0.17),
        Part(bar, SATIN, (0.76, 0.195, 0.52), 0.19), Part(wheel, RUBBER, (0.84, 0.18, -0.08), 0.11),
    ], yaw=22, pitch=46, middle=(0.06, 0.12, 0.02), span=2.62, floor=-0.10, exposure=1.6)


def chip() -> Scene:
    """Kleiner USB-Empfänger, steht für alles Unbekannte"""
    def cap(x, y, z):
        d = box(x - 0.40, y, z, 0.40, 0.20, 0.47, 0.10)
        ribs = np.minimum(np.abs(x - 0.48), np.minimum(np.abs(x - 0.56), np.abs(x - 0.64)))
        return np.maximum(d, -np.maximum(ribs - 0.012, 0.185 - np.abs(y)))  # drei Griffrillen

    def collar(x, y, z):
        return box(x + 0.015, y, z, 0.035, 0.165, 0.43, 0.03)

    def plug(x, y, z):
        d = box(x + 0.50, y, z, 0.50, 0.125, 0.375, 0.030)
        d = np.maximum(d, -box(x + 0.75, y, z, 0.50, 0.103, 0.350, 0.02))  # hohl
        hole = box(x + 0.52, y - 0.12, np.abs(z) - 0.165, 0.075, 0.06, 0.065, 0.008)
        return np.maximum(d, -hole)

    def tongue(x, y, z):
        return box(x + 0.52, y + 0.045, z, 0.44, 0.040, 0.330, 0.008)

    def pins(x, y, z):
        k = np.clip(np.round(z / 0.165 - 0.5), -2, 1)
        return box(x + 0.62, y - 0.000, z - (k + 0.5) * 0.165, 0.30, 0.010, 0.042, 0.004)

    def lamp(x, y, z):
        return prism(norm(x - 0.24, z) - 0.036, y - 0.199, 0.006, 0.004)

    return Scene([
        Part(cap, SHELL, (0.40, 0, 0), 0.66), Part(collar, RUBBER, (-0.015, 0, 0), 0.47), Part(plug, CHROME, (-0.50, 0, 0), 0.65),
        Part(tongue, BLACK, (-0.52, -0.045, 0), 0.56), Part(pins, GOLD, (-0.62, 0, 0), 0.46), Part(lamp, LIGHT, (0.24, 0.2, 0), 0.05),
    ], yaw=-38, pitch=32, middle=(-0.10, 0.10, 0), span=2.35, floor=-0.205, exposure=1.6)


DEVICES = {f.__name__: f for f in (headset, headphones, mousemat, touchpad, keypad, chip)}


def main() -> None:
    draft = "--entwurf" in sys.argv
    target = Path(os.environ.get("BILDER_ZIEL", TARGET))
    target.mkdir(parents=True, exist_ok=True)
    for name in [a for a in sys.argv[1:] if not a.startswith("--")] or DEVICES:
        start = time.time()
        image, light = render(DEVICES[name](), 1 if draft else FINE)
        for suffix, picture in (("", image), ("-licht", light)):
            if picture:
                picture.save(target / f"{name}{suffix}.png", optimize=True)
        print(name, f"{time.time() - start:.0f} s", (target / f"{name}.png").stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
