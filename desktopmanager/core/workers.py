"""Ein Thread je hidraw-Knoten. Nur er spricht mit dem Gerät; Aufträge kommen über eine Warteschlange."""

from __future__ import annotations

import copy
import itertools
import logging
import math
import queue
import re
import threading
import time
from pathlib import Path

from . import art, controls, hidpp, onboard, rapoo, razer, studio
from .config import FIRST_PRESET, Journal
from .hid import HidError, HidNode, NoAccess
from .lighting import DEFAULTS as LIGHT_DEFAULTS
from .lighting import EFFECTS, ZONE_LOGO, Lighting
from .wake import Wake

log = logging.getLogger(__name__)


class PanelError(Exception):
    """Fehler eines Geräts mit einem Text, der so angezeigt werden kann."""


BATTERY_INTERVAL = 60
# Änderungen am Gerät: Viele melden sie selbst. Der Rest wird nur abgefragt, solange man das Gerät in der App sieht.
WATCH_INTERVAL = 3
WATCH_LIMIT = 600  # Sekunden ohne Klick im Fenster; ein vergessenes offenes Fenster soll kein Gerät wach halten
ASLEEP_INTERVAL = 600  # Rapoo-Mäuse melden sich beim Aufwachen selbst, das Nachfragen ist nur ein Netz
SETTING_EVENTS = {
    hidpp.BRIGHTNESS: (0, 1), hidpp.REPORT_RATE: (0,), hidpp.RATE_EXTENDED: (0,), hidpp.ONBOARD: (0, 1), hidpp.DPI: (0,),
    hidpp.DPI_EXTENDED: (0, 1), hidpp.HIRES_WHEEL: (1,), hidpp.FN_SWAP_NEW: (0,), hidpp.FN_SWAP_HOSTS: (0,),
    hidpp.BACKLIGHT_2: (0,), hidpp.BACKLIGHT_3: (0,), hidpp.PLATFORM: (0,), hidpp.SIDETONE: (0,), hidpp.EQUALIZER: (0,),
}
RESUME_TIME = 120  # so lange nach dem Ruhezustand bekommt ein Gerät seine Helligkeit zurück
LOGITECH_INTERVAL = 600  # seltener, damit die Geräte schlafen können; Änderungen melden sie selbst
READ_ONLY = ("Für dieses Modell ist kein Einstellprotokoll bekannt. DesktopManager zeigt den Akkustand, sobald das Gerät ihn "
             "meldet, und ändert nichts.")
ERRORS = (rapoo.RapooError, hidpp.HidppError, hidpp.Unreachable, razer.RazerError, PanelError, ValueError, KeyError)


# Dieselbe Tastatur hat je Verbindung eine andere Produkt-ID.
G915_IDS = {
    0x407C: "g915", 0x407E: "g915", 0xC33E: "g915", 0xB354: "g915",
    0x408E: "g915-tkl", 0xC343: "g915-tkl", 0xB35F: "g915-tkl",
}
BATTERY_EVENTS = {
    hidpp.BATTERY_VOLTAGE: hidpp.parse_voltage, hidpp.BATTERY_UNIFIED: hidpp.parse_unified,
    hidpp.BATTERY_LEVEL: hidpp.parse_level, hidpp.BATTERY_ADC: hidpp.parse_adc,
}
PAIRING_INTERVAL = 60  # so oft wird ein Empfänger nach neuen Geräten gefragt
GKEY_DEFAULTS = {"enabled": False, "layer": 0, "map": {}}


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def rapoo_id(model: rapoo.Model) -> str:
    return "rapoo-" + slug(model.name) + ("-b" if model.rev_b else "")


class Worker(threading.Thread):
    grace = 3  # so viele Sekunden darf das Beenden dauern
    GAP = 0  # Pause zwischen zwei Schreibvorgängen in Millisekunden, solange ein Regler gezogen wird
    searching = False  # Der erste Akkustand lässt noch auf sich warten
    live = False  # Der Auftrag stammt aus einer laufenden Bewegung: noch nichts dauerhaft speichern

    def __init__(self, manager, node: HidNode):
        super().__init__(name=f"hid-{node.path}", daemon=True)
        self.manager = manager
        self.node = node
        self.jobs: queue.Queue = queue.Queue()
        self.pictures: dict[tuple[str, str], object] = {}  # neuestes Bild für LEDs („light“) und Displays („screen“)
        self.latest: dict[tuple[str, str], object] = {}
        self.again = False  # Dasselbe Bild noch einmal, falls das Gerät es inzwischen vergessen hat
        self.wait = 0.1  # so lange höchstens auf Meldungen warten
        self.quick_until = 0.0
        self.devices: dict[str, dict] = {}
        self.stopping = threading.Event()
        self.ended = threading.Event()
        self.wake = Wake()
        self.port = None

    def submit(self, device_id: str, key: str, value, live: bool = False) -> None:
        self.jobs.put((device_id, key, value, live))
        self.wake.set()
        if self.ended.is_set():
            self._reject_jobs()

    def show_frame(self, device_id: str, colors: dict[int, tuple[int, int, int]] | None) -> None:
        """Farbe je LED aus dem Lichtstudio. Nur das neueste Bild zählt, None gibt das Gerät zurück."""
        self.pictures[device_id, "light"] = colors
        self.wake.set()

    def show_screen(self, device_id: str, rows: bytes | None) -> None:
        """Bild für das Display: zeilenweise, ein Bit je Pixel, links das höchste."""
        self.pictures[device_id, "screen"] = rows
        self.wake.set()

    def stop(self) -> None:
        self.stopping.set()
        self.wake.set()

    def pause(self, unheard: float = 0.1, port=None, *, only_errors: bool = False) -> float:
        """Schläft, bis eine Meldung oder ein Auftrag kommt oder etwas fällig ist. Ergebnis: wie lange ``read`` warten soll.

        Nachgebaute Geräte haben keinen Dateideskriptor. Bei ihnen wartet ``read`` selbst, höchstens ``unheard`` Sekunden.
        """
        port = port or self.port
        if not hasattr(port, "fileno"):
            return unheard
        self.wake.wait(self.due() - time.monotonic(), port, only_errors=only_errors)
        return 0

    def run(self) -> None:
        try:
            self._serve()
        finally:
            self.ended.set()
            self._reject_jobs()

    def _reject_jobs(self) -> None:
        """Meldet ab, was niemand mehr ausführt. Sonst zeigt die Oberfläche weiter den Wert, der nie ankam."""
        while True:
            try:
                device_id, key, *_ = self.jobs.get_nowait()
            except queue.Empty:
                return
            self.manager.report(device_id, key, "Das Gerät ist nicht verbunden.")

    def _serve(self) -> None:
        try:
            self.port = self.open_port()
        except NoAccess:
            self.no_access()
            return
        except HidError as error:
            log.info("%s: %s", self.node.path, error)
            return
        try:
            self.start_device()
            while not self.stopping.is_set():
                self._run_jobs()
                self._run_pictures()
                self.tick()
            self.finish()
        except HidError as error:
            log.info("%s getrennt: %s", self.node.path, error)
        except Exception:
            log.exception("Fehler in %s", self.node.path)
        finally:
            self.port.close()
            self.manager.worker_gone(self)

    def _run_jobs(self) -> None:
        jobs = []
        while not self.jobs.empty():
            jobs.append(self.jobs.get_nowait())
        for place, (device_id, key, value, self.live) in enumerate(jobs):
            # „profile“ trägt Aufträge statt Werte, von denen jeder zählt
            if key != "profile" and any(later[:2] == (device_id, key) for later in jobs[place + 1 :]):
                self.manager.report(device_id, key, "")  # von einem neueren Wert überholt
                continue
            try:
                self.handle(device_id, key, value)
                if not self.live:
                    self.manager.changed_by(self, device_id)
                self.manager.report(device_id, key, "")
            except ERRORS as error:
                log.info("%s %s: %s", device_id, key, error)
                self.manager.report(device_id, key, str(error))
                self.publish(device_id)  # Oberfläche zeigt wieder den echten Wert
            except Exception:
                for job in jobs[place:]:
                    self.jobs.put(job)  # run() meldet sie als nicht erledigt
                raise

    def _run_pictures(self) -> None:
        now = time.monotonic()
        for device_id, kind in list(self.pictures):  # jedes höchstens einmal, sonst kommt bei langsamen Geräten nichts anderes dran
            picture = self.pictures.pop((device_id, kind))
            self.quick_until = now + 1 if picture is not None else 0
            self.again = picture is not None and self.latest.get((device_id, kind)) == picture
            self.latest[device_id, kind] = picture
            try:
                (self.draw if kind == "light" else self.draw_screen)(device_id, picture)
            except ERRORS as error:
                log.debug("Bild für %s: %s", device_id, error)
        self.wait = 0.005 if now < self.quick_until else 0.1

    def publish(self, device_id: str, **changes) -> None:
        state = self.devices[device_id]
        state.update(changes)
        self.manager.update(self, copy.deepcopy(state))

    def state(self, device_id: str, **fields) -> dict:
        return {
            "id": device_id, "access": True, "online": False, "configurable": False, "battery": None, "firmware": "",
            "parts": [], "flashable": False, "revision": self.node.revision,
            "error": "", "caps": {}, "settings": {}, "gap": self.GAP, "usb": f"{self.node.vid:04x}:{self.node.pid:04x}", **fields,
        }

    def open_port(self):
        return self.node.open()

    # Von den Geräteklassen zu füllen
    def no_access(self) -> None: ...
    def start_device(self) -> None: ...
    def tick(self) -> None: ...
    def due(self) -> float:
        """Wann ``tick`` auch ohne Meldung und Auftrag wieder etwas zu tun hat (``time.monotonic``)"""
        return math.inf

    def handle(self, device_id: str, key: str, value) -> None: ...
    def finish(self) -> None: ...
    def outdated(self) -> None:
        """Das Gerät wurde über seine andere Verbindung umgestellt."""

    def resumed(self) -> None:
        """Der Rechner war im Ruhezustand und das Gerät dabei vielleicht ohne Strom."""
    def draw(self, device_id: str, colors: dict[int, tuple[int, int, int]] | None) -> None: ...
    def draw_screen(self, device_id: str, rows: bytes | None) -> None: ...

    def watched(self, device_id: str, *, overview: bool = True) -> bool:
        seen = self.manager.watched == device_id or (overview and self.manager.watched == "*")
        return seen and time.monotonic() < self.manager.watched_at + WATCH_LIMIT

    def receiver_info(self) -> dict | None:
        """Der Funk-Empfänger, falls das Gerät an einem hängt"""
        state = next(iter(self.devices.values()), None)
        if self.node.bluetooth or not state or state["link"] != "radio":
            return None
        return {"vendor": state["vendor"], "name": f"Empfänger von {state['name']}", "firmware": "", "revision": self.node.revision,
                "usb": f"{self.node.vid:04x}:{self.node.pid:04x}"}


def battery_state(battery) -> dict:
    """Wer das Ladekabel sicher erkennt, ergänzt ``cable``. Ohne diesen Eintrag weiß die App nichts darüber."""
    return {
        "percent": battery.percent, "charging": battery.charging, "full": getattr(battery, "full", False),
        "millivolt": getattr(battery, "millivolt", None), "at": time.time(),
    }


class Ear:
    """Hört an einem Knoten auf Tasten. ``held`` sind die Tasten, die gerade unten sind."""

    def __init__(self, port, node: HidNode, *, own: bool = False):
        self.port, self.own = port, own
        descriptor = getattr(node, "descriptor", b"")
        if not descriptor and node.sysfs:
            try:
                descriptor = (Path(node.sysfs) / "report_descriptor").read_bytes()
            except OSError:
                pass
        ids = frozenset().union(*(c.inputs for c in node.collections if (c.page, c.usage) == (1, 6)))
        self.reports = rapoo.KeyReports(descriptor, ids)
        self._down: dict[int, set[int]] = {}

    @property
    def held(self) -> set[int]:
        return set().union(*self._down.values()) & set(rapoo.SIDE_KEYS.values())

    def pressed(self, raw: bytes) -> list[int]:
        """Neu gedrückte Testtasten als Speicherplätze"""
        found = self.reports.pressed(raw)
        if found is None:
            return []
        number, keys = found
        fresh, self._down[number] = keys - self._down.get(number, set()), keys
        return [slot for slot, key in rapoo.SIDE_KEYS.items() if key in fresh]


class SideCheck:
    """Stand einer laufenden Prüfung des Seitenrads"""

    LIMIT = 20  # Sekunden je Richtung

    def __init__(self, before: dict[int, bytes], ears: list[Ear]):
        self.before, self.ears = before, ears
        self.todo = list(before)
        self.touched: list[int] = []
        self.phase = "prepare"
        self.found: list[int] = []
        self.until = 0.0

    def close(self) -> None:
        for ear in self.ears:
            if not ear.own:
                ear.port.close()


class RapooWorker(Worker):
    GAP = 400  # Die Maus speichert jeden Wert dauerhaft
    SETTLE = 4  # so lange nach einer Meldung warten, bevor neu gelesen wird (Sekunden)

    def __init__(self, manager, node: HidNode, model: rapoo.Model, kind: str = "mouse"):
        super().__init__(manager, node)
        self.model = model
        self.id = rapoo_id(model)
        self.mouse: rapoo.RapooMouse | None = None
        self.next_battery = 0.0
        self.next_read = 0.0
        self.next_look = 0.0
        self.performance = b""
        self.ready = False
        self.check: SideCheck | None = None
        self.journal = Journal(manager.history.folder, f"seitenrad-{self.id}")
        self.outcome: dict = {}  # Ergebnis, das erst nach dem Zurückstellen gezeigt wird
        self.next_repair = 0.0
        self.devices[self.id] = self.state(
            self.id, vendor="rapoo", kind=kind, name=f"Rapoo {model.name}",
            link="cable" if model.cable else "bluetooth" if node.bluetooth else "radio", sensor=model.sensor,
            error="" if model.configurable else READ_ONLY,
        )

    def no_access(self) -> None:
        self.publish(self.id, access=False)

    def start_device(self) -> None:
        self.mouse = rapoo.RapooMouse(self.port, self.model)
        self.publish(self.id)

    @property
    def grace(self) -> int:
        return 15 if self.journal.held else 3  # das Zurückstellen über Funk kann dauern

    def run(self) -> None:
        try:
            super().run()
        finally:
            if self.check:
                self.check.close()
            self.journal.release()

    def finish(self) -> None:
        if self.check:
            self._side_end("cancelled")

    def tick(self) -> None:
        if self.check:
            self._side_tick()
            return
        raw = self.port.read(self.pause())
        now = time.monotonic()
        if raw and (status := rapoo.parse_status(raw)):
            self._status(status, now)
        if not self.model.configurable:
            return
        if self.ready and (self.next_repair and now >= self.next_repair or self.mouse.side != self._side_places()):
            self.ready, self.next_read = False, now  # auch wenn die Prüfung am anderen Anschluss derselben Maus lief
        if now >= self.next_read and not self.ready:
            self._load(now)
        elif self.ready and now >= self.next_battery:
            self._poll(now)

    def outdated(self) -> None:
        self.ready, self.next_read = False, 0

    def due(self) -> float:
        if not self.model.configurable:
            return math.inf
        if not self.ready:
            return self.next_read
        return min(self.next_battery, self.next_repair or math.inf)

    def _status(self, status: rapoo.Status, now: float) -> None:
        if status.asleep:
            self.next_battery = now + ASLEEP_INTERVAL
            self.publish(self.id, online=False)
            return
        if status.battery:
            was_online = self.devices[self.id]["online"]
            self.publish(self.id, online=True, battery=battery_state(status.battery))
            self.next_battery = now + BATTERY_INTERVAL
            if not self.ready and not was_online:
                self.next_read = 0
            self._look(now)
        profile = self.devices[self.id]["settings"].get("profile")
        if status.changed or (status.profile is not None and profile not in (None, status.profile)):
            self.ready, self.next_read = False, now + 0.3

    def _look(self, now: float) -> None:
        """Sieht nach, ob an der Maus selbst etwas umgestellt wurde. Nur direkt nach einer Meldung, dann ist sie wach."""
        if not self.ready or now < self.next_look or not self.watched(self.id):
            return
        self.next_look = now + WATCH_INTERVAL - 0.5
        try:
            now_there = self.mouse.performance()
        except (rapoo.Asleep, rapoo.RapooError) as error:
            log.debug("Nachsehen: %s", error)
            return
        if now_there != self.performance:
            self.ready, self.next_read = False, now
        self.performance = now_there

    def _load(self, now: float) -> None:
        mouse = self.mouse
        try:
            if not self.devices[self.id]["configurable"]:
                mouse.detect()
            mouse.side = self._side_places()
            settings = mouse.read_settings()
            if self._side_repair(now):
                settings = mouse.read_settings()
            battery = mouse.battery()
            firmware = self.devices[self.id]["firmware"] or self._firmware()
        except rapoo.Asleep:
            # Beim Aufwachen meldet sie sich, siehe _status. Zurückzustellen ist eilig, da wird öfter nachgesehen.
            self.next_read = now + (15 if self.journal.pending else BATTERY_INTERVAL)
            self.publish(self.id, online=False)
            return
        except rapoo.RapooError as error:
            self.next_read = now + 30
            self.failures = getattr(self, "failures", 0) + 1
            if self.failures >= 3 and not self.journal.pending:  # Zurückstellen wird nie aufgegeben
                self.next_read = now + BATTERY_INTERVAL
                self.publish(self.id, error=str(error))
            return
        self.ready, self.failures = True, 0
        self.performance = mouse.seen
        self.next_battery = now + BATTERY_INTERVAL
        changes = {"battery": battery_state(battery)} if battery else {}
        if self.outcome and not self.journal.pending:
            changes["side_wheel"], self.outcome = self.outcome, {}
        model = self.model
        self.publish(
            self.id, online=True, configurable=True, error="", settings=settings, firmware=firmware, **changes,
            caps={
                "rates": model.rates, "dpi": [model.dpi[0], model.dpi[1], model.dpi[2]],
                "buttons": [[b, model.label(b)] for b in mouse.buttons], "lift_base": model.lift_base,
                "debounce": mouse.debounce_choices(), "profiles": rapoo.PROFILE_COUNT if mouse.dialect is rapoo.N54 else 0,
                "wheel_fixed": mouse.dialect is rapoo.N54,
                "side_wheel": model.side_wheel, "side_slots": list(mouse.side.values()),
            },
        )

    def _firmware(self) -> str:
        try:
            return self.mouse.firmware()
        except rapoo.RapooError:
            return ""

    def _poll(self, now: float) -> None:
        self.next_battery = now + BATTERY_INTERVAL
        try:
            battery = self.mouse.battery()
            if self.mouse.dialect is rapoo.N54:
                self.mouse.performance()  # meldet den Akku nur von selbst; antwortet sie überhaupt noch?
        except rapoo.Asleep:
            self.next_battery = now + ASLEEP_INTERVAL
            self.publish(self.id, online=False)
        except rapoo.RapooError as error:
            log.debug("Akkuabfrage: %s", error)
            if self.mouse.dialect is rapoo.N54 and not self.model.cable:  # so antwortet der Empfänger ohne Maus
                self.publish(self.id, online=False)
        else:
            if battery:
                self.publish(self.id, online=True, battery=battery_state(battery))

    def handle(self, device_id: str, key: str, value) -> None:
        if not self.devices[self.id]["configurable"]:
            raise rapoo.RapooError("Die Maus ist noch nicht gelesen. Bewege sie kurz.")
        if key == "side_wheel":
            if value == "cancel":
                if self.check:
                    self._side_end("cancelled")
            else:
                self._side_start()
            return
        if self.check:
            raise rapoo.RapooError("Beende zuerst die Prüfung des Seitenrads.")
        if self.journal.pending:
            self.ready, self.next_read = False, 0
            raise rapoo.RapooError("Die Maus wird gerade zurückgestellt. Bewege sie kurz und versuche es noch einmal.")
        self.manager.backup(self.id, self.devices[self.id]["settings"])
        try:
            if key == "preset":
                self._apply_preset(value)
            else:
                self.mouse.apply(key, value)
        finally:
            self.ready, self.next_read = False, time.monotonic() + 15  # bis das Auslesen klappt
            try:
                settings = self.mouse.read_settings()
            except rapoo.Asleep:
                self.devices[self.id]["online"] = False
                raise
            self.ready = True
            self.devices[self.id].update(settings=settings, error="")
            self.performance = self.mouse.seen
        self.publish(self.id, online=True)

    def _apply_preset(self, preset: dict) -> None:
        """Ein Wert, den die Maus hier nicht annimmt, hält den Rest nicht auf."""
        now = self.mouse.read_settings()
        now["dpi"] = {key: now[key] for key in ("stages", "stage_count", "stage")}
        refused = []
        for name, part in preset.items():
            if name == "buttons":  # ältere Vorlagen nennen Tasten, die es an dieser Maus nicht gibt
                part = {button: action for button, action in part.items() if int(button) in self.mouse.buttons}
            if part == now.get(name) or name == "rate_link":
                continue
            if name == "rate" and preset.get("rate_link", now.get("rate_link")) != now.get("rate_link"):
                continue  # Funk und Kabel haben je eine eigene Abtastrate, die der anderen Verbindung bleibt
            try:
                self.mouse.apply(name, part)
            except rapoo.Asleep:
                raise
            except rapoo.RapooError as error:
                refused.append(str(error))
        if refused:
            raise rapoo.RapooError("Die Vorlage wurde nicht ganz übernommen. " + " ".join(dict.fromkeys(refused)))

    # ---- Prüfung des Seitenrads ----
    #
    # Vier Plätze bekommen kurz je eine andere Taste. Welche davon beim Drehen ankommt, verrät den Platz. Die Prüfung
    # läuft in kleinen Schritten aus ``tick``, damit Abbrechen und Beenden jederzeit durchkommen.

    def _side_places(self) -> dict[int, int]:
        return rapoo.side_places(self.manager.config.device(self.id).get("side_wheel")) if self.model.side_wheel else {}

    def _side_show(self, phase: str, text: str = "") -> None:
        self.publish(self.id, side_wheel={"phase": phase, "text": text, "seconds": SideCheck.LIMIT})

    def _side_start(self) -> None:
        if not self.model.side_wheel:
            raise rapoo.RapooError("Diese Maus hat kein Seitenrad, das DesktopManager kennt.")
        if self.check:
            return
        if not self.ready or self.journal.pending:
            raise rapoo.RapooError("Die Maus wird gerade gelesen. Bewege sie kurz und versuche es noch einmal.")
        ears = []
        try:
            if not self.journal.hold():
                raise rapoo.RapooError("Die Prüfung läuft schon.")
            if self.journal.pending:  # ein anderes Programm ist eben mittendrin abgebrochen
                self.ready, self.next_read = False, 0
                raise rapoo.RapooError("Die Maus wird gerade zurückgestellt. Bewege sie kurz und versuche es noch einmal.")
            self.mouse.read_settings()  # passt der Speicher noch zur erwarteten Aufteilung?
            before = self.mouse.side_bytes()
            if any(data[0] not in rapoo.KNOWN_ACTIONS for data in before.values()):
                raise rapoo.RapooError("In den Speicherplätzen steht etwas Unbekanntes. Es wird nichts verändert.")
            self._side_listen(ears)
            self.manager.backup(self.id, self.devices[self.id]["settings"])
            self.journal.write({str(slot): data.hex() for slot, data in before.items()})
        except BaseException as error:
            SideCheck({}, ears).close()
            self.journal.release()
            if isinstance(error, OSError) and not isinstance(error, HidError):
                raise rapoo.RapooError("Der jetzige Zustand ließ sich nicht sichern. Es wurde nichts verändert.") from error
            raise
        self.outcome = {}
        self.check = SideCheck(before, ears)
        self._side_show("prepare")

    def _side_listen(self, ears: list[Ear]) -> None:
        """Alle Knoten derselben Maus. Fehlt einer, wäre „nichts gefunden“ nicht glaubwürdig."""
        node = self.node
        ears.append(Ear(self.port, node, own=True))
        for other in self.manager.scan_nodes() if node.place else ():
            if (other.vid, other.pid, other.place) == (node.vid, node.pid, node.place) and other.path != node.path:
                try:
                    ears.append(Ear(other.open(), other))
                except HidError as error:
                    raise rapoo.RapooError("Ein Anschluss der Maus lässt sich nicht mithören. Es wurde nichts verändert.") from error

    def _side_tick(self) -> None:
        check = self.check
        try:
            self._side_step(check, time.monotonic())
        except rapoo.RapooError as error:
            self._side_end("error", str(error))
        except HidError as error:
            if not self.check:  # schon beim Zurückstellen: Der nächste Worker holt es nach
                raise
            log.info("%s: %s", self.id, error)
            self._side_end("error", "Die Verbindung zur Maus brach während der Prüfung ab.")

    def _side_step(self, check: SideCheck, now: float) -> None:
        turned = self._side_hear(check)
        if check.phase == "prepare":
            if check.todo:
                slot = check.todo.pop(0)
                check.touched.append(slot)  # vor dem Schreiben: auch ein halb geglückter Versuch wird zurückgestellt
                self.mouse.write_side(slot, rapoo.side_key(slot))
            else:
                self._side_phase(check, "up", now)
        elif check.phase in ("up", "down"):
            fresh = [slot for slot in turned if slot not in check.found]
            if fresh:
                check.found.append(fresh[0])
                self._side_phase(check, "down" if check.phase == "up" else "restore", now)
            elif now >= check.until:
                self._side_end("half" if check.found else "nothing")
        elif now >= check.until or not any(ear.held for ear in check.ears):
            # Erst wenn die letzte Taste losgelassen ist, sonst bliebe sie für den Rechner gedrückt
            self._side_end("done")

    def _side_phase(self, check: SideCheck, phase: str, now: float) -> None:
        check.phase, check.until = phase, now + (0.5 if phase == "restore" else SideCheck.LIMIT)
        self._side_show(phase)

    def _side_hear(self, check: SideCheck) -> list[int]:
        turned = []
        for ear in check.ears:
            for place in range(256):  # begrenzt, damit eine bewegte Maus die Prüfung nicht aufhält
                raw = ear.port.read(0.005 if ear.own and not place else 0)
                if not raw:
                    break
                turned += ear.pressed(raw)
                if ear.own and (status := rapoo.parse_status(raw)):
                    if status.asleep:
                        raise rapoo.Asleep()
                    if status.battery:
                        self.publish(self.id, online=True, battery=battery_state(status.battery))
        return turned

    def _side_end(self, phase: str, text: str = "") -> None:
        """Stellt auf jeden Fall zurück. Klappt das jetzt nicht, holt es ``_side_repair`` nach."""
        check, self.check = self.check, None
        self.outcome = {"phase": phase, "text": text, "seconds": 0}
        self.ready, self.next_read = False, 0
        self._side_show("restore")
        try:
            problem = self._side_restore(check)
            if problem is None:
                self.journal.clear()
            if phase == "done":
                up, down = check.found
                self.manager.config.device(self.id)["side_wheel"] = {"up": up, "down": down}
                self.manager.save()
        finally:
            check.close()
            self.journal.release()
            self.manager.changed_by(self, self.id)  # am anderen Anschluss hängt vielleicht dieselbe Maus
        if isinstance(problem, HidError):
            raise problem
        if problem:
            log.warning("%s: Seitenrad noch nicht zurückgestellt: %s", self.id, problem)
            self.next_read = time.monotonic() + 1
            self._side_show("waiting")
            if isinstance(problem, rapoo.Asleep):
                self.publish(self.id, online=False)
        elif not self.stopping.is_set():
            self._load(time.monotonic())

    def _side_restore(self, check: SideCheck) -> Exception | None:
        left, problem = list(check.touched), None
        for _ in range(3):
            for slot in list(left):
                try:
                    self.mouse.write_side(slot, check.before[slot])
                    left.remove(slot)
                except rapoo.Asleep as error:
                    return error
                except (rapoo.RapooError, HidError) as error:
                    problem = error
            if not left:
                return None
        return problem

    def _side_repair(self, now: float) -> bool:
        """Stellt nach Absturz, Schlaf oder Abziehen zurück, was eine Prüfung hinterlassen hat."""
        self.next_repair = 0.0
        if not self.model.side_wheel or not self.journal.pending:
            return False
        try:
            if not self.journal.hold():  # die Prüfung läuft noch, am Kabel oder in einem zweiten Programm
                self.next_repair = now + 2
                return False
            saved = rapoo.side_saved(self.journal.read())
            # Nur eigene Testtasten ersetzen. Alles andere hat inzwischen jemand bewusst eingestellt.
            left = [slot for slot, data in self.mouse.side_bytes().items() if data == rapoo.side_key(slot)]
            lost = [slot for slot in left if slot not in saved]
            for slot in left:
                if slot in saved:
                    self.mouse.write_side(slot, saved[slot])
            self.journal.clear()
        except HidError:
            raise
        except OSError as error:
            log.error("%s: Merkzettel zum Seitenrad unlesbar: %s", self.id, error)
            return False
        finally:
            self.journal.release()
        if lost:  # Ein beschädigter Merkzettel darf die Maus nicht für immer sperren
            log.error("%s: Merkzettel zum Seitenrad beschädigt, Plätze %s behalten die Testtasten", self.id, lost)
            self.outcome = {"phase": "lost", "text": "", "seconds": 0}
        elif left and not self.outcome:
            self.outcome = {"phase": "repaired", "text": "", "seconds": 0}
        return bool(left)


class RazerWorker(Worker):
    """Ein Razer-Gerät. Gespeichert wird im Gerät selbst, deshalb muss hier nichts wiederhergestellt werden."""

    GAP = 400
    INTERVAL = 300

    def __init__(self, manager, node: HidNode, model: razer.Model):
        super().__init__(manager, node)
        self.model = model
        self.id = "razer-" + slug(model.name)
        self.device: razer.RazerDevice | None = None
        self.controls: dict[str, controls.Control] = {}
        self.next_check = 0.0
        self.next_look = 0.0
        self.ready = False
        self.failures = 0
        self.painting = False  # das Lichtstudio malt gerade
        self.changed = False  # inzwischen wurde ein anderer Effekt gewählt
        self.owed = False  # das Lichtstudio hat gemalt und das Gerät noch nicht zurückgegeben
        self.receiver_firmware = ""
        self.devices[self.id] = self.state(
            self.id, vendor="razer", kind=model.kind, name=f"Razer {model.name}", link=model.link,
        )

    def no_access(self) -> None:
        self.publish(self.id, access=False)

    def start_device(self) -> None:
        self.device = self.make_device()
        self.publish(self.id)

    def make_device(self) -> razer.RazerDevice:
        return razer.RazerDevice(self.port, self.model, memory=self.manager.config.device(self.id))

    def receiver_info(self) -> dict | None:
        info = super().receiver_info()
        return info and {**info, "firmware": self.receiver_firmware}

    def tick(self) -> None:
        # Über diesen Knoten laufen auch Mausbewegungen, bis zu achttausend je Sekunde. Sie sollen niemanden wecken.
        time.sleep(self.pause(self.wait, only_errors=True))
        while self.port.read(0):  # verwerfen, dabei das Trennen bemerken
            pass
        now = time.monotonic()
        if self.ready and now >= self.next_look and self.watched(self.id):
            self.next_look = now + WATCH_INTERVAL
            self._look()
        if now < self.next_check:
            return
        self.next_check = now + (self.INTERVAL if self.ready or self.failures >= 2 else 15)
        try:
            self._poll() if self.ready else self._load()
        except razer.Asleep:
            self.ready = False
            self.publish(self.id, online=False)
        except razer.RazerError as error:
            log.info("%s: %s", self.id, error)
            if not self.ready:
                self.failures += 1
                if self.failures >= 3:
                    self.publish(self.id, error=str(error))

    def due(self) -> float:
        return min(self.next_check, self.next_look) if self.ready and self.watched(self.id) else self.next_check

    def _look(self) -> None:
        """Razer-Geräte melden Änderungen nicht auf diesem Weg, deshalb wird bei offenem Fenster nachgesehen."""
        fresh = {}
        try:
            for key, control in self.controls.items():
                fresh[key] = control.read()
            if self.model.stages:
                fresh |= self._stages()
            if "brightness" in self.devices[self.id]["settings"]:
                fresh["brightness"] = self.device.brightness()
        except razer.RazerError:
            return
        settings = self.devices[self.id]["settings"]
        if any(settings.get(key) != value for key, value in fresh.items()):
            settings.update(fresh)
            self._note_dark()
            self.publish(self.id, online=True)

    def _poll(self) -> None:
        if battery := self.device.battery():
            self.publish(self.id, online=True, battery=battery_state(battery))

    def _load(self) -> None:
        device, model = self.device, self.model
        if not self.receiver_firmware and (version := device.receiver_firmware()):  # geht auch, wenn die Maus schläft
            self.receiver_firmware = version
            self.publish(self.id, receiver_firmware=version)
        battery = device.battery()
        settings: dict = {}
        self.controls = {}
        for control in device.controls():
            try:
                settings[control.key] = control.read()
                self.controls[control.key] = control
            except razer.Asleep:
                raise
            except razer.RazerError as error:
                log.info("%s %s: %s", self.id, control.key, error)
        caps = {"controls": [c.public() for c in self.controls.values()], "effects": list(device.effects), "tkl": False,
                "logo": any(zone["zone"] == "logo" for zone in model.zones) and len(model.zones) > 1, "dims": False,
                "zones": device.zones, "blends": device.blends}
        if model.bright:
            try:
                settings["brightness"] = device.brightness()
                settings["zone_brightness"] = device.zone_brightness()
                caps["brightness"], caps["switch"] = [0, 255], True
            except razer.Asleep:
                raise
            except razer.RazerError as error:  # deshalb soll nicht das ganze Gerät gesperrt sein
                log.info("%s brightness: %s", self.id, error)
        if model.stages:
            caps["stages"], caps["dpi"] = razer.MAX_STAGES, [100, model.dpi_max, 50]
            settings.update(self._stages())
        settings["lighting"] = self._light()
        if device.leds:
            caps["leds"] = device.leds
        if caps.get("switch"):
            settings["dark"] = self._is_dark(settings)
        self.painting = False
        self.ready, self.failures = True, 0
        if self.owed and not self.manager.studio.covers(self.id):
            self._end_studio()
        self.publish(
            self.id, online=True, configurable=model.configurable, settings=settings, caps=caps, error="",
            firmware=self.devices[self.id]["firmware"] or device.firmware(),
            battery=battery_state(battery) if battery else None,
        )

    # ---- Licht aus und an ----
    # Über die Helligkeit, denn manche Modelle kennen den Effekt „aus“ nicht. Der Effekt kommt dazu, wo es ihn gibt.

    @staticmethod
    def _is_dark(settings: dict) -> bool:
        light = settings["lighting"]
        off = light["source"] == "app" and light["effect"] == "off" and all(own.get("effect", "off") == "off" for own in light["zones"].values())
        return off or not settings["brightness"] and not any(settings["zone_brightness"].values())

    def _note_dark(self) -> None:
        settings = self.devices[self.id]["settings"]
        if "dark" in settings:
            settings["dark"] = self._is_dark(settings)

    def _read_levels(self) -> None:
        self.devices[self.id]["settings"].update(brightness=self.device.brightness(), zone_brightness=self.device.zone_brightness())

    def _brighten(self) -> None:
        """Helligkeit wie vor dem Ausschalten"""
        before = self.manager.config.device(self.id).get("memory", {}).pop("before_off", {})
        if any(before.get("zones", {}).values()):
            for zone, level in before["zones"].items():
                self.device.set_zone_brightness(zone, level)
        else:
            self.device.set_brightness(before.get("brightness") or 255)
        self._read_levels()

    def _set_dark(self, value: dict) -> None:
        config, settings = self.manager.config.device(self.id), self.devices[self.id]["settings"]
        if value["off"]:
            if settings["brightness"] or any(settings["zone_brightness"].values()):
                config.setdefault("memory", {})["before_off"] = {
                    "brightness": settings["brightness"], "zones": dict(settings["zone_brightness"]), "studio": bool(value.get("studio"))}
            self.device.set_brightness(0)
            self._read_levels()
            if not self.painting and self._light()["source"] == "app":
                self.device.show(self._unlit())
            return
        self._brighten()
        light = self._light()
        if light["source"] != "app":
            return
        if light["effect"] == "off":  # so gewählt, oder ausgeschaltet mit einer Fassung vor 1.19.0
            before = light.pop("before_off", None) or {"effect": "static"}
            light["effect"] = before["effect"] if before["effect"] != "off" else "static"
            config["lighting"] = settings["lighting"] = light
        if not self.painting:
            self.device.show(light)

    def _unlit(self) -> dict:
        return {**self._light(), "effect": "off", "zones": {}}

    def _light(self) -> dict:
        return {**LIGHT_DEFAULTS, **razer.LIGHT, **self.manager.config.device(self.id).get("lighting", {})}

    def _stages(self) -> dict:
        values, active = self.device.stages()
        return {"stages": values, "stage_count": len(values), "stage": active}

    def handle(self, device_id: str, key: str, value) -> None:
        if not self.ready:
            raise razer.Asleep()
        device, settings = self.device, self.devices[self.id]["settings"]
        if key == "dark" and "dark" in settings:
            self._set_dark(value)
            self.manager.save()
        elif key == "lighting":
            light = {**LIGHT_DEFAULTS, **razer.LIGHT, **value}
            if settings.get("dark") and light["effect"] != "off" and not settings["brightness"]:
                self._brighten()  # Wer einen Effekt wählt, will ihn sehen
            if self.painting:
                self.changed = True
            elif light["source"] == "app":
                device.show(light)
            self.manager.config.device(self.id)["lighting"] = value
            settings["lighting"] = light
            self.manager.save()
        elif key == "brightness" and self.model.bright:
            device.set_brightness(max(0, min(255, int(value))))
            settings["brightness"] = device.brightness()
            settings["zone_brightness"] = {zone: settings["brightness"] for zone in settings.get("zone_brightness") or {}}
            self.manager.save()
        elif key == "zone_brightness" and settings.get("zone_brightness"):
            for zone, level in value.items():
                if zone in settings["zone_brightness"]:
                    device.set_zone_brightness(zone, max(0, min(255, int(level))))
            settings["zone_brightness"] = device.zone_brightness()
            settings["brightness"] = device.brightness()
        elif key in ("stage", "stages") and self.model.stages:
            values = value if key == "stages" else settings["stages"]
            active = int(value) if key == "stage" else settings["stage"]
            device.set_stages(values, active)
            settings.update(self._stages())
            if "dpi" in self.controls:
                settings["dpi"] = device.dpi()
        elif key in self.controls:
            control = self.controls[key]
            control.write(control.clean(value))
            settings[key] = control.read()
        else:
            raise ValueError(f"Unbekannte Einstellung: {key}")
        self._note_dark()
        self.publish(self.id, online=True)

    def draw(self, device_id: str, colors: dict[int, tuple[int, int, int]] | None) -> None:
        if not self.ready:
            return  # nach dem Aufwachen kümmert sich _load darum
        if colors is None:
            if self.owed:
                self._end_studio()
            return
        if not self.painting and self.devices[self.id]["settings"].get("dark"):  # sonst malte das Studio im Dunkeln
            self.handle(self.id, "dark", {"off": False})
        if not self.painting or self.again:
            self.painting = self.owed = True
            self.device.forget()
        self.device.frame(colors)

    def _end_studio(self) -> None:
        self.device.show(self._after(), keep=self.changed)
        self.painting = self.owed = self.changed = False

    def _after(self) -> dict:
        """Der Effekt nach dem Lichtstudio. Den vorigen verrät das Gerät nicht, deshalb zählt die letzte Wahl in der App."""
        light = self._light()
        if light["source"] == "app" and self.devices[self.id]["settings"].get("dark"):
            return self._unlit()
        return light if light["source"] == "app" else {**light, "effect": "cycle" if "cycle" in self.device.effects else "static"}

    def finish(self) -> None:
        if self.owed and self.ready:
            try:
                self._end_studio()
            except razer.RazerError:
                pass


class Unit:
    """Ein Logitech-Gerät an einem Kanal."""

    def __init__(self, device_id: str, device: hidpp.HidppDevice, pid: int):
        self.id = device_id
        self.device = device
        self.pid = pid
        self.twin = ""  # Zusatz zum Namen, wenn am selben Empfänger ein zweites Gerät desselben Modells hängt
        self.model = G915_IDS.get(pid, "")
        self.lighting = Lighting(device, tkl=self.model == "g915-tkl")
        self.controls: dict[str, controls.Control] = {}
        self.ready = False
        self.next_check = 0.0
        self.pressed = 0
        self.look_at: float | None = None  # dann die Einstellungen neu lesen
        self.dim_at: float | None = None
        self.dimmed = False
        self.live = False  # das Lichtstudio malt gerade
        self.owed = False  # das Lichtstudio hat gemalt und das Gerät noch nicht zurückgegeben
        self.memory: onboard.Memory | None = None  # Profile im Gerät, falls der Aufbau bekannt ist
        self.reselect = False  # Profil geändert, während die App steuert: beim Zurückgeben neu laden lassen


class LogitechWorker(Worker):
    def __init__(self, manager, node: HidNode, children: list[HidNode]):
        super().__init__(manager, node)
        self.children = children
        self.channel: hidpp.Channel | None = None
        self.units: dict[int, Unit] = {}
        self.receiver = "receiver" in node.name.lower() or bool(children)
        self.next_pairing = 0.0
        self.receiver_firmware = ""

    def receiver_info(self) -> dict | None:
        if not self.receiver:
            return None
        family = {hidpp.BOLT: "Bolt", 0xC52B: "Unifying", 0xC532: "Unifying"}.get(self.node.pid)
        if family is None and 0xC539 <= self.node.pid <= 0xC547:
            family = "LIGHTSPEED"
        return {"vendor": "logitech", "name": f"Logitech {family}-Empfänger" if family else "Logitech-Empfänger",
                "firmware": self.receiver_firmware, "revision": self.node.revision, "usb": f"{self.node.vid:04x}:{self.node.pid:04x}"}

    def _targets(self) -> list[hidpp.Paired]:
        """Die Geräte an diesem Knoten"""
        if not self.receiver:
            return [hidpp.Paired(hidpp.DIRECT, self.node.pid, kind_of(self.node), self.node.name)]
        if self.children:
            return [hidpp.Paired(int(c.phys.rsplit(":", 1)[1]), c.pid, kind_of(c), c.name) for c in self.children]
        return hidpp.paired_devices(self.channel, self.node.pid) if self.channel else []

    def _add(self, target: hidpp.Paired) -> Unit:
        pid = target.pid
        device_id = logitech_id(self.manager.config, pid)
        link = "bluetooth" if self.node.bluetooth else "radio" if self.receiver else "cable"
        known = {"logitech-g915": "Logitech G915", "logitech-g915-tkl": "Logitech G915 TKL"}.get(device_id)
        twin = ""
        if any(u.id == device_id for number, u in self.units.items() if number != target.number):
            device_id, twin = f"{device_id}-{target.number}", f" ({target.number})"
        self.devices[device_id] = self.state(
            device_id, vendor="logitech", kind="keyboard" if known else target.kind, link=link,
            name=(known or brand(target.name)) + twin, usb=f"{self.node.vid:04x}:{pid:04x}",
        )
        unit = Unit(device_id, hidpp.HidppDevice(self.channel, target.number), pid)
        unit.twin = twin
        self.units[target.number] = unit
        return unit

    def no_access(self) -> None:
        for target in self._targets():
            unit = self._add(target)
            self.publish(unit.id, access=False)
        if self.receiver and not self.children:
            self.devices["receiver"] = self.state(
                f"logitech-{self.node.pid:04x}", vendor="logitech", kind="other", link="radio", name="Logitech-Empfänger")
            self.publish("receiver", access=False)

    def resumed(self) -> None:
        for unit in list(self.units.values()):
            unit.ready, unit.next_check = False, 0

    def start_device(self) -> None:
        self.channel = hidpp.Channel(self.port)
        if self.receiver and self.node.has(output=hidpp.SHORT):
            self.receiver_firmware = hidpp.receiver_firmware(self.channel)
        self._look()

    def _look(self) -> None:
        """Nimmt neu angemeldete Geräte auf. Empfänger mit Kernel-Unterstützung starten den Worker stattdessen neu."""
        self.next_pairing = time.monotonic() + PAIRING_INTERVAL
        for target in sorted(self._targets(), key=lambda t: t.number):  # damit Zwillinge ihre Namen behalten
            unit = self.units.get(target.number)
            if unit is None or unit.pid != target.pid:
                if unit:
                    self.publish(unit.id, online=False)
                self.publish(self._add(target).id)

    def tick(self) -> None:
        self.channel.pump(self.pause(self.wait))
        if self.receiver and not self.children and time.monotonic() >= self.next_pairing:
            self._look()
        events, self.channel.events = self.channel.events, []
        for event in events:
            unit = self.units.get(event.device) or self.units.get(event.device ^ 0xFF)
            if unit:
                self._guard(unit, self._event, unit, event)
            elif event.index == hidpp.CONNECTION:
                self.next_pairing = 0  # frisch gekoppelt
        now = time.monotonic()
        for unit in self.units.values():
            if now >= unit.next_check:
                unit.next_check = now + (LOGITECH_INTERVAL if unit.ready else 10)
                self._guard(unit, self._check, unit)
            if unit.ready and unit.look_at and now >= unit.look_at:
                unit.look_at = None
                self._guard(unit, self._look_again, unit)
            if unit.look_at is None and self.watched(unit.id, overview=False):
                unit.look_at = now + WATCH_INTERVAL
            if unit.dim_at and now >= unit.dim_at:
                unit.dim_at, unit.dimmed = None, True
                self._guard(unit, unit.lighting.dim)

    def due(self) -> float:
        if self.channel.events:  # kamen, während auf eine Antwort gewartet wurde
            return 0
        times = [self.next_pairing] if self.receiver and not self.children else []
        for unit in self.units.values():
            times += [unit.next_check, unit.dim_at or math.inf, unit.look_at if unit.ready and unit.look_at else math.inf]
        return min(times, default=math.inf)

    def _guard(self, unit: Unit, step, *args) -> None:
        try:
            step(*args)
        except hidpp.Unreachable:
            unit.ready = False
            unit.next_check = time.monotonic() + 10
            self.publish(unit.id, online=False)
        except hidpp.HidppError as error:
            log.warning("%s: %s", unit.id, error)

    @staticmethod
    def _part(unit: Unit, step, *args, default=None):
        """Ein Teil, der fehlen darf: Lehnt das Gerät ihn ab, geht der Rest weiter."""
        try:
            return step(*args)
        except (hidpp.HidppError, IndexError) as error:
            if not unit.ready and getattr(error, "code", 0) == hidpp.ERROR_BUSY:
                raise  # beim Laden lieber gleich noch einmal von vorn als mit Lücken
            log.info("%s %s: %s", unit.id, getattr(step, "__name__", step), error)
            return default

    def _check(self, unit: Unit) -> None:
        if not unit.ready:
            if not unit.device.ping():
                raise hidpp.Unreachable()
            self._load(unit)
        elif battery := unit.device.battery():
            self.publish(unit.id, online=True, battery=self._battery(unit, battery))

    def _battery(self, unit: Unit, battery: hidpp.Battery) -> dict | None:
        """Ohne Angabe des Geräts, meist beim Laden, bleibt der letzte bekannte Stand stehen."""
        if battery.percent is None:
            last = self.devices[unit.id]["battery"]
            return {**battery_state(battery), "percent": last["percent"]} if last else None
        return battery_state(battery)

    def _load(self, unit: Unit) -> None:
        device, state = unit.device, self.devices[unit.id]
        device.discover()
        features = device.features
        battery = self._part(unit, device.battery)
        kind = "keyboard" if unit.model else self._part(unit, device.kind, default="other")
        kind = state["kind"] if kind == "other" else kind
        name = "" if unit.model else brand(self._part(unit, device.name, default=""))
        name = name + unit.twin if name else state["name"]
        keyboard = kind == "keyboard"
        if hidpp.FIRMWARE in features and not unit.model and not unit.twin:
            self._part(unit, self._remember_ids, unit)
        if hidpp.FIRMWARE in features and not unit.twin:
            self._own_id(unit)
            state = self.devices[unit.id]
            name = name + unit.twin if name else state["name"]
        unit.lighting = Lighting(device, tkl=unit.model == "g915-tkl", host_mode=keyboard)
        if self._part(unit, unit.lighting.discover, default=False) is False:
            unit.lighting.zones = []  # halb gelesene Zonen lieber gar nicht steuern
        caps: dict = {"tkl": unit.lighting.tkl, "effects": unit.lighting.available, "logo": unit.lighting.logo,
                      "dims": unit.lighting.modern}
        if leds := self._leds(unit, name, kind):
            caps["leds"] = leds
        unit.live = unit.dimmed = False
        unit.dim_at = None
        settings = {}
        if keyboard and hidpp.REPORT_RATE in features:
            rates, rate = self._part(unit, device.report_rates), self._part(unit, device.report_rate)
            if rates and rate is not None:
                caps["rates"], settings["rate"] = [1000 // ms for ms in rates], 1000 // max(1, rate)
        if hidpp.BRIGHTNESS in features:
            span, brightness = self._part(unit, device.brightness_range), self._part(unit, device.brightness)
            if span and brightness is not None:
                caps["brightness"], settings["brightness"] = list(span), brightness
        if hosts := self._part(unit, device.host):
            caps["hosts"], settings["host"] = hosts
        if hidpp.ONBOARD in features:
            caps["onboard"] = self._part(unit, device.onboard_profiles, default=[])
            settings["onboard"] = self._part(unit, device.onboard_profile, default=0)
        caps["g_keys"] = self._part(unit, self._count_g_keys, unit, default=0) if keyboard else 0
        caps["m_keys"] = hidpp.M_KEYS in features
        caps["disable_keys"] = keyboard and hidpp.DISABLE_KEYS in features
        found = (controls.build_old(device, unit.pid) if device.old
                 else controls.build(device, skip=(hidpp.REPORT_RATE,) if keyboard else ()))
        unit.controls = {control.key: control for control in found}
        self._read_controls(unit, settings)
        found = [control for control in found if control.key in settings]
        unit.controls = {control.key: control for control in found}
        caps["direct"] = hidpp.ONBOARD in features and any(control.direct for control in found)
        caps["controls"] = [control.public() for control in found]
        if about := self._memory(unit, kind, caps["g_keys"]):
            caps["profiles"] = about
            if unit.memory.slots:
                settings |= self._profile_settings(unit)
        unit.ready, unit.pressed, unit.dim_at, unit.dimmed = True, 0, None, False
        # Kopfhörer mit Akku hängen über einen Funkstecker am USB-Anschluss, auch wenn er wie das Gerät selbst aussieht
        link = "radio" if kind == "headset" and battery and state["link"] == "cable" else state["link"]
        self.publish(
            unit.id, online=True, configurable=True, kind=kind, name=name, link=link, caps=caps,
            settings={**settings, **self._app_settings(unit)}, firmware=self._part(unit, device.firmware, default=""),
            battery=self._battery(unit, battery) if battery else None,
            parts=state.get("parts") or self._part(unit, device.parts, default=[]), flashable=device.flashable,
        )
        # Dasselbe Aufwachen melden Empfänger und Gerät: Was bis hier kam, ist mit diesem Laden erledigt
        self.channel.pump(0)
        self.channel.events = [e for e in self.channel.events if not self._woke(unit, e)]
        self._restore(unit)

    # ---- Profile im Gerät ----

    def _memory(self, unit: Unit, kind: str, g_keys: int) -> dict | None:
        """Was die Profile dieses Geräts können. None, wenn es keine hat oder ihr Aufbau unbekannt ist."""
        old, unit.memory = unit.memory, None
        if hidpp.ONBOARD not in unit.device.features:
            return None
        memory = self._part(unit, lambda: onboard.Memory(unit.device, mouse=kind == "mouse", guard=lambda *entry: self._guard_write(unit, *entry)))
        if memory is None or not memory.known:
            return None
        memory.slots, memory.blank = (old.slots, old.blank) if old else ([], False)
        unit.memory = memory
        rates = self._part(unit, unit.device.report_rates) if hidpp.REPORT_RATE in unit.device.features else None
        names = ("Linke Taste", "Rechte Taste", "Mausrad-Klick") if kind == "mouse" else ()
        dpi = unit.controls.get("dpi") if kind == "mouse" else None
        return {
            "count": memory.count, "shift": memory.g_shift, "rates": sorted(1000 // ms for ms in rates or (1, 2, 4, 8)),
            "buttons": [names[i] if i < len(names) else f"G{i + 1}" if kind == "mouse" or i < g_keys
                        else f"M{i + 1 - g_keys}" if g_keys and i < g_keys + 3 else f"Taste {i + 1}" for i in range(memory.buttons)],
            "dpi": dpi and {"min": dpi.options[0][0] if dpi.options else dpi.min, "max": dpi.options[-1][0] if dpi.options else dpi.max,
                            "step": 50 if dpi.options else dpi.step, "stages": onboard.STAGES},
            "lights": [{"label": "Logo" if zone.location == ZONE_LOGO else "Tasten" if kind == "keyboard" else "Hauptlicht",
                        "effects": [name for name, ids in EFFECTS.items() if any(i in zone.effects for i in ids)]}
                       for zone in unit.lighting.zones[: onboard.DIMMED]],
        }

    def _guard_write(self, unit: Unit, sector: int, data: bytes | None) -> None:
        """Merkt sich, was gerade geschrieben wird. Reißt die Verbindung dabei ab, holt es das nächste Lesen nach."""
        open_writes = self._config(unit).setdefault("profile_write", {})
        if data is None:
            open_writes.pop(str(sector), None)
        else:
            open_writes[str(sector)] = data.hex()
        self.manager.save()

    def _profile_settings(self, unit: Unit) -> dict:
        saved = self._config(unit).get("profiles", {})
        return {
            "profiles": unit.memory.public(len(unit.lighting.zones)),
            "profile_files": [{"name": name, "original": bool(entry.get("original")), "at": entry.get("at", 0)}
                              for name, entry in saved.items()],
        }

    def _profile_job(self, unit: Unit, job: dict) -> None:
        memory, device, config = unit.memory, unit.device, self._config(unit)
        if memory is None:
            raise ValueError("Die Profile dieses Geräts lassen sich nicht bearbeiten.")
        for sector, data in list(config.get("profile_write", {}).items()):
            memory.repair(int(sector), bytes.fromhex(data))
        saved, number, what = config.setdefault("profiles", {}), job.get("slot", 0), job["do"]
        if what == "edit" and memory.slots:
            memory.refresh(number)  # über Funk dauert ein ganzes Lesen Sekunden
        else:
            memory.load()
        writes = what in ("edit", "copy", "reset", "enable", "load", "clear")
        if writes and not any(entry.get("original") for entry in saved.values()):
            for slot in memory.slots:
                if slot.state == "own":
                    saved[f"{FIRST_PRESET}, Profil {slot.number + 1}"] = {"data": slot.data.hex(), "at": int(time.time()), "original": True}
            self.manager.save()
        current = device.onboard_profile()
        active = next((s.number for s in memory.slots if current in (s.sector, onboard.FACTORY + s.sector)), None)
        before = {s.number: s.data for s in memory.slots}
        try:
            if what == "edit":
                memory.edit(number, job["changes"], rates=self.devices[unit.id]["caps"]["profiles"]["rates"], snap=self._snap(unit),
                            zones=[zone.effects for zone in unit.lighting.zones])
            elif what == "copy":
                memory.copy(number, job["to"])
            elif what == "reset":
                memory.reset(number)
            elif what == "enable":
                if not job["on"] and number == active:
                    raise ValueError("Dieses Profil ist gerade aktiv. Wähle zuerst ein anderes.")
                memory.enable(number, bool(job["on"]))
            elif what == "clear":
                active = self._clear_profile(unit, number, active)
            elif what == "load":
                memory.store(number, bytes.fromhex(saved[job["name"]]["data"]))
            elif what == "save":
                name, slot = str(job["name"]).strip(), memory.slot(number)
                if not name or saved.get(name, {}).get("original") or slot.state not in ("own", "factory"):
                    raise ValueError("Unter diesem Namen lässt sich das Profil nicht sichern.")
                saved[name] = {"data": slot.data.hex(), "at": int(time.time())}
            elif what == "forget":
                if not saved.get(job["name"], {}).get("original"):
                    saved.pop(job["name"], None)
            elif what != "read":
                raise ValueError(f"Unbekannter Auftrag: {what}")
        finally:
            self.devices[unit.id]["settings"].update(self._profile_settings(unit))
        if writes:
            self.devices[unit.id]["caps"]["onboard"] = self._part(unit, device.onboard_profiles, default=[])
            if active is not None and memory.slots[active].data != before[active]:
                unit.reselect = True
                if not self._hosted(unit):
                    self._reselect(unit)
            self.devices[unit.id]["settings"]["onboard"] = device.onboard_profile()

    def _clear_profile(self, unit: Unit, number: int, active: int | None) -> int | None:
        """Löscht ein Profil im Gerät und hebt es vorher auf dem Rechner auf. Zurück kommt das Profil, das danach aktiv ist."""
        memory, saved = unit.memory, self._config(unit)["profiles"]
        slot = memory.slot(number)
        if number == active:
            if self._hosted(unit):
                raise ValueError("Dieses Profil ist gewählt. Lass zuerst das Gerät selbst steuern, dann lässt es sich löschen.")
            after = [s for s in memory.slots[number + 1 :] + memory.slots[:number] if s.enabled and s.state in ("own", "factory")]
            if not after:
                raise ValueError("Das letzte eingeschaltete Profil lässt sich nicht löschen.")
            target = after[0].sector + (onboard.FACTORY if after[0].state == "factory" else 0)
            unit.device.set_onboard_profile(target)
            if unit.device.onboard_profile() != target:
                raise ValueError("Das Gerät hat nicht zu einem anderen Profil gewechselt. Es wurde nichts gelöscht.")
            active = after[0].number
        if slot.state == "own" and slot.data.hex() not in [entry["data"] for entry in saved.values()]:
            title = memory.describe(slot.data, 0)["name"] or f"Profil {number + 1}"
            names = (f"{title}, gelöscht" + (f" ({n})" if n > 1 else "") for n in itertools.count(1))
            saved[next(name for name in names if name not in saved)] = {"data": slot.data.hex(), "at": int(time.time())}
            self.manager.save()
        memory.clear(number)
        return active

    def _reselect(self, unit: Unit) -> None:
        """Lässt das Gerät sein aktives Profil neu laden, damit eine Änderung sofort gilt."""
        if unit.reselect:
            unit.reselect = False
            current = unit.device.onboard_profile()
            own = next((s.sector for s in unit.memory.slots if s.state == "own" and current == onboard.FACTORY + s.sector), current)
            unit.device.set_onboard_profile(own)

    def _to_memory(self, unit: Unit) -> None:
        unit.device.set_host_mode(False)
        self._reselect(unit)

    @staticmethod
    def _snap(unit: Unit):
        control = unit.controls.get("dpi")

        def snap(value: int) -> int:
            if control is None:
                raise ValueError("Die DPI-Werte dieses Geräts sind nicht bekannt.")
            if control.options:
                return min((option[0] for option in control.options), key=lambda known: abs(known - value))
            return int(max(control.min, min(control.max, control.min + round((value - control.min) / control.step) * control.step)))

        return snap

    @staticmethod
    def _woke(unit: Unit, event: hidpp.Event) -> bool:
        if event.device not in (unit.device.number, unit.device.number ^ 0xFF):
            return False
        if event.index == hidpp.CONNECTION:
            return not event.data[0] & 0x40  # 0x40: Verbindung verloren
        return unit.device.feature_of(event) == hidpp.WIRELESS_STATUS

    def _look_again(self, unit: Unit) -> None:
        """Übernimmt, was am Gerät selbst umgestellt wurde."""
        device, state = unit.device, self.devices[unit.id]
        caps, fresh = state["caps"], {}
        if "brightness" in caps:
            fresh["brightness"] = self._part(unit, device.brightness, default=state["settings"]["brightness"])
        if "rates" in caps:
            fresh["rate"] = 1000 // (self._part(unit, device.report_rate) or 1000 // state["settings"]["rate"])
        if "onboard" in caps:
            fresh["onboard"] = self._part(unit, device.onboard_profile, default=state["settings"]["onboard"])
        self._read_controls(unit, fresh)
        if any(state["settings"].get(key) != value for key, value in fresh.items()):
            state["settings"].update(fresh)
            if "brightness" in fresh and self._config(unit).get("brightness", fresh["brightness"]) != fresh["brightness"]:
                self._config(unit)["brightness"] = fresh["brightness"]  # am Gerät selbst umgestellt
                self.manager.save()
            self.publish(unit.id, online=True)

    def _count_g_keys(self, unit: Unit) -> int:
        if hidpp.G_KEYS not in unit.device.features:
            return 0
        return {"g915": 5, "g915-tkl": 12}.get(unit.model) or unit.device.call(hidpp.G_KEYS, 0)[0]

    def _remember_ids(self, unit: Unit) -> None:
        """Merkt sich, dass die Produkt-IDs für Kabel, Funk und Bluetooth zum selben Gerät gehören."""
        aliases = self.manager.config.data["aliases"]
        new = {f"{pid:04x}": unit.id for pid in unit.device.product_ids() if f"{pid:04x}" not in aliases}
        if new:
            aliases.update(new)
            self.manager.save()

    def _own_id(self, unit: Unit) -> None:
        """Trennt zwei gleiche Geräte an verschiedenen Empfängern."""
        serial, old = self._part(unit, unit.device.serial), unit.id
        if not serial:
            return
        unit.id = self.manager.claim(self, old, serial, self.devices[old]["link"])
        if unit.id != old:
            unit.twin = f" ({unit.id.rsplit('-b', 1)[1]})"
            state = self.devices.pop(old)
            self.devices[unit.id] = {**state, "id": unit.id, "name": state["name"] + unit.twin}

    def _read_controls(self, unit: Unit, settings: dict, group: str = "") -> None:
        """Wer nicht antwortet, behält seinen alten Wert."""
        for control in unit.controls.values():
            if group in ("", control.group) and (value := self._part(unit, control.read)) is not None:
                settings[control.key] = value

    # ---- App-Steuerung ----

    def _config(self, unit: Unit) -> dict:
        return self.manager.config.device(unit.id)

    def _light(self, unit: Unit) -> dict:
        return {**LIGHT_DEFAULTS, **self._config(unit).get("lighting", {})}

    def _g_keys(self, unit: Unit) -> dict:
        return {**GKEY_DEFAULTS, **self._config(unit).get("g_keys", {})}

    def _restore(self, unit: Unit) -> None:
        """Stellt nach dem Verbinden her, was in DesktopManager eingestellt ist."""
        light, g_keys = self._light(unit), self._g_keys(unit)
        caps = self.devices[unit.id]["caps"]
        if self._hosted(unit):
            self._part(unit, unit.device.set_host_mode, True)
        self._apply_controls(unit)
        if "brightness" in self._config(unit) and "brightness" in caps and time.monotonic() < self.manager.resumed_at + RESUME_TIME:
            self._part(unit, self._set_brightness, unit, self._config(unit)["brightness"])
        if "disabled_keys" in self._config(unit) and caps.get("disable_keys"):
            self._part(unit, unit.device.set_disabled_keys, self._config(unit)["disabled_keys"])
        if g_keys["enabled"] and caps["g_keys"]:
            self._part(unit, unit.device.divert_g_keys, True)
            self._part(unit, self._layer, unit, g_keys["layer"])
        if caps.get("leds") and self.manager.studio.covers(unit.id):
            unit.owed = True
        elif light["source"] == "app" and caps["effects"]:
            self._part(unit, self._light_up, unit, light)
            unit.owed = False
        elif unit.owed:
            unit.lighting.controlled, unit.owed = True, False
            self._give_back(unit)
        self._publish_config(unit)

    @staticmethod
    def _light_up(unit: Unit, light: dict) -> None:
        unit.lighting.take_control()
        unit.lighting.show(light)

    def _apply_controls(self, unit: Unit) -> None:
        """Viele Geräte vergessen ihre Einstellungen beim Ausschalten. Gesetzt wird nur, was hier gewählt wurde."""
        saved, settings = self._config(unit).get("controls", {}), self.devices[unit.id]["settings"]
        for key, control in unit.controls.items():
            if key not in saved or (control.direct and not self._may_set(unit)):
                continue
            try:
                value, now = control.clean(saved[key]), control.read()  # im Host-Modus gilt oft ein anderer Wert als im Profil
                if value != now:
                    control.write(value)
                    now = control.read()
                settings[key] = now
            except (hidpp.HidppError, ValueError, IndexError) as error:
                log.warning("%s %s nicht wiederhergestellt: %s", unit.id, key, error)
        if "rate" in self._config(unit) and "rates" in self.devices[unit.id]["caps"] and self._may_set(unit):
            self._part(unit, self._set_rate, unit, self._config(unit)["rate"])

    def _set_brightness(self, unit: Unit, value: int) -> None:
        state = self.devices[unit.id]
        low, high = state["caps"]["brightness"]
        unit.device.set_brightness(max(low, min(high, int(value))))
        state["settings"]["brightness"] = unit.device.brightness()

    def _set_rate(self, unit: Unit, rate: int) -> None:
        unit.device.set_report_rate(1000 // rate)
        self.devices[unit.id]["settings"]["rate"] = 1000 // max(1, unit.device.report_rate())

    def _hosted(self, unit: Unit) -> bool:
        """Steuert DesktopManager das Gerät statt des Profils in seinem Speicher?"""
        config, caps = self._config(unit), self.devices[unit.id]["caps"]
        light = unit.lighting.host_mode and bool(caps.get("effects")) and self._light(unit)["source"] == "app"
        return bool(config.get("direct")) or light or (unit.live and unit.lighting.host_mode) or (self._g_keys(unit)["enabled"] and bool(caps.get("g_keys")))

    def _may_set(self, unit: Unit) -> bool:
        return hidpp.ONBOARD not in unit.device.features or self._hosted(unit)

    def _publish_config(self, unit: Unit) -> None:
        self.devices[unit.id]["settings"].update(self._app_settings(unit))
        self.publish(unit.id)

    def _app_settings(self, unit: Unit) -> dict:
        """Was DesktopManager steuert und deshalb nicht aus dem Gerät gelesen wird."""
        return {
            "lighting": self._light(unit), "g_keys": self._g_keys(unit),
            "disabled_keys": self._config(unit).get("disabled_keys", []), "direct": self._hosted(unit),
        }

    def _give_back(self, unit: Unit) -> None:
        """Gibt das Gerät an sein eigenes Profil zurück, sobald die App nichts mehr steuert."""
        if self._light(unit)["source"] != "app" and not unit.live:
            unit.lighting.release()
        if not self._g_keys(unit)["enabled"] and hidpp.G_KEYS in unit.device.features:
            unit.device.divert_g_keys(False)
        if not self._hosted(unit):
            self._to_memory(unit)

    def _layer(self, unit: Unit, layer: int) -> None:
        if hidpp.M_KEYS in unit.device.features:
            unit.device.light_m_key(layer)

    # ---- Meldungen ----

    def _event(self, unit: Unit, event: hidpp.Event) -> None:
        if event.index == hidpp.CONNECTION:
            pid = int.from_bytes(event.data[1:3], "little")
            if self.receiver and not self.children and pid not in (0, unit.pid):
                self._look()  # auf diesem Platz sitzt jetzt ein anderes Gerät
            unit.ready, unit.next_check = False, 0
            return
        feature = unit.device.feature_of(event)
        if feature == hidpp.WIRELESS_STATUS:
            unit.ready, unit.next_check = False, 0
        elif feature in BATTERY_EVENTS and event.function == 0:
            parse = BATTERY_EVENTS[feature]
            self.publish(unit.id, online=True, battery=self._battery(unit, parse(event.data)))
        elif event.function in SETTING_EVENTS.get(feature, ()):
            unit.look_at = time.monotonic() + 0.15
        elif feature == hidpp.G_KEYS and event.function == 0:
            mask = int.from_bytes(event.data[:4], "little")
            fresh, unit.pressed = mask & ~unit.pressed, mask
            for number in range(32):
                if fresh >> number & 1:
                    self._g_key(unit, number + 1)
        elif feature == hidpp.M_KEYS and event.function == 0:
            layer = next((i for i in range(3) if event.data[0] >> i & 1), None)
            if layer is not None and self._g_keys(unit)["enabled"]:
                self._set_layer(unit, layer)
        elif feature == hidpp.RGB_EFFECTS and event.function == 1:
            self._activity(unit, event.data[0] != 0)

    def _g_key(self, unit: Unit, number: int) -> None:
        g_keys = self._g_keys(unit)
        action = g_keys["map"].get(str(g_keys["layer"]), {}).get(str(number))
        if action:
            self.manager.trigger(unit.id, action)

    def _set_layer(self, unit: Unit, layer: int) -> None:
        self._config(unit)["g_keys"] = {**self._g_keys(unit), "layer": layer}
        self.manager.save()
        self._layer(unit, layer)
        self._publish_config(unit)

    def _activity(self, unit: Unit, active: bool) -> None:
        light = self._light(unit)
        if light["source"] != "app" and not unit.live:
            return
        if active:
            unit.dim_at = None
            if unit.dimmed:
                unit.dimmed = False
                if unit.live:
                    unit.live = False
                    self.draw(unit.id, self.latest.get((unit.id, "light")))
                else:
                    unit.lighting.show(light)
        elif light["idle_minutes"] and not unit.dimmed:
            unit.dim_at = time.monotonic() + 60 * light["idle_minutes"]

    # ---- Aufträge ----

    def handle(self, device_id: str, key: str, value) -> None:
        unit = next((u for u in self.units.values() if u.id == device_id), None)
        if unit is None or not unit.ready:
            raise hidpp.Unreachable()
        device, settings = unit.device, self.devices[device_id]["settings"]
        if key == "lighting":
            self._config(unit)["lighting"] = value
            if unit.dimmed and unit.live:
                self._activity(unit, True)
            unit.dim_at, unit.dimmed = None, False
            if unit.live:
                pass  # gilt, sobald das Lichtstudio aus ist
            elif self._light(unit)["source"] == "app":
                if not unit.lighting.controlled:
                    unit.lighting.take_control()
                unit.lighting.show(self._light(unit))
            else:
                self._give_back(unit)
        elif key == "g_keys":
            before = self._g_keys(unit)
            self._config(unit)["g_keys"] = value
            now = self._g_keys(unit)
            if now["enabled"] and not before["enabled"]:
                device.set_host_mode(True)
                device.divert_g_keys(True)
                self._layer(unit, now["layer"])
            elif before["enabled"] and not now["enabled"]:
                self._give_back(unit)
            elif now["layer"] != before["layer"]:
                self._layer(unit, now["layer"])
        elif key == "disabled_keys":
            device.set_disabled_keys([int(u) for u in value])
            self._config(unit)["disabled_keys"] = value
        elif key == "brightness":
            self._set_brightness(unit, value)
            self._config(unit)["brightness"] = settings["brightness"]
        elif key == "direct":
            self._config(unit)["direct"] = bool(value)
            if self._hosted(unit):
                device.set_host_mode(True)
            else:
                self._to_memory(unit)
            self._apply_controls(unit)
            self._read_controls(unit, settings)
        elif key in unit.controls:
            control = unit.controls[key]
            if control.direct and not self._may_set(unit):
                raise ValueError("Dafür muss zuerst DesktopManager statt des Gerätespeichers steuern.")
            value = control.clean(value)
            control.write(value)
            saved = self._config(unit).setdefault("controls", {})
            saved[key] = value
            if key == "dpi":
                saved.pop("dpi_y", None)
            self._read_controls(unit, settings, control.group)  # Manche hängen zusammen, etwa Helligkeit und Betriebsart
        elif key == "rate":
            if not device.host_mode():
                raise ValueError("Die Abtastrate lässt sich nur ändern, wenn DesktopManager Licht oder G-Tasten steuert.")
            self._set_rate(unit, int(value))
            self._config(unit)["rate"] = int(value)
        elif key == "onboard":
            device.set_onboard_profile(int(value))
            settings["onboard"] = device.onboard_profile()
        elif key == "profile":
            self._profile_job(unit, value)
        elif key == "host":
            device.switch_host(int(value))
        else:
            raise ValueError(f"Unbekannte Einstellung: {key}")
        if not self.live:
            self.manager.save()
        self._publish_config(unit)

    # ---- Lichtstudio ----

    def _leds(self, unit: Unit, name: str, kind: str) -> dict | None:
        lighting, keyboard = unit.lighting, kind == "keyboard"
        if hidpp.PER_KEY in unit.device.features and (keyboard or lighting.single):
            if not keyboard:
                return studio.around(kind, [studio.EXTRA + zone for zone in sorted(lighting.single)])
            form = art.of("logitech", "keyboard", name)
            return studio.public(studio.key_leds("tkl" if form == "full" and lighting.tkl else form, lighting.key_zones), "keys")
        zones = [studio.EXTRA + zone.index for zone in lighting.zones if 0x01 in zone.effects]
        return studio.around(kind, zones, 10) if zones else None

    def draw(self, device_id: str, colors: dict[int, tuple[int, int, int]] | None) -> None:
        unit = next((u for u in self.units.values() if u.id == device_id), None)
        if unit is None or not unit.ready:
            return
        if colors is None:
            if unit.live or unit.owed:
                unit.live, unit.dimmed, unit.dim_at = False, False, None
                self._guard(unit, self._end_studio, unit)
        elif not unit.dimmed:
            if self.again:
                unit.lighting.shown = {}
            self._guard(unit, self._paint, unit, colors)

    def _paint(self, unit: Unit, colors: dict[int, tuple[int, int, int]]) -> None:
        if not unit.live:
            unit.owed = True
            unit.lighting.take_control()
            unit.lighting.start_frames()
            unit.live = True
        unit.lighting.frame(colors)

    def _end_studio(self, unit: Unit) -> None:
        self._part(unit, unit.lighting.clear)  # sonst bleibt das letzte Bild stehen
        if self._light(unit)["source"] == "app":
            if not unit.lighting.controlled:
                unit.lighting.take_control()
            unit.lighting.show(self._light(unit))
        else:
            unit.lighting.controlled = True
            self._give_back(unit)
        unit.owed = False
        self._publish_config(unit)

    def finish(self) -> None:
        if not self.manager.config.data["release_on_quit"]:
            for unit in self.units.values():
                if unit.ready and unit.owed:
                    unit.live = False
                    self._guard(unit, self._end_studio, unit)
            return
        for unit in self.units.values():
            if not unit.ready:
                continue
            try:
                if unit.lighting.controlled:
                    self._part(unit, unit.lighting.release)
                if self._g_keys(unit)["enabled"]:
                    self._part(unit, unit.device.divert_g_keys, False)
                if self._hosted(unit):
                    self._part(unit, self._to_memory, unit)
            except hidpp.Unreachable:
                pass


def brand(name: str) -> str:
    """Gerätenamen einheitlich mit Marke, ohne sie doppelt zu nennen."""
    name = name.strip()
    return name if not name or "logi" in name.lower() else f"Logitech {name}"


def logitech_id(config, pid: int) -> str:
    return config.data["aliases"].get(f"{pid:04x}") or f"logitech-{G915_IDS.get(pid, f'{pid:04x}')}"


def razer_id(battery) -> str:
    """Über Bluetooth hat dieselbe Maus eine andere Produkt-ID als am Kabel. Leer bei anderen Marken und Modellen"""
    from .razer_ble import MODELS  # importiert dieses Modul

    model = MODELS.get(battery.pid) if battery.vendor == "razer" and battery.bluetooth else None
    return f"razer-{slug(model.name)}" if model else ""


def kind_of(node: HidNode) -> str:
    name = node.name.lower()
    for word, kind in (("keyboard", "keyboard"), ("mouse", "mouse"), ("headset", "headset"), ("touchpad", "touchpad")):
        if word in name:
            return kind
    usages = {c.usage for c in node.collections if c.page == 1}
    return "mouse" if 2 in usages else "keyboard" if 6 in usages else "other"
