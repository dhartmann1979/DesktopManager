"""HID-Geräte unter Windows, mit denselben Aufrufen wie ``hid.HidrawPort`` unter Linux.

Linux hat einen Knoten je USB-Interface. Windows teilt dasselbe Interface auf: Jede oberste Collection ist ein eigenes Gerät
mit eigenem Pfad. Hier werden sie wieder zusammengefügt. Jeder Transfer geht an die Collection, der seine Report-ID gehört.
Tastaturen und Mäuse hält Windows geschlossen. Mit ihnen geht nur, was keine Lese- und Schreibrechte braucht, zum Beispiel
Feature-Reports.
"""

from __future__ import annotations

import collections
import contextlib
import ctypes
import errno
import math
import re
import threading
from collections.abc import Callable
from ctypes import wintypes as w
from dataclasses import dataclass

from .hid import BUS_BLUETOOTH, Collection, HidError, HidNode, NoAccess

BUS_USB = 3
GENERIC_READ, GENERIC_WRITE, SHARE, OPEN_EXISTING, OVERLAPPED_FLAG = 0x80000000, 0x40000000, 3, 3, 0x40000000
INVALID, INFINITE = w.HANDLE(-1).value, 0xFFFFFFFF
ACCESS_DENIED, SHARING_VIOLATION, IO_PENDING, ERROR_MORE_DATA = 5, 32, 997, 234
WAIT_OBJECT, WAIT_TIMEOUT = 0, 258
CR_SUCCESS, CR_BUFFER_SMALL = 0, 26
HIDP_SUCCESS = 0x110000
WRITE_TIMEOUT = 2000  # Millisekunden
KEEP_REPORTS = 512
QUEUE_BUFFERS = 128  # so viele Reports hält Windows für uns bereit

kernel = ctypes.WinDLL("kernel32", use_last_error=True)
hiddll = ctypes.WinDLL("hid", use_last_error=True)
cfg = ctypes.WinDLL("cfgmgr32")


class GUID(ctypes.Structure):
    _fields_ = [("a", w.DWORD), ("b", w.WORD), ("c", w.WORD), ("d", ctypes.c_ubyte * 8)]


class PROPERTY(ctypes.Structure):
    _fields_ = [("guid", GUID), ("pid", w.ULONG)]


class ATTRIBUTES(ctypes.Structure):
    _fields_ = [("size", w.ULONG), ("vid", w.USHORT), ("pid", w.USHORT), ("version", w.USHORT)]


class CAPS(ctypes.Structure):
    _fields_ = [("usage", w.USHORT), ("page", w.USHORT), ("input_length", w.USHORT), ("output_length", w.USHORT),
                ("feature_length", w.USHORT), ("reserved", w.USHORT * 17), ("nodes", w.USHORT), ("input_buttons", w.USHORT),
                ("input_values", w.USHORT), ("input_data", w.USHORT), ("output_buttons", w.USHORT), ("output_values", w.USHORT),
                ("output_data", w.USHORT), ("feature_buttons", w.USHORT), ("feature_values", w.USHORT), ("feature_data", w.USHORT)]


class OVERLAPPED(ctypes.Structure):
    _fields_ = [("internal", ctypes.c_size_t), ("high", ctypes.c_size_t), ("offset", w.DWORD), ("offset_high", w.DWORD), ("event", w.HANDLE)]


CAP_SIZE = 72  # HIDP_BUTTON_CAPS und HIDP_VALUE_CAPS sind gleich groß und beginnen beide mit Usage-Page und Report-ID


def _declare(library, name: str, result, *arguments) -> None:
    function = getattr(library, name)
    function.restype, function.argtypes = result, arguments


P = ctypes.POINTER
_declare(kernel, "CreateFileW", w.HANDLE, w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE)
_declare(kernel, "CloseHandle", w.BOOL, w.HANDLE)
_declare(kernel, "CreateEventW", w.HANDLE, w.LPVOID, w.BOOL, w.BOOL, w.LPCWSTR)
_declare(kernel, "SetEvent", w.BOOL, w.HANDLE)
_declare(kernel, "ResetEvent", w.BOOL, w.HANDLE)
_declare(kernel, "WaitForSingleObject", w.DWORD, w.HANDLE, w.DWORD)
_declare(kernel, "WaitForMultipleObjects", w.DWORD, w.DWORD, P(w.HANDLE), w.BOOL, w.DWORD)
_declare(kernel, "ReadFile", w.BOOL, w.HANDLE, w.LPVOID, w.DWORD, P(w.DWORD), P(OVERLAPPED))
_declare(kernel, "WriteFile", w.BOOL, w.HANDLE, w.LPCVOID, w.DWORD, P(w.DWORD), P(OVERLAPPED))
_declare(kernel, "GetOverlappedResult", w.BOOL, w.HANDLE, P(OVERLAPPED), P(w.DWORD), w.BOOL)
_declare(kernel, "CancelIoEx", w.BOOL, w.HANDLE, P(OVERLAPPED))
_declare(hiddll, "HidD_GetHidGuid", None, P(GUID))
_declare(hiddll, "HidD_GetAttributes", ctypes.c_ubyte, w.HANDLE, P(ATTRIBUTES))
_declare(hiddll, "HidD_GetPreparsedData", ctypes.c_ubyte, w.HANDLE, P(ctypes.c_void_p))
_declare(hiddll, "HidD_FreePreparsedData", ctypes.c_ubyte, ctypes.c_void_p)
_declare(hiddll, "HidD_SetNumInputBuffers", ctypes.c_ubyte, w.HANDLE, w.ULONG)
_declare(hiddll, "HidP_GetCaps", w.LONG, ctypes.c_void_p, P(CAPS))
for _name in ("HidP_GetButtonCaps", "HidP_GetValueCaps"):
    _declare(hiddll, _name, w.LONG, ctypes.c_int, w.LPVOID, P(w.USHORT), ctypes.c_void_p)
for _name in ("HidD_GetProductString", "HidD_GetManufacturerString", "HidD_GetSerialNumberString", "HidD_SetFeature", "HidD_GetFeature",
              "HidD_SetOutputReport", "HidD_GetInputReport"):
    _declare(hiddll, _name, ctypes.c_ubyte, w.HANDLE, w.LPVOID, w.ULONG)
_declare(cfg, "CM_Get_Device_Interface_List_SizeW", w.DWORD, P(w.ULONG), P(GUID), w.LPCWSTR, w.ULONG)
_declare(cfg, "CM_Get_Device_Interface_ListW", w.DWORD, P(GUID), w.LPCWSTR, w.LPVOID, w.ULONG, w.ULONG)
_declare(cfg, "CM_Get_Device_Interface_PropertyW", w.DWORD, w.LPCWSTR, P(PROPERTY), P(w.ULONG), w.LPVOID, P(w.ULONG), w.ULONG)
_declare(cfg, "CM_Locate_DevNodeW", w.DWORD, P(w.DWORD), w.LPCWSTR, w.ULONG)
_declare(cfg, "CM_Get_Parent", w.DWORD, P(w.DWORD), w.DWORD, w.ULONG)
_declare(cfg, "CM_Get_Device_IDW", w.DWORD, w.DWORD, w.LPWSTR, w.ULONG, w.ULONG)

INSTANCE_ID = PROPERTY(GUID(0x78C34FC8, 0x104A, 0x4ACA, (ctypes.c_ubyte * 8)(0x9E, 0xA4, 0x52, 0x4D, 0x52, 0x99, 0x6E, 0x57)), 256)


@dataclass(frozen=True)
class Part:
    """Eine oberste Collection, unter Windows ein eigenes Gerät"""

    path: str
    collection: Collection
    input_length: int
    output_length: int
    feature_length: int


# Pfad eines Knotens zu seinen Collections, gefüllt beim Suchen
_known: dict[str, tuple[Part, ...]] = {}
# Was ein Gerät kann, ändert sich nicht, solange es steckt. So muss die Suche es nicht jedes Mal öffnen
_seen: dict[str, tuple] = {}


def guid() -> GUID:
    found = GUID()
    hiddll.HidD_GetHidGuid(ctypes.byref(found))
    return found


def _paths() -> list[str]:
    kind = guid()
    for _ in range(5):  # zwischen beiden Aufrufen kann ein Gerät dazukommen
        size = w.ULONG()
        if cfg.CM_Get_Device_Interface_List_SizeW(ctypes.byref(size), ctypes.byref(kind), None, 0) != CR_SUCCESS:
            return []
        buffer = ctypes.create_unicode_buffer(size.value)
        result = cfg.CM_Get_Device_Interface_ListW(ctypes.byref(kind), None, buffer, size, 0)
        if result == CR_SUCCESS:
            return [path for path in buffer[:].split("\0") if path]
        if result != CR_BUFFER_SMALL:
            break
    return []


def _family(path: str) -> list[str]:
    """Kennungen des Geräts, des Interfaces darüber und des USB-Geräts, zu dem es gehört"""
    kind, size, buffer = w.ULONG(), w.ULONG(800), ctypes.create_unicode_buffer(400)
    if cfg.CM_Get_Device_Interface_PropertyW(path, ctypes.byref(INSTANCE_ID), ctypes.byref(kind), buffer, ctypes.byref(size), 0) != CR_SUCCESS:
        return []
    found, node = [buffer.value], w.DWORD()
    if cfg.CM_Locate_DevNodeW(ctypes.byref(node), buffer.value, 0) != CR_SUCCESS:
        return found
    for _ in range(2):
        parent = w.DWORD()
        if cfg.CM_Get_Parent(ctypes.byref(parent), node, 0) != CR_SUCCESS or cfg.CM_Get_Device_IDW(parent, buffer, 400, 0) != CR_SUCCESS:
            break
        found.append(buffer.value)
        node = parent
    return found


def _report_ids(data: ctypes.c_void_p, caps: CAPS, kind: int) -> frozenset[int]:
    name = ("input", "output", "feature")[kind]
    found = set()
    for call, count in ((hiddll.HidP_GetButtonCaps, getattr(caps, f"{name}_buttons")), (hiddll.HidP_GetValueCaps, getattr(caps, f"{name}_values"))):
        if not count:
            continue
        number, buffer = w.USHORT(count), ctypes.create_string_buffer(CAP_SIZE * count)
        if call(kind, buffer, ctypes.byref(number), data) == HIDP_SUCCESS:
            found |= {buffer.raw[CAP_SIZE * i + 2] for i in range(number.value)}
    return frozenset(found)


def _text(call, handle: int) -> str:
    buffer = ctypes.create_unicode_buffer(127)
    return buffer.value.strip() if call(handle, buffer, ctypes.sizeof(buffer)) else ""


def _look(path: str) -> tuple | None:
    """Fragt ein Gerät nach Kennung, Namen und Collection. Dafür sind keine Rechte nötig, auch nicht bei Tastaturen."""
    handle = kernel.CreateFileW(path, 0, SHARE, None, OPEN_EXISTING, 0, None)
    if handle in (INVALID, None):
        return None
    data = ctypes.c_void_p()
    try:
        about = ATTRIBUTES(ctypes.sizeof(ATTRIBUTES))
        if not hiddll.HidD_GetAttributes(handle, ctypes.byref(about)) or not hiddll.HidD_GetPreparsedData(handle, ctypes.byref(data)):
            return None
        caps = CAPS()
        if hiddll.HidP_GetCaps(data, ctypes.byref(caps)) != HIDP_SUCCESS:
            return None
        collection = Collection(caps.page, caps.usage, *(_report_ids(data, caps, kind) for kind in range(3)))
        maker, name = _text(hiddll.HidD_GetManufacturerString, handle), _text(hiddll.HidD_GetProductString, handle)
        if maker and not name.lower().startswith(maker.lower()):  # so setzt auch Linux den Namen zusammen
            name = f"{maker} {name}".strip()
        serial = _text(hiddll.HidD_GetSerialNumberString, handle)
        return about.vid, about.pid, about.version, name, serial, Part(path, collection, caps.input_length, caps.output_length, caps.feature_length)
    finally:
        if data:
            hiddll.HidD_FreePreparsedData(data)
        kernel.CloseHandle(handle)


def enumerate_nodes(wanted: Callable[[int, int], bool]) -> list[HidNode]:
    paths = _paths()
    for path in [p for p in _seen if p not in paths]:
        del _seen[path]
    groups: dict[str, list[tuple]] = {}
    for path in paths:
        if path not in _seen:
            ids = re.search(r"vid[_&](?:\w{4})?(\w{4}).*?pid[_&](\w{4})", path, re.IGNORECASE)
            if ids and not wanted(int(ids[1], 16), int(ids[2], 16)):  # fremde Geräte gar nicht erst öffnen
                continue
            family = _family(path)
            found = _look(path)
            if not found or not family:
                continue
            _seen[path] = found, family
        about, family = _seen[path]
        if wanted(about[0], about[1]):
            groups.setdefault(family[1] if len(family) > 1 else family[0], []).append((path, about, family))
    nodes = []
    for interface, members in sorted(groups.items()):
        members.sort(key=lambda member: member[0])
        path, (vid, pid, version, name, serial, _), family = members[0]
        parts = tuple(about[5] for _, about, _ in members)
        _known[path] = parts
        number = re.search(r"&MI_(\w\w)", interface, re.IGNORECASE)
        place = family[2] if number and len(family) > 2 else interface
        bluetooth = interface.upper().startswith("BTH")
        nodes.append(HidNode(
            path=path, bus=BUS_BLUETOOTH if bluetooth else BUS_USB, vid=vid, pid=pid, name=name,
            phys=f"{place}/input{int(number[1], 16) if number else 0}", uniq=serial, sysfs=interface,
            revision="" if bluetooth else f"{version >> 8:x}.{version & 0xFF:02x}", collections=tuple(part.collection for part in parts)))
    return nodes


def _error(code: int | None = None) -> HidError:
    code = ctypes.get_last_error() if code is None else code
    if code in (ACCESS_DENIED, SHARING_VIOLATION):
        return NoAccess(errno.EACCES, "Kein Zugriff")
    return HidError(errno.EIO, ctypes.FormatError(code).strip())


class _Channel:
    """Eine geöffnete Collection. Ist sie lesbar, holt ein eigener Thread ihre Reports ab."""

    def __init__(self, part: Part, port: WindowsPort):
        self.part, self.port = part, port
        self.thread: threading.Thread | None = None
        self.full = True
        self.handle = kernel.CreateFileW(part.path, GENERIC_READ | GENERIC_WRITE, SHARE, None, OPEN_EXISTING, OVERLAPPED_FLAG, None)
        if self.handle in (INVALID, None):
            self.full = False
            self.handle = kernel.CreateFileW(part.path, 0, SHARE, None, OPEN_EXISTING, OVERLAPPED_FLAG, None)
            if self.handle in (INVALID, None):
                raise _error()
        if self.full and part.input_length:
            hiddll.HidD_SetNumInputBuffers(self.handle, QUEUE_BUFFERS)
            self.thread = threading.Thread(target=self._listen, name="hid", daemon=True)

    def _listen(self) -> None:
        event = kernel.CreateEventW(None, True, False, None)
        buffer, count = ctypes.create_string_buffer(self.part.input_length), w.DWORD()
        unnumbered = self.part.collection.inputs <= {0}
        try:
            while not self.port.closing:
                job = OVERLAPPED(event=event)
                kernel.ResetEvent(event)
                if not kernel.ReadFile(self.handle, buffer, len(buffer), None, ctypes.byref(job)) and ctypes.get_last_error() != IO_PENDING:
                    return
                # Ohne die Frist bliebe der Thread hängen, wenn das Schließen genau vor ReadFile kam
                while kernel.WaitForSingleObject(event, 1000) == WAIT_TIMEOUT:
                    if self.port.closing:
                        kernel.CancelIoEx(self.handle, ctypes.byref(job))
                if not kernel.GetOverlappedResult(self.handle, ctypes.byref(job), ctypes.byref(count), True):
                    return
                # Ohne Report-IDs stellt Windows eine Null voran, Linux nicht
                self.port.arrived(buffer.raw[1 if unnumbered else 0 : count.value])
        finally:
            kernel.CloseHandle(event)
            self.port.lost()

    def write(self, data: bytes) -> None:
        event, count = kernel.CreateEventW(None, True, False, None), w.DWORD()
        job = OVERLAPPED(event=event)
        try:
            if not kernel.WriteFile(self.handle, data, len(data), None, ctypes.byref(job)) and ctypes.get_last_error() != IO_PENDING:
                raise _error()
            late = kernel.WaitForSingleObject(event, WRITE_TIMEOUT) == WAIT_TIMEOUT
            if late:
                kernel.CancelIoEx(self.handle, ctypes.byref(job))
            if not kernel.GetOverlappedResult(self.handle, ctypes.byref(job), ctypes.byref(count), True):
                raise HidError(errno.ETIMEDOUT, "Das Gerät antwortet nicht") if late else _error()
        finally:
            kernel.CloseHandle(event)

    def close(self) -> None:
        kernel.CancelIoEx(self.handle, None)
        if self.thread and self.thread.is_alive() and self.thread is not threading.current_thread():
            self.thread.join(timeout=3)
        kernel.CloseHandle(self.handle)


class WindowsPort:
    """Ein geöffnetes Interface. Gehört immer genau einem Thread."""

    def __init__(self, path: str):
        parts = _known.get(path)
        if not parts:
            raise HidError(errno.ENODEV, "Gerät getrennt", path)
        self.closing = self._dead = False
        self._listening = 0
        self._lock = threading.Lock()
        self._reports: collections.deque[bytes] = collections.deque(maxlen=KEEP_REPORTS)
        self._event = kernel.CreateEventW(None, True, False, None)
        self._channels: list[_Channel] = []
        problem: HidError | None = None
        for part in parts:
            try:
                self._channels.append(_Channel(part, self))
            except HidError as error:
                problem = error
        if not self._channels:
            kernel.CloseHandle(self._event)
            self._event = None
            raise problem or HidError(errno.ENODEV, "Gerät getrennt", path)
        listening = [channel.thread for channel in self._channels if channel.thread]
        self._listening = len(listening)
        for thread in listening:
            thread.start()

    def fileno(self) -> int:
        """Ereignis, das Windows meldet, solange Reports warten. ``winsys.Wake`` wartet darauf."""
        return self._event

    def arrived(self, report: bytes) -> None:
        with self._lock:
            self._reports.append(report)
            kernel.SetEvent(self._event)

    def lost(self) -> None:
        with self._lock:
            self._listening -= 1
            if not self.closing and not self._listening:  # hört nur eine Collection auf, lebt das Gerät noch
                self._dead = True
                kernel.SetEvent(self._event)

    def close(self) -> None:
        if self._event is None:
            return
        with self._lock:
            self.closing = True
        for channel in self._channels:
            channel.close()
        with self._lock:
            kernel.CloseHandle(self._event)
            self._event = None

    @contextlib.contextmanager
    def exclusive(self):
        """Unter Linux hält das andere Programme fern. Windows kennt dafür keine gemeinsame Sperre."""
        yield

    def _channel(self, kind: str, report_id: int) -> _Channel:
        own = [c for c in self._channels if report_id in getattr(c.part.collection, f"{kind}s")]
        # Ungenannte Reports nimmt wie unter Linux das Gerät selbst an oder lehnt sie ab
        own = own or [c for c in self._channels if getattr(c.part, f"{kind}_length")]
        if not own:
            raise HidError(errno.EPIPE, "Diesen Report kennt das Gerät nicht")
        return max(own, key=lambda c: c.full)

    @staticmethod
    def _filled(data: bytes, length: int) -> bytes:
        """Windows verlangt immer die volle Länge des größten Reports und kürzt selbst."""
        return bytes(data).ljust(length, b"\0")

    def write(self, data: bytes) -> None:
        channel = self._channel("output", data[0])
        channel.write(self._filled(data, channel.part.output_length))

    def _control(self, call, channel: _Channel, data: bytes) -> bytes:
        buffer = ctypes.create_string_buffer(data, len(data))
        if not call(channel.handle, buffer, len(data)):
            raise _error()
        return buffer.raw

    def set_output(self, data: bytes) -> None:
        channel = self._channel("output", data[0])
        self._control(hiddll.HidD_SetOutputReport, channel, self._filled(data, channel.part.output_length))

    def get_input(self, report_id: int, length: int) -> bytes:
        channel = self._channel("input", report_id)
        return self._control(hiddll.HidD_GetInputReport, channel, self._filled(bytes([report_id]), max(length, channel.part.input_length)))[:length]

    def set_feature(self, data: bytes) -> None:
        channel = self._channel("feature", data[0])
        self._control(hiddll.HidD_SetFeature, channel, self._filled(data, channel.part.feature_length))

    def get_feature(self, report_id: int, length: int) -> bytes:
        channel = self._channel("feature", report_id)
        return self._control(hiddll.HidD_GetFeature, channel, self._filled(bytes([report_id]), max(length, channel.part.feature_length)))[:length]

    def read(self, timeout: float) -> bytes | None:
        """Ein Input-Report oder None nach Ablauf der Wartezeit."""
        kernel.WaitForSingleObject(self._event, milliseconds(timeout))
        with self._lock:
            report = self._reports.popleft() if self._reports else None
            if not self._reports and not self._dead:
                kernel.ResetEvent(self._event)
            if report is None and self._dead:
                raise HidError(errno.ENODEV, "Gerät getrennt")
        return report


def milliseconds(seconds: float) -> int:
    return INFINITE if seconds == math.inf else min(INFINITE - 1, math.ceil(max(0.0, seconds) * 1000))
