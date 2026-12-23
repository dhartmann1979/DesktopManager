"""Funkmäuse von Redragon, die auch ihren Akkustand melden: M690 PRO, M910-KS und M719 RGB-PRO.

Zwei Chip-Hersteller, zwei Protokolle. Beide sind im Projekt OpenMouse beschrieben und dort an echten Mäusen geprüft
(https://github.com/OpenMouse-Project/mouse-protocol). Jede Änderung wird zurückgelesen.
"""

from __future__ import annotations

import math
import time
from contextlib import suppress

from .controls import Control
from .hidpp import Battery
from .panel import Asleep, Panel, PanelWorker
from .workers import READ_ONLY, PanelError, slug

COLORS = ((1, "Farbverlauf"), (2, "Eine Farbe"), (3, "Atmen"))
REFUSED = "Die Maus hat den Wert nicht übernommen."


class RadioMouse(Panel):
    """Gemeinsam: Tasten mit festen Codes und eine feste Zahl DPI-Stufen"""

    note = "Alle Werte kommen aus der Maus."
    max_stages = 5
    fixed_stages = True
    names: tuple[tuple[str, int], ...] = ()
    actions: tuple[tuple[str, bytes], ...] = ()

    def __init__(self, port, memory: dict, *, radio: bool, sleep=time.sleep):
        super().__init__(port, memory)
        self.radio, self.sleep, self.changes = radio, sleep, {}

    @property
    def source(self):
        return self.port

    def due(self) -> float:
        return 0 if self.changes else math.inf

    def poll(self, timeout: float = 0.1) -> dict:
        data = self.port.read(timeout)
        if data:
            self.event(data)
        changes, self.changes = self.changes, {}
        return changes

    def event(self, data: bytes) -> None: ...

    def slot(self, place: int) -> bytes:
        raise NotImplementedError

    def set_slot(self, place: int, data: bytes) -> None:
        raise NotImplementedError

    def buttons(self) -> list[Control]:
        table = [data for _, data in self.actions]

        def make(name: str, place: int) -> Control:
            def read() -> int:
                now = self.slot(place)
                return table.index(now) if now in table else -1

            def write(value: int) -> None:
                if value == read():
                    return
                if value == -1:
                    raise ValueError("Diese Belegung lässt sich hier nicht aufnehmen.")
                if read() == 0 and not any(self.slot(other) == table[0] for _, other in self.names if other != place):
                    raise ValueError("Eine Taste muss Linksklick bleiben.")
                self.set_slot(place, table[value])

            return Control(f"button_{place}", "choice", "Tasten", name, read, write,
                           options=[*([i, text] for i, (text, _) in enumerate(self.actions)), [-1, "Eigene Belegung"]])

        return [make(name, place) for name, place in self.names]


LABELS = [250, 500, 800, 1000, 1200, 1500, 1750, 2000, 2250, 2400, 2750, 3000, 3200, 3500, 3750, 4000, 4500, 5000, 5500, 6000, 6500,
          7000, 7500, 8000]
RATES = {125: 1, 250: 2, 500: 3, 1000: 4}
PLACES = {1: 0x46, 2: 0x48, 3: 0x4C}  # Tempo und Helligkeit je Effekt


class M690(RadioMouse):
    """258A:002E am Kabel und 002F am Empfänger. Report 5 nimmt Befehle an, Report 8 liefert ganze Blöcke."""

    VID, CABLE, RADIO, PAGE = 0x258A, 0x002E, 0x002F, 0xFF00
    CONFIG, KEYS = 154, 88
    dpi = (250, 8000, 50)
    names = (("Linke Taste", 1), ("Rechte Taste", 2), ("Mausrad-Klick", 3), ("Seite vorn", 5), ("Seite hinten", 4), ("DPI hoch", 6),
             ("DPI runter", 7), ("Feuer-Taste", 8))
    actions = (("Linksklick", b"\x11\x01\0\0"), ("Rechtsklick", b"\x11\x02\0\0"), ("Mausrad-Klick", b"\x11\x04\0\0"), ("Zurück", b"\x11\x08\0\0"),
               ("Vorwärts", b"\x11\x10\0\0"), ("DPI hoch", b"\x41\x01\0\0"), ("DPI runter", b"\x41\x02\0\0"), ("Dreifachklick", b"\x31\x01\x32\x03"),
               ("Licht an oder aus", b"\x50\x02\0\0"), ("Aus", b"\x50\x01\0\0"), ("Nächster Titel", b"\x22\x01\0\0"), ("Voriger Titel", b"\x22\x02\0\0"),
               ("Wiedergabe/Pause", b"\x22\x08\0\0"), ("Stumm", b"\x22\x10\0\0"), ("Lauter", b"\x22\x40\0\0"), ("Leiser", b"\x22\x80\0\0"),
               ("Kopieren", b"\x21\x01\x06\0"), ("Einfügen", b"\x21\x01\x19\0"), ("Rückgängig", b"\x21\x01\x1d\0"))

    def __init__(self, port, memory: dict, *, radio: bool, sleep=time.sleep):
        super().__init__(port, memory, radio=radio, sleep=sleep)
        self.banks = (0x21, 0x22) if radio else (0x11, 0x12)
        self.labels = LABELS

    # ---- Verbindung ----

    def _ask(self, command: int) -> bytes:
        self.port.set_feature(bytes([5, command, 0, 0, 0, 0, 0, 0]))
        self.sleep(0.06)
        answer = self.port.get_feature(5, 8)
        if answer[:2] != bytes([5, command]):
            raise PanelError("Die Maus hat unerwartet geantwortet.")
        return answer

    def _block(self, command: int, length: int) -> bytearray:
        self.port.set_feature(bytes([5, command, 0, 0, 0, 0, 0, 0]))
        self.sleep(0.06)
        block = self.port.get_feature(8, 520)[:length]
        if len(block) < length or block[:2] != bytes([8, command]) or (length == self.CONFIG and block[length - 2] != 0xA5):
            raise PanelError("Die Maus hat unerwartet geantwortet.")
        return bytearray(block)

    def _awake(self) -> None:
        if self.radio and self._ask(0x80)[2] != 1:
            raise Asleep()

    def _write(self, bank: int, block: bytearray) -> None:
        self._awake()
        frame = bytearray(520)
        frame[: len(block)] = block
        frame[3] = len(block) - 8
        if bank:
            frame[len(block)] = 0xA5
        self.port.set_feature(bytes(frame))
        self.sleep(0.1)
        # Byte 3 trägt beim Schreiben die Länge und gehört nicht zu den Werten
        if self._block(self.banks[bank], len(block))[4:] != block[4:]:
            raise PanelError(REFUSED)

    def _config(self) -> bytearray:
        return self._block(self.banks[0], self.CONFIG)

    def _patch(self, places: dict[int, int]) -> None:
        block = self._config()
        for place, value in places.items():
            block[place] = value
        self._write(0, block)

    # ---- Werte ----

    def start(self) -> None:
        name = {b"2945": "M690 PRO", b"2876": "M910-KS"}.get(bytes(self._ask(0x01)[2:6]))
        self._awake()
        if name is None or self._config()[9] != 0x13:
            raise PanelError(READ_ONLY)
        self.title = f"Redragon {name}"
        if name == "M910-KS":
            self.labels = [{800: 750, 3200: 3250}.get(v, v) for v in LABELS]
        self.controls = [
            Control("rate", "choice", "Zeiger", "Abtastrate", self._rate, self._set_rate, options=[[v, f"{v} Hz"] for v in RATES]),
            *self.buttons(),
            Control("effect", "choice", "Beleuchtung", "Effekt", self._effect, lambda v: self._patch({0x45: v}), options=[[v, t] for v, t in COLORS]),
            Control("color", "color", "Beleuchtung", "Farbe", self._color, self._set_color, hint="Gilt für „Eine Farbe“."),
            Control("brightness", "range", "Beleuchtung", "Helligkeit", lambda: min(4, self._light() >> 4), lambda v: self._set_light(v << 4, 0x0F),
                    max=4, names={"0": "aus"}),
        ]

    def battery(self) -> Battery | None:
        answer = self._ask(0x90)
        if answer[2] & 1:
            self._awake()
            return Battery(answer[3], False) if answer[3] <= 100 else None
        # Am Kabel verrät die Maus nur, ob sie lädt oder voll ist
        return Battery(100, True, full=True) if answer[3] == 2 else None

    def event(self, data: bytes) -> None:
        if data[0] == 7 and len(data) > 3 and 1 <= data[3] <= 5:
            self.changes["stage"] = data[3] - 1

    def _rate(self) -> int:
        code = self._config()[0x0A] & 0x0F
        return next((hz for hz, c in RATES.items() if c == code), 1000)

    def _set_rate(self, hz: int) -> None:
        self._patch({0x0A: self._config()[0x0A] & 0xF0 | RATES[hz]})

    def stages(self) -> tuple[list[int], int]:
        block = self._config()
        return ([self.labels[min(len(self.labels), max(1, block[0x0D + 2 * i])) - 1] for i in range(5)], max(0, min(4, (block[0x0B] >> 4) - 1)))

    def set_stages(self, values: list[int], active: int) -> None:
        if len(values) != 5:
            raise ValueError("Bei dieser Maus liegt die Zahl der DPI-Stufen fest.")
        now, _ = self.stages()
        places = {0x0D + 2 * i: 1 + self.labels.index(min(self.labels, key=lambda d, new=new: abs(d - new)))
                  for i, (old, new) in enumerate(zip(now, values, strict=True)) if old != new}
        self._patch(places | {0x0B: (active + 1) << 4 | self._config()[0x0B] & 0x0F})

    def slot(self, place: int) -> bytes:
        return bytes(self._block(self.banks[1], self.KEYS)[4 + 4 * place : 8 + 4 * place])

    def set_slot(self, place: int, data: bytes) -> None:
        block = self._block(self.banks[1], self.KEYS)
        block[4 + 4 * place : 8 + 4 * place] = data
        self._write(1, block)

    def _effect(self) -> int:
        return self._config()[0x45] if self._config()[0x45] in PLACES else 1

    def _light(self) -> int:
        return self._config()[PLACES[self._effect()]]

    def _set_light(self, value: int, keep: int) -> None:
        place = PLACES[self._effect()]
        self._patch({place: value | self._config()[place] & keep})

    def _color(self) -> str:
        block = self._config()
        place = 0x66 + 3 * min(6, block[0x48] & 0x0F)
        return "#" + block[place : place + 3].hex()

    def _set_color(self, text: str) -> None:
        place = 0x66 + 3 * min(6, self._config()[0x48] & 0x0F)
        self._patch(dict(enumerate(bytes.fromhex(text[1:]), place)) | {0x45: 2})


# Abtastwerte des Sensors PAW3325 von 200 bis 5000 DPI. Darüber gilt derselbe Wert mit doppelter Auflösung.
CODES = (0x04, 0x06, 0x08, 0x0B, 0x0D, 0x0F, 0x12, 0x14, 0x16, 0x19, 0x1B, 0x1D, 0x20, 0x22, 0x24, 0x27, 0x29, 0x2B, 0x2E, 0x30, 0x32, 0x34,
         0x37, 0x39, 0x3B, 0x3E, 0x40, 0x42, 0x45, 0x47, 0x49, 0x4C, 0x4E, 0x50, 0x53, 0x55, 0x57, 0x5A, 0x5C, 0x5E, 0x61, 0x63, 0x65, 0x68,
         0x6A, 0x6C, 0x6F, 0x71, 0x73)


class M719(RadioMouse):
    """25A7:FA7E am Empfänger und FAB0 am Kabel. Pakete zu 17 Byte mit der Quersumme 0x55.

    Befehl 9 setzt die Maus auf Werkszustand. Er kommt hier bewusst nicht vor.
    """

    VID, CABLE, RADIO, PAGE = 0x25A7, 0xFAB0, 0xFA7E, 0xFF02
    HELLO, LINK, BATTERY, WRITE, READ, NOTICE = 1, 3, 4, 7, 8, 10
    TABLE = {(i + 2) * 100: (code, 0) for i, code in enumerate(CODES)} | {(i + 26) * 200: (code, 1) for i, code in enumerate(CODES[24:])}
    SPEED = (0xFF, 0xE6, 0xD2, 0xBE, 0xAA, 0x96, 0x82, 0x6E, 0x46, 0x28)
    NEON = (0x2D, 0x28, 0x23, 0x1E, 0x19, 0x13, 0x0F, 0x0A, 0x05, 0x03)
    BRIGHT = (0x19, 0x32, 0x4B, 0x64, 0x7D, 0x96, 0xAF, 0xC8, 0xE1, 0xFF)
    dpi = (200, 10000, 100)
    fixed_stages = False
    names = (("Linke Taste", 0x60), ("Rechte Taste", 0x64), ("Mausrad-Klick", 0x68), ("Seite vorn", 0x70), ("Seite hinten", 0x6C),
             ("Feuer-Taste", 0x80), ("DPI hoch", 0x88), ("DPI runter", 0x8C))
    actions = (("Linksklick", b"\1\1\0"), ("Rechtsklick", b"\1\2\0"), ("Mausrad-Klick", b"\1\4\0"), ("Zurück", b"\1\x08\0"),
               ("Vorwärts", b"\1\x10\0"), ("Dreifachklick", b"\4\x32\3"), ("Nächste DPI-Stufe", b"\2\1\0"), ("DPI hoch", b"\2\2\0"),
               ("DPI runter", b"\2\3\0"), ("Abtastrate wechseln", b"\7\0\0"), ("Licht an oder aus", b"\x08\0\0"), ("Aus", b"\0\0\0"))

    def __init__(self, port, memory: dict, *, radio: bool, answers=None, sleep=time.sleep):
        super().__init__(port, memory, radio=radio, sleep=sleep)
        self.answers = answers or port  # Antworten können über eine zweite Schnittstelle kommen

    def close(self) -> None:
        if self.answers is not self.port:
            self.answers.close()

    # ---- Verbindung ----

    @property
    def source(self):
        return self.answers

    def poll(self, timeout: float = 0.1) -> dict:
        data = self.answers.read(timeout)
        if data:
            self.event(data)
        changes, self.changes = self.changes, {}
        return changes

    def _packet(self, command: int, address: int = 0, length: int = 0, data: bytes = b"") -> bytes:
        body = (bytes([8, command, 0]) + address.to_bytes(2, "big") + bytes([length]) + data).ljust(16, b"\0")
        return body + bytes([(0x55 - sum(body)) & 0xFF])

    def _ask(self, command: int, address: int = 0, length: int = 0, data: bytes = b"") -> bytes:
        self.port.set_feature(self._packet(command, address, length, data))
        until = time.monotonic() + 0.8
        while time.monotonic() < until:
            answer = self.answers.read(0.1)
            if not answer or len(answer) < 17 or answer[0] != 9:
                continue
            if answer[1] == self.NOTICE:
                self.event(answer)
            elif answer[1] == command and sum(answer[:17]) & 0xFF == 0x55 and (command not in (self.READ, self.WRITE) or answer[3:5] == address.to_bytes(2, "big")):
                return answer
        raise Asleep()

    def _read(self, address: int, length: int) -> bytes:
        found = b""
        while len(found) < length:
            size = min(10, length - len(found))
            answer = self._ask(self.READ, address + len(found), size)
            if answer[2] or answer[5] < size:
                raise PanelError("Die Maus hat unerwartet geantwortet.")
            found += answer[6 : 6 + size]
        return found

    def _write(self, address: int, *values: int) -> None:
        """Schreibt einen Eintrag mit seiner Prüfsumme und liest ihn nach."""
        data = bytes(values) + bytes([(0x55 - sum(values)) & 0xFF])
        for attempt in range(5):
            status = self._ask(self.WRITE, address, len(data), data)[2]
            if status != 1:  # 1 heißt beschäftigt
                break
            self.sleep(0.015 * (attempt + 1))
        self.sleep(0.015)
        if self._read(address, len(data)) != data:
            raise PanelError(REFUSED)

    def _record(self, address: int, length: int) -> bytes:
        data = self._read(address, length)
        if sum(data) & 0xFF != 0x55:
            raise PanelError("Der Speicher dieser Maus ist anders aufgebaut als erwartet. Sie wird nicht verändert.")
        return data

    # ---- Werte ----

    def start(self) -> None:
        self._awake()
        with suppress(Asleep):  # Begrüßung wie beim Vorbild, nicht jeder Empfänger antwortet darauf
            self._ask(self.HELLO, length=4, data=b"\x17\x2a\x3d\x50")
        for address, length in ((0, 2), (2, 2), (4, 2), (0x0C, 4), (0xA0, 7)):
            self._record(address, length)
        self.controls = [
            Control("rate", "choice", "Zeiger", "Abtastrate", lambda: 1000 // max(1, self._read(0, 1)[0]), lambda v: self._write(0, 1000 // v),
                    options=[[v, f"{v} Hz"] for v in (125, 250, 500, 1000)]),
            *self.buttons(),
            Control("effect", "choice", "Beleuchtung", "Effekt", lambda: self._light()[0], lambda v: self._show(effect=v),
                    options=[[0, "Farbverlauf"], [2, "Eine Farbe"], [1, "Atmen"], [4, "Aus"]]),
            Control("color", "color", "Beleuchtung", "Farbe", lambda: "#" + self._light()[1].hex(), lambda v: self._show(color=bytes.fromhex(v[1:]))),
            Control("speed", "range", "Beleuchtung", "Tempo", lambda: self._light()[2], lambda v: self._show(speed=v), min=1, max=10),
            Control("brightness", "range", "Beleuchtung", "Helligkeit", lambda: self._light()[3], lambda v: self._show(bright=v), min=1, max=10),
        ]

    def _awake(self) -> None:
        if self.radio:
            answer = self._ask(self.LINK)
            if answer[2] or not (answer[6] if answer[5] == 1 else answer[5] or answer[6]):
                raise Asleep()

    def battery(self) -> Battery | None:
        self._awake()
        answer = self._ask(self.BATTERY)
        level = answer[6] & 0x7F  # in Zehnteln
        return Battery(level * 10, bool(answer[7] or answer[6] & 0x80)) if not answer[2] and answer[5] and level <= 10 else None

    def event(self, data: bytes) -> None:
        flags, stage = (data[6], data[7]) if data[0] == 9 and data[1] == self.NOTICE else (data[5], data[6]) if data[0] == 0x0A and len(data) > 6 else (0, 0)
        if flags & 1:
            self.changes["stage"] = min(4, stage & 0x0F)

    def stages(self) -> tuple[list[int], int]:
        count = max(1, min(5, self._read(2, 1)[0]))
        data = self._read(0x0C, 4 * count)
        values = [next((d for d, pair in self.TABLE.items() if pair == (data[4 * i], data[4 * i + 2])), 800) for i in range(count)]
        return values, min(count - 1, self._read(4, 1)[0])

    def set_stages(self, values: list[int], active: int) -> None:
        now, used = self.stages()
        for i, value in enumerate(values):
            if i >= len(now) or now[i] != value:
                code, wide = self.TABLE[min(self.TABLE, key=lambda d, value=value: abs(d - value))]
                self._write(0x0C + 4 * i, code, code, wide)
        if active != used and active < len(now):
            self._write(4, active)
        if len(values) != len(now):
            self._write(2, len(values))
        if active != used and active >= len(now):
            self._write(4, active)

    def slot(self, place: int) -> bytes:
        return self._read(place, 3)

    def set_slot(self, place: int, data: bytes) -> None:
        self._write(place, *data)

    def _light(self) -> tuple[int, bytes, int, int]:
        data = self._read(0xA0, 7)
        effect = data[0] if data[0] in (0, 1, 2, 4) else 4
        speeds = self.NEON if effect == 0 else self.SPEED

        def level(table: tuple[int, ...], value: int, empty: int) -> int:
            return empty if value == 0 else 1 + min(range(10), key=lambda i: abs(table[i] - value))

        return effect, data[1:4], level(speeds, data[4], 5), level(self.BRIGHT, data[5], 10)

    def _show(self, effect: int | None = None, color: bytes | None = None, speed: int | None = None, bright: int | None = None) -> None:
        now = self._light()
        effect, color = now[0] if effect is None else effect, color or now[1]
        speed, bright = speed or now[2], bright or now[3]
        if effect == 4:
            self._write(0xA0, 4, *color, 0, 0)
        else:
            self._write(0xA0, effect, *color, (self.NEON if effect == 0 else self.SPEED)[speed - 1], self.BRIGHT[bright - 1])


def worker_for(manager, node, nodes: list) -> PanelWorker | None:
    kind, radio = KINDS[node.vid, node.pid]
    report = 5 if kind is M690 else 8
    if not node.has(page=kind.PAGE, feature=report):
        return None
    extra = {}
    if kind is M719 and not node.has(input=9):
        family = [n for n in nodes if (n.vid, n.pid, n.place) == (node.vid, node.pid, node.place)]
        other = next((n for n in family if n.has(input=9)), None)
        if other is None:
            return None
        extra["answers"] = other
    return PanelWorker(manager, node, lambda port, memory: kind(port, memory, radio=radio, **{k: n.open() for k, n in extra.items()}),
                       device_id="redragon-" + slug(TITLES[kind]), vendor="redragon", kind="mouse", name=f"Redragon {TITLES[kind]}",
                       link="radio" if radio else "cable")


KINDS = {(kind.VID, pid): (kind, pid == kind.RADIO) for kind in (M690, M719) for pid in (kind.CABLE, kind.RADIO)}
TITLES = {M690: "M690 PRO", M719: "M719 RGB-PRO"}
