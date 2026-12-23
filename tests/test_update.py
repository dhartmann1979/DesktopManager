"""Updates der App (mit einer echten Installation in einem Testordner) und der Firmware."""

import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import types
import urllib.error
from pathlib import Path

import pytest

from desktopmanager import __version__
from desktopmanager.core import firmware, update
from desktopmanager.core.config import Config, autostart_file

ROOT = Path(__file__).resolve().parents[1]
NEW = "99.1.0"


def bundle(tmp_path, version=NEW, break_it=False) -> bytes:
    """Archiv wie aus dem Release-Ablauf, mit anderer Versionsnummer"""
    top = tmp_path / "bau" / f"desktopmanager-{version}"
    shutil.copytree(ROOT / "desktopmanager", top / "desktopmanager", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(ROOT / "packaging", top / "packaging")
    shutil.copy(ROOT / "install.sh", top)
    init = top / "desktopmanager/__init__.py"
    init.write_text(init.read_text().replace(__version__, version) + ("\nraise RuntimeError\n" if break_it else ""))
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as archive:
        archive.add(top, top.name)
    return out.getvalue()


def answer(data=b"", version=NEW, **asset):
    name = f"desktopmanager-{version}.tar.gz"
    url = f"https://github.com/{update.REPOSITORY}/releases/download/v{version}/{name}"
    entry = {"name": name, "browser_download_url": url, "digest": "sha256:" + hashlib.sha256(data).hexdigest(), **asset}
    return json.dumps({"tag_name": f"v{version}", "body": "Neu", "assets": [entry]}).encode()


@pytest.fixture
def server(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    files = {}

    def get(url, limit):
        found = files["api" if url == update.LATEST else "archiv"]
        if isinstance(found, Exception):
            raise found
        return found

    monkeypatch.setattr(update, "_get", get)
    return files


def test_versionen():
    assert update.number("0.10.0") > update.number("0.9.9") and update.number("1.0") == update.number("1.0.0")
    with pytest.raises(update.UpdateError):
        update.number("1.0; rm")


def test_nichts_neues(server):
    server["api"] = answer(version=__version__)
    assert update.latest() is None
    server["api"] = urllib.error.HTTPError("", 404, "", {}, None)
    assert update.latest() is None
    server["api"] = urllib.error.URLError("aus")
    with pytest.raises(update.UpdateError, match="nicht erreichbar"):
        update.latest()


@pytest.mark.parametrize("asset", [{"digest": None}, {"browser_download_url": "https://example.org/x.tar.gz"}, {"name": "x"}])
def test_ungeprueftes_wird_nicht_geladen(server, asset):
    server["api"] = answer(**asset)
    with pytest.raises(update.UpdateError, match="nicht geprüft"):
        update.latest()


def test_falsche_pruefsumme(server):
    server.update(api=answer(b"echt"), archiv=b"falsch")
    with pytest.raises(update.UpdateError, match="beschädigt"):
        update.fetch(update.latest())
    assert update.staged() == "" and not update._staged().exists()


def test_kaputte_version_wird_verworfen(server, tmp_path):
    data = bundle(tmp_path, break_it=True)
    server.update(api=answer(data), archiv=data)
    with pytest.raises(update.UpdateError, match="startet nicht"):
        update.fetch(update.latest())
    assert update.staged() == ""


def test_von_der_installation_bis_zur_neuen_version(server, tmp_path):
    pytest.importorskip("desktopmanager.qt")
    data_home, tools = tmp_path / "data", tmp_path / "tools"
    tools.mkdir()
    (tools / "id").write_text("#!/bin/sh\necho 1000\n")  # install.sh lehnt root ab, in Containern sind Tests oft root
    (tools / "id").chmod(0o755)
    path = f"{tools}:{Path(sys.executable).parent}:{os.environ['PATH']}"
    environment = {**os.environ, "XDG_DATA_HOME": str(data_home), "PATH": path}
    subprocess.run(["sh", str(ROOT / "install.sh")], env=environment, check=True, capture_output=True)
    installed = {**environment, "PYTHONPATH": str(data_home / "desktopmanager")}

    def run(code):
        return subprocess.run([sys.executable, "-c", code], env=installed, cwd=tmp_path, capture_output=True, text=True, check=True).stdout.strip()

    data = bundle(tmp_path)
    server.update(api=answer(data), archiv=data)
    update.fetch(update.latest())
    assert update.staged() == NEW and update.activate() is False  # der Quellordner tauscht sich nie selbst aus
    version = "import desktopmanager; print(desktopmanager.__version__)"
    assert run(version) == __version__
    assert run("from desktopmanager.core import update as u; print(u.kind(), u.activate())") == "installed True"
    assert run(version) == NEW and not update._staged().exists()
    begin = "from desktopmanager.core import update as u; print(u.revert())"
    assert run(begin) == "False"
    assert run("from desktopmanager.core import update as u; u.proven(); print(u.revert(), u._read('frisch'))") == "False"
    assert not (data_home / "desktopmanager/vorher").exists()
    assert (tmp_path / ".local/bin/desktopmanager").exists()


def test_vorige_version_kommt_zurueck(tmp_path, monkeypatch):
    """Endet eine neue Version zweimal gleich nach dem Start, darf niemand vor einer kaputten App sitzen"""
    home = update._home()
    for name, text in (("desktopmanager", "neu"), ("vorher", "alt")):
        (home / name).mkdir(parents=True)
        (home / name / "inhalt").write_text(text)
    monkeypatch.setattr(update, "PACKAGE", (home / "desktopmanager").resolve())
    (home / "frisch").write_text(f"{__version__} 0")
    assert [update.revert() for _ in range(3)] == [False, False, True]
    assert (home / "desktopmanager/inhalt").read_text() == "alt"
    assert {p.name for p in home.iterdir()} == {"desktopmanager", "gesperrt"}
    assert not update.revert()


def test_gesperrte_version_wird_nicht_noch_einmal_geladen(server, tmp_path):
    data = bundle(tmp_path)
    server.update(api=answer(data), archiv=data)
    update._home().mkdir(parents=True, exist_ok=True)
    (update._home() / "gesperrt").write_text(NEW)
    with pytest.raises(update.UpdateError, match="wartet auf die nächste"):
        update.latest()


def test_umzug_von_rapoodesktop(tmp_path):
    old = tmp_path / "config/rapoodesktop"
    old.mkdir(parents=True)
    (old / "config.json").write_text(json.dumps({"theme": "daylight", "presets": {"m": {"Vor RapooDesktop": {"rate": 500}}}}))
    old_start = autostart_file("rapoodesktop")
    old_start.parent.mkdir()
    old_start.write_text("alt")
    config = Config()
    assert config.data["theme"] == "daylight" and config.data["presets"]["m"] == {"Vor DesktopManager": {"rate": 500}}
    assert not old_start.exists() and "desktopmanager" in autostart_file().read_text()
    assert (old / "config.json").exists()


# ---- Firmware ----

BOLT = {"Name": "Bolt Receiver", "DeviceId": "ab" * 20, "VendorIds": ["HIDRAW:0x046D"], "Version": "MPR05.00_B0009",
        "InstanceIds": ["HIDRAW\\VEN_046D&DEV_C548"], "Flags": ["updatable"]}
MOUSE = {"Name": "M650", "DeviceId": "cd" * 20, "VendorIds": ["HIDRAW:0x046D"], "Version": "RBM16.00_B0009",
         "InstanceIds": ["HIDRAW\\VEN_046D&MOD_B02A00000000"], "Flags": ["updatable"]}
CPU = {"Name": "CPU", "DeviceId": "ef" * 20, "InstanceIds": ["CPUID\\PRO_0"], "Flags": ["internal"]}


@pytest.fixture
def fwupd(monkeypatch):
    calls, codes = [], {}

    def run(command, **_):
        calls.append(command[1:])
        out = {"get-devices": {"Devices": [BOLT, MOUSE, CPU]},
               "get-updates": {"Devices": [{**BOLT, "Releases": [{"Version": "MPR05.01_B0010", "InstallDuration": 30}]}]},
               "get-remotes": {"Remotes": [{"Kind": "download", "Enabled": True, "Mtime": 5}]}}.get(command[1], {})
        code, error = codes.get(command[1], (0, ""))
        return types.SimpleNamespace(returncode=code, stdout=json.dumps(out), stderr=error)

    monkeypatch.setattr(firmware.subprocess, "run", run)
    service = firmware.Fwupd()
    service.calls, service.codes = calls, codes
    return service


def ours(vendor, usb, name="x"):
    return {"id": name, "vendor": vendor, "name": name, "kind": "mouse", "usb": usb, "firmware": "1.0"}


def test_firmware_uebersicht(fwupd):
    known = fwupd.devices()
    assert [k["name"] for k in known] == ["Bolt Receiver", "M650"]
    devices = [ours("logitech", "046d:b02a", "M650"), ours("logitech", "046d:407c", "G915"), ours("rapoo", "24ae:1225", "VT0"),
               ours("razer", "1532:00ab", "Basilisk")]
    receivers = [{"vendor": "logitech", "name": "Bolt", "usb": "046d:c548", "firmware": "05.00.B0009"}]
    rows = {r["name"]: r for r in firmware.rows(devices, receivers, known, usable=fwupd.has_source())}
    assert {name: row["state"] for name, row in rows.items()} == {
        "M650": "current", "G915": "elsewhere", "VT0": "elsewhere", "Basilisk": "elsewhere", "Bolt": "update"}
    assert rows["Bolt"]["update"] == "MPR05.01_B0010" and rows["G915"]["version"] == "1.0"
    assert all(rows[name]["link"].startswith("https://") and not rows[name]["fwupd"] for name in ("G915", "VT0", "Basilisk"))
    # Ohne geladene Liste nie „aktuell“ behaupten
    rows = firmware.rows(devices[:1], [], known[1:], usable=False)
    assert rows[0]["state"] == "unknown"


def test_firmware_einspielen(fwupd):
    fwupd.install(BOLT["DeviceId"])
    assert fwupd.calls[-1][:3] == ["update", BOLT["DeviceId"], "--assume-yes"]
    assert not {"--force", "--allow-older", "--allow-reinstall", "--no-safety-check"} & set(fwupd.calls[-1])
    with pytest.raises(firmware.FirmwareError):
        fwupd.install("--force")
    for code, text, expected in ((2, "", "kein neues"), (1, "failed to obtain authorization", "freigegeben"), (1, "x", "nicht geklappt")):
        fwupd.codes["update"] = (code, text)
        with pytest.raises(firmware.FirmwareError, match=expected):
            fwupd.install(BOLT["DeviceId"])


def test_firmware_sagt_genauer_woran_es_liegt():
    g915 = ours("logitech", "046d:c33e", "G915") | {"flashable": True, "parts": [["Bootloader", "BL1 05.00.B0002"]], "revision": "9.04"}
    aerox = ours("steelseries", "1038:1838", "Aerox 3")
    rows = {r["name"]: r for r in firmware.rows([g915, aerox, ours("rapoo", "24ae:1225", "VT0")], [], [], usable=True)}
    assert rows["G915"]["state"] == "elsewhere" and "lässt sich aktualisieren" in rows["G915"]["text"]
    assert rows["G915"]["details"] == "Bootloader BL1 05.00.B0002 · USB-Stand 9.04" and rows["VT0"]["details"] == ""
    assert rows["Aerox 3"]["state"] == "unknown" and "neuere Version" in rows["Aerox 3"]["text"]
