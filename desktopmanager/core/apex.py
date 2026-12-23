"""SteelSeries-Apex-Tastaturen: Farbe je Taste und das kleine OLED-Display.

Beides sind Feature-Reports ohne Nummer. Die Farben gelten, bis die Tastatur den Befehl bekommt, wieder ihr eigenes
Profil zu zeigen. Gespeichert wird nichts.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from . import art, studio
from .hid import HidError, HidNode
from .keys import zone_of
from .lighting import DEFAULTS as LIGHT_DEFAULTS
from .workers import PanelError, Worker

PAGE = 0xFFC0
FIRMWARE, GET_BRIGHTNESS, SET_BRIGHTNESS = 0x90, 0xA3, 0x23
SCREEN = 0x61
WIDTH, HEIGHT = 128, 40
FN = 0xF0  # die Taste neben AltGr, wo andere Tastaturen die Menütaste haben
# Reihenfolge wie im Treiber von OpenRGB. Fehlende Tasten übergeht die Tastatur.
USAGES = (*range(0x04, 0x31), *range(0x32, 0x53), 0x64, *range(0xE0, 0xE8), FN, 0x31, *range(0x87, 0x8C), *range(0x53, 0x64), 0xFB)


@dataclass(frozen=True)
class Model:
    name: str
    interface: int = 1
    color: int = 0x3A  # Befehl für die Farben
    back: int = 0x3B  # Befehl zurück zum eigenen Profil
    init: bool = False
    size: int = 642
    screen: str = ""  # rows: Zeile für Zeile, pages: acht Zeilen je Byte
    renewed: bool = False  # neue Firmware spricht die Sprache der dritten Generation


MODELS = {
    0x1610: Model("Apex Pro", screen="rows"), 0x1612: Model("Apex 7", screen="rows"),
    0x1614: Model("Apex Pro TKL", screen="rows", renewed=True), 0x1618: Model("Apex 7 TKL", screen="rows"),
    0x161C: Model("Apex 5", screen="rows"), 0x1640: Model("Apex Pro Gen 3", screen="pages"),
    0x1634: Model("Apex 9 TKL", color=0x40, size=512, renewed=True), 0x1620: Model("Apex 9 Mini", color=0x40, size=512, renewed=True),
    0x1628: Model("Apex Pro TKL 2023", color=0x40), 0x1642: Model("Apex Pro TKL Gen 3", color=0x40, back=0x41, init=True),
    0x1630: Model("Apex Pro TKL Wireless 2023", 3, 0x61, 0x41, True), 0x1632: Model("Apex Pro TKL Wireless 2023", 3, 0x61, 0x41, True),
    0x1644: Model("Apex Pro TKL Wireless Gen 3", 3, 0x61, 0x41, True), 0x1646: Model("Apex Pro TKL Wireless Gen 3", 3, 0x61, 0x41, True),
}


def pages(rows: bytes, width: int, height: int) -> bytes:
    """Aus Zeilen werden Seiten: je Byte acht Pixel untereinander, das oberste im niedrigsten Bit."""
    stride = width // 8
    out = bytearray(width * -(-height // 8))
    for y in range(height):
        for x in range(width):
            if rows[y * stride + x // 8] & 0x80 >> (x % 8):
                out[x + y // 8 * width] |= 1 << y % 8
    return bytes(out)


class ApexWorker(Worker):
    def __init__(self, manager, node: HidNode):
        super().__init__(manager, node)
        self.model = MODELS[node.pid]
        self.third = self.model.init  # Sprache der dritten Generation
        name = f"SteelSeries {self.model.name}"
        self.id = "steelseries-" + self.model.name.lower().replace(" ", "-")
        self.painting = self.drawn = False
        self.devices[self.id] = self.state(
            self.id, vendor="steelseries", kind="keyboard", name=name, link="radio" if self.model.interface == 3 else "cable")

    def no_access(self) -> None:
        self.publish(self.id, access=False)

    def _ask(self, command: int) -> bytes:
        while self.port.read(0):
            pass
        self.port.write(bytes([0, command]).ljust(65, b"\0"))
        end = time.monotonic() + 0.15
        while time.monotonic() < end:
            if raw := self.port.read(0.05):
                return raw
        return b""

    def _feature(self, data: bytes, size: int) -> None:
        self.port.set_feature(b"\0" + data.ljust(size, b"\0"))

    def start_device(self) -> None:
        text = bytes(b for b in self._ask(FIRMWARE).lstrip(bytes([FIRMWARE])) if b).decode("ascii", "replace")
        firmware = text if text.replace(".", "").isdigit() else ""
        if self.model.renewed and firmware:
            self.third = tuple(int(part or 0) for part in firmware.split("."))[:3] >= (1, 19, 7)
        form = art.board(self.model.name)
        leds = studio.key_leds(form)
        caps: dict = {"leds": studio.public(leds, "keys"), "tkl": form == "tkl", "effects": []}
        settings: dict = {"lighting": {**LIGHT_DEFAULTS, "source": "keyboard"}}
        answer = self._ask(GET_BRIGHTNESS)
        if len(answer) > 2 and answer[0] == GET_BRIGHTNESS and answer[1] == 0 and answer[2] <= 10:
            caps["brightness"], settings["brightness"] = [0, 10], answer[2]
        if self.model.screen and not (self.model.renewed and self.third):
            caps["screen"] = {"width": WIDTH, "height": HEIGHT, "name": "OLED"}
        self.publish(self.id, online=True, configurable=True, firmware=firmware, caps=caps, settings=settings)

    def tick(self) -> None:
        time.sleep(self.pause(self.wait, only_errors=True))
        while self.port.read(0):  # verwerfen, dabei das Trennen bemerken
            pass

    def handle(self, device_id: str, key: str, value) -> None:
        settings = self.devices[self.id]["settings"]
        if key != "brightness" or "brightness" not in settings:
            raise PanelError("Diese Einstellung kennt die Tastatur nicht.")
        settings["brightness"] = max(0, min(10, int(value)))
        self.port.write(bytes([0, SET_BRIGHTNESS, settings["brightness"]]).ljust(65, b"\0"))
        self.publish(self.id)

    def draw(self, device_id: str, colors: dict[int, tuple[int, int, int]] | None) -> None:
        if colors is None:
            if self.painting:
                self.painting = False
                self.port.write(bytes([0, 0x41 if self.third else self.model.back]).ljust(65, b"\0"))
            return
        if not self.painting and self.third:
            self._feature(b"\x4b", 64)
        self.painting = True
        body = b""
        for usage in USAGES[: (self.model.size - 2) // 4]:
            body += bytes([usage, *colors.get(zone_of(0x65 if usage == FN else usage), (0, 0, 0))])
        command = 0x40 if self.third and self.model.color == 0x3A else self.model.color
        self._feature(bytes([command, len(body) // 4]) + body, self.model.size)

    def draw_screen(self, device_id: str, rows: bytes | None) -> None:
        if "screen" not in self.devices[self.id]["caps"] or (rows is None and not self.drawn):
            return
        self.drawn = rows is not None
        rows = rows or bytes(WIDTH * HEIGHT // 8)
        self._feature(bytes([SCREEN]) + (pages(rows, WIDTH, HEIGHT) if self.model.screen == "pages" else rows), 642)

    def finish(self) -> None:
        try:
            self.draw(self.id, None)
            self.draw_screen(self.id, None)
        except HidError:
            pass


def usable(node: HidNode) -> bool:
    model = MODELS.get(node.pid)
    return bool(model) and node.interface == model.interface and node.has(page=PAGE, feature=0)
