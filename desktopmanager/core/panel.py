"""Gemeinsamer Unterbau für Geräte, die viele Einstellungen annehmen, sie aber nicht wieder verraten.

Ein ``Panel`` beschreibt ein Gerät mit Reglern und DPI-Stufen. Was gilt, merkt sich DesktopManager selbst, weil das
Gerät danach nicht gefragt werden kann. ``PanelWorker`` macht daraus ein Gerät in der Oberfläche.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable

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
    from_memory = False  # Alle Werte stehen in ``memory``, Lesen fragt also nicht das Gerät
    live = False  # gerade wird gezogen: noch nicht dauerhaft speichern
    vivid = 0  # Farbkraft ab Werk, siehe studio.curve
    leds_kind, fps = "matrix", 10  # siehe leds(); "keys" heißt: die Nummern sind Zonen aus keys.zone_of

    def __init__(self, port, memory: dict):
        self.port, self.memory = port, memory
        self.controls: list[Control] = []
        self.hidden: dict[str, Callable] = {}  # Befehle der App, die kein Regler sind

    def start(self) -> None:
        """Prüft das Gerät, bevor etwas geschrieben wird. ``Asleep``: später noch einmal."""

    def check(self) -> None:
        """Vor jedem Schreiben. ``Asleep``, wenn das Gerät gerade nichts mitbekommt."""

    @property
    def source(self):
        """Der Knoten, dessen Meldungen ``poll`` auswertet. None: keiner, dann wecken auch Mausbewegungen niemanden."""
        return None

    def due(self) -> float:
        """Wann ``poll`` auch ohne Meldung etwas zu tun hat (``time.monotonic``)"""
        return math.inf

    def poll(self, timeout: float = 0.1) -> dict:
        """Liefert, was sich geändert hat. ``timeout``: so lange auf Meldungen warten."""
        time.sleep(timeout)  # nicht auf Meldungen warten, eine bewegte Maus schickt Tausende je Sekunde
        while self.port.read(0):
            pass
        return {}

    def battery(self):
        return None

    def dark(self) -> bool | None:
        """Ob das Licht aus ist. ``None``: Das Gerät hat keinen Schalter dafür. Umgeschaltet wird mit ``hidden["dark"]``."""
        return None

    def key_check(self) -> dict | None:
        """Angaben für die geführte Prüfung, welche Leuchte unter welcher Taste sitzt"""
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
    INTERVAL, RETRY = 300, 5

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

    def outdated(self) -> None:
        self.ready, self.next_check = False, 0

    def tick(self) -> None:
        self.panel.watched = self.watched(self.id)
        source = self.panel.source
        timeout = self.pause(self.wait, port=source, only_errors=source is None)
        try:
            changes = self.panel.poll(timeout)
        except PanelError:
            changes = {}
        now = time.monotonic()
        if changes and self.ready:
            self._apply(changes)
        if self.ready and self.panel.from_memory:
            self._refresh()
        if self.refused or now < self.next_check:
            return
        self.next_check = now + (self.INTERVAL if self.ready else self.RETRY)
        try:
            self._poll() if self.ready else self._load()
        except Asleep:
            self._sleep()
        except PanelError as error:
            self.refused = True
            self.publish(self.id, error=str(error))

    def _sleep(self) -> None:
        self.next_check = time.monotonic() + self.RETRY
        self.publish(self.id, online=False)

    def _refresh(self) -> None:
        """Kabel und Empfänger derselben Maus teilen sich das Gedächtnis. Den Sensor nennt manche Maus erst später."""
        state, settings = self.devices[self.id], self._settings()
        dpi = {"dpi": list(self.panel.dpi)} if self.panel.max_stages else {}
        if settings != state["settings"] or dpi.get("dpi") != state["caps"].get("dpi"):
            self.publish(self.id, settings=settings, caps={**state["caps"], **dpi})

    def due(self) -> float:
        if self.refused:
            return math.inf
        return min(self.next_check, self.panel.due()) if self.ready else self.next_check

    def _apply(self, changes: dict) -> None:
        state = self.devices[self.id]
        battery = changes.pop("battery", None)
        online = changes.pop("online", True)
        before = (state["online"], dict(state["settings"]), (state["battery"] or {}).get("percent"), (state["battery"] or {}).get("charging"))
        state["settings"].update(changes)
        self._look_dark()
        if battery:
            state["battery"] = battery_state(battery)
        state["online"] = online
        after = (online, state["settings"], (state["battery"] or {}).get("percent"), (state["battery"] or {}).get("charging"))
        if before != after:
            self.publish(self.id)

    def _poll(self) -> None:
        if battery := self.panel.battery():
            self.publish(self.id, online=True, battery=battery_state(battery))
        else:
            self.panel.check()

    def _load(self) -> None:
        panel = self.panel
        panel.start()
        battery = panel.battery()
        caps = {"controls": [c.public() for c in panel.controls], "effects": [], "note": panel.note}
        if panel.max_stages:
            caps["stages"], caps["dpi"] = panel.max_stages, list(panel.dpi)
            caps["fixed_stages"] = panel.fixed_stages
        if leds := panel.leds():
            caps["leds"] = leds if isinstance(leds, dict) else {"kind": panel.leds_kind, "list": leds, "fps": panel.fps, **({"vivid": panel.vivid} if panel.vivid else {})}
        if check := panel.key_check():
            caps["key_check"] = check
        if panel.dark() is not None:
            caps["switch"] = True
        self.painting = False
        if panel.title:
            self.devices[self.id]["name"] = panel.title
        self.devices[self.id]["gap"] = panel.gap
        self.ready = True
        usable = bool(panel.controls or panel.max_stages)
        self.publish(self.id, online=True, configurable=usable, error="" if usable else panel.note, caps=caps, settings=self._settings(), firmware=panel.firmware(),
                     battery=battery_state(battery) if battery else self.devices[self.id]["battery"])

    def _settings(self) -> dict:
        return {c.key: c.read() for c in self.panel.controls} | (self._stages() if self.panel.max_stages else {}) | (
            {} if self.panel.dark() is None else {"dark": self.panel.dark()})

    def _look_dark(self) -> bool:
        """Ob sich am Schalter für das Licht etwas geändert hat"""
        settings, now = self.devices[self.id]["settings"], self.panel.dark()
        if now is None or settings.get("dark") == now:
            return False
        settings["dark"] = now
        return True

    def _stages(self) -> dict:
        values, active = self.panel.stages()
        return {"stages": values, "stage_count": len(values), "stage": active}

    def handle(self, device_id: str, key: str, value) -> None:
        if not self.ready:
            raise Asleep()
        if key in self.panel.hidden:
            self.panel.hidden[key](value)
            if key != "lamp":
                self.manager.save()
                self.publish(self.id, caps={**self.devices[self.id]["caps"], "key_check": self.panel.key_check()}, settings=self._settings())
            return
        try:
            self.panel.check()
        except Asleep:
            self._sleep()
            raise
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
        self._look_dark()

    def draw(self, device_id: str, colors: dict[int, tuple[int, int, int]] | None) -> None:
        if self.ready and (colors is not None or self.painting):
            self.painting = colors is not None
            if self.again:
                self.panel.forget()
            self.panel.draw(colors)
            if self._look_dark():
                self.publish(self.id)

    def finish(self) -> None:
        if self.panel:
            if self.painting:
                self.panel.draw(None)
            self.panel.close()


def remembered(memory: dict, key: str, default):
    return lambda: memory.get(key, default)

