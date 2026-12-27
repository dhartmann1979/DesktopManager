"""Ein HID-Gerät direkt über USB ansprechen, wenn Linux dafür keinen hidraw-Knoten anlegt.

Der Bootloader von Sinowealth (0603:1020) nennt in seiner USB-Beschreibung null Endpunkte. Der Treiber usbhid lehnt ihn deshalb ab.
Die Feature-Reports brauchen aber nur die Control-Pipe, und die gibt der Kernel über ``/dev/bus/usb`` frei.
"""

from __future__ import annotations

import ctypes
import errno
import os
import struct
from dataclasses import dataclass
from pathlib import Path

from .hid import WINDOWS, Collection, HidError, HidNode, NoAccess

if not WINDOWS:
    import fcntl

DEVICES = Path("/sys/bus/usb/devices")
KNOWN = {(0x0603, 0x1020): (5, 6)}  # nur dieses Gerät, mit den Feature-Reports aus seinem Ablauf
CONTROL, CLAIM = 0xC0005500 | struct.calcsize("BBHHHIP") << 16, 0x8004550F  # aus linux/usbdevice_fs.h
SET_REPORT, GET_REPORT, FEATURE = (0x21, 0x09), (0xA1, 0x01), 3
PATIENCE = 5000  # Millisekunden


@dataclass(frozen=True)
class UsbNode(HidNode):
    def open(self) -> UsbPort:
        return UsbPort(self.path)

    @property
    def allowed(self) -> bool:
        return os.access(self.path, os.R_OK | os.W_OK)


class UsbPort:
    """Kann nur Feature-Reports, mit denselben Aufrufen wie ``hid.HidrawPort``."""

    def __init__(self, path: str, interface: int = 0):
        self.interface = interface
        try:
            self._fd = os.open(path, os.O_RDWR | os.O_CLOEXEC)
        except PermissionError as error:
            raise NoAccess(errno.EACCES, "Kein Zugriff", path) from error
        except OSError as error:
            raise HidError(error.errno, error.strerror, path) from error
        try:
            self._ioctl(CLAIM, struct.pack("I", interface))
        except HidError:
            self.close()
            raise

    def close(self) -> None:
        if self._fd >= 0:
            os.close(self._fd)  # gibt auch das Interface frei
            self._fd = -1

    def _ioctl(self, number: int, data: bytes) -> int:
        try:
            return fcntl.ioctl(self._fd, number, bytearray(data), True)
        except OSError as error:
            raise HidError(error.errno, error.strerror) from error

    def _control(self, request: tuple[int, int], report_id: int, buffer) -> int:
        return self._ioctl(CONTROL, struct.pack("BBHHHIP", *request, FEATURE << 8 | report_id, self.interface, len(buffer), PATIENCE, ctypes.addressof(buffer)))

    def set_feature(self, data: bytes) -> None:
        buffer = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
        if (sent := self._control(SET_REPORT, data[0], buffer)) != len(data):
            raise HidError(errno.EIO, f"nur {sent} von {len(data)} Byte übertragen")

    def get_feature(self, report_id: int, length: int) -> bytes:
        buffer = (ctypes.c_ubyte * length)()
        count = self._control(GET_REPORT, report_id, buffer)
        return bytes(buffer[:count])


def nodes(root: Path = DEVICES) -> list[UsbNode]:
    """Bekannte Geräte, um die sich kein Treiber kümmert"""
    found = []
    for (vid, pid), reports in KNOWN.items():
        for entry in root.glob("*/idProduct"):
            folder = entry.parent

            def text(name: str, folder: Path = folder) -> str:
                return (folder / name).read_text(errors="replace").strip()

            try:
                if int(text("idVendor"), 16) != vid or int(text("idProduct"), 16) != pid:
                    continue
                if any((face / "driver").exists() for face in folder.glob(f"{folder.name}:*")):
                    continue  # dann gibt es einen hidraw-Knoten
                path = f"/dev/bus/usb/{int(text('busnum')):03d}/{int(text('devnum')):03d}"
                name = text("product") if (folder / "product").exists() else ""
            except (OSError, ValueError):
                continue  # Gerät verschwand während des Lesens
            found.append(UsbNode(path=path, bus=3, vid=vid, pid=pid, name=name, phys=f"usb-{folder.name}/input0", sysfs=str(folder),
                                 collections=(Collection(0xFF00, 1, features=frozenset(reports)),)))
    return found
