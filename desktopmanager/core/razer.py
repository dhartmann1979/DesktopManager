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

from . import art, studio
from .controls import Control
from .hidpp import Battery
from .keys import zone_of
from .lighting import EXTRA, rgb

STORE = 0x01
BUSY, OK, FAILED, TIMEOUT, UNSUPPORTED = 1, 2, 3, 4, 5
RATES_1 = {1000: 0x01, 500: 0x02, 125: 0x08}
RATES_2 = {8000: 0x01, 4000: 0x02, 2000: 0x04, 1000: 0x08, 500: 0x10, 250: 0x20, 125: 0x40}
MAX_STAGES = 5
EARLY = 0.004  # Sekunden zwischen zwei Blicken auf die Antwort, solange Bilder laufen
# Effektnamen der Oberfläche -> Namen im Katalog
EFFECTS = {"static": "static", "breathe": "breath", "cycle": "spectrum", "wave": "wave", "reactive": "reactive",
           "starlight": "starlight", "off": "none"}


ZONES = {"strip": "Unterlicht", "logo": "Logo", "scroll": "Mausrad", "backlight": "Tasten", "left": "Linke Seite",
         "right": "Rechte Seite", "charging": "Beim Laden", "fast_charging": "Beim schnellen Laden", "fully_charged": "Voll geladen",
         "wheel": "Mausrad", "thumb_grid": "Daumentasten"}
LIGHT = {"mode": "single", "color2": "#bf5af2", "zones": {}}  # ``mode`` gilt für Atmen und Sterne: single, dual, random
ZONE_KEYS = ("effect", "color", "color2", "mode", "speed", "direction")


def zone_light(light: dict, zone: str) -> dict:
    """Was eine Zone zeigen soll: ihre eigene Wahl, sonst die des ganzen Geräts"""
    own = (light.get("zones") or {}).get(zone) or {}
    usual = {**LIGHT, **light, "color": light["logo"] if zone == "logo" else light["color"]}
    return {**usual, **{key: own[key] for key in ZONE_KEYS if key in own}}


def zone_caps(zones: tuple, names=None) -> list[dict]:
    """Zonen für die Oberfläche, nur wenn es mehrere gibt. ``names``: Effekte, wenn sie für alle gleich sind"""
    if len(zones) < 2:
        return []
    return [{"key": z["zone"], "label": ZONES.get(z["zone"], z["zone"].replace("_", " ").capitalize()),
             "effects": list(names) if names else [n for n, k in EFFECTS.items() if k in z["effects"] or n == "static" and "on" in z["effects"]]}
            for z in zones]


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
    release: int = 0  # kennt die dreiteilige Version, nach der auch Razers eigener Updater fragt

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


@dataclass(frozen=True)
class Matrix:
    """Raster der einzeln steuerbaren LEDs und die Bauform der Befehle dafür"""

    rows: int
    columns: int
    proto: str  # ext, exact (Länge genau angegeben), std, row (nur eine Reihe)
    transaction: int
    effect: str  # ext oder std: Befehl, der auf die gemalten Farben umschaltet
    effect_transaction: int
    answers: bool


@lru_cache(maxsize=1)
def matrices() -> dict[int, Matrix]:
    entries = json.loads(resources.files("desktopmanager.data").joinpath("razer_matrix.json").read_text())
    return {int(pid, 16): Matrix(*values) for pid, values in entries.items()}


@lru_cache(maxsize=1)
def places() -> dict[str, list[str]]:
    """Welche LED einer Maus zu Rad, Logo und Streifen gehört, der Reihe nach"""
    return json.loads(resources.files("desktopmanager.data").joinpath("razer_places.json").read_text())


# Reihe und erste Spalte im Raster der großen Tastaturen, dazu die HID-Codes von links nach rechts (0: keine Taste)
_CELLS = (
    (0, 1, (0x29, 0, *range(0x3A, 0x49))),
    (1, 1, (0x35, *range(0x1E, 0x28), 0x2D, 0x2E, 0x2A, 0x49, 0x4A, 0x4B, 0x53, 0x54, 0x55, 0x56)),
    (2, 1, (0x2B, 0x14, 0x1A, 0x08, 0x15, 0x17, 0x1C, 0x18, 0x0C, 0x12, 0x13, 0x2F, 0x30, 0, 0x4C, 0x4D, 0x4E, 0x5F, 0x60, 0x61, 0x57)),
    (3, 1, (0x39, 0x04, 0x16, 0x07, 0x09, 0x0A, 0x0B, 0x0D, 0x0E, 0x0F, 0x33, 0x34, 0x32, 0x28, 0, 0, 0, 0x5C, 0x5D, 0x5E)),
    (4, 1, (0xE1, 0x64, 0x1D, 0x1B, 0x06, 0x19, 0x05, 0x11, 0x10, 0x36, 0x37, 0x38, 0, 0xE5, 0, 0x52, 0, 0x59, 0x5A, 0x5B, 0x58)),
    (5, 1, (0xE0, 0xE3, 0xE2, 0, 0, 0, 0x2C, 0, 0, 0, 0xE6, 0, 0x65, 0xE4, 0x50, 0x51, 0x4F, 0, 0x62, 0x63)),
)
FULL_CELLS = {(row, first + i): zone_of(usage) for row, first, usages in _CELLS for i, usage in enumerate(usages) if usage}


def frame(transaction: int, group: int, command: int, size: int, args: bytes = b"") -> bytes:
    data = bytearray(90)
    data[1], data[5], data[6], data[7] = transaction, size, group, command
    data[8 : 8 + len(args)] = args
    data[88] = checksum(data)
    return bytes(data)


def release(data: bytes) -> str:
    """Version in der Schreibweise von Razer, zum Beispiel „3.00.01“"""
    parts = data[:3] if any(data[:3]) else data[4:7]  # je nach Chip
    return f"{parts[0]}.{parts[1]:02}.{parts[2]:02}" if any(parts) else ""


def checksum(data: bytes) -> int:
    result = 0
    for byte in data[2:88]:
        result ^= byte
    return result


class RazerDevice:
    def __init__(self, port, model: Model, sleep=time.sleep, memory: dict | None = None):
        self.port, self.model, self.sleep = port, model, sleep
        self.memory = {} if memory is None else memory  # was sich nicht auslesen lässt
        self.matrix = matrices().get(model.pid)
        self._shown: dict[int, bytes] = {}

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
        if self.model.release:
            try:
                return release(self.ask(self.model.release, 0x00, 0x87, 8))
            except RazerError:
                pass  # dann wenigstens die kurze Fassung
        transaction = self.model.fw or self.model.battery or self.model.dpi or next(
            (t for zone in self.model.zones for t in zone["effects"].values()), 0xFF)
        data = self.ask(transaction, 0x00, 0x81, 2)
        return f"{data[0]}.{data[1]}"

    def receiver_firmware(self) -> str:
        """Der Empfänger antwortet auch, wenn das Gerät am Funk schläft."""
        if self.model.link != "radio" or not self.model.release:
            return ""
        try:
            return release(self.ask(0x00, 0x00, 0x93, 8))
        except RazerError:
            return ""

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
        if self.model.bright_read == {}:
            return self.memory.get("brightness", 255)
        entries = self.model.bright if self.model.bright_read is None else (self.model.bright_read,)
        for place, entry in enumerate(entries, 1):
            try:
                return self._read_brightness(entry)
            except Asleep:
                raise
            except RazerError:
                if place == len(entries):
                    raise
        return 255

    @staticmethod
    def _any(step, entries, *args) -> None:
        """Manche Modelle lehnen einzelne Zonen ab. Erst wenn keine einzige geht, ist es ein Fehler."""
        done, problem = False, None
        for entry in entries:
            try:
                step(entry, *args)
                done = True
            except Asleep:
                raise
            except RazerError as error:
                problem = error
        if problem and not done:
            raise problem

    def _read_brightness(self, entry: dict) -> int:
        if entry["proto"] == "blade":
            return self.ask(entry["tx"], 0x0E, 0x84, 2, b"\1")[1]
        group = 0x0F if entry["proto"] == "ext" else 0x03
        store = self._store() if group == 0x0F else STORE
        return self.ask(entry["tx"], group, 0x84 if group == 0x0F else 0x83, 3, bytes([store, entry["led"]]))[2]

    def set_brightness(self, value: int) -> None:
        self._take_over()
        self._any(self._write_brightness, self.model.bright, self._store(), value)
        if self.model.bright_read == {}:
            self.memory["brightness"] = value

    def zone_brightness(self) -> dict[str, int]:
        """Helligkeit je Zone, nur wenn sich mehrere getrennt lesen lassen"""
        found = {}
        if self.model.bright_read is None and len(self.model.bright) > 1:
            for entry in self.model.bright:
                try:
                    found[entry["zone"]] = self._read_brightness(entry)
                except Asleep:
                    raise
                except RazerError:
                    pass
        return found if len(found) > 1 else {}

    def set_zone_brightness(self, zone: str, value: int) -> None:
        self._take_over()
        for entry in self.model.bright:
            if entry["zone"] == zone:
                self._write_brightness(entry, self._store(), value)

    def _write_brightness(self, entry: dict, store: int, value: int) -> None:
        if entry["proto"] == "blade":
            self.ask(entry["tx"], 0x0E, 0x04, 2, bytes([1, value]))
        elif entry["proto"] == "ext":
            self.ask(entry["tx"], 0x0F, 0x04, 3, bytes([store, entry["led"], value]))
        else:
            self.ask(entry["tx"], 0x03, 0x03, 3, bytes([STORE, entry["led"], value]))

    # ---- Farbe je LED ----

    @property
    def _full(self) -> bool:
        return bool(self.matrix and self.model.kind == "keyboard" and (self.matrix.rows, self.matrix.columns) == (6, 22)
                    and art.board(self.model.name) == "full")

    @property
    def leds(self) -> dict | None:
        """Für ``caps``: große Tastaturen mit ihren Tasten, alles andere als Raster"""
        matrix = self.matrix
        if matrix is None:
            return None
        fps = max(2, min(20, int(0.7 / ((matrix.rows + 1) * (0.002 + min(EARLY * 2, self.model.wait_us / 1e6))))))  # je Reihe ein Befehl
        found = studio.matrix_leds(matrix.rows, matrix.columns)
        if matrix.rows == 1:
            return studio.around(self.model.kind, [led[0] for led in found], fps, places().get(f"{self.model.pid:04x}"))
        if self._full:
            keys = {zone: (x, y) for zone, x, y in studio.key_leds("full")}
            found = [(FULL_CELLS[cell], *keys[FULL_CELLS[cell]]) if (cell := divmod(led - EXTRA, matrix.columns)) in FULL_CELLS
                     else (led, x - 1, y + (0.25 if cell[0] else 0)) for led, x, y in found]
        return studio.public(found, "keys" if self._full else "matrix", fps)

    def forget(self) -> None:
        self._shown = {}

    def frame(self, colors: dict[int, tuple[int, int, int]]) -> None:
        """Malt alle LEDs. Das Gerät behält das Bild nur, bis es einen Effekt bekommt oder ausgeht."""
        matrix, cells = self.matrix, FULL_CELLS if self._full else {}
        changed = {}
        for row in range(matrix.rows):
            leds = [cells.get((row, column), EXTRA + row * matrix.columns + column) for column in range(matrix.columns)]
            data = b"".join(bytes(colors.get(led, (0, 0, 0))) for led in leds)
            if self._shown.get(row) != data:
                changed[row] = data
        for row, data in changed.items():
            self._row(row, data)
        if changed:
            if matrix.effect == "ext":
                self._tell(matrix.effect_transaction, 0x0F, 0x02, 0x0C, b"\0\0\x08")
            else:
                self._tell(matrix.effect_transaction, 0x03, 0x0A, 0x02, b"\x05\0")
            self._shown.update(changed)

    def _row(self, row: int, data: bytes) -> None:
        matrix, last = self.matrix, self.matrix.columns - 1
        if matrix.proto in ("ext", "exact"):
            size = 0x47 if matrix.proto == "ext" else 5 + len(data)
            self._tell(matrix.transaction, 0x0F, 0x03, size, bytes([0, 0, row, 0, last]) + data)
        elif matrix.proto == "std":
            self._tell(matrix.transaction, 0x03, 0x0B, 0x46, bytes([0xFF, row, 0, last]) + data)
        else:
            self._tell(matrix.transaction, 0x03, 0x0C, 0x32, bytes([0, last]) + data)

    def _tell(self, transaction: int, group: int, command: int, size: int, args: bytes) -> None:
        if self.matrix.answers and self.model.wait_us / 1e6 > EARLY * 2:
            self._hurry(frame(transaction, group, command, size, args))
        elif self.matrix.answers:
            self.ask(transaction, group, command, size, args)
        else:
            self.port.set_feature(b"\0" + frame(transaction, group, command, size, args))
            self.sleep(max(0.001, self.model.wait_us / 1e6))

    def _hurry(self, request: bytes) -> None:
        """Bei Bildern zählt das Tempo: Statt die ganze Wartezeit zu schlafen, öfter nachsehen, ob der Befehl durch ist."""
        self.port.set_feature(b"\0" + request)
        for _ in range(int(3 * self.model.wait_us / 1e6 / EARLY)):
            self.sleep(EARLY)
            answer = self.port.get_feature(0, 91)[1:]
            if len(answer) >= 90 and answer[6:8] == request[6:8] and answer[0] not in (0, BUSY):
                if answer[0] == TIMEOUT:
                    raise Asleep()
                return

    @property
    def effects(self) -> list[str]:
        """Effekte, die mindestens eine Zone beherrscht."""
        names = {name for zone in self.model.zones for name in zone["effects"]}
        return [name for name, key in EFFECTS.items() if key in names or (name == "static" and "on" in names)]

    def show(self, light: dict, *, keep: bool = True) -> None:
        """``keep``: auch im Gerät speichern, damit der Effekt das Ausschalten übersteht"""
        self._take_over()
        self._any(self._show_zone, self.model.zones, light, self._store() if keep else 0)

    def _show_zone(self, zone: dict, light: dict, store: int) -> None:
        light = zone_light(light, zone["zone"])
        effect = EFFECTS[light["effect"]]
        if effect not in zone["effects"]:
            # Zonen, die den Effekt nicht kennen, zeigen die Farbe oder leuchten einfach
            effect = next((e for e in ("static", "on") if e in zone["effects"] and effect != "none"), "")
        if effect:
            self._effect(zone, effect, rgb(light["color"]), light, store)

    def _effect(self, zone: dict, effect: str, color: bytes, light: dict, store: int) -> None:
        transaction, led = zone["effects"][effect], zone["led"]
        speed = max(1, min(100, int(light["speed"])))
        fast = 4 - min(3, speed * 4 // 101)  # 1 schnell … 4 langsam
        direction = 2 if light["direction"] in (6, 7) else 1
        if light["mode"] != "single" and effect in ("breath", "starlight") and zone["proto"] in ("ext", "mouse", "std"):
            self._blend(zone, effect, color + rgb(light["color2"]) if light["mode"] == "dual" else b"", min(3, fast), store)
            return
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
            self.ask(transaction, 0x03, 0x0D, size, bytes([store, led, code]) + args)
        elif zone["proto"] == "std":
            code, args, size = {
                "none": (0x00, b"", 1), "wave": (0x01, bytes([direction]), 2),
                "reactive": (0x02, bytes([fast]) + color, 5), "breath": (0x03, b"\1" + color, 8),
                "spectrum": (0x04, b"", 1), "static": (0x06, color, 4),
                "starlight": (0x19, bytes([1, min(3, fast)]) + color, 1),
            }[effect]
            self.ask(transaction, 0x03, 0x0A, size, bytes([code]) + args)
        else:
            self._classic(transaction, led, effect, color, store)

    def _blend(self, zone: dict, effect: str, colors: bytes, fast: int, store: int) -> None:
        """Atmen und Sterne mit zwei Farben, ohne ``colors`` mit zufälligen"""
        transaction, led, kind = zone["effects"][effect], zone["led"], 2 if colors else 3
        if zone["proto"] == "ext":
            code, first, second = (0x02, 2 if colors else 0, 0) if effect == "breath" else (0x07, 0, fast)
            args = bytes([store, led, code, first, second]) + (b"\2" + colors if colors else b"")
            self.ask(transaction, 0x0F, 0x02, 12 if colors else 6, args)
        elif zone["proto"] == "mouse":
            self.ask(transaction, 0x03, 0x0D, 10, bytes([store, led, 0x03, kind]) + colors)
        elif effect == "breath":
            self.ask(transaction, 0x03, 0x0A, 8, bytes([0x03, kind]) + colors)
        else:
            self.ask(transaction, 0x03, 0x0A, 1, bytes([0x19, kind, fast]) + colors)

    @property
    def blends(self) -> bool:
        """Lassen sich Atmen oder Sterne mit zwei oder zufälligen Farben zeigen?"""
        return any(z["proto"] in ("ext", "mouse", "std") and {"breath", "starlight"} & set(z["effects"]) for z in self.model.zones)

    @property
    def zones(self) -> list[dict]:
        return zone_caps(self.model.zones)

    def _classic(self, transaction: int, led: int, effect: str, color: bytes, store: int) -> None:
        self.ask(transaction, 0x03, 0x00, 3, bytes([store, led, effect != "none"]))
        if effect in ("static", "breath"):
            self.ask(transaction, 0x03, 0x01, 5, bytes([store, led]) + color)
        code = {"static": 0x00, "breath": 0x02, "spectrum": 0x04}.get(effect)
        if code is not None:
            self.ask(transaction, 0x03, 0x02, 3, bytes([store, led, code]))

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
