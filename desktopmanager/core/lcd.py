"""Einfarbige Displays von Logitech: G13, G15 und G510. Alle drei nehmen dasselbe Bild mit 160 mal 43 Pixeln an."""

from __future__ import annotations

from .apex import pages
from .hid import HidError, HidNode
from .workers import Worker

REPORT, HEADER, SIZE = 0x03, 32, 992
WIDTH, HEIGHT = 160, 43
MODELS = {0xC21C: ("G13", "keypad"), 0xC222: ("G15", "keyboard"), 0xC227: ("G15 v2", "keyboard"),
          0xC22D: ("G510", "keyboard"), 0xC22E: ("G510", "keyboard")}


class LcdWorker(Worker):
    def __init__(self, manager, node: HidNode):
        super().__init__(manager, node)
        name, kind = MODELS[node.pid]
        self.id = f"logitech-{name.lower().replace(' ', '-')}"
        self.drawn = False
        self.devices[self.id] = self.state(self.id, vendor="logitech", kind=kind, name=f"Logitech {name}", link="cable")

    def no_access(self) -> None:
        self.publish(self.id, access=False)

    def start_device(self) -> None:
        self.publish(self.id, online=True, configurable=True, caps={"screen": {"width": WIDTH, "height": HEIGHT, "name": "LCD"}})

    def tick(self) -> None:
        self.port.read(self.wait)

    def draw_screen(self, device_id: str, rows: bytes | None) -> None:
        if rows is None and not self.drawn:
            return
        self.drawn = rows is not None
        picture = pages(rows or bytes(WIDTH * HEIGHT // 8), WIDTH, HEIGHT)
        self.port.write(bytes([REPORT]).ljust(HEADER, b"\0") + picture)

    def finish(self) -> None:
        try:
            self.draw_screen(self.id, None)
        except HidError:
            pass


def usable(node: HidNode) -> bool:
    return node.pid in MODELS and node.has(output=REPORT)
