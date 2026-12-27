"""Royal Kludge RK-M75 mit ISO-Tasten (258A:01AC) am USB-Kabel: Licht je Taste, Effekte und Lautstärke auf dem Display.

Alles läuft über Feature-Report 9 mit 520 Byte: Befehl, Teil, Profil, Pakete, Paketnummer, Länge, Daten. Befehle ab
``80`` lesen. Das Protokoll stammt von Schwestermodellen, der Tastenplan aus der Gerätedatei von RK für genau diese PID.
Quellen und offene Punkte stehen in docs/PROTOKOLLE.md. Firmware schreibt dieses Modul nicht. Am Funk-Empfänger gehen
Akku und Einstellungen, aber keine Bilder.
"""

from __future__ import annotations

import errno
import logging
import math
import subprocess
import time
from collections.abc import Callable
from datetime import datetime

from .controls import Control
from .hid import HidError, HidNode
from .hidpp import Battery
from .keys import zone_of
from .panel import Asleep, Panel, PanelWorker
from .workers import PanelError

log = logging.getLogger(__name__)

VID, PID = 0x258A, 0x01AC
NAME = "Royal Kludge RK-M75"
REPORT, SIZE = 9, 520
IDENTITY = bytes((6, 0, 0, 0, 0, 0x1E))  # so meldet sich laut RK genau dieses Modell

SET_PROFILE, SET_COLORS, FRAME, STATUS = 0x04, 0x06, 0x08, 0x0B
INFO, PROFILE, COLORS = 0x82, 0x84, 0x86
PROFILE_SIZE, PROFILE_END = 128, b"\x5a\xa5"
LEDS = 126
SPARE = 125  # Platz ohne Leuchte

# Stellen im Profil
SHARED, BRIGHTNESS, SPEED, COLOR, OWN, EFFECT, OWN_GROUP = 5, 6, 7, 8, 9, 10, 11
WIN_LOCK, ARROWS, SLEEP, PER_EFFECT = 15, 17, 24, 56
PICTURE = 19
EFFECTS = [[0, "Aus"], [1, "Dauerlicht"], [2, "Atmen"], [3, "Regenbogen"], [4, "Aufblitzen"], [5, "Regentropfen"], [6, "Regenbogenrad"],
           [7, "Wellenring"], [8, "Sternenfunkeln"], [9, "Leuchtspur"], [10, "Schlange"], [11, "Neonstrom"], [12, "Tastendruck"],
           [13, "Sinuswelle"], [14, "Seitenlauf"], [15, "Windmühle"], [16, "Wasserfall"], [17, "Aufblühen"], [PICTURE, "Gespeichertes Bild"]]
COLOR_NAMES = [[0, "Rot"], [1, "Grün"], [2, "Blau"], [3, "Gelb"], [4, "Pink"], [5, "Türkis"], [6, "Weiß"], [7, "Bunt"]]
FN = 0x65  # hat keinen eigenen HID-Code und bekommt die Nummer der Menütaste

# HID-Usage -> Leuchte, Spalte mal sechs plus Reihe
KEYS = {
    0x29: 0, **{0x3A + i: 12 + 6 * i for i in range(12)}, 0x4C: 84,
    0x35: 1, **{0x1E + i: 7 + 6 * i for i in range(10)}, 0x2D: 67, 0x2E: 73, 0x2A: 79, 0x4A: 91,
    0x2B: 2, **{u: 8 + 6 * i for i, u in enumerate((0x14, 0x1A, 0x08, 0x15, 0x17, 0x1C, 0x18, 0x0C, 0x12, 0x13, 0x2F, 0x30))}, 0x28: 81, 0x4B: 92,
    0x39: 3, **{u: 9 + 6 * i for i, u in enumerate((0x04, 0x16, 0x07, 0x09, 0x0A, 0x0B, 0x0D, 0x0E, 0x0F, 0x33, 0x34, 0x32))}, 0x4E: 93,
    0xE1: 4, 0x64: 76, **{u: 10 + 6 * i for i, u in enumerate((0x1D, 0x1B, 0x06, 0x19, 0x05, 0x11, 0x10, 0x36, 0x37, 0x38))}, 0xE5: 82, 0x52: 88,
    0xE0: 5, 0xE3: 11, 0xE2: 17, 0x2C: 35, 0xE6: 53, FN: 59, 0xE4: 65, 0x50: 83, 0x51: 89, 0x4F: 95,
}
# RK nennt für die Reihe über der Leertaste eine zweite Zählung: „<“ steht vorn, alles andere rückt eine Spalte weiter
SHIFTED = {**KEYS, 0x64: 10, **{u: 16 + 6 * i for i, u in enumerate((0x1D, 0x1B, 0x06, 0x19, 0x05, 0x11, 0x10, 0x36, 0x37, 0x38))}, 0xE5: 76, 0x52: 82}

CHECK_FIRST = sorted({*KEYS.values(), *SHIFTED.values()}, key=lambda led: (led % 6, led // 6))  # Reihe für Reihe von links
CHECK_REST = [led for led in range(126) if led not in CHECK_FIRST]  # falls danach noch Tasten fehlen
LAMP = b"\xff\xff\xff"

KEEP = 0.25  # nach etwa einer Sekunde ohne neues Bild zeigt die Tastatur wieder ihr eigenes Licht
STATUS_EVERY = 2.0  # so oft wie das Programm von RK
LOOK_EVERY = 5.0


def packet(command: int, data: bytes = b"", *, part: int = 0, length: int | None = None) -> bytes:
    size = len(data) if length is None else length
    return (bytes((REPORT, command, part, 0, 1, 0)) + size.to_bytes(2, "little") + data).ljust(SIZE, b"\0")


def status(volume: int, now: datetime) -> bytes:
    """Lautstärke und Uhrzeit, der Sonntag ist Tag 0. Die zwei Nullen sind Plätze für CPU und Speicher. Die M75 zeigt nur die Lautstärke."""
    return packet(STATUS, bytes((volume, 0, 0)) + now.year.to_bytes(2, "little")
                  + bytes((now.month, now.day, now.hour, now.minute, now.second, now.isoweekday() % 7, 0, 0, 0)))


def volume() -> int:
    """Lautstärke der Standardausgabe in Prozent, 0 ohne Soundserver"""
    try:
        text = subprocess.run(["pactl", "get-sink-volume", "@DEFAULT_SINK@"], capture_output=True, text=True, timeout=2, check=False).stdout
        return min(100, max((int(word[:-1]) for word in text.split() if word.endswith("%") and word[:-1].isdigit()), default=0))
    except (OSError, subprocess.TimeoutExpired):
        return 0


class Board(Panel):
    """Was am Kabel und über Funk gleich ist: 128 Byte Einstellungen, die immer als Ganzes gelesen und geschrieben werden"""

    def __init__(self, port, memory: dict):
        super().__init__(port, memory)
        self.profile = b""
        self.frame: bytes | None = None  # läuft gerade

    def _read_profile(self) -> bytes:
        raise NotImplementedError

    def _write_profile(self, data: bytes) -> None:
        raise NotImplementedError

    def _load(self) -> None:
        data = self._read_profile()
        if data[-2:] != PROFILE_END or data[SHARED] > 1:
            raise PanelError("Die Einstellungen der Tastatur haben einen unbekannten Aufbau.")
        self.profile = data

    def _change(self, changes: Callable[[], dict[int, int]]) -> None:
        """Liest frisch, ersetzt nur die genannten Bytes und prüft, ob die Tastatur sie übernommen hat."""
        self._load()
        places = changes()
        if all(self.profile[place] == value for place, value in places.items()):
            return
        data = bytearray(self.profile)
        for place, value in places.items():
            data[place] = value
        self._write_profile(bytes(data))
        self._load()
        if any(self.profile[place] != value for place, value in places.items()):
            raise PanelError("Die Tastatur hat den Wert nicht übernommen.")

    def _effect(self) -> int:
        return PICTURE if self.profile[OWN] == 1 else self.profile[EFFECT]

    def dark(self) -> bool:
        return self.profile[OWN] == 0 and self.profile[EFFECT] == 0 and self.frame is None

    def _set_dark(self, value: dict) -> None:
        """Licht aus und wieder so an, wie es war. ``studio``: Gerade malte das Lichtstudio, der Manager holt es danach zurück."""
        if value["off"]:
            self._load()
            before = {str(place): self.profile[place] for place in (OWN, EFFECT, OWN_GROUP)}
            self.memory["before_off"] = {"profile": before, "studio": bool(value.get("studio"))}
            self._change(lambda: {OWN: 0, EFFECT: 0})
            return
        before = self.memory.pop("before_off", {}).get("profile") or {}
        self._change(lambda: {int(place): byte for place, byte in before.items()} or {OWN: 0, EFFECT: 1})

    def _slot(self) -> int:
        return PER_EFFECT + 2 * self.profile[EFFECT]

    def _light(self) -> tuple[int, int, int]:
        """Helligkeit, Tempo und Farbe des laufenden Effekts"""
        if self.profile[SHARED]:
            return self.profile[BRIGHTNESS], self.profile[SPEED], self.profile[COLOR] & 0x0F
        bright, mixed = self.profile[self._slot() : self._slot() + 2]
        return bright, mixed >> 4, mixed & 0x0F

    def _set_light(self, what: int, value: int) -> None:
        def changes() -> dict[int, int]:
            if not self.profile[EFFECT]:
                raise ValueError("Das Licht ist aus. Wähle zuerst einen Effekt.")
            if self.profile[SHARED]:
                return {(BRIGHTNESS, SPEED, COLOR)[what]: value}
            _, speed, color = self._light()
            return {self._slot(): value} if what == 0 else {self._slot() + 1: value << 4 | color if what == 1 else speed << 4 | value}

        self._change(changes)

    def _set_effect(self, value: int) -> None:
        self._change(lambda: {OWN: 1, EFFECT: PICTURE, OWN_GROUP: 0x20} if value == PICTURE else {OWN: 0, EFFECT: value})

    def _byte(self, place: int) -> dict:
        return {"read": lambda: bool(self.profile[place]), "write": lambda v: self._change(lambda: {place: int(v)})}

    def _light_controls(self) -> list[Control]:
        light = "Beleuchtung"
        effects = EFFECTS if self._effect() in dict(EFFECTS) else [*EFFECTS, [self._effect(), f"Effekt {self._effect()}"]]
        return [
            Control("effect", "choice", light, "Effekt", self._effect, self._set_effect, options=effects,
                    hint="„Gespeichertes Bild“ übernimmt das letzte Bild aus dem Lichtstudio in die Tastatur."),
            Control("tint", "choice", light, "Farbe", lambda: min(7, self._light()[2]), lambda v: self._set_light(2, v), options=COLOR_NAMES,
                    hint="Regenbogen, Windmühle, Wasserfall und Aufblühen haben feste Farben."),
            Control("brightness", "range", light, "Helligkeit", lambda: min(20, self._light()[0]), lambda v: self._set_light(0, v), max=20, step=5),
            Control("speed", "range", light, "Tempo", lambda: min(4, self._light()[1]) + 1, lambda v: self._set_light(1, v - 1), min=1, max=5),
        ]

    def _board_controls(self) -> list[Control]:
        return [
            Control("win_lock", "switch", "Tastatur", "Super-Taste sperren", **self._byte(WIN_LOCK)),
            Control("arrows", "switch", "Tastatur", "WASD und Pfeiltasten tauschen", **self._byte(ARROWS)),
            Control("sleep", "range", "Tastatur", "Schlafen nach", lambda: self.profile[SLEEP] // 2, lambda v: self._change(lambda: {SLEEP: 2 * v}),
                    max=max(60, self.profile[SLEEP] // 2), unit="min", names={"0": "nie"}),
        ]


class RkM75(Board):
    note = ""
    vivid = 60  # neben einer G915 wirkten die Farben blass
    leds_kind, fps = "keys", 25  # über 33 Bildern je Sekunde wird die Übertragung an einer M75 langsamer statt schneller

    def __init__(self, port, memory: dict, *, sleep: Callable[[float], None] = time.sleep, loudness: Callable[[], int] = volume):
        super().__init__(port, memory)
        self._sleep, self._loudness = sleep, loudness
        self.version = ""
        self.colors: dict[int, bytes] = {}  # je Zone
        self.lamp: bytes | None = None  # die eine Leuchte der Tastenprüfung, geht vor
        self.hidden = {"lamp": self._set_lamp, "keymap": self._set_keymap, "dark": self._set_dark}
        self.frame_at = self.status_at = self.look_at = -math.inf

    # ---- Lesen und schreiben ----

    def _call(self, action, *args):
        try:
            return action(*args)
        except HidError as error:
            if error.errno == errno.ENODEV:
                raise
            raise PanelError("Die Tastatur hat nicht geantwortet.") from error

    def _read(self, command: int, length: int, part: int = 0) -> bytes:
        """Nur eine Antwort mit demselben Kopf zählt. Alles andere darf nie zurückgeschrieben werden."""
        question = packet(command, part=part, length=length)
        for _ in range(3):
            self._call(self.port.set_feature, question)
            self._sleep(0.065)
            answer = self._call(self.port.get_feature, REPORT, SIZE)
            if len(answer) >= 8 + length and answer[:8] == question[:8]:
                return answer[8 : 8 + length]
        raise PanelError("Die Tastatur hat nicht wie erwartet geantwortet.")

    def start(self) -> None:
        info = self._read(INFO, 10, part=1)
        if info[:6] != IDENTITY:
            raise PanelError("Diese Tastatur meldet sich nicht als RK-M75 mit ISO-Tasten. DesktopManager stellt hier nichts ein.")
        self.version = f"V{info[8]:02x}{info[9]:02x}"  # so schreibt RK sie auch an seine Updates
        self._load()
        self.controls = self._controls()

    def firmware(self) -> str:
        return self.version

    def _read_profile(self) -> bytes:
        return self._read(PROFILE, PROFILE_SIZE)

    def _write_profile(self, data: bytes) -> None:
        self._call(self.port.set_feature, packet(SET_PROFILE, data))
        self._sleep(0.14)

    # ---- Regler ----

    def _set_effect(self, value: int) -> None:
        if value == PICTURE and self.colors:
            picture = self._picture()
            planes = b"".join(picture[part::3] for part in range(3))  # erst alle Rotwerte, dann Grün, dann Blau
            if self._read(COLORS, len(planes)) != planes:  # der Speicher hält nicht unbegrenzt viele Schreibvorgänge aus
                self._call(self.port.set_feature, packet(SET_COLORS, planes))
                self._sleep(0.16)
                stored = self._read(COLORS, len(planes))
                if any(stored) and stored != planes:  # V5008 kennt nur das Schreiben, dann kommen Nullen zurück
                    raise PanelError("Die Tastatur hat das Bild nicht übernommen.")
        super()._set_effect(value)

    def _remember(self, key: str, default) -> dict:
        return {"read": lambda: self.memory.get(key, default), "write": lambda v: self.memory.update({key: v})}

    def _controls(self) -> list[Control]:
        return [
            *self._light_controls(),
            Control("row", "choice", "Beleuchtung", "Untere Buchstabenreihe", **self._remember("row", 0), options=[[0, "Normal"], [1, "Versetzt"]],
                    hint="Leuchtet im Lichtstudio in der Reihe Y bis Minus die Nachbartaste, nimm „Versetzt“."),
            Control("status", "switch", "Display", "Lautstärke anzeigen", **self._remember("status", False),
                    hint="Zeigt die Lautstärke des Rechners auf dem Display der Tastatur."),
            *self._board_controls(),
        ]

    # ---- Licht je Taste ----

    def leds(self) -> list:
        from .studio import key_leds  # erst hier, studio lädt die Effekte

        places = {zone: (x, y) for zone, x, y in key_leds("m75")}
        return [[zone_of(usage), *places[zone_of(usage)]] for usage in KEYS]

    def key_check(self) -> dict:
        """Für die geführte Prüfung: in welcher Reihenfolge die Leuchten angehen und was die App bisher annimmt"""
        found = self.memory.get("keymap") or {}
        base = {zone_of(usage): led for usage, led in KEYS.items()}
        moved = sum(1 for led, zone in found.items() if zone and base.get(zone) != int(led))
        return {"board": "m75", "first": CHECK_FIRST, "rest": CHECK_REST, "base": {str(led): zone for zone, led in base.items()},
                "checked": len(found), "moved": moved}

    def _set_lamp(self, led: int | None) -> None:
        if led is None:
            self.lamp = None  # danach kommt das Lichtstudio oder nach einer Sekunde das eigene Licht der Tastatur zurück
        else:
            data = bytearray(3 * LEDS)
            data[3 * SPARE] = 1
            data[3 * int(led) : 3 * int(led) + 3] = LAMP
            self.lamp = packet(FRAME, bytes(data))
        if self.lamp or self.frame:
            self._show()

    def _set_keymap(self, found: dict) -> None:
        """Ergebnis der Prüfung: Leuchte -> Taste, 0 für eine Leuchte, die es nicht gibt. Leer heißt zurück zum Plan von RK."""
        known = {zone_of(usage) for usage in KEYS}
        clean = {str(int(led)): int(zone) for led, zone in found.items() if 0 <= int(led) < LEDS and (not zone or int(zone) in known)}
        self.memory["keymap"] = clean
        if not clean:
            del self.memory["keymap"]

    def _lamps(self) -> dict[int, int]:
        """Leuchte -> Taste. Geprüftes geht vor dem Plan von RK."""
        plan = {led: zone_of(usage) for usage, led in (SHIFTED if self.memory.get("row") else KEYS).items()}
        found = {int(led): zone for led, zone in (self.memory.get("keymap") or {}).items()}
        seen = set(found.values())
        return {led: zone for led, zone in ({led: zone for led, zone in plan.items() if zone not in seen} | found).items() if zone}

    def _picture(self) -> bytes:
        data = bytearray(3 * LEDS)
        for led, zone in self._lamps().items():
            data[3 * led : 3 * led + 3] = self.colors.get(zone, b"\0\0\0")
        return bytes(data)

    def draw(self, colors: dict | None) -> None:
        """Gespeichert wird nichts. Ohne neues Bild kehrt die Tastatur von selbst zu ihrem Licht zurück."""
        if colors is None:
            self.frame = None
            return
        self.colors |= {zone: bytes(color[:3]) for zone, color in colors.items()}
        data = bytearray(self._picture())
        data[3 * SPARE] = 1  # ein ganz schwarzes Bild hält ein Schwestermodell nicht, es flackert
        self.frame = packet(FRAME, bytes(data))
        if not self.lamp:
            self._show()

    def _show(self) -> None:
        self.frame_at = time.monotonic()  # auch nach einem Fehler, sonst versucht es die Schleife ohne Pause
        self._call(self.port.set_feature, self.lamp or self.frame)

    # ---- Von selbst ----

    def due(self) -> float:
        times = [math.inf]
        if self.lamp or self.frame:
            times.append(self.frame_at + KEEP)
        if self.memory.get("status"):
            times.append(self.status_at + STATUS_EVERY)
        if self.watched:
            times.append(self.look_at + LOOK_EVERY)
        return min(times)

    def poll(self, timeout: float = 0.1) -> dict:
        super().poll(timeout)
        if not self.controls:
            return {}
        if (self.lamp or self.frame) and time.monotonic() >= self.frame_at + KEEP:
            self._show()
        if self.memory.get("status") and time.monotonic() >= self.status_at + STATUS_EVERY:
            self.status_at = time.monotonic()
            self._call(self.port.set_feature, status(self._loudness(), datetime.now()))
        if self.watched and time.monotonic() >= self.look_at + LOOK_EVERY:  # Effekte wechseln auch mit Fn
            self.look_at = time.monotonic()
            before = self.profile
            self._load()
            if self.profile != before:
                return {c.key: c.read() for c in self.controls}
        return {}


def worker_for(manager, node: HidNode) -> PanelWorker | None:
    if not node.has(feature=REPORT):
        return None
    return PanelWorker(manager, node, RkM75, device_id="royalkludge-rk-m75", vendor="royalkludge", kind="keyboard", name=NAME, link="cable")


# ---- Funk-Empfänger: Akku und Einstellungen, aber keine Bilder ----

RADIO_PIDS = (0x0148, 0x0150)  # beide Kennungen haben Besitzer einer RK-M75 gemeldet, 0150 steckt auch in anderen Modellen
RADIO, RADIO_SIZE = 0x13, 20
RADIO_ID, RADIO_PUSH, RADIO_BATTERY = 0x05, 0x0A, 0x4A
RADIO_PROFILE, RADIO_SET_PROFILE = 0x44, 0x04
RADIO_PART = 14  # so viele Byte der Einstellungen passen in eine Nachricht
RADIO_NOTE = "Am Funk-Empfänger zeigt DesktopManager nur den Akkustand. Einstellen lässt sich die Tastatur am USB-Kabel."
RADIO_LIGHT = "Über Funk lassen sich Effekt, Farbe, Helligkeit und Tempo einstellen. Lichtstudio und Farbe je Taste gehen nur am USB-Kabel."


def radio_frame(command: int, argument: int = 1, rest: bytes = b"") -> bytes:
    data = (bytes((RADIO, command, argument)) + rest).ljust(RADIO_SIZE - 1, b"\0")
    return data + bytes((sum(data) & 0xFF,))


def radio_battery(data: bytes) -> Battery | None:
    """Akku aus der Antwort auf 4A oder aus einer Meldung, die der Empfänger von selbst schickt"""
    if data[1] & 0x7F == RADIO_BATTERY and data[2:5] == b"\1\0\2":
        level, flags = data[5:7]
    elif data[1] == RADIO_PUSH and data[4:6] == b"\4\5":
        level, flags = data[6:8]
    else:
        return None
    return Battery(level, bool(flags & 0xF0), full=level == 100) if 1 <= level <= 100 else None


class RkRadio(Board):
    """Spricht über den Empfänger mit der Tastatur. Eingestellt wird nur, was sich als RK-M75 mit ISO-Tasten meldet."""

    PATIENCE = 1.3
    TRIES, REST = 3, 300  # nach so vielen Fragen ohne Antwort so lange still sein, weil jede Frage die Tastatur wecken kann

    def __init__(self, port, memory: dict):
        super().__init__(port, memory)
        self.misses, self.quiet_until = 0, -math.inf
        self.pushed: list[bytes] = []  # Meldungen, die mitten in eine Frage kamen

    @property
    def source(self):
        return self.port

    @staticmethod
    def _valid(data: bytes | None) -> bool:
        return bool(data) and len(data) >= RADIO_SIZE and data[0] == RADIO and sum(data[: RADIO_SIZE - 1]) & 0xFF == data[RADIO_SIZE - 1]

    def _ask(self, command: int, argument: int = 1) -> bytes | None:
        question = radio_frame(command, argument)
        self.port.write(question)
        return self._answer(command, lambda data: data[:RADIO_SIZE] != question)

    def _answer(self, command: int, fits: Callable[[bytes], bool]) -> bytes | None:
        end = time.monotonic() + self.PATIENCE
        while (left := end - time.monotonic()) > 0:
            data = self.port.read(left)
            if not self._valid(data):
                continue
            if data[1] & 0x7F == command and fits(data):
                return data
            if data[1] == RADIO_PUSH:
                self.pushed.append(data)
        return None

    def start(self) -> None:
        self.battery()
        self.controls, self.hidden = [], {}
        answer = self._ask(RADIO_ID)
        if not answer or answer[5:11] != IDENTITY:
            return
        self.title = NAME
        try:
            self._load()
        except PanelError as error:  # dann bleibt es beim Akkustand
            log.info("RK-M75 am Funk-Empfänger: %s", error)
            return
        self.controls = [*self._light_controls(), *self._board_controls()]
        self.hidden = {"dark": self._set_dark}

    @property
    def note(self) -> str:
        return RADIO_LIGHT if self.controls else RADIO_NOTE

    def dark(self) -> bool | None:
        return super().dark() if self.controls else None

    def _read_profile(self) -> bytes:
        """Die Tastatur schickt auf eine Frage alle Teile hintereinander. Fehlt einer, zählt keiner."""
        for _ in range(3):
            self.port.write(radio_frame(RADIO_PROFILE, 1))
            parts: dict[int, bytes] = {}
            while answer := self._answer(RADIO_PROFILE, lambda data: data[2] & 0x7F > 1):
                parts[answer[3] & 0x7F] = answer[5 : 5 + min(RADIO_PART, answer[4] & 0x0F)]
                if len(parts) == answer[2] & 0x7F:
                    data = b"".join(parts[i] for i in sorted(parts))
                    if sorted(parts) == list(range(len(parts))) and len(data) >= PROFILE_SIZE:
                        return data[:PROFILE_SIZE]
                    break
        raise Asleep()

    def _write_profile(self, data: bytes) -> None:
        parts = [data[at : at + RADIO_PART] for at in range(0, len(data), RADIO_PART)]
        for number, part in enumerate(parts):
            for _ in range(5):
                self.port.write(radio_frame(RADIO_SET_PROFILE, len(parts), bytes((number, len(part))) + part))
                answer = self._answer(RADIO_SET_PROFILE, lambda data: True)
                if answer and not answer[2] & 0x80:
                    break
            else:
                raise PanelError("Die Tastatur hat die Einstellung über Funk nicht angenommen. Versuche es noch einmal.")

    def battery(self) -> Battery:
        if time.monotonic() < self.quiet_until:
            raise Asleep()
        for argument in (1, 0):  # manche Fassungen antworten nur auf eine der beiden Formen
            answer = self._ask(RADIO_BATTERY, argument)
            if answer and (found := radio_battery(answer)):
                self.misses = 0
                return found
        self.misses += 1
        if self.misses >= self.TRIES:
            self.quiet_until = time.monotonic() + self.REST
        raise Asleep()

    def poll(self, timeout: float = 0.1) -> dict:
        changes = {}
        time.sleep(timeout)
        waiting, self.pushed = self.pushed, []
        while data := waiting.pop(0) if waiting else self.port.read(0):
            if not self._valid(data) or data[1] != RADIO_PUSH:
                continue
            self.misses, self.quiet_until = 0, -math.inf  # die Tastatur ist wach oder gerade gegangen
            if found := radio_battery(data):
                changes = {"battery": found}
            elif data[4:7] == b"\4\2\0":
                changes = {"online": False}
        return changes


def radio_for(manager, node: HidNode) -> PanelWorker | None:
    if not node.has(page=0xFF02, input=RADIO, output=RADIO):
        return None
    return PanelWorker(manager, node, RkRadio, device_id="royalkludge-funk", vendor="royalkludge", kind="keyboard",
                       name="Royal Kludge Tastatur", link="radio")
