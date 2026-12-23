"""Kabelmäuse von Redragon mit Holtek-Chip: ein flacher Speicher hinter dem Feature-Report 2.

Aufbau und Werte sind im Projekt OpenMouse beschrieben (https://github.com/OpenMouse-Project/mouse-protocol) und dort an
echten Mäusen geprüft. Jede Änderung wird zurückgelesen. Eine offene Sitzung legt die Maus lahm, deshalb schließt
``_session`` sie immer.
"""

from __future__ import annotations

import math
import time
from contextlib import contextmanager
from dataclasses import dataclass

from .controls import Control
from .panel import Panel
from .workers import PanelError

VID, PAGE, REPORT = 0x04D9, 0xFFA0, 2
READ, WRITE, COMMIT, SESSION = 0xF2, 0xF3, 0xF1, 0xF5
PROFILE, POLL, LIFT, EFFECT = 0x2C, 0x32, 0x2A, 0x446
BASES = (0x42, 0x102, 0x1B2, 0x262, 0x312)
KEYS = (0x82, 0x142, 0x1F2, 0x2A2, 0x352)
LIGHT = 0x448
OWN = -1

# 200 bis 6200 DPI in Hunderterschritten, darüber dieselben Codes für das Doppelte
CODES = (4, 6, 9, 11, 13, 15, 18, 20, 22, 24, 27, 29, 31, 33, 36, 38, 40, 43, 45, 47, 49, 52, 54, 56, 58, 61, 63, 65, 67, 70, 72, 74, 77,
         79, 81, 83, 86, 88, 90, 92, 95, 97, 99, 102, 104, 106, 108, 111, 113, 115, 117, 120, 122, 124, 127, 129, 131, 133, 135, 138, 140)
WIDE = {(i + 2) * 100: (code, 0) for i, code in enumerate(CODES)} | {d: (CODES[d // 200 - 2], 1) for d in range(6400, 12401, 200)}
# Beim M612 zählt der Sensor anders: Code 14 bis 106, dann 54 bis 106 mit doppelter Schrittweite
M612 = {d: (14 + i, 0) if i < 93 else (i - 39, 1) for i, d in enumerate((
    500, 570, 600, 640, 680, 700, 760, 800, 830, 870, 900, 950, 980, 1000, 1060, 1100, 1140, 1170, 1200, 1250, 1300, 1330, 1360, 1400,
    1440, 1480, 1500, 1550, 1600, 1630, 1670, 1700, 1740, 1780, 1800, 1860, 1900, 1930, 1970, 2000, 2050, 2090, 2100, 2160, 2200, 2240,
    2280, 2300, 2350, 2400, 2430, 2470, 2500, 2540, 2580, 2600, 2660, 2700, 2730, 2770, 2800, 2850, 2880, 2900, 2960, 3000, 3040, 3070,
    3100, 3150, 3200, 3230, 3260, 3300, 3340, 3380, 3400, 3450, 3500, 3530, 3570, 3600, 3640, 3680, 3700, 3760, 3800, 3830, 3870, 3900,
    3950, 3990, 4000, 4100, 4180, 4250, 4330, 4400, 4480, 4560, 4630, 4700, 4780, 4860, 4940, 5000, 5100, 5160, 5240, 5300, 5400, 5470,
    5540, 5600, 5700, 5770, 5850, 5900, 6000, 6080, 6150, 6230, 6300, 6380, 6460, 6530, 6600, 6680, 6760, 6840, 6900, 7000, 7060, 7140,
    7200, 7300, 7370, 7440, 7500, 7600, 7670, 7750, 7800, 7900, 7980, 8000))}

STATIC, BREATHE, COLORS, CYCLE, WAVE, FLASH, CHASE, REACT, OFF = "Eine Farbe", "Atmen", "Atmen in vielen Farben", "Farbwechsel", "Welle", "Blinken", "Lauflicht", "Tastendruck", "Aus"
# Effekt: Betriebsart und Unterart im Lichtblock, eigene Farbe
M724_LIGHT = {STATIC: (1, 1, True), BREATHE: (2, 1, True), COLORS: (2, 3, False), CYCLE: (3, 1, False), WAVE: (5, 1, False), FLASH: (4, 1, True), OFF: (0, 0, False)}
M908_LIGHT = {STATIC: (1, 2, True), BREATHE: (1, 4, True), CYCLE: (1, 8, False), FLASH: (1, 16, False), WAVE: (2, 0, False),
              CHASE: (6, 0, False), REACT: (7, 0, False), OFF: (0, 0, False)}
# Der M612 hat einen Schalter für alle Profile und je Effekt einen eigenen Block
M612_LIGHT = {WAVE: (0x01, 0x448, False), COLORS: (0x02, 0x450, False), BREATHE: (0x04, 0x458, True), FLASH: (0x08, 0x460, True),
              STATIC: (0x10, 0x468, True), OFF: (0x20, 0, False)}

BUTTONS = (
    ("Linksklick", b"\x81"), ("Rechtsklick", b"\x82"), ("Mausrad-Klick", b"\x83"), ("Zurück", b"\x84"), ("Vorwärts", b"\x85"),
    ("Mausrad hoch", b"\x8b"), ("Mausrad runter", b"\x8c"), ("Dauerfeuer", b"\x99\x81\x03"), ("DPI-Stufe weiter", b"\x88"),
    ("DPI-Stufe hoch", b"\x8a"), ("DPI-Stufe runter", b"\x89"), ("Profil weiter", b"\x8d"), ("Profil hoch", b"\x94"), ("Profil runter", b"\x95"),
    ("Abtastrate hoch", b"\x97"), ("Abtastrate runter", b"\x98"), ("Aus", b""),
)
MEDIA = (("Wiedergabe/Pause", 0xCD), ("Nächster Titel", 0xB5), ("Voriger Titel", 0xB6), ("Lauter", 0xE9), ("Leiser", 0xEA), ("Stumm", 0xE2))
COMBOS = (("Kopieren", 1, 0x06), ("Einfügen", 1, 0x19), ("Ausschneiden", 1, 0x1B), ("Rückgängig", 1, 0x1D), ("Alles markieren", 1, 0x04))


@dataclass(frozen=True)
class Model:
    name: str
    dpi: dict
    reply: int = 0x60  # Bauart der Antwort
    light: dict | None = None
    blocks: bool = False  # Lichtblöcke wie beim M612
    speed: bool = False
    lift: bool = False
    media: bool = True
    names: tuple[str, ...] = ()
    slots: tuple[int, ...] = ()


STORM = {d: code for d, code in WIDE.items() if d <= 6200}
MODELS = {
    0xFC7A: Model("K1NG 1K (M724)", WIDE, 0x32, M724_LIGHT, speed=True, lift=True, slots=(0x00, 0x04, 0x08, 0x0C, 0x10, 0x14, 0x18, 0x28, 0x2C), names=(
        "Linke Taste", "Rechte Taste", "Mausrad-Klick", "Seite vorn", "Seite hinten", "DPI-Taste", "Profil-Taste", "Mausrad hoch", "Mausrad runter")),
    0xFC61: Model("Predator M612", M612, 0x32, M612_LIGHT, blocks=True, speed=True, media=False,
                  slots=(0x00, 0x04, 0x08, 0x0C, 0x10, 0x14, 0x18, 0x1C, 0x20, 0x28, 0x2C), names=(
                      "Linke Taste", "Rechte Taste", "Mausrad-Klick", "Feuer-Taste", "Taste 5", "Taste 6", "Taste 7", "Taste 8", "Taste 9",
                      "Mausrad hoch", "Mausrad runter")),
    0xFC5E: Model("M901 Perdition", WIDE),
    0xFC4D: Model("M908 Impact", WIDE, light=M908_LIGHT, slots=(*range(0, 0x48, 4), 0x58, 0x5C), names=(
        "Linke Taste", "Rechte Taste", "Mausrad-Klick", "Feuer-Taste", "DPI hoch", "DPI runter", *(f"Seitentaste {n}" for n in range(1, 13)),
        "Mausrad hoch", "Mausrad runter")),
    0xFC5F: Model("M808 Storm", STORM, light=M908_LIGHT | {FLASH: (1, 16, True)}),
}


class RedragonMouse(Panel):
    note = "Alle Werte kommen aus der Maus und gelten für das gewählte Profil."
    max_stages = 5
    fixed_stages = True

    def __init__(self, port, memory: dict, pid: int, sleep=time.sleep):
        super().__init__(port, memory)
        self.model, self.sleep = MODELS[pid], sleep
        values = list(self.model.dpi)
        self.dpi = (values[0], values[-1], 10 if self.model.dpi is M612 else 100)
        self.changes: dict = {}
        self.looked = -math.inf

    # ---- Speicher ----

    def _frame(self, *data: int) -> None:
        self.port.set_feature(bytes([REPORT, *data]).ljust(16, b"\0"))
        self.sleep(0.03)

    def _read(self, address: int, length: int) -> bytes:
        found = b""
        while len(found) < length:
            at, size = address + len(found), min(8, length - len(found))
            self._frame(READ, *at.to_bytes(2, "little"), size)
            answer = self.port.get_feature(REPORT, 16)
            if answer[:5] != bytes([REPORT, 0x08, at & 0xFF, self.model.reply + (at >> 8), size]) or answer[6:8] != b"\xfa\xfa":
                raise PanelError("Die Maus hat unerwartet geantwortet. Es wurde nichts geändert.")
            found += answer[8 : 8 + size]
        return found

    @contextmanager
    def _session(self):
        self._frame(SESSION, 0)
        try:
            yield
            for code in (4, 1, 2, 8, 16):
                self._frame(COMMIT, 2, code)
        finally:
            self._frame(SESSION, 1)

    def _write(self, *parts: tuple[int, bytes]) -> None:
        with self._session():
            for address, data in parts:
                self._frame(WRITE, *address.to_bytes(2, "little"), len(data), 0, 0, 0, *data)
        if any(self._read(address, len(data)) != data for address, data in parts):
            raise PanelError("Die Maus hat den Wert nicht übernommen.")

    def _patch(self, address: int, length: int, places: dict[int, int]) -> None:
        data = bytearray(self._read(address, length))
        for place, value in places.items():
            data[place] = value
        self._write((address, bytes(data)))

    # ---- Werte ----

    def start(self) -> None:
        self.profile = self._read(PROFILE, 1)[0]
        if self.profile > 4 or self._rate() is None or self._read(BASES[self.profile], 1)[0] > 4:
            raise PanelError("Der Speicher dieser Maus ist anders aufgebaut als erwartet. Sie wird nicht verändert.")
        self.controls = self._build()

    def due(self) -> float:
        return self.looked + (2 if self.watched else 60)

    def poll(self, timeout: float = 0.1) -> dict:
        super().poll(timeout)
        if time.monotonic() >= self.due():  # DPI- und Profiltaste melden sich nicht, deshalb kurz nachsehen
            self.looked = time.monotonic()
            if self.controls:
                old, self.profile = self.profile, self._read(PROFILE, 1)[0]
                values, active = self.stages()
                self.changes |= {"stages": values, "stage": active}
                if old != self.profile:
                    self.changes |= {c.key: c.read() for c in self.controls}
        changes, self.changes = self.changes, {}
        return changes

    def _rate(self) -> int | None:
        return {1: 1000, 2: 500, 4: 250, 8: 125}.get(self._read(POLL + 2 * self.profile, 1)[0])

    def stages(self) -> tuple[list[int], int]:
        base = BASES[self.profile]
        block = self._read(base, 2 + 6 * 5)
        return [self._dpi(block[3 + 6 * i], block[4 + 6 * i]) for i in range(5)], min(block[0], 4)

    def _dpi(self, code: int, wide: int) -> int:
        known = next((d for d, pair in self.model.dpi.items() if pair == (code, wide)), None)
        scale = 4000 / 106 if self.model.dpi is M612 else 400 / 9
        return known or round(code * (1 + wide) * scale / 10) * 10

    def set_stages(self, values: list[int], active: int) -> None:
        if len(values) != 5:
            raise ValueError("Bei dieser Maus liegt die Zahl der DPI-Stufen fest.")
        base, (now, used) = BASES[self.profile], self.stages()
        for i, (old, new) in enumerate(zip(now, values, strict=True)):
            if old != new:
                near = min(self.model.dpi, key=lambda d, new=new: abs(d - new))
                code, wide = self.model.dpi[near]
                self._patch(base + 2 + 6 * i, 5, {1: code, 2: wide, 3: code, 4: wide})
        if active != used:
            self._write((base, bytes([active])))

    # ---- Regler ----

    def _build(self) -> list[Control]:
        model = self.model
        found = [Control("profile", "choice", "Zeiger", "Profil", lambda: self.profile, self._switch, options=[[i, f"Profil {i + 1}"] for i in range(5)]),
                 Control("rate", "choice", "Zeiger", "Abtastrate", lambda: self._rate() or 1000,
                         lambda v: self._patch(POLL + 2 * self.profile, 2, {0: 1000 // v}), options=[[v, f"{v} Hz"] for v in (125, 250, 500, 1000)])]
        if model.lift:
            found.append(Control("lift", "choice", "Zeiger", "Abhebehöhe", lambda: min(2, self._read(LIFT, 1)[0]), lambda v: self._patch(LIFT, 2, {0: v}),
                                 options=[[0, "Niedrig"], [1, "Mittel"], [2, "Hoch"]]))
        found += [self._button(name, slot) for name, slot in zip(model.names, model.slots, strict=True)]
        if model.light:
            found += self._lights()
        return found

    def _switch(self, profile: int) -> None:
        # So wie das Programm des Herstellers: ohne Sitzung, dann einmal für das Profil und einmal für alles bestätigen
        now = self._read(PROFILE, 2)
        self._frame(WRITE, PROFILE, 0, 2, 0, 0, 0, profile, now[1])
        for code in (1, 4, 1, 2, 8, 16):
            self._frame(COMMIT, 2, code)
        self.profile = self._read(PROFILE, 1)[0]
        values, active = self.stages()
        self.changes = {c.key: c.read() for c in self.controls} | {"stages": values, "stage": active}

    def _button(self, name: str, slot: int) -> Control:
        table = [data for _, data in BUTTONS]
        names = [text for text, _ in BUTTONS]
        if self.model.media:
            names += [text for text, _ in MEDIA]
            table += [bytes([0x8E, 1, usage]) for _, usage in MEDIA]
        names += [text for text, _, _ in COMBOS]
        table += [bytes([0x8F, held, usage]) for _, held, usage in COMBOS]
        table = [data.ljust(4, b"\0") for data in table]

        def read(place: int = slot) -> int:
            data = self._read(KEYS[self.profile] + place, 4)
            return table.index(data) if data in table else OWN

        def write(value: int) -> None:
            if value == read():
                return
            if value == OWN:
                raise ValueError("Diese Belegung lässt sich hier nicht aufnehmen.")
            if value and read() == 0 and not any(read(other) == 0 for other in self.model.slots if other != slot):
                raise ValueError("Eine Taste muss Linksklick bleiben.")
            self._write((KEYS[self.profile] + slot, table[value]))

        return Control(f"button_{slot}", "choice", "Tasten", name, read, write,
                       options=[*([i, text] for i, text in enumerate(names)), [OWN, "Eigene Belegung"]])

    def _lights(self) -> list[Control]:
        effects = list(self.model.light)

        def block() -> int:
            return self.model.light[effects[mode()]][1] if self.model.blocks else LIGHT + 8 * self.profile

        def mode() -> int:
            if self.model.blocks:
                now = self._read(EFFECT, 1)[0]
                return next((i for i, e in enumerate(effects) if self.model.light[e][0] == now), len(effects) - 1)
            data = self._read(LIGHT + 8 * self.profile, 8)
            return next((i for i, e in enumerate(effects) if self.model.light[e][:2] == (data[4], data[6])), len(effects) - 1)

        def set_mode(value: int) -> None:
            first, second, _ = self.model.light[effects[value]]
            if self.model.blocks:
                self._patch(EFFECT, 2, {0: first})
                return
            data = self._read(LIGHT + 8 * self.profile, 8)
            changed = {4: first, 6: second}
            if not self.model.speed:  # M908 und M808: Tempo und letztes Byte wie im Programm des Herstellers
                changed |= {5: 0 if effects[value] in (STATIC, OFF) else data[5] or 4, 7: 2}
            self._patch(LIGHT + 8 * self.profile, 8, changed)
            self.changes |= {c.key: c.read() for c in self.controls if c.group == "Beleuchtung"}

        def change(places: dict[int, int]) -> None:
            if not block():
                raise ValueError("Das Licht ist aus. Wähle zuerst einen Effekt.")
            self._patch(block(), 8, places)

        def value(place: int, low: int, high: int) -> int:
            return max(low, min(high, self._read(block(), 8)[place])) if block() else high

        def color() -> str:
            return "#" + (self._read(block(), 4)[1:4].hex() if block() else "000000")

        def set_color(text: str) -> None:
            if not self.model.light[effects[mode()]][2]:
                raise ValueError("Dieser Effekt hat keine eigene Farbe.")
            change(dict(enumerate(bytes.fromhex(text[1:]), 1)))

        found = [Control("effect", "choice", "Beleuchtung", "Effekt", mode, set_mode, options=[[i, e] for i, e in enumerate(effects)]),
                 Control("color", "color", "Beleuchtung", "Farbe", color, set_color, hint="Gilt für Effekte mit eigener Farbe.")]
        if self.model.speed:
            found += [Control("speed", "range", "Beleuchtung", "Tempo", lambda: 9 - value(5, 1, 8), lambda v: change({5: 9 - v}), min=1, max=8),
                      Control("brightness", "range", "Beleuchtung", "Helligkeit", lambda: value(7, 1, 3), lambda v: change({7: v}), min=1, max=3)]
        return found
