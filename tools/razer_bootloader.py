#!/usr/bin/env python3
"""Razer-Mäuse retten, die im Bootloader hängen (USB 1532:110e, Bootloader 2.0).

Die Firmware kommt aus dem Updater, den Razer selbst anbietet. Diese Datei enthält keine Firmware und startet den
Updater nicht, sie liest ihn nur. Der Ablauf ist derselbe wie dort, beschrieben in docs/PROTOKOLLE.md.

    python3 razer_bootloader.py pruefen  Updater.exe            nur die Datei ansehen, kein Gerät nötig
    python3 razer_bootloader.py erkennen Updater.exe            fragt den Bootloader, ob Maus oder Empfänger dranhängt
    python3 razer_bootloader.py flashen  Updater.exe --ja       sichert, löscht, schreibt, vergleicht, startet neu

Braucht nur Python 3.10, keine weiteren Pakete.
"""

import argparse
import fcntl
import hashlib
import os
import struct
import sys
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path

VID, BOOTLOADER = 0x1532, 0x110E
LENGTH, ARGS, PACKET = 91, 9, 64  # Nummer des Berichts und 90 Bytes, darin ab Stelle 9 die Werte
CLASS, IDENTIFY, ERASE, PROGRAM, READ, LEAVE = 0x10, 0x80, 0x01, 0x02, 0x83, 0x05
DONE, WAITING = 2, (0, 1)
MOUSE = "1"  # DevType im Updater: 1 Maus, 4 Empfänger


class Problem(Exception):
    """Ein Fehler, den der Mensch vor dem Bildschirm verstehen soll"""


@dataclass
class Image:
    name: str
    version: str
    pid: int
    kind: str
    start: int
    data: bytes

    @property
    def end(self) -> int:
        return self.start + len(self.data)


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
        raise Problem("Die Firmware im Updater hat ein unbekanntes Format")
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
            raise Problem("Die Firmware im Updater ist beschädigt")
        address, kind, content = record[1] << 8 | record[2], record[3], record[4:-1]
        if kind == 4:
            base = int.from_bytes(content, "big") << 16
        elif kind == 0:
            if start is None:
                start = base + address
            if start + len(data) != base + address:
                raise Problem("Die Firmware im Updater hat Lücken, damit kann dieses Werkzeug nicht umgehen")
            data += content
        elif kind == 1:
            ended = True
    if not ended or not data:
        raise Problem("Die Firmware im Updater ist unvollständig")
    return start, bytes(data)


def images(path) -> list[Image]:
    try:
        with zipfile.ZipFile(path) as archive:
            found = resources(archive.read("DeviceUpdater.resources"))
    except (zipfile.BadZipFile, KeyError) as error:
        raise Problem("Das ist kein Updater von Razer, den dieses Werkzeug kennt") from error
    result = []
    for n in range(1, int(found["DeviceNum"]) + 1):
        if (int(found[f"BLVID{n}"], 16), int(found[f"BLPID{n}"], 16), float(found[f"BLVER{n}"])) != (VID, BOOTLOADER, 2.0):
            continue
        start, data = intel_hex(found[f"Dev{n}FWLine{i}"] for i in range(found[f"Dev{n}FWLineNum"]))
        stack, reset = struct.unpack_from("<2I", data)
        if not (0x20000000 < stack <= 0x20040000 and reset & 1 and start <= reset < start + len(data)):
            raise Problem("Der Anfang der Firmware sieht nicht nach einem Programm aus")
        result.append(Image(found[f"ProductName{n}"], found[f"DevFWVer{n}"], int(found[f"BCDPID_BL{n}"], 16), found[f"DevType{n}"], start, data))
    if not result:
        raise Problem("Dieser Updater ist für einen anderen Bootloader")
    return result


# Der Bootloader

def checksum(report) -> int:
    value = 0
    for byte in report[3:89]:
        value ^= byte
    return value


class Hidraw:
    def __init__(self, path):
        self.fd = os.open(path, os.O_RDWR | os.O_CLOEXEC)

    def set(self, report: bytes):
        fcntl.ioctl(self.fd, 0xC0004806 | LENGTH << 16, bytearray(report))

    def get(self) -> bytes:
        buffer = bytearray(LENGTH)
        fcntl.ioctl(self.fd, 0xC0004807 | LENGTH << 16, buffer)
        return bytes(buffer)

    def close(self):
        os.close(self.fd)


class Bootloader:
    def __init__(self, port, pause=0.002):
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
                self.port.set(report)
            except OSError as error:
                problem = error.strerror or str(error)
                time.sleep(self.pause * 5)
                continue
            until = time.monotonic() + wait
            while time.monotonic() < until:
                time.sleep(self.pause)
                try:
                    answer = self.port.get()
                except OSError as error:
                    problem = error.strerror or str(error)
                    continue
                if (answer[7], answer[8]) != (CLASS, command) or answer[1] in WAITING:
                    continue
                if answer[1] == DONE:
                    return answer[ARGS:]
                problem = f"abgelehnt, Status {answer[1]}"
                break
        raise Problem(f"Befehl {command:02x}: {problem}")

    def identify(self) -> int:
        return int.from_bytes(self.ask(IDENTIFY, 9)[7:9], "big")

    def erase(self, start: int, end: int):
        self.ask(ERASE, 8, struct.pack(">2I", start, end), wait=30)

    def program(self, address: int, data: bytes):
        self.ask(PROGRAM, 8, struct.pack(">BI", len(data), address) + data, tries=10)

    def read(self, address: int, size: int) -> bytes:
        return self.ask(READ, 5, struct.pack(">BI", size, address), tries=10)[5:5 + size]

    def leave(self):
        try:
            self.ask(LEAVE, 0, tries=1)
        except Problem:
            pass  # Das Gerät startet sofort neu und antwortet dann nicht mehr


def packets(image: Image):
    for at in range(0, len(image.data), PACKET):
        yield image.start + at, image.data[at:at + PACKET]


def choose(found: list[Image], pid: int) -> Image:
    for image in found:
        if image.pid == pid:
            if image.kind != MOUSE:
                raise Problem(f"Am Kabel hängt der Funk-Empfänger ({pid:04x}), nicht die Maus. Es wurde nichts geschrieben")
            return image
    raise Problem(f"Der Bootloader meldet das Modell {pid:04x}, dafür hat dieser Updater keine Firmware. Es wurde nichts geschrieben")


def flash(loader: Bootloader, image: Image, backup: Path | None, say=print):
    """Sichern, löschen, schreiben, vergleichen und erst dann neu starten"""
    def progress(text, address):
        done = (address - image.start) * 100 // len(image.data)
        if sys.stdout.isatty():
            print(f"\r{text}: {done} %", end="", flush=True)

    if loader.identify() != image.pid:
        raise Problem("Das Gerät passt nicht zur Firmware. Es wurde nichts geschrieben")
    if backup:
        old = bytearray()
        for address, part in packets(image):
            progress("Sichern", address)
            old += loader.read(address, len(part))
        backup.write_bytes(old)
        say(f"\rGesichert, was bisher in der Maus stand: {backup}")
        if bytes(old) == image.data:
            say("In der Maus steht genau diese Firmware schon. Sie wird trotzdem neu geschrieben")
    say("Lösche den Programmteil, der Bootloader selbst bleibt unberührt")
    loader.erase(image.start, image.end)
    for address, part in packets(image):
        progress("Schreiben", address)
        loader.program(address, part)
    say("\rGeschrieben      ")
    for address, part in packets(image):
        progress("Vergleichen", address)
        if loader.read(address, len(part)) != part:
            raise Problem(f"An Stelle {address:#x} steht etwas anderes als geschrieben. Die Maus bleibt im Bootloader, der Vorgang lässt sich wiederholen")
    say("\rVerglichen, alles stimmt")
    loader.leave()


# Linux

def nodes(sysfs="/sys/class/hidraw") -> list[str]:
    wanted = f":{VID:08X}:{BOOTLOADER:08X}"
    return [f"/dev/{entry.name}" for entry in sorted(Path(sysfs).glob("hidraw*"))
            if any(line.startswith("HID_ID=") and line.upper().endswith(wanted) for line in (entry / "device/uevent").read_text().splitlines())]


def connect() -> Bootloader:
    found = nodes()
    if not found:
        raise Problem("Keine Razer-Maus im Bootloader gefunden (1532:110e). Maus ausschalten, linke und rechte Taste und das Mausrad "
                      "gedrückt halten, nach 7 Sekunden das Kabel anstecken und erst dann loslassen")
    if len(found) > 1:
        raise Problem("Es hängen mehrere Razer-Geräte im Bootloader am Rechner. Bitte nur die Maus angesteckt lassen")
    try:
        return Bootloader(Hidraw(found[0]))
    except PermissionError as error:
        raise Problem(f"Kein Zugriff auf {found[0]}. DesktopManager richtet ihn unter „Einstellungen“ bei „Gerätezugriff“ ein") from error


def back(pid: int, seconds=20) -> bool:
    """Hat sich die Maus wieder als Maus angemeldet?"""
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        for device in Path("/sys/bus/usb/devices").glob("*/idProduct"):
            try:
                if device.read_text().strip() == f"{pid:04x}" and (device.parent / "idVendor").read_text().strip() == f"{VID:04x}":
                    return True
            except OSError:
                pass
        time.sleep(0.5)
    return False


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Razer-Mäuse retten, die im Bootloader hängen")
    parser.add_argument("do", choices=("pruefen", "erkennen", "flashen"))
    parser.add_argument("updater", type=Path)
    parser.add_argument("--ja", action="store_true", help="wirklich löschen und schreiben")
    parser.add_argument("--ohne-sicherung", action="store_true", help="den alten Inhalt vorher nicht auslesen")
    args = parser.parse_args(argv)
    try:
        found = images(args.updater)
        print(f"Updater: {args.updater.name}, SHA-256 {hashlib.sha256(args.updater.read_bytes()).hexdigest()}")
        for image in found:
            kind = "Maus" if image.kind == MOUSE else "Empfänger"
            print(f"  {image.name}, {kind} ({image.pid:04x}): Firmware {image.version}, {len(image.data)} Bytes, {image.start:#x} bis {image.end:#x}")
        if args.do == "pruefen":
            return 0
        loader = connect()
        try:
            image = choose(found, loader.identify())
            print(f"Am Kabel: {image.name} ({image.pid:04x}), passende Firmware {image.version} ist im Updater")
            if args.do == "erkennen":
                return 0
            if not args.ja:
                raise Problem("Zum Schreiben bitte --ja anhängen. Es wurde nichts geschrieben")
            backup = None if args.ohne_sicherung else Path(f"basilisk-vorher-{time.strftime('%Y%m%d-%H%M%S')}.bin").absolute()
            flash(loader, image, backup)
        finally:
            loader.port.close()
        if not back(image.pid):
            print("Fertig, aber die Maus hat sich noch nicht gemeldet. Kabel abziehen, wieder anstecken und die Maus einschalten")
            return 2
        print("Fertig, die Maus ist wieder da")
        return 0
    except (Problem, OSError) as error:
        print(f"\nAbgebrochen: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
