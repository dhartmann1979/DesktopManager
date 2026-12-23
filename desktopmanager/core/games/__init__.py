"""Spiele steuern das Licht: nimmt an, was Spiele schicken, und reicht es an das Lichtstudio weiter.

``Games`` hält die Anschlüsse offen, alle nur auf diesem Rechner erreichbar. Jede Anmeldung ist eine ``Source``. Leuchtet
eine, zeigt das Studio ihr Bild auf den Geräten, danach kehrt das eigene Licht zurück.
"""

from __future__ import annotations

import logging
import math
import socketserver
import threading
import time

from . import bridge, chroma, gamesense, orgb, proton, states
from .frame import Frame, render
from .source import HOST, Source

log = logging.getLogger(__name__)

PORTS = {"chroma": chroma.PORT, "local": 54237, "bridge": 54238, "openrgb": 6742}
DEFAULTS = {"on": True, "openrgb": False, "skip": []}


class Games:
    def __init__(self, config: dict, devices=list, ports: dict | None = None, *, demo: bool = False):
        self.config = config
        self.devices = devices
        self.ports = {**PORTS, **(ports or {})}
        self.changed = lambda: None  # für die Oberfläche
        self.wake = lambda: None  # weckt das Studio
        self.problems: dict[str, str] = {}
        self.sources: list[Source] = []
        self._servers: dict[str, socketserver.BaseServer] = {}
        self._lock = threading.RLock()
        self._last: Source | None = None
        self.started_at = time.monotonic()
        self.chroma, self.gamesense, self.states = chroma.Rest(self), gamesense.Engine(self), states.States(self)
        self.library = proton.Demo(self) if demo else proton.Library(self)

    # ---- Anschlüsse ----

    def apply(self) -> None:
        """Öffnet und schließt die Anschlüsse nach den Einstellungen"""
        on = self.config["on"]
        wanted = {"chroma": on, "local": on, "bridge": on, "openrgb": on and self.config["openrgb"]}
        with self._lock:
            for name, needed in wanted.items():
                if needed and name not in self._servers:
                    self._open(name)
                elif not needed:
                    self.problems.pop(name, None)
                    if server := self._servers.pop(name, None):
                        server.shut()
            if not on:
                for source in self.sources:
                    source.close()
        self.wake()
        self.changed()

    def _open(self, name: str) -> None:
        from . import web  # erst hier, weil der HTTP-Teil von Python viel mitlädt

        address = HOST, self.ports[name]
        try:
            if name in ("chroma", "local"):
                server = web.Web(address, web.Handler)
                server.route = self.chroma.answer if name == "chroma" else self._local
            else:
                server = web.Plain(address, bridge.Line if name == "bridge" else orgb.Client)
                server.games = self
        except OSError as error:
            log.info("Anschluss %d: %s", address[1], error)
            self.problems[name] = f"Anschluss {address[1]} ist schon belegt."
            return
        self.problems.pop(name, None)
        self.ports[name] = server.server_address[1]
        self._servers[name] = server
        threading.Thread(target=server.run, name=f"spiele-{name}", daemon=True).start()

    def serves(self, name: str) -> bool:
        return name in self._servers

    def stop(self) -> None:
        with self._lock:
            servers, self._servers = list(self._servers.values()), {}
        for server in servers:
            server.shut()

    def _local(self, method: str, path: str, body) -> tuple[int, object]:
        if path.startswith("/spielstand/"):
            return self.states.answer(method, path.removeprefix("/spielstand/"), body)
        return self.gamesense.answer(method, path, body)

    # ---- Quellen ----

    def add(self, source: Source) -> None:
        with self._lock:
            self.sources = [s for s in self.sources if not s.gone] + [source]
        source.notify = self.wake
        self.changed()

    def current(self) -> tuple[Source, Frame] | None:
        """Die Quelle, die zuletzt Farben geschickt hat, mit ihrem jetzigen Bild"""
        if not self.config["on"]:
            return None
        now, found = time.monotonic() - self.started_at, None
        for source in sorted(self.sources, key=lambda s: s.changed_at, reverse=True):
            if not source.gone and (frame := source.frame(now)):
                found = source, frame
                break
        if (found and found[0]) is not self._last:
            self._last = found[0] if found else None
            self.changed()
        return found

    def covers(self, device: dict) -> bool:
        """Darf ein Spiel dieses Gerät beleuchten? Wer sein Licht ausgeschaltet hat, will es dunkel."""
        light = device["settings"].get("lighting")
        dark = isinstance(light, dict) and light.get("effect") == "off"
        return bool(device["caps"].get("leds")) and device["id"] not in self.config["skip"] and not dark

    def frames(self, frame: Frame, devices: list[dict]) -> dict[str, dict]:
        return {device["id"]: render(frame, device) for device in devices}

    def change(self, values: dict) -> None:
        self.config.update(clean({**self.config, **values}))
        self.apply()

    # ---- Oberfläche ----

    def state(self) -> dict:
        last = self._last if self._last and not self._last.gone else None
        return {
            **{key: self.config[key] for key in DEFAULTS}, "problems": self.problems,
            "playing": {"name": last.name, "api": last.api} if last else None,
            "connected": [{"name": s.name, "api": s.api} for s in self.sources if not s.gone],
            "library": self.library.found, "busy": self.library.busy,
        }

    def demo(self) -> None:
        """Vorführung: schickt acht Sekunden lang ein Spiel über denselben Weg wie ein echtes"""
        self.add(Demo())
        self.wake()


class Demo(Source):
    api = "Vorführung"

    def __init__(self):
        super().__init__("Vorführung", math.inf)

    @property
    def gone(self) -> bool:
        return time.monotonic() - self.seen > 8

    @property
    def moving(self) -> bool:
        return True

    def frame(self, t: float) -> Frame:
        state = states.State("cs2")
        gone = time.monotonic() - self.seen
        life = max(8, 100 - gone * 13)
        state.data = {
            "map": {"name": "x"}, "round": {"phase": "live"},
            "player": {"activity": "playing", "team": "CT" if gone < 4 else "T",
                       "state": {"health": life, "burning": 200 if 5 < gone < 5.6 else 0, "flashed": 255 * max(0, 1 - abs(gone - 3))},
                       "weapons": {"w": {"state": "active", "ammo_clip": 30 - gone * 8 % 30, "ammo_clip_max": 30}}}}
        return state.frame(t)


def clean(raw) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    skip = raw.get("skip")
    return {"on": bool(raw.get("on", True)), "openrgb": bool(raw.get("openrgb", False)),
            "skip": [d for d in skip if isinstance(d, str)] if isinstance(skip, list) else []}
