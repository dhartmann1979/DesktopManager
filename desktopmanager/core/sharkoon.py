"""Sharkoon: Light² 200, Drakonia, Skiller Pro+ und Skiller Mech SGK3.

Die vier Geräte haben nichts als den Namen gemeinsam, jedes spricht sein eigenes Protokoll. Quellen:
Light² 200 https://github.com/axel-dd/sharkoon-light2-200 (GPL-3.0), Drakonia https://github.com/glockma98/lindwurm (MIT),
Skiller Pro+ https://github.com/anyc/skiller-ctl (GPL-3.0), SGK3 https://github.com/thiagovespa/sgk3-rgb (MIT).
"""

from __future__ import annotations

import time
from typing import ClassVar

from .controls import Control
from .panel import Asleep, Panel, PanelWorker, remembered
from .workers import READ_ONLY, PanelError, slug

REFUSED = "Das Gerät hat den Wert nicht übernommen."


class Light2(Panel):
    """Nachrichten zu 64 Byte. 04 A0 01 01 liest alle Werte auf einmal, 04 A0 01 02 schreibt sie."""

    note = "Alle Werte kommen aus der Maus."
    max_stages = 7
    dpi = (50, 16000, 50)
    EFFECTS = ((2, "Eine Farbe"), (1, "Pulsieren"), (0, "Pulsieren in allen Farben"), (3, "Farbwechsel"), (4, "Lauflicht, eine Farbe"),
               (5, "Lauflicht, bunt"), (6, "Welle"), (7, "Beim Klicken"), (8, "Herzschlag"), (9, "Aus"))

    def __init__(self, port, memory: dict, *, numbered: bool = True):
        super().__init__(port, memory)
        self.lead = b"" if numbered else b"\0"  # ohne Report-Nummer will hidraw eine Null davor
        self.controls = [
            Control("lift", "choice", "Zeiger", "Abhebehöhe", self._reader(33, 2, 4), lambda v: self._patch({33: v}),
                    options=[[2, "Niedrig"], [3, "Mittel"], [4, "Hoch"]]),
            Control("effect", "choice", "Beleuchtung", "Effekt", self._reader(37, 0, 9), lambda v: self._patch({37: v}),
                    options=[[value, text] for value, text in self.EFFECTS]),
            Control("color", "color", "Beleuchtung", "Farbe", lambda: "#" + self._load()[42:45].hex(),
                    lambda v: self._patch(dict(enumerate(bytes.fromhex(v[1:]), 42)))),
            Control("speed", "range", "Beleuchtung", "Tempo", lambda: 3 - min(2, self._load()[38]), lambda v: self._patch({38: 3 - v}), min=1, max=3),
            Control("brightness", "range", "Beleuchtung", "Helligkeit", self._reader(39, 0, 10), lambda v: self._patch({39: v}), max=10),
        ]

    def _reader(self, place: int, low: int, high: int):
        return lambda: max(low, min(high, self._load()[place]))

    def _ask(self, message: bytes) -> bytes:
        self.port.write(self.lead + message.ljust(64, b"\0"))
        until = time.monotonic() + 0.6
        while time.monotonic() < until:
            answer = self.port.read(0.1)
            if answer and answer[:4] == message[:4]:
                return answer
        raise Asleep()

    def _load(self) -> bytes:
        data = self._ask(b"\x04\xa0\x01\x01")
        if len(data) != 64 or data[4:7] != b"\x01\x02\xa5" or data[36] != 0xA5:
            raise PanelError(READ_ONLY)
        return data

    def _patch(self, places: dict[int, int]) -> None:
        data = bytearray(self._load())
        for place, value in places.items():
            data[place] = value
        data[3] = 2
        self._ask(bytes(data))
        if self._load()[4:] != data[4:]:
            raise PanelError(REFUSED)

    def start(self) -> None:
        self._load()

    @property
    def source(self):
        return self.port

    def poll(self, timeout: float = 0.1) -> dict:
        data = self.port.read(timeout)
        if data and data[:3] == b"\x04\xa2\x02":  # DPI-Taste an der Maus
            return {"stage": self._place(self._load()[8], data[3])}
        return {}

    @staticmethod
    def _place(mask: int, step: int) -> int:
        """Der wievielte eingeschaltete Platz ist das?"""
        return (mask & ((1 << step) - 1) & 0x7F).bit_count()

    def stages(self) -> tuple[list[int], int]:
        data = self._load()
        used = [i for i in range(7) if data[8] >> i & 1] or [min(6, data[7])]
        values = [((data[9 + 3 * i] >> 4) << 8 | data[10 + 3 * i]) * 50 for i in used]
        return values, min(len(values) - 1, self._place(data[8], data[7]))

    def set_stages(self, values: list[int], active: int) -> None:
        places = {7: active, 8: (1 << len(values)) - 1}
        for i, value in enumerate(values):
            steps = value // 50
            places |= {9 + 3 * i: (steps >> 8) * 0x11, 10 + 3 * i: steps & 0xFF, 11 + 3 * i: steps & 0xFF}
        self._patch(places)


class Drakonia(Panel):
    """Feature-Report 7 mit verwürfeltem Inhalt. Die Maus verrät ihre Werte nicht.

    Tasten fehlen hier mit Absicht: Sie gehen nur zusammen mit allen Makros in die Maus und würden diese überschreiben.
    """

    KEY = bytes((0xF6, 0xE4, 0x76, 0x47, 0x54, 0xE6, 0x76))
    ORDER = (3, 1, 6, 0, 5, 4, 2)

    def __init__(self, port, memory: dict):
        super().__init__(port, memory)

        def control(key, kind, group, label, default, send, **more) -> Control:
            def write(value) -> None:
                self.port.set_feature(b"\x07" + self.scramble(bytes(send(value)).ljust(7, b"\0")))
                memory[key] = value

            return Control(key, kind, group, label, remembered(memory, key, default), write, **more)

        levels = lambda words: [[i, text] for i, text in enumerate(words, 1)]
        self.controls = [
            control("dpi_level", "range", "Zeiger", "DPI-Stufe", 3, lambda v: (0x09, v), min=1, max=7),
            control("rate", "choice", "Zeiger", "Abtastrate", 500, lambda v: (0x01, 1000 // v), options=[[v, f"{v} Hz"] for v in (125, 250, 500, 1000)],
                    hint="Die Maus meldet sich danach kurz ab und wieder an."),
            control("effect", "choice", "Beleuchtung", "Effekt", 1, lambda v: (0x0B, v),
                    options=levels(("Dauerlicht", "Pulsieren, langsam", "Pulsieren, mittel", "Pulsieren, schnell"))),
            control("color", "color", "Beleuchtung", "Farbe", "#00ff00", lambda v: (0x0A, *(bytes.fromhex(v[1:])[i] for i in (1, 0, 2)))),
            control("brightness", "choice", "Beleuchtung", "Helligkeit", 4, lambda v: (0x0C, v), options=levels(("Aus", "Niedrig", "Mittel", "Hoch"))),
        ]

    @classmethod
    def scramble(cls, plain: bytes) -> bytes:
        added = [(a + b) & 0xFF for a, b in zip(plain, cls.KEY, strict=True)]
        turned = [(added[i] << 3 | added[(i + 1) % 7] >> 5) & 0xFF for i in range(7)]
        return bytes(turned[i] for i in cls.ORDER)


class SkillerPro(Panel):
    """Feature-Report 7 mit 8 Byte. Auch diese Tastatur verrät ihre Werte nicht."""

    COLORS = ("Rot", "Grün", "Dunkelblau", "Lila", "Türkis", "Gelb", "Hellblau")
    PULSE, DISCO = 11, 12

    def __init__(self, port, memory: dict, sleep=time.sleep):
        super().__init__(port, memory)
        self.sleep = sleep
        self.controls = [
            Control("profile", "choice", "Tastatur", "Profil", remembered(memory, "profile", 1), self._profile, options=[[i, f"Profil {i}"] for i in (1, 2, 3)],
                    hint="Das Licht gilt für das gewählte Profil."),
            Control("rate", "choice", "Tastatur", "Abtastrate", remembered(memory, "rate", 1000), self._rate,
                    options=[[v, f"{v} Hz"] for v in (125, 250, 500, 1000)]),
            self._light("brightness", "range", "Helligkeit", 10, max=10, names={"0": "aus"}),
            self._light("effect", "choice", "Effekt", 0, options=[[0, "Dauerlicht"], [self.PULSE, "Pulsieren"], [self.DISCO, "Pulsieren mit Farbwechsel"]]),
            self._light("tint", "choice", "Farbe", 0, options=[[i, text] for i, text in enumerate(self.COLORS)]),
        ]

    def _send(self, *data: int) -> None:
        self.port.set_feature(bytes([7, *data]).ljust(8, b"\0"))
        self.sleep(0.1)

    def _profile(self, value: int) -> None:
        self._send(0x02, value)
        self.memory["profile"] = value

    def _rate(self, value: int) -> None:
        self._send(0x01, 1000 // value)
        self.memory["rate"] = value

    def _light(self, key: str, kind: str, label: str, default, **more) -> Control:
        def write(value: int) -> None:
            now = {"brightness": self.memory.get("brightness", 10), "effect": self.memory.get("effect", 0), "tint": self.memory.get("tint", 0)} | {key: value}
            self._send(0x0A, self.memory.get("profile", 1), now["effect"] or now["brightness"], 4, 0, now["tint"])
            self.memory[key] = value

        return Control(key, kind, "Beleuchtung", label, remembered(self.memory, key, default), write, **more)


class Sgk3(Panel):
    """Report 4 mit 64 Byte: Prüfsumme, Befehl, Länge, Adresse, Zustand, Daten"""

    note = "Alle Werte kommen aus der Tastatur und gelten für das gewählte Profil."
    BEGIN, END, GLOBAL, SET_GLOBAL, LOAD, SAVE = range(1, 7)
    BLOCK = 0x2A  # Bytes je Profil
    PER_KEY = 0x14
    MODES: ClassVar = {6: "Dauerlicht", 5: "Atmen", 1: "Strömung", 2: "Wolken", 3: "Gewundene Pfade", 4: "Farbwechsel", 7: "Beim Tippen", 8: "Wellen beim Tippen",
             9: "Lauflicht beim Tippen", 10: "Schnee", 11: "Blüten", 12: "Schnelle Bewegung", 13: "Wirbelsturm", 14: "Stapeln", 15: "Digital",
             16: "Beide Richtungen", 17: "Überholen", 18: "Rasant", PER_KEY: "Eigene Farben je Taste"}

    def _ask(self, command: int, length: int = 0, address: int = 0, data: bytes = b"") -> bytes:
        body = (bytes([command, length]) + address.to_bytes(2, "little") + b"\0" + data).ljust(61, b"\0")
        message = b"\x04" + sum(body).to_bytes(2, "little") + body
        for _ in range(3):
            self.port.write(message)
            until = time.monotonic() + 0.6
            while time.monotonic() < until:
                answer = self.port.read(0.1)
                if not answer or len(answer) < 8 or answer[0] != 4 or answer[3] != command:
                    continue
                if answer[7] in (0xFE, 0xFF):  # beschäftigt
                    break
                return answer[8 : 8 + length]
            time.sleep(0.01)
        raise PanelError("Die Tastatur hat nicht geantwortet.")

    def _globals(self) -> bytes:
        data = self._ask(self.GLOBAL, 0x2C)
        if data[:2] != b"\xaa\x55" or data[10] > 2:
            raise PanelError(READ_ONLY)
        return data

    def _load(self) -> bytes:
        return self._ask(self.LOAD, self.BLOCK, self._globals()[10] * self.BLOCK)

    def _patch(self, places: dict[int, int]) -> None:
        base = self._globals()[10] * self.BLOCK
        self._ask(self.BEGIN)
        try:
            for place, value in places.items():
                self._ask(self.SAVE, 1, base + place, bytes([value]))
        finally:
            time.sleep(0.01)
            self._ask(self.END)
        data = self._load()
        if any(data[place] != value for place, value in places.items()):
            raise PanelError(REFUSED)

    def _profile(self, value: int) -> None:
        data = bytearray(self._globals())
        data[10] = value
        self._ask(self.SET_GLOBAL, 0x2C, 0, bytes(data))
        if self._globals()[10] != value:
            raise PanelError(REFUSED)

    def start(self) -> None:
        known = [mode for mode in self._globals()[0x10:0x23] if mode in self.MODES]
        modes = [mode for mode in self.MODES if mode in known]
        self.controls = [
            Control("profile", "choice", "Tastatur", "Profil", lambda: self._globals()[10], self._profile, options=[[i, f"Profil {i + 1}"] for i in range(3)]),
            Control("effect", "choice", "Beleuchtung", "Effekt", lambda: self._load()[0], lambda v: self._patch({0: v}),
                    options=[[mode, self.MODES[mode]] for mode in modes]),
            Control("brightness", "range", "Beleuchtung", "Helligkeit", lambda: min(5, self._load()[1]), lambda v: self._patch({1: v}), max=5, names={"0": "aus"}),
            Control("speed", "range", "Beleuchtung", "Tempo", lambda: 11 - min(10, self._load()[2]), lambda v: self._patch({2: 11 - v}), min=1, max=11),
            Control("random", "switch", "Beleuchtung", "Bunt", lambda: self._load()[4] == 1, lambda v: self._patch({4: int(v)}),
                    hint="Ausgeschaltet gilt die Farbe darunter."),
            Control("color", "color", "Beleuchtung", "Farbe", lambda: "#" + self._load()[5:8].hex(),
                    lambda v: self._patch({4: 0} | dict(enumerate(bytes.fromhex(v[1:]), 5)))),
        ]


MODELS = {(0x2EA8, 0x2203): "Light² 200", (0x04D9, 0xA067): "Drakonia", (0x04D9, 0xA096): "Skiller Pro+", (0x0C45, 0x8513): "Skiller Mech SGK3"}


def worker_for(manager, node) -> PanelWorker | None:
    name = MODELS[node.vid, node.pid]
    if node.vid == 0x2EA8:
        if node.interface != 1:
            return None

        def build(port, memory):
            return Light2(port, memory, numbered=node.has(output=4))
    elif node.vid == 0x0C45:
        if not node.has(page=0xFF1C, output=4):
            return None
        build = Sgk3
    else:
        if not node.has(feature=7):
            return None
        build = Drakonia if node.pid == 0xA067 else SkillerPro
    kind = "keyboard" if name.startswith("Skiller") else "mouse"
    return PanelWorker(manager, node, build, device_id="sharkoon-" + slug(name), vendor="sharkoon", kind=kind, name=f"Sharkoon {name}", link="cable")
