"""Welche Eingabegeräte der Kernel kennt: Tastatur im Notebook, Trackpoint, Touchpad und Stift-Digitizer.

Gelesen wird nur ``/proc/bus/input/devices``. Welche Taste jemand drückt, steht dort nicht.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from . import brands

HOST, I8042, USB, BLUETOOTH, VIRTUAL = 0x19, 0x11, 0x03, 0x05, 0x06
EV_KEY = 1
PROP_POINTER, PROP_DIRECT, PROP_STICK = 0, 1, 5  # INPUT_PROP_…
BTN_PEN, BTN_FINGER = 0x140, 0x145
PORTABLE = {8, 9, 10, 14, 30, 31, 32}  # Bauformen nach SMBIOS: Laptop, Notebook, Tablet, Convertible …
WACOM, SONY = 0x056A, 0x054C
STICKS = re.compile(r"trackpoint|pointing ?stick|dualpoint stick|track ?stick", re.IGNORECASE)
PARTS = re.compile(r"\s+(pen|stylus|finger|eraser|pad|touch)$", re.IGNORECASE)

# Sondertasten, nach denen Leute suchen. Nummern aus input-event-codes.h
SPECIAL = {
    113: "Ton aus", 114: "Leiser", 115: "Lauter", 248: "Mikrofon aus", 224: "Bildschirm dunkler", 225: "Bildschirm heller",
    227: "Bildschirm wechseln", 228: "Tastaturlicht umschalten", 229: "Tastaturlicht dunkler", 230: "Tastaturlicht heller",
    530: "Touchpad an und aus", 247: "Flugmodus", 238: "WLAN", 237: "Bluetooth", 212: "Kamera", 142: "Bereitschaft",
    465: "FnLock", 364: "Favoriten", 634: "Mitteilungen", 633: "Blickschutz",
}


@dataclass
class Input:
    name: str
    bus: int
    vid: int
    pid: int
    sysfs: str = ""
    events: tuple[str, ...] = ()  # event7, …
    props: int = 0
    keys: int = field(default=0, repr=False)
    axes: int = field(default=0, repr=False)  # Bits der Achsen (ABS), Wege (REL) und Kräfte (FF)
    ways: int = field(default=0, repr=False)
    forces: int = field(default=0, repr=False)
    uniq: str = ""

    @property
    def virtual(self) -> bool:
        """Von einem Programm erfunden, etwa von spacenavd oder Steam. Echte Bluetooth-Geräte liegen unter ``virtual/misc/uhid``."""
        return self.bus == VIRTUAL or self.sysfs.startswith("/devices/virtual/input/")

    @property
    def stick(self) -> bool:
        return bool(self.props >> PROP_STICK & 1) or bool(STICKS.search(self.name))

    @property
    def pen(self) -> bool:
        return bool(self.keys >> BTN_PEN & 1)

    @property
    def touchpad(self) -> bool:
        return bool(self.keys >> BTN_FINGER & 1 and self.props >> PROP_POINTER & 1) and not self.pen and not self.direct

    @property
    def direct(self) -> bool:
        """Man zeigt direkt auf den Bildschirm"""
        return bool(self.props >> PROP_DIRECT & 1)

    @property
    def inside(self) -> bool:
        return self.bus not in (USB, BLUETOOTH)

    @property
    def link(self) -> str:
        return {USB: "cable", BLUETOOTH: "bluetooth"}.get(self.bus, "builtin")

    @property
    def device(self) -> str:
        """Ordner des Geräts, dem dieser Eingang gehört: …/serio2/input/input5 wird zu …/serio2"""
        return self.sysfs.partition("/input/input")[0]


def _number(words: str) -> int:
    """Bitfeld des Kernels: Wörter zu 64 Bit, das höchste zuerst"""
    value = 0
    for word in words.split():
        value = value << 64 | int(word, 16)
    return value


def parse(text: str) -> list[Input]:
    found = []
    for block in text.split("\n\n"):
        lines = dict(re.findall(r"^[A-Z]: (Bus|Name|Sysfs|Uniq|Handlers|PROP|KEY|ABS|REL|FF)=(.*)$", block, re.MULTILINE))
        head = re.match(r"(\w+) Vendor=(\w+) Product=(\w+)", lines.get("Bus", ""))
        if not head:
            continue
        found.append(Input(
            lines.get("Name", "").strip('"'), *(int(part, 16) for part in head.groups()), sysfs=lines.get("Sysfs", ""),
            events=tuple(re.findall(r"\bevent\d+", lines.get("Handlers", ""))), props=_number(lines.get("PROP", "")),
            keys=_number(lines.get("KEY", "")), axes=_number(lines.get("ABS", "")), ways=_number(lines.get("REL", "")),
            forces=_number(lines.get("FF", "")), uniq=lines.get("Uniq", "").strip()))
    return found


def read(root: Path = Path("/")) -> list[Input]:
    """Alle echten Eingabegeräte. Was Programme nur nachbilden, zählt nicht."""
    try:
        return [device for device in parse((root / "proc/bus/input/devices").read_text(errors="replace")) if not device.virtual]
    except OSError:
        return []


def _line(path: Path) -> str:
    try:
        return path.read_text(errors="replace").strip()
    except OSError:
        return ""


def portable(root: Path = Path("/")) -> bool:
    kind = _line(root / "sys/class/dmi/id/chassis_type")
    return kind.isdigit() and int(kind) in PORTABLE


def model(root: Path = Path("/")) -> str:
    """Name des Notebooks, wie er auf dem Deckel steht. Lenovo schreibt ihn in das Feld für die Version."""
    dmi = root / "sys/class/dmi/id"
    vendor, name, version = (_line(dmi / part) for part in ("sys_vendor", "product_name", "product_version"))
    if vendor.upper() == "LENOVO" and re.search(r"[A-Za-z]{4}", version):
        return f"Lenovo {version}"
    return name if name.lower().startswith(vendor.split(" ")[0].lower()) else f"{vendor} {name}".strip()


def special(devices: list[Input]) -> list[str]:
    """Sondertasten, die der Treiber des Notebooks meldet"""
    keys = 0
    for device in devices:
        if device.bus == HOST:
            keys |= device.keys
    return [name for code, name in SPECIAL.items() if keys >> code & 1]


def ours(device: Input) -> bool:
    """Touchpads bekannter Marken führt die App schon als eigenes Gerät, und ein Gamepad ist kein Touchpad."""
    return device.inside or device.vid != SONY and brands.of(device.vid, device.pid, device.name) == "other"


def tablet_name(device: Input) -> str:
    name = PARTS.sub("", device.name.strip())
    if device.vid == WACOM and "wacom" not in name.lower():
        name = f"Wacom {name}"
    return " ".join(dict.fromkeys(name.split()))  # „Wacom Wacom Intuos“
