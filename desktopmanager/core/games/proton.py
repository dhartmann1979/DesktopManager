"""Spiele auf diesem Rechner: findet sie und legt die nachgebauten Windows-Bibliotheken in ihre Umgebung.

Unter Proton und Wine hat jedes Spiel sein eigenes „Laufwerk C“. Dort hinein kommen die DLLs aus ``assets/bruecke``, die
Adresse für GameSense und zwei Einträge in der Registry. Das geschieht nur auf Klick, je Spiel, und lässt sich ganz
zurücknehmen. Dateien des Spiels selbst werden nur für Corsair ersetzt, mit Sicherung.
Spiele mit Anti-Cheat bekommen keine einzige DLL, nur die Adresse für GameSense.
"""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import threading
from pathlib import Path

from . import states

log = logging.getLogger(__name__)

ASSETS = Path(__file__).resolve().parent.parent.parent / "assets/bruecke"
MARK = b"DesktopManager-Bruecke"
BACKUP = ".vor-desktopmanager"
CLSID = "{a6519e67-7632-4375-afdf-caa889744403}"
HOME = "Program Files/DesktopManager"
PROPS = "ProgramData/SteelSeries/SteelSeries Engine 3/coreProps.json"
SYSTEM = {"RzChromaSDK64.dll": ("x64",), "RzChromaSDK.dll": ("x86",), "LightFX.dll": ("x64", "x86")}  # Name -> Fassungen
CORSAIR = re.compile(r"(cuesdk|icuesdk)(\.x64)?(_20\d\d)?\.dll", re.IGNORECASE)
CLUES = {"Logitech": re.compile(r"logitechled|logitechg?\w*led|lgled", re.IGNORECASE), "Chroma": re.compile(r"chroma", re.IGNORECASE),
         "CORSAIR": CORSAIR, "SteelSeries": re.compile(r"gamesense|steelseries", re.IGNORECASE),
         "Alienware": re.compile(r"lightfx", re.IGNORECASE)}
GUARDS = re.compile(r"easyanticheat|battleye|beservice|eaanticheat|anticheatexpert|gameguard|nprotect|punkbuster|vanguard|^be(client|launcher)", re.IGNORECASE)
MAX_ENTRIES = 30000


class ProtonError(Exception):
    """Mit einem Satz für die Oberfläche"""


# ---- Suchen ----


def steam_roots(home: Path) -> list[Path]:
    places = [home / ".local/share/Steam", home / ".steam/steam", home / ".steam/root",
              home / ".var/app/com.valvesoftware.Steam/.local/share/Steam", home / "snap/steam/common/.local/share/Steam"]
    return list(dict.fromkeys(p.resolve() for p in places if (p / "steamapps").is_dir()))


def libraries(home: Path) -> list[Path]:
    found = []
    for root in steam_roots(home):
        found.append(root)
        try:
            text = (root / "steamapps/libraryfolders.vdf").read_text(errors="replace")
        except OSError:
            continue
        found += [Path(p.replace("\\\\", "\\")) for p in re.findall(r'"path"\s+"([^"]+)"', text)]
    return list(dict.fromkeys(p.resolve() for p in found if (p / "steamapps").is_dir()))


def _look(folder: Path) -> tuple[set[str], bool, list[Path]]:
    """Welche Lichtschnittstellen liegen dem Spiel bei, hat es einen Anti-Cheat, und wo liegen Corsairs DLLs?"""
    clues, guarded, corsair, left = set(), False, [], MAX_ENTRIES
    for path, folders, files in os.walk(folder):
        for name in (*folders, *files):
            guarded = guarded or bool(GUARDS.search(name))
            clues.update(k for k, pattern in CLUES.items() if pattern.search(name))
        corsair += [Path(path, name) for name in files if CORSAIR.fullmatch(name)]
        left -= len(files) + len(folders)
        if left < 0:
            break
    return clues, guarded, corsair


def _tool(name: str) -> bool:
    return bool(re.match(r"(Proton|Steam Linux Runtime|Steamworks)", name))


def find(home: Path) -> list[dict]:
    """Alle Spiele mit eigener Windows-Umgebung, dazu Spiele von Valve mit Spielstand"""
    games = []
    for library in libraries(home):
        for manifest in sorted((library / "steamapps").glob("appmanifest_*.acf")):
            try:
                text = manifest.read_text(errors="replace")
            except OSError:
                continue
            values = dict(re.findall(r'"(appid|name|installdir)"\s+"([^"]*)"', text))
            if not {"appid", "name", "installdir"} <= values.keys() or _tool(values["name"]) or not values["appid"].isdigit():
                continue
            folder = library / "steamapps/common" / Path(values["installdir"]).name
            prefix = library / "steamapps/compatdata" / values["appid"] / "pfx"
            state = next((name for name, entry in states.FILES.items() if entry[0] == int(values["appid"])), "")
            if folder.is_dir() and (state or (prefix / "drive_c").is_dir()):
                games.append({"id": f"steam-{values['appid']}", "name": values["name"], "from": "Steam", "folder": str(folder),
                              "prefix": "" if state else str(prefix), "state": state})
    for shop, patterns in {
        "Heroic": ("Games/Heroic/Prefixes/*", "Games/Heroic/Prefixes/*/*", ".var/app/com.heroicgameslauncher.hgl/Games/Heroic/Prefixes/*/*"),
        "Bottles": (".local/share/bottles/bottles/*", ".var/app/com.usebottles.bottles/data/bottles/bottles/*"),
        "Lutris": ("Games/*",), "Wine": (".wine",),
    }.items():
        for pattern in patterns:
            for folder in sorted(home.glob(pattern)):
                prefix = folder / "pfx" if (folder / "pfx/drive_c").is_dir() else folder
                if (prefix / "drive_c/windows").is_dir():
                    games.append({"id": f"{shop.lower()}-{folder.name}", "name": "Wine (Standard)" if shop == "Wine" else folder.name, "from": shop,
                                  "folder": "", "prefix": str(prefix), "state": ""})
    return list({(g["prefix"] or g["id"]): g for g in games}.values())


# ---- Registry ----


def _sections(prefix_64: bool) -> dict[bytes, bytes]:
    place = "C:\\\\" + HOME.replace("/", "\\\\")
    main, wow = ("x64", "x86") if prefix_64 else ("x86", "")
    found = {f"[Software\\\\Classes\\\\CLSID\\\\{CLSID}\\\\ServerBinary]": f'@="{place}\\\\{main}\\\\LogitechLed.dll"',
             "[Software\\\\Razer Chroma SDK]": '"Enable"=dword:00000001'}
    if wow:
        found[f"[Software\\\\Classes\\\\Wow6432Node\\\\CLSID\\\\{CLSID}\\\\ServerBinary]"] = f'@="{place}\\\\{wow}\\\\LogitechLed.dll"'
        found["[Software\\\\Wow6432Node\\\\Razer Chroma SDK]"] = '"Enable"=dword:00000001'
    return {head.encode(): value.encode() for head, value in found.items()}


def registry(text: bytes, *, present: bool) -> bytes:
    """``system.reg`` mit oder ohne die eigenen Abschnitte. Alles andere bleibt Byte für Byte."""
    own = _sections(b"#arch=win32" not in text)
    lines, found, skipping = text.split(b"\n"), [], False
    for line in lines:
        if line.startswith(b"["):
            skipping = line[:line.rfind(b"]") + 1] in own
        if not skipping:
            found.append(line)
    body = b"\n".join(found).rstrip(b"\n") + b"\n"
    if present:
        body += b"".join(b"\n" + head + b" 1700000000\n" + value + b"\n" for head, value in own.items())
    return body


# ---- Einrichten ----


def _ours(path: Path) -> bool:
    try:
        return MARK in path.read_bytes()
    except OSError:
        return False


def _place(source: Path, target: Path) -> None:
    """Legt eine DLL ab. Eine fremde an derselben Stelle wird gesichert, ein Verweis nur ersetzt, nie beschrieben."""
    if (target.exists() or target.is_symlink()) and not _ours(target):
        kept = target.with_name(target.name + BACKUP)
        if not kept.exists() and not kept.is_symlink():
            target.rename(kept)
    target.parent.mkdir(parents=True, exist_ok=True)
    fresh = target.with_name(target.name + ".neu")
    shutil.copyfile(source, fresh)
    fresh.replace(target)


def _take_back(target: Path) -> None:
    if _ours(target):
        target.unlink()
    kept = target.with_name(target.name + BACKUP)
    if (kept.exists() or kept.is_symlink()) and not target.exists():
        kept.rename(target)


def running(prefix: Path) -> bool:
    """Läuft gerade ein Programm in dieser Umgebung? Wine schriebe seine Registry sonst über unsere."""
    wanted = {str(prefix).rstrip("/"), str(prefix.resolve())}
    for place in Path("/proc").glob("[0-9]*/environ"):
        try:
            entries = place.read_bytes().split(b"\0")
        except OSError:
            continue
        if any(e[11:].decode(errors="replace").rstrip("/") in wanted for e in entries if e.startswith(b"WINEPREFIX=")):
            return True
    return False


def _targets(prefix: Path) -> list[tuple[Path, Path]]:
    drive = prefix / "drive_c"
    both = (drive / "windows/syswow64").is_dir()
    folders = {"x64": drive / "windows/system32", "x86": drive / "windows/syswow64"} if both else {"x86": drive / "windows/system32"}
    found = [(ASSETS / kind / name, folders[kind] / name) for name, kinds in SYSTEM.items() for kind in kinds if kind in folders]
    return found + [(ASSETS / kind / "LogitechLed.dll", drive / HOME / kind / "LogitechLed.dll") for kind in folders]


def _props(prefix: Path) -> Path:
    return prefix / "drive_c" / PROPS


def installed(game: dict) -> bool:
    if game["state"]:
        return (Path(game["folder"]) / states.FILES[game["state"]][2]).is_file()
    if game.get("guarded"):
        return _props(Path(game["prefix"])).is_file()
    return all(_ours(target) for _, target in _targets(Path(game["prefix"])))


def install(game: dict, port: int, corsair: list[Path] = ()) -> None:
    if game["state"]:
        target = Path(game["folder"]) / states.FILES[game["state"]][2]
        if not target.parents[1].is_dir():
            raise ProtonError("Der Ordner des Spiels sieht anders aus als erwartet.")
        target.parent.mkdir(exist_ok=True)
        target.write_text(states.config(game["state"], port))
        return
    prefix = Path(game["prefix"])
    if running(prefix):
        raise ProtonError("Das Spiel läuft noch. Beende es und versuche es dann noch einmal.")
    hive = prefix / "system.reg"
    if not hive.is_file():
        raise ProtonError("Starte das Spiel einmal, damit seine Windows-Umgebung entsteht.")
    props = _props(prefix)
    kept = props.with_name(props.name + BACKUP)
    if props.exists() and not kept.exists() and f":{port}\"" not in props.read_text(errors="replace"):
        props.rename(kept)
    props.parent.mkdir(parents=True, exist_ok=True)
    props.write_text(json.dumps({"address": f"127.0.0.1:{port}"}))
    if game.get("guarded"):  # Fremde DLLs könnte ein Anti-Cheat als Manipulation werten
        return
    for source, target in _targets(prefix):
        _place(source, target)
    _hive(hive, present=True)
    for target in corsair:
        wide = "x64" in target.name.lower()
        _place(ASSETS / ("x64" if wide else "x86") / ("iCUESDK.dll" if target.name.lower().startswith("i") else "CUESDK.dll"), target)


def remove(game: dict, corsair: list[Path] = ()) -> None:
    if game["state"]:
        (Path(game["folder"]) / states.FILES[game["state"]][2]).unlink(missing_ok=True)
        return
    prefix = Path(game["prefix"])
    if running(prefix):
        raise ProtonError("Das Spiel läuft noch. Beende es und versuche es dann noch einmal.")
    for _, target in _targets(prefix):
        _take_back(target)
    for target in corsair:
        _take_back(target)
    props = _props(prefix)
    props.unlink(missing_ok=True)
    kept = props.with_name(props.name + BACKUP)
    if kept.exists():
        kept.rename(props)
    if (prefix / "system.reg").is_file():
        _hive(prefix / "system.reg", present=False)
    for folder in (prefix / "drive_c" / HOME / "x64", prefix / "drive_c" / HOME / "x86", prefix / "drive_c" / HOME):
        try:
            folder.rmdir()
        except OSError:
            pass  # fehlt oder enthält etwas Fremdes


def _hive(path: Path, *, present: bool) -> None:
    before = path.read_bytes()
    after = registry(before, present=present)
    if after != before:
        fresh = path.with_name("system.reg.neu")
        fresh.write_bytes(after)
        shutil.copymode(path, fresh)
        fresh.replace(path)


class Library:
    """Die Spieleliste für die Oberfläche. Suchen und Einrichten laufen in einem eigenen Thread."""

    def __init__(self, games, home: Path | None = None):
        self.games, self.home = games, home or Path.home()
        self.found: list[dict] = []
        self.busy = False
        self.report = lambda text, error: None
        self._corsair: dict[str, list[Path]] = {}
        self._lock = threading.Lock()

    def scan(self) -> None:
        self._run(lambda: None)

    def switch(self, name: str, on: bool) -> None:
        def work():
            game = next((g for g in self.found if g["id"] == name), None)
            if game is None:
                return
            try:
                if on:
                    install(game, self.games.ports["local"], self._corsair.get(name, []))
                    hint = " Trage in Steam bei Dota 2 noch die Startoption -gamestateintegration ein." if game["state"] == "dota2" else ""
                    self.report(f"{game['name']} ist eingerichtet.{hint}", False)
                else:
                    remove(game, self._corsair.get(name, []))
                    self.report(f"{game['name']} ist wieder wie vorher.", False)
            except ProtonError as error:
                self.report(str(error), True)
            except OSError as error:
                self.report(f"Das ging nicht: {error.strerror or error}", True)
        self._run(work)

    def _run(self, work) -> None:
        def run():
            with self._lock:
                self.busy = True
                self.games.changed()
                try:
                    work()
                    self._refresh()
                except Exception:
                    log.exception("Spielesuche")
                finally:
                    self.busy = False
                    self.games.changed()
        threading.Thread(target=run, name="spielesuche", daemon=True).start()

    def _refresh(self) -> None:
        found, corsair = [], {}
        for game in find(self.home):
            clues, guarded, places = _look(Path(game["folder"])) if game["folder"] and not game["state"] else (set(), False, [])
            corsair[game["id"]] = places
            game = {**game, "clues": sorted(clues), "guarded": guarded}
            found.append({**game, "ready": installed(game)})
        self._corsair = corsair
        self.found = sorted(found, key=lambda g: (not g["ready"], not g["state"], not g["clues"], g["name"].lower()))


class Demo(Library):
    """Ausgedachte Spiele für ``--demo`` und die Bilder im Handbuch"""

    def _refresh(self) -> None:
        empty = {"folder": "", "prefix": "", "state": "", "clues": [], "guarded": False, "ready": False}
        self.found = self.found or [
            {**empty, "id": "a", "name": "Counter-Strike 2", "from": "Steam", "state": "cs2", "ready": True},
            {**empty, "id": "b", "name": "Sternenkurier", "from": "Steam", "clues": ["Chroma", "Logitech"], "ready": True},
            {**empty, "id": "c", "name": "Drachental", "from": "Heroic", "clues": ["CORSAIR", "SteelSeries"]},
            {**empty, "id": "d", "name": "Letzte Zone", "from": "Steam", "clues": ["Chroma"], "guarded": True},
            {**empty, "id": "e", "name": "Nachtfahrt", "from": "Lutris"}]

    def switch(self, name: str, on: bool) -> None:
        self.found = [{**g, "ready": on} if g["id"] == name else g for g in self.found]
        self.games.changed()
