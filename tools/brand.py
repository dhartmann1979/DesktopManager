"""Zeichnet Logo, Banner, App-Icon und Favicon im Tafkardarso-Stil neu. Die Fassung im N8 Design macht brand_n8.py.

Aufruf: python tools/brand.py
Vorlage ist das Logo von Tafkardarso (docs/marke/tafkardarso.webp): Neonblau und Violett auf fast schwarzem Blau, der
leuchtende Planet, Kanten im Winkel und der schräge Schriftzug. Der Schriftzug liegt als Pfad in
docs/marke/tafkardarso-schrift.json, alles andere ist in Exo 2 gesetzt und wird ebenfalls zu Pfaden.
"""

from __future__ import annotations

import base64
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

from brand_n8 import ico, png, render, write

from desktopmanager.qt import QtGui, QtWidgets

BRAND, ASSETS = ROOT / "docs/marke", ROOT / "desktopmanager/assets"
HICOLOR = ROOT / "packaging/icons/hicolor"
SIZES = (16, 22, 24, 32, 48, 64, 96, 128, 192, 256, 512)
SMALL = 24  # bis zu dieser Größe die vereinfachte Zeichnung
LETTERS = json.loads((BRAND / "tafkardarso-schrift.json").read_text())  # Feld 844 x 180, der erste Pfad ist das T

DEFS = """
    <linearGradient id="deep" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#0c1547"/><stop offset="0.5" stop-color="#070a24"/><stop offset="1" stop-color="#1d0a45"/>
    </linearGradient>
    <linearGradient id="edge" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#5fe3ff"/><stop offset="0.45" stop-color="#2f7dff"/><stop offset="1" stop-color="#d43cff"/>
    </linearGradient>
    <linearGradient id="ice" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#ffffff"/><stop offset="0.5" stop-color="#f1f8ff"/><stop offset="1" stop-color="#8fcdfb"/>
    </linearGradient>
    <linearGradient id="neon" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#46d4ff"/><stop offset="0.55" stop-color="#5b7bff"/><stop offset="1" stop-color="#d64bff"/>
    </linearGradient>
    <radialGradient id="planet" cx="0.36" cy="0.3" r="0.8">
      <stop offset="0" stop-color="#8fe2ff"/><stop offset="0.35" stop-color="#2f86f2"/><stop offset="0.8" stop-color="#12307f"/><stop offset="1" stop-color="#0a1450"/>
    </radialGradient>
    <radialGradient id="halo">
      <stop offset="0.55" stop-color="#3aa0ff" stop-opacity="0.65"/><stop offset="0.75" stop-color="#3a6bff" stop-opacity="0.22"/><stop offset="1" stop-color="#3a6bff" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="pink"><stop offset="0" stop-color="#e64bff" stop-opacity="0.75"/><stop offset="1" stop-color="#e64bff" stop-opacity="0"/></radialGradient>
    <radialGradient id="cyan"><stop offset="0" stop-color="#46d4ff" stop-opacity="0.7"/><stop offset="1" stop-color="#46d4ff" stop-opacity="0"/></radialGradient>"""
SHELL = "M108 20H404L492 108V404L404 492H108L20 404V108z"  # Rahmen mit abgeschrägten Ecken
MOUSE = "M0 -58C26 -58 38 -40 38 -14V16C38 42 24 58 0 58C-24 58 -38 42 -38 16V-14C-38 -40 -26 -58 0 -58z"


def exo(value: str, x: float, y: float, size: float, fill: str, *, weight: str = "ExtraBold", spacing: float = 0) -> tuple[str, float]:
    """Schriftzug in Exo 2 als Pfad und seine Breite"""
    font = QtGui.QFont("Exo 2", -1, QtGui.QFont.Weight.ExtraBold if weight == "ExtraBold" else QtGui.QFont.Weight.Bold)
    font.setItalic(True)
    font.setPixelSize(200)
    font.setHintingPreference(QtGui.QFont.HintingPreference.PreferNoHinting)
    font.setLetterSpacing(QtGui.QFont.SpacingType.AbsoluteSpacing, spacing * 200 / size)
    if "Exo 2" not in QtGui.QFontInfo(font).family():
        sys.exit("Die Schrift Exo 2 fehlt.")
    scale, path, out, i = size / 200, QtGui.QPainterPath(), [], 0
    path.addText(0, 0, font, value)
    point = lambda e: f"{x + e.x * scale:.1f} {y + e.y * scale:.1f}"
    while i < path.elementCount():
        e = path.elementAt(i)
        if e.isMoveTo():
            out.append(("z" if out else "") + "M" + point(e))
        elif e.isLineTo():
            out.append("L" + point(e))
        else:
            out.append("C" + " ".join(point(path.elementAt(i + n)) for n in range(3)))
            i += 2
        i += 1
    return f'<path fill="{fill}" d="{"".join(out)}z"/>', QtGui.QFontMetricsF(font).horizontalAdvance(value) * scale - spacing


def glow(path: str, stroke: str, width: float, *, spread: float = 5) -> str:
    """Neonlinie: mehrere breite, schwache Striche ergeben den Schein, der in jedem SVG-Programm gleich aussieht"""
    lines = "".join(f'<path d="{path}" stroke-width="{width * (1 + spread * n / 4):.1f}" opacity="{0.10 + 0.05 * (4 - n):.2f}"/>' for n in range(4, 0, -1))
    return f'<g fill="none" stroke="{stroke}" stroke-linejoin="round" stroke-linecap="round">{lines}<path d="{path}" stroke-width="{width}"/></g>'


def tee(x: float, y: float, scale: float, outline: float = 9) -> str:
    """Das T aus dem Schriftzug mit dunklem Rand"""
    return (f'<g transform="translate({x} {y}) scale({scale})"><path d="{LETTERS[0]}" fill="#050720" stroke="#050720" stroke-width="{outline}" stroke-linejoin="round"/>'
            f'<path d="{LETTERS[0]}" fill="url(#ice)"/></g>')


def badge(*, square: bool = False) -> str:
    """Die Plakette in 512 x 512"""
    ground = '<rect width="512" height="512" fill="url(#deep)"/>' if square else f'<path d="{SHELL}" fill="url(#deep)"/>'
    rays = "".join(f'<path d="{d}"/>' for d in ("M66 150L190 196", "M44 238L150 246", "M120 60L200 150", "M462 150L330 196", "M470 246L380 250", "M300 40L286 120"))
    return f"""
  {ground}
  <g stroke="#6f8bff" stroke-width="3" stroke-linecap="round" opacity="0.4">{rays}</g>
  <circle cx="276" cy="250" r="222" fill="url(#halo)"/>
  <circle cx="276" cy="250" r="138" fill="url(#planet)"/>
  <g fill="#0b1c62" opacity="0.28"><ellipse cx="226" cy="204" rx="34" ry="20"/><ellipse cx="316" cy="290" rx="46" ry="26"/><ellipse cx="330" cy="190" rx="22" ry="13"/></g>
  <ellipse cx="130" cy="420" rx="80" ry="54" fill="url(#pink)"/><ellipse cx="386" cy="420" rx="86" ry="56" fill="url(#pink)"/>
  <path d="M60 424H190L214 446H300L322 424H452" fill="none" stroke="url(#neon)" stroke-width="7" stroke-linejoin="round"/>
  {glow(SHELL, "url(#edge)", 10, spread=3) if not square else ""}
  <path d="M56 330V120L118 56H240M456 190V392L398 456H300" fill="none" stroke="#7fdcff" stroke-width="3" opacity="0.45"/>
  {tee(56, 34, 2.45)}
  <g transform="translate(352 296) rotate(20) scale(1.08)">
    <path d="{MOUSE}" fill="none" stroke="#46d4ff" stroke-width="30" opacity="0.16"/>
    <path d="{MOUSE}" fill="#071038" stroke="#050720" stroke-width="20"/>
    <path d="{MOUSE}" fill="#0b1a5a" stroke="#74e4ff" stroke-width="9"/>
    <path d="M-38 -4H38M0 -58V-4" stroke="#74e4ff" stroke-width="6" fill="none"/>
    <path d="M0 -40V-20" stroke="#e66bff" stroke-width="16" stroke-linecap="round"/>
  </g>"""


def small() -> str:
    """Für 16 bis 24 Pixel: nur das T vor dem Planeten"""
    return f"""
  <path d="M100 8H412L504 100V412L412 504H100L8 412V100z" fill="url(#deep)"/>
  <circle cx="290" cy="270" r="180" fill="url(#planet)" opacity="0.85"/>
  <path d="M106 22H406L490 106V406L406 490H106L22 406V106z" fill="none" stroke="url(#edge)" stroke-width="30"/>
  {tee(28, 6, 2.9, 12)}"""


def symbolic() -> str:
    """Einfarbig, GNOME und KDE färben es selbst"""
    return """<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">
  <path fill="#2e3436" d="M2.200 1.500H14.500L12.400 4.300H9.200C8.700 4.300 8.500 4.500 8.400 5L7.100 11.600L3.900 14.800L5.700 5C5.800 4.500 5.600 4.300 5.200 4.300H0.500z"/>
  <path fill="#2e3436" fill-rule="evenodd" d="M11.900 6.800c1.500 0 2.400 1 2.400 2.500v2.700c0 1.700-.9 2.700-2.400 2.700s-2.400-1-2.400-2.700V9.300c0-1.500.9-2.500 2.400-2.500zm-.5 1.300v1.900h1V8.100z"/>
</svg>
"""


def svg(width: int, height: int, body: str, label: str = "DesktopManager") -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" '
            f'aria-label="{label}">\n  <defs>{DEFS}\n  </defs>{body}\n</svg>\n')


def signature(x: float, y: float, height: float, fill: str = "url(#ice)") -> str:
    """Der Schriftzug TAFKARDARSO, ``height`` ist die Höhe der kleinen Buchstaben, ``y`` ihre Grundlinie"""
    scale = height / 79
    return f'<g transform="translate({x - 13 * scale:.1f} {y - 134 * scale:.1f}) scale({scale:.4f})"><path fill="{fill}" fill-rule="evenodd" d="{"".join(LETTERS)}"/></g>'


def words(x: float, y: float, size: float) -> tuple[str, float]:
    first, wide = exo("DESKTOP", x, y, size, "url(#ice)")
    second, more = exo("MANAGER", x + wide + size * 0.02, y, size, "url(#neon)")
    return first + second, wide + more


def frame(x: float, y: float, w: float, h: float) -> str:
    """Schild mit Winkeln an den Seiten, wie um den Schriftzug im Logo"""
    c = h * 0.5
    return f"M{x + c} {y}H{x + w - c}L{x + w} {y + c}L{x + w - c} {y + h}H{x + c}L{x} {y + c}z"


def logo() -> str:
    """Breites Logo ohne Hintergrund, 1200 x 360"""
    name, _ = words(374, 170, 82)
    plate = frame(372, 206, 520, 84)
    by, _ = exo("von", 418, 260, 30, "#9fb6ff", weight="Bold")
    return svg(1200, 360, f'\n  <g transform="translate(16 16) scale(0.64)">{badge()}\n  </g>\n  {name}\n  '
               f'<path d="{plate}" fill="#070a24" fill-opacity="0.75"/>{glow(plate, "url(#neon)", 3)}\n  {by}{signature(486, 262, 33)}')


def banner(width: int, height: int, art: str, *, rounded: bool) -> str:
    """HTML-Seite mit dem Banner. Chromium macht daraus das Bild, weil hier das gemalte Logo einfließt."""
    left = (width - 1280) / 2
    name, _ = words(0, 0, 82)
    chips, x = "", 0.0
    for label, color in (("Akku im Tray", "#46d4ff"), ("Licht für alle Geräte", "#7f8bff"), ("Linux", "#d64bff")):
        drawn, wide = exo(label, x + 24, 30, 20, "#eaf4ff", weight="Bold")
        chips += f'<path d="{frame(x, 0, wide + 48, 46)}" fill="{color}" fill-opacity="0.14" stroke="{color}" stroke-opacity="0.8" stroke-width="1.5"/>{drawn}'
        x += wide + 62
    plate = frame(0, 0, 440, 72)
    by, _ = exo("von", 36, 46, 25, "#a9bcff", weight="Bold")
    side = height * 1.06
    return f"""<!DOCTYPE html><meta charset="utf-8"><style>*{{margin:0}}body{{width:{width}px;height:{height}px;overflow:hidden;background:transparent}}
#b{{position:relative;width:{width}px;height:{height}px;overflow:hidden;border-radius:{26 if rounded else 0}px;background:linear-gradient(115deg,#060822 30%,#0b0f3a 65%,#1c0a45)}}
#w{{position:absolute;inset:-60px;background:url({art}) center/cover;filter:blur(26px) saturate(1.25);opacity:.42}}
#d{{position:absolute;inset:0;background:linear-gradient(90deg,#05071c00 20%,#05071cd8 46%,#05071ccc 75%,#05071c66)}}
#p{{position:absolute;left:{left - 10}px;top:{(height - side) / 2}px;width:{side}px;height:{side}px;background:url({art}) center/cover;
-webkit-mask:linear-gradient(90deg,#000 72%,transparent 99%)}}svg{{position:absolute;inset:0}}</style>
<div id="b"><div id="w"></div><div id="d"></div><div id="p"></div>
<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}"><defs>{DEFS}<filter id="g" x="-20%" y="-60%" width="140%" height="220%"><feGaussianBlur stdDeviation="9"/></filter></defs>
<g transform="translate({left + 446} {height / 2 - 200})">
<g transform="translate(0 150)"><g filter="url(#g)" opacity=".75">{name}</g>{name}</g>
<g transform="translate(2 184)"><path d="{plate}" fill="#060822" fill-opacity=".8"/><path d="{plate}" fill="none" stroke="url(#neon)" stroke-width="6" filter="url(#g)"/>{glow(plate, "url(#neon)", 2.5)}{by}{signature(94, 47, 27)}</g>
<g transform="translate(2 288)">{chips}</g></g></svg></div>"""


def shoot(page: str, width: int, height: int, scale: int, target: Path) -> None:
    """Macht aus der Seite mit Chromium ein Bild (braucht node und playwright)"""
    import subprocess
    import tempfile

    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "seite.html"
        source.write_text(page)
        script = ("const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();"
                  f"const p=await b.newPage({{viewport:{{width:{width},height:{height}}},deviceScaleFactor:{scale}}});"
                  f"await p.goto('file://{source}');await p.screenshot({{path:{json.dumps(str(target))},omitBackground:true}});await b.close()}})()")
        subprocess.run(["node", "-e", script], check=True)


def main() -> None:
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    for weight in ("800", "700"):
        QtGui.QFontDatabase.addApplicationFont(str(ASSETS / f"fonts/Exo2-{weight}-italic.ttf"))
    full, tiny, square = svg(512, 512, badge()), svg(512, 512, small()), svg(512, 512, badge(square=True))
    write(ASSETS / "desktopmanager.svg", full)
    write(ASSETS / "desktopmanager-klein.svg", tiny)
    write(ASSETS / "logo-breit.svg", logo())
    write(HICOLOR / "scalable/apps/desktopmanager.svg", full)
    write(HICOLOR / "symbolic/apps/desktopmanager-symbolic.svg", symbolic())
    icons = {size: png(render(tiny if size <= SMALL else full, size)) for size in SIZES}
    for size, data in icons.items():
        write(HICOLOR / f"{size}x{size}/apps/desktopmanager.png", data)
    write(BRAND / "icon.svg", full)
    write(BRAND / "icon-klein.svg", tiny)
    write(BRAND / "icon-quadrat.svg", square)
    write(BRAND / "icon-512.png", icons[512])
    write(BRAND / "apple-touch-icon.png", png(render(square, 180)))
    write(BRAND / "favicon.ico", ico({size: icons[size] for size in (16, 32, 48)}))
    write(BRAND / "logo-breit.svg", logo())
    write(BRAND / "tafkardarso-schrift.svg", svg(844, 180, f'<path fill="url(#ice)" fill-rule="evenodd" d="{"".join(LETTERS)}"/>', "Tafkardarso"))
    art = "data:image/webp;base64," + base64.b64encode((BRAND / "tafkardarso.webp").read_bytes()).decode()
    shoot(banner(1280, 400, art, rounded=True), 1280, 400, 2, BRAND / "banner.png")
    shoot(banner(1280, 640, art, rounded=False), 1280, 640, 1, BRAND / "vorschau.png")
    app.processEvents()


if __name__ == "__main__":
    main()
