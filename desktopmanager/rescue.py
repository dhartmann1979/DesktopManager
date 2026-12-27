"""Firmware in Razer-Geräte und die RK-M75 schreiben und hängende Geräte retten, wie die Oberfläche es sieht."""

from __future__ import annotations

import json
import logging
import threading
from pathlib import Path

from .core import razer, rescue, sinowealth
from .core.config import _dir
from .core.hid import VID_RAZER, WINDOWS, HidError, NoAccess
from .qt import Property, QtCore, QtWidgets, Signal, Slot

log = logging.getLogger(__name__)


class Rescue(QtCore.QObject):
    """Benutzt die Sperre von ``Updates``: Solange geschrieben wird, startet kein anderes Update und die App endet nicht."""

    changed = Signal()
    _said = Signal(str, int)

    def __init__(self, updates, folder: Path | None = None):
        super().__init__()
        self.updates, self.manager = updates, updates.manager
        self.folder = folder or _dir("XDG_STATE_HOME", ".local/state") / "rettung"
        self.package: rescue.Package | None = None
        self.models: dict[str, int | str] = {}  # Bootloader und das Modell, das er nennt, oder ein Fehlertext
        self.asking: set[str] = set()
        self.step, self.percent = "", 0
        self.others = None  # Suche ohne das Gerät aus ``demo``
        self.frozen: list[dict] = []  # beim Schreiben sind die Geräte für die App unsichtbar
        self.result = {"text": "", "failed": False}
        self.idle = threading.Event()
        self.idle.set()
        self._said.connect(self._progress)
        updates.backend.devicesChanged.connect(self._look)
        updates.changed.connect(self.changed)
        updates.backend.appChanged.connect(self.changed)  # der Gerätezugriff kann neu eingerichtet sein

    # ---- Geräte ----

    def _look(self) -> None:
        """Fragt jeden neuen Bootloader einmal nach seinem Modell. Das ändert nichts am Gerät."""
        if self.updates.flashing:
            return
        sinowealth.settle(self.folder, self.manager.nodes)
        waiting = {node.key: node for node in self.manager.nodes if rescue.stuck(node)}
        self.models = {key: model for key, model in self.models.items() if key in waiting}
        for key, node in waiting.items():
            if key not in self.models and key not in self.asking:
                self.asking.add(key)
                self.updates._work(lambda node=node: self._identify(node), lambda found, problem, key=key: self._identified(key, found, problem))
        self.changed.emit()

    @staticmethod
    def _identify(node) -> int:
        try:
            return rescue.identify(node)
        except NoAccess:
            raise rescue.RescueError("Kein Zugriff. DesktopManager richtet ihn unter „Einstellungen“ bei „Gerätezugriff“ ein") from None
        except HidError as error:
            raise rescue.RescueError(f"Das Gerät antwortet nicht: {error.strerror}") from error

    def _identified(self, key: str, found: int | None, problem: str) -> None:
        self.asking.discard(key)
        self.models[key] = problem or found
        self.changed.emit()

    def _targets(self) -> list[dict]:
        if self.updates.flashing == "rescue":
            return self.frozen
        found = []
        versions = {r["usb"]: r["firmware"] for r in self.manager.receivers()}
        versions |= {d["usb"]: d["firmware"] for d in self.updates.backend.devices if d["link"] == "cable"}
        for node in self.manager.nodes:
            caught = rescue.stuck(node)
            if not caught and not rescue.running(node, self.package):
                continue
            pid = self.models.get(node.key) if caught else node.pid
            row = {"key": node.key, "stuck": caught, "problem": "", "name": "Razer-Gerät", "kind": "other", "version": "", "image": ""}
            if isinstance(pid, str):
                row["problem"] = pid
            elif pid is not None:
                model = razer.catalog().get(pid)
                image = self.package.image(pid) if self.package else None
                dongle = pid == rescue.BLANK_DONGLE or bool(model and model.link == "radio")
                name = f"Razer {model.name}" if model else image.name if image else f"Razer-Modell {pid:04x}"
                row |= {"name": f"Empfänger von {name}" if dongle and model else "Razer-Empfänger" if dongle else name,
                        "kind": "dongle" if dongle else image.kind if image else model.kind if model else "mouse",
                        "version": "" if caught else versions.get(f"{node.vid:04x}:{node.pid:04x}", ""), "image": image.version if image else ""}
                if self.package and not image:
                    row["problem"] = "In der gewählten Datei steht keine Firmware für dieses Gerät."
            found.append(row)
        return sorted([*found, *self._keyboards(versions)], key=lambda row: not row["stuck"])

    def _keyboards(self, versions: dict[str, str]) -> list[dict]:
        found, begun = [], sinowealth.begun(self.folder)
        ours = self.package if self.package and self.package.images[0].pid in sinowealth.PIDS else None
        for node in self.manager.nodes:
            if caught := sinowealth.stuck(node):
                name = sinowealth.PIDS.get(begun, "Tastatur")
                problem = "" if sinowealth.allowed(node) else "Zuerst fehlt der Zugriff auf die Tastatur."
                version = ""
            elif sinowealth.running(node, ours) or self._spare(node, versions):
                name, version = sinowealth.PIDS[node.pid], versions.get(f"{node.vid:04x}:{node.pid:04x}", "")
                problem = "" if sinowealth.reachable() else "Der Gerätezugriff muss einmal neu eingerichtet werden, sonst käme die App nach dem Umschalten nicht an die Tastatur."
            else:
                continue
            found.append({"key": node.key, "stuck": caught, "problem": problem, "name": name, "kind": "keyboard", "version": version,
                          "image": ours.images[0].version if ours and not problem and (begun or not caught) else "", "rule": bool(problem),
                          "restart": caught and not begun and not problem, "backup": "" if problem else (self._spare(node, versions) or ("",))[0]})
        return found

    def _spare(self, node, versions: dict[str, str]):
        if node.vid != sinowealth.VID or node.pid not in sinowealth.PIDS or node.bluetooth or not node.has(feature=sinowealth.COMMAND):
            return None
        return sinowealth.spare(self.folder, node.pid, versions.get(f"{node.vid:04x}:{node.pid:04x}", ""))

    @Slot(str)
    def pick_backup(self, version: str) -> None:
        """Die eigene Sicherung wählen, ohne sie im Ordner zu suchen"""
        paths = sorted(self.folder.glob(f"*-{version}-*.bin"), key=lambda path: path.name.split("-", 2)[2])
        if version and paths and not self.updates.flashing:
            self.load(str(paths[-1]))

    # ---- Aufträge ----

    @Slot(bool)
    def demo(self, on: bool) -> None:
        """Für Bilder und Tests: ein nachgebauter Empfänger im Bootloader und eine erfundene Datei dazu"""
        from .core.demo import RazerUsb, rescue_package

        others = self.others = self.others or self.manager.scan_nodes
        stick = RazerUsb()
        self.package = rescue_package() if on else None
        self.manager.scan_nodes = (lambda: [*others(), *stick.nodes()]) if on else others
        self.manager.rescan()

    @Slot()
    def choose(self) -> None:
        if not self.updates.flashing and (path := self._dialog()):
            self.load(path)

    @staticmethod
    def _dialog() -> str:
        return QtWidgets.QFileDialog.getOpenFileName(None, "Updater oder Sicherung", "", "Updater oder Sicherung (*.exe *.bin *.upf)")[0]

    def load(self, path: str, after=None) -> None:
        """``after`` wird aufgerufen, sobald Datei und passende Geräte in der Oberfläche stehen."""
        def done(package, problem: str) -> None:
            self.package = package
            self.result = {"text": problem, "failed": bool(problem)}
            self.changed.emit()
            if after:
                after()

        self.updates._work(lambda: self._load(Path(path)), done)

    def next_step(self) -> str:
        """Was nach dem Wählen einer Datei zu tun ist. Bis dahin ist noch nichts geschrieben."""
        if not self.package:
            return self.result["text"]
        targets = [t for t in self._targets() if t["image"] or t.get("rule")]
        if not targets:
            return "Die Datei liegt bereit. Es fehlt noch das passende Gerät, steck es per USB-Kabel an."
        if any(t["image"] for t in targets):
            return "Die Datei liegt bereit. Geschrieben ist noch nichts, das startest du bei „Firmware schreiben“."
        return "Die Datei liegt bereit. Klicke bei „Firmware schreiben“ zuerst auf „Zugriff einrichten“."

    @staticmethod
    def _load(path: Path) -> rescue.Package:
        try:
            keyboard = sinowealth.known(path.read_bytes()) if path.stat().st_size < rescue.LARGEST else False
        except OSError as error:
            raise rescue.RescueError(f"Die Datei lässt sich nicht lesen: {error.strerror}") from error
        return (sinowealth if keyboard else rescue).load(path)

    @Slot(str)
    def restart(self, key: str) -> None:
        """Eine Tastatur, die nur im Bootloader hängt, wieder normal starten. Löscht und schreibt nichts."""
        target = next((t for t in self._targets() if t["key"] == key and t.get("restart")), None)
        if target and not self.updates.flashing:
            self._run(target, sinowealth.VID, lambda: sinowealth.restart(key, self.manager.scan_nodes, self.folder, self._said.emit),
                      "Firmware {} ist unversehrt und gesichert, geändert wurde nichts.", "Neu gestartet, ohne etwas zu löschen oder zu schreiben.")

    @Slot(str)
    def write(self, key: str) -> None:
        target = next((t for t in self._targets() if t["key"] == key and t["image"]), None)
        if not target or self.updates.flashing or self.updates.searching:
            return
        if not target["stuck"] and not self.updates.service:  # ein hängendes Gerät lässt sich immer retten
            return
        if WINDOWS:  # dort nie an einem echten Gerät erprobt
            self.updates.toast.emit("Firmware schreibt DesktopManager nur unter Linux. Nimm unter Windows das Programm des Herstellers.", True)
            return
        package = self.package
        keyboard = target["kind"] == "keyboard" and package.images[0].pid in sinowealth.PIDS
        maker, write = (sinowealth.VID, sinowealth.write) if keyboard else (VID_RAZER, rescue.rescue)
        self._run(target, maker, lambda: write(key, package, self.manager.scan_nodes, self.folder, self._said.emit),
                  "Firmware {} ist geschrieben und verglichen.")

    def _run(self, target: dict, maker: int, work, outcome: str, plain: str = "") -> None:
        self.frozen = [target]
        self.updates.flashing = "rescue"
        self.result, self.step, self.percent = {"text": "", "failed": False}, "Vorbereiten", 0
        self.idle.clear()
        self.updates.changed.emit()

        def job():
            try:
                self.manager.hold(maker)
                return work()
            except HidError as error:
                raise rescue.RescueError(f"Die Verbindung ist abgerissen: {error.strerror}. Steck das Gerät neu an und versuche es noch einmal") from error
            finally:
                self.manager.hold(0)
                self.idle.set()

        def done(result, problem: str) -> None:
            self.updates.flashing, self.step = "", ""
            self.models = {}
            text = problem
            if result:
                image, back = result
                text = f"{target['name']}: {outcome.format(image.version) if image else plain}"
                text += " Das Gerät hat sich wieder gemeldet." if back else " Zieh das Gerät einmal ab und steck es wieder an."
            self.result = {"text": text, "failed": bool(problem)}
            self.updates.toast.emit(text, bool(problem))
            self.updates.changed.emit()
            self._look()

        self.updates._work(job, done)

    def _progress(self, step: str, percent: int) -> None:
        if (step, percent) != (self.step, self.percent):
            self.step, self.percent = step, percent
            self.changed.emit()

    def finish(self) -> None:
        """Wartet beim Beenden der App, bis nichts mehr geschrieben wird."""
        self.idle.wait(180)

    @Property(str, notify=changed)
    def json(self) -> str:
        targets = self._targets()
        package = self.package
        owned = any(d["vendor"] == "razer" or d["usb"] == "258a:01ac" for d in self.updates.backend.devices)
        return json.dumps({
            "show": bool(targets or package or owned), "folder": str(self.folder), "waiting": any(t["stuck"] for t in targets),
            "file": package and {"name": package.name, "checked": package.checked,
                                 "parts": [{"kind": i.kind, "version": i.version} for i in package.images]},
            "targets": targets, "busy": self.updates.flashing == "rescue", "blocked": bool(self.updates.flashing or self.updates.searching),
            "step": self.step, "percent": self.percent, "result": self.result,
        })
