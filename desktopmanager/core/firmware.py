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

from . import brands

log = logging.getLogger(__name__)

VENDORS = {f"{vid:04X}": brand.key for vid, brand in brands.BY_VID.items()}
QUIET = ("--no-unreported-check", "--no-metadata-check", "--no-remote-check", "--no-reboot-check")

ELSEWHERE = {
    "logitech": ("Für Linux bietet Logitech dieses Update nicht an. Es geht unter Windows oder macOS mit G HUB oder Logi Options+.",
                 "https://support.logi.com/hc/articles/360048967733"),
    "rapoo": ("Rapoo bietet keine Updates für Linux an. Neue Software veröffentlicht Rapoo auf seiner Download-Seite.",
              "https://shop.rapoo.com/pages/software-download"),
    "razer": ("Razer bietet keine Updates für Linux an. Es geht unter Windows mit dem Updater für dein Modell.",
              "https://mysupport.razer.com/"),
    "corsair": ("Neuere Geräte von Corsair lassen sich im Browser aktualisieren. Ob deins dabei ist, steht dort. Sonst geht es unter Windows mit iCUE.",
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
    "saiggi": ("Für die TM-025 gibt es keine Firmware-Datei, deren Herkunft sich prüfen lässt. Deshalb bietet die App keine an.", ""),
}


class FirmwareError(Exception):
    """Fehler mit einem Text, der so angezeigt werden kann."""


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
        if not re.fullmatch(r"[0-9a-f]{40}", device_id):
            raise FirmwareError("Unbekanntes Gerät.")
        run = self._run("update", device_id, "--assume-yes", *QUIET, timeout=1800)
        if run.returncode == 0:
            return
        log.error("fwupdmgr update: %s %s", run.stdout.strip(), run.stderr.strip())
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


def _guids(vendor: str, pid: str) -> set[str]:
    """GUIDs, die fwupd aus der Produkt-ID bildet. Die Kennungen selbst nennt der Dienst nur root."""
    return {
        str(uuid.uuid5(uuid.NAMESPACE_DNS, text.format(vid=vid, pid=pid.upper())))
        for vid in (brands.BRANDS[vendor].vids if vendor in brands.BRANDS else ())
        for text in ("HIDRAW\\VEN_{vid:04X}&DEV_{pid}", "HIDRAW\\VEN_{vid:04X}&MOD_{pid}00000000", "USB\\VID_{vid:04X}&PID_{pid}")
    }


def rows(devices: list[dict], receivers: list[dict], known: list[dict], *, usable: bool) -> list[dict]:
    """Eine Zeile je Gerät und Empfänger. ``known`` sind die Geräte aus fwupd, ``usable`` sagt, ob es sie prüfen kann."""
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
               "usb": item["usb"], "version": item["firmware"], "fwupd": "", "update": "", "minutes": 0, "link": ""}
        if match:
            used.add(match["id"])
        result.append(row | _judge(item["vendor"], match, usable))
    for extra in known:
        if extra["id"] not in used:
            row = {"id": extra["id"], "name": extra["name"], "kind": "chip", "receiver": False, "usb": "",
                   "version": extra["version"], "fwupd": "", "update": "", "minutes": 0, "link": ""}
            result.append(row | _judge(extra["vendor"], extra, usable))
    return sorted(result, key=lambda row: row["state"] != "update")


def _judge(vendor: str, match: dict | None, usable: bool) -> dict:
    if match is None or not match["updatable"]:
        if match and match["problem"]:
            return {"state": "blocked", "text": f"fwupd meldet: {match['problem']}", "version": match["version"]}
        text, link = ELSEWHERE.get(vendor, ("Für dieses Gerät ist kein Update-Weg bekannt.", ""))
        return {"state": "elsewhere", "text": text, "link": link}
    found = {"version": match["version"], "fwupd": match["id"]}
    if match["update"]:
        return found | {"state": "update", "update": match["update"], "minutes": match["minutes"],
                        "text": f"Version {match['update']} ist da. Das Einspielen dauert etwa {match['minutes']} Min."}
    if not usable:
        return found | {"state": "unknown", "text": "fwupd hat noch keine Update-Liste geladen. Tippe auf „Nach Updates suchen“."}
    return found | {"state": "current", "text": "Aktuell"}
