"""Headsets über den Soundserver: erkennen, zuordnen und regeln."""

import os
import time

import pytest
from test_devices import wait

from desktopmanager.core import audio, beyer, demo, power
from desktopmanager.core.config import Config, History
from desktopmanager.core.hidpp import Battery
from desktopmanager.core.manager import Manager

HEADSET = "audio-beyerdynamic-mmx-150-wireless"


@pytest.fixture
def ton():
    messages = []
    manager = Manager(Config(), History(), scan=lambda: nodes, system=False, message=lambda *m: messages.append(m))
    nodes = []
    manager.audio = demo.DemoAudio(manager.config, manager._announce, manager.report)
    manager.start()

    def state(device_id):
        return next((s for s in manager.devices() if s["id"] == device_id), None)

    def send(device_id, key, value):
        messages.clear()
        manager.submit(device_id, key, value)
        return wait(lambda: messages)[0][2] or state(device_id)["settings"][key]

    yield manager, nodes, state, send
    manager.stop()


def test_bluetooth_headset(ton):
    manager, _, state, send = ton
    found = wait(lambda: state(HEADSET))
    assert found["name"] == "beyerdynamic MMX 150 wireless" and found["link"] == "bluetooth" and found["configurable"]
    assert found["settings"]["audio_volume"] == 62
    assert send(HEADSET, "audio_volume", 40) == 40 and manager.audio.orders[-1] == ("set-sink-volume", "bluez_output.1", "40%")
    assert send(HEADSET, "audio_mic_mute", True) is True and manager.audio.orders[-1] == ("set-source-mute", "bluez_input.1", "1")
    profile = next(c for c in found["caps"]["controls"] if c["key"] == "audio_profile")
    assert [text for _, text in profile["options"]] == ["Musik (AAC)", "Sprechen und Hören (mSBC)"]
    assert send(HEADSET, "audio_profile", 1) == 1 and manager.audio.orders[-1][-1] == "headset-head-unit"
    assert send(HEADSET, "audio_default", True) is True
    assert "Systemeinstellungen" in send(HEADSET, "audio_default", False)


def test_akku_und_ton_an_einem_geraet(ton):
    manager, _, state, _ = ton
    wait(lambda: state(HEADSET))
    manager.system = [power.SystemBattery("mmx", "MMX 150 wireless", "beyerdynamic", "headset", 71, False, True)]
    found = [s for s in manager.devices() if s["kind"] == "headset"]
    assert len(found) == 1 and found[0]["battery"]["percent"] == 71 and found[0]["settings"]["audio_volume"] == 62


def test_dongle_und_ton_an_einem_geraet(ton):
    manager, nodes, state, send = ton
    nodes.append(demo.beyer_node(demo.BeyerSim()))
    usb = {"device.vendor.id": "0x2e50", "device.product.id": "0x002f", "device.product.name": "MMX 200 wireless"}
    manager.audio.sound["sinks"] = [demo._sound("alsa_output.usb", "alsa_card.usb", "usb", **usb)]
    manager.audio.jobs.put(None)
    manager.rescan()
    found = wait(lambda: (s := state("beyerdynamic-002f")) and s["settings"] and s)
    assert "Bluetooth" in found["caps"]["note"] and len(manager.devices()) == 1
    assert send("beyerdynamic-002f", "audio_volume", 15) == 15


def test_klinke(ton):
    manager, _, state, send = ton
    wait(lambda: state(HEADSET))
    assert state("audio-klinke") is None
    manager.config.data["analog_headset"] = "beyerdynamic MMX 300 PRO"
    manager.audio.jobs.put(None)
    found = wait(lambda: state("audio-klinke"))
    assert found["name"] == "beyerdynamic MMX 300 PRO" and found["vendor"] == "beyerdynamic"
    assert send("audio-klinke", "audio_volume", 30) == 30 and manager.audio.orders[-1][1] == "alsa_output.pci"


def test_nur_headsets_zaehlen():
    def sink(name, vid, bus="usb", **more):
        return demo._sound(name, name, bus, **{"device.vendor.id": vid, "device.product.id": "0x1234", "device.product.name": name, **more})

    found = audio.find([sink("USB Audio", "0x0b05"), sink("ROG Delta S", "0x0b05"), sink("Bose QC", "0x05a7"), sink("Z407", "0x046d"),
                        sink("Corsair VOID Elite", "0x1b1c")], [], [], "")
    assert [h.name for h in found] == ["ASUS ROG Delta S", "Corsair VOID Elite"]


def test_mmx_100_am_funk_adapter(ton):
    """Namen und Kennung stammen von einem echten Adapter."""
    manager, nodes, state, send = ton
    nodes.append(demo.SimNode("/dev/hidraw13", 3, 0x2E50, 0x003C, "Jieli Technology Dongle MMX 100 wireless", "usb-1/input3",
                              port=demo.SimPort()))
    usb = {"device.vendor.id": "0x2e50", "device.product.id": "0x003c", "device.product.name": "Dongle MMX 100 wireless"}
    manager.audio.sound["sinks"] = [demo._sound("alsa_output.usb", "alsa_card.usb", "usb", **usb)]
    manager.audio.jobs.put(None)
    manager.rescan()
    found = wait(lambda: (s := state("beyerdynamic-003c")) and s["settings"] and s)
    assert found["name"] == "beyerdynamic MMX 100 wireless" and found["link"] == "radio" and len(manager.devices()) == 1
    assert "Akkustand" in found["caps"]["note"] and send("beyerdynamic-003c", "audio_volume", 15) == 15


def aussendung(level, rssi=-46, name="MMX 100 wireless", company="1012"):
    """Nach einer echten Aussendung, Adressen genullt"""
    data = [*bytes.fromhex("5b1200000022bb00000000"), level, *bytes.fromhex("0000d30100000060aea6c6adae1782")]
    entry = {"Name": name, "RSSI": rssi, "ManufacturerData": {company: {"type": "ay", "data": data}}}
    return {"org.bluez.Device1": {key: {"type": "?", "data": value} for key, value in entry.items()}}


def test_mmx_100_akku_aus_der_aussendung():
    def read(*entries):
        return beyer.advertised({"data": [dict(enumerate(entries))]}, "MMX 100 wireless")

    assert read() is None and read({"org.bluez.Adapter1": {}}) is None
    assert read(aussendung(20), aussendung(90, rssi=-80)) == Battery(20, False)  # das nähere von zweien
    assert read(aussendung(0x94)) == Battery(20, True) and read(aussendung(0xE4)) == Battery(100, True, full=True)
    assert read(aussendung(20, name="MMX 100 wireless(BLE)"), aussendung(20, company="76")) is None
    assert read(aussendung(0)) is None and read(aussendung(0x80)) is None and read(aussendung(120)) is None


class RealPort(demo.SimPort):
    """Mit Dateideskriptor wie ein echter Knoten: Dann schläft der Worker wirklich, statt nur kurz zu warten."""

    def __init__(self):
        super().__init__()
        self.ends = os.pipe()

    def fileno(self):
        return self.ends[0]


def test_mmx_100_worker_hoert_zu(ton, monkeypatch):
    _, nodes, state, _ = ton
    calls, level = [], [0x94]

    class Scan:
        def __init__(self, command, **_):
            calls.append(command)

        def terminate(self): ...
        def wait(self): ...

    monkeypatch.setattr(beyer.subprocess, "Popen", Scan)
    monkeypatch.setattr(beyer.power, "bluez_objects", lambda: {"data": [{"/x": aussendung(level[0])} if level[0] else {}]})
    monkeypatch.setattr(beyer.SenderWorker, "INTERVAL", 0.05)
    monkeypatch.setattr(beyer.SenderWorker, "STEP", 0.01)
    monkeypatch.setattr(beyer.SenderWorker, "SEARCH", 0.02)
    nodes.append(demo.SimNode("/dev/hidraw13", 3, 0x2E50, 0x003C, "Dongle MMX 100 wireless", "usb-1/input3", port=RealPort()))
    wait(lambda: (s := state("beyerdynamic-003c")) and s["battery"] and s["battery"]["percent"] == 20 and s["battery"]["charging"])
    assert state("beyerdynamic-003c")["battery"]["cable"] is True
    assert state("beyerdynamic-003c")["battery"]["cable_since"] is None  # steckte schon beim Start
    level[0] = 0x14
    wait(lambda: state("beyerdynamic-003c")["battery"]["cable"] is False)
    assert time.time() - state("beyerdynamic-003c")["battery"]["cable_since"] < 5
    level[0] = 0
    wait(lambda: state("beyerdynamic-003c")["battery"] is None)
    assert state("beyerdynamic-003c")["online"] and all(command[0] == "bluetoothctl" and command[-2:] == ["scan", "le"] for command in calls)


def test_mmx_100_rhythmus(ton, monkeypatch):
    manager, *_ = ton
    monkeypatch.setattr(beyer.SenderWorker, "STEP", 0.01)
    monkeypatch.setattr(beyer.subprocess, "Popen", lambda *_, **__: type("Scan", (), {"terminate": lambda s: None, "wait": lambda s: None})())
    other = {"org.bluez.Device1": {"Connected": {"type": "b", "data": True}, "Icon": {"type": "s", "data": "audio-headset"}}}
    reply = {"data": [{"/x": aussendung(20)}]}
    node = demo.SimNode("/dev/hidraw13", 3, 0x2E50, 0x003C, "Dongle MMX 100 wireless", "usb-1/input3")
    worker = beyer.SenderWorker(manager, node, lambda: reply)
    worker.last_search = 1000
    assert worker._search() == Battery(20, False) and worker.due() == 1030
    monkeypatch.setattr(worker, "watched", lambda _: True)
    assert worker.due() == 1004
    reply["data"][0]["/y"] = other  # Ton über Bluetooth: seltener suchen
    assert worker._search() and worker.due() == 1060
    other["org.bluez.Device1"]["Connected"]["data"] = False
    assert worker._search() and worker.due() == 1004
