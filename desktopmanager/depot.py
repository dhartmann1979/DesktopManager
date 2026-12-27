"""Firmware-Sammlung, wie die Oberfläche sie sieht: laden, aufheben und einspielen."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from .core import depot as core
from .core.config import _dir
from .qt import Property, QtCore, QtGui, Signal, Slot

log = logging.getLogger(__name__)

LABELS = {"razer": "Razer", "logitech": "Logitech", "steelseries": "SteelSeries", "corsair": "CORSAIR", "wacom": "Wacom", "royalkludge": "Royal Kludge"}
OWN = ("razer", "rk")  # schreibt die App selbst


class Depot(QtCore.QObject):
    changed = Signal()
    progressed = Signal()
    chosen = Signal()  # eine Datei liegt jetzt bei „Firmware schreiben“ bereit
    _step = Signal(int, int)

    def __init__(self, updates, rescue, folder: Path | None = None):
        super().__init__()
        self.updates, self.rescue = updates, rescue
        self.store = core.Depot(folder or _dir("XDG_DATA_HOME", ".local/share") / "firmware")
        self.entries = {entry.id: entry for entry in core.catalog()}
        self.waiting: list[str] = []  # was noch zu laden ist, vorn das Laufende
        self.total, self.failed = 0, []
        self.done, self.size = 0, 0
        self.known: dict[str, tuple[str, bool]] = {}  # Inhalt geladener Dateien und ob die App sie schreiben kann
        self._step.connect(self._progress)
        updates.changed.connect(self.changed)

    def _progress(self, done: int, size: int) -> None:
        self.done, self.size = done, size
        self.progressed.emit()

    # ---- Laden ----

    @Slot(str)
    def load(self, entry_id: str) -> None:
        self._queue([entry_id])

    @Slot(str)
    def loadAll(self, ids: str) -> None:
        self._queue(json.loads(ids))

    def _queue(self, ids: list[str]) -> None:
        fresh = [i for i in ids if i in self.entries and i not in self.waiting and not self.store.has(self.entries[i])]
        if not fresh:
            return
        idle = not self.waiting
        self.waiting += fresh
        self.total = len(fresh) if idle else self.total + len(fresh)
        if idle:
            self.failed = []
            self.store.stop.clear()
            self._next()
        self.changed.emit()

    def _next(self) -> None:
        entry = self.entries[self.waiting[0]]
        self._progress(0, entry.size)

        def job():
            path = self.store.fetch(entry, self._step.emit)
            return self._read(entry, path)

        self.updates._work(job, lambda found, problem: self._loaded(entry, found, problem))

    @staticmethod
    def _read(entry: core.Entry, path: Path) -> tuple[str, bool]:
        return core.contents(entry, path), entry.way in OWN and core.writable(path)

    def _loaded(self, entry: core.Entry, found, problem: str) -> None:
        self.waiting.pop(0)
        if found:
            self.known[entry.id] = found
        elif not self.store.stop.is_set():
            self.failed.append(problem)
        if self.store.stop.is_set():
            self.waiting.clear()
        if self.waiting:
            self._next()
        else:
            text, count = "", self.total - len(self.failed)
            if self.store.stop.is_set():
                text = "Laden abgebrochen. Fertige Dateien bleiben in der Sammlung."
            elif self.failed:
                text = self.failed[0] if len(self.failed) == 1 else f"{len(self.failed)} von {self.total} Dateien ließen sich nicht laden. {self.failed[0]}"
            elif count == 1:
                text = f"{entry.name} {entry.version}: geladen und geprüft"
            else:
                text = f"{count} Dateien geladen und geprüft"
            self.updates.toast.emit(text, bool(self.failed))
        self.changed.emit()

    @Slot()
    def stop(self) -> None:
        self.store.stop.set()

    @Slot(str)
    def remove(self, entry_id: str) -> None:
        if (entry := self.entries.get(entry_id)) and entry_id not in self.waiting:
            self.store.remove(entry)
            self.known.pop(entry_id, None)
            self.changed.emit()

    @Slot()
    def openFolder(self) -> None:
        self.store.folder.mkdir(parents=True, exist_ok=True)
        QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(str(self.store.folder)))

    @Slot(str)
    def look(self, entry_id: str) -> None:
        """Liest eine früher geladene Datei, damit ihr Inhalt in der Liste steht."""
        entry = self.entries.get(entry_id)
        if not entry or entry_id in self.known or not self.store.has(entry):
            return
        self.known[entry_id] = "", False
        path = self.store.path(entry)

        def done(found, _problem: str) -> None:
            if found:
                self.known[entry_id] = found
                self.changed.emit()

        self.updates._work(lambda: self._read(entry, path), done)

    # ---- Einspielen ----

    @Slot(str)
    def use(self, entry_id: str) -> None:
        """Gibt eine Datei an den Teil der App weiter, der sie schreiben kann. Geschrieben wird erst nach einer Bestätigung dort."""
        entry = self.entries.get(entry_id)
        if not entry or not self.store.has(entry) or self.updates.flashing:
            return
        if entry.way in OWN:
            self.rescue.load(str(self.store.path(entry)), self._ready)
        elif entry.way == "fwupd" and (device := self._device(entry)):
            self.updates.installFile(device["id"], str(self.store.path(entry)), entry.version)

    def _ready(self) -> None:
        self.chosen.emit()
        self.updates.toast.emit(self.rescue.next_step(), self.rescue.package is None)

    def _device(self, entry: core.Entry) -> dict | None:
        """Das Gerät, für das fwupd diese Datei annimmt"""
        return next((k for k in self.updates.known if k["updatable"] and set(entry.guids) & set(k.get("guids", ()))), None)

    # ---- Anzeige ----

    def _mine(self) -> dict[str, tuple[str, str, str]]:
        """Dateien, die zu einem angeschlossenen Gerät passen: Name, Stand im Gerät und Produkt-ID"""
        devices = [(d["vendor"], d["usb"].rsplit(":", 1)[-1], d["firmware"], d["name"]) for d in self.updates.backend.devices if d["usb"]]
        devices += [(r["vendor"], r["usb"].rsplit(":", 1)[-1], r["firmware"], r["name"]) for r in self.updates.manager.receivers()]
        found = {}
        for vendor, pid, version, name in devices:
            for entry in core.offers(vendor, pid, version):
                found.setdefault(entry.id, (name, version, pid))
        for device in self.updates.known:
            for entry in self.entries.values():
                if set(entry.guids) & set(device.get("guids", ())):
                    found[entry.id] = device["name"], device["version"], ""
        return found

    @Property(str, notify=changed)
    def json(self) -> str:
        mine = self._mine()
        rows = []
        for entry in self.entries.values():
            name, version, pid = mine.get(entry.id, ("", "", ""))
            contents, ready = self.known.get(entry.id, ("", False))
            stored = self.store.has(entry)
            rows.append({
                "id": entry.id, "vendor": entry.vendor, "name": entry.name, "kind": entry.kind, "version": entry.version, "size": entry.size,
                "way": entry.way, "page": entry.page, "stored": stored, "waiting": entry.id in self.waiting, "device": name, "running": version,
                "standing": core.compare(entry, version, pid) if version else "", "contents": contents,
                "usable": stored and (ready if entry.way in OWN else entry.way == "fwupd" and self._device(entry) is not None),
            })
        rows.sort(key=lambda r: (not r["device"], r["vendor"], r["name"], [-n for n in core.number(r["version"])]))
        return json.dumps({"rows": rows, "used": self.store.used(), "stored": sum(r["stored"] for r in rows), "folder": str(self.store.folder),
                           "vendors": [{"key": key, "label": label} for key, label in LABELS.items()], "busy": bool(self.waiting),
                           "blocked": bool(self.updates.flashing or self.updates.searching)})

    @Property(str, notify=progressed)
    def progress(self) -> str:
        if not self.waiting:
            return json.dumps({"name": "", "at": 0, "of": 0, "part": 0})
        entry = self.entries[self.waiting[0]]
        return json.dumps({"name": f"{entry.name} {entry.version}".strip(), "at": self.total - len(self.waiting) + 1, "of": self.total,
                           "part": self.done / self.size if self.size else 0})
