"""Schlafen, bis wirklich etwas zu tun ist, statt mehrmals je Sekunde nachzusehen."""

from __future__ import annotations

import math
import os
import re
import select
import socket
import sys

NETLINK_KOBJECT_UEVENT = 15
KERNEL, UDEV = 1, 2  # dieselbe Meldung einmal vom Kernel und einmal von udev, sobald die Zugriffsrechte stimmen
SETTLE, UDEV_WAIT = 0.05, 0.4


class Wake:
    """Weckt einen Thread aus ``wait``. Ein Wecken vor dem Einschlafen geht nicht verloren."""

    def __init__(self) -> None:
        self._fd = os.eventfd(0, os.EFD_CLOEXEC | os.EFD_NONBLOCK)

    def set(self) -> None:
        os.eventfd_write(self._fd, 1)

    def wait(self, timeout: float, *files, only_errors: bool = False) -> bool:
        """Schläft höchstens ``timeout`` Sekunden, auch unendlich. True: geweckt; sonst Daten in ``files`` oder Zeit um.

        ``only_errors``: Daten in ``files`` wecken nicht, nur das Trennen des Geräts.
        """
        poll = select.poll()
        poll.register(self._fd, select.POLLIN)
        for file in files:
            poll.register(file, 0 if only_errors else select.POLLIN)
        found = poll.poll(None if timeout == math.inf else math.ceil(max(0, timeout) * 1000))
        if not any(fd == self._fd for fd, _ in found):
            return False
        os.eventfd_read(self._fd)
        return True

    def __del__(self) -> None:
        if hasattr(self, "_fd"):
            os.close(self._fd)


class Uevents:
    """Meldungen über ein- und ausgesteckte Geräte. Dafür sind keine besonderen Rechte nötig."""

    def __init__(self) -> None:
        kind = socket.SOCK_RAW | socket.SOCK_NONBLOCK | socket.SOCK_CLOEXEC
        self.socket = socket.socket(socket.AF_NETLINK, kind, NETLINK_KOBJECT_UEVENT)
        self.socket.bind((0, KERNEL | UDEV))

    def fileno(self) -> int:
        return self.socket.fileno()

    def read(self) -> dict[str, float]:
        """Was sich getan hat: ``hidraw``, ``power``, ``bluetooth``, dazu die Sekunden, bis man nachsehen sollte."""
        found: dict[str, float] = {}
        while True:
            try:
                data = self.socket.recv(65536)
            except BlockingIOError:
                return found
            except OSError:  # Meldungen gingen verloren
                return {"hidraw": SETTLE, "power": SETTLE, "bluetooth": SETTLE, "input": SETTLE}
            for kind, delay in _meaning(data):
                found[kind] = min(delay, found.get(kind, delay))


if sys.platform == "win32":
    from . import winsys

    Wake, Uevents = winsys.Wake, winsys.Uevents


def _meaning(data: bytes) -> list[tuple[str, float]]:
    subsystem = re.search(rb"\0SUBSYSTEM=(\w+)\0", data)
    match subsystem and subsystem[1]:
        case b"hidraw":
            # Beim Einstecken darf man den Knoten erst öffnen, wenn udev seine Regel angewendet hat
            early = not data.startswith(b"libudev\0") and b"\0ACTION=add\0" in data
            return [("hidraw", UDEV_WAIT if early else SETTLE)]
        case b"usb" if b"\0PRODUCT=603/1020/" in data and b"\0DEVTYPE=usb_device\0" in data:  # Bootloader ohne hidraw, siehe usbraw
            return [("hidraw", UDEV_WAIT)]
        case b"power_supply" if b"\0POWER_SUPPLY_SCOPE=Device\0" in data:
            return [("power", SETTLE)]
        case b"input" if b"\0NAME=" in data:  # nur das Gerät selbst, nicht seine einzelnen Knoten
            return [("input", UDEV_WAIT)]
        case b"bluetooth":
            return [("bluetooth", SETTLE)]
    return []
