"""Beleuchtung von Logitech-Geräten: Effekte je Zone und Farben je Taste."""

from __future__ import annotations

from dataclasses import dataclass

from .hidpp import LED_EFFECTS, PER_KEY, RGB_EFFECTS, HidppDevice, HidppError
from .keys import LAMPS, LOGO_ZONE, key_zones

EXTRA = 1000  # ab hier Nummern für LEDs, zu denen keine Taste gehört

ZONE_LOGO = 2

# Effektname -> mögliche Effekt-IDs der Firmware
EFFECTS = {
    "off": (0x00,), "static": (0x01,), "breathe": (0x0A,), "cycle": (0x03, 0x15), "wave": (0x04, 0x16),
    "ripple": (0x0B, 0x17),
}
DEFAULTS = {
    "source": "keyboard",  # keyboard: Profil in der Tastatur, app: DesktopManager steuert
    "effect": "static", "color": "#5ac8fa", "logo": "#5ac8fa", "speed": 50, "direction": 1,
    "keys": {}, "idle_minutes": 5,
}


@dataclass(frozen=True)
class Zone:
    index: int
    location: int
    effects: dict[int, int]  # Effekt-ID -> Platz in dieser Zone


def rgb(color: str) -> bytes:
    return bytes.fromhex(color.lstrip("#")[-6:])


def effect_params(effect: int, color: str, speed: int, direction: int) -> bytes:
    """Die zehn Parameterbytes eines Effekts. ``speed`` geht von 1 (langsam) bis 100 (schnell)."""
    period = round(20000 - (max(1, min(100, speed)) - 1) * 19000 / 99)
    data = bytearray(10)

    def put(offset: int, value: int, size: int = 1) -> None:
        data[offset : offset + size] = value.to_bytes(size, "big")

    if effect in (0x01, 0x0A, 0x0B, 0x17):
        data[0:3] = rgb(color)
    if effect == 0x0A:
        put(3, period, 2)
        put(6, 100)
    elif effect == 0x03:
        put(5, period, 2)
        put(7, 100)
    elif effect == 0x04:
        # Hier stehen die zwei Hälften der Dauer getrennt, so in den Werksprofilen einer echten G915 und in OpenRGB
        put(6, period & 0xFF)
        put(7, direction)
        put(8, 100)
        put(9, period >> 8)
    elif effect in (0x15, 0x16):
        put(1, 255)
        put(6, period, 2)
        put(8, 100)
        put(9, direction if effect == 0x16 else 0)
    elif effect == 0x0B:
        put(4, max(2, period // 100), 2)
    elif effect == 0x17:
        put(3, 255)
        put(6, max(2, period // 100), 2)
    return bytes(data)


class Lighting:
    """Neuere Geräte (0x8071) melden Leerlauf selbst, ältere (0x8070) kennen nur die Effekte."""

    def __init__(self, device: HidppDevice, *, tkl: bool = False, host_mode: bool = True):
        self.device = device
        self.tkl = tkl
        self.host_mode = host_mode  # Tastaturen geben ihr Licht erst im Host-Modus ganz her
        self.modern = RGB_EFFECTS in device.features
        self.zones: list[Zone] = []
        self.key_zones: set[int] | None = None  # None: das Gerät verrät seine Tasten nicht
        self.single: set[int] = set()  # alle LEDs, die sich einzeln färben lassen
        self.controlled = False
        self.shown: dict[int, tuple[int, int, int]] = {}  # zuletzt vom Lichtstudio gemalt

    def discover(self) -> None:
        device = self.device
        if self.modern:
            for index in range(device.call(RGB_EFFECTS, 0, b"\xff\xff\0")[2]):
                info = device.call(RGB_EFFECTS, 0, bytes([index, 0xFF, 0]))
                self._zone(index, info[2:5], 0)
        elif LED_EFFECTS in device.features:
            for index in range(device.call(LED_EFFECTS, 0)[0]):
                info = device.call(LED_EFFECTS, 1, bytes([index, 0xFF, 0]))
                self._zone(index, info[1:4], 2)
        if PER_KEY in device.features:
            self._discover_keys()

    def _zone(self, index: int, info: bytes, function: int) -> None:
        feature = RGB_EFFECTS if self.modern else LED_EFFECTS
        effects = {}
        for place in range(info[2]):
            entry = self.device.call(feature, function, bytes([index, place, 0]))
            effects[int.from_bytes(entry[2:4], "big")] = place
        self.zones.append(Zone(index, int.from_bytes(info[:2], "big"), effects))

    def _discover_keys(self) -> None:
        """Welche Tasten einzeln leuchten: drei Seiten zu je 14 Byte, ein Bit je Taste."""
        found = set()
        try:
            for part in range(3):
                bitmap = self.device.call(PER_KEY, 0, bytes([0, part]))[2:]
                found |= {part * 112 + i * 8 + bit for i, byte in enumerate(bitmap[:14]) for bit in range(8) if byte >> bit & 1}
        except HidppError:
            return
        self.single = {zone for zone in found if 0 < zone < 256}
        if len(found) > 20:  # sonst passt die Antwort nicht zu einer Tastatur
            self.key_zones = found
            self.tkl = self.tkl or not found & set(range(80, 97))

    @property
    def logo(self) -> bool:
        return any(zone.location == ZONE_LOGO for zone in self.zones)

    @property
    def available(self) -> list[str]:
        """Effekte, die die Hauptzone beherrscht."""
        main = self._main()
        names = [name for name, ids in EFFECTS.items() if main and any(i in main.effects for i in ids)]
        if names and PER_KEY in self.device.features:
            names.append("keys")
        return names

    def _main(self) -> Zone | None:
        return next((z for z in self.zones if z.location != ZONE_LOGO), next(iter(self.zones), None))

    def take_control(self) -> None:
        if self.host_mode:
            self.device.set_host_mode(True)
        if self.zones:
            self._control(watch_idle=True)
        self.controlled = True

    def release(self) -> None:
        if self.controlled and self.zones:
            if self.modern:
                self.device.call(RGB_EFFECTS, 5, bytes([1, 0, 0]))
            else:
                self.device.call(LED_EFFECTS, 8, b"\0")
        self.controlled = False

    def _control(self, *, watch_idle: bool) -> None:
        """Übernimmt die LEDs. Neuere Geräte melden danach entweder Leerlauf oder die nächste Eingabe."""
        if not self.modern:
            self.device.call(LED_EFFECTS, 8, b"\1")
            return
        self.device.call(RGB_EFFECTS, 5, bytes([1, 3, 4 if watch_idle else 2]))

    def show(self, config: dict) -> None:
        config = {**DEFAULTS, **config}
        self._control(watch_idle=True)
        per_key = config["effect"] == "keys"
        name = "static" if per_key else config["effect"]
        main = self._main()
        if config["effect"] == "off":
            self.clear()
        for zone in self.zones:
            if zone.location == ZONE_LOGO and zone is not main:
                logo = "off" if config["effect"] == "off" else "static"
                self._effect(zone, logo, config["logo"], config)
            elif zone is main or name == "off" or any(i in zone.effects for i in EFFECTS[name]):
                self._effect(zone, name, config["color"], config)
        if per_key:
            self._keys(config["keys"], config["color"], config["logo"])

    def dim(self) -> None:
        """Alles aus, bis wieder eine Taste gedrückt wird."""
        self.clear()
        for zone in self.zones:
            self._effect(zone, "off", "#000000", DEFAULTS)
        self._control(watch_idle=False)

    def _effect(self, zone: Zone, name: str, color: str, config: dict, *, keep: bool = True) -> None:
        effect = next((i for i in EFFECTS.get(name, ()) if i in zone.effects), None)
        if effect is None:
            if name != "off":
                raise HidppError(9)
            if 0x01 not in zone.effects:
                return
            effect, color = 0x01, "#000000"  # Zone ohne eigenen Aus-Effekt
        params = effect_params(effect, color, int(config["speed"]), int(config["direction"]))
        message = bytes([zone.index, zone.effects[effect]]) + params
        if self.modern:
            self.device.call(RGB_EFFECTS, 1, message + bytes([keep]))
        else:
            self.device.call(LED_EFFECTS, 3, message)

    def _keys(self, keys: dict[str, str], base: str, logo: str) -> None:
        by_color: dict[bytes, list[int]] = {}
        lamps = sorted(set(LAMPS.values()) & (self.key_zones or set()))  # Medientasten nur, wenn das Gerät sie meldet
        for zone in key_zones(self.tkl) + lamps:
            by_color.setdefault(rgb(keys.get(str(zone), base)), []).append(zone)
        by_color.setdefault(rgb(logo), []).append(LOGO_ZONE)
        for color, wanted in by_color.items():
            members = [zone for zone in wanted if self.key_zones is None or zone in self.key_zones]
            for start in range(0, len(members), 13):
                self.device.call(PER_KEY, 6, color + bytes(members[start : start + 13]))
        self.device.call(PER_KEY, 7, b"\0")

    def clear(self) -> None:
        """Färbt jede Taste schwarz. Der Aus-Effekt allein reicht nicht: Er lässt die zuletzt einzeln gesetzten Farben stehen."""
        self.shown = {}
        if PER_KEY in self.device.features:
            leds = self.single or {*key_zones(self.tkl), LOGO_ZONE}
            self._send_keys(dict.fromkeys(sorted(leds), (0, 0, 0)))

    # ---- Bilder aus dem Lichtstudio ----

    def start_frames(self) -> None:
        """Hält die eingebauten Effekte an, damit die einzelnen Farben zu sehen sind."""
        self.shown = {}
        if PER_KEY not in self.device.features:
            return
        for zone in self.zones:
            if 0x00 in zone.effects or 0x01 in zone.effects:
                self._effect(zone, "off", "#000000", DEFAULTS, keep=False)

    def frame(self, colors: dict[int, tuple[int, int, int]]) -> None:
        """Schickt nur, was sich sichtbar geändert hat. Bricht die Verbindung ab, gilt nichts als gemalt."""
        shown = self.shown
        changed = {led: color for led, color in colors.items() if _differs(color, shown.get(led))}
        if not changed:
            return
        self.shown = {}
        if PER_KEY in self.device.features:
            self._send_keys({led - EXTRA if led >= EXTRA else led: color for led, color in changed.items()})
        else:
            for zone in self.zones:
                if color := changed.get(EXTRA + zone.index):
                    self._volatile(zone, color)
        self.shown = {**shown, **changed}

    def _send_keys(self, colors: dict[int, tuple[int, int, int]]) -> None:
        same: dict[tuple[int, int, int], list[int]] = {}
        for zone, color in colors.items():
            same.setdefault(color, []).append(zone)
        rest = b""
        for color, zones in same.items():
            if len(zones) < 4:
                rest += b"".join(bytes([zone, *color]) for zone in zones)
                continue
            for start in range(0, len(zones), 13):
                self.device.call(PER_KEY, 6, bytes(color) + bytes(zones[start : start + 13]))
        for start in range(0, len(rest), 16):
            self.device.call(PER_KEY, 1, rest[start : start + 16])
        self.device.call(PER_KEY, 7, b"\0")

    def _volatile(self, zone: Zone, color: tuple[int, int, int]) -> None:
        """Feste Farbe für eine Zone, ohne sie im Gerät zu speichern"""
        if 0x01 in zone.effects:
            message = bytes([zone.index, zone.effects[0x01], *color]).ljust(12, b"\0") + b"\0"
            self.device.call(RGB_EFFECTS if self.modern else LED_EFFECTS, 1 if self.modern else 3, message)


def _differs(new: tuple[int, int, int], old: tuple[int, int, int] | None) -> bool:
    return old is None or (new != old and (new == (0, 0, 0) or max(abs(a - b) for a, b in zip(new, old, strict=True)) > 3))
