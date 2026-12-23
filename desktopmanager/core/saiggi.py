"""Die Maus TM-025, verkauft als Saiggi, MiniLuxis, avakot, TSQQST und SIBEITU.

Protokoll nach https://github.com/silverrrsurferrr/TM-025-Control-Center (MIT, Copyright (c) 2026 Trevor D).
Koppeln und Firmware (Reports BC und BF) sind bewusst nicht eingebaut.

Befehl: Feature-Report 06, 32 Byte: 06, Befehl, Zähler, Länge, Prüfsumme über alles, Nutzdaten.
Danach liefert derselbe Report eine Quittung. Ist Byte 1 dort 0, schläft die Maus.
Meldung: Input-Report 04: wach, DPI-Stufe, Abtastrate, Akku, Laden, …, Sensor.
"""

from __future__ import annotations

import time

from .controls import Control
from .hidpp import Battery
from .panel import Asleep, Panel, remembered
from .workers import PanelError

PAGE = 0x000A
BUTTONS, DPI, RATE, DISPLAY, SLEEP, SENSOR = 1, 2, 4, 6, 7, 8
RATES = {125: 0x08, 250: 0x04, 500: 0x02, 1000: 0x01}
RATE_OF = {code: hz for hz, code in RATES.items()}
# Sensor: kleinste DPI = Schrittweite, größte DPI
SENSORS = {0x20: 8000, 0x12: 4800, 0x09: 6000, 0x06: 12800, 0x11: 24000}
FACTORY_DPI = [400, 800, 1600, 2400, 3200, 6400, 8000]
FACTORY_BUTTONS = [0x100100, 0x100200, 0x100400, 0x100800, 0x101000, 0x600800, 0x400100, 0x600700, 0x600600]
LEFT = 0x100100
# Platz in der Tabelle der Maus und Name der Taste
SLOTS = ((0, "Linke Taste"), (1, "Rechte Taste"), (2, "Mausrad-Klick"), (5, "Vordere Taste oben"), (6, "DPI-Taste oben"),
         (4, "Seite vorne"), (3, "Seite hinten"), (8, "Daumenrad links"), (7, "Daumenrad rechts"))
ACTIONS = [
    [0x100100, "Linksklick"], [0x100200, "Rechtsklick"], [0x100400, "Mittelklick"], [0x100800, "Zurück"],
    [0x101000, "Vorwärts"], [0x303203, "Dreifachklick"], [0x102000, "Hoch scrollen"], [0x104000, "Runter scrollen"],
    [0x600600, "Nach links scrollen"], [0x600700, "Nach rechts scrollen"], [0x400100, "Nächste DPI-Stufe"],
    [0x400200, "DPI höher"], [0x400300, "DPI niedriger"], [0x80CD00, "Wiedergabe/Pause"], [0x80B500, "Nächster Titel"],
    [0x80B600, "Voriger Titel"], [0x80B700, "Stopp"], [0x80E200, "Stumm"], [0x80E900, "Lauter"], [0x80EA00, "Leiser"],
    [0x809201, "Taschenrechner"], [0x808A01, "E-Mail"], [0x700106, "Kopieren"], [0x700119, "Einfügen"],
    [0x70011B, "Ausschneiden"], [0x700104, "Alles markieren"], [0x70011D, "Rückgängig"], [0x700116, "Speichern"],
    [0x70043D, "Fenster schließen (Alt + F4)"], [0x600800, "Desktop zeigen"], [0x000000, "Aus"],
]


def frame(sequence: int, command: int, payload: bytes, size: int) -> bytes:
    data = bytearray(32)
    data[0:4] = bytes([0x06, command, sequence & 0xFF, size])
    data[5 : 5 + len(payload)] = payload
    data[4] = sum(data) & 0xFF
    return bytes(data)


class Tm025(Panel):
    from_memory = True
    max_stages = 7
    dpi = (100, 8000, 100)

    def __init__(self, port, memory: dict, status=None, sleep=time.sleep):
        super().__init__(port, memory)
        self.status = status or port  # Meldungen kommen je nach System über einen zweiten Knoten
        self.sleep = sleep
        self.sequence = 0
        self.level: Battery | None = None
        self.awake = True
        self.controls = [
            Control("rate", "choice", "Zeiger", "Abtastrate", remembered(memory, "rate", 1000), self._set_rate,
                    options=[[hz, f"{hz} Hz"] for hz in RATES]),
            self._sensor("motion_sync", "Motion Sync", "Gleichmäßigere Bewegung, minimal mehr Verzögerung."),
            self._sensor("angle_snap", "Linien begradigen", "Hilft beim Zeichnen gerader Linien, beim Spielen besser aus."),
            self._sensor("ripple", "Zittern glätten", "Beruhigt den Zeiger bei hoher DPI."),
            *(Control(f"button{slot}", "choice", "Tasten", label, remembered(memory, f"button{slot}", FACTORY_BUTTONS[slot]),
                      lambda value, slot=slot: self._set_button(slot, value), options=ACTIONS) for slot, label in SLOTS),
            Control("display", "choice", "Display", "Seitendisplay", remembered(memory, "display", 3), self._set_display,
                    hint="Zeigt DPI, Abtastrate und Akku. Mehr lässt sich auf diesem Display nicht einstellen.",
                    options=[[3, "An"], [2, "Atmend"], [0, "Aus"]]),
            Control("display_rest", "switch", "Display", "Beim Bewegen dunkel", remembered(memory, "display_rest", False),
                    lambda value: self._set_sleep(self.memory.get("sleep", 1), value)),
            Control("sleep", "range", "Energie", "Schlafen nach", remembered(memory, "sleep", 1),
                    lambda value: self._set_sleep(value, self.memory.get("display_rest", False)), min=1, max=6, unit="Min."),
        ]

    def _sensor(self, key: str, label: str, hint: str) -> Control:
        def write(value) -> None:
            wanted = {"angle_snap": False, "motion_sync": True, "ripple": False}
            wanted = {name: self.memory.get(name, default) for name, default in wanted.items()} | {key: value}
            self.command(SENSOR, bytes(int(wanted[name]) for name in ("angle_snap", "motion_sync", "ripple")))
            self.memory[key] = value

        return Control(key, "switch", "Zeiger", label, remembered(self.memory, key, key == "motion_sync"), write, hint=hint)

    def start(self) -> None:
        """Der Empfänger nennt sich im Report 05 selbst. Ohne diese Kennung wird nichts geschrieben."""
        link = self.port.get_feature(0x05, 32)
        if len(link) < 6 or link[:5] != b"\x051010":
            raise PanelError("Dieser Empfänger verhält sich anders als der einer TM-025. DesktopManager ändert an ihm nichts.")
        if not link[5]:
            raise Asleep()

    def command(self, command: int, payload: bytes, size: int = 1) -> None:
        for _ in range(4):
            self.port.set_feature(frame(self.sequence, command, payload, size))
            self.sequence = (self.sequence + 1) & 0xFF
            self.sleep(0.06)
            answer = self.port.get_feature(0x06, 32)
            if len(answer) > 1 and answer[1]:
                return
            self.sleep(0.06)
        raise Asleep()

    @property
    def source(self):
        return self.status

    def poll(self, timeout: float = 0.1) -> dict:
        data = self.status.read(timeout)
        if not data or len(data) < 10 or data[0] != 0x04:
            return {}
        self.awake = data[1] == 1
        if not self.awake:
            return {"online": False}
        if data[4] <= 100:
            self.level = Battery(data[4], data[5] in (1, 2))
        if data[9] in SENSORS:
            self.dpi = (100, SENSORS[data[9]], 100)
        values, _ = self.stages()
        changes = {"battery": self.level, "online": True}
        if data[2] < len(values):
            self.memory["stage"] = changes["stage"] = data[2]
        if data[3] in RATE_OF:
            self.memory["rate"] = changes["rate"] = RATE_OF[data[3]]
        return changes

    def battery(self) -> Battery | None:
        return self.level if self.awake else None

    def stages(self) -> tuple[list[int], int]:
        values = self.memory.get("stages") or FACTORY_DPI
        return list(values), min(self.memory.get("stage", 2), len(values) - 1)

    def set_stages(self, values: list[int], active: int) -> None:
        steps = b"".join((dpi // 100 - 1).to_bytes(2, "little") for dpi in values).ljust(14, b"\0")
        data = bytes([active, (1 << len(values)) - 1]) + steps
        self.command(DPI, data, 0x02)  # waagrecht
        self.command(DPI, data, 0x12)  # senkrecht
        self.memory.update(stages=values, stage=active)

    def _set_rate(self, value: int) -> None:
        self.command(RATE, bytes([RATES[value]]))
        self.memory["rate"] = value

    def _set_button(self, slot: int, value: int) -> None:
        table = [self.memory.get(f"button{i}", code) for i, code in enumerate(FACTORY_BUTTONS)]
        table[slot] = value
        if LEFT not in table:
            raise ValueError("Eine Taste muss Linksklick bleiben, sonst kannst du nichts mehr anklicken.")
        self.command(BUTTONS, b"".join(code.to_bytes(3, "big") for code in table))
        self.memory[f"button{slot}"] = value

    def _set_display(self, value: int) -> None:
        self.command(DISPLAY, bytes([0, value, 0x42, 0x01]))
        self.memory["display"] = value

    def _set_sleep(self, minutes: int, rest: bool) -> None:
        self.command(SLEEP, bytes([minutes, int(rest)]))
        self.memory.update(sleep=minutes, display_rest=rest)

    def close(self) -> None:
        if self.status is not self.port:
            self.status.close()
