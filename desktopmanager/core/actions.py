"""Was eine G-Taste auslöst: Tastenkürzel, Medientaste, Programm oder eine Funktion von DesktopManager."""

from __future__ import annotations

import os
import shlex
import struct
import subprocess
import sys
import time
from pathlib import Path

from .keys import KEYS, MEDIA, MODIFIERS

_UI_DEV_SETUP = 0x405C5503
_UI_DEV_CREATE = 0x5501
_UI_SET_EVBIT = 0x40045564
_UI_SET_KEYBIT = 0x40045565
_EV_SYN, _EV_KEY = 0, 1

if sys.platform == "win32":
    from . import winsys
else:
    import fcntl


class VirtualKeyboard:
    """Sendet Tasten über /dev/uinput. Das funktioniert auch unter Wayland."""

    def __init__(self) -> None:
        self._fd = -1

    @staticmethod
    def allowed() -> bool:
        return os.access("/dev/uinput", os.W_OK)

    def _open(self) -> None:
        self._fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        fcntl.ioctl(self._fd, _UI_SET_EVBIT, _EV_KEY)
        codes = [c for _, c in KEYS.values()] + [c for _, c, _ in MODIFIERS.values()] + [c for _, _, c in MEDIA.values()]
        for code in codes:
            fcntl.ioctl(self._fd, _UI_SET_KEYBIT, code)
        fcntl.ioctl(self._fd, _UI_DEV_SETUP, struct.pack("HHHH80sI", 0x06, 0, 0, 1, b"DesktopManager G-Tasten", 0))
        fcntl.ioctl(self._fd, _UI_DEV_CREATE)
        time.sleep(0.3)  # der Desktop muss die neue Tastatur erst bemerken

    def tap(self, codes: list[int]) -> None:
        if self._fd < 0:
            self._open()
        for pressed in (1, 0):
            for code in codes if pressed else reversed(codes):
                self._emit(_EV_KEY, code, pressed)
            self._emit(_EV_SYN, 0, 0)
            time.sleep(0.02)

    def _emit(self, kind: int, code: int, value: int) -> None:
        os.write(self._fd, struct.pack("llHHi", 0, 0, kind, code, value))

    def close(self) -> None:
        if self._fd >= 0:
            os.close(self._fd)
            self._fd = -1


if sys.platform == "win32":
    VirtualKeyboard = winsys.VirtualKeyboard  # noqa: F811


def key_codes(modifiers: int, usage: int) -> list[int]:
    """Linux-Tastencodes eines Kürzels, Modifikatoren zuerst."""
    codes = [code for bit, (_, code, _) in MODIFIERS.items() if modifiers & bit]
    return codes + ([KEYS[usage][1]] if usage in KEYS else [])


def run_command(command: str) -> None:
    """Startet ein Programm ohne Shell und unabhängig von der App."""
    if not command.strip():
        raise ValueError("Es ist kein Programm eingetragen.")
    if sys.platform == "win32":  # Windows zerlegt die Zeile selbst, dort ist \\ kein Sonderzeichen
        subprocess.Popen(command, cwd=Path.home(), creationflags=subprocess.DETACHED_PROCESS, close_fds=True)
        return
    words = shlex.split(command)
    subprocess.Popen(
        words, start_new_session=True, cwd=Path.home(),
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
