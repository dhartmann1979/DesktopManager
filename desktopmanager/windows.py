"""Tafkardarso-Design für Windows: dunkel, blaue Akzente und farbige Titelleisten, wählbar unter „Personalisierung“."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

if sys.platform == "win32":
    import winreg

ACCENT = 0x10297A  # tief genug für die Taskleiste, Schalter hellt Windows selbst auf
THEME = f"""; Tafkardarso, gehört zu DesktopManager
[Theme]
DisplayName=Tafkardarso

[Control Panel\\Desktop]
Wallpaper={{wallpaper}}
TileWallpaper=0
WallpaperStyle=10

[VisualStyles]
Path=%SystemRoot%\\resources\\themes\\Aero\\Aero.msstyles
ColorStyle=NormalColor
Size=NormalSize
AutoColorization=0
ColorizationColor=0XC4{ACCENT:06X}
SystemMode=Dark
AppMode=Dark

[MasterThemeSelector]
MTSM=RJSPBS
"""
THEMES = r"Software\Microsoft\Windows\CurrentVersion\Themes"
OWN = r"Software\DesktopManager"
# Diese beiden Schalter kennt eine Theme-Datei nicht: Farbe auf Titelleisten, Farbe auf Startmenü und Taskleiste
SWITCHES = {"titel": (r"Software\Microsoft\Windows\DWM", "ColorPrevalence"), "leiste": (THEMES + r"\Personalize", "ColorPrevalence")}
WALLPAPER = Path(__file__).resolve().parent / "assets/hintergrund.jpg"
HINT = "Richtet das Design „Tafkardarso“ für ganz Windows ein: dunkel, blaue Akzente, farbige Titelleisten und ein eigener Hintergrund."
LOOK = "Design, Farben und Titelleisten", ["explorer.exe", "ms-settings:themes"]
DONE = "Windows öffnet jetzt „Designs“. Dort kannst du jederzeit zu deinem alten Design zurück."


def _folder() -> Path:
    return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local") / "Microsoft/Windows/Themes"


def _file() -> Path:
    return _folder() / "Tafkardarso.theme"


def available() -> bool:
    return sys.platform == "win32"


def installed() -> bool:
    return _file().exists()


def _get(place: str, name: str) -> int | str | None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, place) as key:
            return winreg.QueryValueEx(key, name)[0]
    except OSError:
        return None


def _set(place: str, name: str, value: int) -> None:
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, place) as key:
        winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, value)


def install() -> None:
    file = _file()
    file.parent.mkdir(parents=True, exist_ok=True)
    picture = file.with_suffix(".jpg")
    picture.write_bytes(WALLPAPER.read_bytes())  # im Programmordner verschwände das Bild bei jedem Update kurz
    file.write_text(THEME.format(wallpaper=picture), encoding="utf-16")
    for name, (place, value) in SWITCHES.items():
        if _get(OWN, name) is None:
            _set(OWN, name, _get(place, value) or 0)
        _set(place, value, 1)
    os.startfile(file)  # Windows wendet es an und zeigt seine Seite „Designs“


def refresh() -> None:
    """Die Dateien des Designs ändern sich mit einem Update der App nicht."""


def remove() -> None:
    if str(_get(THEMES, "CurrentTheme") or "").lower() == str(_file()).lower():
        subprocess.Popen(["explorer.exe", "ms-settings:themes"])
        raise ValueError("Das Design „Tafkardarso“ ist noch gewählt. Wähle unter „Designs“ ein anderes, dann schalte hier noch einmal aus.")
    for name, (place, value) in SWITCHES.items():
        if (before := _get(OWN, name)) is not None:
            _set(place, value, before)
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, OWN)
    except OSError:
        pass
    for file in (_file(), _file().with_suffix(".jpg")):
        file.unlink(missing_ok=True)
