"""Firmware von Geräten und Empfängern: Versionen zeigen und Updates über fwupd einspielen.

Geschrieben wird nur über fwupd. Der Dienst kennt die Geräte, prüft die Signatur des Herstellers und holt die Dateien
vom Linux Vendor Firmware Service. Wo es diesen Weg nicht gibt, nennt die App die Seite des Herstellers. Ein Update
über ein erratenes Protokoll könnte das Gerät zerstören und ist deshalb nicht eingebaut.
"""

from __future__ import annotations

import json
import logging
import re
import shutil
import subprocess
import uuid
from collections.abc import Callable
from functools import lru_cache

from . import brands

log = logging.getLogger(__name__)

VENDORS = {**{f"{vid:04X}": brand.key for vid, brand in brands.BY_VID.items()}, "056A": "wacom"}
QUIET = ("--no-unreported-check", "--no-metadata-check", "--no-remote-check", "--no-reboot-check")

# Was die Module von fwupd auf der Welt der Eingabegeräte kennen, ausgelesen aus deren Gerätelisten am 23.12.2026.
# Steht ein Modell hier und der Dienst nennt es trotzdem nicht, ist meist seine Version zu alt.
FWUPD_KNOWS = {
    "logitech": {"c52b", "c548", "405b", "b028", "b363", "b02a", "b02b", "b02c", "b032", "b36f", "b370", "b34e"},
    "steelseries": {"1702", "1830", "1838", "183a", "2230", "2232", "2267", "2269"},
    "corsair": {"1bac", "1b7a", "1b79", "1b94", "1ba6"},
}

ELSEWHERE = {
    "logitech": ("Für Linux bietet Logitech dieses Update nicht an. Es geht unter Windows oder macOS mit G HUB oder Logi Options+.",
                 "https://support.logi.com/hc/articles/360048967733"),
    "rapoo": ("Rapoo bietet keine Updates für Linux an. Neue Software veröffentlicht Rapoo auf seiner Download-Seite.",
              "https://shop.rapoo.com/pages/software-download"),
    "razer": ("Razer bietet keine Updates für Linux an. Es geht unter Windows mit dem Updater für dein Modell.",
              "https://mysupport.razer.com/"),
    "corsair": ("Neuere Geräte von CORSAIR lassen sich im Browser aktualisieren. Ob deins dabei ist, steht dort. Sonst geht es unter Windows mit iCUE.",
                "https://www.corsair.com/firmware-updater/index.html"),
    "steelseries": ("fwupd kennt dieses Modell nicht. SteelSeries aktualisiert es unter Windows oder macOS mit der App GG.",
                    "https://support.steelseries.com/hc/en-us/sections/206213947-Engine"),
    "asus": ("Neuere ROG-Geräte lassen sich mit Gear Link im Browser einstellen. Das Update selbst braucht Windows.",
             "https://rog.asus.com/us/support/faq/1054795/"),
    "roccat": ("Updates gibt es nur unter Windows mit Swarm II von Turtle Beach.",
               "https://support.turtlebeach.com/s/article/installing-swarm-ii"),
    "turtlebeach": ("Updates gibt es nur unter Windows mit Swarm II.",
                    "https://support.turtlebeach.com/s/article/swarm-ii-installing-drivers-or-firmware-and-software-updates"),
    "sharkoon": ("Sharkoon veröffentlicht Software für Windows auf der Seite deines Modells.", "https://www.sharkoon.com/"),
    "redragon": ("Redragon veröffentlicht Software für Windows nach Modell.", "https://redragonshop.com/pages/software"),
    "beyerdynamic": ("Updates kommen über die App von beyerdynamic auf dem Handy, per Bluetooth.",
                     "https://apps.apple.com/de/app/beyerdynamic/id6477286323"),
    "hxsj": ("HXSJ veröffentlicht keine Firmware, deren Herkunft sich prüfen lässt.", ""),
    "royalkludge": ("Updates gibt es nur unter Windows mit dem Programm von Royal Kludge. Die Datei muss zur Kennung hinter dem Doppelpunkt passen, sonst kann die Tastatur unbrauchbar werden.",
                    "https://en.rkgaming.com/firmware/"),
    "saiggi": ("Für die TM-025 gibt es keine Firmware-Datei, deren Herkunft sich prüfen lässt. Deshalb bietet die App keine an.", ""),
}

FROM_FILE = {"00aa", "00ab", "00ac"}  # diese Razer-Geräte bekommen ihre Firmware aus dem Updater von Razer, siehe rescue.py


class FirmwareError(Exception):
    """Fehler mit einem Text, der so angezeigt werden kann."""


class _TooOld(FirmwareError):
    """Diese Version von fwupd kennt den Befehl nicht."""


class Fwupd:
    """Dünne Hülle um ``fwupdmgr``"""

    def available(self) -> bool:
        return shutil.which("fwupdmgr") is not None

    def _run(self, *args: str, timeout: float = 60) -> subprocess.CompletedProcess:
        try:
            return subprocess.run(["fwupdmgr", *args], capture_output=True, text=True, timeout=timeout,
                                  stdin=subprocess.DEVNULL, check=False)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise FirmwareError("Der Update-Dienst fwupd antwortet nicht.") from error

    def _json(self, *args: str) -> dict:
        run = self._run(*args, "--json")
        try:
            answer = json.loads(run.stdout or "{}")
        except ValueError as error:
            raise FirmwareError("Der Update-Dienst fwupd antwortet nicht.") from error
        if run.returncode not in (0, 2) or "Error" in answer:  # 2: nichts zu tun
            log.warning("fwupdmgr %s: %s %s", args[0], run.stderr.strip(), answer.get("Error"))
            if "Devices" not in answer:
                return {}
        return answer

    def refresh(self) -> None:
        """Holt die Liste der Updates. Schlägt das fehl, gilt die zuletzt geladene."""
        run = self._run("refresh", timeout=120)
        if run.returncode not in (0, 2):
            log.warning("fwupdmgr refresh: %s", run.stderr.strip())

    def has_source(self) -> bool:
        remotes = self._json("get-remotes").get("Remotes", [])
        return any(r.get("Kind") == "download" and r.get("Enabled") and r.get("Mtime", 0) > 0 for r in remotes)

    def devices(self) -> list[dict]:
        """Geräte unserer Hersteller, die fwupd kennt"""
        updates = {d.get("DeviceId"): d.get("Releases") or [] for d in self._json("get-updates").get("Devices", [])}
        found = []
        for device in self._json("get-devices").get("Devices", []):
            vendor = _vendor(device)
            if not vendor:
                continue
            release = next(iter(updates.get(device["DeviceId"], [])), {})
            found.append({
                "id": device["DeviceId"], "vendor": vendor, "name": device.get("Name", ""),
                "version": device.get("Version", ""), "pids": _pids(device), "guids": device.get("Guid", []),
                "updatable": "updatable" in device.get("Flags", []),
                "update": release.get("Version", ""), "minutes": max(1, round(release.get("InstallDuration", 0) / 60)),
                "problem": device.get("UpdateError", ""),
            })
        return found

    def install(self, device_id: str) -> None:
        self._write("update", device_id)

    def reinstall(self, device_id: str) -> None:
        """Spielt die Fassung noch einmal ein, die schon im Gerät ist."""
        self._write("reinstall", device_id)

    def install_file(self, device_id: str, path: str) -> None:
        """Spielt eine Datei ein, auch eine gleiche oder ältere. Die Signatur prüft fwupd wie bei jedem Update."""
        flags = "--allow-reinstall", "--allow-older"
        try:
            self._write("local-install", path, device_id, *flags, checked=device_id)
        except _TooOld:
            self._write("install", path, device_id, *flags, checked=device_id)  # so hieß der Befehl vor fwupd 1.8

    def _write(self, command: str, *args: str, checked: str = "") -> None:
        if not re.fullmatch(r"[0-9a-f]{40}", checked or args[0]):
            raise FirmwareError("Unbekanntes Gerät.")
        run = self._run(command, *args, "--assume-yes", *QUIET, timeout=1800)
        if run.returncode == 0:
            return
        log.error("fwupdmgr %s: %s %s", command, run.stdout.strip(), run.stderr.strip())
        if command == "local-install" and "command not found" in (run.stderr + run.stdout).lower():
            raise _TooOld
        if run.returncode == 2:
            raise FirmwareError("Es gibt kein neues Update.")
        text = (run.stderr + run.stdout).lower()
        if "authorization" in text or "not authorized" in text or "permission" in text:
            raise FirmwareError("Das Update wurde nicht freigegeben.")
        raise FirmwareError("Das Update hat nicht geklappt. Zieh nichts ab und versuche es noch einmal.")


def _vendor(device: dict) -> str:
    ids = device.get("VendorIds") or [device.get("VendorId") or ""]
    return next((VENDORS[i[-4:].upper()] for i in ids if i[-4:].upper() in VENDORS and i.split(":")[0] in ("USB", "HIDRAW")), "")


def _pids(device: dict) -> list[str]:
    """Produkt-IDs aus Kennungen wie ``HIDRAW\\VEN_046D&DEV_C548`` und ``…&MOD_B02A00000000``"""
    pids = set()
    for text in device.get("InstanceIds", []):
        pids.update(re.findall(r"(?:DEV|PID)_([0-9A-F]{4})", text))
        for model in re.findall(r"MOD_([0-9A-F]{12})", text):
            pids.update(p for p in (model[:4], model[4:8], model[8:]) if p != "0000")
    return sorted(p.lower() for p in pids)


@lru_cache(maxsize=512)
def _guids(vendor: str, pid: str) -> set[str]:
    """GUIDs, die fwupd aus der Produkt-ID bildet. Die Kennungen selbst nennt der Dienst nur root."""
    return {
        str(uuid.uuid5(uuid.NAMESPACE_DNS, text.format(vid=vid, pid=pid.upper())))
        for vid in (brands.BRANDS[vendor].vids if vendor in brands.BRANDS else ())
        for text in ("HIDRAW\\VEN_{vid:04X}&DEV_{pid}", "HIDRAW\\VEN_{vid:04X}&MOD_{pid}00000000", "USB\\VID_{vid:04X}&PID_{pid}")
    }


def rows(devices: list[dict], receivers: list[dict], known: list[dict], *, usable: bool,
         advise: Callable[[str, str, str], dict | None] = lambda vendor, pid, version: None) -> list[dict]:
    """Eine Zeile je Gerät und Empfänger. ``known`` sind die Geräte aus fwupd, ``usable`` sagt, ob es sie prüfen kann.
    ``advise`` nennt, was die Firmware-Sammlung zu einem Gerät weiß."""
    result, used = [], set()
    ours = [{**d, "receiver": False} for d in devices if d["usb"]]
    ours += [{**r, "id": f"receiver-{r['usb']}", "kind": "chip", "receiver": True} for r in receivers]
    for item in ours:
        # Ein Rapoo- oder Razer-Gerät am Funk zeigt die Kennung seines Empfängers; das ist nicht das Gerät selbst
        pid = item["usb"].rsplit(":", 1)[-1]
        guids = _guids(item["vendor"], pid)
        match = next((k for k in known if k["vendor"] == item["vendor"] and k["id"] not in used
                      and (pid in k["pids"] or guids & set(k.get("guids", ())))), None)
        row = {"id": item["id"], "name": item["name"], "kind": item["kind"], "receiver": item["receiver"],
               "usb": item["usb"], "version": item["firmware"], "details": _details(item), "fwupd": "", "update": "", "minutes": 0, "link": ""}
        if match:
            used.add(match["id"])
        row |= _judge(item["vendor"], match, usable, pid, flashable=item.get("flashable", False))
        if row["state"] == "elsewhere" and (found := advise(item["vendor"], pid, item["firmware"])):
            row |= found
        result.append(row)
    for extra in known:
        if extra["id"] not in used:
            row = {"id": extra["id"], "name": extra["name"], "kind": "chip", "receiver": False, "usb": "",
                   "details": "", "version": extra["version"], "fwupd": "", "update": "", "minutes": 0, "link": ""}
            result.append(row | _judge(extra["vendor"], extra, usable))
    return sorted(result, key=lambda row: row["state"] != "update")


def _details(item: dict) -> str:
    """Was außer der Version noch bekannt ist. Der USB-Stand kommt vom Anschluss und kann der des Empfängers sein."""
    parts = [f"{name} {version}" for name, version in item.get("parts") or ()]
    if item.get("revision"):
        parts.append(f"USB-Stand {item['revision']}")
    return " · ".join(parts)


def _judge(vendor: str, match: dict | None, usable: bool, pid: str = "", *, flashable: bool = False) -> dict:
    if match is None or not match["updatable"]:
        if match and match["problem"]:
            return {"state": "blocked", "text": f"fwupd meldet: {match['problem']}", "version": match["version"]}
        if pid in FWUPD_KNOWS.get(vendor, ()):
            return {"state": "unknown", "text": "fwupd kennt dieses Modell, meldet es hier aber nicht. Meist hilft eine neuere Version von fwupd."}
        if vendor == "razer" and pid in FROM_FILE:
            return {"state": "elsewhere", "text": "Razer bietet den Updater nur für Windows an. DesktopManager kann ihn trotzdem benutzen, unter „Firmware schreiben“ auf dieser Seite.",
                    "link": ELSEWHERE["razer"][1]}
        text, link = ELSEWHERE.get(vendor, ("Für dieses Gerät ist kein Update-Weg bekannt.", ""))
        if flashable and vendor == "logitech":
            text = "Das Gerät lässt sich aktualisieren, Logitech gibt die Datei dafür aber nicht für Linux heraus. " + text.partition(". ")[2]
        return {"state": "elsewhere", "text": text, "link": link}
    found = {"version": match["version"], "fwupd": match["id"]}
    if match["update"]:
        return found | {"state": "update", "update": match["update"], "minutes": match["minutes"],
                        "text": f"Version {match['update']} ist da. Das Einspielen dauert etwa {match['minutes']} Min."}
    if not usable:
        return found | {"state": "unknown", "text": "fwupd hat noch keine Update-Liste geladen. Tippe auf „Nach Updates suchen“."}
    return found | {"state": "current", "text": "Aktuell"}
