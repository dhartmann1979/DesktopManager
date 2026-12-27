"""Richtet die mitgelieferte GNOME-Erweiterung im Benutzerkonto ein, hält sie aktuell und entfernt sie wieder."""

from __future__ import annotations

import ast
import filecmp
import logging
import os
import re
import shutil
import subprocess
from pathlib import Path

log = logging.getLogger(__name__)

PACKAGE = Path(__file__).resolve().parent
UUID = "desktopmanager@tafkardarso"
SCHEMA = "org.gnome.shell.extensions.desktopmanager"
SOURCE = PACKAGE / "gnome" / UUID
FONTS = ("Exo2-700-italic.ttf", "Exo2-800-italic.ttf", "Exo2-LICENSE.txt",
         "IBMPlexSans-400.ttf", "IBMPlexSans-600.ttf", "IBMPlexSans-700.ttf", "IBMPlexSans-LICENSE.txt")
STYLE = "desktopmanager-tafkardarso.css"  # dieselben Namen wie in lib/apps.js der Erweiterung
IMPORT = f'@import url("{STYLE}");'

HINT = "Akkustände, DPI und Licht in den Schnelleinstellungen von GNOME, dazu das Tafkardarso-Design für Leiste, Fenster und Apps."
LOOK = "Design, Fensterrahmen, Farben und Schrift", ["gnome-extensions", "prefs", UUID]
DONE = "Eingerichtet. Melde dich einmal ab und wieder an, dann ist die Erweiterung da."


def _data() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")


def _gtk(version: int) -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / f"gtk-{version}.0"


def target() -> Path:
    return _data() / "gnome-shell/extensions" / UUID


def available() -> bool:
    return "GNOME" in os.environ.get("XDG_CURRENT_DESKTOP", "").upper() and bool(shutil.which("gnome-shell") and shutil.which("gsettings"))


def installed() -> bool:
    return (target() / "metadata.json").exists()


def _same(source: Path, copy: Path) -> bool:
    files = [f.relative_to(source) for f in source.rglob("*") if f.is_file()]
    return all((copy / f).is_file() and filecmp.cmp(source / f, copy / f, shallow=False) for f in files)


def _copy() -> None:
    """Erst vollständig daneben aufbauen, dann tauschen: Eine halbe Erweiterung würde die Shell mit Fehlern laden."""
    place = target()
    place.parent.mkdir(parents=True, exist_ok=True)
    fresh, old = place.with_name(f".{UUID}.neu"), place.with_name(f".{UUID}.alt")
    for rest in (fresh, old):
        shutil.rmtree(rest, ignore_errors=True)
    shutil.copytree(SOURCE, fresh)
    subprocess.run(["glib-compile-schemas", "--strict", str(fresh / "schemas")], check=True, capture_output=True)
    if place.exists():
        place.rename(old)
    fresh.rename(place)
    shutil.rmtree(old, ignore_errors=True)


def _enabled() -> list[str]:
    text = subprocess.run(["gsettings", "get", "org.gnome.shell", "enabled-extensions"], check=True, capture_output=True, text=True).stdout
    return list(ast.literal_eval(text.replace("@as", "").strip()))


def _enable(on: bool) -> None:
    names = _enabled()
    if (UUID in names) != on:
        names = [*names, UUID] if on else [n for n in names if n != UUID]
        subprocess.run(["gsettings", "set", "org.gnome.shell", "enabled-extensions", str(names)], check=True, capture_output=True)


def _fonts() -> None:
    fonts = _data() / "fonts/desktopmanager"
    fonts.mkdir(parents=True, exist_ok=True)
    for name in FONTS:
        if not (fonts / name).exists():
            shutil.copy(PACKAGE / "assets/fonts" / name, fonts / name)


def install() -> None:
    """Wirft OSError oder CalledProcessError. Die Shell findet eine neue Erweiterung erst nach dem nächsten Anmelden."""
    _copy()
    _fonts()
    _enable(True)


def refresh() -> None:
    """Nach einem Update der App zieht die eingerichtete Erweiterung nach."""
    if installed() and not target().is_symlink() and not _same(SOURCE, target()):
        try:
            _copy()
            _fonts()
            style = _gtk(4) / STYLE
            if style.exists():  # die Farben der Fenster sind eingeschaltet. Um GTK 3 kümmert sich die Erweiterung selbst
                shutil.copyfile(SOURCE / "look/apps.css", style)
        except (OSError, subprocess.CalledProcessError) as error:
            log.warning("GNOME-Erweiterung nicht aktualisiert: %s", error)


def _undress(version: int) -> None:
    folder = _gtk(version)
    style, main, ini = folder / STYLE, folder / "gtk.css", folder / "settings.ini"
    if version == 3 and style.is_file() and ini.is_file():
        before = re.match(r"/\* before: (.*) \*/", style.read_text())
        line = r"(?m)^gtk-application-prefer-dark-theme\s*=.*\n?"
        text = re.sub(line, "" if not before or before[1] == "-" else f"gtk-application-prefer-dark-theme={before[1]}\n", ini.read_text())
        ini.write_text(text) if text.strip() not in ("", "[Settings]") else ini.unlink()
    style.unlink(missing_ok=True)
    if main.is_file():
        text = main.read_text()
        kept = "".join(line for line in text.splitlines(keepends=True) if line.strip() != IMPORT)
        if kept != text:
            main.write_text(kept) if kept.strip() else main.unlink()


def _restore() -> None:
    """Schrift und dunkler Stil, wie sie vor dem Design waren. Was seitdem von Hand geändert wurde, bleibt."""
    place = ["gsettings", "--schemadir", str(target() / "schemas")]
    reply = subprocess.run([*place, "get", SCHEMA, "before"], check=False, capture_output=True, text=True).stdout.replace("@a{ss}", "").strip()
    for name, before in ast.literal_eval(reply or "{}").items():
        key = name.split()
        now = subprocess.run(["gsettings", "get", *key], check=False, capture_output=True, text=True).stdout.strip()
        if now.startswith("'IBM Plex Sans") or now == "'prefer-dark'":
            subprocess.run(["gsettings", "set", *key, before] if before else ["gsettings", "reset", *key], check=False, capture_output=True)
    subprocess.run([*place, "reset-recursively", SCHEMA], check=False, capture_output=True)


def remove() -> None:
    _enable(False)
    if installed():
        _restore()
    for version in (3, 4):
        _undress(version)
    shutil.rmtree(target(), ignore_errors=True)
    shutil.rmtree(_data() / "fonts/desktopmanager", ignore_errors=True)
    shutil.rmtree(Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "desktopmanager-gnome", ignore_errors=True)
