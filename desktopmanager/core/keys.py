"""Tasten: HID-Codes, Linux-Tastencodes und der Plan der G915 für die Anzeige."""

from __future__ import annotations

from functools import lru_cache

LOGO_ZONE = 210
G_ZONE = 180
# Runde Tasten der G915 mit eigener LED: Zeichen auf der Zeichnung -> Zone
LAMPS = {"light": 153, "play": 155, "mute": 156, "next": 157, "prev": 158}

# HID-Usage -> (Beschriftung auf deutscher Tastatur, Linux-Tastencode)
KEYS: dict[int, tuple[str, int]] = {
    **{0x04 + i: (c, code) for i, (c, code) in enumerate(zip(
        "ABCDEFGHIJKLMNOPQRSTUVWXZY",  # Z und Y nach deutscher Beschriftung
        (30, 48, 46, 32, 18, 33, 34, 35, 23, 36, 37, 38, 50, 49, 24, 25, 16, 19, 31, 20, 22, 47, 17, 45, 21, 44),
    ))},
    **{0x1E + i: (str((i + 1) % 10), 2 + i) for i in range(10)},
    0x28: ("Enter", 28), 0x29: ("Esc", 1), 0x2A: ("Rück", 14), 0x2B: ("Tab", 15), 0x2C: ("Leertaste", 57),
    0x2D: ("ß", 12), 0x2E: ("´", 13), 0x2F: ("Ü", 26), 0x30: ("+", 27), 0x32: ("#", 43), 0x33: ("Ö", 39),
    0x34: ("Ä", 40), 0x35: ("^", 41), 0x36: (",", 51), 0x37: (".", 52), 0x38: ("-", 53), 0x39: ("Feststell", 58),
    **{0x3A + i: (f"F{i + 1}", 59 + i) for i in range(10)}, 0x44: ("F11", 87), 0x45: ("F12", 88),
    0x46: ("Druck", 99), 0x47: ("Rollen", 70), 0x48: ("Pause", 119), 0x49: ("Einfg", 110), 0x4A: ("Pos1", 102),
    0x4B: ("Bild↑", 104), 0x4C: ("Entf", 111), 0x4D: ("Ende", 107), 0x4E: ("Bild↓", 109), 0x4F: ("→", 106),
    0x50: ("←", 105), 0x51: ("↓", 108), 0x52: ("↑", 103), 0x53: ("Num", 69), 0x54: ("Num /", 98),
    0x55: ("Num *", 55), 0x56: ("Num −", 74), 0x57: ("Num +", 78), 0x58: ("Num Enter", 96),
    **{0x59 + i: (f"Num {(i + 1) % 10}", code) for i, code in enumerate((79, 80, 81, 75, 76, 77, 71, 72, 73, 82))},
    0x63: ("Num ,", 83), 0x64: ("<", 86), 0x65: ("Menü", 127),
    **{0x68 + i: (f"F{13 + i}", 183 + i) for i in range(12)},
}
# HID-Usage -> was mit Umschalt kommt, auf der Kappe über der Beschriftung
UPPER = dict(zip((*range(0x1E, 0x28), 0x2D, 0x2E, 0x30, 0x32, 0x35, 0x36, 0x37, 0x38, 0x64), "!\"§$%&/()=?`*'°;:_>"))
# Bit in der HID-Modifikator-Maske -> (Beschriftung, Linux-Tastencode, HID-Usage)
MODIFIERS = {
    0x01: ("Strg", 29, 0xE0), 0x02: ("Umschalt", 42, 0xE1), 0x04: ("Alt", 56, 0xE2), 0x08: ("Super", 125, 0xE3),
    0x10: ("Strg rechts", 97, 0xE4), 0x20: ("Umschalt rechts", 54, 0xE5), 0x40: ("AltGr", 100, 0xE6),
    0x80: ("Super rechts", 126, 0xE7),
}
# Name -> (Beschriftung, HID-Consumer-Usage, Linux-Tastencode)
MEDIA = {
    "play": ("Wiedergabe/Pause", 0xCD, 164), "stop": ("Stopp", 0xB7, 166), "next": ("Nächster Titel", 0xB5, 163),
    "prev": ("Vorheriger Titel", 0xB6, 165), "up": ("Lauter", 0xE9, 115), "down": ("Leiser", 0xEA, 114),
    "mute": ("Stumm", 0xE2, 113), "calc": ("Taschenrechner", 0x192, 140), "mail": ("E-Mail", 0x18A, 155),
}


def zone_of(usage: int) -> int:
    """LED-Zone einer Taste auf der Tastatur."""
    return usage - 120 if usage >= 0xE0 else usage - 3


def _plan() -> list[tuple[int, str, float, float, float, float]]:
    """(HID-Usage, Beschriftung, x, y, Breite, Höhe) der ISO-DE-Tastatur in Tastenbreiten."""
    plan: list[tuple[int, str, float, float, float, float]] = []

    def row(y: float, x: float, *entries) -> None:
        for entry in entries:
            if isinstance(entry, float):
                x += entry
                continue
            usage, label, width = entry if isinstance(entry, tuple) else (entry, KEYS[entry][0], 1)
            plan.append((usage, label, x, y, width, 1))
            x += width

    row(0, 0, 0x29, 1.0, 0x3A, 0x3B, 0x3C, 0x3D, 0.5, 0x3E, 0x3F, 0x40, 0x41, 0.5, 0x42, 0x43, 0x44, 0x45, 0.25,
        0x46, 0x47, 0x48)
    row(1.25, 0, 0x35, *range(0x1E, 0x28), 0x2D, 0x2E, (0x2A, "⟵", 2), 0.25, 0x49, 0x4A, 0x4B)
    row(2.25, 0, (0x2B, "Tab", 1.5), 0x14, 0x1A, 0x08, 0x15, 0x17, 0x1C, 0x18, 0x0C, 0x12, 0x13, 0x2F, 0x30)
    plan.append((0x28, "⏎", 13.75, 2.25, 1.25, 2))
    row(2.25, 15.25, 0x4C, 0x4D, 0x4E)
    row(3.25, 0, (0x39, "⇪", 1.75), 0x04, 0x16, 0x07, 0x09, 0x0A, 0x0B, 0x0D, 0x0E, 0x0F, 0x33, 0x34, 0x32)
    row(4.25, 0, (0xE1, "⇧", 1.25), 0x64, 0x1D, 0x1B, 0x06, 0x19, 0x05, 0x11, 0x10, 0x36, 0x37, 0x38,
        (0xE5, "⇧", 2.75), 1.25, 0x52)
    row(5.25, 0, (0xE0, "Strg", 1.25), (0xE3, "❖", 1.25), (0xE2, "Alt", 1.25), (0x2C, "", 6.25), (0xE6, "AltGr", 1.25),
        (0xE7, "❖", 1.25), (0x65, "☰", 1.25), (0xE4, "Strg", 1.25), 0.25, 0x50, 0x51, 0x4F)
    return plan


def _numpad() -> list[tuple[int, str, float, float, float, float]]:
    x = 18.5
    keys = [(0x53, "Num", 0, 0), (0x54, "/", 1, 0), (0x55, "*", 2, 0), (0x56, "−", 3, 0),
            (0x5F, "7", 0, 1), (0x60, "8", 1, 1), (0x61, "9", 2, 1), (0x5C, "4", 0, 2), (0x5D, "5", 1, 2),
            (0x5E, "6", 2, 2), (0x59, "1", 0, 3), (0x5A, "2", 1, 3), (0x5B, "3", 2, 3), (0x63, ",", 2, 4)]
    plan = [(usage, label, x + dx, 1.25 + dy, 1.0, 1.0) for usage, label, dx, dy in keys]
    return plan + [(0x57, "+", x + 3, 2.25, 1, 2), (0x58, "⏎", x + 3, 4.25, 1, 2), (0x62, "0", x, 5.25, 2, 1)]


@lru_cache(maxsize=2)
def layout(tkl: bool) -> list[dict]:
    """Der Plan für die Oberfläche. Die große G915 hat links G1–G5 und rechts einen Ziffernblock."""
    shift = 0 if tkl else 1.4
    keys = [
        {"zone": zone_of(u), "usage": u, "label": label, "x": x + shift, "y": y, "w": w, "h": h}
        for u, label, x, y, w, h in _plan() + ([] if tkl else _numpad())
    ]
    if not tkl:
        keys += [{"zone": G_ZONE + i, "usage": 0, "label": f"G{i + 1}", "x": 0, "y": 1.25 + i, "w": 1, "h": 1}
                 for i in range(5)]
    return keys


def _compact(form: str) -> list[tuple[int, str, float, float, float, float]]:
    """Kleine Tastaturen ohne eigenen Navigationsblock"""
    first = 0.0 if form in ("60", "65") else 1.25
    keys = [(u, label, x, y - 1.25 + first, w, h) for u, label, x, y, w, h in _plan() if x < 15 and 1.25 <= y <= 4.25 and u != 0xE5]
    low = first + 4
    if first:
        keys += [(u, KEYS[u][0], float(i), 0.0, 1.0, 1.0)
                 for i, u in enumerate((0x29, *range(0x3A, 0x46), 0x46, 0x4C))]
    keys += [(0xE0, "Strg", 0.0, low, 1.25, 1.0), (0xE3, "❖", 1.25, low, 1.25, 1.0), (0xE2, "Alt", 2.5, low, 1.25, 1.0),
             (0x2C, "", 3.75, low, 6.25, 1.0)]
    if form == "60":
        return keys + [(0xE5, "⇧", 12.25, low - 1, 2.75, 1.0), (0xE6, "AltGr", 10.0, low, 1.25, 1.0), (0xE7, "❖", 11.25, low, 1.25, 1.0),
                       (0x65, "☰", 12.5, low, 1.25, 1.0), (0xE4, "Strg", 13.75, low, 1.25, 1.0)]
    keys += [(0xE5, "⇧", 12.25, low - 1, 1.75, 1.0), (0xE6, "AltGr", 10.0, low, 1.0, 1.0), (0xE4, "Strg", 11.0, low, 1.0, 1.0),
             (0x52, "↑", 14.0, low - 1, 1.0, 1.0), (0x50, "←", 13.0, low, 1.0, 1.0), (0x51, "↓", 14.0, low, 1.0, 1.0)]
    if form == "laptop":
        arrows = ((0x50, "←", 12.75), (0x51, "↓", 13.5), (0x4F, "→", 14.25))
        return [k for k in keys if k[0] not in (0x50, 0x51)] + [(u, label, x, low, 0.75, 1.0) for u, label, x in arrows]
    column = (0x4C, 0x4B, 0x4E) if form == "65" else (0x4A, 0x4B, 0x4E)
    keys += [(u, KEYS[u][0], 15.0, first + i, 1.0, 1.0) for i, u in enumerate(column)]
    return keys + [(0x4F, "→", 15.0, low, 1.0, 1.0)]


def _m75() -> list[tuple[int, str, float, float, float, float]]:
    """RK-M75 mit ISO-Tasten: F-Tasten in Gruppen, rechts eine Spalte mit Abstand, die Pfeiltasten eine Viertelbreite tiefer"""
    moved = (0x4A, 0x4B, 0x4E, 0x4F, 0x50, 0x51, 0x52, 0xE6, 0xE4)
    keys = [k for k in _compact("75") if k[3] > 0 and k[0] not in moved]
    top = [(0x29, 0.0), *((0x3A + i, 1.25 + i + i // 4 * 0.25) for i in range(12)), (0x4C, 14.0)]
    keys += [(u, KEYS[u][0], x, 0.0, 1.0, 1.0) for u, x in top]
    keys += [(u, KEYS[u][0], 15.25, 1.25 + i, 1.0, 1.0) for i, u in enumerate((0x4A, 0x4B, 0x4E))]
    keys += [(0xE6, "AltGr", 10.0, 5.25, 1.0, 1.0), (0x65, "Fn", 11.0, 5.25, 1.0, 1.0), (0xE4, "Strg", 12.0, 5.25, 1.0, 1.0)]
    return keys + [(0x52, "↑", 14.25, 4.5, 1.0, 1.0), (0x50, "←", 13.25, 5.5, 1.0, 1.0), (0x51, "↓", 14.25, 5.5, 1.0, 1.0), (0x4F, "→", 15.25, 5.5, 1.0, 1.0)]


# Farben der Kappen an der schwarzen RK-M75, alle anderen sind schwarz
M75_CAPS = {
    "beige": (0x29, 0x28, 0x2C, 0x4F, 0x50, 0x51, 0x52),
    "grey": (0x3E, 0x3F, 0x40, 0x41, 0x4C, 0x2A, 0x2B, 0x39, 0xE1, 0xE5, 0xE0, 0xE3, 0xE2, 0xE6, 0x65, 0xE4, 0x4A, 0x4B, 0x4E),
}

# Drehknopf und Display der RK-M75
M75_PARTS = [{"kind": kind, "label": label, "icon": "", "zone": 0, "x": x, "y": y, "w": w, "h": w} for kind, label, x, y, w in (
    ("knob", "", 15.2, 0.0, 1.1), ("screen", "RK", 15.3, 4.3, 0.9))]


def _g915_extras(tkl: bool) -> list[dict]:
    """Was die G915 außer Tasten hat: Logo, M-Tasten, runde Gummitasten und die Lautstärkerolle.

    Groß: M-Tasten über F1–F4, Funk und Licht über F5–F8, Medientasten in der F-Reihe über dem Ziffernblock, darüber die Rolle.
    """
    shift = 0 if tkl else 1.4

    def part(kind: str, x: float, label: str = "", icon: str = "", y: float = 0.12, w: float = 0.58, h: float = 0.58) -> dict:
        return {"kind": kind, "label": label, "icon": icon, "zone": LAMPS.get(icon, 0), "x": x, "y": y, "w": w, "h": h}

    # je vier Tasten, mittig über ihren Nachbarn darunter
    parts = [] if tkl else [part("round", shift + 2.21 + i, label=label) for i, label in enumerate(("M1", "M2", "M3", "MR"))]
    parts += [part("round", shift + 6.71 + i, icon=icon) for i, icon in enumerate(("lightspeed", "bluetooth", "game", "light"))]
    media = ("prev", "play", "next", "mute")
    parts += [part("round", 11.21 + i, icon=icon) if tkl else part("round", 20.11 + i, icon=icon, y=1.16) for i, icon in enumerate(media)]
    return parts + [part("logo", 0, "G", w=1), part("roller", 15.3 if tkl else 20.9, y=0, w=2.9, h=0.62)]


def boards() -> dict[str, dict]:
    """Zeichnungen der Tastaturgrößen: Tasten, weitere Teile und Platz darüber. iso: die Taste ragt oben links 0,25 Breiten weiter"""

    def board(plan, extras=(), head=0.0, caps=None) -> dict:
        keys = plan if plan and isinstance(plan[0], dict) else [
            {"zone": zone_of(u), "usage": u, "label": label, "x": x, "y": y, "w": w, "h": h} for u, label, x, y, w, h in plan]
        keys = [{**key, "upper": UPPER.get(key["usage"], ""), "iso": key["usage"] == 0x28} for key in keys]
        if caps:  # Farbe der Kappe. Solche Kappen sind bedruckt und lassen kein Licht durch
            keys = [{**key, "cap": next((tone for tone, usages in caps.items() if key["usage"] in usages), "black")} for key in keys]
        # Leuchtende runde Tasten, im selben Maß wie die Tasten darunter
        lamps = [{"zone": p["zone"], "usage": 0, "x": p["x"], "y": round(p["y"] - head, 3), "w": p["w"], "h": p["h"]} for p in extras if p["zone"]]
        return {"keys": keys, "extras": list(extras), "lamps": lamps, "head": head}

    return {
        "g915": board(layout(False), _g915_extras(False), 0.95), "g915-tkl": board(layout(True), _g915_extras(True), 0.95),
        "full": board(_plan() + _numpad()), "tkl": board(_plan()),
        "m75": board(_m75(), M75_PARTS, caps=M75_CAPS),
        **{form: board(_compact(form)) for form in ("75", "65", "60", "laptop")},
    }


def key_zones(tkl: bool) -> list[int]:
    return [key["zone"] for key in layout(tkl)]
