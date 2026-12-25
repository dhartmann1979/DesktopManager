"""Baut desktopmanager/data/firmware.json: welche Updater die Hersteller öffentlich anbieten.

Die Liste enthält nur Adressen, Größen und Prüfsummen. Die Dateien selbst gehören den Herstellern und kommen nicht ins Repo,
die App lädt sie auf Wunsch direkt dort.

Aufruf: python tools/firmware_liste.py razer <registry.json> <Ordner mit den Updatern> | lvfs <firmware.xml> | logitech <Ordner mit den Updatern>

razer     registry.json des Projekts razer-updater-extract (MIT). Was noch nicht im Ordner liegt, lädt das Skript bei Razer. Modelle, Versionen
          und ob die App eine Datei schreiben kann, liest es aus den Dateien selbst
lvfs      ausgepackte Liste https://cdn.fwupd.org/downloads/firmware.xml.zst
logitech  Dateien von download01.logi.com, die Quellen stehen unten in LOGITECH
"""

import hashlib
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "desktopmanager/data/firmware.json"
KINDS = {"mouse mat": "mousemat", "controller": "gamepad", "other": "dongle"}
SUPPORT = "https://support.logi.com/hc/articles/"
LOGI = "https://download01.logi.com/web/ftp/pub/techsupport/"
# Name, Art, Datei, Artikel, Version. Die Marken der Firmware liest das Skript aus der Datei
LOGITECH = [
    ("G402", "mouse", "gaming/G402Update_90.2.17.exe", "360025289593", "90.2.17"),
    ("G403", "mouse", "gaming/G403Update_3.14.12.exe", "360025283833", "3.14.12"),
    ("G430", "headset", "gaming/G430Update.exe", "", ""),
    ("G435 LIGHTSPEED", "headset", "gaming/G435Update_3.1.1.14.exe", "", "3.1.1.14"),
    ("G5 Laser Mouse", "mouse", "mouse/G5Update12.exe", "", "12"),
    ("G502 HERO", "mouse", "gaming/G502HERO_Update_127.1.7.exe", "", "127.1.7"),
    ("G560", "speaker", "gaming/G560Update_122.3.23.exe", "", "122.3.23"),
    ("G603 LIGHTSPEED", "mouse", "gaming/G603Update_8.6.28.exe", "", "8.6.28"),
    ("G610", "keyboard", "gaming/G610Update_104.4.15.exe", "360025126414", "104.4.15"),
    ("G613", "keyboard", "gaming/G613Update_5.2.21.exe", "", "5.2.21"),
    ("G703 LIGHTSPEED", "mouse", "gaming/G703Update_14.2.7.exe", "", "14.2.7"),
    ("G810", "keyboard", "gaming/G810Update_v27.exe", "360025285493", "102.27"),
    ("G900 Chaos Spectrum", "mouse", "gaming/G900Update_1.5.23.exe", "360025283993", "1.5.23"),
    ("G910 Orion Spectrum", "keyboard", "gaming/G910R2Update_106.1.2.exe", "", "106.1.2"),
    ("G910 Orion Spark", "keyboard", "gaming/G910Update_92.3.22.exe", "", "92.3.22"),
    ("G920 Driving Force", "wheel", "gaming/G920Update_96_3_49.exe", "", "96.3.49"),
    ("Pro Gaming Keyboard", "keyboard", "gaming/LogiProGamingKeyboardUpdate_v113.1.13.exe", "360025126434", "113.1.13"),
    ("PRO X Wireless Headset", "headset", "gaming/ProXHeadsetUpdate_v212.exe", "33930133950487", "212"),
    ("G321", "headset", "gaming/logitech_g321_fw_updater_win.zip", "43646949701015", ""),
    ("POWERPLAY", "mousemat", "gaming/PowerplayUpdate_11.1.11.exe", "", "11.1.11"),
    ("Firmware Update Tool für Unifying-Empfänger und Büro-Geräte", "dongle", "keyboards/FirmwareUpdateTool_3.2.276959_x64.exe", "7085077102999", "3.2.276959"),
    ("SecureDFU für Unifying-Empfänger", "dongle", "keyboards/SecureDFU_1.0.58.exe", "360025283773", "1.0.58"),
]


def razer(source: str, folder: str) -> list[dict]:
    from desktopmanager.core import depot, rescue

    found = {}
    for device in json.loads(Path(source).read_text())["devices"]:
        for release in device["releases"]:
            url = release["download_url"]
            file = urllib.request.unquote(url.rsplit("/", 1)[-1])
            path = Path(folder) / (release["sha256"][:16] + ".exe")
            if not path.exists():
                with urllib.request.urlopen(url, timeout=60) as reply:
                    path.write_bytes(reply.read())
            if hashlib.sha256(path.read_bytes()).hexdigest() != release["sha256"]:
                sys.exit(f"{file}: Die Prüfsumme stimmt nicht")
            version, parts = re.search(r"_v([\d.]+)", file)[1].strip("."), rescue.parts(path)
            found[url] = {"vendor": "razer", "name": device["name"], "kind": KINDS.get(device["category"], device["category"]), "pids": list(parts),
                          "version": version, "file": file, "url": url, "page": release["source"], "sha256": release["sha256"],
                          "size": path.stat().st_size, "way": "razer" if depot.writable(path) else "windows"}
            if any(part != version for part in parts.values()):
                found[url]["parts"] = parts
    return list(found.values())


def lvfs(source: str) -> list[dict]:
    makers = {"Logitech": "logitech", "Corsair": "corsair", "SteelSeries": "steelseries", "Wacom": "wacom"}
    found = {}
    for part in ET.parse(source).getroot().iter("component"):
        vendor, name = makers.get(part.findtext("developer_name", "")), part.findtext("name", "")
        words = part.findtext("id", "")
        if not vendor or re.search(r"camera|rally|meetup|tap\b|\.sync|scribe|video|bar", words + name, re.IGNORECASE):
            continue
        guids = [f.text for f in part.iter("firmware") if f.get("type") == "flashed"]
        for release in part.iter("release"):
            artifact = next((a for a in release.iter("artifact") if a.get("type") == "binary"), None)
            if artifact is None:
                continue
            url = artifact.findtext("location").replace("https://fwupd.org/", "https://cdn.fwupd.org/")
            sums = {c.get("type"): c.text for c in artifact.iter("checksum")}
            sizes = {s.get("type"): int(s.text) for s in artifact.iter("size")}
            row = found.setdefault(url, {"vendor": vendor, "name": name if name != "Unifying" else f"Unifying-Empfänger ({release.get('version')[:5]})",
                                         "kind": _kind(words + " " + name, vendor), "pids": ["c52b"] if name == "Unifying" else [], "guids": [], "version": release.get("version"),
                                         "file": artifact.findtext("filename"), "url": url, "page": "https://fwupd.org/lvfs/devices/" + words, "sha256": sums["sha256"],
                                         "size": sizes["download"], "way": "fwupd", "at": int(release.get("timestamp", 0)), "part": words})
            row["guids"] = sorted({*row["guids"], *guids})
    # Je Gerät die neueste Fassung und die davor, damit auch ein Schritt zurück geht
    kept, count = [], {}
    for row in sorted(found.values(), key=lambda r: -r["at"]):
        count[row["part"]] = count.get(row["part"], 0) + 1
        if count.pop("", 0) or count[row["part"]] <= 2:
            kept.append({k: v for k, v in row.items() if k not in ("at", "part")})
    return kept


def _kind(text: str, vendor: str) -> str:
    text = text.lower()
    if vendor == "wacom":
        return "tablet"
    for kind, words in {"dongle": ("receiver", "unifying", "bolt", "dongle"), "headset": ("headset", "arctis"), "keyboard": ("keyboard", "keys"), "gamepad": ("gamepad",)}.items():
        if any(word in text for word in words):
            return kind
    return "mouse"


def logitech(folder: str) -> list[dict]:
    from desktopmanager.core import depot

    found = []
    for name, kind, path, article, version in LOGITECH:
        file = Path(folder) / path.rsplit("/", 1)[-1]
        found.append({"vendor": "logitech", "name": name, "kind": kind, "pids": [], "marks": depot.marks(file), "version": version, "file": file.name, "url": LOGI + path,
                      "page": SUPPORT + article if article else "https://support.logi.com/", "sha256": hashlib.sha256(file.read_bytes()).hexdigest(),
                      "size": file.stat().st_size, "way": "windows"})
    return found


def measure(rows: list[dict]) -> None:
    for row in rows:
        if not row["size"]:
            with urllib.request.urlopen(urllib.request.Request(row["url"], method="HEAD"), timeout=30) as reply:
                row["size"] = int(reply.headers["Content-Length"])


if __name__ == "__main__":
    what, *sources = [word for word in sys.argv[1:] if word != "--pruefen"]
    rows = json.loads(OUT.read_text()) if OUT.exists() else []
    fresh = {"razer": razer, "lvfs": lvfs, "logitech": logitech}[what](*sources)
    if "--pruefen" in sys.argv:
        measure(fresh)
    rows = sorted([r for r in rows if ("lvfs" if r["way"] == "fwupd" else r["vendor"]) != what] + fresh, key=lambda r: (r["vendor"], r["name"], r["version"]))
    OUT.write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n]\n")
    print(len(fresh), "Einträge,", len(rows), "insgesamt")
