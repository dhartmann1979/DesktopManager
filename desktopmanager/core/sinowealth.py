"""Firmware der Royal Kludge RK-M75 mit ISO-Tasten (258A:01AC) schreiben.

In der Tastatur steckt ein SH68F90 von Sinowealth. Sein Bootloader meldet sich als 0603:1020 und nimmt Befehle über die
Feature-Reports 5 (6 Byte) und 6 (eine Seite mit 2048 Byte) an. Der Ablauf ist der aus RKs eigenem Updater, Einzelheiten stehen in
docs/PROTOKOLLE.md. Die Firmware kommt aus diesem Updater. Die App enthält keine und startet ihn nicht.

Erst ``ENABLE`` macht aus dem Geschriebenen ein startbares Programm. Deshalb geht der Befehl nur hinaus, wenn das alte Programm
noch heil ist oder das neue verglichen wurde. Bis dahin bleibt die Tastatur im Bootloader und ein neuer Versuch ist möglich.
"""

from __future__ import annotations

import errno
import hashlib
import os
import re
import struct
import time
from collections.abc import Callable
from pathlib import Path

from . import depot
from .hid import WINDOWS, HidError, HidNode, NoAccess
from .rescue import Image, Package, RescueError, awake, wait_for

VID, PIDS = 0x258A, {0x01AC: "Royal Kludge RK-M75"}
BOOT = (0x0603, 0x1020)
COMMAND, TRANSFER = 5, 6
JOURNAL = "rk-protokoll.txt"
ENTER, ENABLE, ERASE, READ, WRITE, REBOOT = 0x75, 0x55, 0x45, 0x52, 0x57, 0x5A
READ_PAGE, WRITE_PAGE = 0x72, 0x77
SIZE, PAGE = 0xF000, 2048  # die obersten 4 KB des Chips gehören dem Bootloader
TAIL = 5  # dort merkt sich der Bootloader den Einsprung, beim Lesen zeigt er ihn vorn
MARK, TALL = b"\x5a\xa5SINO", b"\x5a\xa5BLESINO"
RULES = tuple(Path(folder) for folder in ("/etc/udev/rules.d", "/run/udev/rules.d", "/usr/local/lib/udev/rules.d", "/usr/lib/udev/rules.d", "/lib/udev/rules.d"))
RULE = 'ATTR{idVendor}=="0603", ATTR{idProduct}=="1020"'  # Linux legt für diesen Bootloader keinen hidraw-Knoten an, siehe usbraw.py
NOTHING = "Es wurde nichts gelöscht und nichts geschrieben"
DIRECT = "Nimm ein anderes USB-Kabel und steck die Tastatur direkt an den Rechner"
# RKs Updater V5008 nennt dieselbe Kennung, ist aber für eine andere Bauart: Auf einer echten M75 mit V5000 ging das Menü auf dem
# Display nicht mehr, und die Tastatur startete alle 37 Sekunden neu.
UNFIT = {"4f75ad12eea26982baf2af80041b427735dc5b76d7ea2545582c7096c331d2fb"}
AGAIN = "Die Tastatur wartet im Bootloader. Lass das Kabel stecken und versuche es noch einmal"


# ---- Die Datei ----


def _decrypt(data: bytes, key: bytes) -> bytes:
    """TEA mit der geänderten Konstante aus dem Updater. Der Schlüssel, vier einzelne Bytes, steht dort hinter den Daten."""
    out = bytearray()
    for a, b in struct.iter_unpack(">2I", data):
        total = 0xC6ED3720
        for _ in range(32):
            b = (b - (((a >> 5) + key[3]) ^ ((a << 4) + key[2]) ^ (total + a))) & 0xFFFFFFFF
            a = (a - (((b >> 5) + key[1]) ^ ((b << 4) + key[0]) ^ (total + b))) & 0xFFFFFFFF
            total = (total + 0x61C89647) & 0xFFFFFFFF
        out += struct.pack(">2I", a, b)
    return bytes(out)


def _foreign(pid: int) -> str:
    return f"Diese Firmware ist für die Kennung 258A:{pid:04X}. Die App schreibt sie nur in eine RK-M75 mit der Kennung 258A:01AC"


def program(data: bytes) -> Image:
    """Prüft, ob ``data`` ein ganzes Programm für eine bekannte Tastatur ist. Kennung und Version stehen in seinem USB-Descriptor."""
    # Device-Descriptor: 18 Byte, Typ 1, Klasse 0, Pakete zu 8 Byte, dann Hersteller, Produkt und Version
    about = re.findall(rb"\x12\x01..\0\0\0\x08\x8a\x25(..)(..)", data, re.DOTALL)
    if len(data) != SIZE or len(about) != 1 or data[0] != 2 or not 3 <= int.from_bytes(data[1:3], "big") < SIZE - TAIL or any(data[-TAIL:]):
        raise RescueError("Das ist keine vollständige Firmware für diese Tastatur")
    pid, version = (int.from_bytes(part, "little") for part in about[0])
    if pid not in PIDS:
        raise RescueError(_foreign(pid))
    return Image(PIDS[pid], f"V{version:04X}", pid, "keyboard", 0, data)


def known(raw: bytes) -> bool:
    """Ein Updater für diesen Chip oder eine eigene Sicherung?"""
    return len(raw) == SIZE or raw[:9] == TALL or MARK in raw


def load(path: Path) -> Package:
    """Nur RKs geprüfter Updater und eigene Sicherungen. Eine unbekannte Datei lehnt die App ganz ab."""
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if len(raw) == SIZE:
        if not path.stem.endswith(digest[:12]):
            raise RescueError("Diese Sicherung ist beschädigt oder stammt nicht von DesktopManager")
        return Package(path.name, (program(raw),), True)
    if raw[:9] == TALL:
        raise RescueError(_foreign(int.from_bytes(raw[19:21], "big")))
    at = raw.find(MARK)
    vid, pid, size = struct.unpack_from(">3H", raw.ljust(at + 12, b"\0"), at + 6)
    if vid != VID or pid not in PIDS:
        raise RescueError(_foreign(pid))
    if digest in UNFIT:
        raise RescueError("Diese Firmware von RK passt nicht: Mit ihr startet die RK-M75 ständig neu und das Menü auf dem Display fehlt. Nimm deine Sicherung")
    if not any(entry.sha256 == digest for entry in depot.catalog()):
        raise RescueError("Diese Datei hat noch niemand geprüft. Nimm die aus der Firmware-Sammlung")
    start = at + 12
    image = program(_decrypt(raw[start : start + size], raw[start + size : start + size + 4]))
    if image.pid != pid:
        raise RescueError("Kopf und Inhalt der Firmware passen nicht zusammen")
    return Package(path.name, (image,), True)


def spare(folder: Path, pid: int, version: str) -> tuple[str, Path] | None:
    """Die neueste Sicherung mit einer anderen Version als der laufenden"""
    found = [(path.name.split("-")[1], path) for path in folder.glob(f"{pid:04x}-V*-*-*-*.bin")]
    return max((item for item in found if version and item[0] != version), key=lambda item: item[1].name.split("-", 2)[2], default=None)


# ---- Der Bootloader ----


class Loader:
    """``port`` ist ein geöffneter hidraw-Knoten, ``journal`` eine Datei für den Ablauf."""

    def __init__(self, port, sleep: Callable[[float], None] = time.sleep, journal: Path | None = None):
        self.port, self.sleep, self.journal = port, sleep, journal

    def note(self, text: str) -> None:
        """Hält fest, was wann geschah. Das Protokoll darf nie ein Update stören."""
        if self.journal:
            try:
                self.journal.parent.mkdir(parents=True, exist_ok=True)
                with open(self.journal, "a", encoding="utf-8") as file:
                    file.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}.{time.time_ns() // 1_000_000 % 1000:03d} {text}\n")
            except OSError:
                pass

    def _try(self, what: str, call: Callable[[], bytes | None]) -> bytes | None:
        try:
            return call()
        except HidError as error:
            self.note(f"{what}: Fehler {error.errno} {error.strerror}")
            raise

    def command(self, code: int, args: bytes = bytes(4)) -> None:
        self.note(f"Befehl {code:02X}")
        self._try(f"Befehl {code:02X}", lambda: self.port.set_feature(bytes((COMMAND, code)) + args))

    def enable(self) -> None:
        self.command(ENABLE, bytes((ENABLE,)) * 4)

    def erase(self) -> None:
        self.command(ERASE, bytes((ERASE,)) * 4)
        self.sleep(2)

    def reboot(self) -> None:
        """Nach einem Abriss läuft oft erst noch ein Befehl in die Wartezeit, der nächste kommt dann an."""
        for _ in range(3):
            try:
                self.command(REBOOT)
                return
            except HidError as error:  # sie startet sofort neu und bestätigt den Befehl nicht immer
                if error.errno not in (errno.ETIMEDOUT, errno.EPROTO):
                    return
            self.sleep(0.5)

    def read(self, say: Callable[[int], None]) -> bytes:
        """Reißt die Übertragung ab, beginnt das Lesen von vorn, höchstens dreimal. RKs Updater macht es ebenso."""
        for left in (2, 1, 0):
            try:
                return self._read(say)
            except HidError:
                if not left:
                    raise
                self.sleep(0.2)
        raise AssertionError

    def _read(self, say: Callable[[int], None]) -> bytes:
        data = b""
        self.command(READ, b"\0\0" + SIZE.to_bytes(2, "little"))
        for at in range(0, SIZE, PAGE):
            say(at * 100 // SIZE)
            answer = self._try(f"Lesen ab {at:04X}", lambda: self.port.get_feature(TRANSFER, PAGE + 2))
            if len(answer) != PAGE + 2 or answer[1] != READ_PAGE:
                raise RescueError("Der Bootloader hat nicht wie erwartet geantwortet")
            data += answer[2:]
        self.note("Ganz gelesen")
        return data

    def _page(self, data: bytes) -> None:
        self._try("Schreiben einer Seite", lambda: self.port.set_feature(bytes((TRANSFER, WRITE_PAGE)) + data))

    def write(self, data: bytes, say: Callable[[int], None]) -> None:
        """Wie RK: Das erste Byte bleibt bis zuletzt leer, danach folgt die erste Seite noch einmal ganz."""
        start = b"\0\0" + SIZE.to_bytes(2, "little")
        self.command(WRITE, start)
        for at in range(0, SIZE, PAGE):
            say(at * 100 // SIZE)
            page = data[at : at + PAGE]
            self._page(page if at else b"\0" + page[1:])
        self.command(WRITE, start)
        self._page(data[:PAGE])


def _attempt(loader: Loader, data: bytes, say: Callable[[str, int], None]) -> None:
    say("Löschen", 0)
    loader.erase()
    loader.write(data, lambda percent: say("Schreiben", percent))
    if loader.read(lambda percent: say("Vergleichen", percent)) != data:
        raise RescueError("In der Tastatur steht etwas anderes als geschrieben")


def flash(loader: Loader, image: Image, say: Callable[[str, int], None]) -> None:
    """Löschen, schreiben und vergleichen, bis zu dreimal. Freigegeben wird nur, was Byte für Byte stimmt."""
    for left in (2, 1, 0):
        try:
            _attempt(loader, image.data, say)
            break
        except (RescueError, HidError) as error:
            if not left:
                raise RescueError(f"{error}. {AGAIN}" if isinstance(error, RescueError) else f"Die Übertragung ist abgerissen ({error.strerror}). {AGAIN}") from error
            loader.sleep(0.5)
    try:
        loader.enable()
    except HidError as error:
        raise RescueError(f"Die neue Firmware ließ sich nicht freigeben. {AGAIN}") from error
    loader.reboot()


def save(loader: Loader, folder: Path, pid: int, say: Callable[[str, int], None]) -> Path:
    """Liest das laufende Programm zweimal aus. Nur dafür darf ``ENABLE`` vorher hinaus, denn es startet ohnehin schon.

    Gelöscht wird erst danach: Klappt das Lesen hier nicht sicher, ließe sich auch das Geschriebene nicht vergleichen."""
    loader.enable()
    data = loader.read(lambda percent: say("Sichern", percent))
    if loader.read(lambda percent: say("Sicherung prüfen", percent)) != data:
        raise RescueError(f"Zweimal Auslesen ergab nicht dasselbe. {DIRECT}")
    old = program(data[:-TAIL] + bytes(TAIL))
    if old.pid != pid:
        raise RescueError(_foreign(old.pid))
    return _keep(old, folder)


def _keep(old: Image, folder: Path) -> Path:
    path = folder / f"{old.pid:04x}-{old.version}-{time.strftime('%Y%m%d-%H%M%S')}-{hashlib.sha256(old.data).hexdigest()[:12]}.bin"
    try:
        _store(path, old.data)
    except OSError as error:
        raise RescueError(f"Die Sicherung ließ sich nicht speichern: {error.strerror}") from error
    return path


def _store(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())


# ---- Die Tastatur ----


def stuck(node: HidNode) -> bool:
    return not node.bluetooth and (node.vid, node.pid) == BOOT and node.has(feature=TRANSFER)


def running(node: HidNode, package: Package | None) -> bool:
    return bool(package and not node.bluetooth and node.vid == VID and node.has(feature=COMMAND) and any(image.pid == node.pid for image in package.images))


def note(folder: Path) -> Path:
    """Liegt vom Löschen bis zum geglückten Neustart da. Der Bootloader selbst verrät sein Modell nicht."""
    return folder / "rk-angefangen"


def begun(folder: Path) -> int:
    """Kennung der Tastatur, bei der ein Update mittendrin abgebrochen ist, sonst 0"""
    try:
        return int(note(folder).read_text(), 16)
    except (OSError, ValueError):
        return 0


def switched(folder: Path) -> bool:
    """Hat die App in den letzten 24 Stunden selbst eine Tastatur umgeschaltet? Gelöscht hat sie nur, wenn ``begun`` etwas nennt."""
    try:
        return time.time() - (folder / JOURNAL).stat().st_mtime < 86400
    except OSError:
        return False


def settle(folder: Path, nodes: list[HidNode]) -> None:
    """Läuft die Tastatur wieder, gilt ein fremder Bootloader nicht mehr als ihrer."""
    if (pid := begun(folder)) and any((n.vid, n.pid) == (VID, pid) and not n.bluetooth for n in nodes):
        note(folder).unlink(missing_ok=True)


def reachable(folders: tuple[Path, ...] = RULES) -> bool:
    """Darf die App den Bootloader ansprechen? Das muss vor dem Umschalten feststehen."""
    if WINDOWS or os.geteuid() == 0:
        return True
    for folder in folders:
        for file in folder.glob("*.rules"):
            try:
                if RULE in file.read_text(errors="replace"):
                    return True
            except OSError:
                pass
    return False


def hubs(node: HidNode) -> int:
    """Wie viele USB-Hubs zwischen Rechner und Gerät liegen, laut sysfs-Pfad"""
    places = [part for part in node.sysfs.split("/") if re.fullmatch(r"\d+-\d+(\.\d+)*", part)]
    return places[-1].count(".") if places else 0


def _open(node: HidNode):
    def attempt():
        try:
            return node.open()
        except NoAccess:
            return None

    if (port := wait_for(attempt, 5)) is None:
        raise RescueError("Kein Zugriff auf die Tastatur. DesktopManager richtet ihn unter „Einstellungen“ bei „Gerätezugriff“ ein. " + NOTHING)
    return port


def _enter(node: HidNode, nodes: Callable[[], list[HidNode]]) -> HidNode:
    if any(stuck(n) for n in nodes()):
        raise RescueError(f"Es steckt schon ein anderes Gerät im Bootloader. Zieh es zuerst ab. {NOTHING}")
    port = _open(node)
    try:
        port.set_feature(bytes((COMMAND, ENTER, 0, 0, 0, 0)))
    except HidError:
        pass  # sie meldet sich sofort ab
    finally:
        port.close()
    if (found := wait_for(lambda: next((n for n in nodes() if stuck(n)), None), 15)) is None:
        raise RescueError(f"Die Tastatur ist nicht in den Bootloader gewechselt. {NOTHING}. Reagiert sie nicht, zieh das Kabel ab und steck es wieder an")
    return found


def allowed(node: HidNode) -> bool:
    return getattr(node, "allowed", True)


def restart(key: str, nodes: Callable[[], list[HidNode]], folder: Path, say: Callable[[str, int], None], *,
            back: float = 20, sleep: Callable[[float], None] = time.sleep) -> tuple[Image | None, bool]:
    """Holt eine Tastatur zurück, die nur umgeschaltet und nie gelöscht wurde: freigeben und neu starten.

    Hat die App sie nicht gerade selbst umgeschaltet, prüft und sichert sie vorher den Inhalt. Sonst nicht, denn reißt das
    Auslesen ab, kommt auch der Neustart nicht mehr an. Gelöscht und geschrieben wird hier nichts."""
    node = next((n for n in nodes() if n.key == key and stuck(n)), None)
    if node is None or begun(folder):
        raise RescueError(f"Dieser Weg passt gerade nicht. {NOTHING}")
    with awake():
        port = _open(node)
        try:
            ours = switched(folder)
            loader = Loader(port, sleep, folder / JOURNAL)
            try:
                loader.enable()
                if ours:
                    say("Neustart", 100)
                    loader.reboot()
                    return None, wait_for(lambda: next((n for n in nodes() if n.vid == VID and n.pid in PIDS and not n.bluetooth), None), back) is not None
                data = loader.read(lambda percent: say("Prüfen", percent))
            except HidError as error:
                loader.reboot()  # ihr Programm ist nie gelöscht worden
                if wait_for(lambda: next((n for n in nodes() if n.vid == VID and n.pid in PIDS and not n.bluetooth), None), back):
                    raise RescueError(f"Die Tastatur läuft wieder. Das Auslesen ist aber abgerissen ({error.strerror}), eine Sicherung gibt es deshalb nicht. {NOTHING}") from error
                raise RescueError(f"Die Übertragung ist abgerissen ({error.strerror}). {NOTHING}. {DIRECT} und versuche es noch einmal") from error
            try:
                image = program(data[:-TAIL] + bytes(TAIL))
            except RescueError as error:  # dann lieber nichts starten und den Inhalt zum Nachsehen aufheben
                path = folder / f"unklar-{time.strftime('%Y%m%d-%H%M%S')}.bin"
                _store(path, data)
                raise RescueError(f"{error}. {NOTHING}, der Inhalt liegt in {path}. Lass die Tastatur stecken") from error
            _keep(image, folder)
            loader.reboot()
        finally:
            port.close()
    say("Neustart", 100)
    return image, wait_for(lambda: next((n for n in nodes() if (n.vid, n.pid) == (VID, image.pid)), None), back) is not None


def write(key: str, package: Package, nodes: Callable[[], list[HidNode]], folder: Path, say: Callable[[str, int], None], *,
          back: float = 20, sleep: Callable[[float], None] = time.sleep) -> tuple[Image, bool]:
    """Ergebnis: was geschrieben wurde und ob die Tastatur sich wieder gemeldet hat"""
    node, image = next((n for n in nodes() if n.key == key), None), package.images[0]
    if node is None:
        raise RescueError(f"Die Tastatur ist nicht mehr da. {NOTHING}")
    healthy = not stuck(node)
    if healthy:
        if not running(node, package):
            raise RescueError(f"Die Datei passt nicht zu diesem Gerät. {NOTHING}")
        if not reachable():
            raise RescueError(f"Für das Update fehlt der Zugriff auf den Bootloader. Richte ihn zuerst ein. {NOTHING}")
        say("Umschalten", 0)
        Loader(None, sleep, folder / JOURNAL).note(f"Umschalten von {node.pid:04X}, {hubs(node)} Hubs dazwischen")
        node = _enter(node, nodes)
    elif begun(folder) != image.pid:
        raise RescueError(f"DesktopManager weiß nicht, welches Gerät hier im Bootloader steckt. {NOTHING}. Zieh das Kabel ab und steck es wieder an")
    with awake():
        port = _open(node)
        try:
            loader = Loader(port, sleep, folder / JOURNAL)
            if healthy:
                try:
                    save(loader, folder, image.pid, say)
                    _store(note(folder), f"{image.pid:04x}".encode())
                except (RescueError, HidError, OSError) as error:
                    loader.reboot()
                    reason = str(error) if isinstance(error, RescueError) else f"Das Auslesen ist abgerissen ({error.strerror}). {DIRECT}"
                    raise RescueError(f"{reason}. {NOTHING}. Reagiert die Tastatur nicht, zieh das Kabel ab und steck es wieder an") from error
            flash(loader, image, say)
        finally:
            port.close()
    say("Neustart", 100)
    returned = wait_for(lambda: next((n for n in nodes() if (n.vid, n.pid) == (VID, image.pid)), None), back) is not None
    if returned:
        note(folder).unlink(missing_ok=True)
    return image, returned
