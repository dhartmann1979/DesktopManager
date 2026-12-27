"""Razer-Mäuse über Bluetooth: Befehle und Antworten laufen über einen eigenen Dienst neben dem normalen Maus-Dienst.

Jede Anfrage beginnt mit acht Byte: Nummer, Länge der Daten, zwei Nullen und ein Schlüssel aus vier Byte. Das Gerät antwortet
mit einem Kopf gleicher Bauart, der Stand steht in Byte 7, danach kommen die Daten in Stücken zu höchstens 20 Byte.
Entschlüsselt und an der Basilisk V3 Pro geprüft hat das Protokoll OpenSnek (https://github.com/gh123man/opensnek, Apache-2.0).
Über Bluetooth gibt es damit weniger als am Kabel: keine Abtastrate und beim Licht drei Zonen statt einzelner LEDs.
"""

from __future__ import annotations

import logging
import os
import select
import time

from . import studio
from .bluez import BusError, Gatt
from .controls import Control
from .hid import VID_RAZER, HidNode
from .hidpp import Battery
from .lighting import EXTRA, rgb
from .razer import LIGHT, MAX_STAGES, Asleep, Model, RazerError, places, release, zone_caps, zone_light
from .workers import RazerWorker

log = logging.getLogger(__name__)

VID_BLUETOOTH = 0x068E  # unter dieser Kennung melden sich Razer-Mäuse über Bluetooth
WRITE, NOTIFY = (f"5240152{n}-f97c-7f90-0e7f-6c6f4e36db1c" for n in (4, 5))
OK, FAILED, UNSUPPORTED = 2, 3, 5
WIRED = 0x00AA  # dieselbe Maus am Kabel
LIGHT_USUAL = {**LIGHT, "effect": "static", "color": "#ffffff", "logo": "#ffffff", "speed": 50, "direction": 1}
CHUNK, ANSWER_TIME = 20, 1.5
STAGES_READ, STAGES_WRITE = b"\x0b\x84\1\0", b"\x0b\x04\1\0"
IDLE_READ, IDLE_WRITE = b"\x05\x84\0\0", b"\x05\x04\0\0"
FIRMWARE = b"\0\x81\0\0"
LEVEL, CHARGING = b"\x05\x81\0\1", b"\x05\x85\0\1"
BRIGHT_READ, BRIGHT_WRITE, LIGHT_READ, LIGHT_WRITE = b"\x10\x85\1", b"\x10\x05\1", b"\x10\x83\0", b"\x10\x03\0"  # dahinter die LED
LIGHT_SIZE = 10
ZONE_LEDS = {"scroll": range(1), "logo": range(1, 2), "strip": range(2, 13)}  # Plätze im Lichtstudio, dieselben wie am Kabel
MODELS = {0x00AC: Model(
    pid=0x00AC, name="Basilisk V3 Pro", kind="mouse", link="bluetooth", battery=1, idle=1, stages=1, dpi_max=30000,
    zones=tuple({"zone": zone, "led": led, "proto": "ble", "effects": {"static": 1, "spectrum": 1, "wave": 1, "none": 1}}
                for zone, led in (("strip", 0x0A), ("logo", 0x04), ("scroll", 0x01))),
    bright=tuple({"zone": zone, "led": led, "proto": "ble"} for zone, led in (("strip", 0x0A), ("logo", 0x04), ("scroll", 0x01))),
)}


def served(node: HidNode) -> bool:
    return node.bluetooth and node.vid in (VID_RAZER, VID_BLUETOOTH) and node.pid in MODELS


class BluePort:
    """Verbindung zum Dienst der Maus. Sie entsteht beim ersten Befehl und nach jedem Abreißen neu."""

    def __init__(self, connect):
        self.connect = connect
        self.link, self.fd, self.number = None, -1, 0x30

    @property
    def connected(self) -> bool:
        return self.fd >= 0

    def fileno(self) -> int:
        return self.fd

    def close(self) -> None:
        if self.fd >= 0:
            os.close(self.fd)
        if self.link:
            self.link.close()
        self.link, self.fd = None, -1

    def _open(self) -> None:
        if self.connected:
            return
        self.close()
        self.link = self.connect()
        self.fd = self.link.listen(NOTIFY)

    def read(self, timeout: float) -> bytes | None:
        """Eine Meldung, oder None, wenn keine kommt oder die Verbindung weg ist"""
        if not self.connected or not select.select([self.fd], [], [], max(0, timeout))[0]:
            return None
        try:
            data = os.read(self.fd, 512)
        except OSError:
            data = b""
        if not data:
            self.close()
        return data or None

    def ask(self, key: bytes, payload: bytes = b"") -> bytes:
        for last in (False, True):
            try:
                return self._exchange(key, payload)
            except BusError as error:
                problem = self._lost(error)
                if last or not isinstance(problem, Asleep):
                    raise problem from error
        raise Asleep()

    def _lost(self, error: BusError) -> RazerError:
        self.close()
        if error.name == "missing":
            return RazerError("Die Maus bietet ihren Einstell-Dienst über Bluetooth nicht an. Trenne sie und verbinde sie neu.")
        return Asleep()

    def _exchange(self, key: bytes, payload: bytes) -> bytes:
        self._open()
        while self.read(0):  # Reste einer früheren Anfrage
            pass
        self._open()
        self.number = (self.number + 1) & 0xFF
        self.link.write(WRITE, bytes([self.number, len(payload), 0, 0]) + key)
        for at in range(0, len(payload), CHUNK):
            self.link.write(WRITE, payload[at : at + CHUNK])
        end, size, data = time.monotonic() + ANSWER_TIME, None, b""
        while size is None or len(data) < size:
            part = self.read(end - time.monotonic())
            if part is None:
                raise BusError("Keine Antwort", "timeout")
            if size is not None:
                data += part
            elif len(part) >= 8 and part[0] == self.number and part[7] in (OK, FAILED, UNSUPPORTED):
                if part[7] == UNSUPPORTED:
                    raise RazerError("Das Gerät kennt diese Einstellung nicht.")
                if part[7] == FAILED:
                    raise RazerError("Das Gerät hat die Einstellung abgelehnt.")
                size = part[1]
        return data[:size]


class BlueDevice:
    """Dieselben Aufrufe wie ``razer.RazerDevice``, nur über Bluetooth"""

    effects = ("static", "cycle", "wave", "off")
    blends = False

    def __init__(self, port: BluePort, model: Model, sleep=time.sleep):
        self.port, self.model, self.sleep = port, model, sleep
        self._shown: dict[str, bytes] = {}
        self.before: dict[int, bytes] = {}  # was die Zonen vor dem Lichtstudio zeigten

    def _number(self, key: bytes, size: int) -> int:
        data = self.port.ask(key)
        if len(data) < size:
            raise RazerError("Das Gerät hat unvollständig geantwortet.")
        return int.from_bytes(data[:size], "little")

    def firmware(self) -> str:
        try:
            return release(self.port.ask(FIRMWARE).ljust(7, b"\0"))
        except Asleep:
            raise
        except RazerError:
            return ""

    def receiver_firmware(self) -> str:
        return ""

    def battery(self) -> Battery:
        level = self._number(LEVEL, 1)
        charging = self._number(CHARGING, 1) == 1
        return Battery(round(level * 100 / 255), charging, charging and level >= 254)

    # ---- DPI ----

    def _table(self) -> tuple[int, int, list[list[int]], int]:
        """(Kennung der aktiven Stufe, Zahl der Stufen, je Stufe Kennung und DPI waagerecht und senkrecht, letztes Byte)"""
        data = self.port.ask(STAGES_READ)
        count = data[1] if len(data) > 1 else 0
        if not 1 <= count <= MAX_STAGES or len(data) < 2 + 7 * count - 2:
            raise RazerError("Das Gerät hat unvollständig geantwortet.")
        rows, marker = [], 3
        for at in range(2, min(len(data), 2 + 7 * MAX_STAGES), 7):
            if len(row := data[at : at + 5]) == 5:
                rows.append([row[0], int.from_bytes(row[1:3], "little"), int.from_bytes(row[3:5], "little")])
            if at + 6 < len(data):  # bei fünf Stufen fehlt das letzte Byte der Antwort, dann gilt das der Stufe davor
                marker = data[at + 6]
        return data[0], count, rows, marker

    def stages(self) -> tuple[list[int], int]:
        active, count, rows, _ = self._table()
        rows = rows[:count]
        ids = [row[0] for row in rows]
        place = ids.index(active) if active in ids else active - 1 if 1 <= active <= count else 0
        return [row[1] for row in rows], place

    def set_stages(self, values: list[int], active: int) -> None:
        if not 1 <= len(values) <= MAX_STAGES:
            raise ValueError("Möglich sind eine bis fünf Stufen.")
        values = [max(100, min(self.model.dpi_max, int(value))) for value in values]
        active = max(0, min(active, len(values) - 1))
        _, _, rows, marker = self._table()
        while len(rows) < MAX_STAGES:  # das Gerät erwartet immer fünf Plätze
            rows.append([(rows[-1][0] + 1) & 0xFF, *rows[-1][1:]])
        for place, row in enumerate(rows):
            value = values[0] if len(values) == 1 else values[place] if place < len(values) else row[1]
            if value != row[1]:  # sonst behält eine eigene senkrechte Auflösung ihren Wert
                row[1:] = value, value
        data = bytes([rows[active][0], len(values)])
        for place, (number, across, down) in enumerate(rows):
            data += bytes([number]) + across.to_bytes(2, "little") + down.to_bytes(2, "little") + bytes([0, marker if place == 4 else 0])
        self.port.ask(STAGES_WRITE, data + b"\0")
        for _ in range(5):  # Das Gerät nennt noch einen Moment lang die alten Werte
            if self.stages() == (values, active):
                return
            self.sleep(0.1)

    # ---- Licht ----

    def brightness(self) -> int:
        return self._number(BRIGHT_READ + bytes([self.model.bright[0]["led"]]), 1)

    def set_brightness(self, value: int) -> None:
        for entry in self.model.bright:
            self.port.ask(BRIGHT_WRITE + bytes([entry["led"]]), bytes([value]))

    def zone_brightness(self) -> dict[str, int]:
        return {entry["zone"]: self._number(BRIGHT_READ + bytes([entry["led"]]), 1) for entry in self.model.bright}

    def set_zone_brightness(self, zone: str, value: int) -> None:
        for entry in self.model.bright:
            if entry["zone"] == zone:
                self.port.ask(BRIGHT_WRITE + bytes([entry["led"]]), bytes([value]))

    @property
    def zones(self) -> list[dict]:
        return zone_caps(self.model.zones, self.effects)

    @property
    def leds(self) -> dict:
        """Dieselben Plätze wie am Kabel, damit ein Entwurf überall passt. Der Streifen zeigt hier nur eine Farbe."""
        plan = places()[f"{WIRED:04x}"]
        return studio.around(self.model.kind, [EXTRA + i for i in range(13)], 6, plan)

    @staticmethod
    def _body(light: dict) -> bytes:
        body = {"cycle": b"\3", "wave": bytes([4, 2 if light["direction"] in (6, 7) else 1, 0x28])}.get(light["effect"])
        color = b"\0\0\0" if light["effect"] == "off" else rgb(light["color"])
        return (body or b"\1\0\0\1" + color).ljust(LIGHT_SIZE, b"\0")

    def _state(self, led: int) -> bytes:
        try:
            return self.port.ask(LIGHT_READ + bytes([led]))
        except Asleep:
            raise
        except RazerError:
            return b""

    def show(self, light: dict, *, keep: bool = True) -> None:
        self._put({zone["led"]: self._body(zone_light({**LIGHT_USUAL, **light}, zone["zone"])) for zone in self.model.zones})

    def _put(self, wanted: dict[int, bytes]) -> None:
        self._shown = {}
        for led, body in wanted.items():
            self.port.ask(LIGHT_WRITE + bytes([led]), body)
        # Eine Schwester, die Basilisk V4 HyperSpeed, bestätigt jeden Befehl und tut trotzdem nichts. Deshalb nachsehen.
        for attempt in range(5):
            wanted = {led: body for led, body in wanted.items() if self._state(led) not in (body, b"")}
            if not wanted:
                return
            if attempt < 4:
                self.sleep(0.1)
        raise RazerError("Die Maus hat das Licht über Bluetooth nicht übernommen.")

    def renew(self, light: dict) -> None:
        """Nach dem Verbinden: Die Maus vergisst über Bluetooth gesetztes Licht beim Ausschalten."""
        for zone in self.model.zones:
            body = self._body(zone_light({**LIGHT_USUAL, **light}, zone["zone"]))
            if self._state(zone["led"]) not in (body, b""):
                self._put({zone["led"]: body})

    def forget(self) -> None:
        self._shown = {}
        if not self.before:
            self.before = {zone["led"]: state for zone in self.model.zones if len(state := self._state(zone["led"])) == LIGHT_SIZE}

    def frame(self, colors: dict[int, tuple[int, int, int]]) -> None:
        for zone in self.model.zones:
            lit = [colors.get(EXTRA + led, (0, 0, 0)) for led in ZONE_LEDS[zone["zone"]]]
            body = b"\1\0\0\1" + bytes(round(sum(part) / len(lit)) for part in zip(*lit, strict=True)) + b"\0\0\0"
            if self._shown.get(zone["zone"]) != body:
                self.port.ask(LIGHT_WRITE + bytes([zone["led"]]), body)
                self._shown[zone["zone"]] = body

    def restore(self) -> bool:
        """Wieder das Licht von vor dem Lichtstudio, falls die Maus es genannt hat"""
        before, self.before = self.before, {}
        if before:
            self._put(before)
        return bool(before)

    # ---- Regler ----

    def controls(self) -> list[Control]:
        return [Control("idle", "range", "Energie", "Ruhezustand bei Pause", lambda: round(self._number(IDLE_READ, 2) / 60),
                        lambda minutes: self.port.ask(IDLE_WRITE, (minutes * 60).to_bytes(2, "little")), min=1, max=15, unit="Min.")]


class BlueWorker(RazerWorker):
    """Für die Maus gilt dieselbe Kennung wie am Kabel und am Empfänger, deshalb bleibt sie in der App ein einziges Gerät."""

    def __init__(self, manager, node: HidNode):
        super().__init__(manager, node, MODELS[node.pid])

    def open_port(self) -> BluePort:
        if type(self.node) is not HidNode:  # nachgebaut
            return self.node.open()
        ids = tuple((vid, self.node.pid) for vid in (VID_BLUETOOTH, VID_RAZER))
        return BluePort(lambda: Gatt(self.node.uniq, ids))

    def make_device(self) -> BlueDevice:
        return BlueDevice(self.port, self.model)

    def _load(self) -> None:
        super()._load()
        light = self._unlit() if self.devices[self.id]["settings"].get("dark") else self._light()
        if light["source"] == "app" and not self.owed:
            try:
                self.device.renew(light)
            except RazerError as error:
                log.info("%s light: %s", self.id, error)

    def _end_studio(self) -> None:
        if self.changed or self._light()["source"] == "app" or not self.device.restore():
            super()._end_studio()
        self.painting = self.owed = self.changed = False
        self.device.before = {}

    def pause(self, unheard: float = 0.1, port=None, *, only_errors: bool = False) -> float:
        if self.port.connected:
            return super().pause(unheard, port, only_errors=only_errors)
        self.wake.wait(self.due() - time.monotonic())
        return 0
