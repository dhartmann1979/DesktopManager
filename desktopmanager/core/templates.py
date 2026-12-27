"""Vorlagen für das Lichtstudio, nach Gruppen. Jede ist eine gewöhnliche Szene und lässt sich danach ändern.

``KEYS`` in ``targets`` und ``keys`` steht für alle Tastaturen. ``fit`` setzt dafür die verbundenen ein.
"""

from __future__ import annotations

import copy

from .lighting import rgb
from .studio import RAINBOW, layer

KEYS = "tastaturen"
WASD, ARROWS, NUMBERS = [23, 1, 19, 4], [76, 77, 78, 79], list(range(27, 37))
SPACE, ESCAPE, ENTER, FUNCTION = [41], [38], [37], list(range(55, 67))
QWER, QE, RELOAD, SHIFT, CONTROL = [17, 23, 5, 18], [17, 5], [18, 6], [105], [104]
# Farbwelten: Jede Vorlage und jede Szene lässt sich damit umfärben. Die Farben laufen von dunkel nach hell oder rundherum.
PALETTES = {
    "Neon": ["#ff2d9b", "#00e5ff", "#a14bff", "#7dff00"], "Glut": ["#ff1a00", "#ff6a00", "#ffb300", "#ffe08a"],
    "Eis": ["#0a5cff", "#2fb8ff", "#9be8ff", "#ffffff"], "Wald": ["#0f7a3a", "#30d158", "#a8e05f", "#e8ffb0"],
    "Giftgrün": ["#39ff14", "#00c853", "#c6ff00"], "Ozean": ["#0046a8", "#0096c7", "#00d4c8", "#a8fff0"],
    "Sonnenaufgang": ["#7a3cff", "#ff4f81", "#ff9a3c", "#ffe066"], "Bonbon": ["#ff7ad9", "#7afcff", "#fff27a", "#b69cff"],
    "Violett": ["#5a1fff", "#9b4dff", "#d08bff", "#ff9bf0"], "Rosé": ["#ff2d6f", "#ff7fa8", "#ffc2d4"],
    "Gold": ["#b8860b", "#ffb300", "#ffe28a"], "Rot": ["#8a0010", "#ff0f2a", "#ff6a6a"], "Blau": ["#0030ff", "#1f7bff", "#7fb8ff"],
    "Weiß": ["#ffffff", "#dfe9ff", "#ffe9d0"], "Regenbogen": RAINBOW,
}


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
            "Lichterkette": [static("#03130a"), layer("chase", colors=["#ff2020", "#ffd060", "#20d060", "#4090ff"], speed=14, size=60, density=60)],
            "Adventskerzen": [static("#140300"), layer("candle", colors=["#4a0f00", "#ff7a10", "#ffe0a0"], speed=35, size=70)],
            "Schneekugel": [layer("clouds", colors=["#0a1c4a", "#2f66c0", "#cfe6ff"], speed=20, size=70), layer("snow", speed=40, density=60, blend="add")],
            "Valentinstag": [layer("clouds", colors=["#4a0018", "#d81e5b", "#ff8fb0"], speed=20, size=65), layer("text", text="♥ ♥ ♥", colors=["#ffffff"], speed=25)],
            "Ostern": [layer("dancefloor", colors=["#ffd6e8", "#c8f0b8", "#fff3a8", "#bfe3ff"], speed=15, size=45, density=90)],
            "Karneval": [layer("stripes", colors=["#e4002b", "#ffd60a", "#0057ff", "#00a651"], speed=25, size=35, angle=45), stars(speed=70, density=25)],
            "Oktoberfest": [layer("stripes", colors=["#ffffff", "#1f7bd8"], speed=8, size=35, angle=45)],
            "Discokugel": [layer("clouds", colors=["#12002a", "#3a0a6a", "#002a5a"], speed=30, size=50), stars("#ffffff", speed=75, density=45), stars("#ff6ad5", speed=60, density=25)],
            "Party": [layer("dancefloor", speed=60, size=50, density=70)],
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
            "Nordlicht": [static("#020816"), layer("aurora", speed=30, size=55), stars(density=10, opacity=50)],
            "Nordlicht in Rot": [static("#0a0210"), layer("aurora", colors=["#ff2d6f", "#a03cff", "#19ff9c"], speed=25, size=65)],
            "Brandung": [layer("surf", speed=35, size=50)],
            "Südsee": [layer("surf", colors=["#f2d08a", "#00b8b0", "#f4ffff"], speed=22, size=70, angle=90)],
            "Morgennebel": [layer("clouds", colors=["#26384a", "#7f97a8", "#f0e0c8"], speed=15, size=85)],
            "Dschungel": [layer("clouds", colors=["#021a06", "#0f6a24", "#7ac943"], speed=18, size=50), stars("#f6ff8a", speed=25, density=8)],
            "Vulkan": [layer("blobs", colors=["#5a0800", "#ff3c00", "#ffc400"], speed=35, size=60, density=55), layer("meteor", colors=["#ff8a00"], speed=45, size=30, density=20, angle=250, blend="add")],
            "Wasserfall": [layer("wave", colors=["#003a6a", "#0a86c8", "#c8f4ff", "#0a86c8"], speed=60, size=35, angle=90), layer("rain", colors=["#ffffff"], speed=80, density=45, blend="add", opacity=60)],
            "Platzregen": [layer("clouds", colors=["#0a1220", "#24384f", "#3a5570"], speed=25, size=70), layer("rain", colors=["#7fb8e8", "#b8dcff"], speed=85, density=80)],
            "Sandsturm": [layer("clouds", colors=["#3a1e08", "#b8792a", "#ffd890"], speed=65, size=45)],
            "Frühlingswiese": [layer("gradient", colors=["#6fc8ff", "#3fae4a", "#1f7a2a"], angle=90, size=55), layer("starlight", colors=["#ff7ab8", "#ffe14a", "#ffffff"], speed=18, density=25)],
            "Mondnacht": [layer("gradient", colors=["#0a1030", "#1f2f5c", "#0a1030"], angle=0, size=60), stars("#dfe6ff", speed=15, density=18), layer("breathe", colors=["#8fa8ff"], speed=8, opacity=18, blend="add")],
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
            "Galaxie": [layer("spiral", colors=["#0a0030", "#5a2fd0", "#ff5fb0", "#12a0ff"], speed=22, size=80), stars(speed=25, density=22)],
            "Sternennebel": [layer("clouds", colors=["#08001a", "#6a1fb0", "#ff4f9a", "#2fd0ff"], speed=15, size=75), stars(speed=20, density=18)],
            "Meteorschauer": [static("#02030c"), layer("meteor", colors=["#9be8ff", "#ffffff", "#c79bff"], speed=60, size=70, density=55, angle=35)],
            "Sonnensturm": [layer("plasma", colors=["#2a0400", "#ff3c00", "#ffc83a", "#ff3c00"], speed=40, size=40), layer("ripple", colors=["#fff0b0"], speed=35, size=30, blend="add", opacity=60)],
            "Raumstation": [static("#0a1420"), layer("circuit", colors=["#5ac8fa", "#ffffff"], speed=30, size=50, density=35), layer("breathe", colors=["#ff3b30"], speed=25, targets=_only(ESCAPE))],
            "Platine": [static("#001a10"), layer("circuit", speed=45, size=45, density=60)],
            "Rechenzentrum": [static("#020a14"), layer("starlight", colors=["#00ff88", "#00a8ff", "#ff9500"], speed=65, density=40), layer("circuit", colors=["#5ac8fa"], speed=60, size=30, density=25, blend="add")],
            "Bildstörung": [static("#0a0a12"), layer("glitch", speed=55, size=45, density=45)],
            "Quantenfeld": [layer("kaleido", colors=["#00123a", "#0080ff", "#00ffd5", "#8a2bff"], speed=30, size=45)],
            "Reaktor": [layer("pulse", colors=["#00ff66", "#aaff00"], size=70), layer("orbit", colors=["#eaffb0"], speed=35, size=25, blend="add")],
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
            "Schütze": [layer("breathe", colors=["#3a0a00"], speed=15), static("#1a0800", opacity=60), static("#ff9500", targets=_only(WASD)), static("#ff3b30", targets=_only(RELOAD)),
                        static("#5ac8fa", targets=_only(NUMBERS[:5])), static("#30d158", targets=_only(SHIFT, CONTROL, SPACE)), layer("touch", colors=["#ffffff"], speed=45, size=1)],
            "Helden-Arena": [static("#0a0f2a"), static("#ffd60a", targets=_only(QWER)), static("#bf5af2", targets=_only(NUMBERS[:6])), layer("splash", colors=["#5ac8fa", "#ff2d9b"], speed=45, size=30)],
            "Strategie": [static("#101c10"), static("#30d158", targets=_only(NUMBERS)), static("#ffd60a", targets=_only(FUNCTION)), static("#5ac8fa", targets=_only(ARROWS)), static("#ff453a", targets=_only(ESCAPE))],
            "Rennstrecke": [layer("stripes", colors=["#101014", "#26262e"], speed=70, size=35), static("#ff1a1a", targets=_only(ARROWS, WASD)), layer("chase", colors=["#ffffff", "#ff2020"], speed=70, size=35, density=20, blend="add", opacity=60)],
            "Flugsimulator": [layer("gradient", colors=["#1f7bd8", "#9bd4ff", "#3a7a3a"], angle=90, size=55), layer("clouds", colors=["#ffffff", "#8fa8c0"], speed=20, size=70, blend="multiply")],
            "Magier": [layer("clouds", colors=["#12002a", "#5a1fd0", "#c86bff"], speed=28, size=55), layer("splash", colors=["#ffe08a", "#7afcff"], speed=35, size=45, blend="add")],
            "Drachenfeuer": [static("#1a0000"), layer("fire", colors=["#8a0000", "#ff4a00", "#ffe27a"], speed=70, size=85), layer("splash", colors=["#ffffff"], speed=40, size=40, blend="add")],
            "Zombie-Nacht": [layer("clouds", colors=["#020a02", "#143a10", "#3f7a1a"], speed=15, size=60), layer("glitch", colors=["#8a0010"], speed=20, size=40, density=12), layer("lightning", colors=["#c8ffb0"], speed=20, density=20, blend="add")],
            "Ninja": [static("#060608"), layer("scanner", colors=["#ff0f2a"], speed=70, size=20, angle=25), layer("touch", colors=["#ff0f2a"], speed=30, size=40)],
            "Pixel-Abenteuer": [layer("dancefloor", colors=["#3f9b3f", "#6fcf4f", "#8a5a2a", "#4aa8ff"], speed=12, size=25, density=95)],
            "Boss-Kampf": [static("#0c0004"), layer("heartbeat", colors=["#ff0f2a"], speed=70), layer("lightning", colors=["#ff9bd0"], speed=40, density=35, blend="add")],
            "Siegesserie": [layer("wave", colors=["#5a3a00", "#ffb300", "#fff0b0", "#ffb300"], speed=40, size=45, angle=20), layer("fireworks", colors=["#ffffff", "#ffe08a"], speed=50, size=45, density=40, blend="add")],
        },
        "Ruhig und bei der Arbeit": {
            "Sanftes Weiß": [static("#ffe2c0", opacity=70)],
            "Lagune": [layer("wave", colors=["#003c4d", "#00a3a3", "#0a5c8a"], speed=12, size=100)],
            "Lavendel": [layer("wave", colors=["#4b2a85", "#8a63d2", "#34406e"], speed=12, size=100, angle=30)],
            "Atempause": [layer("breathe", colors=["#1fa88f", "#3a7bd5"], speed=12)],
            "Tastengruppen": [static("#20314f"), static("#5ac8fa", targets=_only(FUNCTION)), static("#30d158", targets=_only(NUMBERS)), static("#ffd60a", targets=_only(ARROWS)),
                              static("#ff453a", targets=_only(ESCAPE)), static("#bf5af2", targets=_only(ENTER))],
            "Akkuanzeige": [static("#0b0f1a"), layer("battery")],
            "Kaminabend": [layer("candle", speed=22, size=90)],
            "Leselampe": [layer("gradient", colors=["#ffb060", "#ffe0b0", "#ffb060"], angle=0, size=70, opacity=80)],
            "Nachtmodus": [static("#3a0a00")],
            "Meditation": [layer("clouds", colors=["#0a2a3a", "#1f7a8a", "#a8e0d0"], speed=8, size=100)],
            "Abendrot": [layer("clouds", colors=["#3a1040", "#c04a5a", "#ffb070"], speed=8, size=100)],
            "Tiefes Blau": [layer("breathe", colors=["#0a3aa0", "#0a60c0"], speed=8), static("#061a4a", opacity=55)],
            "Konzentration": [static("#e8f0ff", opacity=60), layer("breathe", colors=["#5ac8fa"], speed=6, opacity=35)],
            "Minze": [layer("wave", colors=["#0f5a48", "#5fe0b8", "#c8fff0"], speed=10, size=100, angle=45)],
            "Schreibfluss": [static("#101a2c"), layer("splash", colors=["#5ac8fa", "#8fd8ff"], speed=20, size=25, opacity=70)],
            "Programmieren": [static("#12203a"), static("#5ac8fa", targets=_only(FUNCTION)), static("#ff9500", targets=_only(ESCAPE, ENTER)), static("#bf5af2", targets=_only(SHIFT, CONTROL)), layer("touch", colors=["#30d158"], speed=30, size=1)],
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
            "Kaleidoskop": [layer("kaleido", speed=40, size=50)],
            "Regenbogen-Umlauf": [layer("orbit", colors=RAINBOW, speed=35, size=100)],
            "Regenbogen-Nebel": [layer("clouds", colors=RAINBOW, speed=20, size=80)],
            "Farbwechsel": [layer("wipe", colors=RAINBOW, speed=35, size=40, angle=30)],
            "Buntes Feuer": [static("#0a0010"), layer("fire", colors=["#4a00ff", "#ff0080", "#ffd000"], speed=50, size=70)],
            "Farbregen": [static("#04040a"), layer("rain", colors=RAINBOW, speed=55, density=70)],
            "Bunte Sterne": [static("#04040c"), layer("starlight", colors=RAINBOW, speed=40, density=60)],
            "Papagei": [layer("wave", colors=["#ff1f1f", "#ffd000", "#00b050", "#0070ff"], speed=30, size=45, angle=60)],
            "Einhorn": [layer("aurora", colors=["#ff9be8", "#b69cff", "#9be8ff", "#fff3a8"], speed=30, size=60), stars(speed=45, density=20)],
            "Mosaik": [layer("dancefloor", colors=["#ff5a5f", "#00a699", "#fc642d", "#ffd35c", "#484fb8"], speed=20, size=35, density=100)],
        },
        "Maus und Unterlicht": {
            "Umlauf": [static("#04040a"), layer("orbit", speed=40, size=60)],
            "Zwei Kometen": [static("#02020a"), layer("orbit", colors=["#ffffff", "#ff7a00"], speed=55, size=30)],
            "Drehlicht": [static("#0a0400"), layer("orbit", colors=["#ff9500"], speed=45, size=35)],
            "Dreiklang": [layer("orbit", colors=["#ff0040", "#00ff80", "#0060ff"], speed=30, size=90)],
            "Regenbogenring": [layer("wheel", speed=30)],
            "Schneller Ring": [layer("wheel", speed=75)],
            "Perlenkette": [static("#050510"), layer("chase", speed=30, size=40, density=50)],
            "Tankanzeige": [static("#080808"), layer("battery")],
            "Unterbodenlicht": [layer("wave", colors=["#7a00ff", "#ff00c8", "#00c8ff"], speed=25, size=50, angle=90)],
            "Pulsar": [static("#02000a"), layer("ripple", colors=["#7afcff", "#ff7ad9"], speed=45, size=50)],
            "Glimmende Kohle": [layer("candle", colors=["#2a0000", "#ff2a00", "#ff9a30"], speed=30, size=60)],
            "Polarkreis": [layer("orbit", colors=["#00ffa3", "#19c7ff", "#7a3cff"], speed=15, size=100), stars(density=12, opacity=50)],
            "Kreissäge": [static("#0a0a0c"), layer("chase", colors=["#dfe6f0", "#ff2020"], speed=80, size=20, density=80)],
            "Schildkröte": [layer("dancefloor", colors=["#1f5a2a", "#3f8a3a", "#8ab84a"], speed=8, size=60, density=90)],
        },
        "Reagiert auf dich": {
            "Tippwelle": [static("#060a18"), layer("splash", speed=35, size=50)],
            "Tintenklecks": [static("#f0f4ff", opacity=35), layer("splash", colors=["#0a2aff", "#5a00c8"], speed=18, size=35)],
            "Wasseroberfläche": [layer("clouds", colors=["#00284a", "#00507a", "#0a86a8"], speed=15, size=80), layer("splash", colors=["#c8f8ff"], speed=25, size=70, blend="add")],
            "Funkenschlag": [static("#0c0400"), layer("touch", colors=["#ffe08a", "#ff7a00"], speed=35, size=70), layer("splash", colors=["#ff5a00"], speed=55, size=25, blend="add")],
            "Klick-Echo": [static("#0a0014"), layer("splash", colors=["#ff2d9b", "#00e5ff"], speed=30, size=90)],
            "Heiße Tasten": [static("#001030"), layer("touch", colors=["#ff3c00"], speed=5, size=55)],
            "Schreibmaschine": [static("#201a10"), layer("touch", colors=["#ffe9c0"], speed=40, size=1)],
            "Bunte Tasten": [static("#0a0a10"), layer("touch", colors=RAINBOW, speed=12, size=45)],
            "Schockwelle": [static("#02060c"), layer("splash", colors=["#ffffff"], speed=70, size=100), layer("touch", colors=["#5ac8fa"], speed=30, size=60, blend="add")],
            "Laserfinger": [static("#0a0000"), layer("touch", colors=["#ff0000", "#00ff40"], speed=20, size=1), layer("splash", colors=["#ff0000", "#00ff40"], speed=60, size=60, opacity=50, blend="add")],
            "Sternenstaub": [static("#05030f"), stars("#b69cff", speed=20, density=15), layer("splash", colors=["#ffe08a", "#ff9bf0", "#9be8ff"], speed=22, size=40, blend="add")],
        },
        "Musik": {
            "Musikpegel": [static("#04040a"), layer("spectrum", size=55)],
            "Musikpegel Neon": [static("#08000f"), layer("spectrum", colors=["#00e5ff", "#a14bff", "#ff2d9b"], size=60)],
            "Musikpegel Eis": [static("#000a18"), layer("spectrum", colors=["#0a5cff", "#2fd0ff", "#ffffff"], size=60)],
            "Musikpegel Regenbogen": [static("#060606"), layer("wave", speed=20, size=70), layer("static", colors=["#000000"], opacity=55), layer("spectrum", colors=["#ffffff"], size=55, opacity=75, blend="add")],
            "Musikpuls": [static("#05050c"), layer("pulse", size=60)],
            "Bassherz": [static("#100004"), layer("pulse", colors=["#ff0f3a", "#ff5a7a"], size=75)],
            "Club": [layer("dancefloor", speed=35, size=55, density=60, opacity=45), layer("pulse", colors=["#ff2d9b", "#00e5ff", "#ffe600"], size=80, blend="add")],
            "Festival": [layer("clouds", colors=["#1a0033", "#5a0a6a", "#0a2a7a"], speed=30, size=60), layer("spectrum", colors=["#ff7a00", "#ffd60a", "#ffffff"], size=50, blend="add")],
            "Lagerfeuerlied": [layer("candle", speed=25, size=60, opacity=60), layer("pulse", colors=["#ff6a00", "#ffd27a"], size=45, blend="add")],
            "Synthwave": [layer("gradient", colors=["#1a0033", "#7a0a7a", "#ff4f81"], angle=90, size=60), layer("spectrum", colors=["#00e5ff", "#ff9bf0"], size=55, blend="add")],
        },
        "Rechner": {
            "Rechner im Blick": [static("#020308"), layer("cores"), layer("volume")],
            "Rechner in Blau": [static("#00030a"), layer("cores", colors=["#0a5cff", "#2fd0ff", "#ffffff", "#bf5af2"]), layer("volume", colors=["#0a5cff", "#ffffff"])],
            "Lautstärkebalken": [layer("clouds", colors=["#0b1a3a", "#3f6fd8", "#7a3cff"], speed=20, size=60, opacity=60), layer("volume")],
        },
        "Neon": {
            "Neonröhren": [layer("stripes", colors=["#ff007a", "#10001a", "#00e5ff", "#10001a"], speed=10, size=25, angle=0)],
            "Neon-Nebel": [layer("clouds", colors=["#14002a", "#ff007a", "#00e5ff"], speed=25, size=60)],
            "Neon-Regen": [layer("gradient", colors=["#0a0018", "#200038"], angle=90), layer("rain", colors=["#ff2d9b", "#00e5ff", "#a14bff"], speed=65, density=55)],
            "Neon-Leitung": [static("#0a0014"), layer("circuit", colors=["#ff2d9b", "#00e5ff"], speed=50, size=60, density=60)],
            "Neon-Welle": [layer("wave", colors=["#ff007a", "#7a00ff", "#00e5ff", "#7a00ff"], speed=35, size=60, angle=15)],
            "Neon-Prisma": [layer("kaleido", colors=["#ff007a", "#00e5ff", "#7dff00"], speed=35, size=35)],
            "Grüner Blitz": [static("#010a02"), layer("scanner", colors=["#39ff14"], speed=50, size=70), layer("starlight", colors=["#39ff14"], speed=55, density=15, blend="add")],
            "Giftküche": [static("#041004"), layer("blobs", colors=["#0a4a0a", "#39ff14", "#e0ff60"], speed=30, size=55, density=55)],
            "Violette Nacht": [layer("aurora", colors=["#7a1fff", "#c03cff", "#ff5fd0"], speed=25, size=70), static("#0a0018", opacity=25)],
            "Arcade": [layer("dancefloor", colors=["#ff007a", "#00e5ff", "#ffe600"], speed=45, size=30, density=45), layer("snake", colors=["#ffffff", "#7dff00", "#ff3b30"], speed=40, size=35)],
        },
        "Edelsteine und Metall": {
            name: [layer("clouds", colors=colors, speed=14, size=55), layer("scanner", colors=["#ffffff"], speed=12, size=35, angle=30, opacity=opacity, blend="add"), stars(speed=22, density=6, opacity=60)]
            for name, colors, opacity in (
                ("Rubin", ["#3a0008", "#b80020", "#ff5a6a"], 35), ("Saphir", ["#000f4a", "#0a3ad0", "#6fa8ff"], 35), ("Smaragd", ["#00260f", "#00924a", "#6fffb0"], 35),
                ("Amethyst", ["#1a0038", "#7a2fd0", "#d8a8ff"], 35), ("Bernstein", ["#3a1400", "#d87a00", "#ffd070"], 35), ("Türkis", ["#002a2a", "#00a8a0", "#a0fff0"], 35),
                ("Gold", ["#4a2c00", "#d89a10", "#fff0a8"], 55), ("Silber", ["#2a3038", "#98a4b4", "#ffffff"], 55), ("Kupfer", ["#2c0e04", "#b85a2a", "#ffc49a"], 55),
                ("Opal", ["#7fd0e0", "#ffc0e0", "#e0ffd0", "#c0c8ff"], 30), ("Obsidian", ["#040408", "#1c1a30", "#4a4470"], 50))
        },
        "Vereins- und Landesfarben": {
            **{name: [layer("gradient", colors=colors, angle=angle, size=58), layer("wave", colors=["#ffffff", "#a0a0a0"], speed=18, size=45, blend="multiply")]
               for name, colors, angle in (
                   ("Schwarz-Rot-Gold", ["#101010", "#101010", "#e00010", "#e00010", "#ffc000", "#ffc000"], 90), ("Rot-Weiß-Rot", ["#e00010", "#ffffff", "#e00010"], 90),
                   ("Blau-Weiß-Rot", ["#0030b0", "#ffffff", "#e00010"], 0), ("Grün-Weiß-Rot", ["#00903a", "#ffffff", "#d81020"], 0), ("Blau-Gelb", ["#0057d8", "#0057d8", "#ffd700", "#ffd700"], 90))},
            "Schwarz-Gelb": [layer("stripes", colors=["#ffe000", "#0a0a0a"], speed=12, size=45, angle=45)],
            "Blau-Weiß": [layer("stripes", colors=["#0040c0", "#ffffff"], speed=12, size=45, angle=0)],
            "Rot-Weiß": [layer("stripes", colors=["#e00010", "#ffffff"], speed=12, size=45, angle=0)],
            "Grün-Weiß": [layer("stripes", colors=["#009040", "#ffffff"], speed=12, size=45, angle=0)],
            "Regenbogenflagge": [layer("gradient", colors=["#e40303", "#ff8c00", "#ffed00", "#008026", "#004dff", "#750787"], angle=90, size=58)],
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


def recolor(layers: list[dict], name: str) -> list[dict]:
    """Färbt eine Szene in eine Farbwelt um. Hell und dunkel bleiben, wie sie sind, Ebenen zum Abdunkeln auch."""
    colors = PALETTES.get(name)
    if colors is None:
        return layers
    found, turn = copy.deepcopy(layers), 0
    for entry in found:
        if entry["blend"] == "multiply" or entry["effect"] in ("picture", "battery"):
            continue
        entry["colors"] = [_tint(color, colors, turn + place, len(entry["colors"])) for place, color in enumerate(entry["colors"])]
        entry["keys"] = {device: {led: _tint(color, colors, turn + int(led), 0) for led, color in leds.items()} for device, leds in entry["keys"].items()}
        if entry["effect"] != "static" or max(rgb(entry["colors"][0])) > 90:
            turn += 1  # die nächste Ebene fängt mit einer anderen Farbe an
    return found


def _tint(old: str, colors: list[str], place: int, count: int) -> str:
    bright = max(rgb(old)) / 255
    if count > len(colors):  # mehr Farben als in der Farbwelt: dazwischen mischen, damit keine zweimal hintereinander kommt
        way = place % count / count * len(colors)
        first, second = rgb(colors[int(way) % len(colors)]), rgb(colors[(int(way) + 1) % len(colors)])
        new = [a + (b - a) * (way % 1) for a, b in zip(first, second, strict=True)]
    else:
        new = list(rgb(colors[place % len(colors)]))
    scale = bright if bright < 0.45 else 1.0
    return "#" + bytes(min(255, round(v * scale)) for v in new).hex()
