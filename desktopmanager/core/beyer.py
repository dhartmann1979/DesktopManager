"""Funk-Adapter der Headsets von beyerdynamic: zuhören, ob das Headset verbunden ist.

Der Adapter (geprüft: MMX 200 wireless, 2E50:002F) meldet nur, ob das Headset an ist. Byte 2 im Report 55: 0 verbunden,
1 getrennt. Report 07 sind die Tasten am Headset. Den Akkustand verrät er nicht, den gibt es nur über Bluetooth.
Beschrieben in https://github.com/MoridaDE/mmx200-battery-tray (MIT). Gesendet wird nichts.
"""

from __future__ import annotations

from .hid import HidNode
from .workers import Worker

ADAPTERS = {0x002F: "MMX 200 wireless"}
CABLES = {0x002D: "MMX 200 wireless"}
NOTE = "Der Funk-Adapter meldet keinen Akkustand. Verbinde das Headset zusätzlich mit Bluetooth, dann erscheint er hier."
DONGLE = ("Der Funk-Adapter dieses Headsets sendet keinen Akkustand an den Rechner. Er meldet nur Medientasten und Ton. "
          "Den Akkustand gibt es über Bluetooth.")
PLAIN = "Über diese Verbindung lässt sich nichts einstellen. Den Akkustand meldet das Headset nur über Bluetooth."


def adapter(name: str) -> bool:
    """Funk-Adapter nennen sich zum Beispiel „Dongle MMX 100 wireless“."""
    return "dongle" in name.lower()


def linked(data: bytes) -> bool | None:
    """Verbunden, getrennt oder keine Aussage"""
    if data[:1] == b"\x07":
        return True
    if len(data) < 4 or data[0] != 0x55 or data[2] > 1 or (len(data) >= 20 and b"MMX" not in data and data[1] != 0x6B):
        return None
    return data[2] == 0


class BeyerWorker(Worker):
    def __init__(self, manager, node: HidNode):
        super().__init__(manager, node)
        self.id = f"beyerdynamic-{node.pid:04x}"
        self.devices[self.id] = self.state(self.id, vendor="beyerdynamic", kind="headset", link="radio", online=True,
                                           name=f"beyerdynamic {ADAPTERS[node.pid]}", error=NOTE)

    def no_access(self) -> None:
        self.publish(self.id, access=False)

    def start_device(self) -> None:
        self.publish(self.id)

    def tick(self) -> None:
        online = linked(self.port.read(self.pause(0.5)) or b"")
        if online is not None and online != self.devices[self.id]["online"]:
            self.publish(self.id, online=online)
