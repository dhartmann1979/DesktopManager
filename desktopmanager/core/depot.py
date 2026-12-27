"""Firmware-Sammlung: die Updater der Hersteller laden, prüfen und aufheben.

Die App bringt nur eine Liste mit Adressen und Prüfsummen mit (data/firmware.json). Die Dateien gehören den Herstellern und
kommen direkt von deren Servern. Behalten wird eine Datei nur, wenn ihre SHA-256-Summe stimmt. Kein Updater wird gestartet.

``way`` sagt, was die App mit einer Datei anfangen kann: ``razer`` und ``rk`` schreibt sie selbst (rescue.py, sinowealth.py), ``fwupd`` übergibt sie
dem Dienst fwupd, ``windows`` braucht das Programm des Herstellers unter Windows.
"""

from __future__ import annotations

import hashlib
import json
import logging
import mmap
import os
import re
import shutil
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache
from importlib import resources
from pathlib import Path
from urllib.parse import urlsplit

from .. import APP_NAME, __version__
from .firmware import FirmwareError, _guids

log = logging.getLogger(__name__)

HOSTS = ("dl.razerzone.com", "cdn.fwupd.org", "r2.fwupd.org", "download01.logi.com", "drive.rkgaming.com")  # cdn.fwupd.org leitet auf r2.fwupd.org weiter
LARGEST = 128 * 1024 * 1024
CHUNK = 256 * 1024
# Neuere Fassungen, die Razer nur auf der Supportseite anbietet, ohne feste Adresse. Laden muss sie der Nutzer selbst.
BY_HAND = dict.fromkeys(("00aa", "00ab", "00cc", "00cd", "00d6", "00d7"), "3.00.01")


class Stopped(Exception):
    """Der Nutzer hat das Laden abgebrochen."""


@dataclass(frozen=True)
class Entry:
    vendor: str
    name: str
    kind: str
    version: str
    file: str
    url: str
    page: str
    sha256: str
    size: int  # Bytes, 0: unbekannt
    way: str  # razer, rk, fwupd, windows
    pids: tuple[str, ...] = ()
    guids: tuple[str, ...] = ()
    marks: tuple[str, ...] = ()  # so nennt sich die Firmware von Logitech, zum Beispiel MPM14
    parts: dict[str, str] = field(default_factory=dict, hash=False)  # Maus und Empfänger in einer Datei haben oft verschiedene Versionen

    @property
    def id(self) -> str:
        return self.sha256[:16]


@lru_cache(maxsize=1)
def catalog() -> tuple[Entry, ...]:
    rows = json.loads(resources.files("desktopmanager.data").joinpath("firmware.json").read_text())
    return tuple(Entry(**{key: tuple(value) if isinstance(value, list) else value for key, value in row.items()}) for row in rows)


# ---- Welche Datei passt zu welchem Gerät? ----


def number(text: str) -> tuple[int, ...]:
    """Die Zahlen am Anfang einer Version, zum Beispiel aus ``2.01.01`` oder ``1.14.00_r2``"""
    found = re.match(r"(?:v|V|RQR)?(\d+(?:\.\d+)*)", text.strip())
    return tuple(int(part) for part in found[1].split(".")) if found else ()


def _mark(firmware: str) -> tuple[str, tuple[int, ...]]:
    """``U1 27.01`` wird zu U127 und (1,), ``MPM 14.02.B0007`` zu MPM14 und (2, 7)"""
    found = re.fullmatch(r"([A-Z]+)(\d*) ?(\d\d)\.(\d\d)(?:\.B([0-9A-F]{4}))?", firmware.strip().upper())
    if not found:
        return "", ()
    build = found[5]
    return found[1] + (found[2] + found[3] if found[2] else found[3]), (int(found[4]), *((int(build),) if build and build.isdecimal() else ()))


def version(entry: Entry, pid: str) -> str:
    """Welche Fassung die Datei für dieses Modell enthält"""
    return entry.parts.get(pid, entry.version)


def compare(entry: Entry, firmware: str, pid: str = "") -> str:
    """Ist die Datei ``newer``, ``same`` oder ``older`` als das, was im Gerät läuft? Leer, wenn sich das nicht sagen lässt"""
    theirs, ours = number(version(entry, pid)), number(firmware)
    if entry.marks:
        mark, ours = _mark(firmware)
        # Die erste Zahl der Datei gehört zur Marke, eine Maus und ihr Empfänger haben verschiedene
        theirs = theirs[1:] if mark in entry.marks and theirs and mark.lstrip("ABCDEFGHIJKLMNOPQRSTUVWXYZ").lstrip("0") == str(theirs[0]) else ()
    length = min(len(theirs), len(ours))  # manche Geräte nennen nur die ersten Stellen
    if not length or (length < 2 and not entry.marks and entry.way != "rk"):
        return ""
    theirs, ours = theirs[:length], ours[:length]
    return "newer" if theirs > ours else "same" if theirs == ours else "older"


def fits(entry: Entry, vendor: str, pid: str, firmware: str = "") -> bool:
    if entry.vendor != vendor:
        return False
    if entry.version.startswith("RQR"):  # Unifying-Empfänger gibt es in zwei Bauarten, die ihre Firmware selbst nennt
        return pid in entry.pids and entry.version[3:5] == firmware[:2]
    if pid and (pid in entry.pids or (entry.guids and _guids(vendor, pid) & set(entry.guids))):
        return True
    return bool(entry.marks and firmware and _mark(firmware)[0] in entry.marks)


def offers(vendor: str, pid: str, firmware: str = "") -> list[Entry]:
    """Alle Dateien für ein Gerät, die neueste zuerst"""
    return sorted((e for e in catalog() if fits(e, vendor, pid, firmware)), key=lambda e: number(e.version), reverse=True)


def advice(vendor: str, pid: str, firmware: str) -> dict | None:
    """Was die Sammlung zu einem Gerät weiß, für das es unter Linux keinen Update-Dienst gibt"""
    best = next(iter(offers(vendor, pid, firmware)), None)
    if best is None or best.way == "fwupd":
        return None
    standing, file = compare(best, firmware, pid), version(best, pid)
    found = {"entry": best.id, "file": file, "standing": standing}
    if vendor == "razer" and (latest := BY_HAND.get(pid)) and firmware:
        if number(firmware) >= number(latest):
            return found | {"state": "current", "text": f"Aktuell. Eine neuere Fassung als {latest} ist nicht bekannt."}
        return found | {"state": "offer", "text": f"Es gibt Version {latest}. Razer bietet sie nur auf der Supportseite an: dort laden und unter „Firmware schreiben“ auswählen."}
    way = "DesktopManager kann sie einspielen, siehe Firmware-Sammlung." if best.way in ("razer", "rk") else "Die Datei liegt in der Firmware-Sammlung, zum Einspielen braucht sie Windows."
    if standing == "newer":
        return found | {"state": "offer", "text": f"Der Hersteller bietet Version {file} an. {way}"}
    if standing == "same":
        return found | {"state": "current", "text": f"Aktuell. Im Gerät läuft dieselbe Fassung wie in der neuesten bekannten Datei ({file})."}
    if standing == "older":
        return found | {"state": "current", "text": f"Im Gerät läuft eine neuere Fassung als in der neuesten bekannten Datei ({file})."}
    return found | {"state": "offer" if file else "elsewhere",
                    "text": f"Für dieses Modell gibt es {'Version ' + file if file else 'eine Datei'} vom Hersteller. Ob sie neuer ist, lässt sich nicht vergleichen."}


# ---- Dateien ----


class Depot:
    def __init__(self, folder: Path):
        self.folder = folder
        self.stop = threading.Event()

    def path(self, entry: Entry) -> Path:
        name = re.sub(r"[^\w.%+ -]", "_", entry.file) or entry.id
        return self.folder / entry.vendor / f"{entry.id[:8]}-{name}"

    def has(self, entry: Entry) -> bool:
        return self.path(entry).is_file()

    def used(self) -> int:
        return sum(self.path(e).stat().st_size for e in catalog() if self.has(e))

    def fetch(self, entry: Entry, say: Callable[[int, int], None] = lambda done, total: None) -> Path:
        """Lädt eine Datei. An ihren Platz kommt sie erst, wenn die Prüfsumme stimmt."""
        import urllib.request
        from http.client import HTTPException
        from urllib.error import HTTPError

        target = self.path(entry)
        if target.is_file() and _digest(target) == entry.sha256:
            return target
        _official(entry.url)
        part = target.with_name(target.name + ".teil")
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            if shutil.disk_usage(target.parent).free < (entry.size or 20_000_000) * 2:
                raise FirmwareError("Auf der Festplatte ist zu wenig Platz.")
            request = urllib.request.Request(entry.url, headers={"User-Agent": f"{APP_NAME}/{__version__}"})
            with urllib.request.urlopen(request, timeout=30) as reply, open(part, "wb") as file:
                _official(reply.geturl())
                total, done, digest = int(reply.headers.get("Content-Length") or entry.size), 0, hashlib.sha256()
                while chunk := reply.read(CHUNK):
                    if self.stop.is_set():
                        raise Stopped
                    done += len(chunk)
                    if done > LARGEST:
                        raise FirmwareError(f"{entry.name}: Die Datei ist unerwartet groß und wurde verworfen.")
                    digest.update(chunk)
                    file.write(chunk)
                    say(done, total)
            if digest.hexdigest() != entry.sha256:
                raise FirmwareError(f"{entry.name}: Die Datei beim Hersteller ist nicht mehr die geprüfte und wurde verworfen.")
            os.replace(part, target)
        except HTTPError as error:
            raise FirmwareError(f"{entry.name}: Der Hersteller bietet die Datei nicht mehr an (Fehler {error.code}).") from error
        except HTTPException as error:
            raise FirmwareError(f"{entry.name}: Die Übertragung ist abgerissen.") from error
        except OSError as error:
            raise FirmwareError(f"{entry.name}: Laden hat nicht geklappt. Prüfe die Internetverbindung und den freien Speicherplatz.") from error
        finally:
            part.unlink(missing_ok=True)
        return target

    def remove(self, entry: Entry) -> None:
        self.path(entry).unlink(missing_ok=True)


def _official(url: str) -> None:
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in HOSTS:
        raise FirmwareError("Diese Adresse gehört nicht zum Hersteller. Es wurde nichts geladen.")


def _digest(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        while chunk := file.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


# ---- Was steht in einer Datei? ----


def marks(path: Path) -> list[str]:
    """Namen der Firmware in einem Updater von Logitech. Dort beginnt jeder Block mit Nummer, 1 und zum Beispiel ``MPM14_D0``"""
    with open(path, "rb") as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as data:
        return sorted({found[1].decode() for found in re.finditer(rb"[\0-\x0f]\x01([A-Z]{1,3}\d{2,3})_D\d\0{5}", data)})


def contents(entry: Entry, path: Path) -> str:
    """Kurze Beschreibung des Inhalts, gelesen aus der Datei selbst"""
    from . import rescue, sinowealth

    if entry.way == "rk":
        try:
            return " · ".join(f"Firmware {image.version} für 258A:{image.pid:04X}" for image in sinowealth.load(path).images)
        except rescue.RescueError as error:
            return str(error)
    if entry.vendor == "razer":
        try:
            return "Firmware " + " · ".join(f"{version} für {_model(pid)}" for pid, version in rescue.parts(path).items())
        except rescue.RescueError as error:
            return str(error)
    if entry.way == "windows" and (found := marks(path)):
        return "Firmware " + ", ".join(found)
    return ""


def _model(pid: str) -> str:
    from . import razer

    model = razer.catalog().get(int(pid, 16))
    return f"{'Empfänger' if model and model.link == 'radio' else 'Gerät'} {pid}"


def writable(path: Path) -> bool:
    """Kann die App diese Datei selbst schreiben?"""
    from . import rescue, sinowealth

    try:
        return bool(sinowealth.load(path).images if sinowealth.known(path.read_bytes()) else rescue.images(path))
    except rescue.RescueError:
        return False
