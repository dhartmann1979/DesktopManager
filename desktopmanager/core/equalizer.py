"""Equalizer auf dem Rechner, für jedes Headset, das seinen eigenen nicht verrät.

Je Headset läuft ein kleines eigenes ``pipewire`` mit dem Modul filter-chain. Es meldet sich als „smart filter“ an: WirePlumber
(ab 0.5) hängt es von selbst vor den Ausgang des Headsets und sonst nirgends. Standardausgabe und Lautstärke bleiben, wie sie sind,
und endet das Programm, läuft der Ton wieder direkt. Werte ändert ``pw-cli`` im laufenden Betrieb, ohne den Ton zu unterbrechen.
https://pipewire.pages.freedesktop.org/wireplumber/policies/smart_filters.html
"""

from __future__ import annotations

import cmath
import itertools
import json
import logging
import math
import re
import shutil
import subprocess
import time
from pathlib import Path

from .workers import PanelError

log = logging.getLogger(__name__)

BANDS = (31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000)
RANGE, STEP = 12, 0.5
Q = 1.41  # eine Oktave breit, so weit liegen die Bänder auseinander
RATE = 48000
NAME = "desktopmanager.eq."
RETRY = 10  # Pause nach einem Fehlstart
OLD = "Dafür braucht es PipeWire mit WirePlumber ab Version 0.5."
FAILED = "Der Equalizer von PipeWire ist nicht gestartet."
# Klangbilder als Stützstellen aus Frequenz und Dezibel. So passen sie auf jede Zahl von Bändern.
PRESETS = (
    ("Neutral", "minus", ((1000, 0),)),
    ("Mehr Bass", "levels", ((31, 6), (62, 5.5), (125, 4), (250, 1.5), (500, 0), (16000, 0))),
    ("Schritte hören", "target", ((31, -6), (62, -5), (125, -3), (250, -1), (500, 0), (1000, 1.5), (2000, 4), (4000, 5), (8000, 2.5), (16000, 0))),
    ("Klare Stimmen", "mic", ((31, -5), (62, -4), (125, -2), (250, 0), (500, 1.5), (1000, 3), (2000, 3.5), (4000, 2), (8000, 0), (16000, -1))),
    ("Musik", "sound", ((31, 4), (62, 3), (125, 1.5), (250, 0), (500, -1), (1000, -0.5), (2000, 0.5), (4000, 1.5), (8000, 3), (16000, 3.5))),
    ("Film", "display", ((31, 5), (62, 4), (125, 2), (250, 0), (500, 0), (1000, 1), (2000, 2), (4000, 1.5), (8000, 1), (16000, 1.5))),
    ("Leise hören", "moon", ((31, 6), (62, 4.5), (125, 2.5), (250, 1), (500, 0), (1000, 0), (2000, 0.5), (4000, 1.5), (8000, 3), (16000, 4))),
    ("Weniger Schärfe", "drop", ((31, 0), (1000, 0), (2000, -1), (4000, -3), (8000, -4.5), (16000, -3))),
)
# So nennt pactl die Kanäle, so heißen sie bei PipeWire
CHANNELS = {"mono": "MONO", "front-left": "FL", "front-right": "FR", "front-center": "FC", "lfe": "LFE", "rear-left": "RL", "rear-right": "RR",
            "rear-center": "RC", "side-left": "SL", "side-right": "SR", "front-left-of-center": "FLC", "front-right-of-center": "FRC"}


def clean(gains) -> list[float]:
    """Werte aus der Einstellungsdatei. Was nicht passt, wird neutral."""
    gains = gains if isinstance(gains, list) else []
    good = [float(g) if isinstance(g, (int, float)) and math.isfinite(g) else 0.0 for g in gains[: len(BANDS)]]
    return [max(-RANGE, min(RANGE, g)) for g in good] + [0.0] * (len(BANDS) - len(good))


def headroom(gains: list[float]) -> float:
    """Faktor, mit dem auch die lauteste Stelle der Kurve nicht übersteuert. Nachbarbänder addieren sich, deshalb wird gerechnet."""
    peak = 0.0
    for place in range(121):
        z = cmath.exp(-2j * math.pi * 20 * 1000 ** (place / 120) / RATE)
        total = 1.0
        for hz, gain in zip(BANDS, gains):
            if gain:
                a, w = 10 ** (gain / 40), 2 * math.pi * hz / RATE
                alpha, turn = math.sin(w) / (2 * Q), -2 * math.cos(w)
                total *= abs((1 + alpha * a + turn * z + (1 - alpha * a) * z * z) / (1 + alpha / a + turn * z + (1 - alpha / a) * z * z))
        peak = max(peak, 20 * math.log10(total))
    return 10 ** (-peak / 20)


def supported(server: str) -> bool:
    """Ob PipeWire läuft und WirePlumber neu genug ist."""
    if "PipeWire" not in server or not all(map(shutil.which, ("pipewire", "pw-cli", "wireplumber"))):
        return False
    try:
        text = subprocess.run(["wireplumber", "--version"], capture_output=True, text=True, timeout=5, check=False).stdout
    except (OSError, subprocess.TimeoutExpired):
        return False
    versions = [tuple(map(int, found)) for found in re.findall(r"(\d+)\.(\d+)", text)]
    return bool(versions) and max(versions) >= (0, 5)


def config(name: str, title: str, sink: str, channels: list[str], gains: list[float]) -> str:
    """Einstellungen für das eigene PipeWire. JSON ist dort eine erlaubte Schreibweise."""
    nodes = [{"type": "builtin", "name": "pre", "label": "linear", "control": {"Mult": headroom(gains), "Add": 0.0}}]
    nodes += [{"type": "builtin", "name": f"b{i}", "label": "bq_peaking", "control": {"Freq": float(hz), "Q": Q, "Gain": gain}}
              for i, (hz, gain) in enumerate(zip(BANDS, gains))]
    links = [{"output": f"{a['name']}:Out", "input": f"{b['name']}:In"} for a, b in itertools.pairwise(nodes)]
    chain = {
        "node.description": title, "media.name": title, "filter.graph": {"nodes": nodes, "links": links},
        "audio.channels": len(channels), "audio.position": channels,
        "capture.props": {"node.name": name, "media.class": "Audio/Sink", "priority.session": 0, "filter.smart": True, "filter.smart.name": name,
                          "filter.smart.target": {"node.name": sink}},
        "playback.props": {"node.name": name + ".out", "node.passive": True},
    }
    return json.dumps({
        "context.properties": {"log.level": 1},
        "context.spa-libs": {"audio.convert.*": "audioconvert/libspa-audioconvert", "support.*": "support/libspa-support"},
        "context.modules": [
            {"name": "libpipewire-module-rt", "flags": ["ifexists", "nofail"]}, {"name": "libpipewire-module-protocol-native"},
            {"name": "libpipewire-module-client-node"}, {"name": "libpipewire-module-adapter"},
            {"name": "libpipewire-module-filter-chain", "args": chain}],
    }, indent=1, ensure_ascii=False)


class Filter:
    """Das laufende Filterprogramm eines Headsets"""

    def __init__(self, folder: Path, key: str, title: str, sink: str, channels: list[str]):
        self.folder, self.name, self.title, self.sink, self.channels = folder, NAME + key, title, sink, channels
        self.process: subprocess.Popen | None = None
        self.shown: list[float] | None = None
        self.started = -math.inf

    @property
    def place(self) -> tuple:
        return self.sink, self.channels

    @property
    def alive(self) -> bool:
        return self.process is not None and self.process.poll() is None

    def show(self, gains: list[float]) -> None:
        """Startet das Programm oder ändert seine Werte im laufenden Betrieb."""
        if not self.alive:
            self._start(gains)
        elif gains != self.shown:
            values = ["pre:Mult", headroom(gains)]
            for place, gain in enumerate(gains):
                values += [f"b{place}:Gain", gain]
            try:
                run = subprocess.run(["pw-cli", "s", self.name, "Props", json.dumps({"params": values})], capture_output=True, timeout=5, check=False)
            except (OSError, subprocess.TimeoutExpired) as error:
                raise PanelError("PipeWire hat die Kurve nicht übernommen.") from error
            if run.returncode or b"rror" in run.stderr:
                raise PanelError("PipeWire hat die Kurve nicht übernommen.")
        self.shown = list(gains)

    def _start(self, gains: list[float]) -> None:
        if time.monotonic() < self.started + RETRY:
            raise PanelError(FAILED)
        self.started = time.monotonic()
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            path = self.folder / f"{self.name}.conf"
            path.write_text(config(self.name, self.title, self.sink, self.channels, gains))
            command = ["pipewire", "-c", str(path)]
            if shutil.which("setpriv"):  # stürzt die App ab, soll kein Filter übrig bleiben
                command = ["setpriv", "--pdeathsig", "TERM", *command]
            self.process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as error:
            raise PanelError(FAILED) from error
        self._ready()

    def _ready(self) -> None:
        """Wartet, bis der Filter angemeldet ist. Vorher kämen Änderungen nicht an."""
        for _ in range(40):
            if not self.alive:
                raise PanelError(FAILED)
            try:
                nodes = subprocess.run(["pw-cli", "ls", "Node"], capture_output=True, text=True, timeout=5, check=False).stdout
            except (OSError, subprocess.TimeoutExpired) as error:
                raise PanelError(FAILED) from error
            if f'"{self.name}"' in nodes:
                return
            time.sleep(0.05)
        self.stop()
        self.started = time.monotonic()
        raise PanelError(FAILED)

    def stop(self) -> None:
        self.started = -math.inf  # nach dem Ausschalten geht es sofort wieder an
        if self.alive:
            self.process.terminate()
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self.process = None
