"""Profile im Speicher von Logitech-Geräten (HID++ 0x8100): lesen, ändern, kopieren, zurücksetzen.

Der Speicher besteht aus Sektoren gleicher Größe, die letzten zwei Byte sind eine Prüfsumme. Sektor 0 ist das
Verzeichnis, danach folgt je Profil ein Sektor. Ab 0x0100 liegen die unveränderlichen Werksprofile. Der Aufbau ist an
einer echten G915 abgelesen, siehe docs/PROTOKOLLE.md.

Geschrieben werden nur das Verzeichnis und die Sektoren der Profile. Jede Änderung liest den Sektor, ersetzt die
betroffenen Bytes und liest danach zur Kontrolle zurück.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from .hidpp import ONBOARD, HidppDevice, HidppError
from .keys import KEYS
from .lighting import EFFECTS, effect_params, rgb

DIRECTORY, FACTORY = 0x0000, 0x0100
FORMATS = range(1, 6)  # Aufbau der Profile, bei allen gleich
MIN_SIZE = 254

RATE, DPI_DEFAULT, DPI_SHIFT, DPI = 0, 1, 2, 3
KEYS_AT, SHIFT_AT, NAME_AT, LIGHT_AT = 32, 96, 160, 208
STAGES, MAX_KEYS, NAME_LENGTH, LIGHT_SIZE = 5, 16, 24, 11
DIMMED = 2  # so viele Plätze weiter steht dasselbe Licht für die Pause

FREE = b"\xff\xff\xff\xff"
LEFT_CLICK = b"\x80\x01\x00\x01"
G_SHIFT, SELECT = 0x0B, 0x0D
FUNCTIONS = range(0x01, 0x12)


class OnboardError(ValueError):
    """Fehler mit einem Text, der so angezeigt werden kann."""


def crc(data: bytes) -> bytes:
    """CRC-16/CCITT, Startwert 0xFFFF"""
    value = 0xFFFF
    for byte in data:
        value ^= byte << 8
        for _ in range(8):
            value = (value << 1 ^ 0x1021 if value & 0x8000 else value << 1) & 0xFFFF
    return value.to_bytes(2, "big")


def sealed(data: bytes) -> bytes:
    return data[:-2] + crc(data[:-2])


def intact(data: bytes) -> bool:
    return crc(data[:-2]) == data[-2:]


# ---- Tasten ----

def action(raw: bytes) -> dict:
    """Was eine Taste tut, in der Form für die Oberfläche"""
    kind, value = raw[0], int.from_bytes(raw[2:4], "big")
    if raw == FREE or raw[:2] == b"\x80\x00":
        return {"type": "none"}
    if kind == 0x80 and raw[1] == 1:
        return {"type": "mouse", "button": value}
    if kind == 0x80 and raw[1] == 2:
        return {"type": "keys", "mods": raw[2], "usage": raw[3]}
    if kind == 0x80 and raw[1] == 3:
        return {"type": "media", "usage": value}
    if kind == 0x90:
        return {"type": "function", "code": raw[1], "data": raw[3] if raw[1] == SELECT else 0}
    return {"type": "macro" if kind >> 4 in (0, 1) else "other"}


def wire(wanted: dict) -> bytes:
    match wanted:
        case {"type": "none"}:
            return FREE
        case {"type": "mouse", "button": int(button)} if 0 < button <= 0xFFFF and button.bit_count() == 1:
            return b"\x80\x01" + button.to_bytes(2, "big")
        case {"type": "keys", "mods": int(mods), "usage": int(usage)} if 0 <= mods <= 0xFF and (usage in KEYS or not usage and mods):
            return bytes([0x80, 2, mods, usage])
        case {"type": "media", "usage": int(usage)} if 0 < usage <= 0xFFFF:
            return b"\x80\x03" + usage.to_bytes(2, "big")
        case {"type": "function", "code": int(code)} if code in FUNCTIONS:
            data = wanted.get("data", 0) if code == SELECT else 0
            if code == SELECT and data not in range(1, 17):
                raise OnboardError("Dieses Profil gibt es nicht.")
            return bytes([0x90, code, 0, data])
    raise OnboardError("Diese Belegung lässt sich nicht im Gerät speichern.")


# ---- Licht ----

def light(raw: bytes) -> dict:
    """Effekt eines Platzes. ``effect`` ist leer, wenn die App ihn nicht kennt."""
    name = next((name for name, ids in EFFECTS.items() if raw[0] in ids), "")
    data, found = raw[1:], {"effect": name, "color": "#5ac8fa", "speed": 80, "direction": 1, "level": 100}
    if raw[0] in (0x01, 0x0A, 0x0B, 0x17):
        found["color"] = "#" + data[:3].hex()
    place = {0x03: 5, 0x0A: 3, 0x15: 6, 0x16: 6}.get(raw[0])
    period = int.from_bytes(data[place : place + 2], "big") if place else data[9] << 8 | data[6] if raw[0] == 0x04 else 0
    if raw[0] in (0x0B, 0x17):
        period = 100 * int.from_bytes(data[4:6] if raw[0] == 0x0B else data[6:8], "big")
    if period:
        found["speed"] = max(1, min(100, round(1 + (20000 - period) * 99 / 19000)))
    if raw[0] in (0x04, 0x16):
        found["direction"] = data[7 if raw[0] == 0x04 else 9]
    if place := {0x03: 7, 0x04: 8, 0x0A: 6, 0x15: 8, 0x16: 8}.get(raw[0]):
        found["level"] = min(100, data[place]) or 100
    return found


def light_wire(wanted: dict, effects: dict[int, int], share: float = 1) -> bytes:
    """Ein Platz im Profil. ``share`` dunkelt ab, so wie es die Werksprofile in der Pause tun."""
    effect = next((i for i in EFFECTS.get(wanted["effect"], ()) if i in effects), None)
    if effect is None:
        raise OnboardError("Diesen Effekt kann das Gerät hier nicht.")
    if effect == 0x01:
        level = share * int(wanted["level"]) / 100 if share < 1 else 1
        color = "#" + bytes(round(c * level) for c in rgb(wanted["color"])).hex()
        return bytes([effect]) + effect_params(effect, color, 50, 1)
    data = bytearray(effect_params(effect, wanted["color"], int(wanted["speed"]), int(wanted["direction"])))
    if place := {0x03: 7, 0x04: 8, 0x0A: 6, 0x15: 8, 0x16: 8}.get(effect):
        data[place] = max(1, min(100, round(share * int(wanted["level"]))))
    return bytes([effect]) + bytes(data)


# ---- Speicher ----

@dataclass
class Slot:
    """Ein Platz für ein Profil. ``state``: own, factory (Speicher noch leer), empty (nie belegt), cleared (gelöscht), damaged"""

    number: int
    sector: int
    enabled: bool
    state: str
    data: bytes


class Memory:
    """Der Profilspeicher eines Geräts. ``guard`` hebt vor dem Schreiben auf, was dort stehen soll."""

    def __init__(self, device: HidppDevice, *, mouse: bool = False, guard: Callable[[int, bytes | None], None] = lambda *_: None):
        self.device, self.mouse, self.guard = device, mouse, guard
        info = device.call(ONBOARD, 0)
        self.count, self.factory_count, self.buttons, self.sectors = info[3], info[4], min(info[5], MAX_KEYS), info[6]
        self.size = int.from_bytes(info[7:9], "big")
        self.g_shift = info[9] & 3 == 2
        self.known = (info[0] == 1 and info[1] in FORMATS and info[2] == 1 and self.size >= MIN_SIZE
                      and 0 < self.count < self.sectors and self.factory_count > 0)
        self.blank = False  # Verzeichnis leer: Es gelten die Werksprofile
        self.slots: list[Slot] = []

    def read_sector(self, sector: int) -> bytes:
        data = b""
        while len(data) < self.size:
            at = min(len(data), self.size - 16)  # über das Ende hinaus lehnt das Gerät ab
            part = self.device.call(ONBOARD, 5, sector.to_bytes(2, "big") + at.to_bytes(2, "big"))
            data += part[len(data) - at : 16]
        return data

    def _write_sector(self, sector: int, data: bytes) -> None:
        if sector != DIRECTORY and sector not in [slot.sector for slot in self.slots] or len(data) != self.size:
            raise OnboardError("Dieser Speicherplatz gehört nicht zu einem Profil.")
        data = sealed(data)
        before = self.read_sector(sector)
        if before == data:
            return
        self.guard(sector, data)
        done = self._put(sector, data) or self._put(sector, data)
        if not done and intact(before):
            self._put(sector, before)
        self.guard(sector, None)
        if not done:
            raise OnboardError("Das Gerät hat das Profil nicht übernommen.")

    def _put(self, sector: int, data: bytes) -> bool:
        call = self.device.call
        call(ONBOARD, 6, sector.to_bytes(2, "big") + b"\0\0" + self.size.to_bytes(2, "big"))
        for at in range(0, self.size, 16):
            call(ONBOARD, 7, data[at : at + 16].ljust(16, b"\xff"))
        call(ONBOARD, 8)
        return self.read_sector(sector) == data

    def repair(self, sector: int, data: bytes) -> None:
        """Bringt zu Ende, was beim letzten Mal mitten im Schreiben abbrach. Heile Sektoren bleiben, wie sie sind."""
        if sector != DIRECTORY and not self.slots:
            self.load()
        known = sector == DIRECTORY or sector in [slot.sector for slot in self.slots]
        if known and len(data) == self.size and intact(data) and not intact(self.read_sector(sector)):
            self._write_sector(sector, data)
        self.guard(sector, None)

    def load(self) -> None:
        try:
            directory = self.read_sector(DIRECTORY)
        except HidppError:
            directory = b"\xff" * self.size  # die G305 lehnt das ab, solange nie etwas gespeichert wurde
        entries = self._entries(directory) if intact(directory) else []
        self.blank = not entries
        slots = []
        for index in range(self.count):
            if self.blank:
                slots.append(Slot(index, index + 1, index < self.factory_count, "factory", self.factory(index)))
            elif index >= len(entries):
                slots.append(Slot(index, index + 1, False, "empty", b""))
            else:
                sector, enabled = entries[index]
                data = self.read_sector(sector)
                slots.append(Slot(index, sector, enabled, self._state(data, enabled), data))
        self.slots = slots

    def refresh(self, number: int) -> None:
        """Liest nur dieses eine Profil neu."""
        slot = self.slot(number)
        if slot.state in ("own", "cleared", "damaged"):
            slot.data = self.read_sector(slot.sector)
            slot.state = self._state(slot.data, slot.enabled)

    def _state(self, data: bytes, enabled: bool) -> str:
        if not intact(data):
            return "damaged"
        return "cleared" if not enabled and data == self._cleared(data) else "own"

    def _entries(self, directory: bytes) -> list[tuple[int, bool]]:
        found = []
        for index in range(self.count):
            sector = int.from_bytes(directory[4 * index : 4 * index + 2], "big")
            if sector == 0xFFFF:
                break
            if not 0 < sector < self.sectors or sector in [s for s, _ in found]:
                raise OnboardError("Das Profilverzeichnis ist anders aufgebaut als erwartet. Es wird nicht verändert.")
            found.append((sector, bool(directory[4 * index + 2])))
        return found

    def factory(self, index: int) -> bytes:
        return self.read_sector(FACTORY + 1 + (index if index < self.factory_count else 0))

    def slot(self, number) -> Slot:
        if not isinstance(number, int) or not 0 <= number < len(self.slots):
            raise OnboardError("Dieses Profil gibt es nicht.")
        return self.slots[number]

    # ---- Ändern ----

    def _settle(self) -> None:
        """Legt aus den Werksprofilen eigene an, wenn im Speicher noch nichts steht."""
        if not self.blank:
            return
        slots = [slot for slot in self.slots if slot.number < self.factory_count]
        for slot in slots:
            if not self._unused(slot.sector) and self.read_sector(slot.sector) != sealed(slot.data):
                raise OnboardError("Im Speicher des Geräts steht etwas Unbekanntes. Es wird nicht verändert.")
        for slot in slots:
            self._write_sector(slot.sector, slot.data)
        self._write_directory({slot.sector: True for slot in slots})
        self.load()

    def _unused(self, sector: int) -> bool:
        return not self.read_sector(sector).strip(b"\xff")

    def _write_directory(self, enabled: dict[int, bool]) -> None:
        """Ändert die Schalter und hängt neue Profile an. Alles andere im Verzeichnis bleibt."""
        old = self.read_sector(DIRECTORY) if not self.blank else b"\xff" * self.size
        table = bytearray(old)
        entries = [sector for sector, _ in self._entries(old)] if not self.blank else []
        for sector, on in enabled.items():
            if sector not in entries:
                at = 4 * len(entries)
                table[at : at + 4] = sector.to_bytes(2, "big") + b"\1\xff"
                entries.append(sector)
                table[at + 4 : at + 8] = FREE
            table[4 * entries.index(sector) + 2] = on
        self._write_sector(DIRECTORY, bytes(table))

    def store(self, number: int, data: bytes) -> None:
        """Schreibt ein ganzes Profil auf einen Platz."""
        if len(data) != self.size:
            raise OnboardError("Dieses Profil passt nicht zu diesem Gerät.")
        self.slot(number)
        self._settle()
        slot = self.slot(number)
        if self.mouse and LEFT_CLICK not in self._keys(data, KEYS_AT):
            raise OnboardError("Mindestens eine Taste muss der Linksklick bleiben.")
        if slot.state != "empty":
            self._write_sector(slot.sector, data)
            if slot.state == "cleared":
                self._write_directory({slot.sector: True})
                self.load()
            slot.data, slot.state = sealed(data), "own"
        else:
            if number and self.slots[number - 1].state == "empty":
                raise OnboardError("Belege zuerst den Platz davor.")
            if slot.sector in [s.sector for s in self.slots if s is not slot] or not self._unused(slot.sector):
                raise OnboardError("Dieser Platz ist mit etwas anderem belegt, zum Beispiel mit Makros.")
            self._write_sector(slot.sector, data)
            self._write_directory({slot.sector: True})
            self.load()

    def _source(self, number: int) -> bytes:
        slot = self.slot(number)
        if slot.state in ("empty", "cleared", "damaged"):
            raise OnboardError("Hier steht kein lesbares Profil.")
        return slot.data

    def copy(self, source: int, target: int) -> None:
        self.store(target, self._source(source))

    def reset(self, number: int) -> None:
        self.store(number, self.factory(self.slot(number).number))

    def enable(self, number: int, on: bool) -> None:
        self._source(number)
        self._settle()
        slot = self.slot(number)
        if not on and not any(s.enabled for s in self.slots if s is not slot):
            raise OnboardError("Ein Profil muss eingeschaltet bleiben.")
        self._write_directory({slot.sector: on})
        self.load()

    def clear(self, number: int) -> None:
        """Löscht ein Profil: Das Gerät überspringt den Platz, Name, Tasten und Licht sind leer.

        Der Eintrag im Verzeichnis bleibt, sonst rückten die Profile dahinter auf und lägen auf anderen Tasten.
        """
        if self.slot(number).state in ("empty", "cleared"):
            raise OnboardError("Dieser Platz ist schon leer.")
        self._settle()
        slot = self.slot(number)
        if not any(s.enabled for s in self.slots if s is not slot):
            raise OnboardError("Das letzte eingeschaltete Profil lässt sich nicht löschen.")
        data = slot.data if slot.state == "own" else self.factory(number)
        self._write_directory({slot.sector: False})
        self._write_sector(slot.sector, self._cleared(data))
        self.load()

    def _cleared(self, data: bytes) -> bytes:
        """Linksklick und Profilwahl bleiben: Schaltet ein anderes Programm den Platz ein, ist das Gerät noch bedienbar."""
        empty = bytearray(data)
        for start in (KEYS_AT, SHIFT_AT):
            for at in range(start, start + 4 * MAX_KEYS, 4):
                if data[at : at + 4] != LEFT_CLICK and data[at : at + 2] != bytes([0x90, SELECT]):
                    empty[at : at + 4] = FREE
        empty[NAME_AT:LIGHT_AT] = b"\xff" * (LIGHT_AT - NAME_AT)
        for place in range(2 * DIMMED):
            start = LIGHT_AT + LIGHT_SIZE * place
            empty[start : start + LIGHT_SIZE] = bytes(LIGHT_SIZE)
        return sealed(bytes(empty))

    def edit(self, number: int, changes: dict, *, rates: list[int], snap: Callable[[int], int], zones: list[dict[int, int]]) -> None:
        """``changes`` enthält nur, was sich ändert: name, rate, dpi, keys, shift und lights je Platz."""
        self._source(number)
        self._settle()
        data = bytearray(self._source(number))
        if "name" in changes:
            text = str(changes["name"]).strip().encode("utf-16-le")[: 2 * NAME_LENGTH]
            text = text.decode("utf-16-le", "ignore").encode("utf-16-le")  # kein halbes Zeichen am Ende
            data[NAME_AT:LIGHT_AT] = text.ljust(2 * NAME_LENGTH, b"\0") if text else b"\xff" * 2 * NAME_LENGTH
        if "rate" in changes:
            if changes["rate"] not in rates:
                raise OnboardError("Diese Abtastrate kann das Gerät nicht.")
            data[RATE] = 1000 // changes["rate"]
        if "dpi" in changes:
            self._set_dpi(data, changes["dpi"], snap)
        for part, start in (("keys", KEYS_AT), ("shift", SHIFT_AT)):
            for place, wanted in changes.get(part, {}).items():
                if not 0 <= int(place) < self.buttons or part == "shift" and not self.g_shift:
                    raise OnboardError("Diese Taste gibt es nicht.")
                data[start + 4 * int(place) : start + 4 * int(place) + 4] = wire(wanted)
        for place, wanted in changes.get("lights", {}).items():
            place = int(place)
            if not 0 <= place < min(DIMMED, len(zones)):
                raise OnboardError("Dieses Licht gibt es nicht.")
            wanted = {**light(self._light(data, place)), **wanted}
            for at, share in ((place, 1), (place + DIMMED, 0.5)):
                start = LIGHT_AT + LIGHT_SIZE * at
                data[start : start + LIGHT_SIZE] = light_wire(wanted, zones[place], share)
        self.store(number, bytes(data))

    def _set_dpi(self, data: bytearray, wanted: dict, snap: Callable[[int], int]) -> None:
        stages = [snap(int(v)) for v in wanted["stages"]]
        if not 1 <= len(stages) <= STAGES or not all(0 < v < 0xFFFF for v in stages):
            raise OnboardError("Ein Profil hat eine bis fünf DPI-Stufen.")
        table = [*stages, *[0] * (STAGES - len(stages))]
        data[DPI : DPI + 2 * STAGES] = b"".join(v.to_bytes(2, "little") for v in table)
        for at, name in ((DPI_DEFAULT, "stage"), (DPI_SHIFT, "shift")):
            data[at] = max(0, min(len(stages) - 1, int(wanted.get(name, data[at]))))

    # ---- Anzeigen ----

    @staticmethod
    def _light(data: bytes, place: int) -> bytes:
        return bytes(data[LIGHT_AT + LIGHT_SIZE * place : LIGHT_AT + LIGHT_SIZE * (place + 1)])

    def _keys(self, data: bytes, start: int) -> list[bytes]:
        return [bytes(data[start + 4 * i : start + 4 * i + 4]) for i in range(self.buttons)]

    def public(self, lights: int) -> list[dict]:
        shown = []
        for slot in self.slots:
            entry = {"slot": slot.number, "sector": slot.sector if slot.state != "factory" else FACTORY + 1 + slot.number,
                     "enabled": slot.enabled, "state": "empty" if slot.state == "cleared" else slot.state, "name": ""}
            if slot.state in ("own", "factory"):
                entry |= self.describe(slot.data, lights)
            shown.append(entry)
        return shown

    def describe(self, data: bytes, lights: int) -> dict:
        raw = data[NAME_AT:LIGHT_AT]
        entry = {
            "name": "" if not raw.strip(b"\xff") else raw.decode("utf-16-le", "replace").split("\0")[0].rstrip("\uffff"),
            "rate": 1000 // max(1, data[RATE]), "keys": [action(raw) for raw in self._keys(data, KEYS_AT)],
            "shift": [action(raw) for raw in self._keys(data, SHIFT_AT)] if self.g_shift else [],
            "lights": [light(self._light(data, i)) for i in range(min(DIMMED, lights))],
        }
        if self.mouse:
            stages = [int.from_bytes(data[DPI + 2 * i : DPI + 2 * i + 2], "little") for i in range(STAGES)]
            used = next((i for i, v in enumerate(stages) if v in (0, 0xFFFF)), STAGES)
            entry["dpi"] = {"stages": stages[:used], "stage": data[DPI_DEFAULT], "shift": data[DPI_SHIFT]}
        return entry
