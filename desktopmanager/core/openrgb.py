"""Licht über OpenRGB, für Geräte, die DesktopManager nicht selbst beleuchten kann.

OpenRGB bringt einen Server für andere Programme mit (127.0.0.1:6742). Läuft er, nimmt DesktopManager dessen Mäuse,
Tastaturen, Headsets und Mauspads dazu. Läuft er nicht, fragt ``OpenRGB`` still weiter. Dauerhaft gespeichert wird
im Gerät nichts: Den Befehl dafür (SAVEMODE) benutzt dieses Modul nicht.
"""

from __future__ import annotations

import copy
import logging
import queue
import re
import select
import socket
import struct
import threading
import time
from dataclasses import dataclass, field

from . import brands
from .controls import Control
from .workers import PanelError, slug

log = logging.getLogger(__name__)

ADDRESS = ("127.0.0.1", 6742)
VERSION = 5  # Ab 6 ändern sich Gerätenummern und Quittungen. Der Server antwortet jedem in dessen Fassung.
RETRY, WATCH, TIMEOUT = 15, 3, 5
MAX_PACKET = 8 * 1024 * 1024
MAGIC, HEADER = b"ORGB", struct.Struct("<4sIII")
COUNT, DATA, PROTOCOL, CLIENT_NAME, LIST_UPDATED = 0, 1, 40, 50, 100
UPDATE_LEDS, UPDATE_MODE = 1050, 1101

SPEED, BRIGHTNESS, PER_LED, OWN_COLORS, RANDOM, AUTO_SAVE = 1 << 0, 1 << 4, 1 << 5, 1 << 6, 1 << 7, 1 << 9
COLORS_LED, COLORS_OWN, COLORS_RANDOM = 1, 2, 3
ONE_LED_ZONE, HIDDEN = 1 << 0, 1 << 3
NO_LED = 0xFFFFFFFF
KINDS = {5: "keyboard", 6: "mouse", 7: "mousemat", 8: "headset"}
MAX_COLORS = 8

NOTE = "Dieses Licht steuert OpenRGB. Nach einem Neustart des Geräts gilt wieder, was in ihm gespeichert ist."
MODES = {
    "direct": "Direkt", "custom": "Eigene Farben", "static": "Feste Farbe", "off": "Aus", "breathing": "Atmen", "rainbow": "Regenbogen",
    "rainbow wave": "Regenbogenwelle", "spectrum cycle": "Farbwechsel", "color cycle": "Farbwechsel", "color shift": "Farbwechsel",
    "wave": "Welle", "color wave": "Farbwelle", "reactive": "Reagiert auf Tasten", "ripple": "Kreise", "flashing": "Blinken",
    "blinking": "Blinken", "strobing": "Blitzen", "heartbeat": "Herzschlag", "rain": "Regen", "visor": "Lauflicht", "comet": "Komet",
    "starlight": "Sterne", "battery": "Akkustand",
}


class Unreadable(PanelError):
    def __init__(self):
        super().__init__("OpenRGB hat etwas Unverständliches geantwortet.")


class Reader:
    """Liest eine Antwort Feld für Feld und merkt, wenn sie zu kurz ist."""

    def __init__(self, data: bytes):
        self.data, self.at = data, 0

    def take(self, size: int) -> bytes:
        if self.at + size > len(self.data):
            raise Unreadable()
        self.at += size
        return self.data[self.at - size : self.at]

    def number(self) -> int:
        return int.from_bytes(self.take(4), "little")

    def short(self) -> int:
        return int.from_bytes(self.take(2), "little")

    def text(self) -> str:
        return self.take(self.short()).split(b"\0")[0].decode("utf-8", "replace")

    def numbers(self, count: int) -> list[int]:
        return list(struct.unpack(f"<{count}I", self.take(4 * count)))


@dataclass
class Mode:
    name: str
    value: int
    flags: int
    speed: list[int]  # kleinster, größter, jetziger Wert. Der kleinste darf die größere Zahl sein.
    brightness: list[int]
    limits: list[int]  # wie viele Farben der Modus mindestens und höchstens hat
    direction: int
    color_mode: int
    colors: list[int]

    @classmethod
    def read(cls, r: Reader, version: int) -> Mode:
        name, value, flags = r.text(), r.number(), r.number()
        speed = r.numbers(2)
        brightness = r.numbers(2) if version >= 3 else [0, 0]
        limits = r.numbers(2)
        speed.append(r.number())
        brightness.append(r.number() if version >= 3 else 0)
        direction, color_mode = r.numbers(2)
        return cls(name, value, flags, speed, brightness, limits, direction, color_mode, r.numbers(r.short()))

    def pack(self, version: int) -> bytes:
        name = self.name.encode() + b"\0"
        bright = version >= 3
        numbers = [self.value, self.flags, *self.speed[:2], *(self.brightness[:2] if bright else ()), *self.limits, self.speed[2],
                   *(self.brightness[2:] if bright else ()), self.direction, self.color_mode]
        return (struct.pack("<H", len(name)) + name + struct.pack(f"<{len(numbers)}I", *numbers)
                + struct.pack(f"<H{len(self.colors)}I", len(self.colors), *self.colors))

    @property
    def title(self) -> str:
        return MODES.get(self.name.lower(), self.name)


@dataclass
class Light:
    """Ein Gerät, wie OpenRGB es beschreibt"""

    index: int
    kind: int
    name: str
    vendor: str
    location: str
    active: int
    modes: list[Mode]
    leds: list  # [Nummer, x, y]
    colors: list[int]
    flags: int = 0
    drawing: tuple | None = field(default=None, repr=False)  # Modus und Farben vor dem ersten Bild des Lichtstudios

    @classmethod
    def read(cls, index: int, data: bytes, version: int) -> Light:
        r = Reader(data)
        if r.number() != len(data):
            raise Unreadable()
        kind, name, vendor = r.number(), r.text(), r.text() if version >= 1 else ""
        r.text(), r.text(), r.text()  # Beschreibung, Firmware und Seriennummer braucht hier niemand
        location = r.text()
        count, active = r.short(), r.number()
        modes = [Mode.read(r, version) for _ in range(count)]
        leds, start, top = [], 0, 0
        for _ in range(r.short()):
            places, size, height = _zone(r, version)
            leds += [[start + led, x, top + y] for led, x, y in places if led < size]
            start, top = start + size, top + height
        for _ in range(r.short()):
            r.text(), r.number()
        colors = r.numbers(r.short())
        flags = 0
        if version >= 5:
            for _ in range(r.short()):
                r.text()
            flags = r.number()
        if modes and active >= len(modes):
            raise Unreadable()
        return cls(index, kind, name, vendor, location, active, modes, [led for led in leds if led[0] < len(colors)], colors, flags)

    @property
    def key(self) -> str:
        return f"{self.name}|{self.location}"

    @property
    def path(self) -> str:
        found = re.search(r"/dev/hidraw\d+", self.location)
        return found[0] if found else ""

    @property
    def mode(self) -> Mode:
        return self.modes[self.active]

    def canvas(self) -> int | None:
        """Der Modus für einzeln gesetzte Farben. Einer, der jedes Bild im Gerät speichert, kommt nicht in Frage."""
        free = [i for i, m in enumerate(self.modes) if m.flags & PER_LED and not m.flags & AUTO_SAVE]
        order = ("direct", "custom", "static")
        return min(free, key=lambda i: order.index(n) if (n := self.modes[i].name.lower()) in order else 9, default=None)

    def controls(self, service) -> list[Control]:
        mode = self.mode
        group = "Beleuchtung"
        found = [Control("rgb_mode", "choice", group, "Effekt", lambda: self.active, lambda v: service.set_mode(self, v),
                         hint="Gesteuert über OpenRGB", options=[[i, m.title] for i, m in enumerate(self.modes)])]
        for key, label, flag, name in (("rgb_brightness", "Helligkeit", BRIGHTNESS, "brightness"), ("rgb_speed", "Tempo", SPEED, "speed")):
            low, high, _ = getattr(mode, name)
            if mode.flags & flag and low != high:
                found.append(Control(key, "range", group, label, lambda n=name: _share(getattr(mode, n)),
                                     lambda v, n=name: service.change(self, **{n: _scaled(getattr(mode, n), v)}), unit="%"))
        chance = [["random", "Zufällig"]] if mode.flags & RANDOM else []
        if mode.flags & PER_LED and self.colors:
            found.append(Control("rgb_color", "color", group, "Farbe", lambda: _hex(self.colors[0]),
                                 lambda v: service.fill(self, _number(v))))
        elif mode.flags & OWN_COLORS:
            for place in range(min(MAX_COLORS, max(len(mode.colors), mode.limits[0]))):
                label = "Farbe" if place == 0 else f"Farbe {place + 1}"
                found.append(Control(f"rgb_color_{place + 1}" if place else "rgb_color", "color", group, label,
                                     lambda n=place: self._own_color(n), lambda v, n=place: service.set_color(self, n, v),
                                     options=chance if place == 0 else []))
        return found

    def _own_color(self, place: int) -> str:
        if self.mode.color_mode == COLORS_RANDOM and place == 0:
            return "random"
        return _hex(self.mode.colors[place] if place < len(self.mode.colors) else 0xFFFFFF)


def _zone(r: Reader, version: int) -> tuple[list, int, int]:
    """Lage der Leuchten einer Zone, ihre Zahl und die Höhe der Zone"""
    r.text()
    _, _, _, count = r.numbers(4)
    size = r.short()
    cells = []
    if size:
        height, width = r.numbers(2)
        if size != 8 + 4 * height * width:
            raise Unreadable()
        cells = r.numbers(height * width)
    if version >= 4:
        for _ in range(r.short()):
            r.text(), r.numbers(3)
    if version >= 5 and r.number() & ONE_LED_ZONE:
        count, cells = min(count, 1), []
    if cells:
        return [[led, i % width + 0.5, i // width + 0.5] for i, led in enumerate(cells) if led != NO_LED], count, height
    return [[led, led + 0.5, 0.5] for led in range(min(count, 0xFFFF))], count, bool(count)


def _share(limits: list[int]) -> int:
    low, high, now = limits
    return max(0, min(100, round((now - low) / (high - low) * 100)))


def _scaled(limits: list[int], percent: int) -> list[int]:
    low, high, _ = limits
    return [low, high, low + round((high - low) * percent / 100)]


def _hex(color: int) -> str:
    return "#" + color.to_bytes(4, "little")[:3].hex()


def _number(color: str) -> int:
    return int.from_bytes(bytes.fromhex(color[1:]), "little")


class Client:
    """Verbindung zum Server. ``stale``: Der Server hat gemeldet, dass sich die Geräteliste geändert hat."""

    def __init__(self, address=ADDRESS):
        self.stale = False
        self.version = 0
        self.socket = socket.create_connection(address, timeout=TIMEOUT)
        try:
            self.socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            answer = self.ask(0, PROTOCOL, struct.pack("<I", VERSION))
            self.version = min(VERSION, Reader(answer).number())
            self.send(0, CLIENT_NAME, b"DesktopManager\0")
        except BaseException:
            self.close()
            raise

    def close(self) -> None:
        self.socket.close()

    def send(self, index: int, packet: int, data: bytes = b"") -> None:
        self.socket.sendall(HEADER.pack(MAGIC, index, packet, len(data)) + data)

    def _exactly(self, size: int) -> bytes:
        data = bytearray()
        while len(data) < size:
            part = self.socket.recv(size - len(data))
            if not part:
                raise ConnectionError("OpenRGB hat die Verbindung beendet")
            data += part
        return bytes(data)

    def receive(self) -> tuple[int, int, bytes]:
        magic, index, packet, size = HEADER.unpack(self._exactly(HEADER.size))
        if magic != MAGIC or size > MAX_PACKET:
            raise ConnectionError("Das ist kein OpenRGB-Server")
        data = self._exactly(size)
        if packet == LIST_UPDATED:
            self.stale = True
        return index, packet, data

    def ask(self, index: int, packet: int, data: bytes = b"") -> bytes:
        self.send(index, packet, data)
        end = time.monotonic() + TIMEOUT
        while time.monotonic() < end:
            found, kind, answer = self.receive()
            if (found, kind) == (index, packet):
                return answer
        raise TimeoutError("OpenRGB antwortet nicht")

    def light(self, index: int) -> Light:
        # Fassung 0 kennt das Feld mit der Fassung noch nicht
        return Light.read(index, self.ask(index, DATA, struct.pack("<I", self.version) if self.version else b""), self.version)

    def lights(self) -> list[Light]:
        self.stale = False
        found = []
        for index in range(Reader(self.ask(0, COUNT)).number()):
            if self.stale:  # die Nummern gelten nicht mehr
                break
            try:
                light = self.light(index)
            except Unreadable as error:
                log.info("OpenRGB, Gerät %d: %s", index, error)
                continue
            if light.kind in KINDS and light.modes and not light.flags & HIDDEN:
                found.append(light)
        return found

    def set_mode(self, light: Light, place: int) -> None:
        self._sized(light, UPDATE_MODE, struct.pack("<I", place) + light.modes[place].pack(self.version))

    def set_colors(self, light: Light, colors: list[int]) -> None:
        self._sized(light, UPDATE_LEDS, struct.pack(f"<H{len(colors)}I", len(colors), *colors))

    def _sized(self, light: Light, packet: int, data: bytes) -> None:
        self.send(light.index, packet, struct.pack("<I", len(data) + 4) + data)


class OpenRGB(threading.Thread):
    """Hält die Lichter aktuell und ruft ``changed`` bei Änderungen auf. ``watching``: Ist das Fenster offen?"""

    def __init__(self, changed, report, watching=lambda: False, address=ADDRESS):
        super().__init__(name="openrgb", daemon=True)
        self.changed, self.report, self.watching, self.address = changed, report, watching, address
        self.lights: list[Light] = []
        self.jobs: queue.Queue = queue.Queue()
        self.frames: dict[str, dict | None] = {}
        self.client: Client | None = None
        self.stopping = threading.Event()
        self.own = lambda: False  # Belegt DesktopManager den Anschluss selbst, wäre die Gegenstelle die eigene App
        self._bell, self._ear = socket.socketpair()
        self._bell.setblocking(False)

    # ---- Aufträge aus anderen Threads ----

    def submit(self, key: str, device_id: str, name: str, value) -> None:
        self.jobs.put((key, device_id, name, value))
        self._ring()

    def show_frame(self, key: str, colors: dict | None) -> None:
        """Farben je Leuchte als (r, g, b). ``None`` gibt das Gerät zurück. Nur das neueste Bild zählt."""
        self.frames[key] = colors
        self._ring()

    def stop(self) -> None:
        self.stopping.set()
        self._ring()

    def _ring(self) -> None:
        try:
            self._bell.send(b"\0")
        except OSError:
            pass  # Es klingelt schon, oder der Dienst ist zu Ende

    # ---- Thread ----

    def run(self) -> None:
        while not self.stopping.is_set():
            if self.own():
                self.stopping.wait(RETRY)
                continue
            try:
                self.client = Client(self.address)
                log.info("OpenRGB verbunden, Fassung %d", self.client.version)
                self._serve()
            except (OSError, PanelError) as error:
                log.debug("OpenRGB: %s", error)
            except Exception:
                log.exception("OpenRGB")
            finally:
                if self.client:
                    self.client.close()
                    self.client = None
            if self.lights:
                self.lights = []
                self.changed()
            self._refuse()
            self.stopping.wait(RETRY)

    def _serve(self) -> None:
        self._load()
        seen = time.monotonic()
        while not self.stopping.is_set():
            if self.client.stale:
                self._load()
            ready, _, _ = select.select([self.client.socket, self._ear], [], [], WATCH)
            if self._ear in ready:
                self._ear.recv(4096)
            if self.client.socket in ready:
                self.client.receive()
            if self.client.stale:
                self._load()
            self._work()
            if self.watching() and time.monotonic() - seen >= WATCH:
                seen = time.monotonic()
                try:
                    self._look()
                except PanelError as error:
                    log.info("OpenRGB: %s", error)
        for light in self.lights:
            self._release(light)

    def _load(self) -> None:
        kept = {light.key: light.drawing for light in self.lights}
        lights = self.client.lights()
        for light in lights:
            light.drawing = kept.get(light.key)
        self.lights = lights
        self.changed()

    def _look(self) -> None:
        """Holt nach, was jemand in OpenRGB selbst umgestellt hat."""
        moved = False
        for light in self.lights:
            if light.drawing is None:
                before = copy.deepcopy((light.active, light.modes, light.colors))
                self._reread(light)
                moved |= before != (light.active, light.modes, light.colors)
        if moved:
            self.changed()

    def _reread(self, light: Light) -> None:
        now = self.client.light(light.index)
        if self.client.stale or now.key != light.key:
            self.client.stale = True
            raise PanelError("Die Geräte in OpenRGB haben sich gerade geändert. Versuche es noch einmal.")
        light.modes, light.active, light.colors = now.modes, now.active, now.colors

    def _find(self, key: str) -> Light | None:
        return next((light for light in self.lights if light.key == key), None)

    def _work(self) -> None:
        orders = []
        while not self.jobs.empty():
            orders.append(self.jobs.get_nowait())
        for place, (key, device_id, name, value) in enumerate(orders):
            if any(later[:3] == (key, device_id, name) for later in orders[place + 1 :]):
                self.report(device_id, name, "")
                continue
            text = ""
            try:
                self._write(key, name, value)
            except (PanelError, ValueError) as error:
                text = str(error)
            except OSError:
                self.report(device_id, name, "OpenRGB antwortet nicht mehr.")
                raise
            self.changed()
            self.report(device_id, name, text)
        for key in list(self.frames):
            colors = self.frames.pop(key)
            if light := self._find(key):
                try:
                    self.draw(light, colors)
                except PanelError as error:
                    log.info("OpenRGB: %s", error)

    def _write(self, key: str, name: str, value) -> None:
        light = self._find(key)
        control = next((c for c in light.controls(self) if c.key == name), None) if light else None
        if control is None:
            raise PanelError("OpenRGB kennt diese Einstellung gerade nicht.")
        self._release(light)
        control.write(control.clean(value))

    def _refuse(self) -> None:
        while not self.jobs.empty():
            _, device_id, name, _ = self.jobs.get_nowait()
            self.report(device_id, name, "OpenRGB läuft nicht mehr.")

    # ---- Schreiben ----

    def set_mode(self, light: Light, place: int) -> None:
        self.client.set_mode(light, place)
        self._reread(light)
        if light.active != place:
            raise PanelError("OpenRGB hat den Effekt nicht übernommen.")

    def change(self, light: Light, **values) -> None:
        for name, value in values.items():
            setattr(light.mode, name, value)
        self.set_mode(light, light.active)

    def set_color(self, light: Light, place: int, color: str) -> None:
        mode = light.mode
        if color == "random":
            self.change(light, color_mode=COLORS_RANDOM)
            return
        colors = mode.colors + [0xFFFFFF] * (max(place + 1, mode.limits[0]) - len(mode.colors))
        colors[place] = _number(color)
        self.change(light, colors=colors, color_mode=COLORS_OWN)

    def fill(self, light: Light, color: int) -> None:
        if light.mode.color_mode != COLORS_LED:
            self.change(light, color_mode=COLORS_LED)
        self.client.set_colors(light, [color] * len(light.colors))
        self._reread(light)

    def draw(self, light: Light, colors: dict | None) -> None:
        """Bild für das Lichtstudio. ``None`` stellt Modus und Farben von vorher wieder her."""
        if colors is None:
            self._release(light)
            return
        canvas = light.canvas()
        if canvas is None:
            return
        if light.drawing is None:
            self._reread(light)
            light.drawing = light.active, list(light.colors)
            light.modes[canvas].color_mode = COLORS_LED
            self.client.set_mode(light, canvas)
        values = [0] * len(light.colors)
        for led, color in colors.items():
            if 0 <= led < len(values):
                values[led] = int.from_bytes(bytes(color), "little")
        self.client.set_colors(light, values)

    def _release(self, light: Light) -> None:
        if light.drawing is None:
            return
        (place, colors), light.drawing = light.drawing, None
        if light.modes[place].color_mode == COLORS_LED:
            self.client.set_mode(light, place)
            self.client.set_colors(light, colors)
        else:
            # Erst die alten Farben zurück, dann der Effekt, damit OpenRGB beides wieder kennt
            self.client.set_colors(light, colors)
            self.client.set_mode(light, place)
        self._reread(light)


def _lit(state: dict) -> bool:
    """Beleuchtet DesktopManager dieses Gerät schon selbst?"""
    caps = state["caps"]
    return bool(caps.get("effects") or caps.get("leds") or any(c["group"] == "Beleuchtung" for c in caps.get("controls", [])))


def merge(devices: dict[str, dict], lights: list[Light], nodes: dict[str, tuple[int, int]], served: dict[tuple[int, int], set[str]],
          model) -> dict[str, str]:
    """Hängt Licht an das passende Gerät oder legt eines an. Liefert je Gerät den Schlüssel des Lichts.

    ``nodes`` nennt zu jedem hidraw-Knoten Hersteller und Produkt, ``served`` die Geräte der eigenen Worker.
    """
    owners: dict[str, str] = {}
    own_ids = set().union(*served.values())

    def taken(state: dict) -> bool:
        # Was der eigene Worker erst noch lädt, bekommt vielleicht gleich sein eigenes Licht
        return _lit(state) or state["id"] in owners or state["id"] in own_ids and not state["configurable"]

    for light in lights:
        ids = nodes.get(light.path)
        if light.path and ids is None:
            continue  # gerade ausgesteckt oder für ein Firmware-Update freigegeben
        kind = KINDS[light.kind]
        vendor = brands.of(*ids, f"{light.vendor} {light.name}") if ids else brands.named(f"{light.vendor} {light.name}") or "other"
        if vendor == "other" and not (ids and ids[0] in brands.CHIPS):
            continue
        state = None
        if ids in served:
            own = [devices[i] for i in served[ids] if i in devices]
            if len(own) != 1:  # ein Empfänger mit mehreren Geräten oder mit noch keinem
                continue
            state = own[0]
        elif ids:
            state = next((s for s in devices.values() if s["usb"] == f"{ids[0]:04x}:{ids[1]:04x}"), None)
        else:
            family = [s for s in devices.values() if (s["vendor"], s["kind"]) == (vendor, kind)]
            state = next((s for s in family if model(s) == model({"vendor": vendor, "name": light.name})), None)
            if state is None and any(taken(s) for s in family):
                continue
        if state and taken(state):
            continue
        if state is None:
            title = " ".join(f"{brands.title(vendor)} {brands.strip(vendor, light.name)}".split())
            device_id = f"openrgb-{slug(title)}"
            if device_id in devices:
                continue
            state = {"id": device_id, "vendor": vendor, "kind": kind, "name": title, "access": True, "online": True,
                     "configurable": False, "battery": None, "firmware": "", "error": "", "caps": {}, "settings": {},
                     "usb": f"{ids[0]:04x}:{ids[1]:04x}" if ids else "", "link": "cable"}
        state = dict(state)
        controls = light.controls(None)
        caps = dict(state["caps"])
        if not state["configurable"]:
            caps |= {"note": NOTE, "effects": []}
        caps["controls"] = [*caps.get("controls", []), *(c.public() for c in controls)]
        if light.leds and light.canvas() is not None:
            caps["leds"] = {"kind": "matrix", "list": light.leds, "fps": 20}
        state.update(caps=caps, settings={**state["settings"], **{c.key: c.read() for c in controls}}, configurable=True, error="")
        devices[state["id"]] = state
        owners[state["id"]] = light.key
    return owners
