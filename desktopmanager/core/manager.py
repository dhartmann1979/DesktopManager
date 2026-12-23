"""Findet Geräte, führt die Zustände aller Verbindungen zusammen und verteilt Aufträge."""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from collections.abc import Callable

from . import art, audio, brands, openrgb, power, studio
from .actions import VirtualKeyboard, key_codes, run_command
from .config import FIRST_PRESET, Config, History
from .factory import create_worker, passive_states
from .hid import HidNode, enumerate_nodes
from .keys import MEDIA
from .workers import Worker, logitech_id

log = logging.getLogger(__name__)

SCAN_INTERVAL = 3
PLUG_INTERVAL = 0.4  # so schnell fällt ein- und ausgestecktes auf
SYSTEM_INTERVAL = 30
MOUSE_KEYS = ("rate", "lift", "motion_sync", "debounce_down", "debounce_up", "sleep", "angle_snap", "ripple", "angle",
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
        self.passive: list[dict] = []
        self.system: list[power.SystemBattery] = []
        self.keyboard = VirtualKeyboard()
        self._lock = threading.RLock()
        self._wake = threading.Event()
        self.watched = ""  # Gerät, dessen Seite offen ist; "*": Übersicht; leer: Fenster zu
        self.audio = audio.Audio(config, self._announce, self.report) if system else None
        self._audio_keys: dict[str, str] = {}  # Gerät und sein Headset im Soundserver
        self.openrgb = openrgb.OpenRGB(self._announce, self.report, lambda: bool(self.watched)) if system else None
        self._light_keys: dict[str, str] = {}  # Gerät und sein Licht in OpenRGB
        self._places: dict[str, tuple[int, int]] = {}  # hidraw-Knoten mit Hersteller und Produkt
        self._stopping = False
        self._held = 0  # Hersteller, dessen Geräte gerade ein Firmware-Update bekommen
        self._next_system = 0.0
        self._thread = threading.Thread(target=self._run, name="geräte", daemon=True)
        self.snapshot: list[dict] = []  # zuletzt gemeldete Geräte
        self.studio = studio.Studio(self)

    def start(self) -> None:
        self._thread.start()
        self.studio.start()
        if self.audio:
            self.audio.start()
        if self.openrgb:
            self.openrgb.start()

    def stop(self) -> None:
        self._stopping = True
        self.studio.stop()
        self._wake.set()
        if self.audio:
            self.audio.stop()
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
        while not self._stopping:
            try:
                self.scan()
            except Exception:
                log.exception("Gerätesuche")
            end, seen = time.monotonic() + SCAN_INTERVAL, _plugged()
            while time.monotonic() < end and _plugged() == seen and not self._wake.wait(PLUG_INTERVAL):
                pass
            self._wake.clear()

    def rescan(self) -> None:
        """Sucht sofort neu statt erst nach der üblichen Pause."""
        self._next_system = 0
        self._wake.set()

    def scan(self) -> None:
        nodes = [n for n in self.scan_nodes() if n.vid != self._held]
        self._places = {n.path: (n.vid, n.pid) for n in nodes}
        current = {}
        for node in nodes:
            children = [n.key for n in nodes if n.behind_receiver and n.phys.startswith(node.phys + ":")]
            current[(node.key, *children)] = node
        with self._lock:
            # Auch Knoten ohne Zugriff noch einmal versuchen, sobald die udev-Regel greift
            allowed = [k for k, w in self.workers.items() if not w.is_alive() and os.access(w.node.path, os.R_OK | os.W_OK)]
            for key in [k for k in self.workers if k not in current or k in allowed]:
                worker = self.workers.pop(key)
                worker.stop()
                self.states.pop(worker, None)
            fresh = [(key, node) for key, node in current.items() if key not in self.workers]
        for key, node in fresh:
            if node.vid == self._held:  # während der Suche begann ein Firmware-Update
                continue
            if worker := create_worker(self, node, nodes):
                with self._lock:
                    self.workers[key] = worker
                    self.states[worker] = {}
                worker.start()
        self.passive = passive_states(nodes, self._served(current))
        if self.use_system and time.monotonic() >= self._next_system:
            self._next_system = time.monotonic() + SYSTEM_INTERVAL
            batteries = power.kernel_batteries()
            names = {b.name for b in batteries}
            self.system = batteries + [b for b in power.bluetooth_batteries() if b.name not in names]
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
                found.setdefault(info["usb"], info)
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
            self.states[worker][state["id"]] = state
        self._announce()

    def report(self, device_id: str, key: str, text: str) -> None:
        self.message(device_id, key, text)

    def worker_gone(self, worker: Worker) -> None:
        """Abgebrochene Worker verschwinden; die nächste Suche startet sie neu, falls der Knoten noch da ist."""
        with self._lock:
            for key in [k for k, w in self.workers.items() if w is worker]:
                del self.workers[key]
            self.states.pop(worker, None)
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
            except OSError as error:
                log.error("Einstellungen nicht gespeichert: %s", error)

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
            for battery in self.system:
                _merge_system(merged, battery, logitech_id(self.config, battery.pid))
            if self.openrgb:
                served: dict[tuple[int, int], set[str]] = {}
                for worker, states in self.states.items():
                    served.setdefault((worker.node.vid, worker.node.pid), set()).update(states)
                self._light_keys = openrgb.merge(merged, self.openrgb.lights, self._places, served, _model)
            if self.audio:
                self._audio_keys = audio.merge(merged, self.audio.headsets, _model)
            for state in merged.values():
                if state["battery"] and state["online"]:
                    self.history.add(state["id"], state["battery"]["percent"], state["battery"]["charging"])
                form = art.of(state["vendor"], state["kind"], state["name"])
                state["art"] = "tkl" if form == "full" and state["caps"].get("tkl") else form
                state["hours_left"] = self.history.hours_left(state["id"])
                if state["caps"].get("leds"):
                    state["caps"] = {**state["caps"], "leds": studio.settle(state["caps"]["leds"], state["kind"], state["art"])}
        return sorted(merged.values(), key=lambda s: (not s["configurable"] and s["access"], s["vendor"] != "rapoo", s["name"]))

    def _announce(self) -> None:
        if not self._stopping:
            self.snapshot = self.devices()
            self.changed(self.snapshot)

    # ---- Aufträge ----

    def submit(self, device_id: str, key: str, value, *, live: bool = False) -> None:
        if key.startswith("audio_") and device_id in self._audio_keys:
            self.audio.submit(self._audio_keys[device_id], device_id, key, value)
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
            self.report(device_id, "g_keys", "Für Tastenkürzel auf G-Tasten fehlt die Freigabe von uinput. "
                                             "Du findest sie unter Einstellungen.")
        except (OSError, ValueError, KeyError) as error:
            self.report(device_id, "g_keys", f"Aktion fehlgeschlagen: {error}")

    def _next_stage(self) -> None:
        for state in self.devices():
            settings = state["settings"]
            if state["configurable"] and "stages" in settings:
                self.submit(state["id"], "stage", (settings["stage"] + 1) % settings["stage_count"])
                return

    def toggle_light(self, device_id: str) -> None:
        """Schaltet das Licht aus und beim nächsten Mal den vorigen Effekt wieder ein."""
        state = next((s for s in self.devices() if s["id"] == device_id), None)
        light = dict((state or {}).get("settings", {}).get("lighting") or {})
        if not light:
            return
        skip = self.studio.config["skip"]
        painted = bool(state["caps"].get("leds")) and self.studio.covers(device_id)
        if not state["caps"].get("effects"):  # leuchtet nur über das Lichtstudio anders
            self.studio.change({"skip": [*skip, device_id] if painted else [d for d in skip if d != device_id]})
            return
        if painted:
            light["before_off"] = {"source": light["source"], "effect": light["effect"], "studio": True}
            light.update(source="app", effect="off")
            self.submit(device_id, "lighting", light)
            self.studio.change({"skip": [*skip, device_id]})
            return
        if light["source"] == "app" and light["effect"] == "off":
            previous = light.pop("before_off", {"source": "app", "effect": "static"})
            if previous.pop("studio", False):
                self.studio.change({"skip": [d for d in skip if d != device_id]})
            light.update(previous)
        else:
            light["before_off"] = {"source": light["source"], "effect": light["effect"]}
            light.update(source="app", effect="off")
        self.submit(device_id, "lighting", light)

    def wake_light(self, device_id: str) -> None:
        """Wieder im Lichtstudio: Hatte ``toggle_light`` das Licht ausgeschaltet, gilt danach wieder die Wahl davor."""
        state = next((s for s in self.devices() if s["id"] == device_id), None)
        light = dict((state or {}).get("settings", {}).get("lighting") or {})
        previous = dict(light.pop("before_off", None) or {})
        if light.get("effect") == "off" and previous.pop("studio", False):
            self.submit(device_id, "lighting", {**light, **previous})

    def save_preset(self, device_id: str, name: str) -> None:
        state = next(s for s in self.devices() if s["id"] == device_id)
        self.config.data["presets"].setdefault(device_id, {})[name] = json.loads(json.dumps(mouse_preset(state["settings"])))
        self.save()

    def delete_preset(self, device_id: str, name: str) -> None:
        self.config.data["presets"].get(device_id, {}).pop(name, None)
        self.save()


def _plugged() -> list[str]:
    try:
        return sorted(name for name in os.listdir("/dev") if name.startswith("hidraw"))
    except OSError:
        return []


def _rank(state: dict) -> tuple:
    return state["access"], state["online"], state["configurable"], state["link"] == "cable"


def _model(state: dict) -> str:
    return brands.strip(state["vendor"], state["name"]).lower()


def _merge_system(devices: dict[str, dict], battery: power.SystemBattery, logitech: str = "") -> None:
    """Der Kernel kennt die Entladekurve besser und GNOME zeigt denselben Wert, deshalb gewinnt er."""
    same = (s["id"] for s in devices.values() if s["vendor"] == battery.vendor and s["usb"].endswith(f":{battery.pid:04x}"))
    device_id = logitech if battery.vendor == "logitech" else next(same, "")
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
            known["battery"] = {**known["battery"], "percent": battery.percent, "charging": charging}
        elif known["vendor"] == "beyerdynamic":
            known.update(battery=level, online=True, error="")
        return
    if known:
        known.update(battery=level, online=True)
        return
    devices[device_id] = {
        "id": device_id, "vendor": battery.vendor, "kind": battery.kind, "name": battery.name, "access": True,
        "online": True, "configurable": False, "battery": level, "firmware": "", "error": "", "caps": {},
        "settings": {}, "usb": f"{battery.pid:04x}", "link": "bluetooth" if battery.bluetooth else "radio",
    }


