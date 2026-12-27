"""Gamepads, Joysticks, Schubregler, Lenkräder, Pedale und 3D-Mäuse.

Der Kernel erkennt sie und spricht ihr Protokoll. Von dort kommen Achsen, Tasten, Akkustand, Licht und Lenkrad-Einstellungen. Nur zwei
Akkustände fehlen ihm: der von BlueZ und der in den Meldungen von 8BitDo. Einem Gerät selbst schickt dieses Modul nie einen Befehl.
Namen, Arten und Bilder kommen aus ``data/controllers.json`` (gebaut von ``tools/controller_liste.py``), alles andere aus dem Gerät.
"""

from __future__ import annotations

import json
import logging
import os
import queue
import re
import select
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from functools import cache, partial
from pathlib import Path

from . import brands, evdev, inputs, power
from .controls import Control
from .inputs import BLUETOOTH, USB, Input
from .workers import PanelError

log = logging.getLogger(__name__)
WATCHED, IDLE = 5, 300  # Sekunden zwischen zwei Blicken bei offenem und geschlossenem Fenster. Den Rest meldet der Kernel
SYSTEM_WATCHED = 30  # so oft höchstens BlueZ und die Meldungen von 8BitDo
KINDS = {"gamepad": "Gamepad", "arcade": "Arcade-Stick", "joystick": "Joystick", "throttle": "Schubregler", "wheel": "Lenkrad",
         "pedals": "Pedale", "yoke": "Steuerhorn", "handbrake": "Handbremse", "spacemouse": "3D-Maus"}
WORDS = (("wheel|lenkrad|racing|wheelbase", "wheel"), ("pedal|rudder|ruder", "pedals"), ("throttle|schub|quadrant", "throttle"), (r"\byoke", "yoke"),
         ("hand ?bra?ke|handbremse", "handbrake"), ("arcade|fight ?stick|fighting stick|hit ?box|leverless", "arcade"),
         ("gamepad|game ?pad|controller|joypad|dualshock|dualsense|x-?box|retro", "gamepad"), ("stick|hotas|flight", "joystick"))
NOT_SPACEMICE = {0xC641, 0xC650, 0xC651, 0xC654, 0xC655, 0xC656, 0xC657, 0xC658, 0xC664, 0xC665, 0xC668, 0xC62C}  # CadMouse und Tastaturen

X, Y, Z, RX, RY, RZ, THROTTLE, RUDDER, WHEEL, GAS, BRAKE = range(11)
HAT0X, HAT0Y, HAT3Y = 0x10, 0x11, 0x17
BTN_MISC, BTN_MOUSE, BTN_JOYSTICK, BTN_GAMEPAD, BTN_DIGI, BTN_TOUCH = 0x100, 0x110, 0x120, 0x130, 0x140, 0x14A
BTN_WHEEL, BTN_DPAD, BTN_HAPPY, BTN_HAPPY_END = 0x150, 0x220, 0x2C0, 0x2E7
PROP_ACCELEROMETER = 6
KEYBOARD = sum(1 << key for key in (29, 58, 69, 110, 113, 140, 172, 155))  # die Tasten, an denen auch udev Tastaturen erkennt
FORCES = {0x50: "Vibration", 0x51: "Schwingung", 0x52: "Zug", 0x53: "Feder", 0x54: "Reibung", 0x55: "Dämpfung", 0x56: "Trägheit", 0x57: "Rampe",
          0x60: "Gesamtstärke", 0x61: "Rückstellung"}
AXES = ("X", "Y", "Z", "RX", "RY", "RZ", "Schub", "Ruder", "Lenkung", "Gas", "Bremse")
SPACE = ("Seitlich", "Vor und zurück", "Hoch und runter", "Nicken", "Rollen", "Drehen")
LEVELS = {"Critical": (5, "Fast leer"), "Low": (20, "Niedrig"), "Normal": (55, "Mittel"), "High": (80, "Hoch"), "Full": (100, "Voll")}
XBOX_ADAPTERS = {"02e6", "02fe", "02f9", "091e"}  # Funkadapter von Microsoft, die im Namen nur „XBOX ACC“ stehen haben
EIGHTBITDO = {0x6011, 0x6012, 0x202F, 0x2067}  # diese nennen den Stand in jeder Meldung, siehe SDL_hidapi_8bitdo.c

_PLAYSTATION = {0x130: "Kreuz", 0x131: "Kreis", 0x133: "Dreieck", 0x134: "Quadrat", 0x136: "L1", 0x137: "R1", 0x138: "L2", 0x139: "R2",
                0x13A: "Create", 0x13B: "Options", 0x13C: "PS", 0x13D: "L3", 0x13E: "R3"}
_XBOX = {0x130: "A", 0x131: "B", 0x133: "X", 0x134: "Y", 0x136: "LB", 0x137: "RB", 0x138: "LT", 0x139: "RT", 0x13A: "Ansicht", 0x13B: "Menü",
         0x13C: "Xbox", 0x13D: "LS", 0x13E: "RS", 0xA7: "Teilen", 0x2C0: "Links", 0x2C1: "Rechts", 0x2C2: "Hoch", 0x2C3: "Runter",
         0x2C4: "P1", 0x2C5: "P2", 0x2C6: "P3", 0x2C7: "P4"}
_NINTENDO = {0x130: "B", 0x131: "A", 0x133: "X", 0x134: "Y", 0x135: "Aufnahme", 0x136: "L", 0x137: "R", 0x138: "ZL", 0x139: "ZR", 0x13A: "Minus",
             0x13B: "Plus", 0x13C: "Home", 0x13D: "LS", 0x13E: "RS"}
_STADIA = {0x130: "A", 0x131: "B", 0x133: "X", 0x134: "Y", 0x136: "L1", 0x137: "R1", 0x13A: "Optionen", 0x13B: "Menü", 0x13C: "Stadia",
           0x13D: "L3", 0x13E: "R3", 0x2C0: "Assistant", 0x2C1: "Aufnahme", 0x2C2: "R2", 0x2C3: "L2"}
_CROSS = {0x220: "Hoch", 0x221: "Runter", 0x222: "Links", 0x223: "Rechts"}
_PLAYERS = {5: ("00100", "01010", "10101", "11011", "11111"), 4: ("1000", "1100", "1110", "1111", "1001", "1010", "1011", "0110")}

# Dateien der Lenkrad-Treiber hid-logitech, new-lg4ff, hid-tmff2 und hid-fanatecff: Text, Hinweis, größter Wert der Datei
_PERCENT = {
    "gain": ("Kraft insgesamt", "Wie stark alle Kräfte des Spiels wirken.", 65535),
    "autocenter": ("Rückstellung", "Zieht das Lenkrad zur Mitte, auch ohne Spiel. Viele Spiele stellen das selbst ein.", 65535),
    "spring_level": ("Federn", "", 100), "damper_level": ("Dämpfung", "", 100), "friction_level": ("Reibung", "", 100),
}


@cache
def catalog() -> tuple[dict[str, list[str]], frozenset[str]]:
    data = json.loads((Path(__file__).resolve().parent.parent / "data/controllers.json").read_text())
    return data["models"], frozenset(data["ignored"])


def _text(path: Path) -> str:
    try:
        return path.read_text(errors="replace").strip()
    except OSError:
        return ""


def _number(path: Path) -> int | None:
    text = _text(path)
    return int(text) if re.fullmatch(r"-?\d+", text) else None


def _write(path: Path, text: str) -> None:
    try:
        path.write_text(text)
    except OSError as error:
        raise PanelError(f"Der Treiber hat abgelehnt: {error.strerror}") from error


def _codes(bits: int, first: int = 0, last: int = 1 << 20) -> list[int]:
    return [code for code in range(first, min(last + 1, bits.bit_length())) if bits >> code & 1]


def _usb(device: Input) -> str:
    return f"{device.vid:04x}:{device.pid:04x}"


def spacemouse(device: Input) -> bool:
    kind = catalog()[0].get(_usb(device), ("", "", ""))[1]
    if kind != "spacemouse" and not (device.vid == 0x256F and device.pid not in NOT_SPACEMICE):
        return False
    return (device.axes | device.ways) & 0b111111 == 0b111111


def controller(device: Input) -> bool:
    """Ob das ein Spielgerät ist. Die Regeln entsprechen denen von udev (``udev-builtin-input_id``), damit auch das Zugriffsrecht passt."""
    if device.virtual or device.bus not in (USB, BLUETOOTH) or not device.events or _usb(device) in catalog()[1]:
        return False
    if spacemouse(device):
        return True
    if device.vid == 0x256F:  # CadMouse und Tastaturen desselben Herstellers
        return False
    keys, axes = device.keys, device.axes
    if device.props >> PROP_ACCELEROMETER & 1 or device.pen or device.touchpad or device.direct or keys >> BTN_TOUCH & 1:
        return False
    if (keys & KEYBOARD).bit_count() >= 4 or keys >> BTN_MOUSE & 1 or not axes & 0xFFFF_FFFF or "System Control" in device.name:
        return False
    buttons = len(_codes(keys, BTN_JOYSTICK, BTN_DIGI - 1)) + len(_codes(keys, BTN_HAPPY, BTN_HAPPY_END)) + len(_codes(keys, BTN_DPAD, BTN_DPAD + 3))
    special = len(_codes(axes, RX, HAT3Y))
    if _usb(device) in catalog()[0]:  # Pedale etwa haben keine einzige Taste
        return buttons + special > 0 or bool(axes & 0b111)
    return buttons + special >= 2


def kind_of(device: Input) -> tuple[str, str, str]:
    """Name, Art und Bild. Unbekannte Modelle erkennt der Name, sonst Achsen und Tasten."""
    name, kind, form = catalog()[0].get(_usb(device), ("", "", ""))
    if kind:
        return name or _tidy(device), kind, form
    if spacemouse(device):
        return _tidy(device), "spacemouse", "spacemouse"
    lowered = device.name.lower()
    kind = next((kind for words, kind in WORDS if re.search(words, lowered)), "")
    if not kind:
        flight = device.axes >> THROTTLE & 0b11
        kind = ("wheel" if device.axes >> WHEEL & 1 or device.keys >> BTN_WHEEL & 0b11 else "gamepad" if device.keys >> BTN_GAMEPAD & 1 and not flight
                else "joystick" if device.keys >> BTN_JOYSTICK & 1 or flight else "pedals" if not device.keys else "gamepad")
    if kind == "gamepad":
        return _tidy(device), kind, "xbox" if re.search("x-?box", lowered) else "gamepad"
    return _tidy(device), kind, "hotas" if kind == "joystick" and "hotas" in lowered else kind


def _tidy(device: Input) -> str:
    words: list[str] = []
    for word in device.name.split():
        if word not in words:  # manche melden Hersteller und Modell doppelt
            words.append(word)
    return " ".join(words) or f"Spielgerät {_usb(device)}"


@dataclass
class Pad:
    """Ein Spielgerät mit allem, was sich lesen und einstellen lässt"""

    id: str
    device: Input  # der Eingang mit Achsen und Tasten
    folder: Path  # Ordner des Geräts in /sys
    name: str
    kind: str
    form: str
    link: str
    driver: str
    battery: dict | None = None
    controls: list[Control] = field(default_factory=list)
    locked: list[str] = field(default_factory=list)
    facts: list[list[str]] = field(default_factory=list)
    firmware: str = ""
    note: str = ""

    @property
    def usb(self) -> str:
        return _usb(self.device)

    @property
    def vendor(self) -> str:
        return brands.of(self.device.vid, self.device.pid, self.name)

    def pad(self) -> dict:
        """Was die Seite „Eingaben“ braucht"""
        return {"kind": self.kind, "title": KINDS[self.kind], "facts": self.facts, "axes": axes(self), "buttons": buttons(self), "shake": self.shake()}

    def shake(self) -> list[list[str]]:
        if self.device.forces >> 0x50 & 1:
            return [["strong", "Starker Motor"], ["weak", "Schwacher Motor"]]
        return [["left", "Zug nach links"], ["right", "Zug nach rechts"]] if self.device.forces >> 0x52 & 1 else []

    def state(self) -> dict:
        return {"id": self.id, "vendor": self.vendor, "kind": self.kind, "name": self.name, "access": True, "online": True, "configurable": True,
                "battery": self.battery, "firmware": self.firmware, "error": "", "usb": self.usb, "link": self.link, "art": self.form,
                "caps": {"controls": [c.public() for c in self.controls], "note": self.note, "keys": [], "locked": self.locked, "effects": [],
                         "pad": self.pad()},
                "settings": {c.key: c.read() for c in self.controls}}


# ---- Achsen und Tasten benennen ----


def axes(pad: Pad) -> list[dict]:
    """Alle Achsen mit ihrer Aufgabe. ``role``: left, right, l2, r2, hat, steer, way (Balken ab der Mitte) oder bar (Balken ab null)"""
    device = pad.device
    if pad.kind == "spacemouse":
        return [{"code": code, "label": label, "role": "way"} for code, label in enumerate(SPACE)]
    codes = _codes(device.axes, 0, 0x1F)
    roles: dict[int, tuple[str, str]] = {}
    if pad.kind in ("gamepad", "arcade"):
        roles = {X: ("left", "Linker Stick X"), Y: ("left", "Linker Stick Y")}
        right, shoulder = ((RX, RY), (Z, RZ)) if RX in codes and RY in codes else ((Z, RZ), (BRAKE, GAS))
        if pad.driver == "hid-generic" and pad.form in ("dualsense", "dualshock"):  # ohne den Treiber von Sony liegen sie anders
            right, shoulder = (Z, RZ), (RX, RY)
        roles |= {right[0]: ("right", "Rechter Stick X"), right[1]: ("right", "Rechter Stick Y"),
                  shoulder[0]: ("l2", "Linker Trigger"), shoulder[1]: ("r2", "Rechter Trigger")}
    elif pad.kind == "wheel":
        roles = {WHEEL if WHEEL in codes else X: ("steer", "Lenkung")}
        if device.vid == 0x046D and device.pid in (0xC24F, 0xC266, 0xC299, 0xC29B, 0xC29A):
            roles |= {Y: ("bar", "Kupplung"), Z: ("bar", "Gas"), RZ: ("bar", "Bremse")}
        elif device.vid == 0x046D and device.pid in (0xC262, 0xC26E):
            roles |= {Y: ("bar", "Gas"), Z: ("bar", "Bremse"), RZ: ("bar", "Kupplung")}
    elif pad.kind in ("joystick", "yoke"):
        roles = {X: ("left", "Stick X"), Y: ("left", "Stick Y"), RZ: ("way", "Drehung" if pad.kind == "joystick" else "Achse RZ")}
    found = []
    for code in codes:
        if HAT0X <= code <= HAT3Y:
            number = (code - HAT0X) // 2
            found.append({"code": code, "label": f"Steuerkreuz{f' {number + 1}' if number else ''} {'XY'[code % 2]}", "role": "hat" if number == 0 else "way"})
        else:
            role, label = roles.get(code, ("bar", f"Achse {AXES[code]}" if code < len(AXES) else f"Achse {code}"))
            found.append({"code": code, "label": label, "role": role})
    return found


def buttons(pad: Pad) -> list[list]:
    """Alle Tasten als Paare aus Nummer und Beschriftung. Beschriftet wird nur, wo der Treiber die Belegung festlegt."""
    device = pad.device
    codes = _codes(device.keys, 0xA7, 0xA7) + _codes(device.keys, BTN_MISC, BTN_HAPPY_END)
    if pad.kind == "spacemouse":
        return [[code, str(number)] for number, code in enumerate(codes, 1)]
    names: dict[int, str] = {}
    if pad.driver in ("playstation", "sony"):
        names = _PLAYSTATION | ({0x13A: "Share"} if pad.form == "dualshock" else {})
    elif pad.driver == "nintendo":
        names = _NINTENDO
    elif pad.driver in ("xpad", "xpadneo") or pad.driver.startswith("xone") or pad.driver == "microsoft" and device.pid in (0x0B12, 0x0B13, 0x0B20, 0x0B22):
        names = _XBOX
    elif pad.form == "stadia":  # vergibt die Nummern selbst, mit jedem Treiber gleich
        names = _STADIA
    names = names | _CROSS if names else names
    found = []
    for number, code in enumerate(codes, 1):
        if names and code not in names and code < BTN_HAPPY:
            continue  # BTN_C und BTN_Z gibt es dort nur auf dem Papier
        found.append([code, names.get(code, str(number))])
    return found


# ---- Akku ----


def level(word: str, charging: bool) -> dict | None:
    """Stand, den das Gerät nur in Worten nennt. ``percent`` dient dann nur zum Sortieren und Färben, gezeigt wird ``level``."""
    if word not in LEVELS:
        return None
    percent, text = LEVELS[word]
    return {"percent": percent, "level": text, "charging": charging, "full": word == "Full", "millivolt": None, "at": time.time()}


def measured(percent: int, charging: bool, full: bool = False) -> dict:
    return {"percent": max(0, min(100, percent)), "charging": charging, "full": full or percent >= 100 and not charging, "millivolt": None,
            "at": time.time()}


def kernel_battery(folder: Path) -> dict | None:
    for entry in sorted([*folder.glob("power_supply/*"), *folder.glob("*/power_supply/*")]):
        if _text(entry / "type") not in ("Battery", "") or _text(entry / "present") == "0":
            continue
        status = _text(entry / "status")
        charging = status == "Charging"
        if (percent := _number(entry / "capacity")) is not None:
            if percent == 0 and status == "Unknown":  # noch keine Meldung, etwa gleich nach dem Verbinden
                continue
            return measured(percent, charging, status == "Full")
        if found := level(_text(entry / "capacity_level"), charging):
            return found
    return None


def eightbitdo(report: bytes) -> dict | None:
    """Akkustand in einer Meldung von 8BitDo: Byte 14, oberstes Bit für das Laden"""
    if len(report) < 34 or report[0] not in (0x01, 0x03, 0x04):
        return None
    percent = report[14] & 0x7F
    return measured(percent, bool(report[14] & 0x80)) if 0 < percent <= 100 else None


def _listen(path: Path, seconds: float = 0.4) -> dict | None:
    """Hört kurz mit, was der Controller ohnehin sendet"""
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        end = time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0:
            if select.select([fd], [], [], left)[0] and (found := eightbitdo(os.read(fd, 64))):
                return found
    finally:
        os.close(fd)
    return None


def bluez_battery(objects: dict, address: str) -> dict | None:
    for interfaces in objects["data"][0].values():
        device = interfaces.get("org.bluez.Device1", {})
        if device.get("Address", {}).get("data", "").lower() == address.lower() and (battery := interfaces.get("org.bluez.Battery1")):
            return measured(battery["Percentage"]["data"], False)
    return None


class Gamepads(threading.Thread):
    """Hält den Stand der Spielgeräte aktuell und ruft ``changed`` bei Änderungen auf. Schläft, solange nichts passiert."""

    def __init__(self, config, changed, report, watched: Callable[[], bool] = lambda: False, *, root: Path = Path("/"),
                 bluez: Callable[[], dict] = power.bluez_objects):
        super().__init__(name="gamepads", daemon=True)
        self.config, self.changed, self.report, self.watched, self.root, self.bluez = config, changed, report, watched, root, bluez
        self.pads: list[Pad] = []
        self.jobs: queue.Queue = queue.Queue()
        self.stopping = False
        self._restored: set[tuple[str, str]] = set()
        self._shown: list[dict] = []
        self._asked: dict[str, tuple[float, dict | None]] = {}  # Akkustände, die nicht vom Kernel kommen
        self._unsaved = False

    @property
    def kept(self) -> dict:
        return self.config.data["pads"]

    # ---- Suche ----

    def find(self) -> list[Pad]:
        found: list[Pad] = []
        places: set[tuple] = set()
        counts: dict[str, int] = {}
        for device in inputs.read(self.root):
            if device.bus == BLUETOOTH and not device.vid and device.name.startswith("Stadia"):
                device = replace(device, vid=0x18D1, pid=0x9400)  # gleich nach dem ersten Koppeln kennt BlueZ die Kennung noch nicht
            if not controller(device):
                continue
            folder = self.root / "sys" / device.device.lstrip("/")
            usb = _usb_folder(folder) if device.bus == USB else None
            # Ein Joystick mit vielen Tasten meldet sich mehrfach. An einem Funk-Empfänger dagegen hängen mehrere Controller
            place = (usb, device.name) if usb and device.vid not in (0x057E, 0x28DE, 0x045E) else (folder,)
            if place in places:
                continue
            places.add(place)
            name, kind, form = kind_of(device)
            base = f"pad-{device.vid:04x}-{device.pid:04x}"
            address = re.sub(r"[^0-9a-f]", "", device.uniq.lower())
            slug = f"{base}-{address[-6:]}" if len(address) == 12 else base
            counts[slug] = counts.get(slug, 0) + 1
            if counts[slug] > 1:
                slug += f"-{counts[slug]}"
            driver = _driver(folder)
            told = f"{name} {device.name} {_text(usb / 'product') if usb else ''}"
            wireless = re.search(r"funk|receiver|adapter|dongle", told, re.IGNORECASE) or usb and _text(usb / "idProduct") in XBOX_ADAPTERS
            pad = Pad(slug, device, folder, name, kind, form, "bluetooth" if device.bus == BLUETOOTH else "radio" if wireless else "cable", driver)
            pad.battery = kernel_battery(folder) or self._other_battery(pad)
            self._settings(pad, usb)
            pad.facts = self._facts(pad, usb)
            found.append(pad)
        present = {pad.id for pad in found}
        self._restored = {entry for entry in self._restored if entry[0] in present}  # nach dem Wiederverbinden neu setzen
        self._asked = {key: value for key, value in self._asked.items() if key in present}
        return found

    def _other_battery(self, pad: Pad) -> dict | None:
        """Was der Kernel nicht weiß: BlueZ und die Meldungen von 8BitDo"""
        passive = pad.device.vid == 0x2DC8 and pad.device.pid in EIGHTBITDO
        if not passive and pad.link != "bluetooth":
            return None
        at, battery = self._asked.get(pad.id, (-1e9, None))
        if time.monotonic() - at < (SYSTEM_WATCHED if self.watched() else IDLE):
            return battery
        battery = None
        if passive:
            for node in sorted(pad.folder.glob("hidraw/hidraw*")):
                try:
                    battery = battery or _listen(self.root / "dev" / node.name)
                except OSError as error:
                    log.info("%s: %s", node.name, error)
        if not battery and pad.link == "bluetooth":
            battery = bluez_battery(self.bluez(), pad.device.uniq)
        self._asked[pad.id] = time.monotonic(), battery
        return battery

    def _facts(self, pad: Pad, usb: Path | None) -> list[list[str]]:
        """Alles, was der Rechner über das Gerät weiß, als Paare aus Text und Wert. Was fehlt, fehlt auch hier."""
        device, folder = pad.device, pad.folder
        firmware, hardware = _text(folder / "firmware_version"), _text(folder / "hardware_version")
        release = _text(usb / "bcdDevice") if usb else ""
        pad.firmware = firmware
        release = f"{int(release[:2])}.{release[2:]}" if re.fullmatch(r"\d{4}", release) else ""
        serial = _text(usb / "serial") if usb else ""
        interval = next((_text(end / "interval") for end in sorted(folder.parent.glob("ep_8*")) + sorted(folder.glob("ep_8*"))), "")
        source = {True: "", False: "meldet dieses Gerät dem Rechner nicht"}[pad.battery is not None]
        if pad.battery and "level" in pad.battery:
            source = "meldet das Gerät nur in Stufen, nicht in Prozent"
        elif pad.battery and pad.driver in ("playstation", "sony"):
            source = "misst der Controller in Schritten von 10 %"
        elif not pad.battery and pad.form == "stadia" and pad.link == "cable":
            source = "nur über Bluetooth zu lesen"
        forces = [text for code, text in FORCES.items() if device.forces >> code & 1]
        modes = [line for line in _text(folder / "alternate_modes").splitlines() if line.rstrip().endswith("*")]
        rows = [
            ("Art", KINDS[pad.kind]), ("Hersteller", _text(usb / "manufacturer") if usb else ""), ("Meldet sich als", device.name),
            ("USB-Kennung" if usb else "Kennung", pad.usb), ("Treiber", pad.driver), ("Firmware", pad.firmware), ("Hardware", hardware), ("Version laut USB", release),
            ("Seriennummer", serial), ("Bluetooth-Adresse", device.uniq if pad.link == "bluetooth" else ""),
            ("Akku", source), ("Abfrage laut USB", _hertz(interval)), ("Strombedarf laut USB", _text(usb / "bMaxPower").replace("mA", " mA") if usb and pad.link == "cable" else ""),
            ("Achsen", str(len(_codes(device.axes, 0, 0x1F)) or 6)), ("Tasten", str(len(buttons(pad)))), ("Kraft-Effekte", ", ".join(forces)),
            ("Modus", re.sub(r"\s*\*$", "", modes[0]) if modes else ""), ("Eingang", " ".join(f"/dev/input/{event}" for event in device.events)),
        ]
        return [[label, value] for label, value in rows if value]

    # ---- Einstellungen ----

    def _settings(self, pad: Pad, usb: Path | None) -> None:
        lights = {path.name: path for path in [*pad.folder.glob("leds/*"), *pad.folder.glob("*/leds/*")]}
        if usb and pad.driver == "xpad":
            lights |= {path.name: path for path in usb.glob("leds/xpad*")}
        self._color(pad, lights)
        self._players(pad, lights)
        for name, path in lights.items():
            full = _number(path / "max_brightness") or 0
            if name.endswith((":white:status", ":blue:player-5")):
                self._add(pad, [path / "brightness"], Control(
                    "pad_logo", "range", "Beleuchtung", "Taste in der Mitte", partial(_number, path / "brightness"),
                    lambda value, path=path: _write(path / "brightness", str(value)), max=full, names={"0": "aus"}))
        pads = [path for name, path in lights.items() if re.fullmatch(r"xpad\d+", name)]
        if len(pads) == 1:  # am Funk-Empfänger mit vier Leuchten ist nicht zu sehen, welche zu welchem Controller gehört
            path = pads[0] / "brightness"
            self._add(pad, [path], Control(
                "pad_ring", "choice", "Beleuchtung", "Leuchtring", lambda: _ring(_number(path) or 0), lambda value: _write(path, str(value)),
                options=[[0, "Aus"], [6, "Spieler 1"], [7, "Spieler 2"], [8, "Spieler 3"], [9, "Spieler 4"], [10, "Kreisen"], [1, "Alle blinken"]]))
        if pad.kind == "wheel":
            self._wheel(pad)

    def _add(self, pad: Pad, files: list[Path], control: Control) -> None:
        """Nimmt einen Regler auf, stellt den gemerkten Wert wieder her und merkt sich neue. Ohne Schreibrecht erscheint nur der Name."""
        if not all(os.access(path, os.W_OK) for path in files):
            pad.locked.append(control.label)
            return
        write = control.write
        saved = self.kept.get(pad.id, {})
        if (pad.id, control.key) not in self._restored:
            self._restored.add((pad.id, control.key))
            if control.key in saved:
                try:
                    write(control.clean(saved[control.key]))
                except (PanelError, ValueError, TypeError) as error:
                    log.info("%s: %s", control.label, error)

        def keep(value) -> None:
            write(value)
            self.kept.setdefault(pad.id, {})[control.key] = value
            self._unsaved = True

        control.write = keep
        value = control.read()  # ein Stand für diese Runde, damit Anzeige und Auswahl zusammenpassen
        control.read = lambda: value
        pad.controls.append(control)

    def _color(self, pad: Pad, lights: dict[str, Path]) -> None:
        if path := next((path for name, path in lights.items() if name.endswith(":rgb:indicator")), None):
            order, full = _text(path / "multi_index").split(), _number(path / "max_brightness") or 255
            if sorted(order) != ["blue", "green", "red"]:
                return

            def read() -> str:
                parts = dict(zip(order, (int(part) for part in _text(path / "multi_intensity").split()), strict=False))
                return "#" + "".join(f"{min(255, parts.get(name, 0)):02x}" for name in ("red", "green", "blue"))

            def write(value: str) -> None:
                parts = {name: int(value[at : at + 2], 16) for name, at in (("red", 1), ("green", 3), ("blue", 5))}
                _write(path / "multi_intensity", " ".join(str(parts[name]) for name in order))

            self._add(pad, [path / "multi_intensity"], Control("pad_color", "color", "Beleuchtung", "Lichtleiste", read, write))
            self._add(pad, [path / "brightness"], Control(
                "pad_light", "range", "Beleuchtung", "Helligkeit", lambda: round((_number(path / "brightness") or 0) * 100 / full),
                lambda value: _write(path / "brightness", str(round(value * full / 100))), unit="%", names={"0": "aus"}))
            return
        parts = {color: path / "brightness" for color in ("red", "green", "blue") for name, path in lights.items() if name.endswith(f":{color}")}
        if len(parts) == 3:

            def show() -> str:
                return "#" + "".join(f"{min(255, _number(path) or 0):02x}" for path in parts.values())

            def paint(value: str) -> None:
                for path, at in zip(parts.values(), (1, 3, 5), strict=True):
                    _write(path, str(int(value[at : at + 2], 16)))

            self._add(pad, list(parts.values()), Control("pad_color", "color", "Beleuchtung", "Lichtleiste", show, paint))

    def _players(self, pad: Pad, lights: dict[str, Path]) -> None:
        found = sorted((name[-1], path / "brightness") for name, path in lights.items() if re.search(r":(white|green):player-\d$", name))
        patterns = _PLAYERS.get(len(found))
        if not patterns:
            return
        files = [path for _, path in found]
        choices = ["0" * len(files), *patterns]

        def read() -> int:
            now = "".join("1" if _number(path) else "0" for path in files)
            return choices.index(now) if now in choices else -1

        def write(value: int) -> None:
            for path, bit in zip(files, choices[value], strict=True):
                _write(path, bit)

        self._add(pad, files, Control("pad_player", "choice", "Beleuchtung", "Spielerleuchten", read, write,
                                      options=[[0, "Aus"], *([number, f"Spieler {number}"] for number in range(1, len(choices)))]))

    def _wheel(self, pad: Pad) -> None:
        folder = pad.folder
        if (now := _number(folder / "range")) is not None:
            most = max(now, {0x046D: 900}.get(pad.device.vid, 1080))
            self._add(pad, [folder / "range"], Control(
                "pad_range", "range", "Lenkrad", "Lenkwinkel", lambda: _number(folder / "range") or 0, lambda value: _write(folder / "range", str(value)),
                "Von Anschlag zu Anschlag. Rennwagen brauchen wenig, Lastwagen viel.", min=40, max=most, step=10, unit="°"))
        for name, (label, hint, full) in _PERCENT.items():
            path = folder / name
            if _number(path) is not None:
                self._add(pad, [path], Control(
                    f"pad_{name}", "range", "Lenkrad", label, lambda path=path, full=full: round((_number(path) or 0) * 100 / full),
                    lambda value, path=path, full=full: _write(path, str(round(value * full / 100))), hint, unit="%", names={"0": "aus"}))
        path = folder / "combine_pedals"
        if _number(path) is not None:
            self._add(pad, [path], Control(
                "pad_combine", "choice", "Lenkrad", "Pedale zusammenlegen", lambda: _number(path) or 0, lambda value: _write(path, str(value)),
                "Für alte Spiele, die Gas und Bremse auf einer Achse erwarten.", options=[[0, "Getrennt"], [1, "Gas und Bremse"], [2, "Gas und Kupplung"]]))

    # ---- Live-Anzeige und Vibration ----

    def open(self, device_id: str):
        """Öffnet den Eingang zum Mitlesen. Löst OSError aus, wenn das Recht fehlt."""
        pad = next((pad for pad in self.pads if pad.id == device_id), None)
        if pad is None:
            raise OSError("Das Gerät ist nicht verbunden.")
        if pad.kind == "spacemouse" and (self.root / evdev.SPACENAV).exists():
            return evdev.Spacenav(self.root / evdev.SPACENAV)
        return evdev.Node(str(self.root / "dev/input" / pad.device.events[0]), _codes(pad.device.axes, 0, 0x1F), _codes(pad.device.ways, 0, 5))

    def _shake(self, pad: Pad, way: str) -> None:
        try:
            evdev.shake(str(self.root / "dev/input" / pad.device.events[0]), strong=70 * (way == "strong"), weak=70 * (way == "weak"),
                        push={"left": 25, "right": -25}.get(way, 0), milliseconds=250 if way in ("left", "right") else 500)
        except OSError as error:
            raise PanelError(f"Der Test ging nicht: {error.strerror}") from error

    # ---- Thread ----

    def refresh(self) -> None:
        self.pads = self.find()
        if (shown := [_still(pad.state()) for pad in self.pads]) != self._shown:
            self._shown = shown
            self.changed()

    def run(self) -> None:
        while not self.stopping:
            try:
                self.refresh()
            except Exception:
                log.exception("Spielgeräte")
            self._work(WATCHED if self.watched() and self.pads else IDLE)

    def _work(self, seconds: float) -> None:
        """Wartet auf Aufträge. Von mehreren Werten für denselben Regler zählt nur der letzte."""
        due = time.monotonic() + seconds
        jobs = []
        while not self.stopping and (left := due - time.monotonic()) > 0:
            try:
                job = self.jobs.get(timeout=left)
            except queue.Empty:
                break
            if isinstance(job, float):  # nachsehen, aber erst nach dieser Zeit
                due = min(due, time.monotonic() + job)
                continue
            jobs.append(job)
            while not self.jobs.empty():
                jobs.append(self.jobs.get_nowait())
            break
        orders = [job for job in jobs if isinstance(job, tuple)]
        for place, (device_id, name, value, live) in enumerate(orders):
            if any(later[:2] == (device_id, name) for later in orders[place + 1 :]):
                self.report(device_id, name, "")
                continue
            self.report(device_id, name, self._order(device_id, name, value, live))

    def _order(self, device_id: str, name: str, value, live: bool) -> str:
        try:
            pad = next(pad for pad in self.pads if pad.id == device_id)
            if name == "pad_shake":
                self._shake(pad, value)
                return ""
            control = next(control for control in pad.controls if control.key == name)
            control.write(control.clean(value))
            if self._unsaved and not live:
                self.config.save()
                self._unsaved = False
        except StopIteration:
            return "Diese Einstellung gibt es gerade nicht."
        except (PanelError, ValueError) as error:
            return str(error)
        except OSError as error:
            return f"Einstellungen nicht gespeichert: {error.strerror}"
        return ""

    def look(self, delay: float = 0) -> None:
        self.jobs.put(float(delay))

    def submit(self, device_id: str, name: str, value, live: bool = False) -> None:
        self.jobs.put((device_id, name, value, live))

    def stop(self) -> None:
        self.stopping = True
        self.jobs.put(0.0)
        if self.is_alive():
            self.join(timeout=2)


def _still(state: dict) -> dict:
    return {**state, "battery": state["battery"] and {**state["battery"], "at": 0}}


def _ring(value: int) -> int:
    return value + 4 if 2 <= value <= 5 else value  # der Treiber meldet nach dem Einstecken „blinken, dann Feld 1 bis 4“


def _hertz(interval: str) -> str:
    match = re.fullmatch(r"(\d+)(ms|us)", interval)
    return f"bis {round((1000 if match[2] == 'ms' else 1_000_000) / int(match[1]))} Hz" if match and int(match[1]) else ""


def _usb_folder(folder: Path) -> Path | None:
    return next((parent for parent in (folder, *folder.parents) if (parent / "bMaxPower").exists()), None)


def _driver(folder: Path) -> str:
    for place in (folder, folder.parent):
        if (link := place / "driver").is_symlink():
            name = os.path.basename(os.readlink(link))
            if name != "usbhid":
                return name
    return ""


def merge(devices: dict[str, dict], pads: list[Pad]) -> dict[str, str]:
    """Hängt die Spielgeräte an die Liste an. Liefert zu jeder Kennung in der Liste die des Spielgeräts.

    Hat ein Gerät schon eigene Einstellungen, etwa ein Lenkrad mit HID++, kommen die Angaben dort dazu. Einträge, die es nur anzeigen,
    weichen.
    """
    owners: dict[str, str] = {}
    for pad in pads:
        same = [state for state in devices.values() if state["vendor"] == pad.vendor and state["usb"] and pad.usb.endswith(state["usb"])
                and state["id"] not in owners]
        main = next((state for state in same if state["configurable"]), None)
        for state in same:
            if state is not main:
                del devices[state["id"]]
        own = pad.state()
        if not main:
            devices[pad.id] = own
            owners[pad.id] = pad.id
            continue
        caps = main["caps"]
        main.update(kind=pad.kind, art=pad.form, battery=main["battery"] or pad.battery, settings=main["settings"] | own["settings"], caps={
            **caps, "pad": own["caps"]["pad"], "controls": [*caps.get("controls", []), *own["caps"]["controls"]],
            "locked": [*caps.get("locked", []), *pad.locked]})
        owners[main["id"]] = pad.id
    return owners
