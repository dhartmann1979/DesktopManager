"""Einbau in GNOME und KDE Plasma und die D-Bus-Schnittstelle dafür, ohne laufenden Desktop."""

import configparser
import json
import xml.etree.ElementTree as ET
from types import SimpleNamespace

import pytest

from desktopmanager import desk, gnome, plasma, windows


@pytest.fixture
def daten(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    return tmp_path


def _all(folder):
    return sorted(p.relative_to(folder) for p in folder.rglob("*") if p.is_file())


def test_plasma_einrichten_nachziehen_entfernen(daten):
    data = daten / "data"
    other = data / "plasma/plasmoids/fremd/metadata.json"
    other.parent.mkdir(parents=True)
    other.write_text("{}")
    plasma.install()
    assert plasma.installed() and not [p for p in data.rglob("*") if p.name.endswith(".neu")]
    widget = data / plasma.WIDGET / "contents/ui/main.qml"
    before = widget.read_text()
    widget.write_text("alt")
    plasma.refresh()
    assert widget.read_text() == before
    plasma.remove()
    assert _all(data) == [other.relative_to(data)]


def test_plasma_laesst_ein_gewaehltes_design_liegen(daten):
    plasma.install()
    chosen = daten / "config/kdedefaults/kwinrc"
    chosen.parent.mkdir(parents=True)
    chosen.write_text("[org.kde.kdecoration2]\ntheme=__aurorae__svg__Tafkardarso\n")
    with pytest.raises(ValueError, match="noch gewählt"):
        plasma.remove()
    assert not plasma.installed() and (daten / "data/aurorae/themes/Tafkardarso/decoration.svg").exists()
    chosen.unlink()
    plasma.remove()
    assert not _all(daten / "data")


def test_eintrag_in_den_systemeinstellungen_findet_den_starter(daten):
    launcher = daten / ".local/bin/desktopmanager"
    launcher.parent.mkdir(parents=True)
    launcher.touch()
    plasma.install()
    entry = configparser.ConfigParser(interpolation=None)
    entry.optionxform = str
    entry.read(daten / "data" / plasma.ENTRY)
    assert entry["Desktop Entry"]["Exec"] == f'"{launcher}"' and entry["Desktop Entry"]["X-KDE-System-Settings-Parent-Category"] == "input-devices"


def test_dateien_des_plasma_designs_sind_vollstaendig():
    theme = plasma.SOURCE / "aurorae/themes/Tafkardarso"
    names = {e.get("id") for e in ET.parse(theme / "decoration.svg").iter() if e.get("id")}
    for prefix in ("decoration", "decoration-inactive"):
        assert {f"{prefix}-{part}" for part in ("topleft", "top", "topright", "left", "center", "right", "bottomleft", "bottom", "bottomright")} <= names
    for button in ("close", "minimize", "maximize", "restore"):
        assert {"active-center", "inactive-center", "hover-center", "pressed-center"} <= {e.get("id") for e in ET.parse(theme / f"{button}.svg").iter()}
    for file in plasma.SOURCE.rglob("metadata.json"):
        assert json.loads(file.read_text())["KPlugin"]["Id"]


def test_gnome_einrichten_und_entfernen(daten, monkeypatch):
    enabled = ["andere@test"]

    def run(command, **_):
        if command[:2] == ["gsettings", "set"]:
            enabled[:] = eval(command[-1])
        if "--schemadir" in command:
            return SimpleNamespace(stdout="@a{ss} {}")
        return SimpleNamespace(stdout=str(enabled))

    monkeypatch.setattr(gnome.subprocess, "run", run)
    gnome.install()
    assert gnome.installed() and enabled == ["andere@test", gnome.UUID]
    style = daten / "config/gtk-4.0/gtk.css"
    style.parent.mkdir(parents=True)
    style.write_text(f"{gnome.IMPORT}\nwindow {{ }}\n")
    gnome.remove()
    assert not gnome.installed() and enabled == ["andere@test"] and style.read_text() == "window { }\n" and not _all(daten / "data")


@pytest.mark.parametrize(("desktop", "module"), [("GNOME", gnome), ("ubuntu:GNOME", gnome), ("KDE", plasma), ("sway", None)])
def test_erkennt_den_desktop(monkeypatch, desktop, module):
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", desktop)
    for part in (gnome, plasma):
        monkeypatch.setattr(part.shutil, "which", lambda name: name)
    monkeypatch.setattr(windows, "available", lambda: False)
    found = desk.current()
    assert (found and found[1]) is module
    assert (desk.state() is None) == (module is None)


def test_schnittstelle_nimmt_nur_an_was_das_geraet_kann():
    pytest.importorskip("desktopmanager.qt")
    from desktopmanager.bus import Service

    calls = []
    base = {"vendor": "x", "link": "radio", "online": True, "access": True, "configurable": True, "hours_left": None, "firmware": "1", "battery": None}
    mouse = base | {"id": "maus", "name": "Maus", "kind": "mouse", "caps": {}, "settings": {"stages": [400, 800, 1600, 0], "stage_count": 3, "stage": 1}}
    board = base | {"id": "tasten", "name": "Tasten", "kind": "keyboard", "caps": {"effects": ["off", "color"], "brightness": [0, 100]},
                    "settings": {"lighting": {"source": "app", "effect": "off"}, "brightness": 40}}
    signal = SimpleNamespace(connect=lambda call: None)
    backend = SimpleNamespace(devices=[mouse, board, mouse | {"id": "notebook-touchpad"}], devicesChanged=signal, appChanged=signal,
                              app={"tray": {"per_device": True, "order": [], "hidden": [], "limit": 0}},
                              submit=lambda *a, **k: calls.append(a), toggleLight=lambda d: calls.append(("light", d)))
    service = Service(backend)
    shown = json.loads(service.GetState())["devices"]
    assert [d["id"] for d in shown] == ["maus", "tasten"] and shown[0]["stages"] == [400, 800, 1600] and shown[1]["light"] is False
    service.SetStage("maus", 2)
    service.SetStage("maus", 3)
    service.SetStage("fehlt", 0)
    service.SetBrightness("tasten", 900, True)
    service.SetBrightness("maus", 5, False)
    service.SetLight("tasten", False)
    service.SetLight("tasten", True)
    assert calls == [("maus", "stage", 2), ("tasten", "brightness", 100), ("light", "tasten")]


def test_gnome_ausbauen_bringt_schrift_stil_und_dateien_zurueck(daten, monkeypatch):
    font, scheme = "org.gnome.desktop.interface font-name", "org.gnome.desktop.interface color-scheme"
    now, calls = {font: "'IBM Plex Sans 12'", scheme: "'default'"}, []

    def run(command, **_):
        calls.append(command)
        if command[:2] == ["gsettings", "--schemadir"] and "get" in command:
            return SimpleNamespace(stdout=str({font: "'Cantarell 12'", scheme: ""}))
        if command[1] == "get":
            return SimpleNamespace(stdout=now.get(" ".join(command[2:]), "@as []"))
        return SimpleNamespace(stdout="")

    monkeypatch.setattr(gnome.subprocess, "run", run)
    gnome.install()
    folder = daten / "config/gtk-3.0"
    folder.mkdir(parents=True)
    (folder / gnome.STYLE).write_text("/* before: false */\nwindow { }")
    (folder / "gtk.css").write_text(gnome.IMPORT + "\n")
    (folder / "settings.ini").write_text("[Settings]\ngtk-application-prefer-dark-theme=1\ngtk-cursor-blink=true\n")
    gnome.remove()
    assert ["gsettings", "set", *font.split(), "'Cantarell 12'"] in calls
    assert not [c for c in calls if c[1] in ("set", "reset") and c[-1] == "color-scheme"]  # hell gestellt hat ihn jemand von Hand
    assert (folder / "settings.ini").read_text() == "[Settings]\ngtk-application-prefer-dark-theme=false\ngtk-cursor-blink=true\n"
    assert [f.name for f in folder.iterdir()] == ["settings.ini"]


def test_leiste_bekommt_auswahl_anzahl_und_reihenfolge():
    pytest.importorskip("desktopmanager.qt")
    from desktopmanager.tray import candidates, chosen, move

    def one(name, percent):
        return {"id": name, "battery": {"percent": percent} if percent else None, "access": True, "configurable": True, "link": "cable"}

    devices = [one("a", 50), one("b", 20), one("c", 70), one("kabel", None), one("d", 90)]
    settings = {"per_device": True, "order": ["d", "weg", "b"], "hidden": ["b"], "limit": 2}

    def names(found):
        return [d["id"] for d in found]

    assert names(candidates(devices, settings)) == ["d", "b", "a", "c"]
    assert names(chosen(devices, settings)) == ["d", "a"]
    assert names(chosen(devices, settings | {"limit": 0})) == ["d", "a", "c"]
    assert names(chosen(devices, settings | {"per_device": False})) == ["a"]  # b ist leerer, aber ausgeblendet
    assert chosen(devices, settings | {"hidden": ["a", "b", "c", "d"]}) == []
    assert move(["d", "weg", "b"], ["d", "b", "a", "c"], "c", 0) == ["c", "weg", "d", "b", "a"]  # „weg“ behält seinen Platz
