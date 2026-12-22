"""Beleuchtung der G915: Effekte der Tastatur und Farben je Taste."""

from __future__ import annotations

from dataclasses import dataclass

from .hidpp import PER_KEY, RGB_EFFECTS, HidppDevice, HidppError
from .keys import LOGO_ZONE, key_zones

ZONE_PRIMARY = 1
ZONE_LOGO = 2

# Effektname -> mögliche Effekt-IDs der Firmware
EFFECTS = {
    "off": (0x00,), "static": (0x01,), "breathe": (0x0A,), "cycle": (0x03, 0x15), "wave": (0x04, 0x16),
    "ripple": (0x0B, 0x17),
}
DEFAULTS = {
    "source": "keyboard",  # keyboard: Profil in der Tastatur, app: RapooDesktop steuert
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
        put(6, period, 2)
        put(9, direction)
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
    def __init__(self, device: HidppDevice, *, tkl: bool = False):
        self.device = device
        self.tkl = tkl
        self.zones: list[Zone] = []
        self.controlled = False

    def discover(self) -> None:
        if RGB_EFFECTS not in self.device.features:
            return
        count = self.device.call(RGB_EFFECTS, 0, b"\xff\xff\0")[2]
        for index in range(count):
            info = self.device.call(RGB_EFFECTS, 0, bytes([index, 0xFF, 0]))
            effects = {}
            for place in range(info[4]):
                entry = self.device.call(RGB_EFFECTS, 0, bytes([index, place, 0]))
                effects[int.from_bytes(entry[2:4], "big")] = place
            self.zones.append(Zone(index, int.from_bytes(info[2:4], "big"), effects))

    @property
    def available(self) -> list[str]:
        """Effekte, die die Haupttasten dieser Tastatur beherrschen."""
        main = self._main()
        names = [name for name, ids in EFFECTS.items() if main and any(i in main.effects for i in ids)]
        if PER_KEY in self.device.features:
            names.append("keys")
        return names

    def _main(self) -> Zone | None:
        return next((z for z in self.zones if z.location != ZONE_LOGO), None)

    def take_control(self) -> None:
        self.device.set_host_mode(True)
        if self.zones:
            self._control(watch_idle=True)
        self.controlled = True

    def release(self) -> None:
        if self.controlled and self.zones:
            self.device.call(RGB_EFFECTS, 5, bytes([1, 0, 0]))
        self.controlled = False

    def _control(self, *, watch_idle: bool) -> None:
        """Übernimmt die LEDs. Die Tastatur meldet danach entweder Leerlauf oder die nächste Eingabe."""
        self.device.call(RGB_EFFECTS, 5, bytes([1, 3, 4 if watch_idle else 2]))

    def show(self, config: dict) -> None:
        config = {**DEFAULTS, **config}
        self._control(watch_idle=True)
        per_key = config["effect"] == "keys"
        name = "static" if per_key else config["effect"]
        for zone in self.zones:
            if zone.location == ZONE_LOGO:
                logo = "off" if config["effect"] == "off" else "static"
                self._effect(zone, logo, config["logo"], config)
            else:
                self._effect(zone, name, config["color"], config)
        if per_key:
            self._keys(config["keys"], config["color"], config["logo"])

    def dim(self) -> None:
        """Alles aus, bis wieder eine Taste gedrückt wird."""
        for zone in self.zones:
            self._effect(zone, "off", "#000000", DEFAULTS)
        self._control(watch_idle=False)

    def _effect(self, zone: Zone, name: str, color: str, config: dict) -> None:
        effect = next((i for i in EFFECTS.get(name, ()) if i in zone.effects), None)
        if effect is None:
            if name != "off":
                raise HidppError(9)
            effect, color = 0x01, "#000000"  # Zone ohne eigenen Aus-Effekt
        params = effect_params(effect, color, int(config["speed"]), int(config["direction"]))
        self.device.call(RGB_EFFECTS, 1, bytes([zone.index, zone.effects[effect]]) + params + b"\x01")

    def _keys(self, keys: dict[str, str], base: str, logo: str) -> None:
        by_color: dict[bytes, list[int]] = {}
        for zone in key_zones(self.tkl):
            by_color.setdefault(rgb(keys.get(str(zone), base)), []).append(zone)
        by_color.setdefault(rgb(logo), []).append(LOGO_ZONE)
        for color, members in by_color.items():
            for start in range(0, len(members), 13):
                self.device.call(PER_KEY, 6, color + bytes(members[start : start + 13]))
        self.device.call(PER_KEY, 7, b"\0")
