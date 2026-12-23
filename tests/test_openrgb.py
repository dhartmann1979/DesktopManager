"""Licht über OpenRGB, gegen einen nachgebauten Server. Er folgt NetworkServer.cpp und RGBController.cpp (Stand a4d6ce2)."""

import dataclasses
import socket
import struct
import threading

import pytest
from test_devices import wait

from desktopmanager.core import asus as asus_driver
from desktopmanager.core import demo, openrgb
from desktopmanager.core.config import Config, History
from desktopmanager.core.hid import Collection, HidNode
from desktopmanager.core.manager import Manager

KEYBOARD = "corsair-1bc6"
EMPTY = 0xFFFFFFFF


def text(value):
    data = value.encode() + b"\0"
    return struct.pack("<H", len(data)) + data


def mode(name, flags, *, speed=(0, 0, 0), bright=(0, 0, 0), limits=(0, 0), color_mode=0, colors=()):
    return {"name": name, "flags": flags, "speed": list(speed), "bright": list(bright), "limits": limits, "color_mode": color_mode,
            "colors": list(colors)}


def zone(count, matrix=None, flags=0):
    return {"count": count, "matrix": matrix, "flags": flags}


def device(kind, name, vendor, location, modes, zones, flags=1):
    size = sum(min(z["count"], 1) if z["flags"] & 1 else z["count"] for z in zones)
    return {"kind": kind, "name": name, "vendor": vendor, "location": location, "modes": modes, "active": 0, "zones": zones,
            "colors": [0] * size, "flags": flags}


def keyboard():
    return device(5, "Corsair K70 RGB PRO", "Corsair", "HID: /dev/hidraw7", [
        mode("Direct", 1 << 5, color_mode=1),
        mode("Rainbow Wave", 1 << 0 | 1 << 4 | 1 << 1, speed=(200, 10, 105), bright=(0, 4, 4)),
        mode("Breathing", 1 << 6 | 1 << 7 | 1 << 9, limits=(1, 2), color_mode=2, colors=[0x0000FF, 0x00FF00]),
    ], [zone(4, [[0, 1, EMPTY], [2, EMPTY, 3]]), zone(3), zone(9, flags=1)])


class Server:
    def __init__(self, devices, version=6):
        self.devices, self.version = devices, version
        self.packets = []
        self.listener = socket.create_server(("127.0.0.1", 0))
        self.address = self.listener.getsockname()
        self.link = None
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        while True:
            try:
                self.link, _ = self.listener.accept()
            except OSError:
                return
            try:
                self._serve(self.link)
            except (OSError, EOFError):
                pass

    def _exactly(self, link, size):
        data = b""
        while len(data) < size:
            part = link.recv(size - len(data))
            if not part:
                raise EOFError
            data += part
        return data

    def reply(self, index, packet, data=b""):
        self.link.sendall(struct.pack("<4sIII", b"ORGB", index, packet, len(data)) + data)

    def _serve(self, link):
        client = 0
        while True:
            magic, index, packet, size = struct.unpack("<4sIII", self._exactly(link, 16))
            data = self._exactly(link, size)
            assert magic == b"ORGB"
            self.packets.append((packet, index, data))
            if packet == 40:
                client = min(self.version, struct.unpack("<I", data)[0])
                self.reply(0, 40, struct.pack("<I", self.version))
            elif packet == 0:
                self.reply(0, 0, struct.pack("<I", len(self.devices)))
            elif packet == 1 and index < len(self.devices):
                asked = struct.unpack("<I", data)[0] if size == 4 else 0
                body = self.describe(self.devices[index], asked)
                self.reply(index, 1, struct.pack("<I", len(body) + 4) + body)
            elif packet == 1050 and struct.unpack("<I", data[:4])[0] == size:
                count = struct.unpack("<H", data[4:6])[0]
                if count <= len(self.devices[index]["colors"]):
                    self.devices[index]["colors"][:count] = struct.unpack(f"<{count}I", data[6:])
            elif packet == 1101 and struct.unpack("<I", data[:4])[0] == size:
                self.update_mode(self.devices[index], data[4:], client)

    def describe(self, d, version):
        out = struct.pack("<I", d["kind"]) + text(d["name"]) + (text(d["vendor"]) if version >= 1 else b"")
        out += text("Beschreibung") + text("1.0") + text("geheim") + text(d["location"])
        out += struct.pack("<HI", len(d["modes"]), d["active"]) + b"".join(self.pack_mode(m, version) for m in d["modes"])
        out += struct.pack("<H", len(d["zones"]))
        for z in d["zones"]:
            count = min(z["count"], 1) if z["flags"] & 1 and version < 5 else z["count"]
            out += text("Zone") + struct.pack("<4I", 2 if z["matrix"] else 1, count, count, count)
            if z["matrix"]:
                cells = [c for row in z["matrix"] for c in row]
                out += struct.pack(f"<HII{len(cells)}I", 8 + 4 * len(cells), len(z["matrix"]), len(z["matrix"][0]), *cells)
            else:
                out += struct.pack("<H", 0)
            if version >= 4:
                out += struct.pack("<H", 1) + text("Teil") + struct.pack("<3I", 1, 0, z["count"])
            if version >= 5:
                out += struct.pack("<I", z["flags"])
        out += struct.pack("<H", len(d["colors"])) + b"".join(text(f"LED {i}") + struct.pack("<I", 0) for i in range(len(d["colors"])))
        out += struct.pack(f"<H{len(d['colors'])}I", len(d["colors"]), *d["colors"])
        if version >= 5:
            out += struct.pack("<H", 1) + text("A") + struct.pack("<I", d["flags"])
        return out

    @staticmethod
    def pack_mode(m, version):
        bright = version >= 3
        numbers = [77, m["flags"], *m["speed"][:2], *(m["bright"][:2] if bright else ()), *m["limits"], m["speed"][2],
                   *(m["bright"][2:] if bright else ()), 0, m["color_mode"]]
        return text(m["name"]) + struct.pack(f"<{len(numbers)}IH{len(m['colors'])}I", *numbers, len(m["colors"]), *m["colors"])

    def update_mode(self, d, data, version):
        place = struct.unpack("<I", data[:4])[0]
        target = d["modes"][place]
        length = struct.unpack("<H", data[4:6])[0]
        assert data[6 : 6 + length] == target["name"].encode() + b"\0"
        rest = data[6 + length :]
        count = 12 if version >= 3 else 9
        numbers = struct.unpack(f"<{count}I", rest[: 4 * count])
        amount = struct.unpack("<H", rest[4 * count : 4 * count + 2])[0]
        colors = list(struct.unpack(f"<{amount}I", rest[4 * count + 2 :]))
        speed = numbers[8] if version >= 3 else numbers[6]
        low, high = sorted(target["speed"][:2])
        allowed = {1: 1 << 5, 2: 1 << 6, 3: 1 << 7}.get(numbers[-1], 0)
        if (target["flags"] & 1 and not low <= speed <= high) or (target["flags"] & (7 << 5) and not target["flags"] & allowed) or (
                target["flags"] & 1 << 6 and not target["limits"][0] <= amount <= target["limits"][1]):
            return
        target.update(color_mode=numbers[-1], colors=colors)
        target["speed"][2] = speed
        if version >= 3:
            target["bright"][2] = numbers[9]
        d["active"] = place


def node(vid, pid, path):
    return HidNode(path, 3, vid, pid, "", "usb-1/input0", collections=(Collection(1, 6),))


@pytest.fixture
def run(monkeypatch):
    monkeypatch.setattr(openrgb, "RETRY", 0.1)
    monkeypatch.setattr(openrgb, "WATCH", 0.1)
    managers = []

    def start(server, *nodes):
        messages = []
        manager = Manager(Config(), History(), scan=lambda: list(nodes), system=False, message=lambda *m: messages.append(m))
        manager.openrgb = openrgb.OpenRGB(manager._announce, manager.report, lambda: bool(manager.watched), server.address)
        manager.start()
        managers.append(manager)

        def state(device_id=KEYBOARD):
            return next((s for s in manager.devices() if s["id"] == device_id), None)

        def send(key, value, device_id=KEYBOARD):
            messages.clear()
            manager.submit(device_id, key, value)
            return wait(lambda: messages)[0][2] or state(device_id)["settings"].get(key)

        return manager, state, send

    yield start
    for manager in managers:
        manager.stop()


@pytest.mark.parametrize("version", [1, 3, 4, 5, 6])
def test_einstellen_in_jeder_fassung(run, version):
    server = Server([keyboard()], version)
    real = server.devices[0]
    _, state, send = run(server, node(0x1B1C, 0x1BC6, "/dev/hidraw7"))
    found = wait(lambda: (s := state()) and s["configurable"] and s)
    assert found["vendor"] == "corsair" and found["kind"] == "keyboard"
    assert found["caps"]["controls"][0]["options"] == [[0, "Direkt"], [1, "Regenbogenwelle"], [2, "Atmen"]]
    assert found["caps"]["leds"] == {"kind": "matrix", "fps": 20, "size": [3.0, 4.0], "list": [
        [0, 0.5, 0.5], [1, 1.5, 0.5], [2, 0.5, 1.5], [3, 2.5, 1.5], [4, 0.5, 2.5], [5, 1.5, 2.5], [6, 2.5, 2.5], [7, 0.5, 3.5]]}
    assert send("rgb_color", "#ff8000") == "#ff8000" and real["colors"] == [0x0080FF] * 8
    assert send("rgb_mode", 1) == 1 and real["active"] == 1
    assert state()["settings"]["rgb_speed"] == 50
    assert send("rgb_speed", 100) == 100 and real["modes"][1]["speed"][2] == 10
    if version >= 3:
        assert send("rgb_brightness", 50) == 50 and real["modes"][1]["bright"][2] == 2
    assert send("rgb_mode", 2) == 2
    assert send("rgb_color_2", "#0000ff") == "#0000ff" and real["modes"][2]["colors"] == [0x0000FF, 0xFF0000]
    assert send("rgb_color", "random") == "random" and real["modes"][2]["color_mode"] == 3
    assert "nicht" in send("rgb_speed", 5)  # diesen Regler hat der Effekt nicht
    assert 1102 not in {packet for packet, *_ in server.packets}


def test_lichtstudio(run):
    server = Server([keyboard()])
    real = server.devices[0]
    real["active"], real["colors"] = 1, [5] * 8
    manager, state, _ = run(server, node(0x1B1C, 0x1BC6, "/dev/hidraw7"))
    wait(lambda: state(KEYBOARD) and state(KEYBOARD)["configurable"])
    key = manager._light_keys[KEYBOARD]
    manager.openrgb.show_frame(key, {0: (255, 0, 0), 7: (0, 0, 255), 99: (1, 1, 1)})
    wait(lambda: real["colors"] == [0xFF, 0, 0, 0, 0, 0, 0, 0xFF0000])
    assert real["active"] == 0
    manager.openrgb.show_frame(key, None)
    wait(lambda: real["active"] == 1 and real["colors"] == [5] * 8)
    manager.openrgb.show_frame(key, {0: (1, 2, 3)})
    wait(lambda: real["active"] == 0)
    manager.stop()
    assert real["active"] == 1  # beim Beenden bekommt das Gerät sein Licht zurück


def test_kein_bild_wenn_jedes_gespeichert_wuerde(run):
    saved = device(6, "Roccat Test", "Roccat", "", [mode("Static", 1 << 5 | 1 << 9, color_mode=1)], [zone(2)])
    _, state, _ = run(Server([saved]))
    assert "leds" not in wait(lambda: state("openrgb-roccat-test"))["caps"]


def test_aenderungen_in_openrgb(run):
    server = Server([keyboard()])
    manager, state, _ = run(server, node(0x1B1C, 0x1BC6, "/dev/hidraw7"))
    wait(lambda: state(KEYBOARD) and state(KEYBOARD)["configurable"])
    manager.watched = "*"
    server.devices[0]["active"] = 1
    wait(lambda: state(KEYBOARD)["settings"]["rgb_mode"] == 1)
    server.devices.append(device(7, "Roccat Sense AIMO XXL", "Roccat", "", [mode("Direct", 1 << 5, color_mode=1)], [zone(2)]))
    server.reply(0, 100)
    assert wait(lambda: state("openrgb-roccat-sense-aimo-xxl"))["kind"] == "mousemat"


def test_server_weg_und_wieder_da(run):
    server = Server([keyboard()])
    _, state, _ = run(server, node(0x1B1C, 0x1BC6, "/dev/hidraw7"))

    def ready():
        return state(KEYBOARD) and state(KEYBOARD)["configurable"]

    wait(ready)
    server.devices.clear()
    server.link.shutdown(socket.SHUT_RDWR)
    wait(lambda: not ready())
    server.devices.append(keyboard())

    def poke():
        try:
            server.reply(0, 100)
        except OSError:
            pass  # noch nicht wieder verbunden
        return ready()

    wait(poke)


def test_nur_passende_geraete(run):
    lamp = [mode("Direct", 1 << 5, color_mode=1)]
    port = demo.AsusSim(asus_driver.find(0x1A68, ""))
    asus = dataclasses.replace(demo.asus_node(port), path="/dev/hidraw8")
    server = Server([
        device(0, "ASUS ROG Mainboard", "ASUS", "", lamp, [zone(1)]),
        device(6, "Mauszauber 3000", "Unbekannt", "", lamp, [zone(1)]),
        device(6, "Corsair M65", "Corsair", "", lamp, [zone(1)], flags=1 << 3),  # in OpenRGB versteckt
        device(6, "Corsair M55", "Corsair", "HID: /dev/hidraw99", lamp, [zone(1)]),  # Knoten nicht mehr da
        device(6, "ASUS ROG Keris Wireless Aimpoint", "ASUS", "HID: /dev/hidraw8", lamp, [zone(3)]),
        device(6, "ROG Keris Wireless Aimpoint", "ASUS", "", lamp, [zone(3)]),  # ohne Knoten, nur am Namen zu erkennen
        device(6, "Razer Viper", "Razer", "", lamp, [zone(1)]),
    ])
    manager, state, _ = run(server, asus)
    wait(lambda: state("openrgb-razer-viper"))
    wait(lambda: state("asus-rog-keris-wireless-aimpoint")["configurable"])
    assert sorted(s["id"] for s in manager.devices()) == ["asus-rog-keris-wireless-aimpoint", "openrgb-razer-viper"]
    assert not any(c["key"].startswith("rgb_") for c in state("asus-rog-keris-wireless-aimpoint")["caps"]["controls"])


def test_kaputte_antworten():
    server = Server([])
    body = server.describe(keyboard(), 5)
    whole = struct.pack("<I", len(body) + 4) + body
    assert openrgb.Light.read(0, whole, 5).name == "Corsair K70 RGB PRO"
    for size in range(4, len(whole)):  # an jeder Stelle abgeschnitten
        with pytest.raises(openrgb.Unreadable):
            openrgb.Light.read(0, struct.pack("<I", size) + whole[4:size], 5)
