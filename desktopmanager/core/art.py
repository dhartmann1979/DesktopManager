"""Welche Zeichnung zu welchem Modell passt: Mausform, Tastaturgröße, Tasten auf dem Rücken."""

from __future__ import annotations

import re

# Erste Regel, die im Namen vorkommt, gewinnt. Die Formen stehen in qml/components/shapes.js.
_MICE = {
    "rapoo": (
        (r"VT3|VT6|V300|V30\b|VPR8|MT750|MT760", "ergo"), (r"VT0|VT1|VT9 PRO MINI|ESM6", "slim"),
        (r"VT2|VT4|VT7|VT8|VT9|V20", "long"), (r"MT5|B10|C10|M\d", "pebble"),
    ),
    "logitech": (
        (r"VERTICAL|LIFT", "vertical"), (r"ERGO|TRACKBALL|M57\d", "ball"), (r"MX MASTER|MX2100", "master"),
        (r"ANYWHERE|PEBBLE|M\d{3}|SIGNATURE", "pebble"), (r"G60\d|G600", "mmo"), (r"G50\d|G70[23]|G90\d", "armor"),
        (r"G403|G703|G40\d", "ergo"), (r"PRO|G30\d|G10\d|G20\d|SUPERLIGHT", "slim"),
    ),
    "razer": (
        (r"VERTICAL", "vertical"), (r"NAGA", "mmo"), (r"PRO CLICK MINI|OROCHI|ATHERIS", "pebble"), (r"PRO CLICK", "master"),
        (r"BASILISK|MAMBA|OUROBOROS|IMPERATOR", "armor"), (r"DEATHADDER", "ergo"), (r"LANCEHEAD|DIAMONDBACK|TAIPAN", "long"),
        (r"VIPER|COBRA|ABYSSUS", "slim"),
    ),
}
_BOARDS = (
    (r"BLADE|BOOK 13", "laptop"), (r"65%", "65"), (r"MINI|60%", "60"), (r"75%", "75"),
    (r"TKL|TENKEYLESS|TOURNAMENT|\bPRO X\b|G713|G733|G413 ?TKL|G915 X? ?TKL", "tkl"), (r"KEYS MINI|K380|MX KEYS S? ?MINI|JORO", "75"),
)


def mouse_shape(vendor: str, name: str) -> str:
    upper = name.upper()
    return next((shape for rule, shape in _MICE.get(vendor, ()) if re.search(rule, upper)), "slim")


def board(name: str) -> str:
    upper = name.upper()
    return next((form for rule, form in _BOARDS if re.search(rule, upper)), "full")


def of(vendor: str, kind: str, name: str) -> str:
    """Kennung der Zeichnung, wie die Oberfläche sie erwartet"""
    if kind == "mouse":
        return mouse_shape(vendor, name)
    if kind == "keyboard":
        return "g915-tkl" if re.search(r"G915.*TKL", name.upper()) else "g915" if "G915" in name.upper() else board(name)
    return kind
