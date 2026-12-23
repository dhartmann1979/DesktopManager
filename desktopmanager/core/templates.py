"""Vorlagen für das Lichtstudio, nach Gruppen. Jede ist eine gewöhnliche Szene und lässt sich danach ändern.

``KEYS`` in ``targets`` und ``keys`` steht für alle Tastaturen. ``fit`` setzt dafür die verbundenen ein.
"""

from __future__ import annotations

import copy

from .studio import RAINBOW, layer

KEYS = "tastaturen"
WASD, ARROWS, NUMBERS = [23, 1, 19, 4], [76, 77, 78, 79], list(range(27, 37))
SPACE, ESCAPE, ENTER, FUNCTION = [41], [38], [37], list(range(55, 67))


def _only(*zones: list[int]) -> dict:
    return {KEYS: [zone for group in zones for zone in group]}


def catalog() -> list[dict]:
    """[{name, group, layers}]"""
    static = lambda color, **more: layer("static", colors=[color], **more)
    stars = lambda color="#ffffff", **more: layer("starlight", **{"colors": [color], "speed": 30, "density": 14, "blend": "add", **more})
    groups = {
        "Feste": {
            "Feuerwerk": [layer("gradient", colors=["#000010", "#04001a"], angle=90), stars("#8fa8ff", density=8, opacity=35),
                          layer("fireworks", colors=["#ff3355", "#ffd60a", "#30d1ff", "#7dff5a", "#d06bff"], speed=55, size=60, density=70)],
            "Goldregen": [static("#0a0500"), layer("fireworks", colors=["#ffb300", "#ffe08a", "#ff7a00"], speed=35, size=85, density=45),
                          stars("#ffcf6b", speed=55, density=30, opacity=60)],
            "Silvester": [static("#02020c"), layer("fireworks", speed=45, size=50, density=50),
                          layer("text", text="Frohes neues Jahr!", colors=["#ffffff", "#ffd60a"], speed=45)],
            "Weihnachten": [layer("stripes", colors=["#c4000f", "#006b22"], speed=6, size=45, angle=30), layer("snow", speed=30, density=45, blend="add")],
            "Halloween": [static("#140022"), layer("fire", colors=["#5a00a0", "#ff6a00", "#ffb000"], speed=40, size=60),
                          layer("lightning", colors=["#b26bff"], speed=35, density=35, blend="add")],
            "Konfetti": [static("#0b0b14"), layer("starlight", colors=["#ff375f", "#ffd60a", "#30d158", "#0a84ff", "#bf5af2", "#ff9f0a"], speed=70, density=65)],
            "Geburtstag": [layer("wave", colors=["#3a0030", "#00203a", "#3a2a00"], speed=20, size=80), layer("bubbles", colors=["#ff5fa2", "#ffd60a", "#5ac8fa"], speed=40, density=35, opacity=60),
                           layer("text", text="Happy Birthday ♥", colors=["#ffffff"], speed=40)],
            "Herzklopfen": [static("#1c0008"), layer("heartbeat", colors=["#ff1744"], speed=45)],
        },
        "Natur": {
            "Polarlicht": [layer("wave", colors=["#00ffa3", "#0a84ff", "#7a3cff"], speed=25, size=80, angle=20), stars(density=12, opacity=70)],
            "Gewitter": [layer("gradient", colors=["#060a18", "#0c1a33"], angle=90), layer("rain", colors=["#1f4d80", "#2a6bb0"], speed=75, density=60, opacity=70),
                         layer("lightning", colors=["#cfe4ff", "#a9b8ff"], speed=55, density=60, blend="add")],
            "Schneefall": [layer("gradient", colors=["#04102a", "#0d2f5c"], angle=90), layer("snow", colors=["#ffffff", "#cfe8ff"], speed=30, density=55)],
            "Sonnenuntergang": [layer("gradient", colors=["#2b1055", "#d53a6a", "#ff8a2a", "#ffd36b"], angle=90, size=60), layer("wave", colors=["#ffffff", "#7a5560"], speed=12, size=90, blend="multiply")],
            "Tiefsee": [layer("gradient", colors=["#001b4d", "#003a66"], angle=90), layer("bubbles", colors=["#5ac8fa", "#a8ecff"], speed=30, size=35, density=40, opacity=80),
                        stars("#5ac8fa", speed=20, density=12)],
            "Lava": [static("#1a0200"), layer("plasma", colors=["#200000", "#8a0a00", "#ff4a00", "#ffb300", "#8a0a00"], speed=18, size=55)],
            "Glühwürmchen": [layer("gradient", colors=["#020a04", "#06180a"], angle=90), stars("#d4ff4a", speed=18, density=16)],
            "Kirschblüte": [layer("gradient", colors=["#2a0a1c", "#5c1f3f"], angle=90), layer("snow", colors=["#ffb7d5", "#ff8fbd", "#ffe3ef"], speed=25, density=50)],
            "Herbstlaub": [static("#120700"), layer("snow", colors=["#ff6a00", "#c43c00", "#ffb52e", "#8f2a00"], speed=35, density=80)],
            "Lagerfeuer": [static("#1a0500"), layer("fire", speed=45, size=60), stars("#ffb347", speed=65, density=10)],
        },
        "Weltraum und Technik": {
            "Warpsprung": [static("#00000a"), layer("warp", colors=["#ffffff", "#8fc7ff", "#6f7bff"], speed=60, density=60)],
            "Schwarzes Loch": [layer("spiral", colors=["#05000f", "#4a00b0", "#ff5a1f", "#120030"], speed=40, size=55), stars(density=8, opacity=60)],
            "Sternschnuppen": [layer("gradient", colors=["#00010a", "#0a0f33"], angle=90), stars("#9db4ff", speed=18, density=20, opacity=55),
                               layer("meteor", colors=["#ffffff", "#ffe9a8"], speed=55, size=60, density=30, angle=25)],
            "Datenregen": [static("#001a08"), layer("rain", colors=["#30ff6a"], speed=50)],
            "Radar": [static("#000f05"), layer("radar", colors=["#1fff6a", "#eaffd0"], speed=45, size=60)],
            "Scanner": [static("#120000"), layer("scanner", colors=["#ff1a1a"], speed=55, size=45)],
            "Laserschau": [static("#040008"), layer("scanner", colors=["#00ffd5"], speed=60, size=25, angle=20, blend="add"), layer("scanner", colors=["#ff00c8"], speed=47, size=25, angle=160, blend="add"),
                           layer("scanner", colors=["#7dff00"], speed=38, size=25, angle=90, blend="add")],
            "Neonstadt": [layer("gradient", colors=["#ff007a", "#5a00ff", "#00e5ff"], angle=0, size=60), layer("rain", colors=["#ffffff"], speed=70, density=25, blend="add", opacity=55),
                          layer("wave", colors=["#ffffff", "#404040"], speed=30, size=40, blend="multiply")],
            "Hologramm": [layer("stripes", colors=["#003b4d", "#00627a"], angle=90, size=12, speed=10), layer("scanner", colors=["#7df9ff"], angle=90, speed=40, size=40, blend="add")],
        },
        "Spiel und Action": {
            "Sternenschild": [layer("shield"), layer("scanner", colors=["#ffffff"], speed=22, size=35, angle=30, opacity=30, blend="add"),
                              layer("touch", colors=["#ffd60a"], speed=25, size=1)],
            "Comic-Held": [layer("stripes", colors=["#d10a11", "#a80008"], speed=14, size=80, angle=30), layer("text", text="BOOM! ZACK! POW!", colors=["#ffffff"], speed=50)],
            "Blaulicht": [static("#00000a"), layer("police", colors=["#0040ff", "#0040ff"], speed=50)],
            "Verfolgungsjagd": [static("#050005"), layer("police", colors=["#ff0018", "#0030ff"], speed=70)],
            "Retro-Schlange": [static("#061006"), layer("snake", colors=["#c8ff3a", "#1f7a1a", "#ff3b30"], speed=45, size=45)],
            "Pegel": [static("#04040a"), layer("levels", colors=["#30d158", "#ffd60a", "#ff453a"], speed=55, size=20)],
            "Meteoritenhagel": [static("#0c0200"), layer("meteor", colors=["#ff5a00", "#ffb300"], speed=75, size=45, density=80, angle=60)],
            "Eis und Feuer": [layer("gradient", colors=["#0066ff", "#6fd8ff", "#ff7a00", "#ff1a00"], angle=0, size=45), layer("plasma", colors=["#ffffff", "#6a6a6a"], speed=35, size=35, blend="multiply")],
            "Zielflagge": [layer("stripes", colors=["#ffffff", "#050505"], size=30, speed=45, angle=45)],
            "WASD-Fokus": [static("#050a18"), layer("breathe", colors=["#0a2a66"], speed=20), static("#ff3b30", targets=_only(WASD)), static("#ffd60a", targets=_only(SPACE)), static("#5ac8fa", targets=_only(NUMBERS[:5]))],
        },
        "Ruhig und bei der Arbeit": {
            "Sanftes Weiß": [static("#ffe2c0", opacity=70)],
            "Lagune": [layer("wave", colors=["#003c4d", "#00a3a3", "#0a5c8a"], speed=12, size=100)],
            "Lavendel": [layer("wave", colors=["#4b2a85", "#8a63d2", "#34406e"], speed=12, size=100, angle=30)],
            "Atempause": [layer("breathe", colors=["#1fa88f", "#3a7bd5"], speed=12)],
            "Tastengruppen": [static("#20314f"), static("#5ac8fa", targets=_only(FUNCTION)), static("#30d158", targets=_only(NUMBERS)), static("#ffd60a", targets=_only(ARROWS)),
                              static("#ff453a", targets=_only(ESCAPE)), static("#bf5af2", targets=_only(ENTER))],
            "Akkuanzeige": [static("#0b0f1a"), layer("battery")],
        },
        "Bunt": {
            "Regenbogen": [layer("wave", speed=45, size=70)],
            "Farbrad": [layer("wheel", speed=45)],
            "Regenbogenspirale": [layer("spiral", colors=RAINBOW, speed=45, size=60)],
            "Plasma": [layer("plasma", colors=["#ff0080", "#7a00ff", "#00c8ff", "#00ff9d", "#ffd000"], speed=45, size=50)],
            "Zuckerstange": [layer("stripes", colors=["#ffffff", "#e4002b"], size=50, speed=20, angle=35)],
            "Pastell": [layer("wave", colors=["#ffb3ba", "#ffdfba", "#d5ffba", "#bae1ff", "#d9baff"], speed=18, size=90, angle=20)],
            "Seifenblasen": [layer("gradient", colors=["#101a3a", "#2a1038"], angle=30), layer("bubbles", colors=["#ff7ad9", "#7afcff", "#fff27a", "#9dff7a"], speed=35, size=55, density=60)],
            "Lauflicht": [static("#060606"), layer("scanner", colors=RAINBOW, speed=65, size=70)],
        },
    }
    return [{"name": name, "group": group, "layers": layers} for group, entries in groups.items() for name, layers in entries.items()]


def fit(layers: list[dict], keyboards: list[str]) -> list[dict]:
    """Setzt für ``KEYS`` die Tastaturen ein, die gerade da sind. Ohne Tastatur fallen die Ebenen nur für Tasten weg."""
    found = []
    for entry in copy.deepcopy(layers):
        if entry["targets"] and KEYS in entry["targets"]:
            zones = entry["targets"].pop(KEYS)
            entry["targets"].update({device: list(zones) for device in keyboards})
            if not entry["targets"]:
                continue
        found.append(entry)
    return found
