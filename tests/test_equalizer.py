"""Equalizer auf dem Rechner: Rechnung, Einstellungen des Filters und sein Weg durch die App."""

import json
import math
import subprocess

import pytest
from test_audio import HEADSET, ton  # noqa: F401
from test_devices import wait

from desktopmanager.core import audio, demo, equalizer
from desktopmanager.core.config import Config
from desktopmanager.core.workers import PanelError


def test_nichts_uebersteuert():
    assert equalizer.headroom([0] * 10) == 1 and equalizer.headroom([-6] * 10) == 1
    assert equalizer.headroom([0] * 5 + [6] + [0] * 4) == pytest.approx(10 ** (-6 / 20), abs=0.01)
    assert equalizer.headroom([12] * 10) < 10 ** (-12 / 20)  # Nachbarn addieren sich


def test_beschaedigte_werte_werden_neutral():
    assert equalizer.clean(None) == [0] * 10 and equalizer.clean("x") == [0] * 10
    assert equalizer.clean([3, "a", math.nan, 99, -99]) == [3, 0, 0, 12, -12, 0, 0, 0, 0, 0]


def test_klangbilder_passen_in_den_bereich():
    for name, _, points in equalizer.PRESETS:
        assert [hz for hz, _ in points] == sorted({hz for hz, _ in points}), name
        assert all(abs(gain) <= equalizer.RANGE for _, gain in points), name


def test_einstellungen_des_filters():
    text = json.loads(equalizer.config("a.b", "Mein „Titel“", "alsa.usb", ["FL", "FR"], [1.5] + [0.0] * 9))
    chain = text["context.modules"][-1]["args"]
    assert chain["capture.props"]["filter.smart"] is True and chain["capture.props"]["filter.smart.target"] == {"node.name": "alsa.usb"}
    nodes = chain["filter.graph"]["nodes"]
    assert [n["control"]["Freq"] for n in nodes[1:]] == list(equalizer.BANDS) and nodes[1]["control"]["Gain"] == 1.5
    assert [(link["output"], link["input"]) for link in chain["filter.graph"]["links"]][0] == ("pre:Out", "b0:In") and len(nodes) == 11


@pytest.mark.parametrize(("server", "text", "able"), [
    ("PulseAudio (on PipeWire 1.6.12)", "wireplumber\nCompiled with libwireplumber 0.5.21\nLinked with libwireplumber 0.5.21", True),
    ("PulseAudio (on PipeWire 1.0.5)", "Linked with libwireplumber 0.4.17", False), ("pulseaudio", "Linked with libwireplumber 0.5.21", False),
    ("PulseAudio (on PipeWire 1.6.12)", "", False)])
def test_wo_es_geht(monkeypatch, server, text, able):
    monkeypatch.setattr(equalizer.shutil, "which", lambda name: name)
    monkeypatch.setattr(equalizer.subprocess, "run", lambda *_, **__: subprocess.CompletedProcess([], 0, text, ""))
    assert equalizer.supported(server) is able


class Programm:
    """Steht für ``pipewire`` und ``pw-cli``"""

    def __init__(self, monkeypatch):
        self.calls, self.dead = [], False
        monkeypatch.setattr(equalizer.subprocess, "Popen", self.popen)
        monkeypatch.setattr(equalizer.subprocess, "run", self.run)

    def popen(self, command, **_):
        self.calls.append(command)
        return self

    def poll(self):
        return 1 if self.dead else None

    def terminate(self):
        self.calls.append("ende")

    def wait(self, timeout=None): ...

    def run(self, command, **_):
        if command[1] == "ls":
            return subprocess.CompletedProcess(command, 0, 'node.name = "desktopmanager.eq.mmx"', "")
        self.calls.append(command)
        return subprocess.CompletedProcess(command, 0, b"", b"")


def test_filter_startet_einmal_und_aendert_dann_live(monkeypatch, tmp_path):
    programm = Programm(monkeypatch)
    running = equalizer.Filter(tmp_path / "neu", "mmx", "Titel", "alsa.usb", ["FL", "FR"])
    running.show([0.0] * 10)
    running.show([0.0] * 10)
    assert len(programm.calls) == 1 and programm.calls[0][-3:-1] == ["pipewire", "-c"]
    running.show([-3.0] + [0.0] * 9)
    values = json.loads(programm.calls[1][-1])["params"]
    assert programm.calls[1][:3] == ["pw-cli", "s", "desktopmanager.eq.mmx"] and values[:4] == ["pre:Mult", 1.0, "b0:Gain", -3.0]
    programm.dead = True
    with pytest.raises(PanelError):  # stürzt er gleich wieder ab, wird nicht pausenlos neu gestartet
        running.show([0.0] * 10)
    assert len(programm.calls) == 2


def test_kurve_durch_die_app(ton):  # noqa: F811
    manager, _, state, send = ton
    found = wait(lambda: state(HEADSET))
    assert found["settings"]["audio_eq"] is False and not manager.audio.filters and found["caps"]["eq_note"] == ""
    curve = [6, 5.5, 4, 1.5, 0, 0, 0, 0, 0, -20]
    assert send(HEADSET, "audio_eq_curve", curve)[-2:] == [0, -12]
    running = manager.audio.filters["bluez_output.1"]
    assert running.shown == [6, 5.5, 4, 1.5, 0, 0, 0, 0, 0, -12] and state(HEADSET)["settings"]["audio_eq"] is True
    stored = json.loads(manager.config.path.read_text())["equalizer"]["headsets"]["beyerdynamic-mmx-150-wireless"]
    assert stored == {"on": True, "gains": running.shown}
    assert send(HEADSET, "audio_eq", False) is False and running.stopped and not manager.audio.filters
    assert send(HEADSET, "audio_eq", True) is True and manager.audio.filters["bluez_output.1"].shown == stored["gains"]
    running = manager.audio.filters["bluez_output.1"]
    manager.audio.sound["sinks"].pop(0)  # Headset weg
    manager.audio.jobs.put(None)
    wait(lambda: running.stopped)


def test_beim_ziehen_wird_nicht_gespeichert(ton, monkeypatch):  # noqa: F811
    manager, _, state, _ = ton
    wait(lambda: state(HEADSET))
    saves = []
    monkeypatch.setattr(manager.config, "save", lambda: saves.append(1))
    manager.submit(HEADSET, "audio_eq_curve", [1] * 10, live=True)
    wait(lambda: manager.audio.filters and next(iter(manager.audio.filters.values())).shown == [1] * 10)
    assert not saves
    manager.submit(HEADSET, "audio_eq_curve", [2] * 10)
    wait(lambda: saves)


def test_filter_fehler_steht_am_geraet(ton, monkeypatch):  # noqa: F811
    manager, _, state, send = ton
    wait(lambda: state(HEADSET))

    def kaputt(*_):
        raise PanelError(equalizer.FAILED)


    monkeypatch.setattr(demo.DemoFilter, "show", kaputt)
    assert send(HEADSET, "audio_eq", True) == equalizer.FAILED and state(HEADSET)["caps"]["eq_note"] == equalizer.FAILED


def test_ohne_neues_wireplumber(ton):  # noqa: F811
    manager, _, state, _ = ton
    wait(lambda: state(HEADSET))
    manager.audio.server, manager.audio._supported = None, lambda server: False
    manager.audio.jobs.put(None)
    found = wait(lambda: (s := state(HEADSET)) and s["caps"]["eq_note"] and s)
    assert found["caps"]["eq_note"] == equalizer.OLD and not any(c["key"].startswith("audio_eq") for c in found["caps"]["controls"])


def test_ende_haelt_den_filter_an(ton):  # noqa: F811
    manager, _, state, send = ton
    wait(lambda: state(HEADSET))
    send(HEADSET, "audio_eq", True)
    running = manager.audio.filters["bluez_output.1"]
    manager.audio.stop()
    assert running.stopped


def test_kaputte_einstellungsdatei(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"equalizer": {"headsets": {"a": 5}, "curves": []}}))
    config = Config(path)
    assert config.data["equalizer"] == {"headsets": {"a": 5}, "curves": {}}
    assert audio.Audio(config, None, None)._stored("a") == {"on": False, "gains": [0] * 10}
