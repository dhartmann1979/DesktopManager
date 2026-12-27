"""Zugriff auf HID-Geräte über Linux hidraw – ohne Zusatzbibliotheken. Unter Windows übernimmt ``winhid``.

Ein hidraw-Knoten steht für ein USB-Interface oder ein Bluetooth-Gerät. Was ein Knoten kann, steht in
seinem Report-Descriptor; danach wird ausgewählt, nicht nach Interface-Nummern.
"""

from __future__ import annotations

import errno
import os
import re
import select
import sys
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from . import brands

WINDOWS = sys.platform == "win32"
if not WINDOWS:
    import fcntl

SYSFS = Path("/sys/class/hidraw")
BUS_BLUETOOTH = 0x0005

VID_RAPOO = 0x24AE
VID_LOGITECH = 0x046D
VID_RAZER = 0x1532


class HidError(OSError):
    """Das Gerät ist weg oder hat einen Transfer abgelehnt."""


class NoAccess(HidError):
    """Der Benutzer darf den hidraw-Knoten nicht öffnen (udev-Regel fehlt)."""

HID_PART = re.compile(r"[0-9A-F]{4}:[0-9A-F]{4}:[0-9A-F]{4}\.[0-9A-F]{4}", re.IGNORECASE)


@dataclass(frozen=True)
class Collection:
    """Eine oberste HID-Collection mit den Report-IDs, die sie benutzt."""

    page: int
    usage: int
    inputs: frozenset[int] = frozenset()
    outputs: frozenset[int] = frozenset()
    features: frozenset[int] = frozenset()


def parse_descriptor(data: bytes) -> list[Collection]:
    """Liest die obersten Collections aus einem Report-Descriptor."""
    found: list[Collection] = []
    page = report_id = depth = 0
    stack: list[tuple[int, int]] = []
    usage: int | None = None
    top: tuple[int, int] | None = None
    kinds: dict[int, set[int]] = {0x80: set(), 0x90: set(), 0xB0: set()}
    pos = 0
    while pos < len(data):
        prefix = data[pos]
        if prefix == 0xFE:  # Long Item
            pos += 3 + (data[pos + 1] if pos + 1 < len(data) else 0)
            continue
        size = (0, 1, 2, 4)[prefix & 3]
        value = int.from_bytes(data[pos + 1 : pos + 1 + size], "little")
        pos += 1 + size
        tag = prefix & 0xFC
        if tag == 0x04:
            page = value
        elif tag == 0x84:
            report_id = value
        elif tag == 0xA4:  # Push
            stack.append((page, report_id))
        elif tag == 0xB4 and stack:  # Pop
            page, report_id = stack.pop()
        elif tag == 0x08:
            usage = value if usage is None else usage
        elif tag == 0xA0:
            if depth == 0:
                raw = usage or 0
                top = (raw >> 16 or page, raw & 0xFFFF)
                kinds = {0x80: set(), 0x90: set(), 0xB0: set()}
            depth += 1
            usage = None
        elif tag == 0xC0:
            depth -= 1
            if depth == 0 and top:
                found.append(
                    Collection(*top, frozenset(kinds[0x80]), frozenset(kinds[0x90]), frozenset(kinds[0xB0]))
                )
        elif tag in kinds:
            kinds[tag].add(report_id)
            usage = None
    return found


@dataclass(frozen=True)
class HidNode:
    """Ein hidraw-Knoten mit allem, was sysfs über ihn verrät."""

    path: str
    bus: int
    vid: int
    pid: int
    name: str
    phys: str = ""
    uniq: str = ""
    sysfs: str = ""
    revision: str = ""  # Gerätestand aus der USB-Beschreibung (bcdDevice), zum Beispiel „9.04“
    collections: tuple[Collection, ...] = field(default=(), repr=False)

    @property
    def key(self) -> str:
        return f"{self.path}|{self.vid:04x}:{self.pid:04x}|{self.phys}|{self.uniq}"

    @property
    def bluetooth(self) -> bool:
        return self.bus == BUS_BLUETOOTH

    @property
    def behind_receiver(self) -> bool:
        """True für Unterknoten, die hid-logitech-dj je gekoppeltem Gerät anlegt."""
        # Auch PCI-Adressen im Pfad haben zwei Doppelpunkte und einen Punkt, deshalb zählt die genaue Form
        return sum(bool(HID_PART.fullmatch(part)) for part in self.sysfs.split("/")) > 1

    @property
    def interface(self) -> int:
        """Nummer des USB-Interfaces; der Kernel hängt sie an den Anschluss an (…/input2)."""
        tail = self.phys.rpartition("/input")[2]
        return int(tail) if tail.isdigit() else -1

    @property
    def place(self) -> str:
        """Der Anschluss ohne Interface: gleich für alle Knoten eines USB-Geräts."""
        return self.phys.partition("/input")[0]

    def has(self, *, page: int | None = None, input: int | None = None, output: int | None = None,
            feature: int | None = None) -> bool:
        return any(
            (page is None or c.page == page)
            and (input is None or input in c.inputs)
            and (output is None or output in c.outputs)
            and (feature is None or feature in c.features)
            for c in self.collections
        )

    def open(self) -> HidrawPort:
        if WINDOWS:
            from .winhid import WindowsPort

            return WindowsPort(self.path)
        return HidrawPort(self.path)


def _revision(folder: Path) -> str:
    """``bcdDevice`` steht ein paar Ebenen über dem HID-Gerät am USB-Gerät selbst. Über Bluetooth gibt es das nicht."""
    for parent in list(folder.parents)[:6]:
        try:
            text = (parent / "bcdDevice").read_text().strip()
        except OSError:
            continue
        return f"{text[:-2].lstrip('0') or '0'}.{text[-2:]}" if len(text) == 4 else ""
    return ""


def enumerate_nodes(wanted: Callable[[int, int], bool] = brands.wanted, root: Path = SYSFS) -> list[HidNode]:
    if WINDOWS:
        from . import winhid

        return winhid.enumerate_nodes(wanted)
    nodes = []
    for entry in sorted(root.glob("hidraw*"), key=lambda p: int(p.name[6:] or 0)):
        try:
            uevent = dict(
                line.split("=", 1) for line in (entry / "device/uevent").read_text(errors="replace").splitlines()
                if "=" in line
            )
            bus, vid, pid = (int(x, 16) for x in uevent["HID_ID"].split(":"))
            if not wanted(vid, pid):
                continue
            nodes.append(
                HidNode(
                    path=f"/dev/{entry.name}", bus=bus, vid=vid, pid=pid,
                    name=uevent.get("HID_NAME", "").strip(),
                    phys=uevent.get("HID_PHYS", ""), uniq=uevent.get("HID_UNIQ", ""),
                    sysfs=os.path.realpath(entry / "device"), revision=_revision(Path(os.path.realpath(entry / "device"))),
                    collections=tuple(parse_descriptor((entry / "device/report_descriptor").read_bytes())),
                )
            )
        except (OSError, KeyError, ValueError):
            continue  # Gerät verschwand während des Lesens
    if root == SYSFS:
        from . import usbraw

        nodes += [node for node in usbraw.nodes() if wanted(node.vid, node.pid)]
    return nodes


def _ioc(number: int, length: int) -> int:
    return (3 << 30) | (length << 16) | (ord("H") << 8) | number


class HidrawPort:
    """Ein geöffneter hidraw-Knoten. Gehört immer genau einem Thread."""

    def __init__(self, path: str):
        try:
            self._fd = os.open(path, os.O_RDWR | os.O_NONBLOCK | os.O_CLOEXEC)
        except PermissionError as error:
            raise NoAccess(errno.EACCES, "Kein Zugriff", path) from error
        except OSError as error:
            raise HidError(error.errno, error.strerror, path) from error

    def fileno(self) -> int:
        return self._fd

    def close(self) -> None:
        if self._fd >= 0:
            os.close(self._fd)
            self._fd = -1

    @contextmanager
    def exclusive(self):
        """Hält andere Programme, die diese Sperre auch benutzen, für die Dauer einer Anfrage vom Gerät fern."""
        fcntl.flock(self._fd, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(self._fd, fcntl.LOCK_UN)

    def _ioctl(self, number: int, buffer: bytearray) -> bytes:
        try:
            count = fcntl.ioctl(self._fd, _ioc(number, len(buffer)), buffer, True)
        except OSError as error:
            raise HidError(error.errno, error.strerror) from error
        return bytes(buffer[:count])

    def write(self, data: bytes) -> None:
        """Output-Report über die übliche Schreibschnittstelle; Byte 0 ist die Report-ID."""
        try:
            os.write(self._fd, data)
        except OSError as error:
            raise HidError(error.errno, error.strerror) from error

    def set_output(self, data: bytes) -> None:
        """SET_REPORT(Output) über die Control-Pipe (HIDIOCSOUTPUT)."""
        self._ioctl(0x0B, bytearray(data))

    def get_input(self, report_id: int, length: int) -> bytes:
        """GET_REPORT(Input) über die Control-Pipe (HIDIOCGINPUT)."""
        return self._ioctl(0x0A, bytearray([report_id]) + bytearray(length - 1))

    def set_feature(self, data: bytes) -> None:
        self._ioctl(0x06, bytearray(data))

    def get_feature(self, report_id: int, length: int) -> bytes:
        return self._ioctl(0x07, bytearray([report_id]) + bytearray(length - 1))

    def read(self, timeout: float) -> bytes | None:
        """Ein Input-Report oder None nach Ablauf der Wartezeit."""
        ready, _, _ = select.select([self._fd], [], [], timeout)
        if not ready:
            return None
        try:
            data = os.read(self._fd, 256)
        except BlockingIOError:
            return None
        except OSError as error:
            raise HidError(error.errno, error.strerror) from error
        if not data:
            raise HidError(errno.ENODEV, "Gerät getrennt")
        return data
