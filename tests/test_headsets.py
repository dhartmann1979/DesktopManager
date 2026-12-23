"""Headsets über HeadsetControl: Regler, Merken, ausgeschaltet und fehlendes Programm."""

import json

import pytest
from test_devices import start, wait  # noqa: F401

from desktopmanager.core import audio, demo, headsets, hidpp
from desktopmanager.core.hid import VID_LOGITECH, Collection
from desktopmanager.core.workers import PanelError

NOVA = "steelseries-2202"


@pytest.fixture
def programm(monkeypatch):
    sim = demo.HeadsetControlSim()
    monkeypatch.setattr(headsets, "call", sim)
    monkeypatch.setattr(headsets, "installed", lambda: True)
    monkeypatch.setattr(headsets.HeadsetWorker, "INTERVAL", 0.2)
    monkeypatch.setattr(headsets.HeadsetWorker, "RETRY", 0.2)
    return sim


def test_regler(start, programm):  # noqa: F811
    _, state, ready, send = start(demo.headset_node(), demo.headset_node(path="/dev/demo12b", interface=5))
    found = ready(NOVA)
    assert found["name"] == "SteelSeries Arctis Nova 7" and found["link"] == "radio" and found["battery"]["percent"] == 75
    assert found["settings"]["CAP_SIDETONE"] == 64 and found["settings"]["preset"] == 1 and found["settings"]["CAP_NOISE_FILTER"] == 2
    assert send(NOVA, "CAP_SIDETONE", 20)["CAP_SIDETONE"] == 20 and programm.orders[-1] == ("--sidetone", "20")
    assert send(NOVA, "CAP_LIGHTS", False)["CAP_LIGHTS"] is False and programm.orders[-1] == ("--light", "0")
    assert send(NOVA, "CAP_LIGHT_COLOR", "#ff0010")["CAP_LIGHT_COLOR"] == "#ff0010" and programm.orders[-1] == ("--light-color", "ff0010")
    assert send(NOVA, "curve", [5, 0.6, -30])["curve"] == [5, 0.5, -10] and programm.orders[-1] == ("--equalizer", "5,0.5,-10")
    assert "3 Werte" in send(NOVA, "curve", [1, 2])
    programm.refuse = True
    assert "eingeschaltet" in send(NOVA, "CAP_INACTIVE_TIME", 10) and state(NOVA)["settings"]["CAP_INACTIVE_TIME"] == 30
    programm.device["sidetone"]["level"] = 100  # am Gerät geändert
    wait(lambda: state(NOVA)["settings"]["CAP_SIDETONE"] == 100)


def test_jeder_regler_nimmt_jeden_wert(programm):
    headset = headsets.Headset(demo.SimPort(), {}, headsets.STEELSERIES, 0x2202)
    headset.start()
    for control in headset.controls:
        values = {"switch": [True, False], "color": ["#123456"], "choice": [o[0] for o in control.options],
                  "range": [control.min, control.max], "curve": [[control.min] * 3, [control.max] * 3]}[control.type]
        for value in values:
            control.write(control.clean(value))
            assert control.read() == value, control.key


def test_mehrere_headsets(programm):
    programm.others = [programm.device | {"id_product": "0x12ad"}]
    headset = headsets.Headset(demo.SimPort(), {}, headsets.STEELSERIES, 0x2202)
    headset.start()
    headset.controls[0].write(1)
    assert programm.orders[-1][:2] == ("-d", "1038:2202")


def test_ausgeschaltet(start, programm):  # noqa: F811
    programm.battery = {"status": "BATTERY_UNAVAILABLE", "level": -1}
    _, state, ready, _ = start(demo.headset_node())
    wait(lambda: state(NOVA) and not state(NOVA)["online"])
    programm.battery = {"status": "BATTERY_CHARGING", "level": 40}
    assert ready(NOVA)["battery"]["charging"]
    programm.battery = {"status": "BATTERY_UNAVAILABLE", "level": -1}
    wait(lambda: not state(NOVA)["online"])


def test_programm_fehlt_und_kommt_dazu(start, programm, monkeypatch):  # noqa: F811
    monkeypatch.setattr(headsets, "installed", lambda: False)
    _, state, ready, _ = start(demo.headset_node())
    found = wait(lambda: (s := state(NOVA)) and s["error"] and s)
    assert "AUR" in found["error"] and found["online"] and not found["configurable"]
    monkeypatch.setattr(headsets, "installed", lambda: True)
    assert ready(NOVA)["error"] == ""


def test_programm_kennt_das_headset_nicht(start, programm):  # noqa: F811
    programm.device["id_product"] = "0x0001"
    _, state, _, _ = start(demo.headset_node())
    assert wait(lambda: (s := state(NOVA)) and s["error"] == headsets.UNKNOWN and s["online"])


def test_tonregler_haengen_am_selben_geraet(start, programm):  # noqa: F811
    _, state, ready, _ = start(demo.headset_node())
    ready(NOVA)
    devices = {NOVA: state(NOVA)}
    usb = {"device.vendor.id": "0x1038", "device.product.id": "0x2202", "device.product.name": "SteelSeries Arctis Nova 7"}
    owners = audio.merge(devices, audio.find([demo._sound("s", "c", "usb", **usb)], [], [], ""), lambda s: s["name"])
    assert list(owners) == [NOVA] and {"CAP_SIDETONE", "audio_volume"} <= set(devices[NOVA]["settings"])


def test_name_aus_dem_geraet_und_logitech():
    node = demo.headset_node(0x0A14, vid=headsets.CORSAIR, name="Corsair CORSAIR VOID Wireless Gaming Dongle")
    assert headsets.worker_for(None, node, [node]).devices["corsair-0a14"]["name"] == "CORSAIR VOID Wireless"
    old = demo.headset_node(0x0A66, vid=VID_LOGITECH, name="Logitech G533")
    assert headsets.served(old, [old])
    channel = Collection(0xFF43, 0x202, frozenset({hidpp.LONG}), frozenset({hidpp.LONG}))
    new = demo.SimNode("/dev/n", 3, VID_LOGITECH, 0x0AB5, "G733", "/dev/n/input3", collections=(channel,))
    assert not headsets.served(new, [new])


def test_aufruf(tmp_path, monkeypatch):
    tool = tmp_path / "headsetcontrol"
    tool.write_text('#!/bin/sh\n[ "$1" = "-s" ] && { echo "out of range" >&2; exit 1; }\necho \'' + json.dumps({"devices": []}) + "'\nexit 1\n")
    tool.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    assert headsets.installed() and headsets.call() == {"devices": []}
    with pytest.raises(PanelError, match="out of range"):
        headsets.call("-s", "500")
    monkeypatch.setenv("PATH", "/nichts")
    assert not headsets.installed()
    with pytest.raises(PanelError, match="antwortet nicht"):
        headsets.call()
