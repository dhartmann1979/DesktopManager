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
from dataclasses import dataclass, field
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
# Seitenrad. Welcher Speicherplatz zu welcher Richtung gehört, nennt keine Quelle. Das findet erst die geführte Prüfung
# an der Maus heraus; bis dahin fasst die App diese vier Plätze nicht an.
SIDE_WHEEL = {9: "Seitenrad hoch", 10: "Seitenrad runter"}
SIDE_SLOTS = (7, 8, 11, 12)
# F13 bis F16. 11 und 12 sind die wahrscheinlichsten Plätze; F13 öffnet auf manchem Desktop die Einstellungen.
SIDE_KEYS = dict(zip(SIDE_SLOTS, range(0x68, 0x6C)))
HIDDEN = (6,)  # bei Mäusen mit Seitenrad keine Taste, der Platz muss aber lesbar aussehen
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
    side_wheel: bool = False
    names: dict[str, str] = field(default_factory=dict, hash=False)

    def label(self, button: int) -> str:
        return self.names.get(str(button)) or SIDE_WHEEL.get(button) or BUTTONS[button][1]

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
                    side_wheel=entry.get("side_wheel", False), names=entry.get("names", {}),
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
        self.side: dict[int, int] = {}  # 9 und 10 -> Speicherplatz, erst nach bestandener Prüfung

    @property
    def buttons(self) -> tuple[int, ...]:
        """Alles, was sich gerade belegen lässt. Die Unterseite steht zuletzt."""
        if not self.side:
            return self.model.buttons
        top = tuple(b for b in self.model.buttons if b != 13)
        return top + tuple(self.side) + self.model.buttons[len(top):]

    def _offset(self, button: int) -> int:
        return 4 * self.side[button] if button in self.side else BUTTONS[button][0]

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
        try:
            self._check(*image)
        except RapooError:
            self._vetted = False
            raise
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
            and all(buttons[self._offset(b)] in KNOWN_ACTIONS
                    for b in self.buttons + (HIDDEN if self.model.side_wheel else ()))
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
                        for b in self.buttons for o in (self._offset(b),)},
            "profile": self.profile,
            "battery_light": bool(radio[1] if radio else sensor[6]),
        }
        if self.dialect is not N54:  # zwei Abtastraten: Welche ist das hier?
            settings["rate_link"] = "cable" if self._rate_offset else "radio"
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
            if button not in self.buttons or len(data) != 4 or data[0] not in KNOWN_ACTIONS:
                raise RapooError("Ungültige Tastenbelegung.")
            if button in WHEEL and data[0] not in (0xFF, 0x0B, 0x0C) and self.dialect is N54:
                raise RapooError("Das Mausrad lässt sich bei dieser Maus nicht umbelegen.")
            offset = self._offset(button)
            wire = self._to_wire(data)
            if table[offset : offset + 4] != wire:
                wanted[offset] = wire
                table[offset : offset + 4] = wire
        clickable = [self._offset(b) for b in self.buttons if b not in WHEEL and b not in SIDE_WHEEL]
        if not any(table[o : o + 4] == LEFT_CLICK for o in clickable):
            raise RapooError("Mindestens eine Taste muss der Linksklick bleiben.")
        # Neuer Linksklick zuerst, damit die Maus zu keinem Zeitpunkt ohne einen dasteht.
        for offset, wire in sorted(wanted.items(), key=lambda item: item[1] != LEFT_CLICK):
            self.write_memory(self.base + offset, wire)

    # ---- Seitenrad ----

    def side_bytes(self) -> dict[int, bytes]:
        """Was in den vier fraglichen Plätzen steht"""
        table = self.read_memory(self.base, 56)
        return {slot: table[4 * slot : 4 * slot + 4] for slot in SIDE_SLOTS}

    def write_side(self, slot: int, data: bytes) -> None:
        """Der einzige Weg, auf dem die Prüfung schreibt"""
        if not self.model.side_wheel or slot not in SIDE_SLOTS or len(data) != 4 or data[0] not in KNOWN_ACTIONS:
            raise RapooError("Dieser Speicherplatz gehört nicht zum Seitenrad.")
        self.write_memory(self.base + 4 * slot, data)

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


def side_key(slot: int) -> bytes:
    """Die Testtaste eines Platzes"""
    return bytes([0x02, 0, 0, SIDE_KEYS[slot]])


def side_places(stored) -> dict[int, int]:
    """Das gespeicherte Prüfergebnis als {9: Platz, 10: Platz}, leer bei allem, was die Prüfung nie schreiben würde"""
    if not isinstance(stored, dict):
        return {}
    up, down = stored.get("up"), stored.get("down")
    return {9: up, 10: down} if up in SIDE_SLOTS and down in SIDE_SLOTS and up != down else {}


def side_saved(stored: dict) -> dict[int, bytes]:
    """Die brauchbaren Einträge eines Merkzettels als {Platz: vier Bytes}"""
    found = {}
    for slot in SIDE_SLOTS:
        try:
            data = bytes.fromhex(stored[str(slot)])
        except (KeyError, TypeError, ValueError):
            continue
        if len(data) == 4 and data[0] in KNOWN_ACTIONS:
            found[slot] = data
    return found


# ---- Tastaturmeldungen ----

@dataclass(frozen=True)
class KeyField:
    """Ein Feld mit Tasten in einem Report: ``start`` in Bit nach der Report-ID"""

    start: int
    size: int
    count: int
    first: int  # HID-Code des ersten Bits, bei Listen der Code zum Wert 0
    listed: bool  # Liste gedrückter Codes statt eines Bits je Taste


def key_fields(descriptor: bytes) -> tuple[bool, dict[int, list[KeyField]]]:
    """Wo im Report Tasten stehen: (Reports tragen eine ID, {Report-ID: Felder})"""
    fields: dict[int, list[KeyField]] = {}
    used: dict[int, int] = {}
    now = {0x04: 0, 0x14: 0, 0x74: 0, 0x84: 0, 0x94: 0}  # Usage Page, Minimum, Größe, Report-ID, Anzahl
    stack, usages, first, numbered, pos = [], [], None, False, 0
    while pos < len(descriptor):
        prefix = descriptor[pos]
        if prefix == 0xFE:
            pos += 3 + (descriptor[pos + 1] if pos + 1 < len(descriptor) else 0)
            continue
        size = (0, 1, 2, 4)[prefix & 3]
        value = int.from_bytes(descriptor[pos + 1 : pos + 1 + size], "little")
        pos += 1 + size
        tag = prefix & 0xFC
        if tag in now:
            now[tag] = value
            numbered = numbered or tag == 0x84
        elif tag == 0xA4:
            stack.append(dict(now))
        elif tag == 0xB4 and stack:
            now = stack.pop()
        elif tag == 0x08:
            usages.append(value)
        elif tag == 0x18:
            first = value
        elif tag in (0x80, 0x90, 0xB0, 0xA0, 0xC0):
            if tag == 0x80:
                start = used.get(now[0x84], 0)
                used[now[0x84]] = start + now[0x74] * now[0x94]
                code = first if first is not None else usages[0] if usages else 0
                page = code >> 16 or now[0x04]
                if page == 7 and not value & 1 and 0 < now[0x74] <= 16 and now[0x94] <= 1024:
                    listed = not value & 2
                    code = (code & 0xFFFF) - (now[0x14] if listed else 0)
                    fields.setdefault(now[0x84], []).append(KeyField(start, now[0x74], now[0x94], code, listed))
            usages, first = [], None
    return numbered, fields


class KeyReports:
    """Liest gedrückte Tasten aus den Meldungen eines Knotens. Mausbewegungen dürfen nie als Taste gelten."""

    def __init__(self, descriptor: bytes = b"", keyboard_ids=frozenset()):
        self.numbered, self.fields = key_fields(descriptor)
        if not descriptor and keyboard_ids:  # ohne Beschreibung: das übliche Format mit sechs Tasten
            self.numbered = keyboard_ids != {0}
            self.fields = {number: [KeyField(16, 8, 6, 0, True)] for number in keyboard_ids}

    def pressed(self, raw: bytes) -> tuple[int, set[int]] | None:
        """(Report-ID, gedrückte Tasten) oder None, wenn die Meldung keine von einer Tastatur ist"""
        number = raw[0] if raw and self.numbered else 0
        if not raw or number not in self.fields:
            return None
        body = raw[1:] if self.numbered else raw
        bits, length = int.from_bytes(body, "little"), 8 * len(body)
        keys = set()
        for part in self.fields[number]:
            for index in range(part.count):
                at = part.start + index * part.size
                if at + part.size > length:
                    break
                value = bits >> at & (1 << part.size) - 1
                if value:
                    keys.add(part.first + (value if part.listed else index))
        return number, keys


def _words(data: bytes) -> list[int]:
    return [int.from_bytes(data[i : i + 2], "little") for i in range(0, len(data) - 1, 2)]


def _ranged(value, low: int, high: int) -> int:
    value = int(value)
    if not low <= value <= high:
        raise RapooError(f"{value} liegt außerhalb von {low} bis {high}.")
    return value
