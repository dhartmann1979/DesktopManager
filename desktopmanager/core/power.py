"""Akkustände, die Linux schon kennt: Kernel (sysfs) und Bluetooth (BlueZ).

Nötig für Geräte ohne eigenes Protokoll, vor allem Rapoo-Mäuse und -Tastaturen über Bluetooth.
"""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from . import brands


@dataclass(frozen=True)
class SystemBattery:
    key: str
    name: str
    vendor: str
    kind: str  # mouse, keyboard, headset, other
    percent: int
    charging: bool
    bluetooth: bool
    pid: int = 0


def kernel_batteries(root: Path = Path("/sys/class/power_supply")) -> list[SystemBattery]:
    found = []
    for entry in sorted(root.glob("*")):
        try:
            def value(name: str, folder: Path = entry) -> str:
                return (folder / name).read_text(errors="replace").strip()

            if value("scope") != "Device":
                continue
            ids = re.findall(r"([0-9A-F]{4}):([0-9A-F]{4}):([0-9A-F]{4})\.", str(entry.resolve()), re.IGNORECASE)
            vendor, name, pid = _who(ids[-1][1] if ids else "", value("model_name"), int(ids[-1][2], 16) if ids else 0)
            if vendor:
                found.append(SystemBattery(
                    key=entry.name, name=name, vendor=vendor, kind=_kind(name), percent=int(value("capacity")),
                    charging=value("status") == "Charging", bluetooth=bool(ids) and ids[-1][0] == "0005",
                    pid=pid,
                ))
        except (OSError, ValueError):
            continue
    return found


def bluetooth_batteries(root: Path = Path("/sys/class/bluetooth")) -> list[SystemBattery]:
    if not any(root.glob("hci*:*")):  # hci0 ist der Adapter, hci0:12 eine Verbindung
        return []
    return parse_bluez(bluez_objects())


def bluez_objects() -> dict:
    """Alles, was BlueZ gerade kennt. Leer ohne systemd, ohne Bluetooth oder wenn BlueZ nicht läuft."""
    try:
        result = subprocess.run(
            ["busctl", "--system", "--json=short", "--timeout=3", "call", "org.bluez", "/",
             "org.freedesktop.DBus.ObjectManager", "GetManagedObjects"],
            capture_output=True, text=True, timeout=5, check=True,
        )
        return json.loads(result.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return {"data": [{}]}


def parse_bluez(reply: dict) -> list[SystemBattery]:
    found = []
    for interfaces in reply["data"][0].values():
        device = {k: v["data"] for k, v in interfaces.get("org.bluez.Device1", {}).items()}
        battery = interfaces.get("org.bluez.Battery1")
        if not battery or not device.get("Connected"):
            continue
        name = device.get("Alias") or device.get("Name") or ""
        ids = re.search(r"v([0-9A-F]{4})p([0-9A-F]{4})", device.get("Modalias", ""), re.IGNORECASE)
        vendor, shown, pid = _who(ids[1] if ids else "", name, int(ids[2], 16) if ids else 0)
        if vendor:
            icon = device.get("Icon", "")
            kind = next((k for k in ("mouse", "keyboard", "headset") if k in icon), _kind(name))
            found.append(SystemBattery(
                key=re.sub(r"\W+", "-", name).strip("-").lower(), name=shown, vendor=vendor, kind=kind,
                percent=battery["Percentage"]["data"], charging=False, bluetooth=True, pid=pid,
            ))
    return found


def _who(vid: str, name: str, pid: int) -> tuple[str, str, int]:
    """Marke, Name und Kennung. Royal Kludge leiht sich über Bluetooth die Nummer von Logitech, dort zählt der Name."""
    if brands.named(name) != "royalkludge":
        return _vendor(vid, name, pid), name, pid
    return "royalkludge", "Royal Kludge RK-M75" if re.match(r"RK-?M75", name, re.IGNORECASE) else name, 0


def _vendor(vid: str, name: str, pid: int = 0) -> str:
    if product := brands.PRODUCTS.get((int(vid or "0", 16), pid)):
        return product
    brand = brands.BY_VID.get(int(vid or "0", 16))
    return brand.key if brand and not brand.pids else brands.named(name)


def _kind(name: str) -> str:
    lowered = name.lower()
    if brands.named(name) == "beyerdynamic":
        return "headset"
    if "keyboard" in lowered or "tastatur" in lowered:
        return "keyboard"
    if "headset" in lowered or "headphone" in lowered:
        return "headset"
    return "mouse" if "mouse" in lowered or "maus" in lowered else "other"
