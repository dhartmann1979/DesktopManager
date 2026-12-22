"""Zeichnet Logo, Banner, App-Icon, Icon-Set und Favicon neu.

Aufruf: python tools/brand.py
Vorlage ist die Logo-Familie der N8schicht (Nachthimmel, Mondsichel, N8, Pille). Schriftzüge werden zu
Pfaden, damit alles ohne die Schrift Inter gleich aussieht. Zum Zeichnen muss Inter installiert sein.
"""

from __future__ import annotations

import os
import struct
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from desktopmanager.qt import QtCore, QtGui, QtWidgets

BRAND = ROOT / "docs/marke"
HICOLOR = ROOT / "packaging/icons/hicolor"
SIZES = (16, 22, 24, 32, 48, 64, 96, 128, 192, 256, 512)
SMALL = 24  # bis zu dieser Größe die vereinfachte Zeichnung

GRADIENTS = """
    <linearGradient id="sky" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#14204a"/><stop offset="0.55" stop-color="#0c1230"/><stop offset="1" stop-color="#251055"/>
    </linearGradient>
    <radialGradient id="glow" cx="0.3" cy="0.28" r="0.54">
      <stop offset="0" stop-color="#ffd60a" stop-opacity="0.16"/><stop offset="1" stop-color="#ffd60a" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="moon" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#fff3b0"/><stop offset="0.5" stop-color="#ffd60a"/><stop offset="1" stop-color="#ff9f0a"/>
    </linearGradient>
    <linearGradient id="wave" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#5ac8fa"/><stop offset="1" stop-color="#0a84ff"/>
    </linearGradient>
    <linearGradient id="txt" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#c9dcff"/>
    </linearGradient>
    <linearGradient id="pill" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#0a84ff"/><stop offset="1" stop-color="#5e5ce6"/>
    </linearGradient>"""
BACKDROP = """
    <linearGradient id="night" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#0d1a3c"/><stop offset="0.5" stop-color="#090c18"/><stop offset="1" stop-color="#1c1238"/>
    </linearGradient>
    <radialGradient id="blue"><stop offset="0" stop-color="#0a84ff" stop-opacity="0.42"/><stop offset="1" stop-color="#0a84ff" stop-opacity="0"/></radialGradient>
    <radialGradient id="violet"><stop offset="0" stop-color="#bf5af2" stop-opacity="0.36"/><stop offset="1" stop-color="#bf5af2" stop-opacity="0"/></radialGradient>
    <radialGradient id="green"><stop offset="0" stop-color="#30d158" stop-opacity="0.24"/><stop offset="1" stop-color="#30d158" stop-opacity="0"/></radialGradient>"""
MOON = "M136.9 68.2A78 78 0 1 0 210.3 183.6A70 70 0 0 1 136.9 68.2z"
MOUSE = "M0 -46C17 -46 25 -33 25 -14V12C25 33 16 46 0 46C-16 46 -25 33 -25 12V-14C-25 -33 -17 -46 0 -46z"


def text(value: str, x: float, y: float, size: float, weight: int, fill: str, *, spacing: float = 0, anchor: str = "start") -> tuple[str, float]:
    """Schriftzug als Pfad und seine Breite"""
    font = QtGui.QFont("Inter")
    font.setPixelSize(200)
    font.setWeight(QtGui.QFont.Weight(weight))
    font.setHintingPreference(QtGui.QFont.HintingPreference.PreferNoHinting)
    font.setLetterSpacing(QtGui.QFont.SpacingType.AbsoluteSpacing, spacing * 200 / size)
    if QtGui.QFontInfo(font).family() != "Inter":
        sys.exit("Die Schrift Inter fehlt.")
    scale = size / 200
    width = (QtGui.QFontMetricsF(font).horizontalAdvance(value)) * scale - spacing
    x -= {"start": 0, "middle": width / 2, "end": width}[anchor]
    path = QtGui.QPainterPath()
    path.addText(0, 0, font, value)
    out, i = [], 0

    def point(e) -> str:
        return f"{x + e.x * scale:.2f} {y + e.y * scale:.2f}"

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
    return f'<path fill="{fill}" d="{"".join(out)}z"/>', width


def badge(*, square: bool = False) -> str:
    """Die Plakette in 512 x 512"""
    n, wide = text("N", 0, 0, 210, 900, "")
    _, whole = text("N8", 0, 0, 210, 900, "", spacing=-8)
    left = 228 - whole / 2
    n, _ = text("N", left, 392, 210, 900, "url(#txt)")
    eight, _ = text("8", left + wide - 8, 392, 210, 900, "url(#moon)")
    label, _ = text("DESKTOP", 236, 445, 25, 800, "#ffffff", spacing=5, anchor="middle")
    frame = 'width="512" height="512"' if square else 'x="16" y="16" width="480" height="480" rx="112"'
    ground = "M0 452Q256 412 512 452V512H0z" if square else "M37.3 448.7Q256 414 474.7 448.7A112 112 0 0 1 384 496H128A112 112 0 0 1 37.3 448.7z"
    return f"""
  <rect {frame} fill="url(#sky)"/>
  <rect {frame} fill="url(#glow)"/>
  <g fill="#ffffff">
    <circle cx="300" cy="78" r="3.2" opacity="0.9"/><circle cx="300" cy="200" r="2.4" opacity="0.7"/>
    <circle cx="80" cy="270" r="2.2" opacity="0.6"/><circle cx="250" cy="150" r="1.8" opacity="0.6"/>
    <circle cx="440" cy="300" r="2" opacity="0.5"/>
    <path d="M262 54l5 13 13 5-13 5-5 13-5-13-13-5 13-5z" opacity="0.95"/>
  </g>
  <path d="{ground}" fill="#070a1c" opacity="0.6"/>
  <path d="{MOON}" fill="url(#moon)"/>
  <g transform="translate(394 150)">
    <g fill="none" stroke="url(#wave)" stroke-width="11" stroke-linecap="round">
      <path d="M-40 -30A46 46 0 0 0 -40 30"/><path d="M40 -30A46 46 0 0 1 40 30"/>
      <path d="M-60 -52A78 78 0 0 0 -60 52" opacity="0.65"/><path d="M60 -52A78 78 0 0 1 60 52" opacity="0.65"/>
    </g>
    <path d="{MOUSE}" fill="#5ac8fa"/>
    <path d="M0 -46V-4M-25 -4H25" fill="none" stroke="#0c1230" stroke-width="4" opacity="0.8"/>
    <rect x="-6" y="-34" width="12" height="22" rx="6" fill="#ffd60a" stroke="#0c1230" stroke-width="4"/>
  </g>
  {n}
  {eight}
  <rect x="136" y="414" width="200" height="44" rx="22" fill="url(#pill)" opacity="0.95"/>
  {label}"""


def small() -> str:
    """Für 16 bis 24 Pixel: nur Maus und Mond, alles andere wäre dort Matsch"""
    return f"""
  <rect x="8" y="8" width="496" height="496" rx="116" fill="url(#sky)"/>
  <path transform="translate(196 -40) scale(1.35)" d="{MOON}" fill="url(#moon)"/>
  <g transform="translate(186 272) scale(4.4)">
    <path d="{MOUSE}" fill="#5ac8fa"/>
    <path d="M0 -46V-4M-25 -4H25" fill="none" stroke="#0c1230" stroke-width="7"/>
    <rect x="-7" y="-36" width="14" height="24" rx="7" fill="#ffffff" stroke="#0c1230" stroke-width="5"/>
  </g>"""


def svg(width: int, height: int, body: str, defs: str = "", label: str = "DesktopManager") -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" '
            f'aria-label="{label}">\n  <defs>{GRADIENTS}{defs}\n  </defs>{body}\n</svg>\n')


def words(x: float, y: float, size: float) -> tuple[str, float]:
    """DESKTOP hell, MANAGER in den Farben des Mondes, wie bei den Geschwistern"""
    first, wide = text("Desktop", x, y, size, 800, "#ffffff", spacing=-size * 0.025)
    second, more = text("Manager", x + wide - size * 0.025, y, size, 800, "url(#moon)", spacing=-size * 0.025)
    return first + "\n  " + second, wide + more


def logo() -> str:
    """Breites Logo ohne Hintergrund, 1200 x 360"""
    over, _ = text("DIE N8SCHICHT", 374, 112, 30, 700, "#5ac8fa", spacing=8)
    name, _ = words(370, 212, 94)
    under, _ = text("Mäuse · Tastaturen · Headsets", 374, 284, 32, 600, "#8e9bb8")
    return svg(1200, 360, f'\n  <g transform="translate(20 20) scale(0.625)">{badge()}\n  </g>\n  {over}\n  {name}\n  {under}')


def banner(width: int, height: int, *, rounded: bool) -> str:
    """Banner mit Farbflecken im Hintergrund, das Motiv in 1280 x 400 mittig"""
    parts, x = [], 408.0
    for label, color, ink in (("Akkustand im Tray", "#30d158", "#8ff0ac"), ("Licht und Tasten", "#0a84ff", "#8cc8ff"),
                              ("Linux", "#ffffff", "#ffffff")):
        drawn, wide = text(label, x + 21, 292, 19, 600, ink)
        parts.append(f'<rect x="{x}" y="262" width="{wide + 42:.1f}" height="46" rx="23" fill="{color}" fill-opacity="0.13" '
                     f'stroke="{color}" stroke-opacity="0.4"/>{drawn}')
        x += wide + 54
    over, _ = text("DIE N8SCHICHT", 410, 121, 26, 700, "#5ac8fa", spacing=8)
    name, _ = words(406, 208, 88)
    radius = 28 if rounded else 0
    back = "".join(f'\n  <rect width="{width}" height="{height}" rx="{radius}" fill="url(#{c})"/>' for c in ("night", "blueB", "violetB", "greenB"))
    spots = BACKDROP
    for key, cx, cy, r in (("blue", 0.12, 0, 0.42), ("violet", 1, 0.1, 0.42), ("green", 0.6, 1.05, 0.3)):
        spots = spots.replace(f'<radialGradient id="{key}">', f'<radialGradient id="{key}B" gradientUnits="userSpaceOnUse" '
                              f'cx="{cx * width:.0f}" cy="{cy * height:.0f}" r="{r * width:.0f}">')
    body = (f'{back}\n  <g transform="translate({(width - 1280) / 2:.0f} {(height - 400) / 2:.0f})">\n'
            f'  <g transform="translate(62 52) scale(0.578)">{badge()}\n  </g>\n  {over}\n  {name}\n  {"".join(parts)}\n  </g>')
    return svg(width, height, body, spots)


def symbolic() -> str:
    """Einfarbig, GNOME und KDE färben es selbst"""
    return """<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">
  <path fill="#2e3436" fill-rule="evenodd" d="M6.5 2.5C3.9 2.5 2.5 4.3 2.5 6.9v3.2C2.5 13.3 4 15 6.5 15s4-1.7 4-4.9V6.9c0-2.6-1.4-4.4-4-4.4z\
M6.5 4.3c.6 0 1 .4 1 1v1.9c0 .6-.4 1-1 1s-1-.4-1-1V5.300c0-.6.4-1 1-1z"/>
  <path fill="#2e3436" d="M12.4.5a2.9 2.9 0 1 0 3.1 3.9A2.7 2.7 0 0 1 12.4.5z"/>
</svg>
"""


def render(source: str, width: int, height: int | None = None) -> QtGui.QImage:
    from desktopmanager.qt import BINDING

    QtSvg = __import__(f"{BINDING}.QtSvg", fromlist=["QtSvg"])
    image = QtGui.QImage(width, height or width, QtGui.QImage.Format.Format_ARGB32)
    image.fill(QtCore.Qt.GlobalColor.transparent)
    painter = QtGui.QPainter(image)
    painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    QtSvg.QSvgRenderer(QtCore.QByteArray(source.encode())).render(painter)
    painter.end()
    return image


def png(image: QtGui.QImage) -> bytes:
    data = QtCore.QByteArray()
    buffer = QtCore.QBuffer(data)
    buffer.open(QtCore.QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(data.data())


def ico(images: dict[int, bytes]) -> bytes:
    offset = 6 + 16 * len(images)
    head, body = struct.pack("<HHH", 0, 1, len(images)), b""
    for size, data in images.items():
        head += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset + len(body))
        body += data
    return head + body


def write(path: Path, data: str | bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data.encode() if isinstance(data, str) else data)


def main() -> None:
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    full, tiny = svg(512, 512, badge()), svg(512, 512, small())
    square = svg(512, 512, badge(square=True))
    write(ROOT / "desktopmanager/assets/desktopmanager.svg", full)
    write(ROOT / "desktopmanager/assets/desktopmanager-klein.svg", tiny)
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
    write(ROOT / "desktopmanager/assets/logo-breit.svg", logo())
    write(BRAND / "banner.svg", banner(1280, 400, rounded=True))
    write(BRAND / "banner.png", png(render(banner(1280, 400, rounded=True), 2560, 800)))
    write(BRAND / "vorschau.png", png(render(banner(1280, 640, rounded=False), 1280, 640)))
    app.processEvents()


if __name__ == "__main__":
    main()
