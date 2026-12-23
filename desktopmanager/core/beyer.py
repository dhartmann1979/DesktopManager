"""Funk-Adapter der Headsets von beyerdynamic: zuhören, ob das Headset verbunden ist.

Der Adapter (geprüft: MMX 200 wireless, 2E50:002F) meldet nur, ob das Headset an ist. Byte 2 im Report 55: 0 verbunden,
1 getrennt. Report 07 sind die Tasten am Headset. Den Akkustand verrät er nicht, den gibt es nur über Bluetooth.
Beschrieben in https://github.com/MoridaDE/mmx200-battery-tray (MIT). Gesendet wird nichts.

Der Adapter des MMX 100 wireless (2E50:003C) verrät gar nichts. Das Headset selbst sendet aber laufend über Bluetooth aus,
auch wenn der Ton über den Adapter läuft und es nicht gekoppelt ist. Darin stehen Akkustand und Laden, siehe ``advertised``.
"""

from __future__ import annotations

import math
import subprocess
import time

from . import power
from .hid import HidNode
from .hidpp import Battery
from .workers import Worker, battery_state

ADAPTERS = {0x002F: "MMX 200 wireless"}
SENDERS = {0x003C: "MMX 100 wireless"}  # Akku nur in der Aussendung des Headsets
COMPANY, HEAD, LEVEL, LENGTH = "1012", b"\x5b\x12", 11, 27  # Herstellerdaten 03F4: Anfang, Platz des Akkustands (Bit 7: Ladekabel steckt), Länge
CABLES = {0x002D: "MMX 200 wireless"}
NOTE = "Der Funk-Adapter meldet keinen Akkustand. Verbinde das Headset zusätzlich mit Bluetooth, dann erscheint er hier."
DONGLE = ("Der Funk-Adapter dieses Headsets sendet keinen Akkustand an den Rechner. Er meldet nur Medientasten und Ton. "
          "Den Akkustand gibt es über Bluetooth.")
SENT = ("Der Funk-Adapter dieses Headsets nennt keinen Akkustand. DesktopManager empfängt ihn direkt vom Headset über Bluetooth. "
        "Dafür muss Bluetooth am Rechner an sein, koppeln musst du nichts.")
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


def sounding(reply: dict) -> bool:
    """Spielt der Rechner womöglich gerade über Bluetooth? Häufiges Suchen könnte dann den Ton stören."""
    devices = (interfaces.get("org.bluez.Device1", {}) for interfaces in reply["data"][0].values())
    return any(d.get("Connected", {}).get("data") and d.get("Icon", {}).get("data", "").startswith("audio") for d in devices)


def advertised(reply: dict, name: str) -> Battery | None:
    """Akkustand aus dem, was BlueZ gerade empfängt. Von mehreren gleichen Headsets zählt das nächste."""
    found = []
    for interfaces in reply["data"][0].values():
        device = {key: value["data"] for key, value in interfaces.get("org.bluez.Device1", {}).items()}
        data = bytes(device.get("ManufacturerData", {}).get(COMPANY, {}).get("data", []))
        if device.get("Name") == name and "RSSI" in device and len(data) == LENGTH and data.startswith(HEAD) and 0 < data[LEVEL] & 0x7F <= 100:
            found.append((device["RSSI"], data[LEVEL]))
    if not found:
        return None
    level = max(found)[1]
    return Battery(level & 0x7F, bool(level & 0x80), full=level == 0x80 | 100)


class SenderWorker(Worker):
    """Hört dem Headset immer wieder etwa eine Sekunde lang über Bluetooth zu. Es wird weder gekoppelt noch verbunden."""

    searching = True
    INTERVAL, WATCHED = 30, 4  # Pausen in Sekunden, beginnen nach dem Zuhören: Fenster zu, Fenster offen
    CAREFUL = 300, 60  # dieselben Pausen, solange der Ton eines anderen Geräts über Bluetooth läuft
    SEARCH, STEP, LOST = 6, 1, 2  # höchstens so lange suchen, so oft nachsehen, so viele Fehlversuche bis „aus“

    def __init__(self, manager, node: HidNode, objects=None):
        super().__init__(manager, node)
        self.id, self.name_sent = f"beyerdynamic-{node.pid:04x}", SENDERS[node.pid]
        self.objects = objects or power.bluez_objects
        self.last_search, self.missed, self.sounding = -math.inf, 0, False
        self.cable: bool | None = None  # steckt das Ladekabel? None: noch nichts gehört
        self.cable_since: float | None = None
        self.devices[self.id] = self.state(self.id, vendor="beyerdynamic", kind="headset", link="radio", online=True,
                                           name=f"beyerdynamic {self.name_sent}", error=SENT)

    def no_access(self) -> None:
        self.publish(self.id, access=False)

    def start_device(self) -> None:
        self.publish(self.id)

    def due(self) -> float:
        closed, opened = self.CAREFUL if self.sounding else (self.INTERVAL, self.WATCHED)
        return self.last_search + (opened if self.watched(self.id) else closed)

    def resumed(self) -> None:
        self.last_search, self.cable, self.cable_since = -math.inf, None, None  # ein Wechsel im Schlaf hat keine Uhrzeit

    def tick(self) -> None:
        self.port.read(self.pause(0.1))  # Medientasten verwerfen, dabei das Abziehen bemerken
        if time.monotonic() < self.due():
            return
        battery = self._search()
        self.last_search, self.searching = time.monotonic(), False
        self.missed = 0 if battery else self.missed + 1
        if battery:
            self._cable(battery.charging)
            self.publish(self.id, battery={**battery_state(battery), "cable": battery.charging, "cable_since": self.cable_since})
        elif self.missed >= self.LOST and self.devices[self.id]["battery"]:  # aus oder außer Reichweite: keinen alten Wert zeigen
            self.cable = self.cable_since = None
            self.publish(self.id, battery=None)

    def _cable(self, plugged: bool) -> None:
        """Merkt sich, wann das Kabel zuletzt gewechselt hat. Nur ein beobachteter Wechsel hat eine Uhrzeit."""
        if plugged != self.cable:
            self.cable_since = None if self.cable is None else time.time()
            self.cable = plugged

    def _search(self) -> Battery | None:
        try:
            scan = subprocess.Popen(["bluetoothctl", "--timeout", str(self.SEARCH), "scan", "le"],
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            return None
        try:
            for _ in range(int(self.SEARCH / self.STEP)):
                if self.stopping.wait(self.STEP):
                    return None
                reply = self.objects()
                self.sounding = sounding(reply)
                if battery := advertised(reply, self.name_sent):
                    return battery
            return None
        finally:
            scan.terminate()
            scan.wait()
