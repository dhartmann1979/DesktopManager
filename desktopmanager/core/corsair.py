"""Kabellose Mäuse und Tastaturen von Corsair: Akku, Ladezustand und Firmware.

Die Geräte sprechen das Protokoll „Bragi“, beschrieben in ckb-next (GPL-2.0) und OpenLinkHub (GPL-3.0). Hier wird nur
gelesen (Befehl 02). Einstellen verlangt, das Gerät ganz zu übernehmen: Ein eigenes Programm müsste dann auch jede Taste
und das Licht selbst bedienen. Das ist hier absichtlich nicht eingebaut.
"""

from __future__ import annotations

import math
import time

from .hid import HidNode
from .hidpp import Battery
from .workers import Worker, battery_state, slug

VID = 0x1B1C
INTERFACE = 1
FRAME = 64  # K70 PRO MINI, K100 AIR und MAKR 75 haben am Kabel längere Rahmen und werden dort nicht gefragt
BATTERY, CHARGING, PRODUCT_VID, PRODUCT_PID, FIRMWARE, CHILDREN = 0x0F, 0x10, 0x11, 0x12, 0x13, 0x36
NOTE = "DesktopManager zeigt Akku und Firmware dieses Geräts. Einstellen lässt es sich hier nicht, Tasten und Licht bleiben, wie sie sind."

DONGLES = (0x1B65, 0x1B7F, 0x1B81, 0x1BA6, 0x1BDC, 0x2B00)
# Produkt-ID: Name, Art, am Kabel mit Rahmen von 64 Byte ansprechbar
MODELS: dict[int, tuple[str, str, bool]] = {
    0x1B4C: ("Ironclaw RGB Wireless", "mouse", True), 0x1B5E: ("Harpoon RGB Wireless", "mouse", True),
    0x1B6E: ("K57 RGB Wireless", "keyboard", True), 0x1B7E: ("Dark Core RGB PRO SE", "mouse", True),
    0x1B80: ("Dark Core RGB PRO", "mouse", True), 0x1B98: ("Sabre RGB PRO Wireless", "mouse", True),
    0x1BAB: ("K100 AIR Wireless", "keyboard", False), 0x1BB2: ("Darkstar RGB Wireless", "mouse", True),
    0x1BB6: ("K70 PRO MINI Wireless", "keyboard", False), 0x1BB8: ("Nightsabre Wireless", "mouse", True),
    0x1BB5: ("M65 RGB Ultra Wireless", "mouse", True), 0x1BD6: ("M65 RGB Ultra Wireless", "mouse", True),
    0x1BDB: ("Scimitar Elite Wireless", "mouse", True), 0x1BF1: ("M75 Wireless", "mouse", True), 0x1BF2: ("M75 AIR Wireless", "mouse", True),
    0x1BFB: ("M55 Wireless", "mouse", False), 0x2B02: ("K70 CORE RGB TKL Wireless", "keyboard", True),
    0x2B04: ("MAKR 75", "keyboard", False), 0x2B08: ("M75 Wireless", "mouse", True), 0x2B10: ("K65 PLUS Wireless", "keyboard", True),
    0x2B11: ("K65 PLUS Wireless", "keyboard", True), 0x2B22: ("Scimitar Elite SE Wireless", "mouse", True),
    0x2B23: ("K65 PLUS Wireless", "keyboard", True), 0x2B2E: ("Harpoon V2 Wireless", "mouse", True),
    0x2B32: ("Ironclaw SE Wireless", "mouse", True),
}


class CorsairWorker(Worker):
    SEARCH = 10  # so oft wird der Empfänger gefragt, welche Geräte an sind
    INTERVAL = 60
    WAIT = 0.3

    def __init__(self, manager, node: HidNode):
        super().__init__(manager, node)
        self.dongle = node.pid in DONGLES
        self.slots: dict[int, str] = {}  # Platz am Empfänger (0: das Gerät selbst) und Kennung des Geräts
        self.next_search = 0.0
        self.next_battery: dict[int, float] = {}
        if not self.dongle:
            self._add(0, node.pid)

    def _add(self, slot: int, pid: int) -> None:
        name, kind, _ = MODELS[pid]
        self.slots[slot] = device_id = f"corsair-{slug(name)}"
        self.devices[device_id] = self.state(device_id, vendor="corsair", kind=kind, name=f"CORSAIR {name}", error=NOTE,
                                             link="radio" if slot else "cable")

    def no_access(self) -> None:
        for device_id in self.devices:
            self.publish(device_id, access=False)

    def start_device(self) -> None:
        if self.dongle:
            # Schläft ein Gerät noch, steht es trotzdem schon in der Liste
            for slot, pid in self.manager.config.device(f"corsair-{self.node.pid:04x}").get("slots", {}).items():
                if pid in MODELS:
                    self._add(int(slot), pid)
        for device_id in self.devices:
            self.publish(device_id)

    def read(self, slot: int, prop: int) -> int | None:
        """Ein Wert des Geräts auf diesem Platz. None: Es schläft oder kennt den Wert nicht."""
        while self.port.read(0):
            pass
        self.port.write(bytes([0, 0x08 | slot, 0x02, prop]).ljust(FRAME + 1, b"\0"))
        end = time.monotonic() + self.WAIT
        while (left := end - time.monotonic()) > 0:
            data = self.port.read(left)
            if data and len(data) == FRAME and data[0] & 7 == slot and data[1] == 0x02:
                return None if data[2] else int.from_bytes(data[3:7], "little")
        return None

    def tick(self) -> None:
        now = time.monotonic()
        if self.dongle and now >= self.next_search:
            self.next_search = now + self.SEARCH
            self._search()
        for slot, device_id in self.slots.items():
            if now >= self.next_battery.get(slot, 0):
                online = self._refresh(slot, device_id)
                self.next_battery[slot] = now + (self.INTERVAL if online else self.SEARCH)
        time.sleep(self.pause(only_errors=True))
        while self.port.read(0):  # verwerfen, dabei das Trennen bemerken
            pass

    def due(self) -> float:
        return min([self.next_search if self.dongle else math.inf, *(self.next_battery.get(slot, 0) for slot in self.slots)])

    def _search(self) -> None:
        present = self.read(0, CHILDREN)
        if present is None:  # Manche Empfänger nennen ihre Geräte nicht. Das erste liegt immer auf Platz 1.
            if 1 not in self.slots:
                self._identify(1)
            return
        for slot in range(1, 8):
            device_id = self.slots.get(slot)
            if not present >> slot & 1:
                if device_id and self.devices[device_id]["online"]:
                    self.publish(device_id, online=False)
                self.next_battery[slot] = time.monotonic() + self.SEARCH
            elif device_id is None or not self.devices[device_id]["online"]:
                self._identify(slot)

    def _identify(self, slot: int) -> None:
        vid, pid = self.read(slot, PRODUCT_VID), self.read(slot, PRODUCT_PID)
        if vid is None or pid is None or vid & 0xFFFF != VID or pid & 0xFFFF not in MODELS:
            return
        pid &= 0xFFFF
        old = self.slots.get(slot)
        if old != f"corsair-{slug(MODELS[pid][0])}":
            if old:
                self.publish(old, online=False)
            self._add(slot, pid)
            self.manager.config.device(f"corsair-{self.node.pid:04x}").setdefault("slots", {})[str(slot)] = pid
            self.manager.save()
        self.next_battery[slot] = 0

    def _refresh(self, slot: int, device_id: str) -> bool:
        level = self.read(slot, BATTERY)
        if level is None:
            if self.devices[device_id]["online"]:
                self.publish(device_id, online=False)
            return False
        changes = {"online": True}
        level &= 0xFFFF
        if 10 <= level <= 1000:  # in Zehntelprozent. 0 heißt: noch kein Wert
            state = self.read(slot, CHARGING)
            changes["battery"] = battery_state(Battery(level // 10, state is not None and state & 0xFF == 1))
        if not self.devices[device_id]["firmware"] and (version := self.read(slot, FIRMWARE)):
            raw = version.to_bytes(4, "little")
            changes["firmware"] = f"{raw[0]}.{raw[1]}.{int.from_bytes(raw[2:], 'little')}"
        self.publish(device_id, **changes)
        return True


def worker_for(manager, node: HidNode) -> CorsairWorker | None:
    known = node.pid in DONGLES or MODELS.get(node.pid, ("", "", False))[2]
    return CorsairWorker(manager, node) if known and node.interface == INTERFACE and not node.bluetooth else None
