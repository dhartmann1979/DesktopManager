"""Fertige Lichter für ein einzelnes Gerät, mit den Effekten, die es selbst beherrscht.

Anders als die Vorlagen des Lichtstudios (templates.py) laufen sie im Gerät weiter, auch ohne die App. Ein Licht beschreibt drei
Stellen: Mausrad, Logo und Unterlicht. Geräte ohne Zonen zeigen den Grundeffekt, unbekannte Effekte werden zur festen Farbe.
"""

from __future__ import annotations

import re

PLACES = {"scroll": "scroll", "wheel": "scroll", "backlight": "scroll", "logo": "logo"}  # alle übrigen Zonen: strip
FIELDS = ("effect", "color", "color2", "mode", "speed", "direction")
EFFECTS = ("static", "breathe", "cycle", "wave", "ripple", "reactive", "starlight", "off", "keys")


def _part(effect: str, color: str = "#ffffff", color2: str = "", speed: int = 50) -> dict:
    return {"effect": effect, "color": color, "color2": color2 or color, "mode": "dual" if color2 else "single", "speed": speed, "direction": 1}


def _still(name: str, scroll: str, logo: str, strip: str) -> tuple:
    return name, _part("static", strip), _part("static", scroll), _part("static", logo)


def _breath(name: str, first: str, second: str, logo: str = "") -> tuple:
    return name, _part("breathe", first, second), _part("breathe", first, second), _part("static", logo or first)


def _stars(name: str, first: str, second: str, speed: int = 50) -> tuple:
    return name, _part("starlight", first, second, speed), _part("static", first), _part("breathe", second)


def _react(name: str, color: str, rest: str, speed: int = 80) -> tuple:
    return name, _part("reactive", color, speed=speed), _part("reactive", color, speed=speed), _part("static", rest)


# Gruppe → (Name, Unterlicht und Grundeffekt, Mausrad, Logo)
GROUPS = {
    "Ruhig": [
        _still("Warmes Weiß", "#ffb46b", "#ffb46b", "#ffa04d"), _still("Kaltes Weiß", "#dfeaff", "#ffffff", "#cfe0ff"),
        _still("Mitternacht", "#1b2a6b", "#3f5bd9", "#0b1440"), _still("Salbei", "#9fc49a", "#d7e8c8", "#5f8f6a"),
        _still("Rosé", "#ff9fb2", "#ffd3dc", "#d9627f"), _breath("Tiefes Atmen", "#0a84ff", "#001b4d"),
        _breath("Lavendel", "#b08cff", "#3a1f7a"), _breath("Glimmen", "#ff7a1a", "#3a0c00"),
    ],
    "Zweifarbig": [
        _still("Feuer und Eis", "#ff3b1f", "#ffffff", "#1fa2ff"), _still("Miami", "#00e5ff", "#ff2d9b", "#ff2d9b"),
        _still("Neonnacht", "#ff00c8", "#00ffd0", "#7a00ff"), _still("Limette und Lila", "#b6ff00", "#7a2cff", "#7a2cff"),
        _still("Gold und Schwarzblau", "#ffc021", "#ffc021", "#0a1a4a"), _still("Koralle und Türkis", "#ff6f59", "#17c3b2", "#17c3b2"),
        _still("Kirsche und Mint", "#ff1f4b", "#7dffc8", "#ff1f4b"), _still("Kupfer und Petrol", "#ff8a3d", "#0fa3b1", "#0f6e84"),
    ],
    "Bewegt": [
        ("Regenbogen", _part("wave"), _part("cycle"), _part("cycle")), ("Farbreise", _part("cycle"), _part("cycle"), _part("cycle")),
        ("Welle mit weißem Logo", _part("wave"), _part("static"), _part("static")),
        ("Welle mit Herzschlag", _part("wave"), _part("breathe", "#ff1f3d", "#200004"), _part("breathe", "#ff1f3d", "#200004")),
        _breath("Polizei", "#ff0018", "#0033ff", "#ffffff"), _breath("Lagune", "#00ffc6", "#0066ff"), _breath("Lava", "#ff2a00", "#ffb300"),
        _breath("Zuckerwatte", "#ff8fd8", "#8fd8ff"), _breath("Giftgrün", "#7dff00", "#003d10"), _breath("Abendrot", "#ff4e50", "#7a2cff"),
    ],
    "Sterne": [
        _stars("Sternenhimmel", "#ffffff", "#2b4bff"), _stars("Glühwürmchen", "#d8ff3a", "#1f7a1a", 30), _stars("Schneefall", "#ffffff", "#8fd0ff", 40),
        _stars("Funkenflug", "#ff7a00", "#ff1a00", 90), _stars("Galaxie", "#c77dff", "#3a0ca3"), _stars("Champagner", "#ffe3a3", "#ffb300", 60),
    ],
    "Spiel": [
        _react("Blitz", "#ffffff", "#0a84ff", 100), _react("Treffer", "#ff1a1a", "#3a0000", 100), _react("Nachhall", "#00e5ff", "#00384a", 30),
        _react("Goldregen", "#ffd60a", "#3a2c00"), _still("Tarnmodus", "#0c1a0c", "#1a2e12", "#0a140a"), _still("Alarmstufe Rot", "#ff0000", "#ff0000", "#ff0000"),
        _still("Ziel erfasst", "#30ff6a", "#30ff6a", "#083d18"), ("Alles aus", _part("off"), _part("off"), _part("off")),
    ],
    "Jahreszeit": [
        _still("Weihnachten", "#ff1f2e", "#ffd60a", "#0fa44a"), _breath("Advent", "#ff8a1f", "#7a0f12", "#ffd27a"), _breath("Silvester", "#ffd60a", "#ff2d9b", "#ffffff"),
        _still("Frühling", "#ffd1e8", "#fff27a", "#7ddf64"), _still("Sommerstrand", "#ffe08a", "#ff9f45", "#1fb6d9"), _still("Herbstlaub", "#ff8c1a", "#c1440e", "#7a3b0a"),
        _breath("Kürbisnacht", "#ff6a00", "#5a00a8", "#ff6a00"), _stars("Winter", "#eaf6ff", "#5ab4ff", 30),
    ],
}


def _shown(part: dict, effects: list[str]) -> dict:
    """Ein Teil mit einem Effekt, den die Zone kennt"""
    if part["effect"] in effects:
        return part
    options = {"wave": ("cycle",), "ripple": ("reactive",), "reactive": ("ripple",), "starlight": ("breathe",), "off": ()}.get(part["effect"], ())
    return {**part, "effect": next((e for e in (*options, "static") if e in effects), effects[0] if effects else "static")}


def _light(caps: dict, base: dict, zones: dict[str, dict]) -> dict:
    """Was an das Gerät geht"""
    effects = [e for e in caps.get("effects") or () if e != "keys"]
    own = {zone["key"]: _shown(zones[zone["key"]], zone["effects"]) for zone in caps.get("zones") or () if zone["key"] in zones}
    return {**_shown(base, effects), "logo": zones.get("logo", base)["color"], "zones": own}


def ready(caps: dict) -> list[dict]:
    """Alle fertigen Lichter, passend gemacht für ein Gerät"""
    keys = [zone["key"] for zone in caps.get("zones") or ()]
    found = []
    for group, rows in GROUPS.items():
        for name, strip, scroll, logo in rows:
            parts = {"scroll": scroll, "logo": logo, "strip": strip}
            zones = {key: parts[PLACES.get(key, "strip")] for key in keys} | {"logo": logo}
            found.append({"name": name, "group": group, "own": False, "colors": _colors(scroll, logo, strip), "light": _light(caps, strip, zones)})
    return found


def _colors(*parts: dict) -> list[str]:
    """Farben für das kleine Bild, bei bunten Effekten der Regenbogen"""
    found = []
    for part in parts:
        if part["effect"] in ("wave", "cycle"):
            return ["#ff453a", "#ffd60a", "#30d158", "#0a84ff", "#bf5af2"]
        found += [part["color"], part["color2"]] if part["mode"] == "dual" else [part["color"]]
    return list(dict.fromkeys(found))[:5]


def _clean(raw) -> dict | None:
    if not isinstance(raw, dict) or not isinstance(raw.get("effect"), str) or raw["effect"] not in EFFECTS or raw["effect"] == "keys":
        return None
    part = _part(raw["effect"])
    for key in ("color", "color2"):
        if isinstance(raw.get(key), str) and re.fullmatch(r"#[0-9a-fA-F]{6}", raw[key]):
            part[key] = raw[key].lower()
    part["mode"] = raw.get("mode") if raw.get("mode") in ("single", "dual", "random") else "single"
    part["speed"] = max(1, min(100, int(raw["speed"]))) if isinstance(raw.get("speed"), (int, float)) else 50
    part["direction"] = raw.get("direction") if raw.get("direction") in (1, 2, 6, 7) else 1
    return part


def keep(light: dict) -> dict | None:
    """Macht aus dem Licht eines Geräts eine eigene Vorlage. Einzeln gemalte Tasten gehören ins Geräteprofil, nicht hierher"""
    base = _clean(light)
    if base is None:
        return None
    zones = {key: part for key, raw in (light.get("zones") or {}).items() if (part := _clean(raw))}
    if "logo" not in zones and isinstance(light.get("logo"), str):
        zones["logo"] = _clean({**base, "color": light["logo"]})
    return {"base": base, "zones": zones}


def own(stored: dict, caps: dict) -> list[dict]:
    """Eigene Vorlagen, passend gemacht für ein Gerät. Zonen, die es dort nicht gibt, fallen weg"""
    found = []
    for name, look in stored.items():
        base = _clean(look.get("base")) if isinstance(look, dict) else None
        if base is None:
            continue
        saved = look.get("zones") if isinstance(look.get("zones"), dict) else {}
        zones = {key: part for key, raw in saved.items() if (part := _clean(raw))}
        found.append({"name": str(name), "group": "Eigene", "own": True, "colors": _colors(base, *zones.values()), "light": _light(caps, base, zones)})
    return found
