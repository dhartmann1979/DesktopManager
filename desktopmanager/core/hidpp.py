"""HID++ – das Protokoll der Logitech-Geräte.

Ein Kanal ist ein hidraw-Knoten: das Gerät selbst (Kabel, Bluetooth) oder ein Empfänger, hinter dem mehrere
Geräte sitzen können. HID++ 2.0 (seit etwa 2010) läuft über 20 Byte lange Nachrichten (Report 0x11); das verstehen alle
drei Wege. Ältere Geräte und die Empfänger selbst sprechen HID++ 1.0 mit Registern.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from itertools import pairwise

SHORT, LONG = 0x10, 0x11
DIRECT = 0xFF
CONNECTION = 0x41  # Meldung des Empfängers: Gerät verbunden oder getrennt
SOFTWARE_ID = 0x0A  # Kernel nutzt 0x01, Solaar 0x0B

GET_REGISTER, GET_LONG_REGISTER, SET_REGISTER = 0x81, 0x83, 0x80

NAME = 0x0005
FIRMWARE = 0x0003
BATTERY_LEVEL = 0x1000
BATTERY_VOLTAGE = 0x1001
BATTERY_UNIFIED = 0x1004
BATTERY_ADC = 0x1F20
HOSTS = 0x1814
HOSTS_INFO = 0x1815
BACKLIGHT_1 = 0x1981
BACKLIGHT_2 = 0x1982
BACKLIGHT_3 = 0x1983
REMAP = 0x1B04
WIRELESS_STATUS = 0x1D4B
SMART_SHIFT = 0x2110
SMART_SHIFT_2 = 0x2111
HIRES_SCROLL = 0x2120
HIRES_WHEEL = 0x2121
THUMB_WHEEL = 0x2150
DPI = 0x2201
DPI_EXTENDED = 0x2202
POINTER_SPEED = 0x2205
FN_SWAP = 0x40A0
FN_SWAP_NEW = 0x40A2
FN_SWAP_HOSTS = 0x40A3
DISABLE_LOCKS = 0x4521
DISABLE_KEYS = 0x4522
PLATFORM_DUAL = 0x4530
PLATFORM = 0x4531
CROWN = 0x4600
G_KEYS = 0x8010
M_KEYS = 0x8020
MR_KEY = 0x8030
BRIGHTNESS = 0x8040
REPORT_RATE = 0x8060
RATE_EXTENDED = 0x8061
LED_EFFECTS = 0x8070
RGB_EFFECTS = 0x8071
PER_KEY = 0x8081
ONBOARD = 0x8100
SIDETONE = 0x8300
EQUALIZER = 0x8310
DFU = (0x00C0, 0x00C1, 0x00C2, 0x00C3, 0x00D0, 0x00D1)  # Wege in den Update-Modus. Die App fragt nur, ob es sie gibt.
FEATURES = (
    NAME, FIRMWARE, BATTERY_LEVEL, BATTERY_VOLTAGE, BATTERY_UNIFIED, BATTERY_ADC, HOSTS, HOSTS_INFO, BACKLIGHT_1,
    BACKLIGHT_2, BACKLIGHT_3, REMAP, WIRELESS_STATUS, SMART_SHIFT, SMART_SHIFT_2, HIRES_SCROLL, HIRES_WHEEL, THUMB_WHEEL,
    DPI, DPI_EXTENDED, POINTER_SPEED, FN_SWAP, FN_SWAP_NEW, FN_SWAP_HOSTS, DISABLE_LOCKS, DISABLE_KEYS, PLATFORM_DUAL,
    PLATFORM, CROWN, G_KEYS, M_KEYS, MR_KEY, BRIGHTNESS, REPORT_RATE, RATE_EXTENDED, LED_EFFECTS, RGB_EFFECTS, PER_KEY,
    ONBOARD, SIDETONE, EQUALIZER, *DFU,
)
PARTS = {0: "Firmware", 1: "Bootloader", 2: "Hardware", 3: "Touchpad", 4: "Sensor", 5: "Funk", 6: "Funk-Begleiter", 9: "Motor"}
KINDS = {0: "keyboard", 2: "keyboard", 3: "mouse", 4: "touchpad", 5: "mouse", 8: "headset"}
RECEIVER_KINDS = {1: "keyboard", 2: "mouse", 3: "keyboard", 8: "mouse", 9: "touchpad", 13: "headset"}

ERROR_BUSY = 8
ERRORS = {
    2: "ungültiger Wert", 3: "Wert außerhalb des Bereichs", 4: "Hardwarefehler", 5: "nicht erlaubt",
    6: "Funktion nicht vorhanden", 7: "Befehl unbekannt", 8: "Gerät beschäftigt", 9: "nicht unterstützt",
}

# Entladekurve der Lithium-Zelle: (Millivolt, Prozent)
VOLTAGE_CURVE = (
    (4186, 100), (4067, 90), (3989, 80), (3922, 70), (3859, 60), (3811, 50), (3778, 40), (3751, 30), (3717, 20),
    (3671, 10), (3646, 5), (3579, 2), (3500, 0),
)


# Fehlercodes von HID++ 1.0
OLD_PROTOCOL = 1
NO_CONNECTION = (4, 8, 9)  # nicht verbunden, kein Gerät mit dieser Nummer, keine Antwort über Funk


class HidppError(Exception):
    def __init__(self, code: int):
        super().__init__(f"Das Gerät lehnt das ab: {ERRORS.get(code, f'Fehler {code}')}.")
        self.code = code


class OldProtocol(HidppError):
    """Das Gerät spricht nur HID++ 1.0."""


class RegisterError(HidppError):
    """Ein Register fehlt oder nimmt den Wert nicht an (HID++ 1.0)."""

    def __init__(self, code: int):
        super().__init__({2: 9, 3: 3, 7: 8}.get(code, 5))


class Unreachable(Exception):
    """Das Gerät ist aus, schläft oder ist außer Reichweite."""

    def __init__(self):
        super().__init__("Das Gerät ist nicht erreichbar. Benutze es kurz und versuche es noch einmal.")


@dataclass(frozen=True)
class Event:
    device: int
    index: int
    function: int
    data: bytes


class Channel:
    """Anfragen und Meldungen auf einem Knoten. Wird nur von einem Thread benutzt."""

    def __init__(self, port):
        self.port = port
        self.events: list[Event] = []

    def request(self, device: int, index: int, function: int, params: bytes = b"", *, timeout: float = 1.5,
                reply: bool = True) -> bytes:
        for pause in (0.03, 0.06, 0.12, None):
            try:
                return self._request(device, index, function, params, timeout, reply)
            except HidppError as error:
                if error.code != ERROR_BUSY or pause is None:
                    raise
                time.sleep(pause)
        raise AssertionError("unerreichbar")

    def _request(self, device: int, index: int, function: int, params: bytes, timeout: float, reply: bool) -> bytes:
        head = bytes([index, function << 4 | SOFTWARE_ID])
        return self._exchange((bytes([LONG, device]) + head + params).ljust(20, b"\0"), timeout, reply)

    def register(self, device: int, action: int, address: int, params: bytes = b"", *, timeout: float = 1.5) -> bytes:
        """Liest oder schreibt ein Register (HID++ 1.0)."""
        return self._exchange((bytes([SHORT, device, action, address]) + params).ljust(7, b"\0"), timeout, True)

    def _exchange(self, message: bytes, timeout: float, reply: bool) -> bytes:
        self.pump(0)  # Liegengebliebenes zuerst abholen
        device, head = message[1], message[2:4]
        self.port.write(message)
        if not reply:
            return b""
        end = time.monotonic() + timeout
        while (left := end - time.monotonic()) > 0:
            raw = self.port.read(left)
            if not raw or raw[0] not in (SHORT, LONG) or len(raw) < 7:
                continue
            # Über Bluetooth antwortet das Gerät teils als 0x00 statt 0xFF.
            if raw[1] in (device, device ^ 0xFF):
                if raw[2:4] == head:
                    return raw[4:]
                if raw[2] == 0xFF and raw[3:5] == head:
                    raise HidppError(raw[5])
                if raw[2] == 0x8F and raw[3:5] == head:
                    if raw[5] in NO_CONNECTION:
                        raise Unreachable()
                    raise OldProtocol(9) if raw[5] == OLD_PROTOCOL else RegisterError(raw[5])
            self._collect(raw)
        raise Unreachable()

    def pump(self, timeout: float) -> None:
        """Holt Meldungen ab, bis ``timeout`` ohne neue Daten verstreicht."""
        while raw := self.port.read(timeout):
            self._collect(raw)
            timeout = 0

    def _collect(self, raw: bytes) -> None:
        if len(raw) < 7 or raw[0] not in (SHORT, LONG):
            return
        if raw[2] == CONNECTION or raw[3] & 0x0F == 0:
            self.events.append(Event(raw[1], raw[2], raw[3] >> 4, raw[4:]))


@dataclass(frozen=True)
class Battery:
    percent: int | None  # None: das Gerät nennt gerade keinen Stand
    charging: bool
    full: bool = False
    millivolt: int | None = None


def percent_from_voltage(millivolt: int) -> int:
    if millivolt >= VOLTAGE_CURVE[0][0]:
        return 100
    for (high_mv, high), (low_mv, low) in pairwise(VOLTAGE_CURVE):
        if millivolt >= low_mv:
            return round(low + (high - low) * (millivolt - low_mv) / (high_mv - low_mv))
    return 0


class HidppDevice:
    """Ein HID++-Gerät auf einem Kanal. ``old`` heißt: HID++ 1.0, also Register statt Funktionen."""

    def __init__(self, channel: Channel, number: int):
        self.channel = channel
        self.number = number
        self.features: dict[int, int] = {}
        self.old = False

    def ping(self) -> bool:
        """True, wenn das Gerät antwortet. Erkennt dabei auch das alte Protokoll."""
        try:
            self.channel.request(self.number, 0, 1, b"\0\0\x5a", timeout=0.6)
            self.old = False
            return True
        except OldProtocol:
            self.old = True
            return True
        except HidppError:
            return True
        except Unreachable:
            return False

    def discover(self) -> None:
        found = {}
        for feature in () if self.old else FEATURES:
            index = self.channel.request(self.number, 0, 0, feature.to_bytes(2, "big"))[0]
            if index:
                found[feature] = index
        self.features = found

    def call(self, feature: int, function: int, params: bytes = b"", *, reply: bool = True) -> bytes:
        if feature not in self.features:
            raise HidppError(9)
        return self.channel.request(self.number, self.features[feature], function, params, reply=reply)

    def feature_of(self, event: Event) -> int | None:
        return next((f for f, index in self.features.items() if index == event.index), None)

    # ---- Allgemeines ----

    def name(self) -> str:
        length = self.call(NAME, 0)[0]
        text = b""
        while len(text) < length:
            text += self.call(NAME, 1, bytes([len(text)]))[:16]
        return text[:length].decode("ascii", "replace").strip("\0 ")

    def kind(self) -> str:
        return KINDS.get(self.call(NAME, 2)[0], "other")

    def product_ids(self) -> list[int]:
        """Produkt-IDs desselben Geräts über Bluetooth, Funk und Kabel."""
        info = self.call(FIRMWARE, 0)
        count = (info[6] & 0x0F).bit_count()
        ids = [int.from_bytes(info[7 + 2 * i : 9 + 2 * i], "big") for i in range(min(3, count))]
        return [pid for pid in ids if pid]

    def serial(self) -> str:
        """Nummer dieses Exemplars, über jede Verbindung dieselbe. Leer, wenn das Gerät keine nennt."""
        number = self.call(FIRMWARE, 0)[1:5]
        return number.hex() if any(number) and number != b"\xff" * 4 else ""

    def firmware(self) -> str:
        if self.old:
            try:
                data = self.register(0xF1, b"\x01")
                return f"{data[1]:02X}.{data[2]:02X}"
            except HidppError:
                return ""
        for entity in range(self.call(FIRMWARE, 0)[0]):
            data = self.call(FIRMWARE, 1, bytes([entity]))
            if data[0] & 0x0F == 0:
                return f"{data[1:4].decode('ascii', 'replace').strip()} {data[4]:02X}.{data[5]:02X}"
        return ""

    def parts(self) -> list[list[str]]:
        """Alle Teile mit eigenem Stand als [Name, Version samt Build], zum Beispiel Bootloader und Funkteil"""
        if self.old or FIRMWARE not in self.features:
            return []
        found = []
        for entity in range(min(self.call(FIRMWARE, 0)[0], 12)):
            data = self.call(FIRMWARE, 1, bytes([entity]))
            kind = data[0] & 0x0F
            if kind not in PARTS:
                continue
            if kind == 2:  # Hardware nennt nur eine Zahl
                version = str(data[1]) if data[1] else ""
            else:
                build = int.from_bytes(data[6:8], "big")
                version = f"{data[1:4].decode('ascii', 'replace').strip()} {data[4]:02X}.{data[5]:02X}" + (f".B{build:04X}" if build else "")
            if version.strip():
                found.append([PARTS[kind], version.strip()])
        return found

    @property
    def flashable(self) -> bool:
        """Das Gerät nennt selbst eine Funktion für Firmware-Updates."""
        return any(feature in self.features for feature in DFU)

    def battery(self) -> Battery | None:
        if self.old:
            return self._battery_register()
        for feature, function, parse in (
            (BATTERY_VOLTAGE, 0, parse_voltage), (BATTERY_UNIFIED, 1, parse_unified), (BATTERY_LEVEL, 0, parse_level),
            (BATTERY_ADC, 0, parse_adc),
        ):
            if feature in self.features:
                return parse(self.call(feature, function))
        return None

    # ---- HID++ 1.0 ----

    def register(self, address: int, params: bytes = b"") -> bytes:
        return self.channel.register(self.number, GET_REGISTER, address, params)

    def set_register(self, address: int, data: bytes) -> None:
        self.channel.register(self.number, SET_REGISTER, address, data)

    def _battery_register(self) -> Battery | None:
        for address, parse in ((0x0D, parse_charge_register), (0x07, parse_level_register)):
            try:
                return parse(self.register(address))
            except HidppError:
                continue
        return None

    # ---- Steuerung und Tastatur ----

    def set_host_mode(self, host: bool) -> None:
        """Host-Modus: die App steuert. Sonst gilt das Profil im Speicher des Geräts."""
        if ONBOARD in self.features:
            self.call(ONBOARD, 1, bytes([2 if host else 1]))

    def host_mode(self) -> bool:
        return ONBOARD in self.features and self.call(ONBOARD, 2)[0] == 2

    def onboard_profiles(self) -> list[int]:
        """Sektoren der eingeschalteten Profile. Ist der Speicher leer, gelten die Werksprofile im ROM."""
        for memory in (0, 1):
            found = []
            for index in range(8):
                entry = self.call(ONBOARD, 5, bytes([memory, 0, 0, index * 4]))
                sector = int.from_bytes(entry[:2], "big")
                if sector in (0, 0xFFFF):
                    break
                if entry[2]:
                    found.append(sector)
            if index:
                return found
        return []

    def onboard_profile(self) -> int:
        return int.from_bytes(self.call(ONBOARD, 4)[:2], "big")

    def set_onboard_profile(self, sector: int) -> None:
        self.call(ONBOARD, 3, sector.to_bytes(2, "big"))

    def report_rates(self) -> list[int]:
        mask = self.call(REPORT_RATE, 0)[0]
        return [ms for ms in range(1, 9) if mask >> (ms - 1) & 1]

    def report_rate(self) -> int:
        return self.call(REPORT_RATE, 1)[0]

    def set_report_rate(self, milliseconds: int) -> None:
        self.call(REPORT_RATE, 2, bytes([milliseconds]))

    def brightness_range(self) -> tuple[int, int]:
        info = self.call(BRIGHTNESS, 0)
        return int.from_bytes(info[4:6], "big"), int.from_bytes(info[:2], "big")

    def brightness(self) -> int:
        return int.from_bytes(self.call(BRIGHTNESS, 1)[:2], "big")

    def set_brightness(self, value: int) -> None:
        self.call(BRIGHTNESS, 2, value.to_bytes(2, "big"))

    def divert_g_keys(self, on: bool) -> None:
        self.call(G_KEYS, 2, bytes([on]))

    def light_m_key(self, layer: int) -> None:
        """Schaltet die LED von M1 (0) bis M3 (2) an, die anderen aus."""
        self.call(M_KEYS, 1, bytes([1 << layer]))

    def set_disabled_keys(self, usages: list[int]) -> None:
        """Tasten, die im Spielmodus der Tastatur gesperrt sind."""
        self.call(DISABLE_KEYS, 3)
        for start in range(0, len(usages), 16):
            self.call(DISABLE_KEYS, 1, bytes(usages[start : start + 16]))

    def host(self) -> tuple[int, int]:
        """(Anzahl der Verbindungen, aktuelle Verbindung ab 0)"""
        info = self.call(HOSTS, 0)
        return info[0], info[1]

    def switch_host(self, index: int) -> None:
        self.call(HOSTS, 1, bytes([index]), reply=False)


def parse_voltage(data: bytes) -> Battery:
    millivolt = int.from_bytes(data[:2], "big")
    external, state = bool(data[2] & 0x80), data[2] & 0x07
    full = external and state == 1
    return Battery(100 if full else percent_from_voltage(millivolt), external and state == 0, full, millivolt)


def parse_unified(data: bytes) -> Battery:
    percent = data[0] or {8: 90, 4: 50, 2: 20, 1: 5}.get(data[1], 0)
    return Battery(percent, data[2] in (1, 2), data[2] == 3)


def parse_level(data: bytes) -> Battery:
    """Verlässlich ist der Stand nur beim Entladen (0), sonst steht dort oft 0."""
    full = data[2] == 3
    return Battery(100 if full else data[0] if data[0] or not data[2] else None, data[2] in (1, 2, 4), full)


def parse_adc(data: bytes) -> Battery | None:
    """Headsets melden nur die Spannung. Ausgeschaltet antwortet der Empfänger ohne gültigen Wert."""
    if not data[2] & 1:
        raise Unreachable()
    millivolt = int.from_bytes(data[:2], "big")
    full = data[2] & 7 == 7
    return Battery(100 if full else percent_from_voltage(millivolt), bool(data[2] & 2) and not full, full, millivolt)


def parse_charge_register(data: bytes) -> Battery:
    state = data[2] & 0xF0
    return Battery(min(100, data[0]), state == 0x50, state == 0x90)


def parse_level_register(data: bytes) -> Battery:
    percent = {7: 90, 5: 50, 3: 20, 1: 5}.get(data[0], 0)
    return Battery(percent, data[1] & 0x21 == 0x21, data[1] & 0x22 == 0x22)


@dataclass(frozen=True)
class Paired:
    """Ein am Empfänger angemeldetes Gerät, auch wenn es gerade schläft."""

    number: int
    pid: int
    kind: str
    name: str


BOLT = 0xC548


def receiver_firmware(channel: Channel) -> str:
    try:
        number = channel.register(DIRECT, GET_REGISTER, 0xF1, b"\x01", timeout=0.5)
        build = channel.register(DIRECT, GET_REGISTER, 0xF1, b"\x02", timeout=0.5)
    except (HidppError, Unreachable):
        return ""
    return f"{number[1]:02X}.{number[2]:02X}.B{build[1:3].hex().upper()}"


def paired_devices(channel: Channel, receiver: int) -> list[Paired]:
    """Fragt den Empfänger nach seinen Geräten. Nötig, wenn der Kernel keine eigenen Knoten dafür anlegt."""
    found = []
    for number in range(1, 7):
        try:
            if receiver == BOLT:
                info = channel.register(DIRECT, GET_LONG_REGISTER, 0xB5, bytes([0x50 + number]), timeout=0.5)
                kind, pid = info[1] & 0x0F, info[3] << 8 | info[2]
                text = channel.register(DIRECT, GET_LONG_REGISTER, 0xB5, bytes([0x60 + number, 1]), timeout=0.5)
                name = text[3 : 3 + text[2]]
            else:
                info = channel.register(DIRECT, GET_LONG_REGISTER, 0xB5, bytes([0x1F + number]), timeout=0.5)
                kind, pid = info[7] & 0x0F, int.from_bytes(info[3:5], "big")
                text = channel.register(DIRECT, GET_LONG_REGISTER, 0xB5, bytes([0x3F + number]), timeout=0.5)
                name = text[2 : 2 + text[1]]
        except (HidppError, Unreachable):
            continue
        if pid:
            label = name.decode("ascii", "replace").strip("\0 ")
            found.append(Paired(number, pid, RECEIVER_KINDS.get(kind, "other"), label))
    return found
