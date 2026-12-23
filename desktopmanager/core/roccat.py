"""Mäuse und Tastaturen von Roccat, dazu die Vulcan-II-Tastaturen von Turtle Beach.

Protokoll nach Eruption (https://github.com/eruption-project/eruption, GPL-3.0) und OpenRGB (GPL-2.0 oder neuer).
Eingestellt wird über Feature-Reports: ``06`` ist das Profil einer Maus, ``0D`` färbt ihre Leuchten ohne zu speichern,
``0E`` schaltet zwischen dem eigenen Licht des Geräts und den Farben vom Rechner um. Funkmäuse melden den Akku.
"""

from __future__ import annotations

import errno
import json
import time
from dataclasses import dataclass
from functools import cache
from importlib import resources

from .controls import Control
from .hid import HidError
from .hidpp import Battery
from .panel import BLIND, Asleep, Panel, remembered
from .workers import PanelError

ROCCAT, TURTLE_BEACH = 0x1E7D, 0x10F5
RATES = [[0, "125 Hz"], [1, "250 Hz"], [2, "500 Hz"], [3, "1000 Hz"]]
EFFECTS = [[1, "Dauerlicht"], [3, "Atmen"], [2, "Blinken"], [4, "Herzschlag"], [0x0A, "Welle"]]
KAIN_LEVELS = {71: 100, 64: 80, 65: 60, 66: 40, 67: 20, 68: 0}
LIGHT_ONLY = "Bei diesem Modell ist nur das Licht für das Lichtstudio bekannt. DPI und Tasten stellt DesktopManager nicht ein."
BATTERY_ONLY = "Bei diesem Modell liest DesktopManager nur den Akkustand. Alles andere bleibt, wie es in der Maus steht."


@dataclass(frozen=True)
class Profile:
    """Aufbau des gespeicherten Profils (Feature-Report 06)"""

    length: int
    colors: int  # Stelle des ersten Rotwerts
    stride: int
    slow: int  # Rohwert des langsamsten Tempos, 1 oder 11
    lights: tuple  # (Name, erste Leuchte, Anzahl)
    pointer: bool = False  # Lage von DPI, Abtastrate und Linien ist belegt


@dataclass(frozen=True)
class Mouse:
    name: str
    interface: int
    family: str = "feature"  # feature, ultra, air, kain
    leds: tuple = ()  # Lage der Leuchten
    frame: int = 11  # Länge des Reports 0D
    stride: int = 3
    pad: int = 0  # Füllwert hinter den drei Farben
    profile: Profile | None = None
    wireless: bool = False


@dataclass(frozen=True)
class Board:
    name: str
    keys: str  # Eintrag in roccat_keys.json
    frame: int  # Bytes eines Bilds
    effect: int  # Länge des Effekt-Reports
    column: int = 1  # so viele Rotwerte stehen hintereinander, dann die Grün- und Blauwerte
    old: bool = False  # erste Vulcan-Reihe
    led_interface: int = 3
    head: tuple[int, int, int] = (0, 0, 0)  # drei feste Bytes im Effekt-Report


_WHEEL_LOGO = ((0.5, 0.6), (0.5, 3.4))
_BUTTONS = ((0.2, 0.6), (0.8, 0.6))
_AIMO = ((0.5, 0.6), *((0.0, y) for y in (0.8, 1.6, 2.4, 3.2)), *((1.0, y) for y in (0.8, 1.6, 2.4, 3.2)), (0.2, 4.0), (0.8, 4.0))
_XP = (*((0.0, round(0.4 + i * 0.4, 1)) for i in range(9)), *((1.0, round(0.4 + i * 0.4, 1)) for i in range(9)), (0.5, 0.6), (0.5, 1.4))
_BURST = Profile(63, 38, 10, 1, (("Mausrad", 0, 1), ("Logo", 1, 1)))

MICE = {
    0x2DE6: Mouse("Burst Core", 3, leds=_WHEEL_LOGO[:1], profile=Profile(63, 38, 10, 1, (("Mausrad", 0, 1),))),
    0x2DE1: Mouse("Burst Pro", 3, leds=_WHEEL_LOGO, profile=_BURST),
    0x2C88: Mouse("Kone Pro", 3, leds=_BUTTONS, profile=Profile(69, 0x26, 5, 1, (("Linke Taste", 0, 1), ("Rechte Taste", 1, 1)))),
    0x2C8B: Mouse("Kone XP", 3, leds=_XP, frame=122, stride=6, pad=0xFF, profile=Profile(
        174, 0x26, 6, 11, (("Linke Seite", 0, 9), ("Rechte Seite", 9, 9), ("Mausrad", 18, 1), ("DPI-Taste", 19, 1)), pointer=True)),
    0x2DD2: Mouse("Kone Pure Ultra", 2, "ultra", leds=((0.5, 3.4),)),
    0x2D00: Mouse("Kain 100 AIMO", 2, leds=_WHEEL_LOGO),
    0x2E27: Mouse("Kone AIMO", 1, leds=_AIMO, frame=46, stride=4),
    0x2E2C: Mouse("Kone AIMO Remastered", 1, leds=_AIMO, frame=46, stride=4),
    0x2C8E: Mouse("Kone Pro Air", 2, "air", wireless=True),
    0x2C92: Mouse("Kone Pro Air", 1, "air"),
    0x2D5F: Mouse("Kain 200 AIMO", 0, "kain", wireless=True),
    0x2D60: Mouse("Kain 200 AIMO", 0, "kain", wireless=True),
}
BOARDS = {
    (ROCCAT, 0x307A): Board("Vulcan 100 AIMO", "vulcan", 436, 443, 12, old=True),
    (ROCCAT, 0x3098): Board("Vulcan 120 AIMO", "vulcan", 436, 443, 12, old=True),
    (ROCCAT, 0x2FEE): Board("Vulcan TKL", "tkl", 436, 443, 12, old=True),
    (ROCCAT, 0x30F7): Board("Vulcan Pro", "pro", 384, 371, 12),
    (ROCCAT, 0x311A): Board("Vulcan TKL Pro", "tkl", 384, 371, 12),
    (ROCCAT, 0x2F4E): Board("Vulcan II", "ii", 396, 377),
    (ROCCAT, 0x2F09): Board("Vulcan II Mini", "mini", 345, 332, head=(2, 0xFB, 0)),
    (ROCCAT, 0x2EE2): Board("Vulcan II Max", "max", 567, 542),
    (ROCCAT, 0x314C): Board("Pyro", "pro", 378, 365),
    (ROCCAT, 0x3124): Board("Magma", "magma", 64, 26, 5),
    (ROCCAT, 0x69A0): Board("Magma Mini", "magma", 64, 26, 5),
    (TURTLE_BEACH, 0x501B): Board("Vulcan II", "ii", 396, 377),
    (TURTLE_BEACH, 0x5023): Board("Vulcan II TKL", "tkl", 436, 443, 12, old=True),
    (TURTLE_BEACH, 0x5001): Board("Vulcan II TKL Pro", "tkl-pro", 320, 284, 91, led_interface=4, head=(3, 0x0B, 1)),
}


@cache
def _layouts() -> dict:
    return json.loads(resources.files("desktopmanager").joinpath("data/roccat_keys.json").read_text())


def _hex(color: bytes) -> str:
    return "#" + bytes(color[:3]).hex()


class RoccatPanel(Panel):
    """Gemeinsames: Feature-Reports lesen, auf Bereitschaft warten, Licht übernehmen und zurückgeben."""

    ready_length = 4

    def __init__(self, port, memory: dict):
        super().__init__(port, memory)
        self.drawing = False

    def _get(self, report: int, length: int) -> bytes:
        try:
            return self.port.get_feature(report, length)
        except HidError as error:
            if error.errno == errno.ENODEV:
                raise
            raise PanelError("Das Gerät hat nicht geantwortet.") from error

    def _wait(self) -> None:
        """Das Gerät meldet in Report 04, dass es den letzten Befehl verarbeitet hat."""
        for _ in range(40):
            try:
                if self._get(0x04, self.ready_length)[1:2] == b"\x01":
                    return
            except PanelError:
                return  # nicht jedes Modell hat diesen Report
            time.sleep(0.01)

    @property
    def source(self):
        return self.port

    def _drain(self, timeout: float) -> list[bytes]:
        """Wartet kurz und holt dann alles ab. So kosten schnelle Mausbewegungen kaum Rechenzeit."""
        time.sleep(timeout)
        found = []
        while len(found) < 64 and (data := self.port.read(0)):
            found.append(data)
        return found

    def firmware(self) -> str:
        try:
            data = self._get(0x09, 9)
        except PanelError:
            return ""
        return f"{data[2] / 100:.2f}" if len(data) > 2 and data[2] else ""

    def _direct(self, on: bool) -> None:
        self.port.set_feature(bytes([0x0E, 0x06, 0x01, on, 0x00, 0xFF]))

    def draw(self, colors: dict | None) -> None:
        """Bild für das Lichtstudio, ohne es zu speichern. ``None`` gibt dem Gerät sein eigenes Licht zurück."""
        if colors is None:
            if self.drawing:
                self._direct(False)
                self._wait()
            self.drawing = False
            return
        if not self.drawing:
            self._direct(True)
            self._wait()
            self.drawing = True
        self._paint(colors)

    def _paint(self, colors: dict) -> None:
        raise NotImplementedError

    def close(self) -> None:
        self.draw(None)


class RoccatMouse(RoccatPanel):
    """Kabelmäuse. Einstellbar ist nur, was im Aufbau des Profils belegt ist."""

    note = LIGHT_ONLY

    def __init__(self, port, memory: dict, model: Mouse):
        super().__init__(port, memory)
        self.model = model
        self.raw: dict[int, bytes] = {}
        self.colors = [b"\0\0\0"] * len(model.leds)

    def leds(self) -> list | None:
        return [[number, x, y] for number, (x, y) in enumerate(self.model.leds)] or None

    def _paint(self, colors: dict) -> None:
        for number, color in colors.items():
            self.colors[number] = bytes(color[:3])
        filler = bytes([self.model.pad]) * (self.model.stride - 3)
        frame = bytes([0x0D, self.model.frame]) + b"".join(color + filler for color in self.colors)
        self.port.set_feature(frame.ljust(self.model.frame, b"\0"))

    # ---- Gespeichertes Profil ----

    def start(self) -> None:
        if self.model.profile is None and self.model.family != "ultra":
            return
        try:
            self._read()
            self.controls = self._ultra() if self.model.family == "ultra" else self._controls(self.model.profile)
            self.note = ""
        except PanelError:
            self.controls, self.max_stages = [], 0  # Aufbau unbekannt, also nichts schreiben

    def _read(self) -> None:
        if self.model.family == "ultra":
            for report in (0x06, 0x11):
                data = self._get(report, 64)
                if len(data) < 30 or data[0] != report:
                    raise PanelError("Das Profil der Maus hat einen unbekannten Aufbau.")
                self.raw[report] = data
            return
        profile = self.model.profile
        if profile.pointer:
            active = self._get(0x05, 4)[2]
            self.port.set_feature(bytes([0x04, active, 0x80, 0xFF]))
            self._wait()
        data = self._get(0x06, profile.length)
        if len(data) != profile.length or data[:2] != bytes([0x06, profile.length]):
            raise PanelError("Das Profil der Maus hat einen unbekannten Aufbau.")
        self.raw[0x06] = data

    def _change(self, report: int, changes: dict[int, int]) -> None:
        """Liest das Profil, ersetzt nur die genannten Bytes und prüft, ob die Maus sie übernommen hat."""
        self._read()
        data = bytearray(self.raw[report])
        summed = self.model.profile is not None or sum(data[:-2]) & 0xFFFF == int.from_bytes(data[-2:], "little")
        for place, value in changes.items():
            data[place] = value
        if summed:
            data[-2:] = (sum(data[:-2]) & 0xFFFF).to_bytes(2, "little")
        self.port.set_feature(bytes(data))
        self._wait()
        if self.drawing:
            self._direct(True)
        self._read()
        if any(self.raw[report][place] != value for place, value in changes.items()):
            raise PanelError("Die Maus hat den Wert nicht übernommen.")

    def _byte(self, place: int, report: int = 0x06) -> dict:
        return {"read": lambda: self.raw[report][place], "write": lambda v: self._change(report, {place: int(v)})}

    def _controls(self, profile: Profile) -> list[Control]:
        found = []
        if profile.pointer:
            self.max_stages, self.fixed_stages, self.dpi = 5, True, (50, 19000, 50)
            found += [Control("rate", "choice", "Zeiger", "Abtastrate", options=RATES, **self._byte(29)),
                      Control("snap", "switch", "Zeiger", "Linien begradigen", lambda: bool(self.raw[0x06][27]), self._byte(27)["write"])]
        effects = EFFECTS + ([[5, "Photon FX"], [9, "Ab Werk"], [0, "Aus"]] if profile.pointer else [])
        known = [effect for effect, _ in effects]
        found.append(Control("effect", "choice", "Beleuchtung", "Effekt",
                             lambda: self.raw[0x06][30] if self.raw[0x06][30] in known else known[0], self._byte(30)["write"], options=effects))
        found.append(Control("speed", "range", "Beleuchtung", "Tempo", lambda: self._speed(self.raw[0x06][31]),
                             lambda v: self._change(0x06, {31: self._speed(v)}), min=1, max=11))
        found.append(Control("brightness", "range", "Beleuchtung", "Helligkeit", lambda: round(self.raw[0x06][32] / 2.55),
                             lambda v: self._change(0x06, {32: round(v * 2.55)}), max=100, unit="%", names={"0": "aus"}))
        for name, first, count in profile.lights:
            places = [profile.colors + profile.stride * n for n in range(first, first + count)]
            found.append(Control(f"light{first}", "color", "Beleuchtung", name, lambda p=places[0]: _hex(self.raw[0x06][p : p + 3]),
                                 lambda v, places=places: self._change(0x06, {
                                     place + i: part for place in places for i, part in enumerate(bytes.fromhex(v[1:]))})))
        return found

    def _speed(self, value: int) -> int:
        """Rohwert und Anzeige: bei der Kone XP ist 11 am langsamsten, sonst 1."""
        value = max(1, min(11, value))
        return 12 - value if self.model.profile.slow == 11 else value

    def _ultra(self) -> list[Control]:
        found = [Control("rate", "choice", "Zeiger", "Abtastrate", options=RATES, **self._byte(29, 0x11)),
                 Control("snap", "switch", "Zeiger", "Linien begradigen", lambda: bool(self.raw[0x11][18]), self._byte(18, 0x11)["write"])]
        if self.raw[0x06][6] < 5:
            found.insert(0, Control("stage_number", "choice", "Zeiger", "DPI-Stufe", options=[[i, str(i + 1)] for i in range(5)], **self._byte(6)))
        return [c for c in found if c.type != "choice" or c.read() in [o[0] for o in c.options]]

    def stages(self) -> tuple[list[int], int]:
        data = self.raw[0x06]
        return [int.from_bytes(data[7 + 2 * i : 9 + 2 * i], "little") * 50 for i in range(5)], min(4, data[6])

    def set_stages(self, values: list[int], active: int) -> None:
        if len(values) != 5:
            raise ValueError("Diese Maus hat fünf feste Stufen.")
        changes = {6: active, 5: self.raw[0x06][5] | 1 << active}
        before, _ = self.stages()
        for number, dpi in enumerate(values):
            if dpi != before[number]:
                for axis in (0, 5):
                    place = 7 + 2 * (number + axis)
                    changes[place], changes[place + 1] = (dpi // 50).to_bytes(2, "little")
        self._change(0x06, changes)

    def poll(self, timeout: float = 0.1) -> dict:
        """Drückt jemand die DPI- oder Profiltaste, meldet die Maus das mit Report 03."""
        if not any(data[0] == 0x03 for data in self._drain(timeout)) or not self.raw:
            return {}
        self._read()
        values, active = self.stages() if self.max_stages else ([], 0)
        return {c.key: c.read() for c in self.controls} | ({"stages": values, "stage": active} if values else {})


class KoneProAir(RoccatPanel):
    """Funkmaus mit eigenem Protokoll. Für ihr Licht ist kein Befehl bekannt, der es der Maus zurückgibt."""

    note = BATTERY_ONLY

    def __init__(self, port, memory: dict, model: Mouse):
        super().__init__(port, memory)
        self.wireless = model.wireless

    def _ask(self, question: int) -> bytes:
        self.port.write(bytes([0x00, 0x90, question]).ljust(65, b"\0"))
        end = time.monotonic() + 0.3
        while (left := end - time.monotonic()) > 0:
            data = self.port.read(left)
            if data and data[:2] == bytes([0x90, question]) and len(data) > 10:
                return data
        raise Asleep()

    def battery(self) -> Battery | None:
        if self.wireless and self._ask(0x70)[4] == 236:  # Funk ist aus
            raise Asleep()
        percent = self._ask(0x0A)[10]
        return Battery(min(100, percent), not self.wireless)

    def firmware(self) -> str:
        return ""

    def close(self) -> None: ...


class Kain200(RoccatPanel):
    """Funkmaus, die den Akku in Fünfteln nennt"""

    note = BATTERY_ONLY

    def __init__(self, port, memory: dict, _model: Mouse):
        super().__init__(port, memory)

    def _ask(self, question: int, check: int, answer: int) -> bytes:
        self.port.set_feature(bytes([0x08, 0x03, question, 0x00, check]).ljust(22, b"\0"))
        end = time.monotonic() + 0.3
        while (left := end - time.monotonic()) > 0:
            data = self.port.read(left)
            if data and data[:3] == bytes([0x07, answer, question]) and len(data) > 8:
                return data
        raise Asleep()

    def battery(self) -> Battery | None:
        if not self._ask(0x53, 0x58, 0x07)[6]:
            raise Asleep()
        return self._level(self._ask(0x40, 0x4B, 0x04))

    def _level(self, data: bytes) -> Battery | None:
        percent = KAIN_LEVELS.get(data[5])
        return None if percent is None else Battery(percent, False)

    def poll(self, timeout: float = 0.1) -> dict:
        for data in self._drain(timeout):
            if data[:3] == b"\x07\x04\x40" and len(data) > 5 and (battery := self._level(data)):
                return {"battery": battery}
        return {}

    def firmware(self) -> str:
        return ""

    def close(self) -> None: ...


class RoccatBoard(RoccatPanel):
    """Tastaturen. Das Licht je Taste geht an einen zweiten Knoten."""

    note = BLIND
    leds_kind, fps = "keys", 20

    def __init__(self, port, memory: dict, model: Board, light):
        super().__init__(port, memory)
        self.model, self.light = model, light
        self.ready_length = 3 if model.old else 4
        self.leds_kind = "matrix" if model.keys == "magma" else "keys"
        self.version = 0
        self.plan: list = []
        self.colors: dict[int, bytes] = {}

    def start(self) -> None:
        report, length = (0x0F, 8) if self.model.old else (0x09, 9)
        data = self._get(report, length)
        self.version = data[2] if len(data) > 2 else 0
        layouts = _layouts()[self.model.keys]
        wanted = {0: "ansi", 6: "jis"}.get(data[6] if len(data) > 6 else 0, "iso")
        self.plan = layouts.get(wanted) or next(iter(layouts.values()))
        effects = [[2, "Ab Werk"], [0x0A, "Welle"]]
        if self.model.keys != "mini":  # übernimmt Dauerlicht nur, solange ein Programm sie wach hält
            effects.append([1, "Dauerlicht"])
        self.controls = [
            Control("effect", "choice", "Beleuchtung", "Effekt", remembered(self.memory, "effect", 2), self._store("effect"), options=effects),
            Control("speed", "range", "Beleuchtung", "Tempo", remembered(self.memory, "speed", 6), self._store("speed"), min=1, max=11),
            Control("brightness", "range", "Beleuchtung", "Helligkeit", remembered(self.memory, "brightness", 69), self._store("brightness"),
                    min=1, max=69),
        ]
        if self.model.keys != "mini":
            self.controls.insert(1, Control("color", "color", "Beleuchtung", "Farbe", remembered(self.memory, "color", "#5ac8fa"),
                                            self._store("color"), hint="Gilt für das Dauerlicht."))

    def firmware(self) -> str:
        return f"{self.version / 100:.2f}" if self.version else ""

    def _store(self, key: str):
        def write(value) -> None:
            before = dict(self.memory)
            self.memory[key] = value
            try:
                self._effect()
            except (HidError, PanelError):
                self.memory.clear()
                self.memory.update(before)
                raise

        return write

    def _direct(self, on: bool) -> None:
        self.port.set_feature(bytes([0x15, 0x00, on]) if self.model.old else bytes([0x0E, 0x05, on, 0x00, 0x00]))

    def _effect(self) -> None:
        """Speichert den Effekt in der Tastatur."""
        model, memory = self.model, self.memory
        effect, speed, bright = memory.get("effect", 2), memory.get("speed", 6), memory.get("brightness", 69)
        data = bytearray(model.effect)
        data[0] = 0x0D if model.old else 0x11
        first = 3 if model.effect > 255 else 2
        data[1:first] = model.effect.to_bytes(first - 1, "little")
        kind, extra, last = model.head
        data[first : first + 6] = bytes([kind, effect, speed, 0, bright, 0] if model.old else [kind, effect, speed, bright, extra, last])
        if effect == 1:
            color = bytes.fromhex(memory.get("color", "#5ac8fa")[1:])
            for number, *_ in self.plan:
                for place, value in self._places(number, color):
                    if 9 + place < model.effect - 2:
                        data[9 + place] = value
        data[-2:] = (sum(data[:-2]) & 0xFFFF).to_bytes(2, "little")
        self.port.set_feature(bytes(data))
        self._wait()
        self._direct(self.drawing)
        self._wait()

    def _places(self, number: int, color: bytes):
        """Stelle und Wert der drei Farben: Die Werte stehen in Blöcken aus ``column`` Leuchten."""
        block, row = divmod(number, self.model.column)
        return [((block * 3 + part) * self.model.column + row, value) for part, value in enumerate(color)]

    def leds(self) -> list | None:
        return [[zone, x, y] for _, zone, x, y in self.plan]

    def _paint(self, colors: dict) -> None:
        self.colors |= {zone: bytes(color[:3]) for zone, color in colors.items()}
        model, length = self.model, self.model.frame
        big = self.version % 100 >= 16 and self.version >= 100 and model.keys != "mini"
        size = bytes([length]) if length <= 255 else length.to_bytes(2, "big" if big else "little")
        packets = -(-length // 64)
        room = 64 - 2 - len(size)
        # Die alte Reihe zählt den Kopf nur im ersten Paket, die neue wiederholt ihn und lässt Platz für die Größe.
        body = bytearray(64 * packets)
        for number, zone, *_ in self.plan:
            for place, value in self._places(number, self.colors.get(zone, b"\0\0\0")):
                if place < len(body):
                    body[place] = value
        if model.old:
            stream = (b"\xa1\x01" + size + body)[: 64 * packets]
            frames = [stream[i : i + 64] for i in range(0, len(stream), 64)]
        else:
            frames = [bytes([0xA1, i + 1]) + (size if i == 0 else bytes(len(size))) + bytes(body[i * room : (i + 1) * room])
                      for i in range(packets)]
        for frame in frames:
            self.light.write(b"\0" + bytes(frame))
        while self.light.read(0):
            pass
        self.light.read(0.02)

    def close(self) -> None:
        try:
            super().close()
        finally:
            self.light.close()


def model_of(vid: int, pid: int) -> Mouse | Board | None:
    return MICE.get(pid) if vid == ROCCAT and pid in MICE else BOARDS.get((vid, pid))


def control_node(model: Mouse | Board, family: list):
    """Der Knoten, der die Befehle versteht. Der Report-Descriptor zählt mehr als die Nummer des Interfaces."""
    if isinstance(model, Mouse) and model.family in ("air", "kain"):
        return next((n for n in family if n.interface == model.interface), None)
    fitting = [n for n in family if n.has(feature=0x0D if isinstance(model, Mouse) or model.old else 0x11)]
    wanted = model.interface if isinstance(model, Mouse) else 1
    return next((n for n in fitting or family if n.interface == wanted), fitting[0] if fitting else None)


def light_node(model: Board, family: list):
    return next((n for n in family if n.interface == model.led_interface), None)


def build(port, memory: dict, model: Mouse | Board, light=None) -> Panel:
    if isinstance(model, Board):
        return RoccatBoard(port, memory, model, light)
    return {"air": KoneProAir, "kain": Kain200}.get(model.family, RoccatMouse)(port, memory, model)
