"""Einbau in den Desktop: Erweiterung für GNOME, Widget für Plasma oder Design für Windows, je nachdem, was gerade läuft."""

from __future__ import annotations

import subprocess

from . import gnome, plasma, windows

DESKS = {"GNOME": gnome, "KDE Plasma": plasma, "Windows": windows}


def current():
    """Name und Modul des laufenden Desktops, oder ``None``"""
    return next(((name, module) for name, module in DESKS.items() if module.available()), None)


def state() -> dict | None:
    found = current()
    return {"name": found[0], "on": found[1].installed(), "hint": found[1].HINT, "look": found[1].LOOK[0]} if found else None


def embed(on: bool) -> str:
    """Wirft OSError, ValueError oder CalledProcessError. Gibt zurück, was der Mensch jetzt wissen muss."""
    found = current()
    if not found:
        raise OSError("Weder GNOME noch KDE Plasma noch Windows läuft")
    name, module = found
    module.install() if on else module.remove()
    return module.DONE if on else f"Aus {name} entfernt"


def look() -> None:
    """Öffnet die Seite des Desktops, auf der das Design zu wählen ist."""
    found = current()
    if found:
        subprocess.Popen(found[1].LOOK[1], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def refresh() -> None:
    """Nach einem Update der App zieht nach, was eingerichtet ist."""
    for module in DESKS.values():
        module.refresh()
