"""Firmware der RK-M75 schreiben, geprüft an einem nachgebauten Bootloader. Firmware von RK ist hier keine dabei."""

import contextlib
import ctypes
import errno
import hashlib
import struct
from dataclasses import replace
from pathlib import Path

import pytest

from desktopmanager.core import demo, depot, usbraw, wake
from desktopmanager.core import sinowealth as sw
from desktopmanager.core.factory import passive_states
from desktopmanager.core.hid import HidError
from desktopmanager.core.rescue import Package, RescueError

REACHABLE = sw.reachable
ENTRY = depot.Entry("royalkludge", "RK-M75 (258A:01AC)", "keyboard", "V5008", "u.exe", "", "", "0" * 64, 1, "rk", ("01ac",))
OLD, NEW = demo.kludge_program(0x5000), demo.kludge_program(0x5008)


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(sw, "reachable", lambda: True)
    monkeypatch.setattr(sw, "awake", contextlib.nullcontext)


def package(data=NEW):
    return Package("x.exe", (sw.program(data),), True)


def write(usb, folder, *, data=NEW, back=0.1, steps=None):
    key = next(n.key for n in usb.nodes() if n.has(feature=5))
    return sw.write(key, package(data), usb.nodes, folder, lambda step, percent: steps is not None and steps.append(step), back=back, sleep=lambda _: None)


def encrypted(data, key=b"\x5a\xdd\x1d\x75"):
    out = bytearray()
    for a, b in struct.iter_unpack(">2I", data):
        total = 0
        for _ in range(32):
            total = (total - 0x61C89647) & 0xFFFFFFFF
            a = (a + (((b >> 5) + key[1]) ^ ((b << 4) + key[0]) ^ (total + b))) & 0xFFFFFFFF
            b = (b + (((a >> 5) + key[3]) ^ ((a << 4) + key[2]) ^ (total + a))) & 0xFFFFFFFF
        out += struct.pack(">2I", a, b)
    return bytes(out) + key


def updater(path, data=NEW, pid=0x01AC):
    path.write_bytes(b"MZ" + bytes(99) + sw.MARK + struct.pack(">3H", 0x258A, pid, len(data)) + encrypted(data) + b"Rest")
    return path


def test_alles_geht_gut(tmp_path):
    usb, steps = demo.KludgeUsb(OLD), []
    image, returned = write(usb, tmp_path, steps=steps)
    assert returned and image.version == "V5008" and not usb.caught
    assert usb.loader.entry == NEW[:3] and usb.loader.flash[3:] == NEW[3:]
    assert list(dict.fromkeys(steps)) == ["Umschalten", "Sichern", "Sicherung prüfen", "Löschen", "Schreiben", "Vergleichen", "Neustart"]
    backup, = tmp_path.glob("01ac-V5000-*.bin")
    assert backup.read_bytes() == OLD and not sw.begun(tmp_path)
    # Die Sicherung lässt sich ohne Umweg zurückschreiben
    old = sw.load(backup)
    assert old.checked and old.images[0].version == "V5000"
    write(usb, tmp_path, data=old.images[0].data)
    assert usb.loader.flash[3:] == OLD[3:]
    backup.write_bytes(NEW)
    with pytest.raises(RescueError, match="beschädigt"):
        sw.load(backup)


def test_freigabe_nur_nach_dem_vergleich(tmp_path):
    """Nach dem Löschen darf „freigeben“ erst wieder hinausgehen, wenn alles stimmt."""
    usb = demo.KludgeUsb(OLD)
    usb.loader.flip = [5000]  # wird im ersten Durchgang bemerkt, der zweite gelingt
    write(usb, tmp_path)
    log = usb.loader.log
    assert log.count(sw.ERASE) == 2 and log.count(sw.ENABLE) == 2
    assert log[0] == sw.ENABLE and log[-2:] == [sw.ENABLE, sw.REBOOT] and log.index(sw.ERASE) > log.index(sw.READ)


@pytest.mark.parametrize("code", [sw.ERASE, sw.WRITE, sw.WRITE_PAGE])
def test_abbruch_und_zweiter_versuch(tmp_path, code):
    usb = demo.KludgeUsb(OLD)
    usb.loader.fail = {code: 3}
    with pytest.raises(RescueError, match="wartet im Bootloader"):
        write(usb, tmp_path)
    assert usb.caught and usb.loader.log.count(sw.ENABLE) == 1 and sw.REBOOT not in usb.loader.log
    usb.restart()  # Strom weg, wieder da
    if code == sw.ERASE:  # nie gelöscht, die alte läuft weiter
        assert not usb.caught
    else:
        assert usb.caught and sw.begun(tmp_path) == 0x01AC
        backups = list(tmp_path.glob("*.bin"))
        assert write(usb, tmp_path)[1] and list(tmp_path.glob("*.bin")) == backups  # die Sicherung der alten Fassung bleibt
        assert usb.loader.flash[3:] == NEW[3:] and not sw.begun(tmp_path)


def test_ohne_sicherung_wird_nichts_geloescht(tmp_path):
    for break_it in (lambda u: u.loader.fail.update({sw.READ_PAGE: 3}), lambda u: u.loader.flash.__setitem__(slice(0, 40), bytes(40)),
                     lambda u: setattr(u.loader, "flash", bytearray(OLD.replace(b"\xac\x01", b"\xe6\x02", 1)))):
        usb = demo.KludgeUsb(OLD)
        break_it(usb)
        with pytest.raises(RescueError, match="nichts gelöscht"):
            write(usb, tmp_path)
        assert sw.ERASE not in usb.loader.log and not usb.caught and not sw.begun(tmp_path)
    file = tmp_path / "belegt"
    file.write_text("")
    usb = demo.KludgeUsb(OLD)
    with pytest.raises(RescueError, match="nicht speichern"):
        write(usb, file)
    assert sw.ERASE not in usb.loader.log and not usb.caught


def test_zweimal_gleich_ausgelesen_oder_gar_nicht(tmp_path):
    usb = demo.KludgeUsb(OLD)
    usb.loader.fail = {sw.READ_PAGE: 2}  # zwei Abrisse, der dritte Anlauf gelingt
    assert write(usb, tmp_path)[1] and usb.loader.log.count(sw.ERASE) == 1
    usb = demo.KludgeUsb(OLD)
    init, reads = usb.loader.set_feature, []

    def shaky(report):
        if report[1] == sw.READ:
            reads.append(1)
            usb.loader.flash[7000] ^= len(reads) - 1
        init(report)

    usb.loader.set_feature = shaky
    with pytest.raises(RescueError, match="nicht dasselbe.*nichts gelöscht"):
        write(usb, tmp_path / "neu")
    assert sw.ERASE not in usb.loader.log and not usb.caught and not list((tmp_path / "neu").glob("*.bin"))


def test_selbst_umgeschaltet_startet_ohne_auslesen(tmp_path):
    """An der echten M75 riss jedes Lesen ab und danach kam auch der Neustart nicht mehr an."""
    usb = demo.KludgeUsb(OLD)
    usb.loader.fail = {sw.READ_PAGE: 99}
    lost, plain = [errno.ETIMEDOUT] * 3, usb.loader.set_feature

    def busy(report):
        if report[1] == sw.REBOOT and lost:
            raise HidError(lost.pop(), "Wartezeit")
        plain(report)

    usb.loader.set_feature = busy
    with pytest.raises(RescueError, match="nichts gelöscht"):
        write(usb, tmp_path)
    assert usb.caught
    usb.loader.log.clear()
    lost[:] = [errno.EPROTO]
    assert restart(usb, tmp_path) == (None, True) and not usb.caught
    assert usb.loader.log == [sw.ENABLE, sw.REBOOT]


def test_sicherung_mit_anderer_version(tmp_path):
    for name in ("01ac-V5000-20261227-154006-a.bin", "01ac-V5000-20261227-153950-b.bin", "01ac-V5008-20261227-154038-c.bin", "00aa-1.bin"):
        (tmp_path / name).touch()
    version, path = sw.spare(tmp_path, 0x01AC, "V5008")
    assert version == "V5000" and path.name.endswith("-a.bin")
    assert sw.spare(tmp_path, 0x01AC, "V5000")[0] == "V5008" and not sw.spare(tmp_path, 0x01AC, "") and not sw.spare(tmp_path, 0x02E6, "V5000")


def test_neustart_obwohl_das_lesen_abreisst(tmp_path):
    """So war es an der echten M75: Lesen abgerissen, danach lief sie wieder."""
    usb = demo.KludgeUsb(OLD)
    usb.device.switch()
    usb.loader.fail = {sw.READ_PAGE: 3}
    with pytest.raises(RescueError, match="läuft wieder.*Sicherung gibt es deshalb nicht"):
        restart(usb, tmp_path)
    assert not usb.caught and sw.ERASE not in usb.loader.log and not list(tmp_path.glob("*.bin"))
    assert "Lesen ab 0000: Fehler 32" in (tmp_path / "rk-protokoll.txt").read_text()


def test_fremder_bootloader_bleibt_unberuehrt(tmp_path):
    usb = demo.KludgeUsb(OLD)
    usb.caught = True
    with pytest.raises(RescueError, match="weiß nicht"):
        write(usb, tmp_path)
    assert not usb.loader.log
    sw.note(tmp_path).write_text("01ac")
    usb.caught = False
    sw.settle(tmp_path, usb.nodes())
    assert not sw.begun(tmp_path)
    # Steckt schon ein anderes Gerät im Bootloader, wäre nicht klar, welches gemeint ist
    other = demo.KludgeUsb(OLD, path="/dev/demo77")
    other.caught = True
    key = next(n.key for n in usb.nodes() if n.has(feature=5))
    with pytest.raises(RescueError, match="anderes Gerät"):
        sw.write(key, package(), lambda: usb.nodes() + other.nodes(), tmp_path, lambda *_: None)
    assert not usb.caught and not other.loader.log


def restart(usb, folder):
    return sw.restart(next(n.key for n in usb.nodes()), usb.nodes, folder, lambda *_: None, back=0.1, sleep=lambda _: None)


def test_nur_umgeschaltet_und_haengt(tmp_path):
    """So hing die erste echte M75: umgeschaltet, aber nie gelöscht."""
    usb = demo.KludgeUsb(OLD)
    usb.device.switch()
    usb.restart()
    assert usb.caught  # Umstecken hilft nicht
    image, returned = restart(usb, tmp_path)
    assert returned and image.version == "V5000" and not usb.caught
    assert usb.loader.log == [sw.ENABLE, sw.READ, sw.REBOOT] and usb.loader.flash == OLD
    assert next(tmp_path.glob("01ac-V5000-*.bin")).read_bytes() == OLD


def test_neustart_nur_mit_heiler_firmware(tmp_path):
    usb = demo.KludgeUsb(OLD)
    usb.device.switch()
    usb.loader.flash[:0x9000] = b"\xff" * 0x9000
    with pytest.raises(RescueError, match="unklar-"):
        restart(usb, tmp_path)
    assert usb.caught and sw.REBOOT not in usb.loader.log and len(list(tmp_path.glob("unklar-*.bin"))) == 1
    usb.loader.fail = {sw.ENABLE: 1}
    with pytest.raises(RescueError, match="abgerissen"):
        restart(usb, tmp_path)
    sw.note(tmp_path).write_text("01ac")  # mitten im Schreiben abgebrochen: dann nur „Retten“
    with pytest.raises(RescueError, match="passt gerade nicht"):
        restart(usb, tmp_path)


@pytest.fixture
def usbfs(tmp_path, monkeypatch):
    """Ein nachgebautes sysfs samt usbfs mit den Angaben der echten Tastatur im Bootloader, dahinter ``KludgeLoaderSim``"""
    usb = demo.KludgeUsb(OLD)
    usb.device.switch()
    folder = tmp_path / "sys/7-1.1"
    (folder / "7-1.1:1.0").mkdir(parents=True)
    for name, text in (("idVendor", "0603"), ("idProduct", "1020"), ("busnum", "7"), ("devnum", "13"), ("product", "Gaming KB")):
        (folder / name).write_text(text + "\n")
    seen = []

    def ioctl(fd, number, data, mutate):
        if number == usbraw.CLAIM:
            assert data == bytes(4)
            return 0
        assert number == usbraw.CONTROL
        kind, request, value, index, length, _, address = struct.unpack("BBHHHIP", data)
        seen.append((kind, request, value, index, length))
        memory = (ctypes.c_ubyte * length).from_address(address)
        try:
            if kind == 0x21:
                assert memory[0] == value & 0xFF
                usb.loader.set_feature(bytes(memory))
                return length
            answer = usb.loader.get_feature(value & 0xFF, length)
        except HidError as error:
            raise OSError(error.errno, error.strerror) from error
        memory[:] = answer
        return length

    monkeypatch.setattr(usbraw.fcntl, "ioctl", ioctl)
    device = tmp_path / "013"
    device.write_bytes(b"")
    return usb, folder, device, seen


def test_ohne_hidraw_direkt_ueber_usb(usbfs, tmp_path):
    usb, folder, device, seen = usbfs
    node, = usbraw.nodes(folder.parent)
    assert node.path == "/dev/bus/usb/007/013" and sw.stuck(node) and node.name == "Gaming KB" and not node.allowed
    node = replace(node, path=str(device))
    assert node.allowed

    def nodes():
        return [node] if usb.caught else usb.nodes()

    image, returned = sw.restart(node.key, nodes, tmp_path / "s", lambda *_: None, back=0.1, sleep=lambda _: None)
    assert returned and image.version == "V5000" and usb.loader.log == [sw.ENABLE, sw.READ, sw.REBOOT]
    assert seen[0] == (0x21, 9, 0x0305, 0, 6) and seen[2] == (0xA1, 1, 0x0306, 0, 2050) and len(seen) == 33
    write_key = next(n.key for n in usb.nodes() if n.has(feature=5))  # und jetzt ein ganzes Update auf demselben Weg
    sw.write(write_key, package(), nodes, tmp_path / "s", lambda *_: None, back=0.1, sleep=lambda _: None)
    assert usb.loader.flash[3:] == NEW[3:] and not usb.caught
    (folder / "7-1.1:1.0/driver").mkdir()  # kümmert sich doch ein Treiber darum, gibt es einen hidraw-Knoten
    assert not usbraw.nodes(folder.parent)


def test_kernel_meldet_den_bootloader():
    news = b"add@/devices/x\0ACTION=add\0SUBSYSTEM=usb\0DEVTYPE=usb_device\0PRODUCT=603/1020/100\0"
    assert wake._meaning(news) == [("hidraw", wake.UDEV_WAIT)] and wake._meaning(news.replace(b"603/1020", b"46d/c33e")) == []


def test_ohne_zugriff_schaltet_nichts_um(tmp_path, monkeypatch):
    usb = demo.KludgeUsb(OLD)
    monkeypatch.setattr(sw, "reachable", lambda: False)
    with pytest.raises(RescueError, match="fehlt der Zugriff"):
        write(usb, tmp_path)
    assert not usb.caught and not usb.loader.log


def test_zugriff_steht_in_der_regel(tmp_path, monkeypatch):
    monkeypatch.setattr(sw.os, "geteuid", lambda: 1000)
    assert not REACHABLE((tmp_path, tmp_path / "fehlt"))
    (tmp_path / "70.rules").write_text((Path(demo.__file__).parents[1] / "data/70-desktopmanager.rules").read_text())
    assert REACHABLE((tmp_path,))


def test_updater_lesen(tmp_path, monkeypatch):
    path = updater(tmp_path / "u.exe")
    with pytest.raises(RescueError, match="niemand geprüft"):
        sw.load(path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    with monkeypatch.context() as patch:  # RKs V5008 hat eine echte M75 gestört
        patch.setattr(sw, "UNFIT", {digest})
        with pytest.raises(RescueError, match="passt nicht"):
            sw.load(path)
    assert not depot.offers("royalkludge", "01ac", "V5000")
    monkeypatch.setattr(depot, "catalog", lambda: (replace(ENTRY, sha256=digest),))
    image, = sw.load(path).images
    assert image.data == NEW and image.version == "V5008" and depot.writable(path)
    assert depot.contents(ENTRY, path) == "Firmware V5008 für 258A:01AC"
    with pytest.raises(RescueError, match="258A:02E6"):  # die deutsche Fassung
        sw.load(updater(tmp_path / "de.exe", pid=0x02E6))
    (tmp_path / "de.upf").write_bytes(sw.TALL + b"\2" + bytes(7) + b"\x25\x8a\x02\xe6" + bytes(200))
    with pytest.raises(RescueError, match="258A:02E6"):
        sw.load(tmp_path / "de.upf")
    for broken in (NEW[:-1], NEW[:-1] + b"\1", b"\0" + NEW[1:], NEW.replace(b"\x8a\x25", b"\0\0", 1)):
        with pytest.raises(RescueError):
            sw.program(broken)


def test_sammlung_vergleicht_versionen(monkeypatch):
    monkeypatch.setattr(depot, "catalog", lambda: (ENTRY,))
    entry, = depot.offers("royalkludge", "01ac", "V5000")
    assert [depot.compare(entry, v, "01ac") for v in ("V5000", "V5008", "V5010", "")] == ["newer", "same", "older", ""]
    assert depot.advice("royalkludge", "01ac", "V5000")["state"] == "offer"


def test_anzeige_im_bootloader():
    usb = demo.KludgeUsb(OLD)
    usb.caught = True
    row, = passive_states(usb.nodes(), set())
    assert row["id"] == "0603-1020" and "normal starten" in row["error"]

