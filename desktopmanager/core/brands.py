"""Welche Marken DesktopManager kennt und woran es sie erkennt."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Brand:
    key: str
    name: str
    vids: tuple[int, ...] = ()
    pids: frozenset[int] = frozenset()  # leer: alle Produkte dieser Hersteller-Kennung
    lettering: str = ""  # Schriftzug auf der gezeichneten Maus
    words: str = ""  # Muster im Gerätenamen, wenn die Kennung nur den Chip-Hersteller verrät


TM025_PIDS = frozenset({0x026D, 0x026E, 0x026F})
BRANDS = {brand.key: brand for brand in (
    Brand("rapoo", "Rapoo", (0x24AE,), lettering="rapoo", words=r"rapoo"),
    Brand("logitech", "Logitech", (0x046D,), lettering="logi", words=r"logi|\bG91[35]\b"),
    Brand("razer", "Razer", (0x1532,), lettering="RAZER", words=r"razer"),
    Brand("corsair", "Corsair", (0x1B1C,), lettering="CORSAIR", words=r"corsair"),
    Brand("steelseries", "SteelSeries", (0x1038,), lettering="steelseries", words=r"steelseries"),
    Brand("asus", "ASUS", (0x0B05,), lettering="ROG", words=r"\basus|\brog\b|\btuf\b"),
    Brand("roccat", "Roccat", (0x1E7D,), lettering="ROCCAT", words=r"roccat"),
    Brand("turtlebeach", "Turtle Beach", (0x10F5,), lettering="TURTLE", words=r"turtle ?beach"),
    Brand("sharkoon", "Sharkoon", (0x1EA7, 0x2EA8), lettering="SHARK", words=r"sharkoon"),
    Brand("redragon", "Redragon", lettering="REDRAGON", words=r"redragon"),
    Brand("hxsj", "HXSJ", lettering="HXSJ", words=r"hxsj"),
    Brand("beyerdynamic", "beyerdynamic", (0x2E50,),
          words=r"beyer ?dynamic|\bmmx ?\d{3}|\baventho|\bamiron|\bxelento|\b(blue|free|soul|verio)[ _](byrd|\d{3})|\blagoon"),
    # 04F3 gehört dem Chip-Hersteller Elan. Er steckt auch in Touchpads, deshalb zählen nur diese drei Empfänger.
    Brand("saiggi", "Saiggi", (0x04F3,), TM025_PIDS, lettering="TM-025", words=r"saiggi|tm-?025"),
)}
# Chips, die in Geräten vieler kleiner Marken stecken, zum Beispiel Redragon, HXSJ und Sharkoon
CHIPS = (0x258A, 0x04D9, 0x25A7, 0x3554, 0x248A, 0x320F, 0x3151)
# Geräte bekannter Marken mit fremder Kennung. Hinter diesen Kennungen stecken auch Webcams und anderes.
PRODUCTS = {(0x1BCF, 0x08A0): "hxsj", (0x0C45, 0x8513): "sharkoon", (0x04D9, 0xA067): "sharkoon", (0x04D9, 0xA096): "sharkoon"}
BY_VID = {vid: brand for brand in BRANDS.values() for vid in brand.vids}
VIDS = (*BY_VID, *CHIPS)


def wanted(vid: int, pid: int) -> bool:
    brand = BY_VID.get(vid)
    return vid in CHIPS or (vid, pid) in PRODUCTS or brand is not None and (not brand.pids or pid in brand.pids)


def named(text: str) -> str:
    """Marke, die im Namen eines Geräts steht, oder nichts"""
    return next((b.key for b in BRANDS.values() if re.search(b.words, text, re.IGNORECASE)), "")


def of(vid: int, pid: int, name: str) -> str:
    """Kennung der Marke. „other“ heißt: Der Chip ist bekannt, die Marke nicht."""
    if (vid, pid) in PRODUCTS:
        return PRODUCTS[vid, pid]
    if vid in BY_VID and wanted(vid, pid):
        return BY_VID[vid].key
    return named(name) or "other"


def title(vendor: str) -> str:
    return BRANDS[vendor].name if vendor in BRANDS else ""


def strip(vendor: str, name: str) -> str:
    """Gerätename ohne die Marke, damit sie nicht doppelt dasteht"""
    if vendor in BRANDS:
        # Das erste Muster ist die Marke selbst, die weiteren können Modelle sein
        name = re.sub(rf"\b({BRANDS[vendor].name}|{BRANDS[vendor].words.split('|')[0]})\w*\b", "", name, flags=re.IGNORECASE)
    if vendor == "beyerdynamic":  # „Jieli Technology Dongle MMX 100 wireless“: Chip-Hersteller und Bauart
        name = re.sub(r"\b(jieli technology|dongle)\b", "", name, flags=re.IGNORECASE)
    return " ".join(name.split())
