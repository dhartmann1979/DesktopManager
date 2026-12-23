"""Razer Nari Essential, Nari und Nari Ultimate am Funk-Adapter.

Feature-Report FF mit 64 Byte: FF 0A 00, Richtung (FD lesen, FF schreiben), 04, Bereich, F1, Länge, Befehl, Daten.
Die Antwort beginnt mit FF 0F oder FF 0A. FF 01 heißt, dass der Adapter nur seine alte Kopie zurückgibt.
Quellen: https://github.com/Modzeleczek/RazerNariBatteryLevel und https://github.com/indina853/NariMeter (MIT, Akku der Nari),
https://github.com/d22592/NariCTL (GPL-3.0, Licht und Vibration der Ultimate), https://github.com/A1mAssist/OpenSynapse
(AGPL-3.0, Befehlstabelle für alle drei Modelle). Übernommen sind nur Fakten.
"""

from __future__ import annotations

import time

from .controls import Control
from .hid import VID_RAZER
from .hidpp import Battery
from .panel import Asleep, Panel, PanelWorker
from .workers import PanelError, slug

REPORT, PAGE = 0xFF, 0xFF00
NOTE = "Den Akkustand meldet das Headset in groben Stufen: 100, 80, 50, 30 und 10 Prozent."
# Name, Licht, Vibration
MODELS = {0x051A: ("Nari Ultimate", True, True), 0x051C: ("Nari", True, False), 0x051E: ("Nari Essential", False, False)}
SIDETONE = 44  # Stufen von -64 bis -20 dB
EFFECTS = ((1, "Eine Farbe"), (2, "Atmen"), (3, "Farbwechsel"), (0, "Aus"))


class Nari(Panel):
    note = NOTE

    def __init__(self, port, memory: dict, pid: int, sleep=time.sleep):
        super().__init__(port, memory)
        self.pid, self.sleep = pid, sleep
        self.awake = False

    # ---- Verbindung ----

    def _send(self, direction: int, area: int, *data: int) -> None:
        self.port.set_feature(bytes([REPORT, 0x0A, 0, direction, 4, area, 0xF1, len(data), *data]).ljust(64, b"\0"))

    def _get(self, area: int, *data: int) -> bytes:
        """Fragt einen Wert ab. Der Adapter verschluckt manchmal die erste Frage."""
        for _ in range(3):
            self._send(0xFD, area, *data)
            for _ in range(4):
                self.sleep(0.05)
                answer = self.port.get_feature(REPORT, 64)
                if answer[1:2] in (b"\x0a", b"\x0f") and answer[3:7] == bytes([0xFE, area, 4, 0x1F]) and answer[8] == data[0]:
                    return answer[9:]
        raise Asleep()

    def _optional(self, *request: int) -> bool:
        try:
            self._get(*request)
        except Asleep:
            return False
        return True

    def _set(self, area: int, *data: int) -> None:
        self._send(0xFF, area, *data)
        self.sleep(0.05)

    def _checked(self, write, read, value) -> None:
        write(value)
        if read() != value:
            raise PanelError("Das Headset hat den Wert nicht übernommen.")

    # ---- Werte ----

    def battery(self) -> Battery:
        data = self._get(0x12, 0x05)
        millivolt, level = int.from_bytes(data[3:5], "big"), data[5]
        if not millivolt:
            raise Asleep()
        if data[0] == 6 or data[2] == 6:
            return Battery(100, True, full=True, millivolt=millivolt)
        return Battery(min(100, level), data[0] == 5 or bool(data[2] & 8), millivolt=millivolt)

    def firmware(self) -> str:
        try:
            digits = self._get(0x07, 0x02, 0x05, 0, 0, 0)[:4]
        except Asleep:
            return ""
        return ".".join(digits.decode("ascii")) if digits.isdigit() else ""

    def start(self) -> None:
        self.battery()  # wirft Asleep, solange das Headset aus ist
        _, light, motors = MODELS[self.pid]
        self.controls = []

        def control(key: str, kind: str, group: str, label: str, read, write, **more) -> None:
            self.controls.append(Control(key, kind, group, label, read, lambda v: self._checked(write, read, v), **more))

        if self._optional(0x00, 0x81, 0x60, 0xB4, 0x01):
            control("sidetone", "range", "Mikrofon", "Eigene Stimme mithören", self._sidetone,
                    lambda v: self._set(0x0E, 0x01, 0x04, 0x00, 0xC0 + v), max=SIDETONE, names={"0": "aus"})
        if self._optional(0x12, 0x41):
            control("sleep", "switch", "Ton", "Bei Stille in den Ruhezustand", lambda: bool(self._silence()[0]),
                    lambda v: self._set(0x12, 0x41, int(v), *self._silence()[1:]), hint="Die Wartezeit bleibt so, wie sie im Headset steht.")
        if motors and self._optional(0x02, 0x20, 0x00):
            control("haptics", "range", "Ton", "Vibration", self._haptics, lambda v: self._set(0x02, 0x20, int(v > 0), v or self._strength(), 0),
                    unit="%", names={"0": "aus"})
        if light and self._optional(0x12, 0x70):
            control("effect", "choice", "Beleuchtung", "Effekt", lambda: self._light()[0], self._effect, options=[[value, text] for value, text in EFFECTS])
            control("color", "color", "Beleuchtung", "Farbe", lambda: "#" + self._light()[1:4].hex(),
                    lambda v: self._set(0x12, 0x70, 1, *bytes.fromhex(v[1:]), 0), hint="Gilt für „Eine Farbe“.")
            control("brightness", "range", "Beleuchtung", "Helligkeit", lambda: self._get(0x12, 0x71)[0], lambda v: self._set(0x12, 0x71, v), max=255)

    def _sidetone(self) -> int:
        return max(0, min(SIDETONE, self._get(0x00, 0x81, 0x60, 0xB4, 0x01)[2] - 0xC0))

    def _silence(self) -> bytes:
        return self._get(0x12, 0x41)[:3]

    def _strength(self) -> int:
        return self._get(0x02, 0x20, 0x00)[1]

    def _haptics(self) -> int:
        on, strength = self._get(0x02, 0x20, 0x00)[:2]
        return min(100, strength) if on else 0

    def _light(self) -> bytes:
        return self._get(0x12, 0x70)[:4]

    def _effect(self, value: int) -> None:
        if value == 1:
            self._set(0x12, 0x70, 1, *(self._light()[1:4] if any(self._light()[1:4]) else b"\x44\xd6\x2c"), 0)
        else:
            self._set(0x12, 0x70, value, 0, 0, 0, 0)


class NariWorker(PanelWorker):
    INTERVAL = 60


def worker_for(manager, node) -> NariWorker | None:
    if not node.has(page=PAGE, feature=REPORT):
        return None
    name = MODELS[node.pid][0]
    return NariWorker(manager, node, lambda port, memory: Nari(port, memory, node.pid), device_id="razer-" + slug(name),
                      vendor="razer", kind="headset", name=f"Razer {name}", link="radio")


def served(node) -> bool:
    return node.vid == VID_RAZER and node.pid in MODELS
