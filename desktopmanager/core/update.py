"""Neue Versionen der App von GitHub holen und einspielen.

Der Weg einer neuen Version:

1. ``latest`` fragt nach der neuesten Veröffentlichung. Übertragen wird nur diese Anfrage, keine Gerätedaten.
2. ``fetch`` lädt das Archiv, vergleicht die SHA-256-Summe mit der von GitHub genannten und startet die neue
   Version zur Probe. Erst danach gilt sie als bereit.
3. ``activate`` spielt sie beim nächsten Start ein. Bis dahin läuft die alte Version unverändert weiter.
4. ``revert`` holt die vorige Version zurück, wenn die neue zweimal gleich nach dem Start endet.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .. import APP_ID, APP_NAME, REPOSITORY, __version__

log = logging.getLogger(__name__)

WINDOWS = sys.platform == "win32"
PACKAGE = Path(__file__).resolve().parents[1]
LATEST = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
DOWNLOADS = f"https://github.com/{REPOSITORY}/releases/download/"
MAX_SIZE = 200_000_000 if WINDOWS else 60_000_000  # unter Windows liegen Python und Qt bei
PROBE_SECONDS = 6  # so lange muss eine neue Version zur Probe laufen
PROVEN_SECONDS = 30  # danach gilt sie auch mit den echten Geräten als brauchbar


class UpdateError(Exception):
    """Fehler mit einem Text, der so angezeigt werden kann."""


@dataclass(frozen=True)
class Release:
    version: str
    notes: str
    url: str
    sha256: str


def _home() -> Path:
    base = os.environ.get("LOCALAPPDATA" if WINDOWS else "XDG_DATA_HOME")
    return (Path(base) if base else Path.home() / ".local/share") / APP_ID


def _staged() -> Path:
    return _home() / "update"


def kind() -> str:
    """``installed``: mit install.sh eingerichtet, ``source``: Quellordner, ``system``: Paket der Distribution"""
    if getattr(sys, "frozen", False):  # das fertige Programm für Windows
        return "installed"
    if PACKAGE.parent == _home().resolve():
        return "installed"
    return "source" if (PACKAGE.parent / "install.sh").exists() else "system"


def number(version: str) -> tuple[int, ...]:
    if not re.fullmatch(r"\d+(\.\d+){1,3}", version):
        raise UpdateError(f"Unbekannte Versionsnummer: {version[:40]}")
    parts = tuple(int(part) for part in version.split("."))
    return parts + (0,) * (4 - len(parts))


def _get(url: str, limit: int) -> bytes:
    import urllib.request  # erst hier: Das zieht den ganzen Netzteil nach, den der Start nicht braucht

    request = urllib.request.Request(url, headers={"User-Agent": APP_NAME})
    with urllib.request.urlopen(request, timeout=20) as reply:
        data = reply.read(limit + 1)
    if len(data) > limit:
        raise UpdateError("Die neue Version ist unerwartet groß und wurde nicht geladen.")
    return data


def latest() -> Release | None:
    """Die neueste Veröffentlichung, falls sie neuer als diese Version ist"""
    from http.client import HTTPException
    from urllib.error import HTTPError

    try:
        answer = json.loads(_get(LATEST, 2_000_000))
        version = answer["tag_name"].removeprefix("v")
        if number(version) <= number(__version__):
            return None
        if version == _read("gesperrt"):
            raise UpdateError(f"Version {version} ist da, lief auf diesem Rechner aber nicht. Die App wartet auf die nächste.")
        name = f"{APP_NAME}-{version}-Setup.exe" if WINDOWS else f"{APP_ID}-{version}.tar.gz"
        asset = next((a for a in answer["assets"] if a["name"] == name), None)
        digest = (asset or {}).get("digest") or ""
        if not asset or not asset["browser_download_url"].lower().startswith(DOWNLOADS.lower()) or not digest.startswith("sha256:"):
            raise UpdateError(f"Version {version} ist da, lässt sich aber nicht geprüft laden.")
        return Release(version, answer.get("body") or "", asset["browser_download_url"], digest.removeprefix("sha256:"))
    except HTTPError as error:
        if error.code == 404:  # noch nichts veröffentlicht
            return None
        raise UpdateError(f"GitHub antwortet mit Fehler {error.code}.") from error
    except (OSError, HTTPException) as error:
        raise UpdateError("GitHub ist gerade nicht erreichbar.") from error
    except (KeyError, TypeError, AttributeError, ValueError) as error:
        raise UpdateError("GitHub hat unerwartet geantwortet.") from error


def _read(name: str) -> str:
    try:
        return (_home() / name).read_text().strip()
    except (OSError, ValueError):
        return ""


def staged() -> str:
    """Version, die beim nächsten Start eingespielt wird"""
    try:
        version = _read("update/bereit")
        return version if number(version) > number(__version__) else ""
    except UpdateError:
        return ""


def fetch(release: Release) -> None:
    """Lädt und prüft eine Version und legt sie zum Einspielen bereit."""
    from http.client import HTTPException

    folder = _staged()
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True, mode=0o700)
    try:
        data = _get(release.url, MAX_SIZE)
        if hashlib.sha256(data).hexdigest() != release.sha256:
            raise UpdateError("Die geladene Datei ist beschädigt. Sie wurde verworfen.")
        if WINDOWS:
            (folder / "setup.exe").write_bytes(data)
            (folder / "bereit").write_text(release.version)
            return
        archive = folder / "archiv.tar.gz"
        archive.write_bytes(data)
        with tarfile.open(archive) as bundle:
            if not hasattr(tarfile, "data_filter"):
                raise UpdateError("Dafür ist Python 3.10.12, 3.11.4 oder neuer nötig.")
            bundle.extractall(folder, filter="data")
        archive.unlink()
        _probe(folder / f"{APP_ID}-{release.version}", release.version)
        (folder / "bereit").write_text(release.version)
    except (OSError, HTTPException, tarfile.TarError) as error:
        shutil.rmtree(folder, ignore_errors=True)
        raise UpdateError("Die neue Version ließ sich nicht laden.") from error
    except UpdateError:
        shutil.rmtree(folder, ignore_errors=True)
        raise


def _probe(source: Path, version: str) -> None:
    """Startet die neue Version kurz, damit eine kaputte nie eingespielt wird."""
    try:
        code = f"import {APP_ID}.app, {APP_ID}.backend, {APP_ID}.tray; print({APP_ID}.__version__)"
        run = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=30, cwd=source, check=False,
                             env={**os.environ, "PYTHONPATH": str(source)})
    except subprocess.TimeoutExpired as error:
        raise UpdateError("Die neue Version startet nicht. Sie wurde verworfen.") from error
    if run.returncode or run.stdout.strip() != version or not (source / "install.sh").is_file():
        log.error("Probe: %s", run.stderr.strip())
        raise UpdateError("Die neue Version startet nicht. Sie wurde verworfen.")
    _probe_window(source)


def _probe_window(source: Path) -> None:
    """Startet die neue Version unsichtbar mit nachgebauten Geräten: Ob die Oberfläche lädt, zeigt erst ein echter Start."""
    with tempfile.TemporaryDirectory(prefix=f"{APP_ID}-probe-") as folder:
        own = dict.fromkeys(("HOME", "TMPDIR", "XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME", "XDG_RUNTIME_DIR"), folder)
        env = {**os.environ, **own, "PYTHONPATH": str(source), "DBUS_SESSION_BUS_ADDRESS": "disabled:",
               "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software"}
        try:
            run = subprocess.run([sys.executable, "-m", APP_ID, "--demo"], capture_output=True, text=True, cwd=source, env=env,
                                 timeout=PROBE_SECONDS, check=False)
        except subprocess.TimeoutExpired:
            return  # läuft
    log.error("Probe: Ende mit %s: %s", run.returncode, run.stderr.strip())
    raise UpdateError("Die neue Version startet nicht. Sie wurde verworfen.")


def activate() -> bool:
    """Spielt eine bereitliegende Version ein. Danach muss die App neu starten."""
    version = staged()
    if not version or kind() != "installed":
        return False
    if WINDOWS:
        _run_setup()
        return False
    folder, before = _staged(), _home() / "vorher"
    try:
        (folder / "bereit").unlink()  # nur ein Versuch, sonst hinge der Start in einer Schleife
        shutil.rmtree(before, ignore_errors=True)
        shutil.copytree(PACKAGE, before)
    except OSError as error:
        log.error("Version %s nicht eingespielt: %s", version, error)
        return False
    script = folder / f"{APP_ID}-{version}" / "install.sh"
    run = subprocess.run(["sh", str(script)], capture_output=True, text=True, check=False)
    if run.returncode:
        log.error("Version %s nicht eingespielt: %s", version, run.stderr.strip())
    else:
        (_home() / "frisch").write_text(f"{version} 0")
    shutil.rmtree(folder, ignore_errors=True)
    return run.returncode == 0


def _run_setup() -> None:
    """Das Setup tauscht die Dateien, sobald die App beendet ist, und startet sie wieder."""
    folder = _staged()
    try:
        (folder / "bereit").unlink()  # nur ein Versuch
        tray = ["/TRAY=1"] if "--tray" in sys.argv else []
        subprocess.Popen([str(folder / "setup.exe"), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/UPDATE=1", *tray], close_fds=True)
    except OSError as error:
        log.error("Setup nicht gestartet: %s", error)
        return
    sys.exit(0)


def revert() -> bool:
    """Zählt die Starts einer frisch eingespielten Version. Beim dritten ohne ``proven`` kommt die vorige zurück."""
    version, _, starts = _read("frisch").partition(" ")
    home, before = _home(), _home() / "vorher"
    if version != __version__ or not starts.isdigit() or kind() != "installed" or not before.is_dir():
        return False
    try:
        if int(starts) < 2:
            (home / "frisch").write_text(f"{version} {int(starts) + 1}")
            return False
        (home / "gesperrt").write_text(version)
        (home / "frisch").unlink()
        broken = home / "neu.defekt"
        shutil.rmtree(broken, ignore_errors=True)
        PACKAGE.rename(broken)
        before.rename(PACKAGE)
        shutil.rmtree(broken, ignore_errors=True)
    except OSError as error:
        log.error("Vorige Version nicht zurückgeholt: %s", error)
        return False
    log.error("Version %s endete zweimal gleich nach dem Start. Die vorige ist zurück.", version)
    return True


def proven() -> None:
    """Die laufende Version hat sich bewährt."""
    if _read("frisch").partition(" ")[0] == __version__:
        (_home() / "frisch").unlink(missing_ok=True)
        shutil.rmtree(_home() / "vorher", ignore_errors=True)
