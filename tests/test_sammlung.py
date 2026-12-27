"""Firmware-Sammlung, Lichtvorlagen und Schreibtisch ohne Oberfläche. Nichts wird aus dem Netz geladen."""

import hashlib
import io
import re
import subprocess
import urllib.request
import zipfile
from urllib.parse import urlsplit

import pytest
from test_rettung import CODE, dotnet, hexfile

from desktopmanager.core import depot, firmware, looks, razer, rescue, studio
from desktopmanager.core.depot import Depot, Entry


def entry(data=b"inhalt", **changes):
    row = {"vendor": "razer", "name": "Maus", "kind": "mouse", "version": "2.01.01", "file": "Maus.exe", "url": "https://dl.razerzone.com/Maus.exe",
           "page": "https://mysupport.razer.com/", "sha256": hashlib.sha256(data).hexdigest(), "size": len(data), "way": "razer", "pids": ("00aa", "00ab")}
    return Entry(**row | changes)


# ---- Liste ----


def test_liste_ist_vollstaendig_und_zeigt_nur_auf_hersteller():
    rows = depot.catalog()
    assert len(rows) > 150 and len({r.id for r in rows}) == len(rows)
    for row in rows:
        assert urlsplit(row.url).scheme == "https" and urlsplit(row.url).hostname in depot.HOSTS
        assert re.fullmatch(r"[0-9a-f]{64}", row.sha256) and row.page.startswith("https://") and row.name
        assert row.way in ("razer", "rk", "fwupd", "windows") and 0 < row.size < depot.LARGEST
        assert all(re.fullmatch(r"[0-9a-f]{4}", pid) for pid in row.pids)
        assert set(row.parts) <= set(row.pids)
        assert row.way != "razer" or (row.vendor == "razer" and row.pids)


# ---- Vergleich ----


@pytest.mark.parametrize(("version", "running", "standing"), [
    ("2.01.01", "2.01.01", "same"), ("2.01.01", "3.00.01", "older"), ("2.01.01", "1.09", "newer"), ("2.01.01", "2.01", "same"),
    ("1.14.00_r2", "1.13.00", "newer"), ("2.01.01", "", ""), ("", "1.0", ""), ("2.01.01", "2", ""), ("RQR12.11", "12.10.B0032", "newer")])
def test_vergleich(version, running, standing):
    assert depot.compare(entry(version=version), running) == standing


@pytest.mark.parametrize(("version", "marks", "running", "standing"), [
    ("127.1.7", ("U127",), "U1 27.01", "same"), ("127.1.7", ("U127",), "U1 27.00", "newer"), ("92.3.22", ("U92",), "U 92.03", "same"),
    ("14.2.7", ("MPM14",), "MPM 14.02.B0007", "same"), ("14.2.7", ("MPM14",), "MPM 15.02", ""), ("14.2.7", ("MPM14",), "RQI 12.10", "")])
def test_vergleich_mit_marken_von_logitech(version, marks, running, standing):
    assert depot.compare(entry(vendor="logitech", version=version, marks=marks), running) == standing


def test_empfaenger_wird_mit_seiner_eigenen_version_verglichen():
    both = entry(parts={"00aa": "2.01.01", "00ab": "1.04.00"})
    assert depot.compare(both, "1.04.00", "00ab") == "same" and depot.compare(both, "1.04.00", "00aa") == "newer"


def test_auskunft_zu_geraeten():
    mouse = depot.offers("razer", "00a5", "2.01.01")[0]
    assert mouse.name == "Viper V2 Pro" and mouse.way == "razer"
    assert depot.advice("razer", "00a5", "2.01.01")["state"] == "current"
    assert depot.advice("razer", "00a6", "1.05.00")["state"] == "current", "der Empfänger zählt eigene Versionen"
    older = depot.advice("razer", "00a5", "1.00.00")
    assert older["state"] == "offer" and older["entry"] == mouse.id and "2.01.01" in older["text"]
    assert "Windows" in depot.advice("razer", "0084", "1.00.00")["text"]
    assert depot.advice("razer", "ffff", "1.0") is None and depot.advice("rapoo", "00aa", "1.0") is None


def test_neuere_fassung_von_der_supportseite():
    assert "3.00.01" in depot.advice("razer", "00aa", "2.01.01")["text"]
    assert depot.advice("razer", "00aa", "3.00.01")["state"] == "current"


# ---- Laden ----


class Reply(io.BytesIO):
    def __init__(self, data, url):
        super().__init__(data)
        self.url, self.headers = url, {"Content-Length": str(len(data))}

    def geturl(self):
        return self.url


@pytest.fixture
def web(monkeypatch):
    served = {"data": b"inhalt", "url": "https://dl.razerzone.com/Maus.exe", "asked": 0}

    def urlopen(request, timeout):
        served["asked"] += 1
        served["agent"] = request.get_header("User-agent")
        return Reply(served["data"], served["url"])

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    return served


def leftovers(folder):
    return [p for p in folder.rglob("*") if p.is_file()]


def test_laden_prueft_und_laedt_nur_einmal(web, tmp_path):
    store, said = Depot(tmp_path), []
    path = store.fetch(entry(), lambda done, total: said.append((done, total)))
    assert path.read_bytes() == b"inhalt" and said == [(6, 6)] and store.has(entry())
    assert store.fetch(entry()) == path and web["asked"] == 1
    path.write_bytes(b"kaputt")
    assert store.fetch(entry()).read_bytes() == b"inhalt" and web["asked"] == 2
    store.remove(entry())
    assert not leftovers(tmp_path)


@pytest.mark.parametrize("change", [{"data": b"etwas anderes"}, {"url": "https://example.org/Maus.exe"}, {"url": "http://dl.razerzone.com/Maus.exe"}])
def test_falsche_dateien_bleiben_nicht_liegen(web, tmp_path, change):
    web.update(change)
    with pytest.raises(firmware.FirmwareError):
        Depot(tmp_path).fetch(entry())
    assert not leftovers(tmp_path)


def test_lvfs_leitet_weiter_und_lehnt_vorgetaeuschte_browser_ab(web, tmp_path):
    web["url"] = "https://r2.fwupd.org/lvfs-prod/x.cab"
    assert Depot(tmp_path).fetch(entry(url="https://cdn.fwupd.org/downloads/x.cab")).is_file()
    assert web["agent"].startswith("DesktopManager/")


def test_fremde_adresse_wird_nicht_gefragt(web, tmp_path):
    for url in ("https://example.org/a.exe", "http://dl.razerzone.com/a.exe", "file:///etc/passwd", "https://dl.razerzone.com.example.org/a.exe"):
        with pytest.raises(firmware.FirmwareError, match="gehört nicht"):
            Depot(tmp_path).fetch(entry(url=url))
    assert web["asked"] == 0


def test_abbrechen_und_kein_netz(web, tmp_path, monkeypatch):
    store = Depot(tmp_path)
    store.stop.set()
    with pytest.raises(depot.Stopped):
        store.fetch(entry())
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: (_ for _ in ()).throw(OSError("weg")))
    with pytest.raises(firmware.FirmwareError, match="Internetverbindung"):
        store.fetch(entry())
    assert not leftovers(tmp_path)


def test_dateiname_bleibt_im_ordner(tmp_path):
    assert Depot(tmp_path).path(entry(file="../../etc/passwd")).parent == tmp_path / "razer"


# ---- Inhalt ----


def package(folder, **changes):
    lines = hexfile(CODE)
    values = {"BLVID": "1532", "BLPID": "110E", "BLVER": "2.0", "BCDPID_BL": "024E", "DevType": "2", "ProductName": "Testtastatur", "DevFWVer": "1.05.01", "DevFWLineNum": len(lines)}
    values |= {f"DevFWLine{i}": line for i, line in enumerate(lines)} | changes
    path = folder / "einzeln.exe"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("DeviceUpdater.resources", dotnet(values))
    return path


def test_updater_fuer_ein_einzelnes_geraet(tmp_path):
    path = package(tmp_path)
    assert [(i.pid, i.kind, i.version, i.data) for i in rescue.images(path)] == [(0x024E, "keyboard", "1.05.01", CODE)]
    assert rescue.parts(path) == {"024e": "1.05.01"} and depot.writable(path)
    assert depot.contents(entry(), path) == "Firmware 1.05.01 für Gerät 024e"


def test_anderer_bootloader_wird_gelesen_aber_nie_geschrieben(tmp_path):
    path = package(tmp_path, BLPID="110D", BLVER="1.0")
    assert rescue.parts(path) == {"024e": "1.05.01"} and not depot.writable(path)
    with pytest.raises(rescue.RescueError, match="anderen Bootloader"):
        rescue.images(path)


def test_zwei_fassungen_fuer_ein_modell_werden_nicht_geraten(tmp_path):
    one = {"BLVID": "1532", "BLPID": "110E", "BLVER": "2.0", "BCDPID_BL": "0257", "DevType": "2", "ProductName": "Doppelt"}
    twice = {f"{key}{n}": value for n in (1, 2) for key, value in one.items()}
    path = package(tmp_path, DeviceNum=2, DevFWVer1="1.12.00", DevFWVer2="1.32.00", **twice)
    assert not depot.writable(path) and rescue.parts(path) == {"0257": "1.12.00"}


def test_marken_aus_einem_updater_von_logitech(tmp_path):
    path = tmp_path / "g.exe"
    path.write_bytes(b"MZ" + bytes(20) + b"\x00\x01MPM14_D0" + bytes(8) + b"\x02\x01U127_D1" + bytes(8) + b"xU999_D1")
    assert depot.marks(path) == ["MPM14", "U127"]


# ---- fwupd ----


def test_neu_installieren_und_datei_ueber_fwupd(monkeypatch):
    calls, old = [], []

    def run(self, *args, timeout=60):
        calls.append(args)
        failed = bool(old) and args[0] == "local-install"
        return subprocess.CompletedProcess(args, int(failed), "", "Command not found" if failed else "")

    monkeypatch.setattr(firmware.Fwupd, "_run", run)
    service, device = firmware.Fwupd(), "a" * 40
    service.reinstall(device)
    service.install_file(device, "/tmp/x.cab")
    assert calls[0][:2] == ("reinstall", device)
    assert calls[1][:5] == ("local-install", "/tmp/x.cab", device, "--allow-reinstall", "--allow-older")
    old.append(True)
    service.install_file(device, "/tmp/x.cab")
    assert [c[0] for c in calls[2:]] == ["local-install", "install"]
    for wrong in (lambda: service.reinstall("--force"), lambda: service.install_file("--force", "/tmp/x.cab")):
        with pytest.raises(firmware.FirmwareError):
            wrong()
    assert len(calls) == 4


# ---- Lichtvorlagen ----

CAPS = {"effects": list(razer.EFFECTS), "zones": [{"key": key, "effects": list(razer.EFFECTS)} for key in ("scroll", "logo")]}


def test_eigene_lichtvorlagen_vertragen_unsinn():
    for raw in ({}, {"light": 1}, {"x": {"base": {"effect": 5}}}, {"x": None}, {"x": {"base": {"effect": []}}}):
        assert looks.own(raw, CAPS) == []
    odd = {"base": {"effect": "static", "color": "rot", "speed": "x"}, "zones": {"logo": 7, "rad": {"effect": "static"}}}
    assert looks.own({"x": odd}, CAPS)[0]["light"]["zones"] == {}
    assert not looks.keep({}) and not looks.keep({"effect": 3})


# ---- Schreibtisch ----


def test_gedrehtes_geraet():
    leds = [("a", 0, 0), ("b", 4, 2)]
    assert studio.turned(leds, (4, 2), 0) == leds
    assert [(n, round(x, 6), round(y, 6)) for n, x, y in studio.turned(leds, (4, 2), 180)] == [("a", 4, 2), ("b", 0, 0)]
    assert [(n, round(x, 6), round(y, 6)) for n, x, y in studio.turned(leds, (4, 2), 90)] == [("a", 3, -1), ("b", 1, 3)]


def test_geraete_stehen_mitten_auf_dem_tisch():
    leds = {"maus": [("a", 0, 0), ("b", 2, 2)]}
    x, y = studio.arrange(leds, {}, {"maus": [4, 6]}, studio.DESK)["maus"]
    assert round(x + 2, 3) == round(studio.DESK["width"] * studio.CM / 2, 3) and 0 < y < studio.DESK["depth"] * studio.CM - 6
    assert studio.arrange(leds, {"maus": [3, 4]}, {"maus": [4, 6]}, studio.DESK)["maus"] == (3, 4)


def test_tisch_und_drehung_werden_bereinigt():
    found = studio.clean({"turns": {"a": 370, "b": "x", "c": 0, "d": -15}, "desk": {"width": 9999, "depth": "?", "snap": -3}})
    assert found["turns"] == {"a": 10, "d": 345} and found["desk"] == {"width": 300, "depth": 80, "snap": 0}
    assert studio.clean({"turns": [], "desk": 7})["desk"] == studio.DESK


def test_jedes_razer_modell_hat_passende_vorlagen():
    models = [m for m in razer.catalog().values() if m.zones]
    assert len(models) > 100
    for model in models:
        names = {name for zone in model.zones for name in zone["effects"]}
        effects = [name for name, key in razer.EFFECTS.items() if key in names or (name == "static" and "on" in names)]
        caps = {"effects": effects, "zones": razer.zone_caps(model.zones)}
        allowed = {zone["key"]: zone["effects"] for zone in caps["zones"]}
        for look in looks.ready(caps):
            light = look["light"]
            assert light["effect"] in effects and set(light["zones"]) <= set(allowed), model.name
            assert all(part["effect"] in allowed[key] for key, part in light["zones"].items()), model.name
