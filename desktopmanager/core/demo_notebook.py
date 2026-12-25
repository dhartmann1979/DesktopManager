"""Nachgebautes Notebook für ``--demo`` und die Tests: Dateien des Kernels in einem Ordner und die Einstellungen von GNOME."""

from __future__ import annotations

from pathlib import Path

from . import desktop

STICK, PAD = "/devices/platform/i8042/serio1/serio2", "/devices/platform/i8042/serio1"


def _bits(*codes: int) -> str:
    value, words = sum(1 << code for code in set(codes)), []
    while value or not words:
        words.append(f"{value & (1 << 64) - 1:x}")
        value >>= 64
    return " ".join(reversed(words))


def block(name: str, bus: int, vid: int, pid: int, sysfs: str, event: int, props: int = 0, keys: tuple[int, ...] = ()) -> str:
    return (f"I: Bus={bus:04x} Vendor={vid:04x} Product={pid:04x} Version=0000\nN: Name=\"{name}\"\nP: Phys=\nS: Sysfs={sysfs}/input/input{event}\n"
            f"U: Uniq=\nH: Handlers=mouse0 event{event} \nB: PROP={props:x}\nB: EV=b\nB: KEY={_bits(*keys)}\n")


DEVICES = (
    block("AT Translated Set 2 keyboard", 0x11, 1, 1, "/devices/platform/i8042/serio0", 3, keys=(1, 30, 113, 224)),
    block("ThinkPad Extra Buttons", 0x19, 0x17AA, 0x5054, "/devices/platform/thinkpad_acpi", 7,
          keys=(113, 114, 115, 148, 224, 225, 227, 228, 237, 238, 248, 364, 465, 530)),
    block("SynPS/2 Synaptics TouchPad", 0x11, 2, 7, PAD, 5, props=0x5, keys=(272, 325, 330, 333)),
    block("TPPS/2 Elan TrackPoint", 0x11, 2, 0x0A, STICK, 6, props=0x21, keys=(272, 273, 274)),
    block("Wacom Intuos S Pen", 0x03, 0x056A, 0x0374, "/devices/pci0000:00/usb1/1-2/0003:056A:0374.0001", 8, props=0x1, keys=(320, 321, 331, 332)),
    block("Wacom Intuos S Pad", 0x03, 0x056A, 0x0374, "/devices/pci0000:00/usb1/1-2/0003:056A:0374.0001", 9, keys=(256, 257)),
)


def fill(root: Path, devices: tuple[str, ...] = DEVICES, *, light: dict[str, str] | None = None, stick: dict[str, str] | None = None) -> Path:
    """Legt die Dateien an, die der Kernel eines ThinkPad zeigen würde"""
    files = {
        "proc/bus/input/devices": "\n".join(devices),
        "sys/class/dmi/id/chassis_type": "10", "sys/class/dmi/id/sys_vendor": "LENOVO",
        "sys/class/dmi/id/product_name": "20VYS1AQ00", "sys/class/dmi/id/product_version": "ThinkPad P14s Gen 2i",
        **{f"sys/class/leds/tpacpi::kbd_backlight/{name}": text for name, text in (light or {"brightness": "1", "max_brightness": "2"}).items()},
        **{f"sys{STICK}/{name}": text for name, text in (stick or {"sensitivity": "128", "press_to_select": "0"}).items()},
    }
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{text}\n")
    return root


# Vorgaben von GNOME je Schema
VALUES = {
    "touchpad": {
        "send-events": "'enabled'", "speed": "0.0", "accel-profile": "'default'", "disable-while-typing": "true",
        "disable-while-typing-timeout": "uint32 500", "natural-scroll": "true", "scroll-speed": "1.0", "two-finger-scrolling-enabled": "true",
        "edge-scrolling-enabled": "false", "tap-to-click": "true", "tap-button-map": "'default'", "tap-and-drag": "true",
        "tap-and-drag-lock": "false", "click-method": "'fingers'", "middle-click-emulation": "false", "left-handed": "'mouse'",
    },
    "pointingstick": {"speed": "0.0", "accel-profile": "'default'", "scroll-method": "'default'"},
    "keyboard": {"repeat": "true", "delay": "uint32 500", "repeat-interval": "uint32 30", "numlock-state": "false"},
    "tablet": {"mapping": "'absolute'", "keep-aspect": "false", "left-handed": "false", "output": "['', '', '']", "area": "[0.0, 0.0, 0.0, 0.0]"},
    "tablet.stylus": {"pressure-curve": "[0, 0, 100, 100]", "eraser-pressure-curve": "[0, 0, 100, 100]", "button-action": "'right'",
                      "secondary-button-action": "'middle'", "tertiary-button-action": "'default'"},
}


class DemoGnome(desktop.Gnome):
    """gsettings im Speicher, mit den Vorgaben von GNOME"""

    def __init__(self):
        super().__init__()
        self.stored: dict[str, dict[str, str]] = {}
        self.orders: list[tuple[str, ...]] = []
        self.away = 0.0

    def _run(self, *args: str) -> str:
        command, place, *rest = args
        role = place.partition(":")[0].removeprefix(self.prefix + ".")
        values = VALUES[role] | self.stored.get(place, {})
        if command == "list-recursively":
            return "\n".join(f"{self.prefix}.{role} {key} {text}" for key, text in values.items())
        if command == "range":
            if rest[0] == "speed":
                return "range d -1.0 1.0"
            words = next((form for key, *_, form in desktop.GNOME[role] if key == rest[0]), None)
            return "enum\n" + "\n".join(f"'{word}'" for word, _ in words) if words and isinstance(words[0], tuple) else "type"
        self.orders.append(args)
        self.stored.setdefault(place, {})[rest[0]] = rest[1]
        return ""

    def _call(self, *args) -> list:
        if args[3] == "GetIdletime":
            return [int(self.away * 1000)]
        return [1, [(("eDP-1", "BOE", "0x0a1c", "0x00000000"), [], {"display-name": "Eingebauter Bildschirm"}),
                    (("DP-1", "DEL", "DELL U2720Q", "1A2B3C"), [], {"display-name": "Dell 27 Zoll"})], [], {}]
