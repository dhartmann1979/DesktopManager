"""Protokoll der Rapoo-Gaming-Mäuse (VT- und V-Serie, USB-Hersteller 24AE).

Es gibt drei Dialekte. Alle lesen und schreiben Speicherblöcke der Maus; Rahmen, Befehlscodes und einzelne
Kodierungen unterscheiden sich:

* ``GEN_A`` – erste 4K-Serie (12xx/44xx), Report 0xBA, Befehle 0xA4/0xA5/0xAA
* ``GEN_B`` – Teile der Revision B davon, Report 0xBA, Befehle 0xB4/0xB5/0xBA. Der Katalog nennt nur den ersten
  Versuch: Eine echte VT0 Pro 4K (24ae:1225, Firmware 2.22) steht dort als Revision B, spricht aber ``GEN_A``.
* ``N54``   – aktuelle Serie (14xx/1Bxx/46xx/4Bxx), Report 0x06, Antwort über Feature-Report 0x08

Quellen und offene Punkte stehen in docs/PROTOKOLLE.md.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from functools import lru_cache
from importlib import resources

LINK_CABLE = 0xFF
LINK_RADIO = 0xA5
STATUS_OK = 0x01
STATUS_BUSY = 0x02

PROFILE_BASE = 0x600
PROFILE_STEP = 0x400
PROFILE_COUNT = 8
ACTIVE_PROFILE = 0x010C
STAGES = 7
MAX_BLOCK = 24

RATES = {125: 0x08, 250: 0x04, 500: 0x02, 1000: 0x01, 2000: 0x84, 4000: 0x82, 8000: 0x81}
RATE_BY_CODE = {code: hz for hz, code in RATES.items()}

# Offsets im Profil. Bei den 4K-Serien liegt Profil 1 fest auf 0x600.
OFF_RATE = 0x280
OFF_LIFT = 0x284
OFF_DPI_X = 0x288
OFF_STAGE = 0x298
OFF_SENSOR = 0x2C0
OFF_DPI_Y = 0x2C8
OFF_RADIO = 0x2D8

# Tasten-Nr. der Hersteller-Kataloge -> (Offset, Name)
BUTTONS = {
    0: (0x00, "Linke Taste"), 1: (0x08, "Rechte Taste"), 2: (0x04, "Mausrad-Klick"),
    7: (0x14, "Vorwärts"), 8: (0x18, "Zurück"), 5: (0x0C, "DPI +"), 6: (0x10, "DPI −"),
    11: (0x24, "Rad hoch"), 12: (0x28, "Rad runter"), 13: (0x34, "Taste unten"),
}
WHEEL = (11, 12)
LEFT_CLICK = bytes([0x03, 0x00, 0x01, 0x00])
KNOWN_ACTIONS = {0x00, 0x02, 0x03, 0x04, 0x05, 0x07, 0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0xFF}

KEY_SCAN = {3: 1000, 4: 2000, 5: 4000, 6: 8000}
HALF_MS_STEPS = {0x01: 0.5, 0x02: 1, 0x04: 2, 0x08: 4, 0x10: 8, 0x18: 12, 0x20: 16}


class RapooError(Exception):
    """Fehler mit einem Text, der so angezeigt werden kann."""


class Asleep(RapooError):
    def __init__(self):
        super().__init__("Die Maus schläft. Bewege sie kurz und versuche es noch einmal.")


@dataclass(frozen=True)
class Dialect:
    name: str
    report: int
    size: int  # Länge mit Report-ID
    read: int
    write: int
    battery: int | None
    firmware: int


GEN_A = Dialect("A", 0xBA, 32, 0xA4, 0xA5, 0xAA, 0xA3)
GEN_B = Dialect("B", 0xBA, 32, 0xB4, 0xB5, 0xBA, 0xB3)
N54 = Dialect("N54", 0x06, 33, 0xA4, 0xA5, None, 0xA3)


@dataclass(frozen=True)
class Model:
    name: str
    family: str
    cable: bool
    pid: int
    rev_b: bool
    dpi: tuple[int, ...]
    max_hz: int
    buttons: tuple[int, ...]
    sensor: str

    @property
    def dialect(self) -> Dialect:
        if self.family == "nordic54":
            return N54
        return GEN_B if self.rev_b or self.family == "nordic52" else GEN_A

    @property
    def configurable(self) -> bool:
        return self.family in ("realtek", "nordic52", "nordic54")

    @property
    def rates(self) -> list[int]:
        return [hz for hz in RATES if hz <= self.max_hz]

    @property
    def lift_base(self) -> float:
        return 0.7 if self.family == "nordic54" and self.sensor != "PAW3398" else 1.0

    def snap_dpi(self, value: int) -> int:
        low, high, step, *coarse = self.dpi
        if coarse and value >= coarse[0]:
            step = coarse[1]
        return max(low, min(high, round(value / step) * step))


@lru_cache(maxsize=1)
def _catalog() -> list[dict]:
    return json.loads(resources.files("desktopmanager.data").joinpath("rapoo_models.json").read_text())


@lru_cache(maxsize=64)
def find_model(pid: int) -> Model | None:
    for entry in _catalog():
        for cable, key in ((True, "wired"), (False, "wireless")):
            if pid and entry[key] == pid:
                return Model(
                    name=entry["name"], family=entry["family"], cable=cable, pid=pid, rev_b=entry["rev_b"],
                    dpi=tuple(entry["dpi"]), max_hz=entry["max_hz"][0 if cable else 1],
                    buttons=tuple(entry["buttons"]), sensor=entry["sensor"],
                )
    return None


def unknown_model(pid: int, name: str) -> Model:
    """Für Geräte außerhalb des Katalogs: Akkumeldungen lesen, nie etwas senden."""
    return Model(name=name, family="other", cable=False, pid=pid, rev_b=False, dpi=(), max_hz=0, buttons=(), sensor="")


@dataclass(frozen=True)
class Battery:
    percent: int
    charging: bool


@dataclass(frozen=True)
class Status:
    """Was die Maus von sich aus meldet."""

    battery: Battery | None = None
    asleep: bool = False
    changed: bool = False  # Einstellungen könnten sich geändert haben (DPI-Taste, Profil)
    profile: int | None = None


def parse_status(raw: bytes) -> Status | None:
    if len(raw) >= 7 and raw[0] == 0xBB:
        if raw[3] == 0:
            return Status(asleep=True)
        return Status(Battery(min(raw[6], 100), raw[5] > 1))
    if len(raw) >= 2 and raw[0] == 0xBD:
        return Status(changed=True)
    if len(raw) >= 13 and raw[0] == 0x07:
        # Byte 7 (Ladezustand) deuten die Quellen verschieden, das Kabel in Byte 1 ist eindeutig.
        cable = raw[1] & 0x0F == 2
        return Status(Battery(min(raw[8], 100), cable and raw[8] < 100), profile=raw[12])
    return None


class RapooMouse:
    """Lesen und Schreiben einer geöffneten Maus. ``port`` ist ein HidrawPort oder ein Simulator."""

    def __init__(self, port, model: Model, sleep=time.sleep):
        self.port = port
        self.model = model
        self.dialect = model.dialect
        self.link = LINK_CABLE if model.cable else LINK_RADIO
        self.profile = 0
        self._sleep = sleep
        self._vetted = False
        self.seen = b""  # Leistungsblock beim letzten vollständigen Lesen

    # ---- Transport ----

    def _fetch(self) -> bytes:
        if self.dialect is N54:
            raw = self.port.get_feature(0x08, 33)
            return raw[1:] if raw[:1] == b"\x08" else raw
        raw = self.port.get_input(0xBA, 33)
        return raw[1:] if raw[:1] == b"\xba" else raw

    def _send(self, link: int, command: int, args: bytes) -> None:
        frame = bytes([self.dialect.report, link, command]) + args
        frame = frame.ljust(self.dialect.size, b"\0")
        self.port.write(frame) if self.dialect is N54 else self.port.set_output(frame)

    def _exchange(self, command: int, args: bytes = b"", *, need: int = 3, tries: int = 6) -> bytes:
        """Schickt einen Befehl und liefert die Antwort ab dem Statusbyte.

        Der Empfänger verschluckt Rahmen, ohne das zu melden; im Puffer steht dann noch die alte Antwort. Sicher
        neu ist eine Antwort nur, wenn vorher „beschäftigt“ zu sehen war. Sonst müssen drei Anläufe hintereinander
        dasselbe liefern. Eine Antwort unter ``need`` Bytes zählt nicht.
        """
        with self.port.exclusive():
            return self._ask(command, args, need, tries)

    def _ask(self, command: int, args: bytes, need: int, tries: int) -> bytes:
        window = 0.03 if self.model.cable else 0.12
        candidate, agreed, rejected = None, 0, 0
        for _ in range(tries):
            self._send(self.link, command, args)
            busy = False
            waited, limit = 0.0, window
            reply = b""
            while waited < limit:
                pause = 0.003 if waited < 0.03 else 0.01
                self._sleep(pause)
                waited += pause
                reply = self._fetch()
                reply = reply if len(reply) >= need or reply[:1] == b"\x02" else b""
                status = reply[0] if reply else 0
                if status == STATUS_BUSY and not busy:
                    busy, limit = True, 0.6
                elif status == STATUS_OK and busy:
                    return reply
            if busy:
                raise Asleep()
            if not reply or reply[0] != STATUS_OK:
                rejected += 1
                if rejected >= 3:
                    raise RapooError("Die Maus kennt diesen Befehl nicht oder antwortet nicht.")
                continue
            agreed = agreed + 1 if reply == candidate else 1
            candidate = reply
            if agreed >= 3:
                return reply
        raise RapooError("Die Funkverbindung zur Maus ist gerade zu schlecht.")

    def read_memory(self, address: int, length: int) -> bytes:
        data = b""
        while len(data) < length:
            count = min(MAX_BLOCK, length - len(data))
            args = bytes([count]) + (address + len(data)).to_bytes(4, "little")
            data += self._exchange(self.dialect.read, args, need=5)[4 : 4 + count]
        return data

    def write_memory(self, address: int, data: bytes) -> None:
        """Schreibt nur bei Änderung und prüft durch Zurücklesen."""
        if not self._vetted:
            raise RapooError("Diese Maus wurde noch nicht geprüft, deshalb wird nichts geschrieben.")
        if self.read_memory(address, len(data)) == data:
            return
        args = bytes([len(data)]) + address.to_bytes(4, "little") + data
        for _ in range(2):
            self._exchange(self.dialect.write, args, need=1)
            if self.read_memory(address, len(data)) == data:
                return
        raise RapooError("Die Maus hat die Einstellung nicht übernommen.")

    # ---- Lesen ----

    @property
    def base(self) -> int:
        return PROFILE_BASE + PROFILE_STEP * self.profile

    def detect(self) -> None:
        """Stellt bei der 4K-Serie die Befehlsgeneration fest. Nutzt dafür nur Leseanfragen."""
        if self.dialect is N54:
            return
        first = self.dialect
        for dialect in (first, GEN_A if first is GEN_B else GEN_B):
            self.dialect = dialect
            try:
                reply = self._exchange(dialect.battery)
            except Asleep:
                self.dialect = first
                raise
            except RapooError:
                continue
            if reply[1] in (1, 2, 3) and reply[2] <= 100:
                return
        self.dialect = first
        raise RapooError("Diese Maus spricht ein unbekanntes Protokoll.")

    def battery(self) -> Battery | None:
        """Akku per Anfrage. Die N54-Serie meldet ihn nur von sich aus (alle 3 Sekunden)."""
        if self.dialect.battery is None:
            return None
        reply = self._exchange(self.dialect.battery)
        return Battery(min(reply[2], 100), reply[1] > 1)

    def firmware(self) -> str:
        reply = self._exchange(self.dialect.firmware, b"\0" if self.dialect is N54 else b"")
        value = int.from_bytes(reply[1:3] if self.dialect is N54 else reply[1:5], "little")
        return f"{value // 100}.{value % 100:02d}" if 0 < value < 100_000 else ""

    def read_settings(self) -> dict:
        if self.dialect is N54:
            self.profile = self.read_memory(ACTIVE_PROFILE, 1)[0] % PROFILE_COUNT
        image = self._image()
        self._check(*image)
        self._vetted, self.seen = True, image[0]
        return self._decode(*image)

    def performance(self) -> bytes:
        """Der Block mit Abtastrate, DPI-Tabelle und aktiver Stufe, also allem, was sich per Taste ändern lässt"""
        return self.read_memory(self.base + OFF_RATE, 0x1C)

    def _image(self) -> tuple[bytes, bytes, bytes, bytes]:
        return (
            self.read_memory(self.base + OFF_RATE, 0x1C),
            self.read_memory(self.base + OFF_SENSOR, 0x18),
            self.read_memory(self.base, 56),
            self.read_memory(self.base + OFF_RADIO, 4) if self.dialect is N54 else b"",
        )

    def _check(self, perf: bytes, sensor: bytes, buttons: bytes, _radio: bytes) -> None:
        """Passt der Speicherinhalt zur bekannten Aufteilung? Sonst wird nie geschrieben."""
        low, high = self.model.dpi[:2]
        count = perf[0x16] + 1
        rate = perf[self._rate_offset]
        stages = _words(perf[8:22])[:count] + _words(sensor[8:22])[:count]
        plausible = (
            rate in RATE_BY_CODE and count <= STAGES and perf[0x18] < count and 1 <= perf[4] <= 11
            and all(low <= dpi <= high for dpi in stages)
            and all(buttons[BUTTONS[b][0]] in KNOWN_ACTIONS for b in self.model.buttons)
        )
        if not plausible:
            raise RapooError("Der Speicher dieser Maus ist anders aufgebaut als erwartet. Sie wird nicht verändert.")

    @property
    def _rate_offset(self) -> int:
        """Die 4K-Serie hält getrennte Abtastraten für Funk (0) und Kabel (2)."""
        return 2 if self.model.cable and self.dialect is not N54 else 0

    def _decode(self, perf: bytes, sensor: bytes, buttons: bytes, radio: bytes) -> dict:
        flags = sensor[3] if self.dialect is N54 else ~sensor[3]
        settings = {
            "rate": RATE_BY_CODE[perf[self._rate_offset]],
            "stages": _words(perf[8:22]),
            "stage_count": perf[0x16] + 1,
            "stage": perf[0x18],
            "lift": perf[4],
            "motion_sync": perf[5] == 1,
            "debounce_down": self._debounce(sensor[0]),
            "debounce_up": self._debounce(sensor[1]),
            "sleep": sensor[2],
            "angle_snap": bool(flags & 1),
            "ripple": bool(flags & 2),
            "angle": int.from_bytes(sensor[4:5], signed=True),
            "glass": sensor[5] == 1,
            "buttons": {str(b): list(self._from_wire(buttons[o : o + 4]))
                        for b in self.model.buttons for o in (BUTTONS[b][0],)},
            "profile": self.profile,
            "battery_light": bool(radio[1] if radio else sensor[6]),
        }
        if radio:
            settings |= {"radio_boost": radio[0] == 1, "key_scan": KEY_SCAN.get(perf[1], 1000)}
        return settings

    # ---- Schreiben ----

    def apply(self, key: str, value) -> None:
        handler = getattr(self, f"_set_{key}", None)
        if handler is None:
            raise RapooError(f"Unbekannte Einstellung: {key}")
        handler(value)

    def _patch(self, offset: int, length: int, changes: dict[int, int]) -> None:
        """Liest einen Block, ändert einzelne Bytes und schreibt ihn zurück. Unbekannte Bytes bleiben erhalten."""
        block = bytearray(self.read_memory(self.base + offset, length))
        for index, value in changes.items():
            block[index] = value & 0xFF
        self.write_memory(self.base + offset, bytes(block))

    def _set_rate(self, hz: int) -> None:
        if hz not in self.model.rates:
            raise RapooError(f"{hz} Hz unterstützt diese Maus auf diesem Weg nicht.")
        self._patch(OFF_RATE, 4, {self._rate_offset: RATES[hz]})

    def _set_dpi(self, value: dict) -> None:
        stages = [self.model.snap_dpi(int(v)) for v in value["stages"]]
        count = _ranged(value["stage_count"], 1, STAGES)
        if len(stages) != STAGES:
            raise RapooError("Es müssen sieben DPI-Stufen sein.")
        stage = min(_ranged(value["stage"], 0, STAGES - 1), count - 1)
        table = b"".join(v.to_bytes(2, "little") for v in stages)
        # Die aktive Stufe muss es jederzeit geben, auch wenn die Maus zwischendurch einschläft
        early = stage <= self.read_memory(self.base + OFF_DPI_X, 16)[14]
        if early:
            self._patch(OFF_STAGE, 4, {0: stage})
        self._patch(OFF_DPI_X, 16, {**dict(enumerate(table)), 14: count - 1})
        # Bei GEN_A steht hinter der zweiten Tabelle keine Anzahl, an echter Hardware ist das Byte 0
        self._patch(OFF_DPI_Y, 16, dict(enumerate(table)) | ({} if self.dialect is GEN_A else {14: count - 1}))
        if not early:
            self._patch(OFF_STAGE, 4, {0: stage})

    def _set_stage(self, index: int) -> None:
        count = self.read_memory(self.base + OFF_DPI_X, 16)[14] + 1
        self._patch(OFF_STAGE, 4, {0: _ranged(index, 0, count - 1)})

    def _set_lift(self, step: int) -> None:
        self._patch(OFF_LIFT, 4, {0: _ranged(step, 1, 11)})

    def _set_motion_sync(self, on: bool) -> None:
        self._patch(OFF_LIFT, 4, {1: int(bool(on))})

    def _set_debounce_down(self, ms: float) -> None:
        self._patch(OFF_SENSOR, 4, {0: self._debounce_code(ms)})

    def _set_debounce_up(self, ms: float) -> None:
        self._patch(OFF_SENSOR, 4, {1: self._debounce_code(ms)})

    def _set_sleep(self, minutes: int) -> None:
        self._patch(OFF_SENSOR, 4, {2: _ranged(minutes, 2, 120)})

    def _set_angle_snap(self, on: bool) -> None:
        self._flag(1, on)

    def _set_ripple(self, on: bool) -> None:
        self._flag(2, on)

    def _flag(self, bit: int, on: bool) -> None:
        current = self.read_memory(self.base + OFF_SENSOR, 4)[3]
        stored = bool(on) if self.dialect is N54 else not on  # 4K-Serie speichert „aus“-Bits
        self._patch(OFF_SENSOR, 4, {3: current | bit if stored else current & ~bit})

    def _set_angle(self, degrees: int) -> None:
        self._patch(OFF_SENSOR + 4, 4, {0: _ranged(degrees, -30, 30)})

    def _set_glass(self, on: bool) -> None:
        self._patch(OFF_SENSOR + 4, 4, {1: int(bool(on))})

    def _set_battery_light(self, on: bool) -> None:
        if self.dialect is N54:
            self._patch(OFF_RADIO, 4, {1: int(bool(on))})
        else:
            self._patch(OFF_SENSOR + 4, 4, {2: int(bool(on))})

    def _set_radio_boost(self, on: bool) -> None:
        self._only_n54()
        self._patch(OFF_RADIO, 4, {0: int(bool(on))})

    def _set_key_scan(self, hz: int) -> None:
        self._only_n54()
        codes = {rate: code for code, rate in KEY_SCAN.items()}
        if hz not in codes:
            raise RapooError(f"{hz} Hz Tastenabfrage gibt es nicht.")
        self._patch(OFF_RATE, 4, {1: codes[hz]})

    def _only_n54(self) -> None:
        if self.dialect is not N54:
            raise RapooError("Diese Einstellung hat nur die aktuelle VT-Serie.")

    def _set_buttons(self, mapping: dict[str, list[int]]) -> None:
        table = bytearray(self.read_memory(self.base, 56))
        wanted: dict[int, bytes] = {}
        for key, action in mapping.items():
            button, data = int(key), bytes(action)
            if button not in self.model.buttons or len(data) != 4 or data[0] not in KNOWN_ACTIONS:
                raise RapooError("Ungültige Tastenbelegung.")
            if button in WHEEL and data[0] not in (0xFF, 0x0B, 0x0C) and self.dialect is N54:
                raise RapooError("Das Mausrad lässt sich bei dieser Maus nicht umbelegen.")
            offset = BUTTONS[button][0]
            wire = self._to_wire(data)
            if table[offset : offset + 4] != wire:
                wanted[offset] = wire
                table[offset : offset + 4] = wire
        clickable = [BUTTONS[b][0] for b in self.model.buttons if b not in WHEEL]
        if not any(table[o : o + 4] == LEFT_CLICK for o in clickable):
            raise RapooError("Mindestens eine Taste muss der Linksklick bleiben.")
        # Neuer Linksklick zuerst, damit die Maus zu keinem Zeitpunkt ohne einen dasteht.
        for offset, wire in sorted(wanted.items(), key=lambda item: item[1] != LEFT_CLICK):
            self.write_memory(self.base + offset, wire)

    def _set_profile(self, index: int) -> None:
        self._only_n54()
        index = _ranged(index, 0, PROFILE_COUNT - 1)
        self.write_memory(ACTIVE_PROFILE, bytes([index, index]))
        self.profile = index

    # ---- Kodierungen ----

    def _debounce(self, raw: int) -> float:
        if self.dialect is N54:
            return raw
        if self.dialect is GEN_B:
            return max(raw - 2, 0)
        return HALF_MS_STEPS[min(HALF_MS_STEPS, key=lambda step: abs(step - raw))]

    def debounce_choices(self) -> list[float]:
        return list(HALF_MS_STEPS.values()) if self.dialect is GEN_A else [0, 1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 24, 32]

    def _debounce_code(self, ms: float) -> int:
        if self.dialect is GEN_A:
            return min(HALF_MS_STEPS, key=lambda step: abs(HALF_MS_STEPS[step] - ms))
        return _ranged(ms, 0, 32) + (2 if self.dialect is GEN_B else 0)

    def _from_wire(self, raw: bytes) -> bytes:
        """N54 speichert Tastenkürzel anders; nach außen gilt immer ``02 00 mod taste``."""
        if self.dialect is N54:
            if raw[0] == 0x02 and raw[1] and not raw[3]:
                return bytes([0x02, 0, raw[2], raw[1]])
            if raw[0] == 0x0D and raw[1] and not raw[2] and not raw[3]:
                return bytes([0x02, 0, 0, raw[1]])
        return bytes(raw)

    def _to_wire(self, action: bytes) -> bytes:
        if self.dialect is N54 and action[0] == 0x02 and not action[1] and action[3]:
            return bytes([0x02, action[3], action[2], 0]) if action[2] else bytes([0x0D, action[3], 0, 0])
        return action


def _words(data: bytes) -> list[int]:
    return [int.from_bytes(data[i : i + 2], "little") for i in range(0, len(data) - 1, 2)]


def _ranged(value, low: int, high: int) -> int:
    value = int(value)
    if not low <= value <= high:
        raise RapooError(f"{value} liegt außerhalb von {low} bis {high}.")
    return value
