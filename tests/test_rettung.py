"""Razer-Geräte im Bootloader, geprüft an einem nachgebauten Bootloader. Firmware von Razer ist hier keine dabei."""

import struct
import zipfile

import pytest

from desktopmanager.core import demo
from desktopmanager.core import rescue as rb
from desktopmanager.core.factory import passive_states
from desktopmanager.core.hid import NoAccess

START = 0x27000
CODE = struct.pack("<2I", 0x20028FD8, START + 0x101) + bytes(i * 7 & 255 for i in range(1000)) + b"ende"


def record(kind, address, content=b""):
    raw = bytes([len(content), address >> 8 & 255, address & 255, kind]) + content
    return ":" + (raw + bytes([-sum(raw) & 255])).hex().upper()


def hexfile(code, start=START):
    lines = [record(4, 0, struct.pack(">H", start >> 16))]
    lines += [record(0, (start + i) & 0xFFFF, code[i:i + 16]) for i in range(0, len(code), 16)]
    return [*lines, record(5, 0, struct.pack(">I", start)), record(1, 0)]


def seven(n):
    out = b""
    while n > 127:
        out, n = out + bytes([n & 127 | 128]), n >> 7
    return out + bytes([n])


def dotnet(values):
    names = data = b""
    places = []
    for name, value in values.items():
        places.append(len(names))
        text = name.encode("utf-16le")
        names += seven(len(text)) + text + struct.pack("<I", len(data))
        data += b"\x08" + struct.pack("<i", value) if isinstance(value, int) else b"\x01" + seven(len(value.encode())) + value.encode()
    head = b"\xce\xca\xef\xbe" + struct.pack("<2I", 1, 5) + b"leser" + struct.pack("<3I", 2, len(values), 0)
    head += b"P" * (-len(head) % 8) + bytes(4 * len(values)) + struct.pack(f"<{len(values)}I", *places)
    return head + struct.pack("<I", len(head) + 4 + len(names)) + names + data


@pytest.fixture
def updater(tmp_path):
    values = {"DeviceNum": 2}
    for n, (pid, kind) in enumerate((("00AB", "4"), ("00AA", "1")), 1):
        lines = hexfile(CODE)
        values |= {f"BLVID{n}": "1532", f"BLPID{n}": "110E", f"BLVER{n}": "2.0", f"BCDPID_BL{n}": pid, f"DevType{n}": kind,
                   f"ProductName{n}": "Testmaus", f"DevFWVer{n}": "3.00.01", f"Dev{n}FWLineNum": len(lines)}
        values |= {f"Dev{n}FWLine{i}": line for i, line in enumerate(lines)}
    path = tmp_path / "updater.exe"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("DeviceUpdater.resources", dotnet(values))
    path.write_bytes(b"MZ vorne steht ein Programm" + path.read_bytes())
    return path


def images(updater):
    return {image.pid: image for image in rb.images(updater)}


def flash(sim, image, folder, pid=None):
    rb.flash(rb.Bootloader(sim, 0), image, pid or image.pid, folder / "rettung/vorher.bin")


@pytest.fixture(autouse=True)
def zuegig(monkeypatch):
    monkeypatch.setattr(rb.Bootloader.__init__, "__defaults__", (0,))
    monkeypatch.setattr(rb, "awake", lambda: demo.nullcontext())


def test_updater_wird_gelesen(updater):
    package = rb.load(updater)
    assert [(i.pid, i.kind, i.version, i.start, i.data) for i in package.images] == [
        (0x00AB, "dongle", "3.00.01", START, CODE), (0x00AA, "mouse", "3.00.01", START, CODE)]
    assert not package.checked and package.name == "updater.exe"
    assert package.image(rb.BLANK_DONGLE).pid == 0x00AB and package.image(0x0099) is None


def test_ganzer_ablauf_sichert_loescht_schreibt_vergleicht_und_startet_neu(updater, tmp_path):
    sim = demo.RazerLoaderSim()
    flash(sim, images(updater)[0x00AA], tmp_path)
    assert sim.flash[START:START + len(CODE)] == CODE and sim.left
    assert (tmp_path / "rettung/vorher.bin").read_bytes() == b"\x5a" * len(CODE)
    assert set(sim.flash[:START]) == {0x5A}, "vor der Firmware liegt fremder Speicher"
    count = -(-len(CODE) // 64)
    assert sim.log == [0x80, *[0x83] * count, 0x01, *[0x02] * count, *[0x83] * count, 0x05]


def test_falsches_modell_wird_nicht_angefasst(updater, tmp_path):
    sim = demo.RazerLoaderSim(0x00AB)
    with pytest.raises(rb.RescueError, match="nichts geschrieben"):
        flash(sim, images(updater)[0x00AA], tmp_path)
    assert sim.log == [0x80]


@pytest.mark.parametrize("command", [0x83, 0x80])
def test_ohne_sicherung_wird_nichts_geloescht(updater, tmp_path, command):
    sim = demo.RazerLoaderSim()
    sim.refuse = command
    with pytest.raises(rb.RescueError, match="abgelehnt"):
        flash(sim, images(updater)[0x00AA], tmp_path)
    assert 0x01 not in sim.log


def test_kein_platz_fuer_die_sicherung(updater, tmp_path):
    (tmp_path / "rettung").write_text("im Weg")
    sim = demo.RazerLoaderSim()
    with pytest.raises(rb.RescueError, match="nichts geschrieben"):
        flash(sim, images(updater)[0x00AA], tmp_path)
    assert 0x01 not in sim.log


def test_falsch_geschriebenes_faellt_auf_und_das_geraet_bleibt_im_bootloader(updater, tmp_path):
    sim = demo.RazerLoaderSim()
    sim.flip = START + 10
    with pytest.raises(rb.RescueError, match="bleibt im Bootloader"):
        flash(sim, images(updater)[0x00AA], tmp_path)
    assert not sim.left


def test_beschaedigte_dateien_werden_abgelehnt(tmp_path):
    lines = hexfile(CODE)
    for bad in (lines[:-1], [*lines[:3], *lines[4:]], [lines[0], lines[1][:-1] + "0", *lines[2:]]):
        with pytest.raises(rb.RescueError):
            rb.intel_hex(bad)
    other = tmp_path / "x.exe"
    other.write_bytes(b"MZ")
    with pytest.raises(rb.RescueError, match="kein Updater"):
        rb.load(other)
    with zipfile.ZipFile(other, "w") as archive:
        archive.writestr("DeviceUpdater.resources", b"\xce\xca\xef\xbe" + bytes(20))
    with pytest.raises(rb.RescueError):
        rb.load(other)
    with pytest.raises(rb.RescueError):
        rb.load(tmp_path / "fehlt.exe")


# ---- Der ganze Weg mit An- und Abmelden ----

def write(usb, updater, tmp_path, **more):
    steps = []
    key = next(n.key for n in usb.nodes())
    result = rb.rescue(key, rb.load(updater), usb.nodes, tmp_path / "rettung", lambda step, percent: steps.append(step), **more)
    return result, list(dict.fromkeys(steps))


@pytest.mark.parametrize("model, pid", [(0x00AA, 0x00AA), (0x00AB, 0x00AB), (0x00FD, 0x00AB)])
def test_rettet_maus_empfaenger_und_empfaenger_ohne_modell(updater, tmp_path, model, pid):
    usb = demo.RazerUsb(pid, model=model)
    (image, back), steps = write(usb, updater, tmp_path)
    assert image.pid == pid and back and usb.nodes()[0].pid == pid
    assert steps == ["Sichern", "Löschen", "Schreiben", "Vergleichen", "Neustart"]
    assert len(list((tmp_path / "rettung").glob(f"{pid:04x}-*.bin"))) == 1


def test_laufender_empfaenger_wechselt_erst_in_den_bootloader(updater, tmp_path):
    usb = demo.RazerUsb(0x00AB, caught=False)
    (image, back), steps = write(usb, updater, tmp_path)
    assert usb.entered and image.kind == "dongle" and back and steps[0] == "Umschalten"
    assert usb.loader.flash[START:START + len(CODE)] == CODE


def test_kommt_das_geraet_nicht_zurueck_wird_das_gesagt(updater, tmp_path):
    usb = demo.RazerUsb(0x00AB, returns=False)
    (_, back), _ = write(usb, updater, tmp_path, back=0.1)
    assert not back


def test_fremdes_geraet_bekommt_nichts(updater, tmp_path):
    usb = demo.RazerUsb(0x00AB, model=0x0099)
    with pytest.raises(rb.RescueError, match="0099.*nichts geschrieben"):
        write(usb, updater, tmp_path)
    assert set(usb.loader.log) == {0x80}
    with pytest.raises(rb.RescueError, match="nicht mehr da"):
        rb.rescue("weg", rb.load(updater), usb.nodes, tmp_path, lambda *_: None)


def test_ohne_zugriff(updater, tmp_path, monkeypatch):
    monkeypatch.setattr(rb, "wait_for", lambda find, seconds: find())
    usb = demo.RazerUsb(0x00AA)

    def closed(self):
        raise NoAccess(13, "Kein Zugriff")
    monkeypatch.setattr(demo.SimNode, "open", closed)
    with pytest.raises(rb.RescueError, match="Gerätezugriff"):
        write(usb, updater, tmp_path)


def test_im_bootloader_zeigt_die_app_ein_klar_benanntes_geraet():
    state, = passive_states(demo.RazerUsb(0x00AA).nodes(), set())
    assert state["name"] == "Razer-Gerät im Bootloader" and "retten" in state["error"] and not state["configurable"]
