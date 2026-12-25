"""Das Rettungswerkzeug für Razer-Mäuse, geprüft an einem nachgebauten Bootloader. Firmware von Razer ist hier keine dabei."""

import importlib.util
import struct
import zipfile
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("razer_bootloader", Path(__file__).resolve().parent.parent / "tools/razer_bootloader.py")
rb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rb)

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


class Sim:
    """Bootloader mit eigenem Speicher. Geschriebenes kann wie bei echtem Flash nur Bits löschen."""

    def __init__(self, pid=0x00AA):
        self.pid, self.flash, self.log, self.left = pid, bytearray(b"\x5a" * 0x80000), [], False
        self.busy, self.answer, self.flip, self.refuse = 0, None, None, None

    def set(self, report):
        assert len(report) == 91 and report[0] == 0 and report[7] == 0x10 and report[89] == rb.checksum(report)
        command, args = report[8], bytes(report[9:89])
        self.log.append(command)
        answer = bytearray(report)
        answer[1] = 2
        if command == self.refuse:
            answer[1] = 3
        elif command == 0x80:
            answer[16:18] = self.pid.to_bytes(2, "big")
        elif command == 0x01:
            start, end = struct.unpack(">2I", args[:8])
            end = (end + 4095) // 4096 * 4096
            self.flash[start:end] = b"\xff" * (end - start)
            self.busy = 40
        elif command == 0x02:
            size, at = struct.unpack(">BI", args[:5])
            for i, byte in enumerate(args[5:5 + size]):
                self.flash[at + i] &= byte
            if self.flip is not None:
                self.flash[self.flip] ^= 1
                self.flip = None
        elif command == 0x83:
            size, at = struct.unpack(">BI", args[:5])
            answer[14:14 + size] = self.flash[at:at + size]
        elif command == 0x05:
            self.left = True
            raise OSError(19, "No such device")
        self.answer = answer

    def get(self):
        if self.busy:
            self.busy -= 1
            return bytes([0, 1, *self.answer[2:]])
        return bytes(self.answer)


def mouse(updater):
    return next(i for i in rb.images(updater) if i.pid == 0x00AA)


def test_updater_wird_gelesen(updater):
    assert [(i.pid, i.kind, i.version, i.start, i.data) for i in rb.images(updater)] == [
        (0x00AB, "4", "3.00.01", START, CODE), (0x00AA, "1", "3.00.01", START, CODE)]


def test_ganzer_ablauf_sichert_loescht_schreibt_vergleicht_und_startet_neu(updater, tmp_path):
    sim, image, backup = Sim(), mouse(updater), tmp_path / "vorher.bin"
    rb.flash(rb.Bootloader(sim, 0), image, backup, say=lambda *_: None)
    assert sim.flash[START:START + len(CODE)] == CODE and sim.left
    assert backup.read_bytes() == b"\x5a" * len(CODE)
    assert set(sim.flash[:START]) == {0x5A}, "vor der Firmware liegt fremder Speicher"
    assert sim.log.count(0x01) == 1, "während des Löschens darf der Befehl nicht noch einmal hinausgehen"
    count = -(-len(CODE) // 64)
    assert sim.log == [0x80, *[0x83] * count, 0x01, *[0x02] * count, *[0x83] * count, 0x05]


def test_empfaenger_und_fremde_modelle_werden_nicht_angefasst(updater):
    for pid in (0x00AB, 0x00FD, 0x0099):
        with pytest.raises(rb.Problem, match="nichts geschrieben"):
            rb.choose(rb.images(updater), pid)
    sim = Sim(0x00AB)
    with pytest.raises(rb.Problem):
        rb.flash(rb.Bootloader(sim, 0), mouse(updater), None, say=lambda *_: None)
    assert sim.log == [0x80]


def test_laesst_sich_der_speicher_nicht_lesen_wird_nichts_geloescht(updater, tmp_path):
    sim = Sim()
    sim.refuse = 0x83
    with pytest.raises(rb.Problem, match="abgelehnt"):
        rb.flash(rb.Bootloader(sim, 0), mouse(updater), tmp_path / "x.bin", say=lambda *_: None)
    assert 0x01 not in sim.log


def test_falsch_geschriebenes_faellt_auf_und_die_maus_bleibt_im_bootloader(updater):
    sim = Sim()
    sim.flip = START + 10
    with pytest.raises(rb.Problem, match="bleibt im Bootloader"):
        rb.flash(rb.Bootloader(sim, 0), mouse(updater), None, say=lambda *_: None)
    assert not sim.left


def test_beschaedigte_dateien_werden_abgelehnt(tmp_path):
    lines = hexfile(CODE)
    for bad in (lines[:-1], [*lines[:3], *lines[4:]], [lines[0], lines[1][:-1] + "0", *lines[2:]]):
        with pytest.raises(rb.Problem):
            rb.intel_hex(bad)
    other = tmp_path / "x.exe"
    other.write_bytes(b"MZ")
    assert rb.main(["pruefen", str(other)]) == 1


def test_ohne_ja_wird_nicht_geschrieben(updater, monkeypatch, capsys):
    sim = Sim()
    sim.close = lambda: None
    monkeypatch.setattr(rb, "connect", lambda: rb.Bootloader(sim, 0))
    assert rb.main(["erkennen", str(updater)]) == 0
    assert rb.main(["flashen", str(updater)]) == 1
    assert set(sim.log) == {0x80}


def test_findet_nur_den_bootloader(tmp_path):
    for name, ids in (("hidraw0", "0003:00001532:0000110E"), ("hidraw1", "0003:00001532:000000AA")):
        (tmp_path / name / "device").mkdir(parents=True)
        (tmp_path / name / "device/uevent").write_text(f"DRIVER=hid-generic\nHID_ID={ids}\n")
    assert rb.nodes(tmp_path) == ["/dev/hidraw0"]
