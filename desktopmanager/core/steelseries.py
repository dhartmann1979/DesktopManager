"""SteelSeries-Mäuse mit dem Gerätewissen aus rivalcfg (76 Modelle)."""

from __future__ import annotations

import logging
import re
import time

from ..vendor.rivalcfg import color_helpers, devices, handlers, helpers, usbhid
from . import studio
from .controls import Control
from .hidpp import Battery
from .panel import Asleep, Panel, remembered

log = logging.getLogger(__name__)

VID = 0x1038
LABELS = {
    "sensitivity1": ("Zeiger", "DPI-Stufe 1"), "sensitivity2": ("Zeiger", "DPI-Stufe 2"), "polling_rate": ("Zeiger", "Abtastrate"),
    "lift_off_distance": ("Zeiger", "Abhebehöhe"), "btn6_mode": ("Tasten", "Taste 6"), "sleep_timer": ("Energie", "Schlafen nach"),
    "dim_timer": ("Beleuchtung", "Licht aus nach"), "led_brightness": ("Beleuchtung", "Helligkeit"),
    "led_brightness1": ("Beleuchtung", "Helligkeit bei Stufe 1"), "led_brightness2": ("Beleuchtung", "Helligkeit bei Stufe 2"),
    "light_effect": ("Beleuchtung", "Effekt"), "logo_light_effect": ("Beleuchtung", "Effekt am Logo"),
    "wheel_light_effect": ("Beleuchtung", "Effekt am Mausrad"), "default_lighting": ("Beleuchtung", "Licht nach dem Einschalten"),
    "rainbow_effect": ("Beleuchtung", "Regenbogen"), "reactive_color": ("Beleuchtung", "Farbe beim Klicken"),
    "color": ("Beleuchtung", "Farbe"), "logo_color": ("Beleuchtung", "Logo"), "wheel_color": ("Beleuchtung", "Mausrad"),
}
STRIPS = {
    "Strip top LED color": "Oben", "Strip middle LED color": "Mitte", "Strip bottom LED color": "Unten",
    "top": "oben", "middle": "Mitte", "bottom": "unten", "middle top": "Mitte oben", "middle bottom": "Mitte unten",
}
WORDS = {
    "steady": "Dauerlicht", "breath": "Atmen", "breath-fast": "Atmen, schnell", "breath-slow": "Atmen, langsam", "off": "Aus",
    "low": "Niedrig", "medium": "Mittel", "high": "Hoch", "rainbow": "Regenbogen", "rainbow-shift": "Regenbogen",
    "rainbow-breath": "Regenbogen, atmend", "disco": "Disco", "reactive": "Beim Klicken", "reactive-rainbow": "Regenbogen und beim Klicken",
    "trigger": "Beim Klicken", "dpi": "DPI umschalten", "os": "Normale Taste", "all": "Überall", "top": "Oben", "middle": "Mitte",
    "bottom": "Unten", "bottom-middle": "Unten und Mitte", "middle-top": "Mitte und oben", "bottom-top": "Unten und oben",
    1: "Atmen 1", 2: "Atmen 2", 3: "Atmen 3", 4: "Atmen 4",
}
UNITS = {"polling_rate": "Hz", "sensitivity1": "DPI", "sensitivity2": "DPI", "sleep_timer": "Min.", "dim_timer": "s", "led_brightness": "%"}
BUTTON_NAMES = {"button1": "Linke Taste", "button2": "Rechte Taste", "button3": "Mausrad-Klick", "scrollup": "Rad hoch",
                "scrolldown": "Rad runter", "tiltleft": "Rad nach links", "tiltright": "Rad nach rechts"}
ACTIONS = [
    ("button1", "Linksklick"), ("button2", "Rechtsklick"), ("button3", "Mittelklick"), ("button4", "Zurück"), ("button5", "Vorwärts"),
    ("dpi", "Nächste DPI-Stufe"), ("scrollup", "Hoch scrollen"), ("scrolldown", "Runter scrollen"), ("playpause", "Wiedergabe/Pause"),
    ("next", "Nächster Titel"), ("previous", "Voriger Titel"), ("mute", "Stumm"), ("volumeup", "Lauter"), ("volumedown", "Leiser"),
    *((f"f{i}", f"Taste F{i}") for i in range(1, 13)), ("escape", "Taste Esc"), ("enter", "Taste Enter"), ("tab", "Taste Tab"),
    ("space", "Leertaste"), ("backspace", "Taste Rück"), ("delete", "Taste Entf"), ("home", "Taste Pos1"), ("end", "Taste Ende"),
    ("pageup", "Taste Bild auf"), ("pagedown", "Taste Bild ab"), ("disabled", "Aus"),
]


def profile(pid: int) -> dict | None:
    return devices.PROFILES.get((VID, pid))


def name(pid: int) -> str:
    """Name ohne den Zusatz zur Verbindung, damit Kabel und Funk dasselbe Gerät ergeben"""
    return re.sub(r"\s*\((2\.4|wired|firmware|stm32|retail).*\)$", "", profile(pid)["name"]).removeprefix("SteelSeries ")


def wireless(pid: int) -> bool:
    return "2.4" in profile(pid)["name"]


def _zone_label(text: str) -> str:
    if text in STRIPS:
        return "Streifen " + STRIPS[text].lower()
    side, _, place = text.partition(" strip, ")
    place = place.removesuffix(" LED colors and effects").removesuffix(" LED color")
    return f"{'Links' if side == 'Left' else 'Rechts'} {STRIPS.get(place, place)}"


class SteelSeriesMouse(Panel):
    from_memory = True

    def __init__(self, port, memory: dict, pid: int, sleep=time.sleep):
        super().__init__(port, memory)
        self.profile, self.sleep = profile(pid), sleep
        for key, info in self.profile["settings"].items():
            kind = info["value_type"]
            if key == "sensitivity":
                self.dpi = tuple(info["input_range"])
                self.max_stages = info["max_preset_count"]
            elif kind == "buttons":
                self.controls += self._buttons(key, info)
            elif control := self._control(key, kind, info):
                self.controls.append(control)

    # ---- Regler ----

    def _control(self, key: str, kind: str, info: dict) -> Control | None:
        group, label = LABELS.get(key) or ("Beleuchtung", _zone_label(info["label"]))
        if "gradient" in kind or "rgbcolor" in kind:
            plain = color_helpers.is_color(str(info["default"]))
            default = "#" + bytes(color_helpers.parse_color_string(info["default"])).hex() if plain else ""
            extra = [["off", "Aus"]] if kind.startswith("reactive") else [["rainbow", "Regenbogen"]] if "gradient" in kind else []

            def write(value: str) -> None:
                self._send(info, info["default"] if value == "rainbow" else value)
                self.memory[key] = value

            return Control(key, "color", group, label, remembered(self.memory, key, default or (extra[0][0] if extra else "#ffffff")),
                           write, options=extra)
        if kind == "choice":
            values = list(info["choices"])
            words = [WORDS.get(v, str(v)) if key not in UNITS or isinstance(v, str) else f"{v} {UNITS[key]}" for v in values]
            # „1“ und „breath“ bedeuten manchmal dasselbe, dann genügt ein Eintrag
            options, seen = [], set()
            for i, value in enumerate(values):
                if str(info["choices"][value]) not in seen:
                    seen.add(str(info["choices"][value]))
                    options.append([i, words[i]])
            shown = {str(info["choices"][values[i]]): i for i, _ in options}

            def write_choice(index: int) -> None:
                self._send(info, values[index])
                self.memory[key] = index

            return Control(key, "choice", group, label, remembered(self.memory, key, shown[str(info["choices"][info["default"]])]),
                           write_choice, options=options)
        if kind in ("range", "range_choice"):
            low, high, step = info["input_range"]

            def write_range(value: int) -> None:
                self._send(info, value)
                self.memory[key] = value

            return Control(key, "range", group, label, remembered(self.memory, key, int(info["default"])), write_range, min=low, max=high,
                           step=step, unit="" if key == "led_brightness" and high != 100 else UNITS.get(key, ""),
                           log="sensitivity" in key, names={"0": "nie"} if key in ("sleep_timer", "dim_timer") else {})
        return None  # Befehle ohne Wert

    def _buttons(self, key: str, info: dict) -> list[Control]:
        known = {button.lower() for button in info["buttons"]}
        usable = {"dpi": info["button_dpi_switch"], "scrollup": info["button_scroll_up"], "scrolldown": info["button_scroll_down"],
                  "disabled": info["button_disable"]}
        keyboard, media = info["button_keyboard"] is not None, info["button_multimedia"] is not None

        def possible(action: str) -> bool:
            if action.startswith("button"):
                return action in known
            if action in usable:
                return usable[action] is not None
            return media if action in handlers.buttons.layout_multimedia.layout or action in MEDIA else keyboard

        options = [[i, label] for i, (action, label) in enumerate(ACTIONS) if possible(action)]
        extra = {action: i for i, (action, _) in enumerate(ACTIONS)}
        found = []
        for button, data in info["buttons"].items():
            place = button.lower()
            default = data["default"].lower()
            choices = list(options)
            if default not in extra or extra[default] not in [o[0] for o in options]:
                choices.append([len(ACTIONS), "Wie ab Werk"])
            standard = extra[default] if default in extra and extra[default] in [o[0] for o in options] else len(ACTIONS)

            def write(value: int, place: str = place) -> None:
                mapping = {b.lower(): self._action(self.memory.get(f"key_{b.lower()}")) for b in info["buttons"]}
                mapping[place] = self._action(value)
                if "button1" not in [d["default"].lower() if m == "default" else m
                                     for m, d in zip(mapping.values(), info["buttons"].values(), strict=True)]:
                    raise ValueError("Eine Taste muss Linksklick bleiben, sonst kannst du nichts mehr anklicken.")
                self._send(info, {"buttons": mapping})
                self.memory[f"key_{place}"] = value

            label = BUTTON_NAMES.get(place) or f"Taste {place.removeprefix('button')}"
            found.append(Control(f"key_{place}", "choice", "Tasten", label, remembered(self.memory, f"key_{place}", standard),
                                 write, options=choices))
        return found

    @staticmethod
    def _action(index: int | None) -> str:
        return "default" if index is None or index >= len(ACTIONS) else ACTIONS[index][0]

    # ---- Verbindung ----

    def _write(self, info: dict, data: list[int]) -> None:
        body = bytes(data).ljust(info.get("packet_length", 0), b"\0")
        # Byte 0 ist die Report-ID. Diese Mäuse benutzen keine.
        (self.port.set_feature if info["report_type"] == usbhid.HID_REPORT_TYPE_FEATURE else self.port.write)(b"\0" + body)
        self.sleep(0.05)

    def _send(self, info: dict, *values, keep: bool = True) -> None:
        payload = getattr(handlers, info["value_type"]).process_value(info, *values)
        self._write(info, helpers.merge_bytes(info["command"], payload, info.get("command_suffix", [])))
        if info.get("readback_length"):
            self.port.read(0.2)
        if keep and not self.live and (save := self.profile.get("save_command")):
            self._write(save, save["command"])
            if save.get("readback_length"):
                self.port.read(0.2)

    def leds(self) -> dict | None:
        self.colors = [c for c in self.controls if c.type == "color" and not c.key.startswith("reactive")]
        self.painted: dict[int, tuple[int, int, int]] = {}
        spots = [studio.EXTRA + i for i in range(len(self.colors))]
        return studio.around("mouse", spots, max(1, min(10, 14 // len(spots)))) if spots else None

    def forget(self) -> None:
        self.painted = {}

    def draw(self, colors: dict[int, tuple[int, int, int]] | None) -> None:
        for i, control in enumerate(self.colors):
            info = self.profile["settings"][control.key]
            if colors is None:
                chosen = control.read()
                self._send(info, info["default"] if chosen == "rainbow" else chosen, keep=False)
            elif (color := colors.get(studio.EXTRA + i)) and color != self.painted.get(i):
                self._send(info, "#" + bytes(color).hex(), keep=False)
                self.painted[i] = color
        if colors is None:
            self.painted = {}

    def _ask(self, key: str) -> bytes:
        info = self.profile[key]
        while self.port.read(0):  # alte Meldungen verwerfen
            pass
        self._write(info, info["command"])
        return self.port.read(0.2) or b""

    def start(self) -> None:
        self.check()

    def check(self) -> None:
        """Ist die Funkmaus aus, schluckt der Empfänger Befehle ohne Fehler. Nur die Frage nach dem Akku verrät es."""
        if "battery_level" in self.profile and "2.4" in self.profile["name"] and not (self.battery() or self.battery()):
            raise Asleep()

    def battery(self) -> Battery | None:
        if not (info := self.profile.get("battery_level")):
            return None
        data = self._ask("battery_level")
        try:
            level = info["level"](data) if "level" in info else None
            charging = bool(info["is_charging"](data)) if "is_charging" in info else False
        except IndexError:
            return None
        return Battery(int(level), charging) if level is not None and 0 <= level <= 100 else None

    def firmware(self) -> str:
        if "firmware_version" not in self.profile:
            return ""
        length = self.profile["firmware_version"]["response_length"]
        return ".".join(str(b) for b in self._ask("firmware_version")[:length])

    def stages(self) -> tuple[list[int], int]:
        default = [int(v.split(":")[0]) for v in str(self.profile["settings"]["sensitivity"]["default"]).split(",")]
        values = self.memory.get("stages") or default
        return list(values), min(self.memory.get("stage", 0), len(values) - 1)

    def set_stages(self, values: list[int], active: int) -> None:
        self._send(self.profile["settings"]["sensitivity"], values, active)
        self.memory.update(stages=values, stage=active)


MEDIA = {alias.lower() for alias in handlers.buttons.layout_multimedia.aliases} | {k.lower() for k in handlers.buttons.layout_multimedia.layout}
