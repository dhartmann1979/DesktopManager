"""Mäuse über den Dienst ratbagd aus libratbag.

Er kennt das Protokoll der älteren Roccat Kone und vieler Mäuse mit SinoWealth-Chip, die kleine Marken verkaufen.
Gesprochen wird über D-Bus mit ``busctl``. Welche Einstellungen eine Maus hat, sagt der Dienst.
"""

from __future__ import annotations

import itertools
import json
import math
import subprocess
import time

from .controls import Control
from .panel import Panel
from .workers import READ_ONLY, PanelError

SERVICE = "org.freedesktop.ratbag1"
MODELS = {
    (0x1E7D, 0x2E24): "Kone EMP", (0x1E7D, 0x2DC2): "Kone Pure Optical", (0x1E7D, 0x2DBE): "Kone Pure", (0x1E7D, 0x2DCB): "Kone Pure Military",
    (0x1E7D, 0x2E22): "Kone XTD", **{(0x258A, pid): "" for pid in (0x0012, 0x0027, 0x0029, 0x0033, 0x0036, 0x0051, 0x1007)},
}
MISSING = ("Zum Einstellen dieser Maus fehlt der Dienst ratbagd. Installiere das Paket „libratbag“, bei Arch und CachyOS mit "
           "„sudo pacman -S libratbag“, und starte DesktopManager neu.")
SPECIAL = 1 << 30
# Reihenfolge wie in libratbag, ab SPECIAL + 1
ACTIONS = ("Doppelklick", "Mausrad nach links", "Mausrad nach rechts", "Mausrad hoch", "Mausrad runter", "Rasterung umschalten",
           "DPI-Stufe weiter", "DPI-Stufe zurück", "DPI höher", "DPI niedriger", "Zweite DPI, solange gedrückt", "DPI-Stufe ab Werk",
           "Profil weiter", "Profil zurück", "Nächstes Profil", "Voriges Profil", "Zweite Belegung", "Akkustand")
CLICKS = {1: "Linksklick", 2: "Rechtsklick", 3: "Mausrad-Klick", 4: "Zurück", 5: "Vorwärts"}
LIGHT = {0: "Aus", 1: "Dauerlicht", 2: "Farbwechsel", 3: "Atmen"}
OWN = -1  # Tastenkürzel oder Makro, das DesktopManager nur stehen lässt


class Bus:
    """Ruft ratbagd auf. ``call`` ist in den Tests austauschbar."""

    def __init__(self, service: str = SERVICE):
        self.service = service
        self.root = "/" + service.replace(".", "/")

    def call(self, *args: str) -> str:
        try:
            run = subprocess.run(["busctl", "--system", "--json=short", *args], capture_output=True, text=True, timeout=30, check=False)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise PanelError("Der Dienst ratbagd antwortet nicht.") from error
        if run.returncode:
            missing = "not provided" in run.stderr or "not activatable" in run.stderr
            raise PanelError(MISSING if missing else f"ratbagd hat abgelehnt: {run.stderr.strip()}")
        return run.stdout

    def get(self, path: str) -> dict:
        data = json.loads(self.call("call", self.service, path, "org.freedesktop.DBus.Properties", "GetAll", "s", ""))["data"][0]
        return {name: value["data"] for name, value in data.items()}

    def set(self, path: str, kind: str, name: str, *value: str) -> None:
        self.call("set-property", self.service, path, f"{self.service}.{kind}", name, *value)

    def run(self, path: str, kind: str, method: str) -> None:
        self.call("call", self.service, path, f"{self.service}.{kind}", method)


class RatbagMouse(Panel):
    note = "Diese Maus bedient DesktopManager über den Dienst ratbagd. Umstellungen an der Maus selbst erscheinen erst nach dem nächsten Einstecken."

    def __init__(self, port, memory: dict, vid: int, pid: int, bus: Bus | None = None):
        super().__init__(port, memory)
        self.usb = f"usb:{vid:04x}:{pid:04x}"
        self.bus = bus or Bus()
        self.device = self.profile = ""
        self.info: dict = {}
        self.changes: dict = {}
        self.version = ""

    # ---- Lesen ----

    def start(self) -> None:
        for path in self.bus.get(self.bus.root)["Devices"]:
            info = self.bus.get(path)
            if info["Model"].startswith(self.usb):
                self.device, self.title, self.version = path, info["Name"], info.get("FirmwareVersion", "")
                break
        else:
            raise PanelError(READ_ONLY)
        self._read()
        self.controls = self._build()
        if self.info["stages"]:
            values = self.info["stages"][0]["Resolutions"]
            self.dpi = (values[0], values[-1], min((b - a for a, b in itertools.pairwise(values)), default=1))
            self.max_stages = len(self.info["stages"])
            self.fixed_stages = not all(2 in s["Capabilities"] for s in self.info["stages"])

    def _read(self) -> None:
        profiles = [{"path": path, **self.bus.get(path)} for path in self.bus.get(self.device)["Profiles"]]
        now = next((p for p in profiles if p["IsActive"]), profiles[0])
        self.profile = now["path"]
        self.info = {**now, "profiles": profiles, **{
            key: [{"path": path, **self.bus.get(path)} for path in now[name]]
            for key, name in (("stages", "Resolutions"), ("buttons", "Buttons"), ("leds", "Leds"))}}

    def firmware(self) -> str:
        return self.version

    def due(self) -> float:
        return 0 if self.changes else math.inf

    def poll(self, timeout: float = 0.1) -> dict:
        super().poll(timeout)
        changes, self.changes = self.changes, {}
        return changes

    # ---- Schreiben ----

    def _commit(self) -> None:
        """Speichert in der Maus und liest nach, was davon übrig ist. Bei Fehlern stellt ratbagd die alten Werte her."""
        self.bus.run(self.device, "Device", "Commit")
        until = time.monotonic() + 3
        while any(self.bus.get(p["path"])["IsDirty"] for p in self.info["profiles"]) and time.monotonic() < until:
            time.sleep(0.1)
        self._read()

    def _put(self, path: str, kind: str, name: str, *value: str) -> None:
        self.bus.set(path, kind, name, *value)
        self._commit()

    def stages(self) -> tuple[list[int], int]:
        shown = [s for s in self.info["stages"] if not s["IsDisabled"]]
        values = [_dpi(s) for s in shown]
        return values, next((i for i, s in enumerate(shown) if s["IsActive"]), 0)

    def set_stages(self, values: list[int], active: int) -> None:
        stages = self.info["stages"]
        if self.fixed_stages and len(values) != sum(not s["IsDisabled"] for s in stages):
            raise ValueError("Bei dieser Maus liegt die Zahl der DPI-Stufen fest.")
        wanted = [s for s in stages if not s["IsDisabled"]] if self.fixed_stages else stages[: len(values)]
        for stage, value in zip(wanted, values, strict=True):
            if stage["IsDisabled"]:
                self.bus.set(stage["path"], "Resolution", "IsDisabled", "b", "false")
            near = min(stage["Resolutions"], key=lambda v, value=value: abs(v - value))
            if near != _dpi(stage):
                self.bus.set(stage["path"], "Resolution", "Resolution", "v", "u", str(near))
        if not wanted[active]["IsActive"]:
            self.bus.run(wanted[active]["path"], "Resolution", "SetActive")
        if not self.fixed_stages:
            for stage in stages[len(values) :]:
                if not stage["IsDisabled"]:
                    self.bus.set(stage["path"], "Resolution", "IsDisabled", "b", "true")
        self._commit()

    # ---- Regler ----

    def _build(self) -> list[Control]:
        info, found = self.info, []
        if len(info["profiles"]) > 1:
            found.append(Control("profile", "choice", "Zeiger", "Profil", lambda: self.info["Index"], self._switch,
                                 options=[[p["Index"], f"Profil {p['Index'] + 1}"] for p in info["profiles"] if not p["Disabled"]]))
        if info["ReportRates"]:
            found.append(self._property("rate", "Zeiger", "Abtastrate", "ReportRate", "u", [[v, f"{v} Hz"] for v in info["ReportRates"]]))
        if info.get("AngleSnapping", -1) >= 0:
            found.append(Control("snap", "switch", "Zeiger", "Linien begradigen", lambda: self.info["AngleSnapping"] == 1,
                                 lambda on: self._put(self.profile, "Profile", "AngleSnapping", "i", str(int(on)))))
        if info.get("Debounces") and info.get("Debounce", -1) >= 0:
            found.append(self._property("debounce", "Tasten", "Entprellen", "Debounce", "i", [[v, f"{v} ms"] for v in info["Debounces"]]))
        found += [self._button(i) for i, b in enumerate(info["buttons"]) if 1 in b["ActionTypes"]]
        for index, led in enumerate(info["leds"]):
            found += self._led(index, led, "" if len(info["leds"]) == 1 else f" {index + 1}")
        return found

    def _property(self, key: str, group: str, label: str, name: str, kind: str, options: list) -> Control:
        return Control(key, "choice", group, label, lambda: self.info[name], lambda v: self._put(self.profile, "Profile", name, kind, str(v)),
                       options=options)

    def _switch(self, index: int) -> None:
        self.bus.run(self.info["profiles"][index]["path"], "Profile", "SetActive")
        self._commit()
        values, active = self.stages() if self.max_stages else ([], 0)
        self.changes = {c.key: c.read() for c in self.controls} | (
            {"stages": values, "stage_count": len(values), "stage": active} if self.max_stages else {})

    def _button(self, index: int) -> Control:
        button = self.info["buttons"][index]
        options = [[n, text] for n, text in CLICKS.items()] + [[n, f"Maustaste {n}"] for n in range(6, 9)]
        if 2 in button["ActionTypes"]:
            options += [[SPECIAL + i, text] for i, text in enumerate(ACTIONS, 1)]
        options += [[0, "Aus"]] * (0 in button["ActionTypes"]) + [[OWN, "Eigenes Kürzel oder Makro"]]
        known = [option[0] for option in options]

        def read(place: int = index) -> int:
            kind, value = self.info["buttons"][place]["Mapping"]
            number = value["data"] if kind in (1, 2) else 0 if kind == 0 else OWN
            return number if number in known else OWN

        def write(value: int) -> None:
            if value == read():
                return
            if value == OWN:
                raise ValueError("Kürzel und Makros lassen sich hier noch nicht aufnehmen.")
            if value != 1 and read() == 1 and not any(read(i) == 1 for i in range(len(self.info["buttons"])) if i != index):
                raise ValueError("Eine Taste muss Linksklick bleiben.")
            kind = 0 if value == 0 else 2 if value > SPECIAL else 1
            self._put(self.info["buttons"][index]["path"], "Button", "Mapping", "(uv)", str(kind), "u", str(value))

        return Control(f"button_{index}", "choice", "Tasten", f"Taste {index + 1}", read, write, options=options)

    def _led(self, index: int, led: dict, number: str) -> list[Control]:
        def put(name: str, *value: str) -> None:
            self._put(self.info["leds"][index]["path"], "Led", name, *value)

        def now(name: str):
            return self.info["leds"][index][name]

        found = [Control(f"light_{index}", "choice", "Beleuchtung", f"Effekt{number}", lambda: now("Mode"), lambda v: put("Mode", "u", str(v)),
                         options=[[m, LIGHT[m]] for m in led["Modes"] if m in LIGHT])]
        if led["ColorDepth"]:
            found.append(Control(f"color_{index}", "color", "Beleuchtung", f"Farbe{number}", lambda: "#{:02x}{:02x}{:02x}".format(*now("Color")),
                                 lambda v: put("Color", "(uuu)", *(str(int(v[i : i + 2], 16)) for i in (1, 3, 5)))))
        found.append(Control(f"brightness_{index}", "range", "Beleuchtung", f"Helligkeit{number}", lambda: now("Brightness"),
                             lambda v: put("Brightness", "u", str(v)), max=255))
        if {2, 3} & set(led["Modes"]):
            found.append(Control(f"duration_{index}", "range", "Beleuchtung", f"Dauer eines Durchlaufs{number}", lambda: now("EffectDuration"),
                                 lambda v: put("EffectDuration", "u", str(v)), max=10000, step=100, unit="ms"))
        return found


def _dpi(stage: dict) -> int:
    """Einzelwert oder x und y, verpackt in einer Variante"""
    value = stage["Resolution"]["data"]
    return value[0] if isinstance(value, list) else value
