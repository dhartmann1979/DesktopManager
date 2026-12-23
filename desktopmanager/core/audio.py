"""Lautstärke, Mikrofon und Bluetooth-Klang von Headsets über den Soundserver (PipeWire oder PulseAudio).

Das geht bei jedem Headset, auch wenn sein eigenes Protokoll nicht bekannt ist. Gesteuert wird mit ``pactl``,
Änderungen meldet ``pactl subscribe``.
"""

from __future__ import annotations

import json
import logging
import os
import queue
import re
import subprocess
import threading
from dataclasses import dataclass, field

from . import beyer, brands
from .controls import Control
from .workers import PanelError

log = logging.getLogger(__name__)

RETRY = 10
# Hersteller wie ASUS bauen auch den Klang auf Mainboards. Ein Headset verrät sich durch Bauform oder Namen.
WORDS = re.compile(r"head(set|phone)|kopfhörer|arctis|virtuoso|\bvoid\b|\bhs\d\d|\bdelta\b|\bcetra\b|\btheta\b|\belo\b|"
                   r"stealth|kraken|\bnari\b|barracuda|blackshark|\bg\d{3}\b|pro x", re.IGNORECASE)
ANALOG = ("beyerdynamic MMX 100", "beyerdynamic MMX 150", "beyerdynamic MMX 300", "beyerdynamic MMX 300 PRO",
          "beyerdynamic MMX 330 PRO", "Anderes Headset")


@dataclass
class Headset:
    key: str
    name: str
    vendor: str
    usb: str = ""
    link: str = "cable"
    sink: dict = field(default_factory=dict)
    source: dict = field(default_factory=dict)
    card: dict = field(default_factory=dict)
    default: bool = False

    def controls(self, run) -> list[Control]:
        found = [Control("audio_volume", "range", "Ton", "Lautstärke", lambda: _percent(self.sink),
                         lambda v: run("set-sink-volume", self.sink["name"], f"{v}%"), max=100, unit="%"),
                 Control("audio_mute", "switch", "Ton", "Ton aus", lambda: self.sink["mute"],
                         lambda v: run("set-sink-mute", self.sink["name"], str(int(v)))),
                 Control("audio_default", "switch", "Ton", "Für alle Programme benutzen", lambda: self.default, self._default(run),
                         hint="Macht das Headset zur Standardausgabe.")]
        if self.source:
            found += [Control("audio_mic", "range", "Mikrofon", "Empfindlichkeit", lambda: _percent(self.source),
                              lambda v: run("set-source-volume", self.source["name"], f"{v}%"), max=100, unit="%"),
                      Control("audio_mic_mute", "switch", "Mikrofon", "Stummschalten", lambda: self.source["mute"],
                              lambda v: run("set-source-mute", self.source["name"], str(int(v))))]
        profiles = self.profiles()
        if len(profiles) > 1:
            names = [name for name, _ in profiles]
            found.append(Control("audio_profile", "choice", "Ton", "Bluetooth-Klang", lambda: names.index(self.card["active_profile"]),
                                 lambda v: run("set-card-profile", self.card["name"], names[v]),
                                 hint="Mit Mikrofon klingt Musik über Bluetooth dumpfer. Zum Hören das Profil ohne Mikrofon nehmen.",
                                 options=[[i, text] for i, (_, text) in enumerate(profiles)]))
        return found

    def _default(self, run):
        def write(on: bool) -> None:
            if not on:
                raise ValueError("Wähle dafür in den Systemeinstellungen eine andere Ausgabe.")
            run("set-default-sink", self.sink["name"])
            if self.source:
                run("set-default-source", self.source["name"])

        return write

    def profiles(self) -> list[tuple[str, str]]:
        if self.link != "bluetooth" or not self.card:
            return []
        return [(name, p["description"]) for name, p in self.card["profiles"].items()
                if name != "off" and (p.get("available", True) or name == self.card["active_profile"])]


def _percent(end: dict) -> int:
    return min(100, max(int(v["value_percent"].strip().rstrip("%")) for v in end["volume"].values()))


def _number(text: str) -> int:
    try:
        return int(str(text), 16)
    except ValueError:
        return 0


def find(sinks: list[dict], sources: list[dict], cards: list[dict], default: str, analog: str = "") -> list[Headset]:
    """Alle Headsets unter den Ausgängen. ``analog`` ist der Name eines Headsets am Klinkenanschluss."""
    found = []
    for sink in sinks:
        info = sink["properties"]
        vid, pid = _number(info.get("device.vendor.id", "")), _number(info.get("device.product.id", ""))
        bus = info.get("device.bus", "")
        name = info.get("device.product.name") or info.get("device.description") or sink.get("description", "")
        if bus == "bluetooth" or "api.bluez5.address" in info:
            link, name = "bluetooth", info.get("device.alias") or info.get("device.description") or name
        elif bus == "usb":
            link = "radio" if beyer.adapter(name) else "cable"
        else:
            continue
        vendor = brands.of(vid, pid, name)
        shape = info.get("device.form_factor", "") + " " + info.get("device.form-factor", "")
        if vendor == "other" or not (vendor == "beyerdynamic" or "head" in shape or WORDS.search(name)):
            continue
        title = f"{brands.title(vendor)} {brands.strip(vendor, name) or 'Headset'}"
        found.append(Headset(re.sub(r"\W+", "-", title).strip("-").lower(), title, vendor, f"{vid:04x}:{pid:04x}" if pid else "", link, sink))
    if analog:
        inside = [s for s in sinks if s["properties"].get("device.bus") == "pci" and "hdmi" not in s["name"].lower()]
        if inside:
            sink = next((s for s in inside if s["name"] == default), inside[0])
            found.append(Headset("klinke", analog, brands.named(analog) or "other", sink=sink))
    for headset in found:
        card = headset.sink["properties"].get("device.name", "")
        headset.default = headset.sink["name"] == default
        headset.card = next((c for c in cards if card and c["name"] == card), {})
        headset.source = next((s for s in sources if card and s["properties"].get("device.name") == card
                               and s["properties"].get("device.class") != "monitor"), {})
    return found


class Audio(threading.Thread):
    """Hält den Stand aller Headsets aktuell und ruft ``changed`` bei Änderungen auf."""

    def __init__(self, config, changed, report):
        super().__init__(name="ton", daemon=True)
        self.config, self.changed, self.report = config, changed, report
        self.headsets: list[Headset] = []
        self.jobs: queue.Queue = queue.Queue()
        self.stopping = False
        self.watcher: subprocess.Popen | None = None

    # ---- pactl ----

    @staticmethod
    def _pactl(*args: str) -> str:
        try:
            run = subprocess.run(["pactl", *args], capture_output=True, text=True, timeout=5, check=False, env={**os.environ, "LC_ALL": "C.UTF-8"})
        except (OSError, subprocess.TimeoutExpired) as error:
            raise PanelError("Der Soundserver antwortet nicht.") from error
        if run.returncode:
            raise PanelError(f"Der Soundserver hat abgelehnt: {run.stderr.strip()}")
        return run.stdout

    def _list(self, what: str) -> list[dict]:
        return json.loads(self._pactl("-f", "json", "list", what) or "[]")

    def refresh(self) -> None:
        default = json.loads(self._pactl("-f", "json", "info"))["default_sink_name"]
        self.headsets = find(self._list("sinks"), self._list("sources"), self._list("cards"), default, self.config.data["analog_headset"])
        self.changed()

    # ---- Thread ----

    def run(self) -> None:
        while not self.stopping:
            try:
                self.refresh()
                self._watch()
            except (PanelError, ValueError, KeyError) as error:
                log.info("Ton: %s", error)
                self.headsets = []
            self._work(RETRY)

    def _watch(self) -> None:
        self.watcher = subprocess.Popen(["pactl", "subscribe"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                                        env={**os.environ, "LC_ALL": "C"})
        reader = threading.Thread(target=self._events, args=(self.watcher,), daemon=True)
        reader.start()
        while reader.is_alive() and not self.stopping:
            self._work(RETRY)

    def _events(self, watcher: subprocess.Popen) -> None:
        for line in watcher.stdout:
            if re.search(r" on (sink|source|card|server)\b", line):
                self.jobs.put(None)
        self.jobs.put(None)

    def _work(self, seconds: float) -> None:
        """Wartet auf Aufträge und Meldungen und liest danach einmal neu."""
        try:
            jobs = [self.jobs.get(timeout=seconds)]
        except queue.Empty:
            return
        while not self.jobs.empty():
            jobs.append(self.jobs.get_nowait())
        orders = [job for job in jobs if job]
        for place, (key, device_id, name, value) in enumerate(orders):
            if any(later[:3] == (key, device_id, name) for later in orders[place + 1 :]):
                self.report(device_id, name, "")
                continue
            try:
                headset = next(h for h in self.headsets if h.key == key)
                control = next(c for c in headset.controls(self._pactl) if c.key == name)
                control.write(control.clean(value))
                self.refresh()
                self.report(device_id, name, "")
            except StopIteration:
                self.report(device_id, name, "Das Headset ist nicht mehr da.")
            except (PanelError, ValueError) as error:
                self.report(device_id, name, str(error))
        if not self.stopping and not orders:
            self.refresh()

    def submit(self, key: str, device_id: str, name: str, value) -> None:
        self.jobs.put((key, device_id, name, value))

    def stop(self) -> None:
        self.stopping = True
        if self.watcher:
            self.watcher.terminate()
        self.jobs.put(None)


def merge(devices: dict[str, dict], headsets: list[Headset], model) -> dict[str, str]:
    """Hängt die Tonregler an das passende Gerät oder legt eines an. Liefert je Gerät den Schlüssel des Headsets."""
    owners = {}
    for headset in headsets:
        same = (s for s in devices.values() if s["vendor"] == headset.vendor and s["kind"] == "headset"
                and (headset.usb and s["usb"] == headset.usb or model(s) == model({"vendor": headset.vendor, "name": headset.name})))
        state = next(same, None)
        if state is None or state["id"] in owners:
            state = {"id": f"audio-{headset.key}", "vendor": headset.vendor, "kind": "headset", "name": headset.name, "access": True,
                     "online": True, "configurable": False, "battery": None, "firmware": "", "error": "", "caps": {}, "settings": {},
                     "usb": headset.usb, "link": headset.link}
        state = dict(state)
        controls = headset.controls(None)
        caps = dict(state["caps"])
        if not state["configurable"]:
            caps |= {"note": state["error"] or "Diese Regler gehören zum Ton deines Rechners. Einen Equalizer im Headset stellen sie nicht ein.",
                     "effects": []}
        caps["controls"] = [*caps.get("controls", []), *(c.public() for c in controls)]
        state.update(caps=caps, settings={**state["settings"], **{c.key: c.read() for c in controls}}, configurable=True, error="")
        devices[state["id"]] = state
        owners[state["id"]] = headset.key
    return owners
