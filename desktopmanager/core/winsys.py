"""Was unter Linux der Kernel und der Desktop liefern, hier für Windows: Wecker, Meldungen über Geräte, Tasten, Autostart."""

from __future__ import annotations

import ctypes
import subprocess
import sys
import time
import winreg
from ctypes import wintypes as w
from pathlib import Path

from .. import APP_ID, APP_NAME
from .winhid import GUID, WAIT_OBJECT, cfg, guid, kernel, milliseconds

RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_MODEL = "Tafkardarso.DesktopManager"  # auch in packaging/windows/setup.iss
SETTLE = 0.3  # beim Einstecken erscheinen die Teile eines Geräts nacheinander

user = ctypes.WinDLL("user32", use_last_error=True)


class Wake:
    """Weckt einen Thread aus ``wait``. Ein Wecken vor dem Einschlafen geht nicht verloren."""

    def __init__(self) -> None:
        self._event = kernel.CreateEventW(None, False, False, None)

    def set(self) -> None:
        kernel.SetEvent(self._event)

    def wait(self, timeout: float, *files, only_errors: bool = False) -> bool:
        """Schläft höchstens ``timeout`` Sekunden, auch unendlich. True: geweckt; sonst Daten in ``files`` oder Zeit um.

        ``only_errors``: Daten in ``files`` wecken nicht. Dass ein Gerät weg ist, merkt dann die Suche.
        """
        handles = [self._event, *(file.fileno() for file in files if not only_errors)]
        array = (w.HANDLE * len(handles))(*handles)
        return kernel.WaitForMultipleObjects(len(handles), array, False, milliseconds(timeout)) == WAIT_OBJECT

    def __del__(self) -> None:
        if getattr(self, "_event", None):
            kernel.CloseHandle(self._event)


class _Filter(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("flags", w.DWORD), ("kind", w.DWORD), ("reserved", w.DWORD), ("guid", GUID), ("rest", ctypes.c_ubyte * 384)]


_Notify = ctypes.WINFUNCTYPE(w.DWORD, w.HANDLE, w.LPVOID, w.DWORD, w.LPVOID, w.DWORD)
cfg.CM_Register_Notification.argtypes = (ctypes.POINTER(_Filter), w.LPVOID, _Notify, ctypes.POINTER(w.HANDLE))
cfg.CM_Register_Notification.restype = w.DWORD


class Uevents:
    """Meldungen über ein- und ausgesteckte Geräte"""

    def __init__(self) -> None:
        self._event = kernel.CreateEventW(None, True, False, None)
        self._call = _Notify(self._told)  # muss leben, solange Windows sie aufrufen kann
        wanted = _Filter(size=ctypes.sizeof(_Filter), kind=0, guid=guid())
        self._registration = w.HANDLE()
        if result := cfg.CM_Register_Notification(ctypes.byref(wanted), None, self._call, ctypes.byref(self._registration)):
            raise OSError(result, "Windows meldet keine Geräte")

    def _told(self, *_) -> int:
        kernel.SetEvent(self._event)
        return 0

    def fileno(self) -> int:
        return self._event

    def read(self) -> dict[str, float]:
        """Wie unter Linux: was sich getan hat und die Sekunden, bis man nachsehen sollte"""
        if kernel.WaitForSingleObject(self._event, 0) != WAIT_OBJECT:
            return {}
        kernel.ResetEvent(self._event)
        return {"hidraw": SETTLE, "bluetooth": SETTLE}


# ---- Tasten senden ----

class _Key(ctypes.Structure):
    _fields_ = [("vk", w.WORD), ("scan", w.WORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", ctypes.c_size_t)]


class _Input(ctypes.Structure):
    # Die Vereinigung in INPUT ist so groß wie ihr größtes Mitglied, die Maus: acht Bytes mehr als die Taste
    _fields_ = [("kind", w.DWORD), ("key", _Key), ("rest", ctypes.c_ubyte * 8)]


# Bis 88 entsprechen die Tastencodes von Linux den Scancodes. Diese hier nicht, sie haben unter Windows die Vorsilbe E0
EXTENDED = {96: 0x1C, 97: 0x1D, 98: 0x35, 99: 0x37, 100: 0x38, 102: 0x47, 103: 0x48, 104: 0x49, 105: 0x4B, 106: 0x4D, 107: 0x4F, 108: 0x50,
            109: 0x51, 110: 0x52, 111: 0x53, 125: 0x5B, 126: 0x5C, 127: 0x5D}
# Tasten ohne festen Scancode über ihre Nummer in Windows
VIRTUAL = {113: 0xAD, 114: 0xAE, 115: 0xAF, 119: 0x13, 140: 0xB7, 155: 0xB4, 158: 0xA6, 159: 0xA7, 163: 0xB0, 164: 0xB3, 165: 0xB1, 166: 0xB2,
           172: 0xAC, 217: 0xAA, 226: 0xB5, **{183 + i: 0x7C + i for i in range(12)}}
SCAN, UP, EXTENDED_FLAG = 8, 2, 1


def key(code: int, pressed: bool) -> _Input | None:
    """Eine Taste nach Linux-Code für ``SendInput`` oder None, wenn Windows sie nicht kennt"""
    flags = 0 if pressed else UP
    if code in VIRTUAL:
        return _Input(1, _Key(VIRTUAL[code], 0, flags | EXTENDED_FLAG, 0, 0))
    if code in EXTENDED:
        return _Input(1, _Key(0, EXTENDED[code], flags | SCAN | EXTENDED_FLAG, 0, 0))
    return _Input(1, _Key(0, code, flags | SCAN, 0, 0)) if code <= 88 else None


class VirtualKeyboard:
    """Sendet Tasten an das Programm im Vordergrund. Programme mit Administratorrechten nehmen sie nicht an."""

    @staticmethod
    def allowed() -> bool:
        return True

    def tap(self, codes: list[int]) -> None:
        for pressed in (True, False):
            keys = [k for code in (codes if pressed else reversed(codes)) if (k := key(code, pressed))]
            if keys and user.SendInput(len(keys), (_Input * len(keys))(*keys), ctypes.sizeof(_Input)) != len(keys):
                raise OSError("Windows nimmt die Tasten gerade nicht an")
            time.sleep(0.02)

    def close(self) -> None:
        pass


# ---- Autostart, Sperren, Neustart ----

def command(*arguments: str) -> list[str]:
    """Wie die App sich selbst startet: als fertiges Programm oder aus dem Quellordner"""
    if getattr(sys, "frozen", False):
        return [sys.executable, *arguments]
    python = Path(sys.executable).with_name("pythonw.exe")
    return [str(python if python.exists() else sys.executable), "-X", "utf8", "-m", APP_ID, *arguments]


def autostart() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as place:
            winreg.QueryValueEx(place, APP_NAME)
            return True
    except OSError:
        return False


def set_autostart(on: bool) -> None:
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as place:
        if on:
            winreg.SetValueEx(place, APP_NAME, 0, winreg.REG_SZ, subprocess.list2cmdline(command("--tray")))
        elif autostart():
            winreg.DeleteValue(place, APP_NAME)


def slept() -> float:
    """Wie lange der Rechner im Ruhezustand war (Sekunden)"""
    total, awake, base = ctypes.c_ulonglong(), ctypes.c_ulonglong(), ctypes.WinDLL("kernelbase")
    base.QueryInterruptTime(ctypes.byref(total))
    base.QueryUnbiasedInterruptTime(ctypes.byref(awake))
    return (total.value - awake.value) / 1e7


def lock(file) -> None:
    """Wie ``flock`` mit LOCK_NB: OSError, wenn ein anderes Programm die Sperre hält"""
    import msvcrt

    file.seek(0)
    msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)


def identify() -> None:
    """Unter diesem Namen führt Windows Fenster, Mitteilungen und den Eintrag im Startmenü zusammen."""
    ctypes.WinDLL("shell32").SetCurrentProcessExplicitAppUserModelID(APP_MODEL)


def title_bar(handle: int, background: tuple[int, int, int]) -> None:
    """Zieht die Farbe des Fensters bis in die Titelleiste, ab Windows 11. Ältere Versionen lehnen ab und behalten ihre Farbe."""
    red, green, blue = background
    window = ctypes.WinDLL("dwmapi")
    for number, value in ((20, int(red + green + blue < 384)), (35, blue << 16 | green << 8 | red)):  # dunkel, Leiste
        window.DwmSetWindowAttribute(w.HWND(handle), number, ctypes.byref(ctypes.c_int(value)), 4)


