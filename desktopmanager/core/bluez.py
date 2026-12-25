"""Bluetooth-Geräte mit eigenem Dienst ansprechen, über BlueZ und ohne Zusatzbibliotheken.

``busctl`` reicht dafür nicht: BlueZ gibt Meldungen nur an, solange dieselbe Verbindung zum D-Bus besteht, und schickt sie
über einen Dateideskriptor. Deshalb steht hier das Nötigste vom D-Bus-Protokoll. Gekoppelt oder verbunden wird nichts.
"""

from __future__ import annotations

import os
import select
import socket
import struct
import time

SYSTEM = "unix:path=/run/dbus/system_bus_socket"
CALL, REPLY, ERROR = 1, 2, 3
SERIAL = 0  # keine Kopfzeile des Protokolls, steht hier trotzdem dabei
PATH, INTERFACE, MEMBER, ERROR_NAME, REPLY_TO, DESTINATION, SENDER, SIGNATURE, FDS = range(1, 10)
NUMBERS = {"y": "B", "b": "I", "n": "h", "q": "H", "i": "i", "u": "I", "x": "q", "t": "Q", "d": "d", "h": "I"}
ALIGN = {**{kind: struct.calcsize(code) for kind, code in NUMBERS.items()}, "s": 4, "o": 4, "a": 4, "g": 1, "v": 1, "(": 8, "{": 8}
BLUEZ, DEVICE, CHARACTERISTIC = "org.bluez", "org.bluez.Device1", "org.bluez.GattCharacteristic1"


class BusError(Exception):
    """Der D-Bus oder BlueZ hat abgelehnt. ``name`` ist die Kennung des Fehlers."""

    def __init__(self, text: str, name: str = ""):
        super().__init__(text)
        self.name = name


def _split(signature: str) -> list[str]:
    """Zerlegt eine Signatur in ihre vollständigen Typen."""
    parts, at = [], 0
    while at < len(signature):
        end = at
        while signature[end] == "a":
            end += 1
        if signature[end] in "({":
            depth = 0
            while True:
                depth += (signature[end] in "({") - (signature[end] in ")}")
                if not depth:
                    break
                end += 1
        parts.append(signature[at : end + 1])
        at = end + 1
    return parts


def pack(signature: str, values, out: bytearray | None = None) -> bytearray:
    """Werte in der Form des D-Bus, Little Endian. Varianten sind Paare aus Signatur und Wert."""
    out = bytearray() if out is None else out
    for kind, value in zip(_split(signature), values, strict=True):
        first = kind[0]
        out += bytes(-len(out) % ALIGN[first])
        if first in NUMBERS:
            out += struct.pack("<" + NUMBERS[first], value)
        elif first in "so":
            data = value.encode()
            out += struct.pack("<I", len(data)) + data + b"\0"
        elif first == "g":
            out += bytes([len(value)]) + value.encode() + b"\0"
        elif first == "v":
            pack("g", [value[0]], out)
            pack(value[0], [value[1]], out)
        elif first == "a":
            place = len(out)
            out += bytes(4)
            out += bytes(-len(out) % ALIGN[kind[1]])
            start = len(out)
            for item in value.items() if isinstance(value, dict) else value:
                pack(kind[1:], [item], out)
            struct.pack_into("<I", out, place, len(out) - start)
        else:
            pack(kind[1:-1], value, out)
    return out


def unpack(signature: str, data: bytes, at: int = 0, order: str = "<") -> tuple[list, int]:
    """(Werte, Stelle dahinter). Varianten kommen ohne ihre Signatur, Bytefolgen als ``bytes``."""
    found = []
    for kind in _split(signature):
        first = kind[0]
        at += -at % ALIGN[first]
        if first in NUMBERS:
            value = struct.unpack_from(order + NUMBERS[first], data, at)[0]
            at += ALIGN[first]
            found.append(bool(value) if first == "b" else value)
        elif first in "sog":
            size = data[at] if first == "g" else struct.unpack_from(order + "I", data, at)[0]
            at += ALIGN[first]
            found.append(data[at : at + size].decode(errors="replace"))
            at += size + 1
        elif first == "v":
            (inner,), at = unpack("g", data, at, order)
            (value,), at = unpack(inner, data, at, order)
            found.append(value)
        elif first == "a":
            size = struct.unpack_from(order + "I", data, at)[0]
            at += 4
            at += -at % ALIGN[kind[1]]
            end = at + size
            if kind == "ay":
                found.append(bytes(data[at:end]))
                at = end
                continue
            items = []
            while at < end:
                (item,), at = unpack(kind[1:], data, at, order)
                items.append(item)
            found.append(dict(items) if kind[1] == "{" else items)
        else:
            values, at = unpack(kind[1:-1], data, at, order)
            found.append(tuple(values))
    return found, at


class Bus:
    """Eine Verbindung zum D-Bus, benutzt von genau einem Thread. Signale und fremde Aufrufe werden verworfen."""

    def __init__(self, address: str = ""):
        address = address or os.environ.get("DBUS_SYSTEM_BUS_ADDRESS") or SYSTEM
        options = dict(part.split("=", 1) for part in address.split(";")[0].partition(":")[2].split(",") if "=" in part)
        place = options.get("path") or "\0" + options.get("abstract", "")
        self.serial, self.data, self.fds = 0, bytearray(), []
        self.socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM | socket.SOCK_CLOEXEC)
        try:
            self.socket.settimeout(5)
            self.socket.connect(place)
            self.socket.sendall(b"\0AUTH EXTERNAL " + str(os.getuid()).encode().hex().encode() + b"\r\nNEGOTIATE_UNIX_FD\r\n")
            answer = b""
            while answer.count(b"\r\n") < 2:
                part = self.socket.recv(512)
                if not part:
                    raise BusError("Der D-Bus hat aufgelegt.")
                answer += part
            if not answer.startswith(b"OK") or b"AGREE_UNIX_FD" not in answer:
                raise BusError("Der D-Bus lässt die App nicht zu.")
            self.socket.sendall(b"BEGIN\r\n")
            self.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "Hello")
        except OSError as error:
            self.close()
            raise BusError(f"Kein Zugang zum D-Bus: {error}") from error
        except BusError:
            self.close()
            raise

    def close(self) -> None:
        for fd in self.fds:
            os.close(fd)
        self.fds = []
        self.socket.close()

    def call(self, service: str, path: str, interface: str, member: str, signature: str = "", *values, timeout: float = 5) -> list:
        """Ruft auf und wartet auf die Antwort. Dateideskriptoren darin gehören danach dem Aufrufer."""
        self.serial += 1
        serial = self.serial
        self.send(CALL, {PATH: ("o", path), INTERFACE: ("s", interface), MEMBER: ("s", member), DESTINATION: ("s", service)}, signature, values)
        end = time.monotonic() + timeout
        while True:
            message = self.receive(end - time.monotonic())
            if message is None:
                raise BusError("Bluetooth antwortet nicht.", "timeout")
            kind, head, body, fds = message
            if head.get(REPLY_TO) == serial and kind in (REPLY, ERROR):
                if kind == ERROR:
                    raise BusError(str(body[0]) if body else head.get(ERROR_NAME, ""), head.get(ERROR_NAME, ""))
                return [fds.pop(0) if one == "h" and fds else value for one, value in zip(_split(head.get(SIGNATURE, "")), body, strict=True)]
            for fd in fds:
                os.close(fd)

    def send(self, kind: int, head: dict, signature: str, values, serial: int = 0) -> None:
        body = pack(signature, values)
        if signature:
            head = {**head, SIGNATURE: ("g", signature)}
        data = pack("yyyyuua(yv)", [ord("l"), kind, 0, 1, len(body), serial or self.serial, list(head.items())])
        try:
            self.socket.sendall(bytes(data) + bytes(-len(data) % 8) + bytes(body))
        except OSError as error:
            raise BusError(f"Die Verbindung zum D-Bus ist weg: {error}") from error

    def receive(self, timeout: float) -> tuple[int, dict, list, list[int]] | None:
        """(Art, Kopf, Werte, Dateideskriptoren) der nächsten Nachricht oder None, wenn die Zeit um ist"""
        end = time.monotonic() + timeout
        while (message := self._next()) is None:
            if not select.select([self.socket], [], [], max(0, end - time.monotonic()))[0]:
                return None
            try:
                data, fds, *_ = socket.recv_fds(self.socket, 65536, 16)
            except OSError as error:
                raise BusError(f"Die Verbindung zum D-Bus ist weg: {error}") from error
            if not data:
                raise BusError("Die Verbindung zum D-Bus ist weg.")
            self.data += data
            self.fds += fds
        return message

    def _next(self) -> tuple[int, dict, list, list[int]] | None:
        if len(self.data) < 16:
            return None
        order = "<" if self.data[0] == ord("l") else ">"
        size, serial, fields = struct.unpack_from(order + "3I", self.data, 4)
        start = (16 + fields + 7) // 8 * 8
        if len(self.data) < start + size:
            return None
        data = bytes(self.data[: start + size])
        del self.data[: start + size]
        head = {SERIAL: serial, **dict(unpack("a(yv)", data, 12, order)[0][0])}
        body = unpack(head.get(SIGNATURE, ""), data[start:], 0, order)[0]
        count = head.get(FDS, 0)
        fds, self.fds = self.fds[:count], self.fds[count:]
        return data[1], head, body, fds


def full(uuid: str) -> str:
    """Die lange Form einer vierstelligen Kennung"""
    return f"0000{uuid}-0000-1000-8000-00805f9b34fb" if len(uuid) == 4 else uuid


class Gatt:
    """Die Merkmale eines schon verbundenen Geräts"""

    def __init__(self, uniq: str, ids: tuple[tuple[int, int], ...], *, address: str = "", patience: float = 5):
        """``uniq``: Bluetooth-Adresse aus sysfs; ``ids``: Hersteller und Produkt, falls dort keine steht"""
        self.bus = Bus(address)
        self.path, self.places = "", {}
        try:
            end = time.monotonic() + patience
            while not self._find(uniq, ids):  # Kurz nach dem Verbinden liest BlueZ die Dienste noch
                if time.monotonic() >= end:
                    raise BusError("Bluetooth meldet das Gerät noch nicht vollständig.", "unresolved")
                time.sleep(0.3)
        except BusError:
            self.bus.close()
            raise

    def _find(self, uniq: str, ids) -> bool:
        objects = self.bus.call(BLUEZ, "/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects")[0]
        marks = [f"V{vid:04X}P{pid:04X}" for vid, pid in ids]
        for path, interfaces in objects.items():
            device = interfaces.get(DEVICE, {})
            same = (device.get("Address", "").upper() == uniq.upper() if uniq
                    else any(mark in device.get("Modalias", "").upper() for mark in marks))
            if same and device.get("Connected") and device.get("ServicesResolved"):
                self.path = path
                self.places = {i[CHARACTERISTIC]["UUID"].lower(): place for place, i in objects.items()
                               if place.startswith(path + "/") and CHARACTERISTIC in i}
                return bool(self.places)
        return False

    def read(self, uuid: str) -> bytes:
        return self.bus.call(BLUEZ, self._place(uuid), CHARACTERISTIC, "ReadValue", "a{sv}", {})[0]

    def write(self, uuid: str, data: bytes) -> None:
        self.bus.call(BLUEZ, self._place(uuid), CHARACTERISTIC, "WriteValue", "aya{sv}", data, {"type": ("s", "request")})

    def listen(self, uuid: str) -> int:
        """Dateideskriptor, aus dem jede Meldung einzeln kommt"""
        return self.bus.call(BLUEZ, self._place(uuid), CHARACTERISTIC, "AcquireNotify", "a{sv}", {})[0]

    def _place(self, uuid: str) -> str:
        if full(uuid) not in self.places:
            raise BusError("Das Gerät hat diesen Bluetooth-Dienst nicht.", "missing")
        return self.places[full(uuid)]

    def close(self) -> None:
        self.bus.close()

