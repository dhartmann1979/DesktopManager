"""Gaming-Headsets über das Programm HeadsetControl.

HeadsetControl (https://github.com/Sapd/HeadsetControl, GPL-3.0) kennt die Protokolle vieler Headsets und nennt je Gerät,
was es kann. Daraus entstehen hier die Regler. Die Modellliste dient nur dazu, ein Headset auch dann zu erkennen, wenn
das Programm fehlt.
"""

from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import time

from . import brands
from .controls import Control
from .hid import VID_LOGITECH, HidNode
from .hidpp import LONG, Battery
from .panel import Asleep, Panel, PanelWorker, remembered
from .workers import PanelError

PROGRAM = "headsetcontrol"
NOTE = "Was das Headset nicht verrät, steht hier so, wie du es in DesktopManager zuletzt gewählt hast."
MISSING = ("Für Akku und Einstellungen dieses Headsets fehlt das Programm HeadsetControl. Installiere das Paket „headsetcontrol“, "
           "bei Arch und CachyOS aus dem AUR. DesktopManager findet es danach von selbst.")
UNKNOWN = "Dein HeadsetControl kennt dieses Headset noch nicht. Eine neuere Version kann helfen."
REFUSED = "Das Headset hat die Einstellung nicht angenommen. Ist es eingeschaltet?"

CORSAIR, STEELSERIES, ROCCAT = 0x1B1C, 0x1038, 0x1E7D
# Leerer Name: Hier zählt, wie sich das Gerät selbst nennt
MODELS: dict[tuple[int, int], str] = {
    **{(VID_LOGITECH, pid): name for pid, name in {
        0x0B2E: "Astro A20 X", 0x0B35: "Astro A20 X", 0x0B1C: "Astro A50 Gen 5", 0x0B21: "G325 Lightspeed", 0x0B18: "G522 Lightspeed",
        0x0A66: "G533", 0x0AC4: "G535", 0x0A5C: "G633", 0x0A89: "G635", 0x0A5B: "G933", 0x0A87: "G935", 0x0AB5: "G733", 0x0AFE: "G733",
        0x0B1F: "G733", 0x0A9B: "G431", 0x0A9C: "G432", 0x0A6D: "G433", 0x0A1F: "G930", 0x0AF7: "G PRO X 2 Lightspeed",
        0x0B45: "G PRO X 3 Lightspeed", 0x0AA7: "G PRO", 0x0AAA: "G PRO X", 0x0ABA: "G PRO X", 0x0AFB: "G PRO X 2", 0x0AFC: "G PRO X 2",
        0x0AAD: "Zone Wired", 0x0ADE: "Zone 750"}.items()},
    **{(CORSAIR, pid): name for pid, name in {
        0x0A38: "HS70 Wireless", 0x0A4F: "HS70 PRO Wireless", 0x0A51: "VOID Elite Wireless", 0x0A55: "VOID Elite Wireless",
        0x1B27: "VOID PRO", 0x2A08: "VOID Wireless V2", 0x2A02: "Virtuoso MAX Wireless", 0x0A97: "HS80 MAX Wireless",
        0x0A64: "Virtuoso XT", 0x0A62: "Virtuoso XT", 0x0A3E: "Virtuoso SE", 0x0A3D: "Virtuoso SE",
        **dict.fromkeys((0x1B1C, 0x0A14, 0x0A16, 0x0A17, 0x0A1D, 0x0A1A, 0x1B2A, 0x1B23, 0x1B29, 0x0A52, 0x0A2B, 0x0A75, 0x0A56), ""),
    }.items()},
    **{(STEELSERIES, pid): name for pid, name in {
        0x12B3: "Arctis 1 Wireless", 0x12B6: "Arctis 1 Wireless Xbox", 0x12D7: "Arctis 7X", 0x12D5: "Arctis 7P", 0x1260: "Arctis 7",
        0x12AD: "Arctis 7", 0x1252: "Arctis Pro", 0x1280: "Arctis Pro GameDAC", 0x12C2: "Arctis 9", 0x12C4: "Arctis 9",
        0x1290: "Arctis Pro Wireless", 0x12EC: "Arctis Nova 3", 0x2269: "Arctis Nova 3P Wireless", 0x226D: "Arctis Nova 3X Wireless",
        0x2232: "Arctis Nova 5", 0x2253: "Arctis Nova 5X", 0x2202: "Arctis Nova 7", 0x22A1: "Arctis Nova 7", 0x227E: "Arctis Nova 7",
        0x2206: "Arctis Nova 7X", 0x2258: "Arctis Nova 7X", 0x229E: "Arctis Nova 7X", 0x22AD: "Arctis Nova 7X", 0x22A4: "Arctis Nova 7X",
        0x22A5: "Arctis Nova 7X", 0x223A: "Arctis Nova 7 Diablo IV", 0x22A9: "Arctis Nova 7 Diablo IV", 0x227A: "Arctis Nova 7 WoW",
        0x220A: "Arctis Nova 7P", 0x22A7: "Arctis Nova 7P", 0x2298: "Arctis Nova 7P", 0x220E: "Arctis 7+", 0x2212: "Arctis 7+ PS5",
        0x2216: "Arctis 7+ Xbox", 0x2236: "Arctis 7+ Destiny", 0x12E0: "Arctis Nova Pro Wireless", 0x12E5: "Arctis Nova Pro Wireless X",
        0x2290: "Arctis Nova Pro Omni", 0x230A: "Arctis GameBuds"}.items()},
    (ROCCAT, 0x3A37): "Elo 7.1 Air", (ROCCAT, 0x3A34): "Elo 7.1 USB",
}
WIRED = {(VID_LOGITECH, p) for p in (0x0B2E, 0x0A5C, 0x0A89, 0x0A9B, 0x0A9C, 0x0A6D, 0x0AA7, 0x0AAA, 0x0AAD, 0x0ADE)} | {
    (CORSAIR, 0x0A62), (CORSAIR, 0x0A3D), (STEELSERIES, 0x1252), (STEELSERIES, 0x1280), (STEELSERIES, 0x12EC), (ROCCAT, 0x3A34)}

ANC = [[0, "Aus"], [1, "Geräusche unterdrücken"], [2, "Umgebung durchlassen"]]
# Fähigkeit: Aufruf, Art, Karte, Beschriftung, Wert vor der ersten Wahl, weitere Angaben
FEATURES: dict[str, tuple[str, str, str, str, int | bool | str, dict]] = {
    "CAP_SIDETONE": ("sidetone", "range", "Mikrofon", "Eigene Stimme mithören", 0, {"max": 128, "names": {"0": "aus"}}),
    "CAP_MICROPHONE_VOLUME": ("microphone-volume", "range", "Mikrofon", "Verstärkung im Headset", 64, {"max": 128}),
    "CAP_MICROPHONE_MUTE_LED_BRIGHTNESS": ("microphone-mute-led-brightness", "range", "Mikrofon", "Leuchte bei stummem Mikrofon", 3,
                                            {"max": 3, "names": {"0": "aus"}}),
    "CAP_NOISE_FILTER": ("noise-filter", "choice", "Mikrofon", "Rauschfilter", 0, {"options": [[0, "Aus"], [1, "Schwach"], [2, "Stark"]]}),
    "CAP_ROTATE_TO_MUTE": ("rotate-to-mute", "switch", "Mikrofon", "Stumm beim Hochklappen", True, {}),
    "CAP_HEADSET_VOLUME": ("volume", "range", "Ton", "Lautstärke im Headset", 128, {"max": 128}),
    "CAP_VOLUME_LIMITER": ("volume-limiter", "switch", "Ton", "Lautstärke begrenzen", False, {}),
    "CAP_ANC": ("anc", "choice", "Ton", "Umgebungsgeräusche", 0, {"options": ANC}),
    "CAP_ANC_STARTUP_MODE": ("anc-startup-mode", "choice", "Ton", "Umgebungsgeräusche beim Einschalten", 3,
                              {"options": [*ANC, [3, "Wie beim Ausschalten"]]}),
    "CAP_VOICE_PROMPTS": ("voice-prompt", "switch", "Ton", "Sprachansagen", True, {}),
    "CAP_BT_CALL_VOLUME": ("bt-call-volume", "choice", "Ton", "PC-Ton bei einem Anruf über Bluetooth", 0,
                            {"options": [[0, "Unverändert"], [1, "Leiser"], [2, "Stumm"]]}),
    "CAP_LIGHTS": ("light", "switch", "Beleuchtung", "Licht", True, {}),
    "CAP_LIGHT_COLOR": ("light-color", "color", "Beleuchtung", "Farbe", "#ffffff", {"hint": "Schaltet das Licht ein."}),
    "CAP_INACTIVE_TIME": ("inactive-time", "range", "Energie", "Ausschalten nach", 30, {"max": 90, "unit": "min", "names": {"0": "nie"}}),
    "CAP_BT_WHEN_POWERED_ON": ("bt-when-powered-on", "switch", "Energie", "Bluetooth beim Einschalten", False, {}),
}
PRESET_NAMES = {"flat": "Neutral", "bass boost": "Mehr Bass", "treble boost": "Mehr Höhen", "smiley": "Bass und Höhen", "v-shape": "Bass und Höhen",
                "focus": "Klare Stimmen"}
BATTERY_OFF = ("BATTERY_UNAVAILABLE", "BATTERY_ERROR", "BATTERY_TIMEOUT")


def installed() -> bool:
    return shutil.which(PROGRAM) is not None


def call(*args: str) -> dict:
    """Ruft HeadsetControl auf und liefert seine Antwort."""
    try:
        run = subprocess.run([PROGRAM, *args, "-o", "json"], capture_output=True, text=True, timeout=60, check=False)
        return json.loads(run.stdout)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise PanelError("HeadsetControl antwortet nicht.") from error
    except ValueError as error:
        raise PanelError(f"HeadsetControl meldet einen Fehler: {run.stderr.strip()[:200]}") from error


class Headset(Panel):
    note = NOTE

    def __init__(self, port, memory: dict, vid: int, pid: int):
        super().__init__(port, memory)
        self.ids = (f"0x{vid:04x}", f"0x{pid:04x}")
        self.filter: tuple[str, ...] = ()
        self.fresh: dict = {}
        self.level: Battery | None = None

    def start(self) -> None:
        self.controls = self._build(self._ask())

    def battery(self) -> Battery | None:
        self._ask()
        return self.level

    def due(self) -> float:
        return 0 if self.fresh else math.inf

    def poll(self, timeout: float = 0.1) -> dict:
        super().poll(timeout)
        changes, self.fresh = self.fresh, {}
        return changes

    def _ask(self) -> dict:
        """Fragt den ganzen Stand ab und merkt sich, was lesbar ist."""
        devices = call()["devices"]
        info = next((d for d in devices if (d["id_vendor"].lower(), d["id_product"].lower()) == self.ids), None)
        if info is None:
            raise PanelError(UNKNOWN)
        self.filter = ("-d", ":".join(i[2:] for i in self.ids)) if len(devices) > 1 else ()
        found = {"CAP_SIDETONE": info.get("sidetone", {}).get("level"), "CAP_HEADSET_VOLUME": info.get("headset_volume", {}).get("level"),
                 "CAP_NOISE_FILTER": info.get("noise_filter"), "preset": info.get("equalizer_preset")}
        for key, value in found.items():
            if value is not None and self.memory.get(key) != value:
                self.memory[key] = value
                self.fresh[key] = value
        self.level = None
        if battery := info.get("battery"):
            if battery["status"] in BATTERY_OFF:
                raise Asleep()
            if battery["level"] >= 0:
                self.level = Battery(battery["level"], battery["status"] == "BATTERY_CHARGING", millivolt=battery.get("voltage_mv"))
        return info

    def _build(self, info: dict) -> list[Control]:
        able = info["capabilities"]
        controls = [Control(cap, kind, group, label, remembered(self.memory, cap, default), self._writer(cap, option), **more)
                    for cap, (option, kind, group, label, default, more) in FEATURES.items() if cap in able]
        names = list(info.get("equalizer_presets", {}))
        count = max(len(names), info.get("equalizer_presets_count", 0))
        if "CAP_EQUALIZER_PRESET" in able and count:
            options = [[i, PRESET_NAMES.get(names[i], names[i].capitalize()) if i < len(names) else f"Vorlage {i + 1}"] for i in range(count)]
            controls.append(Control("preset", "choice", "Equalizer", "Klangbild", remembered(self.memory, "preset", 0),
                                    self._writer("preset", "equalizer-preset"), options=options))
        bands = info.get("equalizer")
        if "CAP_EQUALIZER" in able and bands:
            controls.append(self._curve(bands))
        return controls

    def _writer(self, key: str, option: str):
        def write(value) -> None:
            self._send(option, value[1:] if isinstance(value, str) else str(int(value)))
            self.memory[key] = value

        return write

    def _curve(self, bands: dict) -> Control:
        count = bands["bands"]
        ends = {0: "tief", count - 1: "hoch"}  # Die Frequenzen nennt das Programm nicht

        def write(values: list) -> None:
            self._send("equalizer", ",".join(f"{v:g}" for v in values))
            self.memory["curve"] = values

        old = [self.memory.get(f"band{i}", bands["baseline"]) for i in range(count)]  # bis Fassung 1.0.3 einzeln gemerkt
        stored = self.memory.get("curve")
        if stored is not None and len(stored) != count:
            del self.memory["curve"]
        return Control("curve", "curve", "Equalizer", "Klang im Headset", remembered(self.memory, "curve", old), write, min=bands["min"], max=bands["max"],
                       step=bands.get("step") or 1, unit="dB", hint="Ersetzt das Klangbild durch deine eigene Kurve.",
                       options=[[0, ends.get(i, str(i + 1))] for i in range(count)])

    def _send(self, option: str, value: str) -> None:
        actions = call(*self.filter, f"--{option}", value).get("actions", [])
        if not actions or any(action["status"] != "success" for action in actions):
            raise PanelError(REFUSED)


class HeadsetWorker(PanelWorker):
    INTERVAL = 60
    RETRY = 20  # Ein ausgeschaltetes Headset nicht ständig fragen, jede Frage startet ein Programm
    missing = False

    def __init__(self, manager, node: HidNode):
        ids = (node.vid, node.pid)
        vendor = brands.of(*ids, node.name)
        model = MODELS[ids] or re.sub(r"\b(gaming|usb|dongle|receiver|headset)\b", "", brands.strip(vendor, node.name), flags=re.IGNORECASE)
        super().__init__(manager, node, lambda port, memory: Headset(port, memory, *ids), device_id=f"{vendor}-{node.pid:04x}",
                         vendor=vendor, kind="headset", name=f"{brands.title(vendor)} {' '.join(model.split()) or 'Headset'}",
                         link="cable" if ids in WIRED else "radio")

    def tick(self) -> None:
        now = time.monotonic()
        if not self.ready and not self.refused and now >= self.next_check and self.missing != (not installed()):
            self.missing = not self.missing
            self.publish(self.id, online=self.missing, error=MISSING if self.missing else "")
        if self.missing:
            if now >= self.next_check:
                self.next_check = now + 5
            time.sleep(self.pause(only_errors=True))
            while self.port.read(0):
                pass
            return
        due = now >= self.next_check
        super().tick()
        if due and not self.ready:
            self.next_check = now + self.RETRY
        if self.refused and not self.devices[self.id]["online"]:
            self.publish(self.id, online=True)


def worker_for(manager, node: HidNode, nodes: list[HidNode]) -> HeadsetWorker | None:
    """Ein Headset hat oft mehrere Knoten. Es zählt nur der erste, den Rest erledigt HeadsetControl."""
    family = [n for n in nodes if (n.vid, n.pid, n.place) == (node.vid, node.pid, node.place)]
    return HeadsetWorker(manager, node) if node is min(family, key=lambda n: (n.interface, n.path)) else None


def served(node: HidNode, nodes: list[HidNode]) -> bool:
    """Ob HeadsetControl zuständig ist. Logitech-Headsets mit HID++ bedient DesktopManager selbst."""
    if (node.vid, node.pid) not in MODELS or node.bluetooth:
        return False
    return node.vid != VID_LOGITECH or not any(
        n.has(output=LONG) and n.has(input=LONG) for n in nodes if (n.vid, n.pid, n.place) == (node.vid, node.pid, node.place))
