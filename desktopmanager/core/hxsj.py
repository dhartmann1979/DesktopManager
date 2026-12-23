"""HXSJ X600, auch verkauft als Philips SPK9304.

Protokoll nach https://github.com/F1tixx/x600-linux-config und https://github.com/jdev082/spmctrl (beide MIT).
Die Maus gibt ihren Speicher von 258 Byte nur am Stück her. Jede Änderung liest ihn, ersetzt die betroffenen Bytes,
rechnet die zwei Prüfsummen neu, schreibt ihn zurück und liest noch einmal nach. Das dauert etwa drei Sekunden.
"""

from __future__ import annotations

import time

from .controls import Control
from .panel import Panel, PanelWorker
from .workers import READ_ONLY, PanelError

VID, PID, REPORT, PAGE = 0x1BCF, 0x08A0, 4, 0xFF00
PACKETS = 43
DONE = 0xCC
DPI = (500, 800, 1000, 1200, 1600, 2000, 2400, 3200, 4000, 4800, 6400, 8000)
OFF = 7
EFFECTS = ((1, "Nach DPI-Stufe"), (2, "Bunt"), (3, "Regenbogen"), (4, "Fließen"), (5, "Walzer"), (6, "Vier Jahreszeiten"), (OFF, "Aus"))
# Platz in der Tabelle, wie ihn die Maus zählt. Platz 0 ist die linke Taste, die bleibt Linksklick.
KEYS = ((2, "Rechte Taste"), (1, "Mausrad-Klick"), (4, "Seite vorn"), (3, "Seite hinten"), (5, "DPI-Taste"), (8, "Licht-Taste"))
ACTIONS = (
    ("Linksklick", b"\1\1\0"), ("Rechtsklick", b"\1\2\0"), ("Mausrad-Klick", b"\1\4\0"), ("Zurück", b"\1\x08\0"), ("Vorwärts", b"\1\x10\0"),
    ("Nächste DPI-Stufe", b"\5\0\0"), ("DPI hoch", b"\7\0\0"), ("DPI runter", b"\x08\0\0"), ("Licht an oder aus", b"\x09\0\0"),
    ("Nächster Effekt", b"\x10\0\0"), ("Tastenebene wechseln", b"\x0f\0\0"), ("Wiedergabe/Pause", b"\2\0\xc3"), ("Nächster Titel", b"\2\0\xc0"),
    ("Voriger Titel", b"\2\0\xc1"), ("Stumm", b"\2\0\xc4"), ("Lauter", b"\2\0\xc5"), ("Leiser", b"\2\0\xc6"), ("Kopieren", b"\2\1\6"),
    ("Einfügen", b"\2\1\x19"), ("Rückgängig", b"\2\1\x1d"), ("Desktop zeigen", b"\2\x08\7"), ("Taschenrechner", b"\3\1\x92"), ("Aus", b"\0\0\0"),
)
OWN = -1


def checksum(data: bytes) -> int:
    return (sum(data) & 0xFF) ^ 0x5A


class X600(Panel):
    note = "Alle Werte kommen aus der Maus. Eine Änderung dauert etwa drei Sekunden."
    max_stages = 6
    fixed_stages = True
    dpi = (DPI[0], DPI[-1], 100)
    gap = 3500

    def __init__(self, port, memory: dict, sleep=time.sleep):
        super().__init__(port, memory)
        self.sleep = sleep
        self.data = b""
        self.controls = [
            *(self._key(place, name, layer) for layer in (0, 1) for place, name in KEYS),
            Control("effect", "choice", "Beleuchtung", "Effekt", self._effect, self._set_effect, options=[[value, text] for value, text in EFFECTS]),
            Control("speed", "range", "Beleuchtung", "Tempo", lambda: 8 - (self.data[0x32] >> 5), lambda v: self._light(0x1F, (8 - v) << 5), min=1, max=8),
            Control("bright", "switch", "Beleuchtung", "Volle Helligkeit", lambda: bool(self.data[3] & 8), self._bright, hint="Ausgeschaltet leuchtet die Maus halb so hell."),
        ]

    # ---- Verbindung ----

    def _ask(self, *data: int) -> bytes:
        self.port.set_feature(bytes([REPORT, *data]).ljust(8, b"\0"))
        self.sleep(0.014)
        answer = self.port.get_feature(REPORT, 8)
        if len(answer) != 8:
            raise PanelError("Die Maus hat unerwartet geantwortet.")
        return answer

    def _transfer(self, data: bytes | None = None) -> bytes:
        """Liest den ganzen Speicher oder schreibt ihn."""
        self._ask(1)
        self._ask(3)
        found = b""
        try:
            if data is None:
                self._ask(4, 0x36, 0, 2)
                self._ask(5)
                self._ask(4, 0, 0, 0xFF)
                for _ in range(PACKETS):
                    answer = self._ask(5)
                    if answer[7] != DONE:
                        raise PanelError(READ_ONLY)
                    found += answer[1:7]
            else:
                self._ask(6, 0, 0, 0xFF)
                for i in range(0, len(data), 6):
                    if self._ask(7, *data[i : i + 6])[1:7] != data[i : i + 6]:
                        raise PanelError("Die Maus hat den Wert nicht übernommen.")
        finally:
            if self._ask(8)[7] != DONE:
                self.port.get_feature(REPORT, 8)
            self._ask(2)
        return found

    def _load(self) -> None:
        data = self._transfer()
        if (data[0x2F], data[0x76]) != (checksum(data[:0x2F]), checksum(data[0x40:0x76])) or data[0x32] ^ data[0x33] != 0xFF \
                or data[0x30] & 0x0F > 5 or any(code >= len(DPI) for code in data[6:12]):
            raise PanelError(READ_ONLY)
        self.data = data

    def _patch(self, places: dict[int, int]) -> None:
        self._load()
        data = bytearray(self.data)
        for place, value in places.items():
            data[place] = value
        data[0x2F], data[0x76] = checksum(data[:0x2F]), checksum(data[0x40:0x76])
        if data == self.data:
            return
        self._transfer(bytes(data))
        self._load()
        if self.data != data:
            raise PanelError("Die Maus hat den Wert nicht übernommen.")

    # ---- Werte ----

    def start(self) -> None:
        self._load()

    def stages(self) -> tuple[list[int], int]:
        return [DPI[code] for code in self.data[6:12]], self.data[0x30] & 0x0F

    def set_stages(self, values: list[int], active: int) -> None:
        if len(values) != 6:
            raise ValueError("Bei dieser Maus liegt die Zahl der DPI-Stufen fest.")
        codes = {6 + i: min(range(len(DPI)), key=lambda c, value=value: abs(DPI[c] - value)) for i, value in enumerate(values)}
        self._patch(codes | {0x30: self.data[0x30] & 0xF0 | active, 0x31: self.data[0x31] & 0xF0 | ~active & 0x0F})

    def _key(self, place: int, name: str, layer: int) -> Control:
        address, table = 0x40 + 0x1B * layer + 3 * place, [data for _, data in ACTIONS]

        def read() -> int:
            now = self.data[address : address + 3]
            return table.index(now) if now in table else OWN

        def write(value: int) -> None:
            if value == OWN:
                if read() != OWN:
                    raise ValueError("Diese Belegung lässt sich hier nicht aufnehmen.")
                return
            self._patch(dict(enumerate(table[value], address)))

        return Control(f"button_{layer}_{place}", "choice", "Tasten", f"{name}, Ebene B" if layer else name, read, write,
                       options=[*([i, text] for i, (text, _) in enumerate(ACTIONS)), [OWN, "Eigene Belegung"]])

    def _effect(self) -> int:
        code = self.data[0x32]
        return OFF if code & 8 else code & 7

    def _light(self, keep: int, value: int) -> None:
        code = self.data[0x32] & keep | value
        self._patch({0x32: code, 0x33: ~code & 0xFF})

    def _set_effect(self, value: int) -> None:
        self._light(0xF0, value)

    def _bright(self, on: bool) -> None:
        self._patch({3: self.data[3] | 8 if on else self.data[3] & ~8})


def worker_for(manager, node) -> PanelWorker | None:
    if not node.has(page=PAGE, feature=REPORT):
        return None
    return PanelWorker(manager, node, X600, device_id="hxsj-x600", vendor="hxsj", kind="mouse", name="HXSJ X600", link="cable")
