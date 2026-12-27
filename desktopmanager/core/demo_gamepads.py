"""Nachgebaute Spielgeräte für ``--demo`` und die Tests: Dateien des Kernels in einem Ordner und Eingaben, die sich von selbst bewegen."""

from __future__ import annotations

import math
import random
import time
from pathlib import Path

from .demo_notebook import _bits
from .evdev import Axis
from .gamepads import Gamepads, _codes

USB = "/devices/pci0000:00/0000:00:14.0/usb1"
BLUETOOTH = "/devices/virtual/misc/uhid"
PAD_KEYS = (*range(0x130, 0x132), 0x133, 0x134, *range(0x136, 0x13F))
STICKS = (0, 1, 2, 3, 4, 5, 0x10, 0x11)


def block(name: str, bus: int, vid: int, pid: int, folder: str, event: int, *, keys=(), axes=(), ways=(), forces=(), uniq: str = "", props: int = 0) -> str:
    return (f"I: Bus={bus:04x} Vendor={vid:04x} Product={pid:04x} Version=0111\nN: Name=\"{name}\"\nP: Phys=\nS: Sysfs={folder}/input/input{event}\n"
            f"U: Uniq={uniq}\nH: Handlers=event{event} js{event} \nB: PROP={props:x}\nB: EV=20001b\nB: KEY={_bits(*keys)}\nB: REL={_bits(*ways)}\n"
            f"B: ABS={_bits(*axes)}\nB: FF={_bits(*forces)}\n")


SONY = f"{BLUETOOTH}/0005:054C:0CE6.0011"
XBOX = f"{USB}/1-3/1-3:1.0/gip0/gip0.0"
WHEEL = f"{USB}/1-4/1-4:1.0/0003:046D:C24F.0012"
STICK = f"{USB}/1-5/1-5:1.0/0003:044F:0402.0013"
SPACE = f"{BLUETOOTH}/0005:256F:C63A.0014"
DEVICES = (
    block("spacenavd virtual keyboard", 6, 0x01, 0x01, "/devices/virtual", 40, keys=range(1, 200)),
    block("Microsoft X-Box 360 pad 0", 3, 0x28DE, 0x11FF, "/devices/virtual", 41, keys=PAD_KEYS, axes=STICKS),
    block("HDA Intel PCH Headphone", 0, 0, 0, "/devices/pci0000:00/0000:00:1f.3/sound/card0", 42),
    block("DualSense Wireless Controller", 5, 0x054C, 0x0CE6, SONY, 43, keys=PAD_KEYS, axes=STICKS, forces=(0x50, 0x51, 0x60), uniq="a0:ab:51:12:34:56"),
    block("DualSense Wireless Controller Motion Sensors", 5, 0x054C, 0x0CE6, SONY, 44, axes=range(6), uniq="a0:ab:51:12:34:56", props=0x40),
    block("DualSense Wireless Controller Touchpad", 5, 0x054C, 0x0CE6, SONY, 45, keys=(272, 325, 330), axes=(0, 1, 47, 53, 54, 57), props=5),
    block("Microsoft Xbox Controller", 3, 0x045E, 0x0B12, XBOX, 46, keys=(*PAD_KEYS, 0xA7), axes=STICKS, forces=(0x50, 0x60)),
    block("Logitech G29 Driving Force Racing Wheel", 3, 0x046D, 0xC24F, WHEEL, 47, keys=(*range(0x120, 0x130), *range(0x2C0, 0x2C9)),
          axes=(0, 1, 2, 5, 0x10, 0x11), forces=(0x52, 0x61)),
    block("Thustmaster Joystick - HOTAS Warthog", 3, 0x044F, 0x0402, STICK, 48, keys=(*range(0x120, 0x130), 0x2C0, 0x2C1, 0x2C2), axes=(0, 1, 0x10, 0x11)),
    block("SpaceMouse Wireless BT", 5, 0x256F, 0xC63A, SPACE, 49, keys=(0x100, 0x101), axes=range(6), uniq="c4:3a:12:34:56:78"),
)


def files() -> dict[str, str]:
    found = {f"sys{SONY}/{name}": text for name, text in {
        "firmware_version": "0x0100008b", "hardware_version": "0x00000513", "power_supply/ps-controller-battery-a0:ab:51:12:34:56/capacity": "75",
        "power_supply/ps-controller-battery-a0:ab:51:12:34:56/status": "Discharging", "leds/input43:rgb:indicator/multi_intensity": "0 64 255",
        "leds/input43:rgb:indicator/multi_index": "red green blue", "leds/input43:rgb:indicator/brightness": "255",
        "leds/input43:rgb:indicator/max_brightness": "255"}.items()}
    found |= {f"sys{SONY}/leds/input43:white:player-{number}/{name}": text for number in range(1, 6)
              for name, text in (("brightness", str(int(number == 3))), ("max_brightness", "1"))}
    found |= {f"sys{XBOX}/{name}": text for name, text in {
        "power_supply/gip0.0/capacity_level": "High", "power_supply/gip0.0/status": "Discharging", "leds/gip0.0:white:status/brightness": "20",
        "leds/gip0.0:white:status/max_brightness": "50"}.items()}
    found |= {f"sys{WHEEL}/{name}": text for name, text in {
        "range": "900", "gain": "65535", "autocenter": "0", "spring_level": "30", "damper_level": "30", "friction_level": "30", "combine_pedals": "0",
        "alternate_modes": "native: Logitech G29 Driving Force *"}.items()}
    found |= {f"sys{SPACE}/power_supply/hid-c4:3a:12:34:56:78-battery/{name}": text for name, text in (("capacity", "64"), ("status", "Discharging"))}
    for port, maker, power, release in (("1-3", "Microsoft", "500mA", "0520"), ("1-4", "Logitech", "100mA", "8900"), ("1-5", "Thrustmaster", "100mA", "0100")):
        found |= {f"sys{USB}/{port}/{name}": text for name, text in (("manufacturer", maker), ("bMaxPower", power), ("bcdDevice", release))}
        found[f"sys{USB}/{port}/{port}:1.0/ep_81/interval"] = "1ms" if port == "1-4" else "4ms" if port == "1-3" else "8ms"
    return found


def fill(root: Path, devices: tuple[str, ...] = DEVICES) -> Path:
    for name, text in ({"proc/bus/input/devices": "\n".join(devices)} | files()).items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{text}\n")
    for folder, driver in ((SONY, "playstation"), (XBOX, "xone-gip-gamepad"), (WHEEL, "logitech"), (STICK, "hid-generic"), (SPACE, "hid-generic")):
        link = root / f"sys{folder}/driver"
        link.parent.mkdir(parents=True, exist_ok=True)
        if not link.is_symlink():
            link.symlink_to(f"/sys/bus/drivers/{driver}")
    return root


class DemoReader:
    """Eingaben, die langsam kreisen, damit man etwas sieht"""

    rate = 250

    def __init__(self, pad):
        self.kind = pad.kind
        codes = _codes(pad.device.axes, 0, 0x1F)
        self.spans = {code: (-1, 1) if code >= 0x10 else (-350, 350) if self.kind == "spacemouse" else (0, 65535) if self.kind == "wheel" and code == 0 else (0, 255)
                      for code in codes}
        self.axes = {code: Axis(code, 0, *span) for code, span in self.spans.items()}
        self.buttons = _codes(pad.device.keys, 0x100)
        self.keys: set[int] = set()
        self.start = time.monotonic()
        self.poll()

    def close(self) -> None:
        pass

    def poll(self) -> bool:
        now = time.monotonic() - self.start
        for number, (code, (low, high)) in enumerate(self.spans.items()):
            if code >= 0x10:
                continue
            part = 0.5 + 0.38 * math.sin(now * (0.9 + 0.13 * (number // 2)) + (math.pi / 2 if number % 2 else 0))
            if self.kind == "wheel" and code:
                part = 1 - max(0.0, math.sin(now * 0.7 + number * 2)) ** 2  # Pedale ruhen am oberen Ende
            self.axes[code].value = round(low + (high - low) * part)
        self.keys = {random.Random(int(now / 1.2)).choice(self.buttons)}
        return True


class DemoGamepads(Gamepads):
    def open(self, device_id: str):
        return DemoReader(next(pad for pad in self.pads if pad.id == device_id))

    def _shake(self, pad, way: str) -> None:
        pass
