"""Ein Thread je hidraw-Knoten. Nur er spricht mit dem Gerät; Aufträge kommen über eine Warteschlange."""

from __future__ import annotations

import copy
import logging
import queue
import re
import threading
import time

from . import hidpp, rapoo
from .hid import VID_RAPOO, HidError, HidNode, NoAccess
from .lighting import DEFAULTS as LIGHT_DEFAULTS
from .lighting import Lighting

log = logging.getLogger(__name__)

BATTERY_INTERVAL = 60
KEYBOARD_INTERVAL = 600  # seltener, damit die Tastatur schlafen kann; Änderungen meldet sie selbst
ERRORS = (rapoo.RapooError, hidpp.HidppError, hidpp.Unreachable, ValueError, KeyError)

# Dieselbe Tastatur hat je Verbindung eine andere Produkt-ID.
G915_IDS = {
    0x407C: "g915", 0x407E: "g915", 0xC33E: "g915", 0xB354: "g915",
    0x408E: "g915-tkl", 0xC343: "g915-tkl", 0xB35F: "g915-tkl",
}
GKEY_DEFAULTS = {"enabled": False, "layer": 0, "map": {}}


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


class Worker(threading.Thread):
    def __init__(self, manager, node: HidNode):
        super().__init__(name=f"hid-{node.path}", daemon=True)
        self.manager = manager
        self.node = node
        self.jobs: queue.Queue = queue.Queue()
        self.devices: dict[str, dict] = {}
        self.stopping = threading.Event()
        self.port = None

    def submit(self, device_id: str, key: str, value) -> None:
        self.jobs.put((device_id, key, value))

    def stop(self) -> None:
        self.stopping.set()

    def run(self) -> None:
        try:
            self.port = self.node.open()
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
        for place, (device_id, key, value) in enumerate(jobs):
            if any(later[:2] == (device_id, key) for later in jobs[place + 1 :]):
                self.manager.report(device_id, key, "")  # von einem neueren Wert überholt
                continue
            try:
                self.handle(device_id, key, value)
                self.manager.report(device_id, key, "")
            except ERRORS as error:
                log.info("%s %s: %s", device_id, key, error)
                self.manager.report(device_id, key, str(error))
                self.publish(device_id)  # Oberfläche zeigt wieder den echten Wert

    def publish(self, device_id: str, **changes) -> None:
        state = self.devices[device_id]
        state.update(changes)
        self.manager.update(self, copy.deepcopy(state))

    def state(self, device_id: str, **fields) -> dict:
        return {
            "id": device_id, "access": True, "online": False, "configurable": False, "battery": None, "firmware": "",
            "error": "", "caps": {}, "settings": {}, "usb": f"{self.node.vid:04x}:{self.node.pid:04x}", **fields,
        }

    # Von den Geräteklassen zu füllen
    def no_access(self) -> None: ...
    def start_device(self) -> None: ...
    def tick(self) -> None: ...
    def handle(self, device_id: str, key: str, value) -> None: ...
    def finish(self) -> None: ...


def battery_state(battery) -> dict:
    return {
        "percent": battery.percent, "charging": battery.charging, "full": getattr(battery, "full", False),
        "millivolt": getattr(battery, "millivolt", None), "at": time.time(),
    }


class RapooWorker(Worker):
    SETTLE = 4  # so lange nach einer Meldung warten, bevor neu gelesen wird (Sekunden)

    def __init__(self, manager, node: HidNode, model: rapoo.Model):
        super().__init__(manager, node)
        self.model = model
        self.id = "rapoo-" + slug(model.name) + ("-b" if model.rev_b else "")
        self.mouse: rapoo.RapooMouse | None = None
        self.next_battery = 0.0
        self.next_read = 0.0
        self.ready = False
        self.devices[self.id] = self.state(
            self.id, vendor="rapoo", kind="mouse", name=f"Rapoo {model.name}",
            link="cable" if model.cable else "radio", sensor=model.sensor,
        )

    def no_access(self) -> None:
        self.publish(self.id, access=False)

    def start_device(self) -> None:
        self.mouse = rapoo.RapooMouse(self.port, self.model)
        self.publish(self.id)

    def tick(self) -> None:
        raw = self.port.read(0.1)
        now = time.monotonic()
        if raw and (status := rapoo.parse_status(raw)):
            self._status(status, now)
        if not self.model.configurable or self.devices[self.id]["error"]:
            return
        if now >= self.next_read and not self.ready:
            self._load(now)
        elif self.ready and now >= self.next_battery:
            self._poll(now)

    def _status(self, status: rapoo.Status, now: float) -> None:
        if status.asleep:
            self.publish(self.id, online=False)
            return
        if status.battery:
            was_online = self.devices[self.id]["online"]
            self.publish(self.id, online=True, battery=battery_state(status.battery))
            self.next_battery = now + BATTERY_INTERVAL
            if not self.ready and not was_online:
                self.next_read = 0
        profile = self.devices[self.id]["settings"].get("profile")
        if status.changed or (status.profile is not None and profile not in (None, status.profile)):
            self.ready, self.next_read = False, now + 0.3

    def _load(self, now: float) -> None:
        mouse = self.mouse
        try:
            if not self.devices[self.id]["configurable"]:
                mouse.detect()
            settings = mouse.read_settings()
            battery = mouse.battery()
            firmware = self.devices[self.id]["firmware"] or self._firmware()
        except rapoo.Asleep:
            self.next_read = now + 15
            self.publish(self.id, online=False)
            return
        except rapoo.RapooError as error:
            self.next_read = now + 30
            self.failures = getattr(self, "failures", 0) + 1
            if self.failures >= 3:
                self.publish(self.id, error=str(error))
            return
        self.ready, self.failures = True, 0
        self.next_battery = now + BATTERY_INTERVAL
        changes = {"battery": battery_state(battery)} if battery else {}
        model = self.model
        self.publish(
            self.id, online=True, configurable=True, settings=settings, firmware=firmware, **changes,
            caps={
                "rates": model.rates, "dpi": [model.dpi[0], model.dpi[1], model.dpi[2]],
                "buttons": [[b, rapoo.BUTTONS[b][1]] for b in model.buttons], "lift_base": model.lift_base,
                "debounce": mouse.debounce_choices(), "profiles": rapoo.PROFILE_COUNT if mouse.dialect is rapoo.N54 else 0,
                "wheel_fixed": mouse.dialect is rapoo.N54,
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
        except rapoo.Asleep:
            self.publish(self.id, online=False)
        except rapoo.RapooError as error:
            log.debug("Akkuabfrage: %s", error)
        else:
            if battery:
                self.publish(self.id, online=True, battery=battery_state(battery))

    def handle(self, device_id: str, key: str, value) -> None:
        if not self.devices[self.id]["configurable"]:
            raise rapoo.RapooError("Die Maus ist noch nicht gelesen. Bewege sie kurz.")
        self.manager.backup(self.id, self.devices[self.id]["settings"])
        try:
            if key == "preset":
                for name, part in value.items():
                    self.mouse.apply(name, part)
            else:
                self.mouse.apply(key, value)
        finally:
            settings = self.mouse.read_settings()
            self.devices[self.id]["settings"] = settings
        self.publish(self.id, online=True)


class Keyboard:
    """Eine Logitech-Tastatur (oder ein anderes HID++-Gerät) an einem Kanal."""

    def __init__(self, device_id: str, device: hidpp.HidppDevice, tkl: bool):
        self.id = device_id
        self.device = device
        self.tkl = tkl
        self.lighting = Lighting(device, tkl=tkl)
        self.ready = False
        self.next_check = 0.0
        self.pressed = 0
        self.dim_at: float | None = None
        self.dimmed = False


class LogitechWorker(Worker):
    def __init__(self, manager, node: HidNode, children: list[HidNode]):
        super().__init__(manager, node)
        self.children = children
        self.channel: hidpp.Channel | None = None
        self.units: dict[int, Keyboard] = {}
        self.receiver = "receiver" in node.name.lower() or bool(children)

    def _targets(self) -> list[tuple[int, int, str]]:
        """(Gerätenummer, Produkt-ID, Name) je Gerät an diesem Knoten"""
        if not self.receiver:
            return [(hidpp.DIRECT, self.node.pid, self.node.name)]
        return [(int(c.phys.rsplit(":", 1)[1]), c.pid, c.name) for c in self.children]

    def _add(self, number: int, pid: int, name: str) -> Keyboard:
        device_id = "logitech-" + G915_IDS.get(pid, f"{pid:04x}")
        link = "bluetooth" if self.node.bluetooth else "radio" if self.receiver else "cable"
        keyboard = pid in G915_IDS or "keyboard" in name.lower()
        self.devices[device_id] = self.state(
            device_id, vendor="logitech", kind="keyboard" if keyboard else "other", link=link,
            name={"g915": "Logitech G915", "g915-tkl": "Logitech G915 TKL"}.get(G915_IDS.get(pid, ""), name),
        )
        unit = Keyboard(device_id, hidpp.HidppDevice(self.channel, number), G915_IDS.get(pid) == "g915-tkl")
        self.units[number] = unit
        return unit

    def no_access(self) -> None:
        for target in self._targets():
            unit = self._add(*target)
            self.publish(unit.id, access=False)

    def start_device(self) -> None:
        self.channel = hidpp.Channel(self.port)
        for target in self._targets():
            unit = self._add(*target)
            self.publish(unit.id)

    def tick(self) -> None:
        self.channel.pump(0.1)
        events, self.channel.events = self.channel.events, []
        for event in events:
            unit = self.units.get(event.device) or self.units.get(event.device ^ 0xFF)
            if unit:
                self._guard(unit, self._event, unit, event)
        now = time.monotonic()
        for unit in self.units.values():
            if now >= unit.next_check:
                unit.next_check = now + (KEYBOARD_INTERVAL if unit.ready else 10)
                self._guard(unit, self._check, unit)
            if unit.dim_at and now >= unit.dim_at:
                unit.dim_at, unit.dimmed = None, True
                self._guard(unit, unit.lighting.dim)

    def _guard(self, unit: Keyboard, step, *args) -> None:
        try:
            step(*args)
        except hidpp.Unreachable:
            unit.ready = False
            unit.next_check = time.monotonic() + 10
            self.publish(unit.id, online=False)
        except hidpp.HidppError as error:
            log.warning("%s: %s", unit.id, error)

    def _check(self, unit: Keyboard) -> None:
        if not unit.ready:
            if not unit.device.ping():
                raise hidpp.Unreachable()
            self._load(unit)
        elif battery := unit.device.battery():
            self.publish(unit.id, online=True, battery=self._battery(battery))

    def _battery(self, battery: hidpp.Battery) -> dict:
        return battery_state(battery)

    def _load(self, unit: Keyboard) -> None:
        device = unit.device
        device.discover()
        unit.lighting = Lighting(device, tkl=unit.tkl)
        unit.lighting.discover()
        features, state = device.features, self.devices[unit.id]
        battery = device.battery()
        caps: dict = {"tkl": unit.tkl, "effects": unit.lighting.available}
        settings = self._app_settings(unit)
        if hidpp.REPORT_RATE in features:
            caps["rates"] = [1000 // ms for ms in device.report_rates()]
            settings["rate"] = 1000 // max(1, device.report_rate())
        if hidpp.BRIGHTNESS in features:
            caps["brightness"] = list(device.brightness_range())
            settings["brightness"] = device.brightness()
        if hidpp.HOSTS in features:
            caps["hosts"], settings["host"] = device.host()
        if hidpp.ONBOARD in features:
            caps["onboard"] = device.onboard_profiles()
            settings["onboard"] = device.onboard_profile()
        caps["g_keys"] = 0 if hidpp.G_KEYS not in features else 12 if unit.tkl else 5
        caps["m_keys"] = hidpp.M_KEYS in features
        caps["disable_keys"] = hidpp.DISABLE_KEYS in features
        kind = device.kind() if hidpp.NAME in features else state["kind"]
        name = state["name"] if state["name"].startswith("Logitech G915") else device.name() or state["name"]
        unit.ready = True
        self.publish(
            unit.id, online=True, configurable=kind == "keyboard", kind=kind, name=name, caps=caps, settings=settings,
            firmware=device.firmware() if hidpp.FIRMWARE in features else "",
            battery=self._battery(battery) if battery else None,
        )
        self._restore(unit)

    # ---- App-Steuerung ----

    def _config(self, unit: Keyboard) -> dict:
        return self.manager.config.device(unit.id)

    def _light(self, unit: Keyboard) -> dict:
        return {**LIGHT_DEFAULTS, **self._config(unit).get("lighting", {})}

    def _g_keys(self, unit: Keyboard) -> dict:
        return {**GKEY_DEFAULTS, **self._config(unit).get("g_keys", {})}

    def _restore(self, unit: Keyboard) -> None:
        """Stellt nach dem Verbinden her, was in RapooDesktop eingestellt ist."""
        light, g_keys = self._light(unit), self._g_keys(unit)
        caps = self.devices[unit.id]["caps"]
        if "disabled_keys" in self._config(unit) and caps.get("disable_keys"):
            unit.device.set_disabled_keys(self._config(unit)["disabled_keys"])
        if g_keys["enabled"] and caps["g_keys"]:
            unit.device.set_host_mode(True)
            unit.device.divert_g_keys(True)
            self._layer(unit, g_keys["layer"])
        if light["source"] == "app":
            unit.lighting.take_control()
            unit.lighting.show(light)
        self._publish_config(unit)

    def _publish_config(self, unit: Keyboard) -> None:
        self.devices[unit.id]["settings"].update(self._app_settings(unit))
        self.publish(unit.id)

    def _app_settings(self, unit: Keyboard) -> dict:
        """Was RapooDesktop steuert und deshalb nicht aus der Tastatur gelesen wird."""
        return {
            "lighting": self._light(unit), "g_keys": self._g_keys(unit),
            "disabled_keys": self._config(unit).get("disabled_keys", []),
        }

    def _give_back(self, unit: Keyboard) -> None:
        """Gibt die Tastatur an ihr eigenes Profil zurück, sobald die App nichts mehr steuert."""
        if self._light(unit)["source"] != "app":
            unit.lighting.release()
        if not self._g_keys(unit)["enabled"] and hidpp.G_KEYS in unit.device.features:
            unit.device.divert_g_keys(False)
        if self._light(unit)["source"] != "app" and not self._g_keys(unit)["enabled"]:
            unit.device.set_host_mode(False)

    def _layer(self, unit: Keyboard, layer: int) -> None:
        if hidpp.M_KEYS in unit.device.features:
            unit.device.light_m_key(layer)

    # ---- Meldungen ----

    def _event(self, unit: Keyboard, event: hidpp.Event) -> None:
        if event.index == hidpp.CONNECTION:
            unit.ready, unit.next_check = False, 0
            return
        feature = unit.device.feature_of(event)
        if feature == hidpp.WIRELESS_STATUS:
            unit.ready, unit.next_check = False, 0
        elif feature in (hidpp.BATTERY_VOLTAGE, hidpp.BATTERY_UNIFIED, hidpp.BATTERY_LEVEL) and event.function == 0:
            parse = {hidpp.BATTERY_VOLTAGE: hidpp.parse_voltage, hidpp.BATTERY_UNIFIED: hidpp.parse_unified,
                     hidpp.BATTERY_LEVEL: hidpp.parse_level}[feature]
            self.publish(unit.id, online=True, battery=self._battery(parse(event.data)))
        elif feature == hidpp.G_KEYS and event.function == 0:
            mask = int.from_bytes(event.data[:4], "little")
            fresh, unit.pressed = mask & ~unit.pressed, mask
            for number in range(32):
                if fresh >> number & 1:
                    self._g_key(unit, number + 1)
        elif feature == hidpp.M_KEYS and event.function == 0:
            layer = next((i for i in range(3) if event.data[0] >> i & 1), None)
            if layer is not None:
                self._set_layer(unit, layer)
        elif feature == hidpp.RGB_EFFECTS and event.function == 1:
            self._activity(unit, event.data[0] != 0)

    def _g_key(self, unit: Keyboard, number: int) -> None:
        g_keys = self._g_keys(unit)
        action = g_keys["map"].get(str(g_keys["layer"]), {}).get(str(number))
        if action:
            self.manager.trigger(unit.id, action)

    def _set_layer(self, unit: Keyboard, layer: int) -> None:
        self._config(unit)["g_keys"] = {**self._g_keys(unit), "layer": layer}
        self.manager.save()
        self._layer(unit, layer)
        self._publish_config(unit)

    def _activity(self, unit: Keyboard, active: bool) -> None:
        light = self._light(unit)
        if light["source"] != "app":
            return
        if active:
            unit.dim_at = None
            if unit.dimmed:
                unit.dimmed = False
                unit.lighting.show(light)
        elif light["idle_minutes"] and not unit.dimmed:
            unit.dim_at = time.monotonic() + 60 * light["idle_minutes"]

    # ---- Aufträge ----

    def handle(self, device_id: str, key: str, value) -> None:
        unit = next(u for u in self.units.values() if u.id == device_id)
        if not unit.ready:
            raise hidpp.Unreachable()
        device, settings = unit.device, self.devices[device_id]["settings"]
        if key == "lighting":
            self._config(unit)["lighting"] = value
            unit.dim_at, unit.dimmed = None, False
            if self._light(unit)["source"] == "app":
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
            low, high = self.devices[device_id]["caps"]["brightness"]
            device.set_brightness(max(low, min(high, int(value))))
            settings["brightness"] = device.brightness()
        elif key == "rate":
            if not device.host_mode():
                raise ValueError("Die Abtastrate lässt sich nur ändern, wenn RapooDesktop Licht oder G-Tasten steuert.")
            device.set_report_rate(1000 // int(value))
            settings["rate"] = 1000 // max(1, device.report_rate())
        elif key == "onboard":
            device.set_onboard_profile(int(value))
            settings["onboard"] = device.onboard_profile()
        elif key == "host":
            device.switch_host(int(value))
        else:
            raise ValueError(f"Unbekannte Einstellung: {key}")
        self.manager.save()
        self._publish_config(unit)

    def finish(self) -> None:
        if not self.manager.config.data["release_on_quit"]:
            return
        for unit in self.units.values():
            if not unit.ready:
                continue
            try:
                if unit.lighting.controlled:
                    unit.lighting.release()
                if self._g_keys(unit)["enabled"]:
                    unit.device.divert_g_keys(False)
                if self._light(unit)["source"] == "app" or self._g_keys(unit)["enabled"]:
                    unit.device.set_host_mode(False)
            except (hidpp.HidppError, hidpp.Unreachable):
                pass


def create_worker(manager, node: HidNode, nodes: list[HidNode]) -> Worker | None:
    """Der passende Worker für einen Knoten oder None, wenn der Knoten nichts zu bieten hat."""
    if node.vid == VID_RAPOO:
        model = rapoo.find_model(node.pid)
        if model is None or not (node.has(output=0xBA) or node.has(feature=0x08, page=0xFF00)):
            return None
        return RapooWorker(manager, node, model)
    if node.behind_receiver or not (node.has(output=hidpp.LONG) and node.has(input=hidpp.LONG)):
        return None
    interface = node.phys
    children = [n for n in nodes if n.behind_receiver and n.phys.startswith(interface + ":")] if interface else []
    if not children and "receiver" in node.name.lower():
        return None
    return LogitechWorker(manager, node, children)
