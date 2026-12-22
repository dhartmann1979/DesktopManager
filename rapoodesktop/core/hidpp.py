"""HID++ 2.0 – das Protokoll der Logitech-Geräte, hier für die G915-Familie.

Ein Kanal ist ein hidraw-Knoten: das Gerät selbst (Kabel, Bluetooth) oder ein Empfänger, hinter dem mehrere
Geräte sitzen können. Alle Nachrichten sind 20 Byte lang (Report 0x11); das verstehen alle drei Wege.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from itertools import pairwise

SHORT, LONG = 0x10, 0x11
DIRECT = 0xFF
CONNECTION = 0x41  # Meldung des Empfängers: Gerät verbunden oder getrennt
SOFTWARE_ID = 0x0A  # Kernel nutzt 0x01, Solaar 0x0B

NAME = 0x0005
FIRMWARE = 0x0003
BATTERY_LEVEL = 0x1000
BATTERY_VOLTAGE = 0x1001
BATTERY_UNIFIED = 0x1004
HOSTS = 0x1814
WIRELESS_STATUS = 0x1D4B
DISABLE_KEYS = 0x4522
G_KEYS = 0x8010
M_KEYS = 0x8020
MR_KEY = 0x8030
BRIGHTNESS = 0x8040
REPORT_RATE = 0x8060
RGB_EFFECTS = 0x8071
PER_KEY = 0x8081
ONBOARD = 0x8100
FEATURES = (
    NAME, FIRMWARE, BATTERY_LEVEL, BATTERY_VOLTAGE, BATTERY_UNIFIED, HOSTS, WIRELESS_STATUS, DISABLE_KEYS, G_KEYS,
    M_KEYS, MR_KEY, BRIGHTNESS, REPORT_RATE, RGB_EFFECTS, PER_KEY, ONBOARD,
)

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


class HidppError(Exception):
    def __init__(self, code: int):
        super().__init__(f"Die Tastatur lehnt das ab: {ERRORS.get(code, f'Fehler {code}')}.")
        self.code = code


class Unreachable(Exception):
    """Das Gerät ist aus, schläft oder ist außer Reichweite."""

    def __init__(self):
        super().__init__("Die Tastatur ist nicht erreichbar. Drücke eine Taste und versuche es noch einmal.")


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
        self.pump(0)  # Liegengebliebenes zuerst abholen
        head = bytes([index, function << 4 | SOFTWARE_ID])
        self.port.write((bytes([LONG, device]) + head + params).ljust(20, b"\0"))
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
                if raw[2] == 0x8F and raw[3:5] == head:  # Fehler vom Empfänger: Gerät nicht verbunden
                    raise Unreachable()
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
    percent: int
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
    """Ein HID++-2.0-Gerät auf einem Kanal."""

    def __init__(self, channel: Channel, number: int):
        self.channel = channel
        self.number = number
        self.features: dict[int, int] = {}

    def ping(self) -> bool:
        try:
            self.channel.request(self.number, 0, 1, b"\0\0\x5a", timeout=0.6)
            return True
        except HidppError:
            return True
        except Unreachable:
            return False

    def discover(self) -> None:
        found = {}
        for feature in FEATURES:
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
        return {0: "keyboard", 3: "mouse"}.get(self.call(NAME, 2)[0], "other")

    def firmware(self) -> str:
        for entity in range(self.call(FIRMWARE, 0)[0]):
            data = self.call(FIRMWARE, 1, bytes([entity]))
            if data[0] & 0x0F == 0:
                return f"{data[1:4].decode('ascii', 'replace').strip()} {data[4]:02X}.{data[5]:02X}"
        return ""

    def battery(self) -> Battery | None:
        for feature, function, parse in (
            (BATTERY_VOLTAGE, 0, parse_voltage), (BATTERY_UNIFIED, 1, parse_unified), (BATTERY_LEVEL, 0, parse_level),
        ):
            if feature in self.features:
                return parse(self.call(feature, function))
        return None

    # ---- Tastatur ----

    def set_host_mode(self, host: bool) -> None:
        """Host-Modus: die App steuert. Sonst gilt das Profil im Speicher der Tastatur."""
        if ONBOARD in self.features:
            self.call(ONBOARD, 1, bytes([2 if host else 1]))

    def host_mode(self) -> bool:
        return ONBOARD in self.features and self.call(ONBOARD, 2)[0] == 2

    def onboard_profiles(self) -> list[int]:
        """Sektoren der eingeschalteten Profile im Tastaturspeicher."""
        found = []
        for index in range(8):
            entry = self.call(ONBOARD, 5, bytes([0, 0, 0, index * 4]))
            sector = int.from_bytes(entry[:2], "big")
            if sector in (0, 0xFFFF):
                break
            if entry[2]:
                found.append(sector)
        return found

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
    return Battery(data[0], data[2] in (1, 2, 4), data[2] == 3)
