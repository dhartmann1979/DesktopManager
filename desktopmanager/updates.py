"""Updates für die App und die Firmware der Geräte, wie die Oberfläche sie sieht."""

from __future__ import annotations

import json
import logging
import re
import threading
from collections.abc import Callable

from . import APP_NAME, __version__
from .core import brands, depot, firmware, update
from .qt import Property, QtCore, Signal, Slot

log = logging.getLogger(__name__)

FIRST_CHECK, RETRY, DAILY = 20_000, 3600 * 1000, 24 * 3600 * 1000  # Millisekunden
VIDS = {brand.key: brand.vids[0] for brand in brands.BRANDS.values() if brand.vids} | {"wacom": 0x056A}


def readable(notes: str) -> str:
    """Die Neuigkeiten ohne Bilder und HTML: die App soll dafür nichts nachladen"""
    return re.sub(r"!\[[^\]]*\]\([^)]*\)|<[^>]*>", "", notes).strip()[:4000]


class Updates(QtCore.QObject):
    changed = Signal()
    toast = Signal(str, bool)
    restartRequested = Signal()
    _finished = Signal(object)

    def __init__(self, backend, *, fwupd: firmware.Fwupd | None = None, app=update):
        super().__init__()
        self.backend, self.manager = backend, backend.manager
        self.fwupd, self.source = fwupd or firmware.Fwupd(), app
        self.release: update.Release | None = None
        self.ready = app.staged()
        self.state = ""  # "", checking, loading
        self.checked = False
        self._told: set[str] = set()  # von selbst meldet die App alles nur einmal
        self.known: list[dict] = []
        self.usable = False
        self.service = False  # Nur im geöffneten Service-Menü wird Firmware geschrieben
        self.searching = False
        self.flashing = ""
        self.result = {"text": "", "failed": False}
        self._finished.connect(lambda call: call())
        backend.devicesChanged.connect(self.changed)
        backend.appChanged.connect(self.changed)
        self._timer = QtCore.QTimer(self)
        self._timer.timeout.connect(self._daily)

    def start(self) -> None:
        self._timer.start(DAILY)
        QtCore.QTimer.singleShot(FIRST_CHECK, self._daily)

    def _daily(self) -> None:
        if self.backend.app["updates"] != "off":
            self._check(quiet=True)

    def _work(self, job: Callable, done: Callable) -> None:
        """Führt ``job`` im Hintergrund aus und gibt ``done(ergebnis, fehlertext)`` im Hauptthread weiter."""

        def run() -> None:
            try:
                result, problem = job(), ""
            except (update.UpdateError, firmware.FirmwareError) as error:
                result, problem = None, str(error)
            except Exception:
                log.exception("Update")
                result, problem = None, "Das hat nicht geklappt. Einzelheiten zeigt der Start mit --verbose."
            self._finished.emit(lambda: done(result, problem))

        threading.Thread(target=run, name="updates", daemon=True).start()

    # ---- App ----

    @Slot()
    def checkApp(self) -> None:
        self._check(quiet=False)

    def _check(self, quiet: bool) -> None:
        if self.state:
            return
        self.state = "checking"
        self.changed.emit()

        def done(release, problem: str) -> None:
            self.state = ""
            if not problem:
                self.release, self.checked = release, True
            if self._timer.isActive():
                self._timer.start(RETRY if problem else DAILY)
            if release and self.source.kind() == "installed" and self.ready != release.version and (
                    self.backend.app["updates"] == "auto"):
                self._load(release, quiet)
            elif problem and not quiet:
                self.toast.emit(problem, True)
            elif release and self.ready != release.version:
                self._tell(f"{APP_NAME} {release.version} ist da", False, quiet)
            self.changed.emit()

        self._work(self.source.latest, done)

    def _tell(self, text: str, failed: bool, quiet: bool) -> None:
        if not quiet or text not in self._told:
            self._told.add(text)
            self.toast.emit(text, failed)

    @Slot()
    def loadApp(self) -> None:
        if self.release and not self.state and self.source.kind() == "installed":
            self._load(self.release, quiet=False)

    def _load(self, release: update.Release, quiet: bool) -> None:
        self.state = "loading"
        self.changed.emit()

        def done(_result, problem: str) -> None:
            self.state = ""
            self.ready = self.source.staged()
            text = f"{APP_NAME} {release.version} ist bereit und startet beim nächsten Mal"
            self._tell(f"{APP_NAME} {release.version}: {problem}" if problem else text, bool(problem), quiet)
            self.changed.emit()

        self._work(lambda: self.source.fetch(release), done)

    @Slot()
    def restart(self) -> None:
        if not self.flashing:
            self.restartRequested.emit()

    # ---- Firmware ----

    @Slot()
    def openService(self) -> None:
        self.service = True
        self.changed.emit()

    @Slot()
    def closeService(self) -> None:
        self.service = False
        self.changed.emit()

    @Slot(bool)
    def checkFirmware(self, refresh: bool) -> None:
        if self.searching or self.flashing or not self.fwupd.available():
            return
        self.searching = True
        self.changed.emit()

        def job():
            if refresh:
                self.fwupd.refresh()
            return self.fwupd.devices(), self.fwupd.has_source()

        def done(result, problem: str) -> None:
            self.searching = False
            if result:
                self.known, self.usable = result
            if problem:
                self.toast.emit(problem, True)
            self.changed.emit()

        self._work(job, done)

    @Slot(str)
    def installFirmware(self, fwupd_id: str) -> None:
        if (device := self._known(fwupd_id)) and device["update"]:
            self._flash(device, lambda: self.fwupd.install(fwupd_id), device["update"])

    @Slot(str)
    def reinstallFirmware(self, fwupd_id: str) -> None:
        if device := self._known(fwupd_id):
            self._flash(device, lambda: self.fwupd.reinstall(fwupd_id), device["version"])

    def installFile(self, fwupd_id: str, path: str, version: str) -> None:
        """Eine Datei aus der Firmware-Sammlung"""
        if device := self._known(fwupd_id):
            self._flash(device, lambda: self.fwupd.install_file(fwupd_id, path), version)

    def _known(self, fwupd_id: str) -> dict | None:
        return next((k for k in self.known if k["id"] == fwupd_id and k["updatable"]), None)

    def _flash(self, device: dict, write: Callable, version: str) -> None:
        if self.flashing or self.searching or not self.service:
            return
        fwupd_id = device["id"]
        self.flashing = fwupd_id
        self.result = {"text": "", "failed": False}
        self.changed.emit()

        def job() -> None:
            self.manager.hold(VIDS[device["vendor"]])
            try:
                write()
            finally:
                self.manager.hold(0)

        def done(_result, problem: str) -> None:
            self.flashing = ""
            text = problem or f"{device['name']} hat jetzt Version {version}"
            self.result = {"text": text, "failed": bool(problem)}
            self.toast.emit(text, bool(problem))
            self.checkFirmware(False)

        self._work(job, done)

    @Property(str, notify=changed)
    def json(self) -> str:
        return json.dumps({
            "service": self.service,
            "app": {"version": __version__, "kind": self.source.kind(), "state": self.state, "ready": self.ready,
                    "checked": self.checked, "new": self.release.version if self.release else "",
                    "notes": readable(self.release.notes) if self.release else ""},
            "firmware": {
                "available": self.fwupd.available(), "searching": self.searching, "flashing": self.flashing, "result": self.result,
                "rows": firmware.rows([d for d in self.backend.devices if d["id"] not in ("razer-110e", "0603-1020")], self.manager.receivers(), self.known, usable=self.usable, advise=depot.advice),
            },
        })
