"""Richtet Widget, Eintrag in den Systemeinstellungen und Tafkardarso-Design für KDE Plasma ein und entfernt sie wieder."""

from __future__ import annotations

import filecmp
import logging
import os
import shutil
from pathlib import Path

log = logging.getLogger(__name__)

SOURCE = Path(__file__).resolve().parent / "plasma"
WIDGET = "plasma/plasmoids/de.tafkardarso.desktopmanager"
ENTRY = "plasma/systemsettings/externalmodules/desktopmanager.desktop"
# Alles hier gehört ganz der App. Ordner darüber teilt sie sich mit anderen
PARTS = (WIDGET, ENTRY, "color-schemes/Tafkardarso.colors", "aurorae/themes/Tafkardarso", "plasma/desktoptheme/Tafkardarso",
         "plasma/look-and-feel/de.tafkardarso.desktop")
HINT = ("Widget mit Akkuständen, DPI und Licht im Systemabschnitt der Kontrollleiste, ein Eintrag in den Systemeinstellungen und das "
        "globale Design „Tafkardarso“ zum Auswählen.")
LOOK = "Globales Design mit Farben, Fenster-Dekoration und Plasma-Stil", ["systemsettings", "kcm_lookandfeel"]
DONE = "Eingerichtet. Melde dich einmal ab und wieder an. Das Design wählst du in den Systemeinstellungen unter „Globales Design“."


def _data() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")


def available() -> bool:
    return "KDE" in os.environ.get("XDG_CURRENT_DESKTOP", "").upper() and bool(shutil.which("plasmashell"))


def installed() -> bool:
    return (_data() / WIDGET / "metadata.json").exists()


def _text(source: Path) -> bytes:
    """Der Starter liegt oft in ~/.local/bin, und das kennen die Systemeinstellungen nicht als Suchpfad."""
    data = source.read_bytes()
    launcher = Path.home() / ".local/bin/desktopmanager"
    if source.suffix == ".desktop" and source.parent.name == "externalmodules" and launcher.exists():
        data = data.replace(b"Exec=desktopmanager", f'Exec="{launcher}"'.encode())
    return data


def _copy(part: str) -> None:
    source, place = SOURCE / part, _data() / part
    place.parent.mkdir(parents=True, exist_ok=True)
    fresh = place.with_name(f".{place.name}.neu")
    if source.is_file():
        fresh.write_bytes(_text(source))
        fresh.replace(place)
        return
    shutil.rmtree(fresh, ignore_errors=True)
    shutil.copytree(source, fresh)
    shutil.rmtree(place, ignore_errors=True)
    fresh.rename(place)


def install() -> None:
    for part in PARTS:
        _copy(part)


def _same(part: str) -> bool:
    source, place = SOURCE / part, _data() / part
    if source.is_file():
        return place.is_file() and place.read_bytes() == _text(source)
    return all((place / f.relative_to(source)).is_file() and filecmp.cmp(f, place / f.relative_to(source), shallow=False)
               for f in source.rglob("*") if f.is_file())


def refresh() -> None:
    """Nach einem Update der App zieht nach, was eingerichtet ist."""
    if not installed():
        return
    for part in PARTS:
        try:
            if not _same(part):
                _copy(part)
        except OSError as error:
            log.warning("Plasma: %s nicht aktualisiert: %s", part, error)


def remove() -> None:
    """Ist das Design noch gewählt, bleibt es liegen: Ohne seine Dateien stünden die Fenster ohne Titelleiste da."""
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    used = any("Tafkardarso" in file.read_text(errors="ignore") for folder in (config, config / "kdedefaults")
               for name in ("kwinrc", "plasmarc", "kdeglobals") if (file := folder / name).is_file())
    for part in PARTS[:2] if used else PARTS:
        place = _data() / part
        shutil.rmtree(place, ignore_errors=True) if place.is_dir() else place.unlink(missing_ok=True)
    if used:
        raise ValueError("Widget und Eintrag sind weg, aber das Design „Tafkardarso“ ist noch gewählt. Wähle ein anderes globales Design und entferne es dann noch einmal.")
