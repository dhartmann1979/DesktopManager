"""Mäuse von ASUS: ROG, TUF, Strix und ProArt.

Befehle und Modellliste nach G-Helper (https://github.com/seerge/g-helper, GPL-3.0). Jeder Befehl geht als Rahmen von
64 Byte hinaus, die Maus antwortet mit denselben ersten Bytes. ``12 xx`` liest, ``51 xx`` ändert, ``50 03`` speichert.
Abweichungen einzelner Modelle stehen als ``quirks`` in ``asus_models.json``.
"""

from __future__ import annotations

import json
import math
import re
import time
from dataclasses import dataclass
from functools import cache
from importlib import resources

from .controls import Control
from .hidpp import Battery
from .panel import Asleep, Panel
from .workers import PanelError

VID = 0x0B05
OMNI = 0x1ACE  # ein Empfänger für viele Modelle, er nennt das gekoppelte
RATES = (125, 250, 500, 1000, 2000, 4000, 8000)
REST = {0: 1, 1: 2, 2: 3, 3: 5, 4: 10, 0xFF: 0}  # Kennung und Minuten bis zum Schlafen
DEBOUNCE = {1: 8, 2: 12, 3: 16, 4: 20, 5: 24, 6: 28, 7: 32}
STATIC, BREATHING, CYCLE, RAINBOW, REACT, COMET, BATTERY, OFF = 0, 1, 2, 3, 4, 5, 6, 0xF0
MODES = {STATIC: "Dauerlicht", BREATHING: "Atmen", CYCLE: "Farbkreis", RAINBOW: "Welle", REACT: "Beim Klicken", COMET: "Komet",
         BATTERY: "Akkustand", OFF: "Aus"}
ZONES = {0: "Logo", 1: "Mausrad", 2: "Unterseite"}
EVERYWHERE = 3
SLOTS = ((0x01F0, "Linke Taste"), (0x01F1, "Rechte Taste"), (0x01F2, "Mausrad-Klick"), (0x01E4, "Seite hinten"),
         (0x01E5, "Seite vorne"), (0x01E6, "DPI-Taste"), (0x01E8, "Rad hoch"), (0x01E9, "Rad runter"))
LEFT = 0x01F0
ACTIONS = [
    [0x01F0, "Linksklick"], [0x01F1, "Rechtsklick"], [0x01F2, "Mittelklick"], [0x01E3, "Doppelklick"], [0x01E4, "Zurück"],
    [0x01E5, "Vorwärts"], [0x01E6, "Nächste DPI-Stufe"], [0x01E8, "Hoch scrollen"], [0x01E9, "Runter scrollen"],
    [0x00F0, "Wiedergabe/Pause"], [0x00F2, "Nächster Titel"], [0x00F3, "Voriger Titel"], [0x00F1, "Stopp"], [0x00F4, "Stumm"],
    [0x00F6, "Lauter"], [0x00F5, "Leiser"], *([0x3A + i, f"Taste F{i + 1}"] for i in range(12)),
    *([0x68 + i, f"Taste F{i + 13}"] for i in range(12)), [0x29, "Taste Esc"], [0x28, "Taste Enter"], [0x2B, "Taste Tab"],
    [0x2C, "Leertaste"], [0x2A, "Taste Rück"], [0x4C, "Taste Entf"], [0x4A, "Taste Pos1"], [0x4D, "Taste Ende"],
    [0x4B, "Taste Bild auf"], [0x4E, "Taste Bild ab"], [0xE0, "Strg links"], [0xE1, "Umschalt links"], [0xE2, "Alt links"],
    [0x0000, "Aus"],
]


@dataclass(frozen=True)
class Model:
    name: str
    pid: int
    interface: int
    report: int  # Report-ID, 0 heißt ohne
    wireless: bool
    rates: list
    booster: bool
    stages: int
    dpi: list
    xy: bool
    colors: bool
    count: bool
    battery: bool
    off: bool
    warn: list | None
    snap: bool
    angle: list | None
    debounce: list | None
    lift: bool
    motion: bool
    zones: list
    modes: list
    bright: int
    buttons: bool
    omni: list
    quirks: list

    @property
    def title(self) -> str:
        """Name ohne die Art der Verbindung, damit Kabel und Funk dasselbe Gerät ergeben"""
        return re.sub(r"\s*\((Wired|Wireless|OMNI)\)$", "", self.name).replace("HARPE", "Harpe").removeprefix("ASUS ")


@cache
def catalog() -> tuple[Model, ...]:
    return tuple(Model(**m) for m in json.loads(resources.files("desktopmanager.data").joinpath("asus_models.json").read_text()))


def find(pid: int, product: str = "") -> Model | None:
    found = [m for m in catalog() if m.pid == pid and not m.omni]
    # Zwei Modelle teilen sich diese Kennung und unterscheiden sich nur im Namen
    return next((m for m in found if ("EXTREME" in m.name.upper()) == ("EXTREME" in product.upper())), found[0] if found else None)


def paired(port, sleep=time.sleep) -> Model:
    """Fragt den Omni-Empfänger, welche Maus an ihm gekoppelt ist."""
    for _ in range(3):
        port.write(b"\x01\xa0\0\0".ljust(64, b"\0"))
        for _ in range(5):
            data = port.read(0.2) or b""
            if data[:2] != b"\x01\xa0":
                continue
            for offset in range(5, len(data) - 1, 4):
                pid = int.from_bytes(data[offset : offset + 2], "little")
                if model := next((m for m in catalog() if pid and pid in m.omni), None):
                    return model
            raise PanelError("An diesem Empfänger ist keine Maus gekoppelt, die DesktopManager kennt.")
        sleep(0.1)
    raise Asleep()


class AsusMouse(Panel):
    gap = 0  # gespeichert wird erst beim Loslassen
    note = ""

    def __init__(self, port, memory: dict, model: Model | None, sleep=time.sleep):
        super().__init__(port, memory)
        self.model, self.sleep = model, sleep
        self.values: dict = {}
        self.stage_values: list[int] = []
        self.stage_colors: list[bytes] = []
        self.active = 0
        self.fast = False
        self.lights: dict[int, list] = {}
        self.changed = False

    # ---- Übertragung ----

    def ask(self, *command: int, match: int = 2) -> bytes:
        """Schickt einen Befehl. Die Antwort beginnt mit dem ersten Befehlsbyte."""
        report, size = self.model.report, 63 if self.model.report else 64
        for _ in range(3):
            self.port.write(bytes([report, *command]).ljust(size + 1, b"\0"))
            end = time.monotonic() + 0.3
            while time.monotonic() < end:
                data = self._receive(0.1)
                if data[:2] == b"\xff\xaa":
                    if command[:2] == (0x12, 0x07):
                        raise Asleep()
                    raise PanelError("Die Maus hat diesen Befehl abgelehnt.")
                if data[:match] == bytes(command[:match]):
                    return data.ljust(64, b"\0")
                self._event(data)
        raise Asleep()

    def _receive(self, timeout: float) -> bytes:
        data = self.port.read(timeout) or b""
        if self.model.report:
            return data[1:] if data[:1] == bytes([self.model.report]) else b""
        return data

    def _event(self, data: bytes) -> None:
        if len(data) > 1 and data[0] == 0x12 and data[1] != 0x01:  # 12 01 sind nur die gedrückten Tasten
            self.changed = True

    def write(self, *command: int) -> None:
        self.ask(*command)
        self.save()

    def save(self) -> None:
        if not self.live:
            self.ask(0x50, 0x03)

    # ---- Lesen ----

    def start(self) -> None:
        if self.model is None:
            self.model = paired(self.port, self.sleep)
            self.fast = self.ask(0x7D, 0x20, 0x02)[4] == 1
        if self.model.battery and self.battery() is None:
            raise Asleep()
        model = self.model
        self.title = f"ASUS {model.title}"
        self.dpi, self.max_stages, self.fixed_stages = tuple(model.dpi), model.stages, not model.count
        self._read_pointer()
        self._read_stages()
        self._read_rest()
        self.controls = list(self._controls())

    def battery(self) -> Battery | None:
        if not self.model.battery:
            return None
        data = self.ask(0x12, 0x07)
        quirks = self.model.quirks
        level = data[6 if "carry" in quirks else 4] * (25 if "quarter" in quirks else 1)
        charging = data[9] > 0
        if self.model.off:
            self.values["sleep"] = data[4 if "carry" in quirks else 5]
        if self.model.warn:
            self.values["warn"] = data[6] * (25 if "quarter" in quirks else 1)
        return Battery(min(level, 100), charging) if level or charging else None

    def _read_pointer(self) -> None:
        data = self.ask(0x12, 0x04, 0x00, match=3)
        old = "old" in self.model.quirks
        raw = data[8 if old else 12]
        rate = (raw >> 4 or raw & 7) if self.fast else raw & 7
        self.values["rate"] = RATES[min(rate, len(RATES) - 1)]
        self.values["debounce"] = data[10 if old else 14]
        self.values["snap"] = data[12 if old else 16] == 1
        self.values["angle"] = int.from_bytes(data[18:20], "little", signed=True)

    def _read_stages(self) -> None:
        model = self.model
        low, _, step = model.dpi
        data = self.ask(0x12, 0x04, 0x02 if model.xy else 0x00, match=3)
        width = 4 if model.xy else 2
        self.stage_values = [max(low, int.from_bytes(data[4 + i * width : 6 + i * width], "little") * step + step)
                             for i in range(model.stages)]
        if model.colors:
            data = self.ask(0x12, 0x04, 0x03, match=3)
            self.stage_colors = [data[4 + i * 3 : 7 + i * 3] for i in range(model.stages)]
        self._read_active()

    def _read_active(self) -> None:
        data = self.ask(0x12, 0x00, 0x00, match=3)
        count = data[18] if self.model.count and 2 <= data[18] <= 4 else self.model.stages
        self.stage_total = count
        first = 0 if "stage0" in self.model.quirks else 1
        self.active = max(0, min(count - 1, data[10 if "carry" in self.model.quirks else 11] - first))

    def _read_rest(self) -> None:
        model = self.model
        if model.lift:
            self.values["lift"] = self.ask(0x12, 0x06)[4 if "lift5" in model.quirks else 7] == 1
        if model.motion:
            self.values["motion"] = self.ask(0x12, 0x04, 0x04, match=3)[4] == 1
        if model.buttons:
            data = self.ask(0x12, 0x05)
            for i, (code, _) in enumerate(SLOTS):
                self.values[f"button{code:x}"] = int.from_bytes(data[4 + i * 2 : 6 + i * 2], "little")
        for i, zone in enumerate(model.zones):
            if "joined" in model.quirks:
                part = self.ask(0x12, 0x03)[4 + zone * 5 : 9 + zone * 5]
            else:
                part = self.ask(0x12, 0x03, i, match=3)[4:9]
            mode = part[0]
            if "react3" in model.quirks and mode == 3:
                mode = REACT
            self.lights[zone] = [mode if mode in MODES else OFF, min(part[1], model.bright), bytes(part[2:5])]

    @property
    def source(self):
        return self.port

    def due(self) -> float:
        return 0 if self.changed else math.inf

    def poll(self, timeout: float = 0.1) -> dict:
        self._event(self._receive(timeout) if self.model else b"")
        if not self.changed or not self.controls:
            return {}
        self.changed = False
        self._read_stages()
        self._read_pointer()
        values, active = self.stages()
        return {"stages": values, "stage_count": len(values), "stage": active} | {c.key: c.read() for c in self.controls}

    # ---- DPI ----

    def stages(self) -> tuple[list[int], int]:
        return self.stage_values[: self.stage_total], self.active

    def set_stages(self, values: list[int], active: int) -> None:
        if len(values) != self.stage_total:
            if not self.model.count or not 2 <= len(values) <= 4:
                raise ValueError("Diese Maus hat eine feste Zahl von DPI-Stufen.")
            self.ask(0x51, 0x31, 0x0A, 0x00, len(values))
            self.stage_total = len(values)
        step = self.model.dpi[2]
        for i, dpi in enumerate(values):
            if dpi == self.stage_values[i]:
                continue
            code = (dpi - step) // step
            self.ask(0x51, 0x31, i, 0x00, *code.to_bytes(2, "little"), *(self.stage_colors[i] if self.model.colors else b""))
            self.stage_values[i] = dpi
        if active != self.active:
            self.ask(0x51, 0x31, 0x09, 0x00, active + (0 if "stage0" in self.model.quirks else 1))
            self.active = active
        self.save()

    # ---- Regler ----

    def _controls(self):
        model = self.model
        old = "old" in model.quirks
        if model.rates:
            rates = RATES if self.fast and model.booster else model.rates
            yield self._control("rate", "choice", "Zeiger", "Abtastrate",
                                lambda v: self.write(0x51, 0x31, 2 if old else 4, 0, RATES.index(v)), options=[[r, f"{r} Hz"] for r in rates])
        if model.snap:
            yield self._control("snap", "switch", "Zeiger", "Linien begradigen", lambda v: self.write(0x51, 0x31, 4 if old else 6, 0, v))
        if model.angle:
            low, high, step = model.angle
            yield self._control("angle", "range", "Zeiger", "Sensorwinkel",
                                lambda v: self.write(0x51, 0x31, 0x0B, 0, *int(v).to_bytes(2, "little", signed=True)),
                                min=low, max=high, step=step, unit="°")
        if model.lift:
            yield self._control("lift", "choice", "Zeiger", "Abhebehöhe", self._set_lift, options=[[0, "Niedrig"], [1, "Hoch"]])
        if model.motion:
            yield self._control("motion", "switch", "Zeiger", "Motion Sync", self._set_motion,
                                hint="Gleichmäßigere Bewegung, minimal mehr Verzögerung. Geht nicht bei 8000 Hz.")
        if model.debounce:
            low, high = model.debounce
            yield self._control("debounce", "choice", "Tasten", "Entprellen", lambda v: self.write(0x51, 0x31, 3 if old else 5, 0, v),
                                hint="Höher hilft gegen ungewollte Doppelklicks.",
                                options=[[code, f"{ms} ms"] for code, ms in DEBOUNCE.items() if low <= ms <= high])
        if model.buttons:
            known = {code for code, _ in ACTIONS}
            for code, label in SLOTS:
                now = self.values[f"button{code:x}"]
                options = ACTIONS if now in known else [*ACTIONS, [now, "Wie eingestellt"]]
                yield self._control(f"button{code:x}", "choice", "Tasten", label,
                                    lambda v, code=code: self._set_button(code, v), options=options)
        yield from self._light_controls()
        if model.off:
            yield self._control("sleep", "choice", "Energie", "Schlafen nach", lambda v: self._set_energy(sleep=v),
                                options=[[code, f"{minutes} Min." if minutes else "nie"] for code, minutes in REST.items()])
        if model.warn:
            step, high = model.warn
            yield self._control("warn", "range", "Energie", "Akkuwarnung an der Maus", lambda v: self._set_energy(warn=v),
                                min=0, max=high, step=step, unit="%", names={"0": "aus"})

    def _control(self, key: str, kind: str, group: str, label: str, send, **more) -> Control:
        def write(value) -> None:
            send(value)
            self.values[key] = value

        return Control(key, kind, group, label, lambda: self.values[key], write, **more)

    def _set_lift(self, high: int) -> None:
        self.write(*((0x51, 0x35, 0, 0, high) if "lift5" in self.model.quirks else (0x51, 0x35, 0xFF, 0, 0xFF, high)))

    def _set_motion(self, on: bool) -> None:
        if on and self.values["rate"] == 8000:
            raise ValueError("Motion Sync geht nicht bei 8000 Hz.")
        self.write(0x51, 0x31, 0x12, 0, on)

    def _set_button(self, source: int, target: int) -> None:
        now = [target if code == source else self.values[f"button{code:x}"] for code, _ in SLOTS]
        if LEFT not in now:
            raise ValueError("Eine Taste muss Linksklick bleiben, sonst kannst du nichts mehr anklicken.")
        self.write(0x51, 0x21, 0, 0, *source.to_bytes(2, "little"), *target.to_bytes(2, "little"))

    def _set_energy(self, sleep: int | None = None, warn: int | None = None) -> None:
        sleep = self.values.get("sleep", 0xFF) if sleep is None else sleep
        warn = self.values.get("warn", 0) if warn is None else warn
        self.write(0x51, 0x37, 0, 0, sleep, 0, warn // (25 if "quarter" in self.model.quirks else 1))

    # ---- Licht ----

    def _light_controls(self):
        model = self.model
        if not model.zones:
            return
        first = model.zones[0]
        lights = self.lights
        if len(model.modes) > 1:
            yield Control("light", "choice", "Beleuchtung", "Effekt", lambda: lights[first][0], self._set_mode,
                          options=[[mode, MODES[mode]] for mode in MODES if mode in model.modes])
        for zone in model.zones:
            if STATIC in model.modes:
                yield Control(f"light{zone}", "color", "Beleuchtung", f"Farbe {ZONES[zone]}", lambda zone=zone: "#" + lights[zone][2].hex(),
                              lambda value, zone=zone: self._set_color(zone, value))
        yield Control("bright", "range", "Beleuchtung", "Helligkeit", lambda: lights[first][1], self._set_brightness,
                      min=0, max=model.bright, unit="%" if model.bright == 100 else "")

    def _light(self, zone: int, mode: int, bright: int, color: bytes) -> None:
        quirks = self.model.quirks
        code = 3 if mode == REACT and "react3" in quirks else 0xFF if mode == OFF and "off_ff" in quirks else mode
        if "one_zone" in quirks:
            self.ask(0x51, 0x28, 0, 0, code, bright, *color)
            return
        speed = (100 if "speed100" in quirks else 7) if mode == RAINBOW else 0
        self.ask(0x51, 0x28, zone, 0, code, bright, *color, 0, 0, speed)

    def _show(self, zones: dict[int, list]) -> None:
        """Welle und Komet laufen nur über alle Zonen zugleich, sonst bekommt jede ihre eigene Farbe."""
        whole = next(iter(zones.values()))
        if whole[0] in (STATIC, BREATHING, CYCLE, REACT) or len(self.model.zones) == 1:
            for zone, light in zones.items():
                self._light(zone, *light)
        else:
            self._light(EVERYWHERE, *whole)

    def _set_mode(self, mode: int) -> None:
        new = {zone: [mode, *light[1:]] for zone, light in self.lights.items()}
        self._show(new)
        self.save()
        self.lights.update(new)

    def _set_brightness(self, bright: int) -> None:
        new = {zone: [light[0], bright, light[2]] for zone, light in self.lights.items()}
        self._show(new)
        self.save()
        self.lights.update(new)

    def _set_color(self, zone: int, value: str) -> None:
        mode, bright, _ = self.lights[zone]
        new = {z: list(light) for z, light in self.lights.items()}
        new[zone] = [mode, bright, bytes.fromhex(value[1:])]
        if mode not in (STATIC, BREATHING, REACT, COMET):  # in den anderen Effekten sieht man keine eigene Farbe
            for light in new.values():
                light[0] = STATIC
        self._show(new)
        self.save()
        self.lights.update(new)

    def leds(self) -> list | None:
        if STATIC not in (self.model.modes if self.model.zones else ()):
            return None
        return [[zone, 0.5, {0: 3, 1: 0.5, 2: 4}[zone]] for zone in self.model.zones]

    def draw(self, colors: dict | None) -> None:
        """Bild für das Lichtstudio, ohne es zu speichern. ``None`` stellt das eigene Licht wieder her."""
        if colors is None:
            self._show(self.lights)
            return
        for zone, color in colors.items():
            self._light(zone, STATIC, self.model.bright, bytes(color))
