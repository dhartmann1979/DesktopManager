"""Gemeinsamer Unterbau für Geräte, die viele Einstellungen annehmen, sie aber nicht wieder verraten.

Ein ``Panel`` beschreibt ein Gerät mit Reglern und DPI-Stufen. Was gilt, merkt sich DesktopManager selbst, weil das
Gerät danach nicht gefragt werden kann. ``PanelWorker`` macht daraus ein Gerät in der Oberfläche.
"""

from __future__ import annotations

import time

from .controls import Control
from .hid import HidNode
from .workers import PanelError, Worker, battery_state

BLIND = "Dieses Gerät verrät nicht, was in ihm gespeichert ist. Hier steht, was du in DesktopManager zuletzt gewählt hast, sonst der Wert ab Werk."


class Asleep(PanelError):
    def __init__(self):
        super().__init__("Das Gerät schläft oder ist aus. Bewege es kurz und versuche es noch einmal.")


class Panel:
    """Ein Gerät. ``memory`` überlebt den Neustart der App."""

    note = BLIND
    dpi: tuple[int, int, int] | None = None  # kleinster, größter Wert, Schritt
    max_stages = 0
    fixed_stages = False  # die Zahl der Stufen liegt fest
    title = ""  # Name, falls er sich erst beim Öffnen herausstellt
    zones: tuple = ()
    gap = 400  # Millisekunden zwischen zwei Werten beim Ziehen eines Reglers, weil das Gerät jeden speichert
    watched = True  # Ist das Gerät gerade in der App zu sehen? Dann lohnt es sich, öfter nachzusehen.
    live = False  # gerade wird gezogen: noch nicht dauerhaft speichern
    leds_kind, fps = "matrix", 10  # siehe leds(); "keys" heißt: die Nummern sind Zonen aus keys.zone_of

    def __init__(self, port, memory: dict):
        self.port, self.memory = port, memory
        self.controls: list[Control] = []

    def start(self) -> None:
        """Prüft das Gerät, bevor etwas geschrieben wird. ``Asleep``: später noch einmal."""

    def poll(self) -> dict:
        """Wartet kurz auf Meldungen und liefert, was sich geändert hat."""
        self.port.read(0.1)
        return {}

    def battery(self):
        return None

    def firmware(self) -> str:
        return ""

    def stages(self) -> tuple[list[int], int]:
        raise NotImplementedError

    def set_stages(self, values: list[int], active: int) -> None:
        raise NotImplementedError

    def leds(self) -> list | dict | None:
        """Leuchten für das Lichtstudio, wenn sich Farben ohne Speichern setzen lassen: Nummer und Lage in Tastenbreiten.
        Bei einer Maus reicht die Breite von 0 bis 1 und die Länge von 0 bis etwa 4. Fertige Angaben aus ``studio`` gehen auch."""

    def forget(self) -> None:
        """Das nächste Bild muss ganz hinaus, auch wenn es dem letzten gleicht."""

    def draw(self, colors: dict[int, tuple[int, int, int]] | None) -> None:
        """Malt ein Bild. None: wieder die gewählten Farben."""

    def close(self) -> None: ...


class PanelWorker(Worker):
    INTERVAL = 300

    def __init__(self, manager, node: HidNode, build, *, device_id: str, **fields):
        super().__init__(manager, node)
        self.id = device_id
        self.build = build
        self.panel: Panel | None = None
        self.ready = False
        self.refused = False
        self.painting = False
        self.next_check = 0.0
        self.devices[self.id] = self.state(self.id, **fields)

    def no_access(self) -> None:
        self.publish(self.id, access=False)

    def start_device(self) -> None:
        self.panel = self.build(self.port, self.manager.config.device(self.id).setdefault("memory", {}))
        self.publish(self.id)

    def tick(self) -> None:
        self.panel.watched = self.watched(self.id)
        try:
            changes = self.panel.poll()
        except PanelError:
            changes = {}
        now = time.monotonic()
        if changes and self.ready:
            self._apply(changes)
        if self.refused or now < self.next_check:
            return
        self.next_check = now + (self.INTERVAL if self.ready else 5)
        try:
            self._poll() if self.ready else self._load()
        except Asleep:
            self.publish(self.id, online=False)
        except PanelError as error:
            self.refused = True
            self.publish(self.id, error=str(error))

    def _apply(self, changes: dict) -> None:
        state = self.devices[self.id]
        battery = changes.pop("battery", None)
        online = changes.pop("online", True)
        before = (state["online"], dict(state["settings"]), (state["battery"] or {}).get("percent"), (state["battery"] or {}).get("charging"))
        state["settings"].update(changes)
        if battery:
            state["battery"] = battery_state(battery)
        state["online"] = online
        after = (online, state["settings"], (state["battery"] or {}).get("percent"), (state["battery"] or {}).get("charging"))
        if before != after:
            self.publish(self.id)

    def _poll(self) -> None:
        if battery := self.panel.battery():
            self.publish(self.id, online=True, battery=battery_state(battery))

    def _load(self) -> None:
        panel = self.panel
        panel.start()
        battery = panel.battery()
        caps = {"controls": [c.public() for c in panel.controls], "effects": [], "note": panel.note}
        settings = {c.key: c.read() for c in panel.controls}
        if panel.max_stages:
            caps["stages"], caps["dpi"] = panel.max_stages, list(panel.dpi)
            caps["fixed_stages"] = panel.fixed_stages
            settings.update(self._stages())
        if leds := panel.leds():
            caps["leds"] = leds if isinstance(leds, dict) else {"kind": panel.leds_kind, "list": leds, "fps": panel.fps}
        self.painting = False
        if panel.title:
            self.devices[self.id]["name"] = panel.title
        self.devices[self.id]["gap"] = panel.gap
        self.ready = True
        usable = bool(panel.controls or panel.max_stages)
        self.publish(self.id, online=True, configurable=usable, error="" if usable else panel.note, caps=caps, settings=settings, firmware=panel.firmware(),
                     battery=battery_state(battery) if battery else self.devices[self.id]["battery"])

    def _stages(self) -> dict:
        values, active = self.panel.stages()
        return {"stages": values, "stage_count": len(values), "stage": active}

    def handle(self, device_id: str, key: str, value) -> None:
        if not self.ready:
            raise Asleep()
        self.panel.live = self.live
        swap = self.painting and not self.live
        if swap:  # Das Gerät speichert beim Einstellen alles, was gerade gilt. Das soll nicht das Bild sein.
            self.panel.draw(None)
        try:
            self._set(key, value)
        finally:
            if swap and (picture := self.latest.get((self.id, "light"))):
                self.panel.forget()
                self.panel.draw(picture)
        if not self.live:
            self.manager.save()
        self.publish(self.id, online=True)

    def _set(self, key: str, value) -> None:
        settings = self.devices[self.id]["settings"]
        if key in ("stage", "stages") and self.panel.max_stages:
            low, high, step = self.panel.dpi
            values = settings["stages"] if key == "stage" else [
                max(low, min(high, low + round((int(v) - low) / step) * step)) for v in value][: self.panel.max_stages]
            if not values:
                raise ValueError("Mindestens eine DPI-Stufe muss bleiben.")
            active = int(value) if key == "stage" else settings["stage"]
            self.panel.set_stages(values, max(0, min(len(values) - 1, active)))
            settings.update(self._stages())
        else:
            control = next(c for c in self.panel.controls if c.key == key)
            control.write(control.clean(value))
            settings[key] = control.read()

    def draw(self, device_id: str, colors: dict[int, tuple[int, int, int]] | None) -> None:
        if self.ready and (colors is not None or self.painting):
            self.painting = colors is not None
            if self.again:
                self.panel.forget()
            self.panel.draw(colors)

    def finish(self) -> None:
        if self.panel:
            if self.painting:
                self.panel.draw(None)
            self.panel.close()


def remembered(memory: dict, key: str, default):
    return lambda: memory.get(key, default)

