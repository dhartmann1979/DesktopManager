"""Gegenstelle der nachgebauten Windows-Bibliotheken aus tools/bruecke.

Die DLL läuft im Spiel unter Proton und verbindet sich über TCP. Je Zeile kommt ein JSON-Objekt: zuerst
``{"api": "logitech", "app": "Spiel.exe"}``, danach der jeweils neueste Stand. Die Chroma-DLL schickt Effekte wie die
REST-Schnittstelle, die anderen schicken fertige Farben: ``keys`` (HID-Code -> 0xRRGGBB), ``base`` und ``zones``.
"""

from __future__ import annotations

import json
import socketserver

from . import frame as f
from .chroma import DEVICES, Effect, Session
from .frame import Frame, rgb
from .source import Source

LIMIT = 256 * 1024
NAMES = {"logitech": "Logitech LED", "corsair": "Corsair iCUE", "lightfx": "Alienware LightFX"}
ZONES = {"mouse", "headset", "mousemat", "keypad", "other"}


class Painted(Source):
    def __init__(self, api: str, name: str):
        super().__init__(name)
        self.api = NAMES[api]
        self.shown = Frame()

    def take(self, raw: dict) -> None:
        found = Frame()
        if isinstance(raw.get("base"), int):
            found.base = rgb(raw["base"])
        for usage, color in (raw.get("keys") or {}).items():
            found.keys[int(usage)] = rgb(color)
        for kind, cells in (raw.get("zones") or {}).items():
            if kind in ZONES and cells:
                found.areas[kind] = [(float(x), float(y), rgb(c)) for x, y, c in cells[:200]]
        self.shown = found
        self.touch(changed=True)

    def frame(self, t: float) -> Frame:
        return self.shown


class Line(socketserver.StreamRequestHandler):
    """Eine Verbindung aus einem Spiel"""

    def handle(self) -> None:
        source: Source | None = None
        try:
            while line := self.rfile.readline(LIMIT):
                if not line.endswith(b"\n"):
                    return
                try:
                    raw = json.loads(line)
                    if source is None:
                        source = self._greet(raw)
                    elif isinstance(source, Session):
                        if raw["device"] in DEVICES:
                            source.show(Effect(raw["device"], raw))
                    else:
                        source.take(raw)
                except (ValueError, TypeError, KeyError, AttributeError):
                    if source is None:
                        return
        except OSError:
            pass
        finally:
            if source:
                source.close()

    def _greet(self, raw: dict) -> Source:
        name = str(raw.get("app") or "Spiel").replace("\\", "/").rsplit("/", 1)[-1][:80]
        name = f.nice(name)
        source = Session(name, silence=float("inf")) if raw["api"] == "chroma" else Painted(raw["api"], name)
        self.server.games.add(source)
        return source
