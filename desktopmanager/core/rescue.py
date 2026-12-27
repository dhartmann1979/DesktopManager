"""Razer-Mäuse und ihre Empfänger retten, die im Bootloader hängen (USB 1532:110e, Bootloader 2.0).

Die Firmware kommt aus dem Updater, den Razer selbst anbietet. Die App enthält keine Firmware und startet den Updater nicht,
sie liest ihn nur. Der Ablauf ist derselbe wie dort und steht in docs/PROTOKOLLE.md.
"""

from __future__ import annotations

import hashlib
import struct
import subprocess
import time
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from . import depot, razer
from .firmware import FirmwareError
from .hid import VID_RAZER, HidError, HidNode, NoAccess

BOOTLOADER = 0x110E
LENGTH, ARGS, PACKET = 91, 9, 64  # Nummer des Berichts und 90 Bytes, darin ab Stelle 9 die Werte
CLASS, IDENTIFY, ERASE, PROGRAM, READ, LEAVE = 0x10, 0x80, 0x01, 0x02, 0x83, 0x05
DONE, WAITING = 2, (0, 1)
KINDS = {"1": "mouse", "2": "keyboard", "4": "dongle", "8": "mousemat"}  # DevType im Updater
BLANK_DONGLE = 0x00FD  # so meldet sich ein Empfänger, der sein Modell nicht mehr kennt
LARGEST = 64 << 20
# SHA-256 der Dateien, die mit Unterschrift von Razer geprüft und an echten Geräten benutzt wurden
CHECKED = {"9b5195b8732cbbfb99c0c0000eeecc7e4d0fbe84343e90e0075a0f4568ded384"}


class RescueError(FirmwareError):
    """Ein Fehler, den der Mensch vor dem Bildschirm verstehen soll"""


@dataclass(frozen=True)
class Image:
    name: str
    version: str
    pid: int
    kind: str  # mouse, keyboard, dongle, mousemat
    start: int
    data: bytes

    @property
    def end(self) -> int:
        return self.start + len(self.data)


@dataclass(frozen=True)
class Package:
    """Ein Updater von Razer"""

    name: str
    images: tuple[Image, ...]
    checked: bool

    def image(self, pid: int) -> Image | None:
        """Die Firmware für das Modell, das ein Bootloader nennt"""
        if pid == BLANK_DONGLE:
            dongles = [image for image in self.images if image.kind == "dongle"]
            return dongles[0] if len(dongles) == 1 else None
        return next((image for image in self.images if image.pid == pid), None)


def load(path: Path) -> Package:
    found = images(path)
    with open(path, "rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest() if hasattr(hashlib, "file_digest") else hashlib.sha256(file.read()).hexdigest()
    return Package(path.name, tuple(found), digest in CHECKED or any(entry.sha256 == digest for entry in depot.catalog()))


# Der Updater

def resources(raw: bytes) -> dict:
    """Texte und Zahlen aus einer .resources-Datei von .NET"""
    def number(at):
        value = shift = 0
        while True:
            byte = raw[at]
            at += 1
            value |= (byte & 127) << shift
            shift += 7
            if byte < 128:
                return value, at

    if raw[:4] != b"\xce\xca\xef\xbe":
        raise RescueError("Die Firmware im Updater hat ein unbekanntes Format")
    at = struct.unpack_from("<I", raw, 8)[0] + 12
    _, count, types = struct.unpack_from("<3I", raw, at)
    at += 12
    for _ in range(types):
        size, at = number(at)
        at += size
    at = (at + 7) // 8 * 8 + 4 * count
    places = struct.unpack_from(f"<{count}I", raw, at)
    at += 4 * count
    values = struct.unpack_from("<I", raw, at)[0]
    at += 4
    found = {}
    for place in places:
        size, pos = number(at + place)
        name = raw[pos:pos + size].decode("utf-16le")
        kind, pos = number(values + struct.unpack_from("<I", raw, pos + size)[0])
        if kind == 1:
            size, pos = number(pos)
            found[name] = raw[pos:pos + size].decode()
        elif kind == 8:
            found[name] = struct.unpack_from("<i", raw, pos)[0]
    return found


def intel_hex(lines) -> tuple[int, bytes]:
    """Startadresse und Inhalt, jede Prüfsumme muss stimmen und es darf keine Lücke geben"""
    base, start, data, ended = 0, None, bytearray(), False
    for line in lines:
        line = line.strip("\0\r\n ")
        record = bytes.fromhex(line[1:]) if line[:1] == ":" else b""
        if len(record) < 5 or len(record) != record[0] + 5 or sum(record) & 255 or ended:
            raise RescueError("Die Firmware im Updater ist beschädigt")
        address, kind, content = record[1] << 8 | record[2], record[3], record[4:-1]
        if kind == 4:
            base = int.from_bytes(content, "big") << 16
        elif kind == 0:
            if start is None:
                start = base + address
            if start + len(data) != base + address:
                raise RescueError("Die Firmware im Updater hat Lücken, damit kann die App nicht umgehen")
            data += content
        elif kind == 1:
            ended = True
    if not ended or not data:
        raise RescueError("Die Firmware im Updater ist unvollständig")
    return start, bytes(data)


def images(path: Path) -> list[Image]:
    return _read(path, _images)


def parts(path: Path) -> dict[str, str]:
    """Für welche Modelle eine Datei Firmware enthält und welche Version, auch wenn die App sie nicht schreiben kann"""
    return _read(path, lambda found: {found[f"BCDPID_BL{n}"].lower(): found[f"DevFWVer{n}"] for n in reversed(_numbers(found))})


def _read(path: Path, use):
    try:
        with zipfile.ZipFile(path) as archive:
            if archive.getinfo("DeviceUpdater.resources").file_size > LARGEST:
                raise RescueError("Das ist kein Updater von Razer, den die App kennt")
            found = resources(archive.read("DeviceUpdater.resources"))
        return use(found)
    except (zipfile.BadZipFile, KeyError, ValueError, IndexError, struct.error, OSError) as error:
        raise RescueError("Das ist kein Updater von Razer, den die App kennt") from error


def _numbers(found: dict) -> list[str]:
    """Updater für mehrere Geräte zählen sie durch, die für ein einzelnes lassen die Nummer weg"""
    return [str(n) for n in range(1, int(found["DeviceNum"]) + 1)] if "DeviceNum" in found else [""]


def _images(found: dict) -> list[Image]:
    result, problem = [], "Dieser Updater ist für einen anderen Bootloader"
    models = [int(found[f"BCDPID_BL{n}"], 16) for n in _numbers(found)]
    for n, pid in zip(_numbers(found), models, strict=True):
        kind = KINDS.get(found[f"DevType{n}"], "")
        if (int(found[f"BLVID{n}"], 16), int(found[f"BLPID{n}"], 16), float(found[f"BLVER{n}"])) != (VID_RAZER, BOOTLOADER, 2.0) or not kind:
            continue
        if models.count(pid) > 1:  # zwei Bauarten desselben Modells, der Bootloader verrät nicht, welche es ist
            problem = "Die Datei enthält mehrere Fassungen für dasselbe Modell, die App kann sie nicht auseinanderhalten"
            continue
        lines = f"Dev{n}FWLine"
        try:
            start, data = intel_hex(found[f"{lines}{i}"] for i in range(found[f"{lines}Num"]))
        except RescueError as error:
            problem = str(error)
            continue
        stack, reset = struct.unpack_from("<2I", data)
        if not (0x20000000 < stack <= 0x20040000 and reset & 1 and start <= reset < start + len(data)):
            problem = "Der Anfang der Firmware sieht nicht nach einem Programm aus"
            continue
        result.append(Image(found[f"ProductName{n}"], found[f"DevFWVer{n}"], pid, kind, start, data))
    if not result:
        raise RescueError(problem)
    return result


# Der Bootloader

def checksum(report) -> int:
    value = 0
    for byte in report[3:89]:
        value ^= byte
    return value


class Bootloader:
    """``port`` ist ein geöffneter hidraw-Knoten."""

    def __init__(self, port, pause: float = 0.002):
        self.port, self.pause = port, pause

    def ask(self, command: int, size: int, args: bytes = b"", wait: float = 1.0, tries: int = 3) -> bytes:
        """Schickt einen Befehl und wartet auf „erledigt“. Solange das Gerät arbeitet, geht nichts doppelt hinaus."""
        report = bytearray(LENGTH)
        report[6:9] = size, CLASS, command
        report[ARGS:ARGS + len(args)] = args
        report[89] = checksum(report)
        problem = "keine Antwort"
        for _ in range(tries):
            try:
                self.port.set_feature(bytes(report))
            except OSError as error:
                problem = error.strerror or str(error)
                time.sleep(self.pause * 5)
                continue
            until = time.monotonic() + wait
            while time.monotonic() < until:
                time.sleep(self.pause)
                try:
                    answer = self.port.get_feature(0, LENGTH)
                except OSError as error:
                    problem = error.strerror or str(error)
                    continue
                if len(answer) < LENGTH or (answer[7], answer[8]) != (CLASS, command) or answer[1] in WAITING:
                    continue
                if answer[1] == DONE:
                    return answer[ARGS:]
                problem = f"abgelehnt, Status {answer[1]}"
                break
        raise RescueError(f"Der Bootloader hat nicht geantwortet (Befehl {command:02x}: {problem}). Der Vorgang lässt sich wiederholen")

    def identify(self) -> int:
        return int.from_bytes(self.ask(IDENTIFY, 9)[7:9], "big")

    def erase(self, start: int, end: int) -> None:
        self.ask(ERASE, 8, struct.pack(">2I", start, end), wait=30, tries=1)

    def program(self, address: int, data: bytes) -> None:
        self.ask(PROGRAM, 8, struct.pack(">BI", len(data), address) + data, tries=10)

    def read(self, address: int, size: int) -> bytes:
        return self.ask(READ, 5, struct.pack(">BI", size, address), tries=10)[5:5 + size]

    def leave(self) -> None:
        try:
            self.ask(LEAVE, 0, wait=0.2, tries=1)
        except RescueError:
            pass  # Das Gerät startet sofort neu und antwortet dann nicht mehr


def packets(image: Image):
    for at in range(0, len(image.data), PACKET):
        yield image.start + at, image.data[at:at + PACKET]


def flash(loader: Bootloader, image: Image, pid: int, backup: Path, say: Callable[[str, int], None] = lambda step, percent: None) -> None:
    """Sichern, löschen, schreiben, vergleichen und erst dann neu starten. ``pid``: Modell, das der Bootloader nennen muss"""
    def each(step: str):
        for address, part in packets(image):
            say(step, (address - image.start) * 100 // len(image.data))
            yield address, part

    if loader.identify() != pid:
        raise RescueError("Das Gerät passt nicht zur Firmware. Es wurde nichts geschrieben")
    old = b"".join(loader.read(address, len(part)) for address, part in each("Sichern"))
    try:
        backup.parent.mkdir(parents=True, exist_ok=True)
        backup.write_bytes(old)
    except OSError as error:
        raise RescueError(f"Die Sicherung ließ sich nicht speichern: {error.strerror}. Es wurde nichts geschrieben") from error
    say("Löschen", 0)  # nur der Programmteil, der Bootloader selbst bleibt unberührt
    loader.erase(image.start, image.end)
    for address, part in each("Schreiben"):
        loader.program(address, part)
    for address, part in each("Vergleichen"):
        if loader.read(address, len(part)) != part:
            raise RescueError("Im Gerät steht etwas anderes als geschrieben. Es bleibt im Bootloader, der Vorgang lässt sich wiederholen")
    loader.leave()


# Geräte finden und umschalten

def stuck(node: HidNode) -> bool:
    return not node.bluetooth and (node.vid, node.pid) == (VID_RAZER, BOOTLOADER)


def running(node: HidNode, package: Package | None) -> bool:
    """Ein Gerät im normalen Betrieb, für das der Updater Firmware hat, an der Stelle, die Befehle annimmt"""
    model = razer.catalog().get(node.pid) if node.vid == VID_RAZER and not node.bluetooth else None
    return bool(package and model and node.interface == model.index and any(image.pid == node.pid for image in package.images))


def identify(node: HidNode) -> int:
    port = node.open()
    try:
        return Bootloader(port).identify()
    finally:
        port.close()


def wait_for(find: Callable, seconds: float):
    until = time.monotonic() + seconds
    while (found := find()) is None:
        if time.monotonic() > until:
            return None
        time.sleep(0.25)
    return found


def _open(node: HidNode):
    """Kurz nach dem Anmelden hat udev den Zugriff noch nicht freigegeben."""
    def attempt():
        try:
            return node.open()
        except NoAccess:
            return None

    if (port := wait_for(attempt, 3)) is None:
        raise RescueError("Kein Zugriff auf das Gerät. DesktopManager richtet ihn unter „Einstellungen“ bei „Gerätezugriff“ ein")
    return port


def _enter(node: HidNode, nodes: Callable[[], list[HidNode]]) -> HidNode:
    """Schaltet ein laufendes Gerät in den Bootloader, so wie es Razers Updater macht."""
    before = {n.key for n in nodes() if stuck(n)}
    port = _open(node)
    try:
        port.set_feature(b"\0" + razer.frame(0x00, 0x00, 0x04, 2, b"\1\0"))
    except HidError:
        pass  # es startet sofort neu
    finally:
        port.close()
    if (found := wait_for(lambda: next((n for n in nodes() if stuck(n) and n.key not in before), None), 15)) is None:
        raise RescueError("Das Gerät ist nicht in den Bootloader gewechselt. Es wurde nichts geschrieben")
    return found


def rescue(key: str, package: Package, nodes: Callable[[], list[HidNode]], folder: Path, say: Callable[[str, int], None], *,
           back: float = 20) -> tuple[Image, bool]:
    """Schreibt die passende Firmware in ein Gerät. Ergebnis: was geschrieben wurde und ob das Gerät sich wieder gemeldet hat"""
    node = next((n for n in nodes() if n.key == key), None)
    if node is None:
        raise RescueError("Das Gerät ist nicht mehr da. Es wurde nichts geschrieben")
    awaited = 0
    if not stuck(node):
        if not running(node, package):
            raise RescueError("In dieser Datei steht keine Firmware für das Gerät. Es wurde nichts geschrieben")
        say("Umschalten", 0)
        awaited, node = node.pid, _enter(node, nodes)
    with awake():
        port = _open(node)
        try:
            loader = Bootloader(port)
            pid = loader.identify()
            image = package.image(pid)
            if image is None or (awaited and image.pid != awaited):
                raise RescueError(f"Der Bootloader meldet das Modell {pid:04x}, dafür hat diese Datei keine Firmware. Es wurde nichts geschrieben")
            flash(loader, image, pid, folder / f"{image.pid:04x}-{time.strftime('%Y%m%d-%H%M%S')}.bin", say)
        finally:
            port.close()
    say("Neustart", 100)
    return image, wait_for(lambda: next((n for n in nodes() if (n.vid, n.pid) == (VID_RAZER, image.pid)), None), back) is not None


class awake:
    """Hält den Rechner wach. Ohne systemd geht es ohne diese Hilfe weiter."""

    def __enter__(self) -> None:
        try:
            self.guard = subprocess.Popen(
                ["systemd-inhibit", "--what=sleep:shutdown:idle", "--who=DesktopManager", "--why=Firmware wird geschrieben", "cat"],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            self.guard = None

    def __exit__(self, *_) -> None:
        if self.guard:
            self.guard.stdin.close()  # damit endet cat, auch wenn die App abstürzt
            try:
                self.guard.wait(2)
            except subprocess.TimeoutExpired:
                self.guard.kill()
                self.guard.wait()
