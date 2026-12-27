"""Richtet die mitgelieferte GNOME-Erweiterung im Benutzerkonto ein, hält sie aktuell und entfernt sie wieder."""

from __future__ import annotations

import ast
import filecmp
import logging
import os
import shutil
import subprocess
from pathlib import Path

log = logging.getLogger(__name__)

PACKAGE = Path(__file__).resolve().parent
UUID = "desktopmanager@tafkardarso"
SOURCE = PACKAGE / "gnome" / UUID
FONTS = ("Exo2-700-italic.ttf", "Exo2-800-italic.ttf", "Exo2-LICENSE.txt")
STYLE = "desktopmanager-tafkardarso.css"  # dieselben Namen wie in lib/programme.js der Erweiterung
IMPORT = f'@import url("{STYLE}");'

HINT = "Akkustände, DPI und Licht in den Schnelleinstellungen von GNOME, dazu das Tafkardarso-Design für Leiste, Fenster und Apps."
DONE = "Eingerichtet. Melde dich einmal ab und wieder an, dann ist die Erweiterung da."


def _data() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")


def _gtk() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "gtk-4.0"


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


def install() -> None:
    """Wirft OSError oder CalledProcessError. Die Shell findet eine neue Erweiterung erst nach dem nächsten Anmelden."""
    _copy()
    fonts = _data() / "fonts/desktopmanager"
    fonts.mkdir(parents=True, exist_ok=True)
    for name in FONTS:
        shutil.copy(PACKAGE / "assets/fonts" / name, fonts / name)
    _enable(True)


def refresh() -> None:
    """Nach einem Update der App zieht die eingerichtete Erweiterung nach."""
    if installed() and not target().is_symlink() and not _same(SOURCE, target()):
        try:
            _copy()
        except (OSError, subprocess.CalledProcessError) as error:
            log.warning("GNOME-Erweiterung nicht aktualisiert: %s", error)


def remove() -> None:
    _enable(False)
    shutil.rmtree(target(), ignore_errors=True)
    shutil.rmtree(_data() / "fonts/desktopmanager", ignore_errors=True)
    shutil.rmtree(Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "desktopmanager-gnome", ignore_errors=True)
    folder = _gtk()
    (folder / STYLE).unlink(missing_ok=True)
    main = folder / "gtk.css"
    if main.is_file():
        text = main.read_text()
        kept = "".join(line for line in text.splitlines(keepends=True) if line.strip() != IMPORT)
        if kept != text:
            main.write_text(kept) if kept.strip() else main.unlink()
