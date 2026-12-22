"""Razer-Geräte: 90 Byte lange Feature-Reports, die Anfrage und Antwort zugleich sind.

Anders als bei Logitech verrät das Gerät nicht, was es kann. Der Katalog ``razer_models.json`` nennt je Produkt-ID die
Funktionen, das Interface und die Transaktionsnummer. Er beruht auf den Tabellen des Projekts OpenRazer.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from functools import lru_cache
from importlib import resources

from .controls import Control
from .hidpp import Battery
from .lighting import rgb

STORE = 0x01
BUSY, OK, FAILED, TIMEOUT, UNSUPPORTED = 1, 2, 3, 4, 5
RATES_1 = {1000: 0x01, 500: 0x02, 125: 0x08}
RATES_2 = {8000: 0x01, 4000: 0x02, 2000: 0x04, 1000: 0x08, 500: 0x10, 250: 0x20, 125: 0x40}
MAX_STAGES = 5
# Effektnamen der Oberfläche -> Namen im Katalog
EFFECTS = {"static": "static", "breathe": "breath", "cycle": "spectrum", "wave": "wave", "reactive": "reactive",
           "starlight": "starlight", "off": "none"}


class RazerError(Exception):
    """Fehler mit einem Text, der so angezeigt werden kann."""


class Asleep(RazerError):
    def __init__(self):
        super().__init__("Das Gerät ist nicht erreichbar. Benutze es kurz und versuche es noch einmal.")


@dataclass(frozen=True)
class Model:
    pid: int
    name: str
    kind: str  # mouse, keyboard, keypad, mousemat, accessory, headset
    link: str
    index: int = 0
    wait_us: int = 0
    battery: int = 0  # Zahlen sind Transaktionsnummern, 0 heißt: Funktion fehlt
    aa: int = 0  # Batterien statt Akku: Die Frage, ob geladen wird, kennt das Gerät nicht
    fw: int = 0  # 0: wie die übrigen Befehle
    idle: int = 0
    low: int = 0
    low_write: int = 0  # 0: wie beim Lesen
    dpi: int = 0
    dpi_byte: int = 0
    dpi_store: int = 0  # Speicherplatz beim Lesen
    stages: int = 0
    dpi_max: int = 0
    rate: tuple = ()  # Protokoll, Nummer, zweite Nummer, abweichende Nummer beim Lesen
    rates: tuple = ()
    zones: tuple = field(default=(), repr=False)
    bright: tuple = field(default=(), repr=False)
    bright_read: dict | None = field(default=None, repr=False)  # None: wie beim Schreiben, leer: nicht auslesbar
    profile: int = 0  # Licht und Helligkeit gelten je Profil, unter dieser Nummer nennt das Gerät das aktive
    wheel: int = 0
    driver_mode: int = 0  # Zubehör, das eigene Farben nur im Treibermodus zeigt

    @property
    def configurable(self) -> bool:
        return bool(self.zones or self.bright or self.dpi or self.dpi_byte or self.rate or self.idle)


@lru_cache(maxsize=1)
def catalog() -> dict[int, Model]:
    entries = json.loads(resources.files("desktopmanager.data").joinpath("razer_models.json").read_text())
    models = {}
    for entry in entries:
        values = {key: tuple(value) if isinstance(value, list) else value for key, value in entry.items()}
        values["pid"] = int(entry["pid"], 16)
        models[values["pid"]] = Model(**values)
    return models


def frame(transaction: int, group: int, command: int, size: int, args: bytes = b"") -> bytes:
    data = bytearray(90)
    data[1], data[5], data[6], data[7] = transaction, size, group, command
    data[8 : 8 + len(args)] = args
    data[88] = checksum(data)
    return bytes(data)


def checksum(data: bytes) -> int:
    result = 0
    for byte in data[2:88]:
        result ^= byte
    return result


class RazerDevice:
    def __init__(self, port, model: Model, sleep=time.sleep, memory: dict | None = None):
        self.port, self.model, self.sleep = port, model, sleep
        self.memory = {} if memory is None else memory  # was sich nicht auslesen lässt

    def ask(self, transaction: int, group: int, command: int, size: int, args: bytes = b"") -> bytes:
        """Schickt einen Befehl und gibt die Argumente der Antwort zurück."""
        request = frame(transaction, group, command, size, args)
        reading = bool(command & 0x80)
        status = 0
        for _ in range(4):
            self.port.set_feature(b"\0" + request)
            for _ in range(3):
                self.sleep(max(0.001, self.model.wait_us / 1e6))
                answer = self.port.get_feature(0, 91)[1:]
                if len(answer) < 90 or answer[6:8] != request[6:8]:
                    continue  # Antwort auf eine andere Anfrage
                status = answer[0]
                if status == OK:
                    return answer[8:88]
                if status != BUSY:
                    break
            if status == UNSUPPORTED:
                raise RazerError("Das Gerät kennt diese Einstellung nicht.")
            if status == BUSY and not reading:
                return b""  # Manche Geräte bleiben beim Schreiben auf „beschäftigt“ und übernehmen den Wert trotzdem
            self.sleep(0.01)
        if status == FAILED:
            raise RazerError("Das Gerät hat die Einstellung abgelehnt.")
        raise Asleep()

    # ---- Allgemeines ----

    def firmware(self) -> str:
        transaction = self.model.fw or self.model.battery or self.model.dpi or next(
            (t for zone in self.model.zones for t in zone["effects"].values()), 0xFF)
        data = self.ask(transaction, 0x00, 0x81, 2)
        return f"{data[0]}.{data[1]}"

    def battery(self) -> Battery | None:
        transaction = self.model.battery
        if not transaction:
            return None
        raw = self.ask(transaction, 0x07, 0x80, 2)[1]
        charging = not self.model.aa and bool(self.ask(transaction, 0x07, 0x84, 2)[1])
        if raw == 0 and not charging:
            raise Asleep()  # Der Empfänger antwortet auch, wenn das Gerät aus ist, dann mit 0
        return Battery(round(raw * 100 / 255), charging, charging and raw >= 254)

    # ---- DPI ----

    def dpi(self) -> int:
        if self.model.dpi_byte:
            return round(self.ask(self.model.dpi_byte, 0x04, 0x81, 3)[0] * 6750 / 255 / 50) * 50
        data = self.ask(self.model.dpi, 0x04, 0x85, 7, bytes([self.model.dpi_store]))
        return int.from_bytes(data[1:3], "big")

    def set_dpi(self, value: int) -> None:
        value = max(100, min(self.model.dpi_max, value))
        if self.model.dpi_byte:
            scaled = min(255, round(value * 255 / 6750))
            self.ask(self.model.dpi_byte, 0x04, 0x01, 3, bytes([scaled, scaled]))
        else:
            self.ask(self.model.dpi, 0x04, 0x05, 7, bytes([STORE]) + value.to_bytes(2, "big") * 2)

    def stages(self) -> tuple[list[int], int]:
        """(DPI je Stufe, aktive Stufe ab 0)"""
        data = self.ask(self.model.stages, 0x04, 0x86, 0x26, bytes([STORE]))
        count = max(1, min(MAX_STAGES, data[2]))
        values = [int.from_bytes(data[4 + 7 * i : 6 + 7 * i], "big") for i in range(count)]
        return values, max(0, min(count, data[1]) - 1)

    def set_stages(self, values: list[int], active: int) -> None:
        if not 1 <= len(values) <= MAX_STAGES:
            raise ValueError("Möglich sind eine bis fünf Stufen.")
        data = bytes([STORE, min(active, len(values) - 1) + 1, len(values)])
        for index, value in enumerate(values):
            value = max(100, min(self.model.dpi_max, int(value)))
            data += bytes([index]) + value.to_bytes(2, "big") * 2 + b"\0\0"
        self.ask(self.model.stages, 0x04, 0x06, 0x26, data)

    # ---- Licht ----

    def _take_over(self) -> None:
        if self.model.driver_mode:
            self.ask(0x3F, 0x00, 0x04, 2, b"\3\0")

    def _store(self) -> int:
        """Speicherplatz für Licht und Helligkeit"""
        if not self.model.profile:
            return STORE
        try:
            return self.ask(self.model.profile, 0x05, 0x84, 1)[0]
        except RazerError:
            return STORE

    def brightness(self) -> int:
        entry = self.model.bright[0] if self.model.bright_read is None else self.model.bright_read
        if not entry:
            return self.memory.get("brightness", 255)
        if entry["proto"] == "blade":
            return self.ask(entry["tx"], 0x0E, 0x84, 2, b"\1")[1]
        group = 0x0F if entry["proto"] == "ext" else 0x03
        store = self._store() if group == 0x0F else STORE
        return self.ask(entry["tx"], group, 0x84 if group == 0x0F else 0x83, 3, bytes([store, entry["led"]]))[2]

    def set_brightness(self, value: int) -> None:
        self._take_over()
        store = self._store()
        for entry in self.model.bright:
            if entry["proto"] == "blade":
                self.ask(entry["tx"], 0x0E, 0x04, 2, bytes([1, value]))
            elif entry["proto"] == "ext":
                self.ask(entry["tx"], 0x0F, 0x04, 3, bytes([store, entry["led"], value]))
            else:
                self.ask(entry["tx"], 0x03, 0x03, 3, bytes([STORE, entry["led"], value]))
        if self.model.bright_read == {}:
            self.memory["brightness"] = value

    @property
    def effects(self) -> list[str]:
        """Effekte, die mindestens eine Zone beherrscht."""
        names = {name for zone in self.model.zones for name in zone["effects"]}
        return [name for name, key in EFFECTS.items() if key in names or (name == "static" and "on" in names)]

    def show(self, light: dict) -> None:
        self._take_over()
        store = self._store()
        for zone in self.model.zones:
            effect = EFFECTS[light["effect"]]
            color = light["logo"] if zone["zone"] == "logo" else light["color"]
            if effect not in zone["effects"]:
                # Zonen, die den Effekt nicht kennen, zeigen die Farbe oder leuchten einfach
                effect = next((e for e in ("static", "on") if e in zone["effects"] and effect != "none"), "")
            if effect:
                self._effect(zone, effect, rgb(color), light, store)

    def _effect(self, zone: dict, effect: str, color: bytes, light: dict, store: int) -> None:
        transaction, led = zone["effects"][effect], zone["led"]
        speed = max(1, min(100, int(light["speed"])))
        fast = 4 - min(3, speed * 4 // 101)  # 1 schnell … 4 langsam
        direction = 2 if light["direction"] in (6, 7) else 1
        if zone["proto"] == "ext":
            code, args, size = {
                "none": (0x00, b"", 6), "static": (0x01, b"\0\0\1" + color, 9), "breath": (0x02, b"\1\0\1" + color, 9),
                "spectrum": (0x03, b"", 6), "wave": (0x04, bytes([direction, 0x28]), 6),
                "reactive": (0x05, bytes([0, fast, 1]) + color, 9),
                "starlight": (0x07, bytes([0, min(3, fast), 1]) + color, 9),
            }[effect]
            self.ask(transaction, 0x0F, 0x02, size, bytes([store, led, code]) + args)
        elif zone["proto"] == "mouse":
            code, args, size = {
                "none": (0x00, b"", 3), "static": (0x06, color, 6), "breath": (0x03, b"\1" + color, 10),
                "spectrum": (0x04, b"", 3), "reactive": (0x02, bytes([fast]) + color, 7),
            }[effect]
            self.ask(transaction, 0x03, 0x0D, size, bytes([STORE, led, code]) + args)
        elif zone["proto"] == "std":
            code, args, size = {
                "none": (0x00, b"", 1), "wave": (0x01, bytes([direction]), 2),
                "reactive": (0x02, bytes([fast]) + color, 5), "breath": (0x03, b"\1" + color, 8),
                "spectrum": (0x04, b"", 1), "static": (0x06, color, 4),
                "starlight": (0x19, bytes([1, min(3, fast)]) + color, 1),
            }[effect]
            self.ask(transaction, 0x03, 0x0A, size, bytes([code]) + args)
        else:
            self._classic(transaction, led, effect, color)

    def _classic(self, transaction: int, led: int, effect: str, color: bytes) -> None:
        self.ask(transaction, 0x03, 0x00, 3, bytes([STORE, led, effect != "none"]))
        if effect in ("static", "breath"):
            self.ask(transaction, 0x03, 0x01, 5, bytes([STORE, led]) + color)
        code = {"static": 0x00, "breath": 0x02, "spectrum": 0x04}.get(effect)
        if code is not None:
            self.ask(transaction, 0x03, 0x02, 3, bytes([STORE, led, code]))

    # ---- Regler ----

    def controls(self) -> list[Control]:
        model = self.model
        found = []
        if model.dpi or model.dpi_byte:
            found.append(Control("dpi", "range", "Zeiger", "DPI", self.dpi, self.set_dpi, min=100, max=model.dpi_max,
                                 step=50, unit="DPI", log=True))
        if model.rate:
            found.append(self._rate())
        if model.wheel:
            found += [
                self._flag("wheel_mode", "Mausrad ohne Rasterung", 0x02, 0x14),
                self._flag("wheel_acceleration", "Beschleunigtes Scrollen", 0x02, 0x16),
                self._flag("smartshift", "Freilauf beim schnellen Drehen", 0x02, 0x17),
            ]
        if model.idle:
            found.append(Control(
                "idle", "range", "Energie", "Ruhezustand bei Pause",
                lambda: round(int.from_bytes(self.ask(model.idle, 0x07, 0x83, 2)[:2], "big") / 60),
                lambda v: self.ask(model.idle, 0x07, 0x03, 2, (v * 60).to_bytes(2, "big")), min=1, max=15, unit="Min."))
        if model.low:
            found.append(Control(
                "low_battery", "range", "Energie", "Akkuwarnung am Gerät",
                lambda: round(self.ask(model.low, 0x07, 0x81, 1)[0] * 100 / 255),
                lambda v: self.ask(model.low_write or model.low, 0x07, 0x01, 1,
                                   bytes([max(0x0C, min(0x3F, round(v * 2.55)))])),
                min=5, max=25, step=5, unit="%"))
        return found

    def _rate(self) -> Control:
        protocol, transaction, second, *other = self.model.rate
        asking = other[0] if other else transaction
        codes = RATES_1 if protocol == 1 else RATES_2

        def read() -> int:
            code = self.ask(asking, 0, 0x85, 1)[0] if protocol == 1 else self.ask(asking, 0, 0xC0, 1)[1]
            return next((hz for hz, c in codes.items() if c == code), 0)

        def write(value: int) -> None:
            if protocol == 1:
                self.ask(transaction, 0, 0x05, 1, bytes([codes[value]]))
                return
            self.ask(transaction, 0, 0x40, 2, bytes([0, codes[value]]))
            if second:
                self.ask(second, 0, 0x40, 2, bytes([1, codes[value]]))

        options = [[hz, f"{hz} Hz"] for hz in sorted(self.model.rates) if hz in codes]
        return Control("rate", "choice", "Zeiger", "Abtastrate", read, write, options=options)

    def _flag(self, key: str, label: str, group: int, command: int) -> Control:
        transaction = self.model.wheel
        return Control(key, "switch", "Mausrad", label,
                       lambda: bool(self.ask(transaction, group, command | 0x80, 2, bytes([STORE]))[1]),
                       lambda v: self.ask(transaction, group, command, 2, bytes([STORE, bool(v)])))
