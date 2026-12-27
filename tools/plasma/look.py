"""Erzeugt das Tafkardarso-Design für KDE Plasma: Farben, Fenster-Dekoration, Plasma-Stil und globales Design."""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[2] / "desktopmanager/plasma"
NAME, GLOBAL = "Tafkardarso", "de.tafkardarso.desktop"
ICE, BLUE, VIOLET, DEEP, TEXT = "#38C6FF", "#1E6BFF", "#C74BFF", "#070A24", "#F4F8FF"
AUTHOR = [{"Name": "Tafkardarso"}]


def write(path: str, text: str) -> None:
    file = HERE / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text)


def svg(width: float, height: float, body: str) -> str:
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:g}" height="{height:g}" viewBox="0 0 {width:g} {height:g}">{body}</svg>\n'


# ---- Farben ----

def rgb(color: str) -> str:
    return ",".join(str(int(color[i:i + 2], 16)) for i in (1, 3, 5))


def colors() -> str:
    common = {"DecorationFocus": ICE, "DecorationHover": "#6AD5FF", "ForegroundActive": "#6AD5FF", "ForegroundInactive": "#A3AFD0",
              "ForegroundLink": "#6AD5FF", "ForegroundNegative": "#FF6A60", "ForegroundNeutral": "#FFB340", "ForegroundNormal": TEXT,
              "ForegroundPositive": "#5FE07F", "ForegroundVisited": "#D9A0FF"}
    grounds = {"Button": ("#14204F", "#1C2C68"), "Complementary": ("#0A1034", "#14204F"), "Header": ("#0A1034", "#0C1238"),
               "Header][Inactive": (DEEP, "#0A1034"), "Tooltip": ("#101A45", "#14204F"), "View": ("#0A0F30", "#0D143B"), "Window": (DEEP, "#0C1238")}
    parts = ["[ColorEffects:Disabled]\nColor=20,32,79\nColorAmount=0\nColorEffect=0\nContrastAmount=0.65\nContrastEffect=1\nIntensityAmount=0.1\nIntensityEffect=2",
             "[ColorEffects:Inactive]\nChangeSelectionColor=true\nColor=20,32,79\nColorAmount=0.025\nColorEffect=2\nContrastAmount=0.1\nContrastEffect=2\nEnable=false\nIntensityAmount=0\nIntensityEffect=0"]
    for name, (normal, alternate) in grounds.items():
        values = {"BackgroundAlternate": alternate, "BackgroundNormal": normal, **common}
        parts.append(f"[Colors:{name}]\n" + "\n".join(f"{k}={rgb(v)}" for k, v in values.items()))
    chosen = {"BackgroundAlternate": "#2A8FD0", "BackgroundNormal": ICE, **common, "ForegroundActive": "#04051A", "ForegroundInactive": "#12305C",
              "ForegroundLink": "#062A66", "ForegroundNegative": "#8A0F0F", "ForegroundNeutral": "#5A3000", "ForegroundNormal": "#04051A",
              "ForegroundPositive": "#04502A", "ForegroundVisited": "#4A0F78"}
    parts.append("[Colors:Selection]\n" + "\n".join(f"{k}={rgb(v)}" for k, v in chosen.items()))
    parts.append(f"[General]\nColorScheme={NAME}\nName={NAME}\nshadeSortColumn=true")
    parts.append("[KDE]\ncontrast=4")
    parts.append(f"[WM]\nactiveBackground={rgb('#0A1034')}\nactiveBlend={rgb(TEXT)}\nactiveForeground={rgb(TEXT)}\n"
                 f"inactiveBackground={rgb(DEEP)}\ninactiveBlend={rgb('#A3AFD0')}\ninactiveForeground={rgb('#A3AFD0')}")
    return "\n\n".join(parts) + "\n"


# ---- Flächen aus neun Teilen ----

BANDS = ((0, 1.5, 1.0), (1.5, 3, 0.28), (3, 5, 0.14), (5, 8, 0.06))  # Kante und nach innen auslaufendes Leuchten


def panel(cut: float, opacity: float, size: int = 24, small: float = 4, margin: int = 8, rounded: bool = True) -> str:
    """Fläche mit großer Schräge oben links und unten rechts. Qt kennt keine Unschärfe, daher mehrere Streifen."""
    defs = "".join(f'<linearGradient id="{i}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}"><stop offset="0" stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient>'
                   for i, x1, y1, x2, y2, a, b in (("gt", 0, 0, 1, 0, ICE, "#6F8CFF"), ("gb", 0, 0, 1, 0, "#6F8CFF", VIOLET),
                                                   ("gl", 0, 0, 0, 1, ICE, "#6F8CFF"), ("gr", 0, 0, 0, 1, "#6F8CFF", VIOLET)))
    middle, end = size, 2 * size
    out = [f"<defs>{defs}</defs>"]

    def corner(name: str, x: float, y: float, flip_x: bool, flip_y: bool, c: float, color: str) -> None:
        def region(d: float) -> str:
            k = c + 0.4142 * d
            points = [(k, d), (size, d), (size, size), (d, size), (d, k)]
            return "M" + "L".join(f"{x + (size - px if flip_x else px):g} {y + (size - py if flip_y else py):g}" for px, py in points) + "Z"
        shapes = f'<path d="{region(0)}" fill="{DEEP}" fill-opacity="{opacity}"/>'
        shapes += "".join(f'<path d="{region(a)}{region(b)}" fill-rule="evenodd" fill="{color}" fill-opacity="{o}"/>' for a, b, o in BANDS)
        out.append(f'<g id="{name}"><rect x="{x:g}" y="{y:g}" width="{size}" height="{size}" fill="#000" fill-opacity="0"/>{shapes}</g>')

    corner("topleft", 0, 0, False, False, cut, ICE)
    corner("topright", end, 0, True, False, small, "#6F8CFF")
    corner("bottomleft", 0, end, False, True, small, "#6F8CFF")
    corner("bottomright", end, end, True, True, cut, VIOLET)

    def edge(name: str, x: float, y: float, paint: str) -> None:
        shapes = f'<rect x="{x}" y="{y}" width="{size}" height="{size}" fill="{DEEP}" fill-opacity="{opacity}"/>'
        for a, b, o in BANDS:
            box = {"top": (x, y + a, size, b - a), "bottom": (x, y + size - b, size, b - a),
                   "left": (x + a, y, b - a, size), "right": (x + size - b, y, b - a, size)}[name]
            shapes += '<rect x="{:g}" y="{:g}" width="{:g}" height="{:g}" '.format(*box) + f'fill="url(#{paint})" fill-opacity="{o}"/>'
        out.append(f'<g id="{name}">{shapes}</g>')

    edge("top", middle, 0, "gt")
    edge("bottom", middle, end, "gb")
    edge("left", 0, middle, "gl")
    edge("right", end, middle, "gr")
    out.append(f'<rect id="center" x="{middle}" y="{middle}" width="{size}" height="{size}" fill="{DEEP}" fill-opacity="{opacity}"/>')
    out.append('<rect id="hint-stretch-borders" x="80" y="0" width="4" height="4" fill="#000"/>')
    for side in ("top", "bottom", "left", "right"):
        out.append(f'<rect id="hint-{side}-margin" x="80" y="10" width="{margin}" height="{margin}" fill="#000"/>')
    return svg(96, 72, "".join(out))


# ---- Fenster-Dekoration (Aurorae) ----

GLOW, SIDE, TITLE, BOTTOM, CUT = 18, 2, 36, 3, 12
STEPS = ((0, 0.34), (0.35, 0.13), (0.7, 0.03), (1, 0))


def decoration() -> str:
    out, defs = [], []

    def stops(color: str, strength: float) -> str:
        return "".join(f'<stop offset="{o}" stop-color="{color}" stop-opacity="{a * strength:.3f}"/>' for o, a in STEPS)

    for prefix, top, y0 in (("decoration", True, 0), ("decoration-inactive", False, 200)):
        left, right, bar = (ICE, VIOLET, "#0A1034") if top else ("#2B3D7C", "#3F2F7A", DEEP)
        strength = 1.0 if top else 0.25
        tag = "a" if top else "i"
        w, corner_top, corner_bottom, mid = GLOW + SIDE, GLOW + TITLE, GLOW + BOTTOM, 40
        x1, x2, y1, y2 = w, w + mid, y0 + corner_top, y0 + corner_top + mid
        defs.append(f'<linearGradient id="line{tag}" gradientUnits="userSpaceOnUse" x1="{x1}" y1="0" x2="{x2}" y2="0"><stop offset="0" stop-color="{left}"/>'
                    f'<stop offset=".5" stop-color="{BLUE if top else "#2B3D7C"}"/><stop offset="1" stop-color="{right}"/></linearGradient>'
                    f'<linearGradient id="bar{tag}" gradientUnits="userSpaceOnUse" x1="{x1}" y1="0" x2="{x2}" y2="0"><stop offset="0" stop-color="{"#10305C" if top else bar}"/>'
                    f'<stop offset=".5" stop-color="{bar}"/><stop offset="1" stop-color="{"#2A1450" if top else bar}"/></linearGradient>')
        for name, a, b in ((f"gl{tag}", (GLOW, 0), (0, 0)), (f"gr{tag}", (x2 + SIDE, 0), (x2 + SIDE + GLOW, 0))):
            color = left if name.startswith("gl") else right
            defs.append(f'<linearGradient id="{name}" gradientUnits="userSpaceOnUse" x1="{a[0]}" y1="0" x2="{b[0]}" y2="0">{stops(color, strength)}</linearGradient>')
        for name, a, b, color in ((f"gt{tag}", y0 + GLOW, y0, "#4C8DFF" if top else left), (f"gb{tag}", y2 + BOTTOM, y2 + BOTTOM + GLOW, "#7F63FF" if top else right)):
            defs.append(f'<linearGradient id="{name}" gradientUnits="userSpaceOnUse" x1="0" y1="{a}" x2="0" y2="{b}">{stops(color, strength)}</linearGradient>')
        for name, cx, cy, color in ((f"tl{tag}", GLOW, y0 + GLOW, left), (f"tr{tag}", x2 + SIDE, y0 + GLOW, right),
                                    (f"bl{tag}", GLOW, y2 + BOTTOM, left), (f"br{tag}", x2 + SIDE, y2 + BOTTOM, right)):
            defs.append(f'<radialGradient id="{name}" gradientUnits="userSpaceOnUse" cx="{cx}" cy="{cy}" r="{GLOW}">{stops(color, strength)}</radialGradient>')

        def piece(name: str, x: float, y: float, width: float, height: float, body: str) -> None:
            out.append(f'<g id="{prefix}-{name}"><rect x="{x}" y="{y}" width="{width}" height="{height}" fill="#000" fill-opacity="0"/>{body}</g>')

        def box(x: float, y: float, width: float, height: float, fill: str) -> str:
            return f'<rect x="{x:g}" y="{y:g}" width="{width:g}" height="{height:g}" fill="{fill}"/>'

        t = y0 + GLOW
        # oben links abgeschrägt, das Leuchten folgt der Schräge
        piece("topleft", 0, y0, w, corner_top,
              box(0, t, GLOW, TITLE, f"url(#gl{tag})") + f'<path d="M0 {t}A{GLOW} {GLOW} 0 0 1 {GLOW} {y0}V{t}Z" fill="url(#tl{tag})"/>'
              + box(GLOW, y0, SIDE, GLOW, f"url(#gt{tag})") + box(GLOW, t, SIDE, TITLE, bar) + box(GLOW, t, 1.5, TITLE, left) + box(GLOW, t, SIDE, 1.5, left)
              + box(GLOW, y1 - 1.5, SIDE, 1.5, left))
        piece("top", x1, y0, mid, corner_top, box(x1, y0, mid, GLOW, f"url(#gt{tag})") + box(x1, t, mid, TITLE, f"url(#bar{tag})")
              + box(x1, t, mid, 1.5, f"url(#line{tag})") + box(x1, y1 - 1.5, mid, 1.5, f"url(#line{tag})"))
        piece("topright", x2, y0, w, corner_top,
              box(x2 + SIDE, t, GLOW, TITLE, f"url(#gr{tag})") + f'<path d="M{x2 + SIDE} {y0}A{GLOW} {GLOW} 0 0 1 {x2 + w} {t}H{x2 + SIDE}Z" fill="url(#tr{tag})"/>'
              + box(x2, y0, SIDE, GLOW, f"url(#gt{tag})") + box(x2, t, SIDE, TITLE, "#2A1450" if top else bar) + box(x2 + 0.5, t, 1.5, TITLE, right)
              + box(x2, t, SIDE, 1.5, right) + box(x2, y1 - 1.5, SIDE, 1.5, right))
        piece("left", 0, y1, w, mid, box(0, y1, GLOW, mid, f"url(#gl{tag})") + box(GLOW, y1, SIDE, mid, left))
        piece("right", x2, y1, w, mid, box(x2 + SIDE, y1, GLOW, mid, f"url(#gr{tag})") + box(x2, y1, SIDE, mid, right))
        piece("center", x1, y1, mid, mid, box(x1, y1, mid, mid, DEEP))
        b = y2 + BOTTOM
        piece("bottomleft", 0, y2, w, corner_bottom, box(0, y2, GLOW, BOTTOM, f"url(#gl{tag})")
              + f'<path d="M0 {b}A{GLOW} {GLOW} 0 0 0 {GLOW} {b + GLOW}V{b}Z" fill="url(#bl{tag})"/>'
              + box(GLOW, b, SIDE, GLOW, f"url(#gb{tag})") + box(GLOW, y2, SIDE, BOTTOM, left))
        piece("bottom", x1, y2, mid, corner_bottom, box(x1, b, mid, GLOW, f"url(#gb{tag})") + box(x1, y2, mid, BOTTOM, bar) + box(x1, b - 2, mid, 2, f"url(#line{tag})"))
        piece("bottomright", x2, y2, w, corner_bottom, box(x2 + SIDE, y2, GLOW, BOTTOM, f"url(#gr{tag})")
              + f'<path d="M{x2 + w} {b}A{GLOW} {GLOW} 0 0 1 {x2 + SIDE} {b + GLOW}V{b}Z" fill="url(#br{tag})"/>'
              + box(x2, b, SIDE, GLOW, f"url(#gb{tag})") + box(x2, y2, SIDE, BOTTOM, right))
        for name, line in (("decoration-maximized", f"url(#line{tag})"),):
            full = name if top else f"{name}-inactive"
            out.append(f'<g id="{full}-center"><rect x="100" y="{y0}" width="40" height="{TITLE}" fill="{bar}"/><rect x="100" y="{y0 + TITLE - 1.5}" width="40" height="1.5" fill="{line}"/></g>')
    out.append('<rect id="hint-stretch-borders" x="150" y="0" width="4" height="4" fill="#000"/>')
    return svg(160, 320, f"<defs>{''.join(defs)}</defs>{''.join(out)}")


GLYPHS = {"close": "M8 8L16 16M16 8L8 16", "minimize": "M7.5 14.5H16.5", "maximize": "M8 8H16V16H8Z", "restore": "M9.5 9.5V7.5H16.5V14.5H14.5M7.5 9.5H14.5V16.5H7.5Z",
          "keepabove": "M7.5 14L12 9L16.5 14", "keepbelow": "M7.5 10L12 15L16.5 10", "alldesktops": "M12 7.5L16.5 12L12 16.5L7.5 12Z",
          "shade": "M7.5 8.5H16.5M8.5 15L12 11.5L15.5 15", "help": "M9.5 9.5C9.5 7 14.5 7 14.5 9.8C14.5 11.8 12 11.6 12 13.6M12 16.2V16.8"}


def button(name: str) -> str:
    tint, line, ink = ("#C74BFF", "#D66EFF", "#F0C8FF") if name == "close" else (ICE, ICE, "#BFEAFF")
    solid = "#D24BFF" if name == "close" else ICE
    states = {"active": (0.16, 0.6, ink, tint, 1), "inactive": (0.05, 0.25, "#8A97BD", tint, 1), "hover": (1, 1, "#FFFFFF" if name == "close" else "#04051A", solid, 1),
              "pressed": (0.8, 1, "#FFFFFF" if name == "close" else "#04051A", solid, 1), "deactivated": (0.04, 0.15, "#5A668C", tint, 1)}
    out = []
    for index, (state, (fill, edge, color, ground, _)) in enumerate(states.items()):
        x = index * 30
        # Umriss mit einer Schräge oben links und unten rechts, wie die Karten der App
        shape = "M6.5 1.5H22.5V17.5L17.5 22.5H1.5V6.5Z"
        out.append(f'<g id="{state}-center" transform="translate({x} 0)"><rect width="24" height="24" fill="#000" fill-opacity="0"/>'
                   f'<path d="{shape}" fill="{ground}" fill-opacity="{fill}"/><path d="{shape}" fill="none" stroke="{line}" stroke-opacity="{edge}"/>'
                   f'<path d="{GLYPHS[name]}" fill="none" stroke="{color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></g>')
    return svg(150, 24, "".join(out))


AURORAE_RC = f"""[General]
ActiveTextColor=244,248,255,255
InactiveTextColor=138,151,189,255
TitleAlignment=Center
TitleVerticalAlignment=Center
Animation=120
Shadow=true

[Layout]
BorderLeft={SIDE}
BorderRight={SIDE}
BorderBottom={BOTTOM}
TitleEdgeTop=6
TitleEdgeBottom=6
TitleEdgeLeft=8
TitleEdgeRight=8
TitleEdgeTopMaximized=6
TitleEdgeBottomMaximized=6
TitleEdgeLeftMaximized=8
TitleEdgeRightMaximized=8
TitleBorderLeft=8
TitleBorderRight=8
TitleHeight=24
ButtonWidth=24
ButtonHeight=24
ButtonSpacing=6
ButtonMarginTop=0
ExplicitButtonSpacer=8
PaddingTop={GLOW}
PaddingBottom={GLOW}
PaddingLeft={GLOW}
PaddingRight={GLOW}
"""


def metadata(kind: str, plugin: str, description: str) -> str:
    about = {"Authors": AUTHOR, "Id": plugin, "Name": NAME, "Description": description, "License": "GPL-3.0-only", "Version": "1.0",
             "Website": "https://github.com/dhartmann1979/DesktopManager"}
    return json.dumps({"KPackageStructure": kind, "KPlugin": about, "X-Plasma-API": "5.0"} if kind else {"KPlugin": about}, ensure_ascii=False, indent=2) + "\n"


DEFAULTS = f"""[kdeglobals][KDE]
widgetStyle=Breeze

[kdeglobals][General]
ColorScheme={NAME}

[kdeglobals][Icons]
Theme=breeze-dark

[plasmarc][Theme]
name={NAME}

[kwinrc][org.kde.kdecoration2]
library=org.kde.kwin.aurorae.v2
theme=__aurorae__svg__{NAME}
"""

write(f"color-schemes/{NAME}.colors", colors())
for name in GLYPHS:
    write(f"aurorae/themes/{NAME}/{name}.svg", button(name))
write(f"aurorae/themes/{NAME}/decoration.svg", decoration())
write(f"aurorae/themes/{NAME}/{NAME}rc", AURORAE_RC)
write(f"aurorae/themes/{NAME}/metadata.json", metadata("", NAME, "Tiefblaue Titelleiste mit Neonkante"))
write(f"aurorae/themes/{NAME}/metadata.desktop", f"[Desktop Entry]\nName={NAME}\nComment=Tiefblaue Titelleiste mit Neonkante\nX-KDE-PluginInfo-Name={NAME}\nX-KDE-PluginInfo-Author=Tafkardarso\nX-KDE-PluginInfo-License=GPL\n")
theme = f"plasma/desktoptheme/{NAME}"
write(f"{theme}/metadata.json", metadata("", NAME, "Tiefblaue Flächen, abgeschrägte Ecken und Neonkanten"))
write(f"{theme}/plasmarc", "[ContrastEffect]\nenabled=false\n\n[BlurBehindEffect]\nenabled=true\n")
write(f"{theme}/colors", colors())
for folder in ("", "solid/", "translucent/", "opaque/"):
    write(f"{theme}/{folder}dialogs/background.svg", panel(16, 0.97, margin=10))
    write(f"{theme}/{folder}widgets/panel-background.svg", panel(14, 0.94, margin=4))
    write(f"{theme}/{folder}widgets/tooltip.svg", panel(10, 0.98, margin=8))
write(f"plasma/look-and-feel/{GLOBAL}/metadata.json", metadata("Plasma/LookAndFeel", GLOBAL, "Farben, Fenster-Dekoration und Plasma-Stil von Tafkardarso"))
write(f"plasma/look-and-feel/{GLOBAL}/contents/defaults", DEFAULTS)
