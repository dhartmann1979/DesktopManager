"""Findet Geräte, führt die Zustände aller Verbindungen zusammen und verteilt Aufträge."""

from __future__ import annotations

import copy
import itertools
import json
import logging
import math
import os
import threading
import time
from collections.abc import Callable

from . import art, audio, brands, gamepads, games, notebook, openrgb, power, razer_ble, studio
from .actions import VirtualKeyboard, key_codes, run_command
from .config import FIRST_PRESET, Config, History
from .factory import create_worker, passive_states
from .hid import WINDOWS, HidNode, enumerate_nodes
from .keys import MEDIA
from .wake import Uevents, Wake
from .workers import Worker, logitech_id, razer_id

log = logging.getLogger(__name__)

SCAN_INTERVAL = 3
QUIET_INTERVAL = 60  # wenn der Kernel das Ein- und Ausstecken meldet
PLUG_INTERVAL = 0.4  # sonst fällt es so schnell auf
SYSTEM_INTERVAL, IDLE_SYSTEM_INTERVAL = 30, 300  # Akkustände von Linux: kurz nach dem Verbinden und bei offenem Fenster, sonst
SLEPT_INTERVAL = 5  # so schnell fällt auf, dass der Rechner aus dem Ruhezustand zurück ist
CONNECT_TIME = 120  # so lange nach dem Verbinden kann ein Bluetooth-Gerät seinen Akkustand nachreichen
MOUSE_KEYS = ("rate", "rate_link", "lift", "motion_sync", "debounce_down", "debounce_up", "sleep", "angle_snap", "ripple", "angle",
              "glass", "battery_light", "radio_boost", "key_scan", "buttons")


def mouse_preset(settings: dict) -> dict:
    """Alles, was sich von einer Maus auf dieselbe Maus zurückspielen lässt."""
    preset = {key: settings[key] for key in MOUSE_KEYS if key in settings}
    preset["dpi"] = {key: settings[key] for key in ("stages", "stage_count", "stage")}
    return preset


class Manager:
    """``changed(liste)`` und ``message(gerät, einstellung, text)`` werden aus Hintergrund-Threads aufgerufen."""

    def __init__(self, config: Config, history: History, *, scan: Callable[[], list[HidNode]] = enumerate_nodes,
                 system: bool = True, changed: Callable = lambda devices: None,
                 message: Callable = lambda device_id, key, text: None):
        self.config, self.history = config, history
        self.scan_nodes, self.use_system = scan, system
        self.changed, self.message = changed, message
        self.workers: dict[tuple, Worker] = {}
        self.states: dict[Worker, dict[str, dict]] = {}
        self.nodes: list[HidNode] = []  # Ergebnis der letzten Suche
        self.passive: list[dict] = []
        self.system: list[power.SystemBattery] = []
        self._bluetooth: list[power.SystemBattery] = []
        self.keyboard = VirtualKeyboard()
        self._lock = threading.RLock()
        self.audio = audio.Audio(config, self._announce, self.report) if system else None
        self.notebook = notebook.Notebook(config, self._announce, self.report, lambda: bool(self.watched)) if system else None
        self.gamepads = gamepads.Gamepads(config, self._announce, self.report, lambda: bool(self.watched)) if system else None
        self._pad_keys: dict[str, str] = {}  # Gerät in der Liste und sein Spielgerät
        self._built: set[str] = set()  # Kennungen der eingebauten Geräte
        self._audio_keys: dict[str, str] = {}  # Gerät und sein Headset im Soundserver
        self.openrgb = openrgb.OpenRGB(self._announce, self.report, lambda: bool(self.watched)) if system else None
        self._light_keys: dict[str, str] = {}  # Gerät und sein Licht in OpenRGB
        self._places: dict[str, tuple[int, int]] = {}  # hidraw-Knoten mit Hersteller und Produkt
        self._slept = _slept()
        self.resumed_at = -math.inf  # Ende des letzten Ruhezustands
        self._claims: dict[Worker, dict[str, tuple[str, str]]] = {}  # Gerät mit Nummer des Exemplars und Verbindung
        self._unsaved = False
        self._found: set[tuple] = set()  # Knoten der letzten Suche
        self._wake = Wake()
        self._watched, self.watched_at = "", 0.0
        self._stopping = False
        self._held = 0  # Hersteller, dessen Geräte gerade ein Firmware-Update bekommen
        self._next_scan = 0.0
        self._last_system = -math.inf
        self._connected = -math.inf  # letzte Meldung über eine Bluetooth-Verbindung
        self._power_changed = False
        self.uevents: Uevents | None = None
        self._thread = threading.Thread(target=self._run, name="geräte", daemon=True)
        self.snapshot: list[dict] = []  # zuletzt gemeldete Geräte
        self.studio = studio.Studio(self)
        config.data["games"] = games.clean(config.data.get("games"))
        self.games = games.Games(config.data["games"], lambda: self.snapshot, demo=not system)
        self.games.wake = self.studio.wake
        if self.openrgb:
            self.openrgb.own = lambda: self.games.serves("openrgb")

    @property
    def watched(self) -> str:
        """Gerät, dessen Seite offen ist; "*": Übersicht; leer: Fenster zu"""
        return self._watched

    @watched.setter
    def watched(self, device_id: str) -> None:
        self._watched, self.watched_at = device_id, time.monotonic()
        self._wake.set()
        if self.notebook and device_id:
            self.notebook.look()
        if self.gamepads and device_id:
            self.gamepads.look()
        with self._lock:
            for worker in self.workers.values():
                worker.wake.set()

    def start(self) -> None:
        self._thread.start()
        if self.use_system:
            self.games.apply()
        self.studio.start()
        if self.audio:
            self.audio.start()
        if self.notebook:
            self.notebook.start()
        if self.gamepads:
            self.gamepads.start()
        if self.openrgb:
            self.openrgb.start()

    def stop(self) -> None:
        self._stopping = True
        self.games.stop()
        self.studio.stop()
        self._wake.set()
        if self.audio:
            self.audio.stop()
        if self.notebook:
            self.notebook.stop()
        if self.gamepads:
            self.gamepads.stop()
        if self.openrgb:
            self.openrgb.stop()
            if self.openrgb.is_alive():
                self.openrgb.join(timeout=2)
        if self._thread.is_alive():
            self._thread.join(timeout=6)
        workers = list(self.workers.values())
        for worker in workers:
            worker.stop()
        for worker in workers:
            if worker.is_alive():
                worker.join(timeout=worker.grace)
        self.keyboard.close()
        self.save()

    def _run(self) -> None:
        if self.use_system:
            try:
                self.uevents = Uevents()
            except OSError as error:
                log.info("Keine Meldungen vom Kernel: %s", error)
        while not self._stopping:
            self._next_scan = time.monotonic() + (QUIET_INTERVAL if self.uevents else SCAN_INTERVAL)
            try:
                self.scan()
            except Exception:
                log.exception("Gerätesuche")
                self._wake.wait(SCAN_INTERVAL)
            self._rest()

    def _rest(self) -> None:
        """Schläft bis zur nächsten Suche. Den Anstoß gibt der Kernel; ohne ihn wird nach neuen Knoten gesehen."""
        seen, told = _plugged(), False
        while not self._stopping and (left := min(self._next_scan, self._system_due()) - time.monotonic()) > 0:
            if _slept() > self._slept + 1:
                return
            left = min(left, SLEPT_INTERVAL)
            if self.uevents is None:
                self._wake.wait(min(left, PLUG_INTERVAL))
                if _plugged() != seen:
                    return
            elif not self._wake.wait(left, self.uevents) and (news := self.uevents.read()):
                told = True
                self._heard(news)
        if self.uevents and not told and _plugged() != seen and not self.uevents.read():
            log.info("Der Kernel meldet hier keine Geräte")  # etwa in einem Container
            self.uevents = None

    def _heard(self, news: dict[str, float]) -> None:
        now = time.monotonic()
        if "power" in news:
            self._power_changed = True
        if "bluetooth" in news:
            self._connected, self._last_system = now, now - SYSTEM_INTERVAL + 5  # BlueZ braucht einen Moment
        if self.gamepads and (delays := [news[kind] for kind in ("input", "power") if kind in news]):
            self.gamepads.look(min(delays))
        self._scan_in(min(news.get("hidraw", math.inf), news.get("power", math.inf)))

    def _scan_in(self, seconds: float) -> None:
        self._next_scan = min(self._next_scan, time.monotonic() + seconds)

    def _system_due(self) -> float:
        if not self.use_system:
            return math.inf
        often = self.watched or time.monotonic() < self._connected + CONNECT_TIME
        return self._last_system + (SYSTEM_INTERVAL if often else IDLE_SYSTEM_INTERVAL)

    def rescan(self) -> None:
        """Sucht sofort neu statt erst nach der üblichen Pause."""
        self._last_system = -math.inf
        self._next_scan = 0
        self._wake.set()

    def readable_nodes(self) -> list:
        """Alle Knoten, außer denen eines Herstellers, der gerade ein Firmware-Update bekommt"""
        return [n for n in self.scan_nodes() if n.vid != self._held]

    def scan(self) -> None:
        nodes = self.readable_nodes()
        self.nodes = nodes
        self._places = {n.path: (n.vid, n.pid) for n in nodes}
        current = {}
        for node in nodes:
            children = [n.key for n in nodes if n.behind_receiver and n.phys.startswith(node.phys + ":")]
            current[(node.key, *children)] = node
        old = []
        slept = _slept()
        if slept > self._slept + 1:
            with self._lock:
                awake = list(self.workers.values())
            self.resumed_at = time.monotonic()
            for worker in awake:
                worker.resumed()
                worker.wake.set()
            self._last_system = -math.inf
        self._slept = slept
        if set(current) != self._found:
            self._found, self._last_system = set(current), -math.inf  # sonst bliebe ein abgezogenes Gerät als Systemakku stehen
        with self._lock:
            # Auch Knoten ohne Zugriff noch einmal versuchen, sobald die udev-Regel greift
            allowed = [k for k, w in self.workers.items() if not w.is_alive() and (WINDOWS or os.access(w.node.path, os.R_OK | os.W_OK))]
            for key in [k for k in self.workers if k not in current or k in allowed]:
                worker = self.workers.pop(key)
                worker.stop()
                self.states.pop(worker, None)
                old.append(worker)
            fresh = [(key, node) for key, node in current.items() if key not in self.workers]
        for worker in old:  # gibt erst noch das Licht ab, sonst träfe das den Nachfolger am selben Knoten
            worker.join(timeout=3)
        for key, node in fresh:
            if worker := create_worker(self, node, nodes):
                with self._lock:
                    if node.vid == self._held:  # während der Suche begann ein Firmware-Update
                        continue
                    self.workers[key] = worker
                    self.states[worker] = {}
                    worker.start()
                self._scan_in(SCAN_INTERVAL)
        if any(not w.is_alive() for w in list(self.workers.values())):
            self._scan_in(SCAN_INTERVAL)  # Es fehlt der Zugriff, oder der Knoten ließ sich nicht öffnen
        self.passive = passive_states(nodes, self._served(current))
        due = time.monotonic() >= self._system_due()
        if due or self._power_changed:
            self._power_changed = False
            if due:
                self._last_system = time.monotonic()
                self._bluetooth = power.bluetooth_batteries()
            batteries = power.kernel_batteries()
            names = {b.name for b in batteries}
            self.system = batteries + [b for b in self._bluetooth if b.name not in names]
        self._announce()

    def hold(self, vid: int) -> None:
        """Lässt alle Geräte eines Herstellers los, damit niemand ein Firmware-Update stört. 0 hebt es auf."""
        with self._lock:
            self._held = vid
            stopped = [self.workers.pop(key) for key, w in list(self.workers.items()) if vid and w.node.vid == vid]
        for worker in stopped:
            worker.stop()
        for worker in stopped:
            worker.join(timeout=max(10, worker.grace))
            with self._lock:
                self.states.pop(worker, None)
        self.rescan()

    def receivers(self) -> list[dict]:
        """Funk-Empfänger, die gerade stecken"""
        with self._lock:
            workers = list(self.workers.values())
        found = {}
        for worker in workers:
            if info := worker.receiver_info():
                found.setdefault(info["usb"], info | {"name": brands.spell(info["vendor"], info["name"])})
        return list(found.values())

    def _served(self, current: dict[tuple, HidNode]) -> set[tuple[int, int]]:
        """Produkt-IDs, um die sich ein Worker kümmert."""
        with self._lock:
            return {(node.vid, node.pid) for key, node in current.items() if key in self.workers}

    # ---- Rückrufe der Worker ----

    def update(self, worker: Worker, state: dict) -> None:
        with self._lock:
            if worker not in self.states:
                return
            before = self.states[worker].get(state["id"])
            self.states[worker][state["id"]] = state
        if before is None or _shown(before) != _shown(state):
            self._announce()

    def claim(self, worker: Worker, device_id: str, serial: str, link: str) -> str:
        """Kennung für genau dieses Exemplar. Ein zweites desselben Modells an einem anderen Empfänger bekommt eine eigene.

        Dasselbe Gerät am Kabel und am Empfänger bleibt eines. Einmal vergebene Kennungen gelten auch nach einem Neustart.
        """
        with self._lock:
            units, chosen = self.config.data["units"], device_id
            if units.get(serial, "").startswith(f"{device_id}-b"):
                chosen = units[serial]
            elif any(w is not worker and device_id in held and held[device_id][0] != serial and held[device_id][1] == link
                     for w, held in self._claims.items()):
                chosen = next(name for n in itertools.count(2) if (name := f"{device_id}-b{n}") not in units.values())
                units[serial] = chosen
                devices = self.config.data["devices"]
                # Bisher galt für beide dasselbe. Sicherungen aus dem Speicher des ersten Geräts gehören aber nicht zum zweiten
                devices[chosen] = {k: copy.deepcopy(v) for k, v in devices.get(device_id, {}).items() if k not in ("profiles", "profile_write")}
            self._claims.setdefault(worker, {})[chosen] = serial, link
            if chosen != device_id and worker in self.states:
                self.states[worker].pop(device_id, None)
                self.save()
            return chosen

    def changed_by(self, worker: Worker, device_id: str) -> None:
        """Dasselbe Gerät kann zugleich am Kabel und am Empfänger hängen. Der andere Thread muss dann neu lesen."""
        with self._lock:
            others = [w for w, states in self.states.items() if w is not worker and device_id in states]
        for other in others:
            other.outdated()
            other.wake.set()

    def report(self, device_id: str, key: str, text: str) -> None:
        self.message(device_id, key, text)

    def worker_gone(self, worker: Worker) -> None:
        """Abgebrochene Worker verschwinden; die nächste Suche startet sie neu, falls der Knoten noch da ist."""
        with self._lock:
            for key in [k for k, w in self.workers.items() if w is worker]:
                del self.workers[key]
                self._scan_in(SCAN_INTERVAL)
                self._wake.set()
            self.states.pop(worker, None)
            self._claims.pop(worker, None)
        self._announce()

    def backup(self, device_id: str, settings: dict) -> None:
        """Hebt den Zustand vor der allerersten Änderung auf."""
        presets = self.config.data["presets"].setdefault(device_id, {})
        if FIRST_PRESET not in presets:
            presets[FIRST_PRESET] = mouse_preset(settings)
            self.save()

    def save(self) -> None:
        with self._lock:
            try:
                self.config.save()
                self._unsaved = False
            except OSError as error:
                log.error("Einstellungen nicht gespeichert: %s", error)
                if not self._unsaved:
                    self._unsaved = True
                    self.report("", "", f"Einstellungen nicht gespeichert: {error.strerror}")

    # ---- Zustand ----

    def devices(self) -> list[dict]:
        merged: dict[str, dict] = {}
        with self._lock:
            for states in self.states.values():
                for state in states.values():
                    known = merged.get(state["id"])
                    if known is None or _rank(state) > _rank(known):
                        merged[state["id"]] = dict(state)
            for state in self.passive:
                merged.setdefault(state["id"], dict(state))
            pads = self.gamepads.pads if self.gamepads else []
            for battery in self.system:
                if any((pad.device.pid, pad.vendor) == (battery.pid, battery.vendor) for pad in pads):
                    continue  # sein Stand kommt schon mit dem Spielgerät
                _merge_system(merged, battery, logitech_id(self.config, battery.pid) if battery.vendor == "logitech" else razer_id(battery))
            if self.openrgb:
                served: dict[tuple[int, int], set[str]] = {}
                for worker, states in self.states.items():
                    served.setdefault((worker.node.vid, worker.node.pid), set()).update(states)
                self._light_keys = openrgb.merge(merged, self.openrgb.lights, self._places, served, _model)
            if self.audio:
                self._audio_keys = audio.merge(merged, self.audio.headsets, _model)
            self._pad_keys = gamepads.merge(merged, pads)
            self._built = notebook.merge(merged, self.notebook.devices) if self.notebook else set()
            for state in merged.values():
                state["name"] = brands.spell(state["vendor"], state["name"])
                if state["battery"] and state["online"] and "level" not in state["battery"]:
                    self.history.add(state["id"], state["battery"]["percent"], state["battery"]["charging"])
                form = state.get("art") or art.of(state["vendor"], state["kind"], state["name"])
                state["art"] = "tkl" if form == "full" and state["caps"].get("tkl") else form
                state["hours_left"] = self.history.hours_left(state["id"])
                if state["caps"].get("leds"):
                    state["caps"] = {**state["caps"], "leds": studio.settle(state["caps"]["leds"], state["kind"], state["art"])}
        return sorted(merged.values(), key=lambda s: (s["id"] in self._built, not s["configurable"] and s["access"], s["vendor"] != "rapoo", s["name"]))

    def _announce(self) -> None:
        if not self._stopping:
            self.snapshot = self.devices()
            self.changed(self.snapshot)

    # ---- Aufträge ----

    def submit(self, device_id: str, key: str, value, *, live: bool = False) -> None:
        self.watched_at = time.monotonic()
        if device_id in self._built:
            self.notebook.submit(device_id, key, value, live)
            return
        if key.startswith("pad_") and device_id in self._pad_keys:
            self.gamepads.submit(self._pad_keys[device_id], key, value, live)
            return
        if key.startswith("audio_") and device_id in self._audio_keys:
            self.audio.submit(self._audio_keys[device_id], device_id, key, value, live)
            return
        if key.startswith("rgb_") and device_id in self._light_keys:
            self.openrgb.submit(self._light_keys[device_id], device_id, key, value)
            return
        if (key, value) == ("side_wheel", "cancel"):  # Seit dem Start kann ein Kabel dazugekommen sein
            with self._lock:
                owners = [worker for worker, states in self.states.items() if device_id in states]
            for worker in owners:
                worker.submit(device_id, key, value)
            return
        if worker := self._owner(device_id):
            worker.submit(device_id, key, value, live)
        else:
            self.report(device_id, key, "Das Gerät ist nicht verbunden.")

    def _owner(self, device_id: str) -> Worker | None:
        with self._lock:
            owners = [(w, s[device_id]) for w, s in self.states.items() if device_id in s]
        return max(owners, key=lambda owner: _rank(owner[1]))[0] if owners else None

    def show_frame(self, device_id: str, colors: dict | None) -> None:
        if device_id in self._light_keys and self.openrgb:
            self.openrgb.show_frame(self._light_keys[device_id], colors)
        elif worker := self._owner(device_id):
            worker.show_frame(device_id, colors)

    def show_screen(self, device_id: str, rows: bytes | None) -> None:
        if worker := self._owner(device_id):
            worker.show_screen(device_id, rows)

    def trigger(self, device_id: str, action: dict) -> None:
        """Führt die Aktion einer G-Taste aus."""
        try:
            match action["type"]:
                case "keys":
                    self.keyboard.tap(key_codes(action.get("mods", 0), action.get("usage", 0)))
                case "media":
                    self.keyboard.tap([MEDIA[action["name"]][2]])
                case "command":
                    run_command(action["command"])
                case "dpi":
                    self._next_stage()
                case "light":
                    self.toggle_light(device_id)
        except PermissionError:
            self.report(device_id, "g_keys", "Für Tastenkürzel fehlt noch eine Freigabe. Du findest sie auf der Seite „G-Tasten“.")
        except (OSError, ValueError, KeyError) as error:
            self.report(device_id, "g_keys", f"Aktion fehlgeschlagen: {error}")

    def _next_stage(self) -> None:
        for state in sorted(self.devices(), key=lambda s: not s["online"]):
            settings = state["settings"]
            if state["configurable"] and "stages" in settings:
                self.submit(state["id"], "stage", (settings["stage"] + 1) % settings["stage_count"])
                return

    def toggle_light(self, device_id: str) -> None:
        """Schaltet das Licht aus und beim nächsten Mal den vorigen Effekt wieder ein."""
        state = next((s for s in self.devices() if s["id"] == device_id), None)
        light = dict((state or {}).get("settings", {}).get("lighting") or {})
        skip = self.studio.config["skip"]
        if state and state["caps"].get("switch"):
            painted = self.studio.covers(device_id)
            if off := painted or not state["settings"]["dark"]:
                back = False
            else:
                before = self.config.device(device_id).get("memory", {}).get("before_off") or light.get("before_off") or {}
                back = before.get("studio", False)
            self.submit(device_id, "dark", {"off": off, "studio": painted})
            if painted or back:
                self.studio.change({"skip": [d for d in skip if d != device_id] + [device_id] * painted})
            return
        if not light:
            return
        painted = bool(state["caps"].get("leds")) and self.studio.covers(device_id)
        own = {"zones": light["zones"]} if light.get("zones") else {}  # sonst leuchten Zonen mit eigener Wahl weiter
        if not state["caps"].get("effects"):  # leuchtet nur über das Lichtstudio anders
            self.studio.change({"skip": [*skip, device_id] if painted else [d for d in skip if d != device_id]})
            return
        if painted:
            light["before_off"] = {"source": light["source"], "effect": light["effect"], "studio": True} | own
            light.update(source="app", effect="off", **{key: {} for key in own})
            self.submit(device_id, "lighting", light)
            self.studio.change({"skip": [*skip, device_id]})
            return
        if light["source"] == "app" and light["effect"] == "off":
            previous = light.pop("before_off", {"source": "app", "effect": "static"})
            if previous.pop("studio", False):
                self.studio.change({"skip": [d for d in skip if d != device_id]})
            light.update(previous)
            if state["vendor"] == "razer":  # hat kein eigenes Profil, zu dem es zurückkehren könnte
                light["source"] = "app"
        else:
            light["before_off"] = {"source": light["source"], "effect": light["effect"]} | own
            light.update(source="app", effect="off", **{key: {} for key in own})
        self.submit(device_id, "lighting", light)

    def wake_light(self, device_id: str) -> None:
        """Wieder im Lichtstudio: Hatte ``toggle_light`` das Licht ausgeschaltet, gilt danach wieder die Wahl davor."""
        state = next((s for s in self.devices() if s["id"] == device_id), None)
        light = dict((state or {}).get("settings", {}).get("lighting") or {})
        previous = dict(light.pop("before_off", None) or {})
        if state and state["caps"].get("switch") and state["settings"]["dark"]:
            self.submit(device_id, "dark", {"off": False})
            return
        if light.get("effect") == "off" and previous.pop("studio", False):
            self.submit(device_id, "lighting", {**light, **previous})

    def save_preset(self, device_id: str, name: str) -> None:
        state = next(s for s in self.devices() if s["id"] == device_id)
        self.config.data["presets"].setdefault(device_id, {})[name] = json.loads(json.dumps(mouse_preset(state["settings"])))
        self.save()

    def delete_preset(self, device_id: str, name: str) -> None:
        self.config.data["presets"].get(device_id, {}).pop(name, None)
        self.save()


def _slept() -> float:
    """Wie lange der Rechner seit dem Start im Ruhezustand war (Sekunden)"""
    if WINDOWS:
        from .winsys import slept

        return slept()
    return time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic()


def _plugged() -> list[str]:
    try:
        return sorted(name for name in os.listdir("/dev") if name.startswith("hidraw"))
    except OSError:
        return []


def _shown(state: dict) -> dict:
    """Der Zustand ohne den Zeitpunkt der Messung. Viele Mäuse melden alle drei Sekunden denselben Akkustand."""
    return {**state, "battery": state["battery"] and {**state["battery"], "at": 0}}


def _rank(state: dict) -> tuple:
    return state["access"], state["online"], state["configurable"], state["link"] == "cable"


def _model(state: dict) -> str:
    return brands.strip(state["vendor"], state["name"]).lower()


def _merge_system(devices: dict[str, dict], battery: power.SystemBattery, known_id: str = "") -> None:
    """Der Kernel kennt die Entladekurve besser und GNOME zeigt denselben Wert, deshalb gewinnt er."""
    same = (s["id"] for s in devices.values() if s["vendor"] == battery.vendor and s["usb"].endswith(f":{battery.pid:04x}"))
    device_id = known_id or next(same, "")
    if not battery.pid or not device_id:
        # Dasselbe Headset kann am Funk-Adapter und an Bluetooth zugleich hängen, dann mit zwei Kennungen
        twin = (s["id"] for s in devices.values() if s["vendor"] == battery.vendor == "beyerdynamic"
                and _model(s) == _model({"vendor": battery.vendor, "name": battery.name}))
        device_id = next(twin, f"system-{battery.key}")
    level = {"percent": battery.percent, "charging": battery.charging, "full": battery.percent == 100,
             "millivolt": None, "at": time.time()}
    known = devices.get(device_id)
    if known and known["access"]:
        if known["battery"]:
            charging = known["battery"]["charging"]
            if charging and not battery.percent:  # beim Laden kennt der Kernel den Stand mancher Geräte nicht
                return
            known["battery"] = {**known["battery"], "percent": battery.percent, "charging": charging}
        elif known["vendor"] == "beyerdynamic":
            known.update(battery=level, online=True, error="")
        return
    if known:
        known.update(battery=level, online=True)
        return
    name = battery.name
    if battery.vendor == "razer" and known_id:  # über Bluetooth nennt sie sich „BSK V3 PRO“
        name = f"Razer {razer_ble.MODELS[battery.pid].name}"
    devices[device_id] = {
        "id": device_id, "vendor": battery.vendor, "kind": battery.kind, "name": name, "access": True,
        "online": True, "configurable": False, "battery": level, "firmware": "", "error": "", "caps": {},
        "settings": {}, "usb": f"{battery.pid:04x}", "link": "bluetooth" if battery.bluetooth else "radio",
    }


