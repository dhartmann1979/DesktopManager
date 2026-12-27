"""Zeichnet die Flächen und Rahmen der GNOME-Erweiterung.

St lädt ein ``border-image`` auf scharfen Bildschirmen größer, schneidet die Ränder aber an denselben Bildpunkten. Deshalb
gibt es je Skalierung einen eigenen Satz: Flächen werden als kleineres Bild hinterlegt, Rahmen verkleinert ``frames.js``.
"""

from pathlib import Path

LOOK = Path(__file__).resolve().parents[2] / "desktopmanager/gnome/desktopmanager@tafkardarso/look"
GRADIENT = ('<linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#38C6FF"/>'
            '<stop offset=".5" stop-color="#5B7CFF"/><stop offset="1" stop-color="#C74BFF"/></linearGradient>')
MENUS = ".popup-menu-content, .candidate-popup-content, .notification-banner, .modal-dialog, .osd-window, .switcher-list"


def svg(width: int, height: int, body: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="SCALED{width}" height="SCALED{height}" '
            f'viewBox="0 0 {width} {height}" fill="none">{body}</svg>\n')


def frame(focus: bool) -> str:
    """Fensterrahmen: außen 18 Punkte Platz fürs Leuchten, Ecken so rund wie bei libadwaita"""
    ring = '<rect x="17.25" y="17.25" width="85.5" height="85.5" rx="15.75" stroke="url(#g)" stroke-width="1.5"/>'
    if not focus:
        return svg(120, 120, f'<defs>{GRADIENT}</defs><g opacity=".35">{ring}</g>')
    return svg(120, 120, (
        f'<defs>{GRADIENT}<filter id="b" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="5"/></filter>'
        '<mask id="m"><rect width="120" height="120" fill="#fff"/><rect x="18" y="18" width="84" height="84" rx="15" fill="#000"/></mask></defs>'
        '<g mask="url(#m)"><rect x="17" y="17" width="86" height="86" rx="16" stroke="url(#g)" stroke-width="7" filter="url(#b)" opacity=".85"/></g>'
        f'{ring}<g stroke-width="3" stroke-linecap="round"><path d="M17 42V33A16 16 0 0 1 33 17H42" stroke="#8FE3FF"/>'
        '<path d="M103 78V87A16 16 0 0 1 87 103H78" stroke="#E29BFF"/></g>'))


def panel(size: int, cut: int, fill: str, opacity: float, *, line: float = 1.5, corner: int = 5, glow: int = 3, stroke: str = "url(#g)") -> str:
    """Fläche mit abgeschrägten Ecken oben links und unten rechts, der Umriss leuchtet nach innen"""
    a, b = line / 2, size - line / 2
    d = (f"M{a + cut} {a}H{b - corner}Q{b} {a} {b} {a + corner}V{b - cut}L{b - cut} {b}H{a + corner}"
         f"Q{a} {b} {a} {b - corner}V{a + cut}Z")
    light = f'<g clip-path="url(#c)"><path d="{d}" stroke="{stroke}" stroke-width="{glow * 2}" filter="url(#b)" opacity=".5"/></g>' if glow else ""
    return svg(size, size, (
        f'<defs>{GRADIENT}<clipPath id="c"><path d="{d}"/></clipPath><filter id="b"><feGaussianBlur stdDeviation="{glow or 1}"/></filter></defs>'
        f'<path d="{d}" fill="{fill}" fill-opacity="{opacity}"/>{light}<path d="{d}" stroke="{stroke}" stroke-width="{line}"/>'))


def bar() -> str:
    return svg(96, 32, (
        '<defs><linearGradient id="g"><stop offset="0" stop-color="#38C6FF"/><stop offset=".5" stop-color="#1E6BFF"/><stop offset="1" stop-color="#C74BFF"/></linearGradient>'
        '<linearGradient id="f" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#04051A"/><stop offset="1" stop-color="#0A1034"/></linearGradient></defs>'
        '<path d="M0 0H96V32H0z" fill="url(#f)" fill-opacity=".96"/><path d="M0 30.5H96V32H0z" fill="url(#g)"/>'))


PICTURES = {"frame": frame(False), "frame-focus": frame(True), "menu": panel(96, 18, "#070A24", 0.97),
            "card": panel(72, 12, "#101A45", 0.9, line=1, corner=4, glow=0, stroke="#3A5BA8"), "dash": panel(96, 20, "#070A24", 0.88), "bar": bar()}
FRAMES = '.dm-frame { border-image: url("frame.svg") SLICE; }\n.dm-frame:focus { border-image: url("frame-focus.svg") SLICE; }\n'
SHELL = (f'#panel {{ border-image: url("bar.svg") 0 0 4 0; }}\n#panel:overview, #panel.unlock-screen, #panel.login-screen {{ border-image: none; }}\n'
         f'{MENUS} {{ border-image: url("menu.svg") 30; }}\n.quick-toggle-menu {{ border-image: url("card.svg") 20; }}\n'
         '#dash .dash-background { border-image: url("dash.svg") 32; }\n')

for scale in (1, 2, 3):
    folder = LOOK / f"{scale}x"
    folder.mkdir(parents=True, exist_ok=True)
    for name, picture in PICTURES.items():
        for side in (120, 96, 72, 32):
            picture = picture.replace(f'"SCALED{side}"', f'"{side if name.startswith("frame") else side / scale:g}"')
        (folder / f"{name}.svg").write_text(picture)
    (folder / "frames.css").write_text(FRAMES.replace("SLICE", str(44 * scale)))
    (folder / "shell.css").write_text(SHELL)
