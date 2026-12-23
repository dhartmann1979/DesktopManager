"""Einstellungen beliebiger Logitech-Geräte.

Jedes HID++-2.0-Gerät nennt die Funktionen, die es beherrscht. Zu jeder bekannten Funktion entstehen hier ein oder
mehrere Regler; die Oberfläche zeichnet sie, ohne das Modell zu kennen. Eine Modell-Liste braucht es deshalb nicht.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import pairwise

from . import hidpp
from .hidpp import HidppDevice, HidppError
from .tasks import task_name

log = logging.getLogger(__name__)


def hertz(hz: float) -> str:
    return f"{hz / 1000:g} kHz".replace(".", ",") if hz >= 1000 else f"{hz:g} Hz"


@dataclass
class Control:
    """Ein Schalter, Schieberegler oder eine Auswahl. ``group`` ist die Karte, in der er erscheint."""

    key: str
    type: str  # switch, range, choice, color, curve (Liste von Werten, ``options`` nennt je Band Frequenz und Text)
    group: str
    label: str
    read: Callable[[], object] = field(repr=False)
    write: Callable[[object], None] = field(repr=False)
    hint: str = ""
    min: int = 0
    max: int = 100
    step: float = 1
    unit: str = ""
    log: bool = False
    options: list = field(default_factory=list)  # [[Wert, Text], …]
    direct: bool = False  # wirkt nur, wenn DesktopManager statt des Gerätespeichers steuert
    names: dict = field(default_factory=dict)  # besondere Werte eines Schiebereglers: {"0": "nie"}

    def public(self) -> dict:
        return {name: getattr(self, name) for name in (
            "key", "type", "group", "label", "hint", "min", "max", "step", "unit", "log", "options", "direct", "names")}

    def clean(self, value) -> object:
        """Prüft einen Wert aus der Oberfläche oder aus der Einstellungsdatei."""
        if self.type == "switch":
            return bool(value)
        if self.type == "color":
            if value not in [option[0] for option in self.options] and not re.fullmatch(r"#[0-9a-fA-F]{6}", str(value)):
                raise ValueError(f"{self.label}: Das ist keine Farbe.")
            return value
        if self.type == "curve":
            if not isinstance(value, list) or len(value) != len(self.options):
                raise ValueError(f"{self.label}: Es müssen {len(self.options)} Werte sein.")
            steps = [round((max(self.min, min(self.max, float(v))) - self.min) / self.step) * self.step + self.min for v in value]
            return [int(v) if v == int(v) else v for v in steps]
        value = int(value)
        if self.type == "choice":
            if value not in [option[0] for option in self.options]:
                raise ValueError(f"{self.label}: Dieser Wert ist nicht möglich.")
            return value
        return max(self.min, min(self.max, value))


GROUPS = ("Zeiger", "Mausrad", "Tasten", "Tastatur", "Beleuchtung", "Display", "Ton", "Equalizer", "Mikrofon", "Energie")


def build(device: HidppDevice, *, skip: tuple[int, ...] = ()) -> list[Control]:
    """Alle Regler des Geräts. Was es auf Nachfrage doch nicht kann, fehlt einfach."""
    controls: list[Control] = []
    for feature, builder in BUILDERS.items():
        if feature not in device.features or feature in skip:
            continue
        try:
            for control in builder(device):
                control.read()  # Manche Fassungen nennen eine Funktion, beantworten sie aber nicht
                controls.append(control)
        except (HidppError, IndexError) as error:
            log.info("Funktion %04X nicht nutzbar: %s", feature, error)
    return sorted(controls, key=lambda control: GROUPS.index(control.group))


# ---- Geräte mit HID++ 1.0 ----

# Bei alten Geräten steht nirgends, welche Register sie haben. Deshalb zählt hier das Modell.
OLD_SCROLL = {0x100B, 0x100F, 0x1013, 0x1014, 0x1017, 0x1023, 0x101A, 0x101B, 0x101D, 0x102A, 0xC06B, 0xC048, 0xC066}
OLD_SIDE = OLD_SCROLL | {0x101F, 0x1025}
OLD_DPI = {0x101A, 0xC048, 0xC066}
OLD_FN = {0x0060, 0x2008, 0x2010, 0x2011, 0xC318, 0xC714}


def build_old(device: HidppDevice, pid: int) -> list[Control]:
    def flag(address: int, place: int, bit: int) -> dict:
        def write(on) -> None:
            data = bytearray(device.register(address)[:3])
            data[place] = data[place] | bit if on else data[place] & ~bit
            device.set_register(address, bytes(data))

        return {"read": lambda: bool(device.register(address)[place] & bit), "write": write}

    wanted = []
    if pid in OLD_DPI:
        options = [[n * 100, f"{n * 100} DPI"] for n in range(1, 16)]
        wanted.append(Control("dpi", "choice", "Zeiger", "DPI", lambda: (device.register(0x63)[0] & 0x0F) * 100,
                              lambda v: device.set_register(0x63, bytes([0x80 + v // 100])), options=options))
    if pid in OLD_SCROLL:
        wanted.append(Control("wheel_hires", "switch", "Mausrad", "Feines Scrollen", **flag(0x01, 0, 0x40)))
    if pid in OLD_SIDE:
        wanted.append(Control("side_scroll", "switch", "Mausrad", "Seitlich scrollen mit dem Rad", **flag(0x01, 0, 0x02)))
    if pid in OLD_FN:
        wanted.append(Control("fn_swap", "switch", "Tastatur", FN_LABEL, hint=FN_HINT, **flag(0x09, 1, 0x01)))
    controls = []
    for control in wanted:
        try:
            control.read()
        except (HidppError, IndexError):
            continue
        controls.append(control)
    return controls


# ---- Zeiger ----

def _dpi_values(device: HidppDevice, feature: int, function: int, direction: int, skip: int) -> list[int]:
    """Liste der möglichen DPI-Werte. Ein Eintrag mit 0b111 vorn ist die Schrittweite zum nächsten Wert."""
    data = b""
    for part in range(40):
        data += device.call(feature, function, bytes([0, direction, part]))[skip:]  # ein Wert kann zerschnitten sein
        if any(data[i : i + 2] == b"\0\0" for i in range(0, len(data), 2)):
            break
    values: list[int] = []
    step = 0
    for i in range(0, len(data), 2):
        value = int.from_bytes(data[i : i + 2], "big")
        if value == 0:
            break
        if value >> 13 == 0b111:
            step = value & 0x1FFF
        elif step and values:
            values += range(values[-1] + step, value + 1, step)
            step = 0
        else:
            values.append(value)
    if not values:
        raise HidppError(9)
    return values


def _dpi_control(values: list[int], key: str, label: str, read, write, hint: str = "") -> Control:
    def nearest(value) -> None:
        write(min(values, key=lambda v: abs(v - value)))

    common = {"key": key, "group": "Zeiger", "label": label, "read": read, "write": nearest, "hint": hint, "direct": True}
    if len(values) <= 8:
        return Control(type="choice", options=[[v, f"{v} DPI"] for v in values], **common)
    steps = min(b - a for a, b in pairwise(values))
    return Control(type="range", min=values[0], max=values[-1], step=max(1, steps), unit="DPI", log=True, **common)


def _dpi(device: HidppDevice) -> list[Control]:
    feature = hidpp.DPI

    def read() -> int:
        data = device.call(feature, 2, b"\0")
        return int.from_bytes(data[1:3], "big") or int.from_bytes(data[3:5], "big")

    def write(value: int) -> None:
        device.call(feature, 3, b"\0" + value.to_bytes(2, "big"))

    return [_dpi_control(_dpi_values(device, feature, 1, 0, 1), "dpi", "DPI", read, write)]


def _dpi_extended(device: HidppDevice) -> list[Control]:
    feature = hidpp.DPI_EXTENDED
    flags = device.call(feature, 1, b"\0")[2]
    vertical, lift = bool(flags & 1), bool(flags & 2)

    def state() -> list[int]:
        data = device.call(feature, 5, b"\0")
        x, x0, y, y0 = (int.from_bytes(data[i : i + 2], "big") for i in (1, 3, 5, 7))
        return [x or x0, y or y0, data[9]]

    def write(x: int | None = None, y: int | None = None, lod: int | None = None) -> None:
        now = state()
        new = [old if value is None else value for old, value in zip(now, (x, y, lod), strict=True)]
        data = new[0].to_bytes(2, "big") + (new[1] if vertical else 0).to_bytes(2, "big") + bytes([new[2]])
        device.call(feature, 6, b"\0" + data)

    controls = [_dpi_control(_dpi_values(device, feature, 2, 0, 3), "dpi", "DPI", lambda: state()[0],
                             lambda v: write(x=v, y=v))]
    if vertical:
        controls.append(_dpi_control(_dpi_values(device, feature, 2, 1, 3), "dpi_y", "DPI senkrecht", lambda: state()[1],
                                     lambda v: write(y=v), "Folgt dem Wert darüber, bis du hier etwas anderes wählst."))
    if lift:
        controls.append(Control("lift_level", "choice", "Zeiger", "Abhebehöhe", lambda: state()[2],
                                lambda v: write(lod=v), options=[[0, "Niedrig"], [1, "Mittel"], [2, "Hoch"]], direct=True))
    return controls


def _rate(device: HidppDevice) -> list[Control]:
    options = [[1000 // ms, f"{1000 // ms} Hz"] for ms in device.report_rates()]
    return [Control("rate", "choice", "Zeiger", "Abtastrate", lambda: 1000 // max(1, device.report_rate()),
                    lambda v: device.set_report_rate(1000 // v), options=options, direct=True)]


RATES = (125, 250, 500, 1000, 2000, 4000, 8000)


def _rate_extended(device: HidppDevice) -> list[Control]:
    feature = hidpp.RATE_EXTENDED
    mask = int.from_bytes(device.call(feature, 1)[:2], "big")
    options = [[hz, f"{hz} Hz"] for i, hz in enumerate(RATES) if mask >> i & 1]
    if not options:
        raise HidppError(9)
    return [Control("rate", "choice", "Zeiger", "Abtastrate", lambda: RATES[device.call(feature, 2)[0]],
                    lambda v: device.call(feature, 3, bytes([RATES.index(v)])), options=options, direct=True)]


def _pointer_speed(device: HidppDevice) -> list[Control]:
    feature = hidpp.POINTER_SPEED
    return [Control("pointer_speed", "range", "Zeiger", "Zeigergeschwindigkeit",
                    lambda: round(int.from_bytes(device.call(feature, 0)[:2], "big") / 2.56),
                    lambda v: device.call(feature, 1, max(0x2E, min(0x1FF, round(v * 2.56))).to_bytes(2, "big")),
                    min=18, max=199, unit="%")]


# ---- Mausrad ----

def _wheel_modes(feature: int, read_fn: int, write_fn: int, torque: bool = False) -> Callable:
    def make(device: HidppDevice) -> list[Control]:
        def write(mode: int = 0, threshold: int = 0, force: int = 0) -> None:
            device.call(feature, write_fn, bytes([mode, threshold, force]))

        def threshold() -> int:
            return min(50, max(1, device.call(feature, read_fn)[1]))

        controls = [
            Control("wheel_mode", "choice", "Mausrad", "Mausrad", lambda: device.call(feature, read_fn)[0],
                    lambda v: write(mode=v), options=[[2, "Gerastet"], [1, "Freilauf"]]),
            Control("smartshift", "range", "Mausrad", "Freilauf beim schnellen Drehen", threshold,
                    lambda v: write(threshold=255 if v >= 50 else v), min=1, max=50, names={"50": "nie"},
                    hint="Je kleiner der Wert, desto früher löst sich das Rad aus der Rasterung."),
        ]
        if torque and device.call(feature, 0)[0] & 1:
            # Die MX Master 4 nimmt die Kraft nur zusammen mit der Betriebsart an
            controls.append(Control("wheel_force", "range", "Mausrad", "Kraft der Rasterung",
                                    lambda: device.call(feature, read_fn)[2],
                                    lambda v: write(device.call(feature, read_fn)[0], force=v), min=1, max=100, unit="%"))
        return controls

    return make


def _bits(feature: int, read_fn: int, write_fn: int, entries: tuple) -> Callable:
    """Schalter, die sich ein Byte teilen: (Schlüssel, Gruppe, Text, Bit, Hinweis)"""
    def make(device: HidppDevice) -> list[Control]:
        def control(key: str, group: str, label: str, bit: int, hint: str) -> Control:
            def write(on) -> None:
                value = device.call(feature, read_fn)[0]
                device.call(feature, write_fn, bytes([value | bit if on else value & ~bit]))

            return Control(key, "switch", group, label, lambda: bool(device.call(feature, read_fn)[0] & bit), write, hint)

        return [control(*entry) for entry in entries]

    return make


def _thumb_wheel(device: HidppDevice) -> list[Control]:
    feature = hidpp.THUMB_WHEEL

    def write(on) -> None:
        device.call(feature, 2, bytes([device.call(feature, 1)[0], on]))

    return [Control("thumb_invert", "switch", "Mausrad", "Daumenrad umkehren",
                    lambda: bool(device.call(feature, 1)[1] & 1), write)]


# ---- Tasten ----

def _remap(device: HidppDevice) -> list[Control]:
    """Tasten, die das Gerät selbst umlegen kann. Welche Ziele möglich sind, sagen Gruppen im Gerät."""
    feature = hidpp.REMAP
    keys = []
    for index in range(device.call(feature, 0)[0]):
        data = device.call(feature, 1, bytes([index]))
        keys.append((int.from_bytes(data[:2], "big"), int.from_bytes(data[2:4], "big"), data[6], data[7]))
    controls = []
    seen: dict[str, int] = {}
    for cid, task, _, mask in keys:
        targets = [(c, t) for c, t, group, _ in keys if group and mask >> (group - 1) & 1 and c != cid]
        if not targets or task == LEFT_CLICK:  # ohne Linksklick käme niemand mehr zurück
            continue

        def read(cid=cid) -> int:
            return int.from_bytes(device.call(feature, 2, cid.to_bytes(2, "big"))[3:5], "big") or cid

        def write(value: int, cid=cid) -> None:
            device.call(feature, 3, cid.to_bytes(2, "big") + b"\0" + value.to_bytes(2, "big"))

        name = task_name(task)
        seen[name] = seen.get(name, 0) + 1
        label = name if seen[name] == 1 else f"{name} ({seen[name]})"
        options = [[cid, f"{name} (Standard)"]] + [[c, task_name(t)] for c, t in targets]
        known = [option[0] for option in options]

        def shown(read=read, cid=cid, known=known) -> int:
            value = read()
            return value if value in known else cid

        controls.append(Control(f"button_{cid}", "choice", "Tasten", label, shown, write, options=options))
    return controls


LEFT_CLICK = 0x38
LOCK_KEYS = ((1, "Feststelltaste"), (2, "Num-Taste"), (4, "Rollen-Taste"), (8, "Einfügen"), (16, "Super-Taste"))


def _disable_keys(device: HidppDevice) -> list[Control]:
    mask = device.call(hidpp.DISABLE_LOCKS, 0)[0]
    entries = tuple((f"disable_{bit}", "Tasten", f"{name} sperren", bit, "") for bit, name in LOCK_KEYS if mask & bit)
    return _bits(hidpp.DISABLE_LOCKS, 1, 2, entries)(device)


# ---- Tastatur ----

FN_LABEL = "Sonderfunktionen ohne Fn"
FN_HINT = "Eingeschaltet lösen die F-Tasten direkt ihre aufgedruckte Funktion aus. F1 bis F12 liegen dann auf Fn."


def _fn_swap(feature: int) -> Callable:
    def make(device: HidppDevice) -> list[Control]:
        return [Control("fn_swap", "switch", "Tastatur", FN_LABEL, lambda: bool(device.call(feature, 0)[0] & 1),
                        lambda v: device.call(feature, 1, bytes([v])), FN_HINT)]

    return make


def _fn_swap_hosts(device: HidppDevice) -> list[Control]:
    feature = hidpp.FN_SWAP_HOSTS
    host = device.call(hidpp.HOSTS_INFO, 0)[3:4] if hidpp.HOSTS_INFO in device.features else b"\xff"
    return [Control("fn_swap", "switch", "Tastatur", FN_LABEL, lambda: bool(device.call(feature, 0, host)[1] & 1),
                    lambda v: device.call(feature, 1, host + bytes([v])), FN_HINT)]


SYSTEMS = (("Linux", 0x0400), ("Windows", 0x0100), ("macOS", 0x2000), ("Android", 0x1000), ("ChromeOS", 0x0800),
           ("iOS", 0x4000), ("webOS", 0x8000), ("Tizen", 0x0001))


def _platform(device: HidppDevice) -> list[Control]:
    feature = hidpp.PLATFORM
    flags, _, count = device.call(feature, 0)[:3]
    if not flags & 2:
        return []
    options = []
    for index in range(count):
        data = device.call(feature, 1, bytes([index]))
        mask = int.from_bytes(data[2:4], "big")
        names = [name for name, bit in SYSTEMS if mask & bit]
        if names and data[0] not in [option[0] for option in options]:
            options.append([data[0], " / ".join(names)])
    return [Control("platform", "choice", "Tastatur", "Tasten passend für", lambda: device.call(feature, 0)[6],
                    lambda v: device.call(feature, 3, bytes([0xFF, v])), options=options)] if len(options) > 1 else []


def _platform_dual(device: HidppDevice) -> list[Control]:
    feature = hidpp.PLATFORM_DUAL
    return [Control("platform", "choice", "Tastatur", "Tasten passend für", lambda: device.call(feature, 0)[0],
                    lambda v: device.call(feature, 2, bytes([v])),
                    options=[[1, "Android / Windows / Linux"], [0, "iOS / macOS"]])]


def _crown(device: HidppDevice) -> list[Control]:
    # Schreiben erwartet: Umleitung, Rasterung (1 frei, 2 gerastet); 0 lässt den Wert, wie er ist
    feature = hidpp.CROWN
    return [Control("crown_smooth", "switch", "Tastatur", "Drehknopf ohne Rasterung",
                    lambda: device.call(feature, 1)[1] == 1, lambda v: device.call(feature, 2, bytes([0, 1 if v else 2])))]


# ---- Beleuchtung ----

def _backlight(device: HidppDevice) -> list[Control]:
    feature = hidpp.BACKLIGHT_1
    options = [[0, "Aus"]] + [[s, f"{s} s"] for s in (2, 5, 10, 20, 60, 180)]
    return [Control("backlight", "choice", "Beleuchtung", "Tastenbeleuchtung nach einem Anschlag",
                    lambda: device.call(feature, 0)[0], lambda v: device.call(feature, 1, bytes([v])), options=options)]


def _backlight_levels(device: HidppDevice) -> list[Control]:
    feature = hidpp.BACKLIGHT_2

    def state() -> dict:
        data = device.call(feature, 0)
        return {"on": data[0], "options": data[1], "can": data[2], "level": data[5], "times": data[6:12]}

    def write(**changes) -> None:
        now = {**state(), **changes}
        mode = now["options"] >> 3 & 3
        level = now["level"] if mode == 3 else 0
        device.call(feature, 1, bytes([now["on"], now["options"] & 0xFF, 0xFF, level]) + now["times"])

    can = state()["can"]
    modes = [[255, "Aus"]]
    modes += [[1, "Automatisch"]] if can & 0x08 else []
    modes += [[3, "Von Hand"]] if can & 0x20 else []
    if len(modes) == 1:
        modes.append([0, "An"])

    def read_mode() -> int:
        now = state()
        mode = now["options"] >> 3 & 3 if now["on"] else 255
        return mode if mode in [m[0] for m in modes] else modes[1][0]

    def write_mode(value: int) -> None:
        if value == 255:
            write(on=0)
        else:
            write(on=1, options=state()["options"] & 0x07 | value << 3)

    controls = [Control("backlight", "choice", "Beleuchtung", "Tastenbeleuchtung", read_mode, write_mode, options=modes)]
    if can & 0x20:
        try:
            levels = device.call(feature, 2)[0]
        except HidppError:
            levels = 0  # ältere Fassung ohne Stufen
        if levels > 1:
            controls.append(Control(
                "backlight_level", "range", "Beleuchtung", "Helligkeit", lambda: state()["level"],
                lambda v: write(on=1, options=state()["options"] & 0x07 | 3 << 3, level=v), max=levels - 1,
                hint="Schaltet auf „Von Hand“ um."))
    return controls


def _backlight_seconds(device: HidppDevice) -> list[Control]:
    feature = hidpp.BACKLIGHT_3
    return [Control("backlight", "range", "Beleuchtung", "Tastenbeleuchtung nach einem Anschlag",
                    lambda: int.from_bytes(device.call(feature, 1)[:2], "big"),
                    lambda v: device.call(feature, 2, v.to_bytes(2, "big") + b"\x09"), max=1000, step=5, unit="s",
                    names={"0": "aus"})]


# ---- Ton und Energie ----

def _sidetone(device: HidppDevice) -> list[Control]:
    feature = hidpp.SIDETONE
    return [Control("sidetone", "range", "Ton", "Eigene Stimme mithören", lambda: device.call(feature, 0)[0],
                    lambda v: device.call(feature, 1, bytes([v])), unit="%", names={"0": "aus"})]


def _equalizer(device: HidppDevice) -> list[Control]:
    feature = hidpp.EQUALIZER
    count, span, _, low, high = device.call(feature, 0)[:5]
    low = low - 256 if low > 127 else low or -span
    high = high or span
    bands: list[int] = []
    for start in range(0, count, 7):
        data = device.call(feature, 1, bytes([start]))
        bands += [int.from_bytes(data[1 + 2 * i : 3 + 2 * i], "big") for i in range(min(7, count - start))]

    def levels() -> list[int]:
        return [b - 256 if b > 127 else b for b in device.call(feature, 2, b"\0")[:count]]

    def write(values: list[int]) -> None:
        device.call(feature, 3, b"\x02" + bytes(v & 0xFF for v in values))

    if not 0 < count <= 15:
        raise HidppError(9)
    return [Control("equalizer", "curve", "Equalizer", "Klang im Headset", levels, write, min=low, max=high, unit="dB",
                    options=[[hz, hertz(hz)] for hz in bands])]


def _power_off(device: HidppDevice) -> list[Control]:
    feature = hidpp.BATTERY_ADC
    return [Control("power_off", "range", "Energie", "Ausschalten bei Pause", lambda: device.call(feature, 1)[0],
                    lambda v: device.call(feature, 2, bytes([v])), max=60, unit="Min.", names={"0": "nie"})]


BUILDERS: dict[int, Callable[[HidppDevice], list[Control]]] = {
    hidpp.DPI: _dpi,
    hidpp.DPI_EXTENDED: _dpi_extended,
    hidpp.REPORT_RATE: _rate,
    hidpp.RATE_EXTENDED: _rate_extended,
    hidpp.POINTER_SPEED: _pointer_speed,
    hidpp.SMART_SHIFT: _wheel_modes(hidpp.SMART_SHIFT, 0, 1),
    hidpp.SMART_SHIFT_2: _wheel_modes(hidpp.SMART_SHIFT_2, 1, 2, torque=True),
    hidpp.HIRES_WHEEL: _bits(hidpp.HIRES_WHEEL, 1, 2, (
        ("wheel_invert", "Mausrad", "Scrollrichtung umkehren", 4, ""),
        ("wheel_hires", "Mausrad", "Feines Scrollen", 2, "Meldet auch halbe Schritte des Rads."),
    )),
    hidpp.HIRES_SCROLL: _bits(hidpp.HIRES_SCROLL, 0, 1, (
        ("wheel_hires", "Mausrad", "Feines Scrollen", 1, "Meldet auch halbe Schritte des Rads."),
    )),
    hidpp.THUMB_WHEEL: _thumb_wheel,
    hidpp.REMAP: _remap,
    hidpp.DISABLE_LOCKS: _disable_keys,
    hidpp.FN_SWAP: _fn_swap(hidpp.FN_SWAP),
    hidpp.FN_SWAP_NEW: _fn_swap(hidpp.FN_SWAP_NEW),
    hidpp.FN_SWAP_HOSTS: _fn_swap_hosts,
    hidpp.PLATFORM: _platform,
    hidpp.PLATFORM_DUAL: _platform_dual,
    hidpp.CROWN: _crown,
    hidpp.BACKLIGHT_1: _backlight,
    hidpp.BACKLIGHT_2: _backlight_levels,
    hidpp.BACKLIGHT_3: _backlight_seconds,
    hidpp.SIDETONE: _sidetone,
    hidpp.EQUALIZER: _equalizer,
    hidpp.BATTERY_ADC: _power_off,
}
