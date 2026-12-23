import errno
import os
import signal
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from desktopmanager.core import rapoo, selftest
from desktopmanager.core.demo import RapooSim, rapoo_node
from desktopmanager.core.hid import HidError, HidrawPort, parse_descriptor
from desktopmanager.core.workers import RapooWorker

RADIO, CABLE, VT7_MAX = 0x1225, 0x4425, 0x1416


class FakeManager:
    def __init__(self, watched=""):
        self.watched, self.watched_at, self.messages, self.states = watched, float("inf"), [], []
        self.history = SimpleNamespace(folder=Path(tempfile.mkdtemp()))
        self.config = SimpleNamespace(device=lambda _id: {})

    def update(self, worker, state):
        self.states.append(state)

    def report(self, device_id, key, text):
        self.messages.append((key, text))

    def backup(self, device_id, settings): ...

    def changed_by(self, worker, device_id): ...


def worker(pid=RADIO, **sim):
    model = rapoo.find_model(pid)
    port = RapooSim(n54=model.dialect is rapoo.N54, generation_b=model.dialect is rapoo.GEN_B, **sim)
    port.idle = lambda: None  # Meldungen schickt hier nur der Test
    it = RapooWorker(FakeManager(), rapoo_node(port, pid=pid), model)
    it.port = port
    it.start_device()
    it.mouse._sleep = lambda _: None
    return it, port


def state(it):
    return it.devices[it.id]


def send(it, key, value):
    it.manager.messages.clear()
    it.submit(it.id, key, value)
    it._run_jobs()
    return it.manager.messages[-1][1]


def reject(port):
    """Der Empfänger weist jeden Befehl ab, wie bei einer Maus, die seit Stunden schläft."""
    def frame(data):
        port.frames.append(data)
        port.busy = 0
        port._reply(b"\0" + data[1:4])
    port._frame, original = frame, port._frame
    return lambda: setattr(port, "_frame", original)


# ---- Worker ----


@pytest.mark.parametrize("pid, report", [
    (RADIO, bytes([0xBB, 0, 0, 1, 0, 1, 80])), (VT7_MAX, bytes([7, 0x20, 1, 0, 0, 0, 0, 1, 80, 0, 3, 1, 0, 0, 0, 0]))])
def test_maus_erholt_sich_nach_mehreren_fehlern(pid, report):
    it, port = worker(pid)
    heal = reject(port)
    for _ in range(4):
        it.next_read = 0
        it.tick()
    assert state(it)["error"] and not state(it)["configurable"]
    heal()
    port.inbox.append(report)
    it.tick()
    assert state(it)["configurable"] and state(it)["error"] == "" and state(it)["online"]


def test_maus_erholt_sich_auch_ohne_meldung(monkeypatch):
    it, port = worker()
    heal = reject(port)
    for _ in range(3):
        it.next_read = 0
        it.tick()
    heal()
    assert it.next_read - time.monotonic() < 61
    it.next_read = 0
    it.tick()
    assert state(it)["configurable"] and state(it)["error"] == ""


def test_dauerhaft_unlesbare_maus_wird_nicht_bei_jeder_meldung_neu_gefragt():
    it, port = worker()
    port.memory[0x880] = 0x77
    for _ in range(3):
        it.next_read = 0
        it.tick()
    assert "anders aufgebaut" in state(it)["error"]
    port.inbox.append(bytes([0xBB, 0, 0, 1, 0, 1, 80]))
    it.tick()
    asked = len(port.frames)
    for _ in range(5):
        port.inbox.append(bytes([0xBB, 0, 0, 1, 0, 1, 80]))
        it.tick()
    assert len(port.frames) == asked and state(it)["battery"]["percent"] == 80 and port.writes == []


@pytest.mark.parametrize("after_write", [False, True])
def test_dpi_taste_kurz_nach_dem_lesen_faellt_auf(after_write):
    it, port = worker()
    it.tick()
    if after_write:
        assert send(it, "sleep", 20) == ""
    port.memory[0x898] = 3  # DPI-Taste, bevor das Fenster aufgeht; diese Maus meldet es nicht
    it.manager.watched = it.id
    port.inbox.append(bytes([0xBB, 0, 0, 1, 0, 1, 80]))
    it.tick()
    it.tick()
    assert state(it)["settings"]["stage"] == 3


def test_schlaeft_nach_dem_schreiben_ein_und_zeigt_danach_den_neuen_wert():
    it, port = worker()
    it.tick()
    original = port._frame

    def frame(data):
        original(data)
        if data[2] == 0xB5:
            frame.written = True
        elif getattr(frame, "written", False) and data[4:6] == b"\xc0\x08" and data[3] == 24:
            port.asleep, port.busy = True, 10**9  # der Wert steht schon, beim Auslesen danach schläft sie
    port._frame = frame
    assert "schläft" in send(it, "sleep", 20)
    assert not state(it)["online"]
    port._frame, port.asleep, port.busy = original, False, 0
    port.inbox.append(bytes([0xBB, 0, 0, 1, 0, 1, 80]))
    it.tick()
    assert state(it)["settings"]["sleep"] == 20 and state(it)["online"]


def test_n54_maus_ausgeschaltet_gilt_nicht_mehr_als_verbunden():
    it, port = worker(VT7_MAX)
    it.tick()
    it.next_battery = 0
    it.tick()
    assert state(it)["online"]  # keine Meldung, aber sie antwortet
    reject(port)
    it.next_battery = 0
    it.tick()
    assert not state(it)["online"]


def test_abgezogen_beim_schreiben_laesst_keinen_auftrag_offen():
    """Ohne Rückmeldung zeigt die Oberfläche den gewünschten Wert für immer an, auch nach dem Wiederanstecken."""
    it, port = worker()
    original = port._frame

    def frame(data):
        if data[2] == 0xB5:
            port.gone = True
            it.submit(it.id, "lift", 5)
        original(data)
    port._frame = frame
    it.tick()
    it.start_device = lambda: None
    it.manager.worker_gone = lambda _: None
    it.submit(it.id, "sleep", 20)
    it.submit(it.id, "angle", 3)
    it.run()
    assert sorted(key for key, text in it.manager.messages if "nicht verbunden" in text) == ["angle", "lift", "sleep"]


# ---- Vorlagen ----


def preset(it):
    from desktopmanager.core.manager import mouse_preset
    return mouse_preset(state(it)["settings"])


def test_vorlage_laesst_die_abtastrate_der_anderen_verbindung_stehen():
    radio, _ = worker(RADIO)
    radio.tick()
    saved = preset(radio) | {"sleep": 33}
    saved["dpi"] = saved["dpi"] | {"stage": 2}
    cable, port = worker(CABLE)
    cable.tick()
    text = send(cable, "preset", saved)
    assert text == ""
    assert (port.memory[0x8C2], port.memory[0x898], port.memory[0x882]) == (33, 2, 0x01)

    saved = preset(cable) | {"sleep": 44}  # am Kabel 1000 Hz, per Funk bleiben die 4000
    radio, port = worker(RADIO)
    radio.tick()
    rate = state(radio)["settings"]["rate"]
    assert saved["rate"] == 1000 < rate and send(radio, "preset", saved) == ""
    assert state(radio)["settings"]["rate"] == rate and port.memory[0x8C2] == 44
    assert send(radio, "preset", {k: v for k, v in saved.items() if k != "rate_link"}) == ""  # alte Vorlage: wie bisher
    assert state(radio)["settings"]["rate"] == 1000


def test_vorlage_mit_ungewoehnlichen_werten_der_maus_laesst_sich_zurueckspielen():
    it, port = worker(CABLE)
    port.memory[0x882] = 0x81  # so steht es in der echten Maus, obwohl das Kabel nur 1000 Hz kann
    port.memory[0x8C0] = 7
    port.memory[0x8C2] = 0  # Schlafzeit außerhalb dessen, was die App anbietet
    it.tick()
    saved, before = preset(it), bytes(port.memory)
    assert send(it, "lift", 5) == ""
    assert send(it, "preset", saved) == ""
    assert bytes(port.memory) == before


# ---- DPI ----


def test_weniger_stufen_mit_abbruch_sperrt_die_maus_nicht():
    model = rapoo.find_model(RADIO)
    for after in range(1, 12):
        port = RapooSim()
        port.memory[0x896], port.memory[0x8D6], port.memory[0x898] = 6, 6, 6
        mouse = rapoo.RapooMouse(port, model, sleep=lambda _: None)
        now = mouse.read_settings()
        original, start = port._frame, len(port.frames)

        def frame(data, original=original, port=port, end=start + after):
            port.asleep = len(port.frames) >= end
            original(data)
        port._frame = frame
        try:
            mouse.apply("dpi", {"stages": now["stages"], "stage_count": 3, "stage": 2})
        except rapoo.Asleep:
            pass
        port._frame, port.asleep, port.busy = original, False, 0
        fresh = rapoo.RapooMouse(port, model, sleep=lambda _: None)
        settings = fresh.read_settings()
        assert settings["stage"] < settings["stage_count"], after


def test_ungueltige_stufe_schreibt_nichts():
    port = RapooSim()
    mouse = rapoo.RapooMouse(port, rapoo.find_model(RADIO), sleep=lambda _: None)
    now = mouse.read_settings()
    with pytest.raises(rapoo.RapooError):
        mouse.apply("dpi", {"stages": now["stages"], "stage_count": 3, "stage": 9})
    assert port.writes == []


# ---- Transport ----


@pytest.mark.parametrize("length", [1, 2, 4])
def test_zu_kurze_antwort_ist_ein_fehler(length):
    port = RapooSim()
    mouse = rapoo.RapooMouse(port, rapoo.find_model(RADIO), sleep=lambda _: None)
    full, calls = port._get, []

    def short():
        calls.append(1)
        assert len(calls) < 2000, "hängt"
        return full()[:length]
    port._get = short
    with pytest.raises(rapoo.RapooError):
        mouse.read_memory(0x600, 24)
    if length < 3:
        with pytest.raises(rapoo.RapooError):
            mouse.battery()


def test_zwei_programme_an_einer_maus_lesen_sich_nicht_die_antworten_weg(tmp_path, monkeypatch):
    """App und ``desktopmanager status`` oder ``pruefen`` zugleich: Der Empfänger hat nur einen Antwortpuffer."""
    path = tmp_path / "hidraw0"
    path.touch()
    sim = RapooSim()
    monkeypatch.setattr(HidrawPort, "set_output", lambda self, data: sim.set_output(data))
    monkeypatch.setattr(HidrawPort, "get_input", lambda self, report, length: sim.get_input(report, length))
    model = rapoo.find_model(RADIO)
    other = rapoo.RapooMouse(HidrawPort(str(path)), model, sleep=lambda _: None)
    threads, naps = [], []

    def meanwhile(_):
        naps.append(1)
        if len(naps) == 2:  # „beschäftigt“ war schon zu sehen, die nächste Antwort gilt also
            threads.append(threading.Thread(target=other.read_memory, args=(0x8C0, 24)))
            threads[0].start()
            threads[0].join(0.3)

    mine = rapoo.RapooMouse(HidrawPort(str(path)), model, sleep=meanwhile)
    assert mine.read_memory(0x600, 24) == bytes(sim.memory[0x600:0x618])
    threads[0].join(5)
    assert not threads[0].is_alive()


def test_descriptor_mit_push_und_pop():
    # Pop holt Usage Page und Report-ID zurück
    data = bytes.fromhex("0600ff090ea10185baa40509850175089501 8102b47508951f0901 9100c0".replace(" ", ""))
    (found,) = parse_descriptor(data)
    assert found.inputs == {0x01} and found.outputs == {0xBA}
    data = bytes.fromhex("0600ff85baa4050c8501b4090ea1019100c0")
    (found,) = parse_descriptor(data)
    assert (found.page, found.outputs) == (0xFF00, {0xBA})


# ---- Selbsttest ----


@pytest.mark.parametrize("number", [signal.SIGINT, signal.SIGTERM, signal.SIGHUP])
@pytest.mark.parametrize("write", range(1, 13))
def test_abbruch_stellt_immer_zurueck(number, write, monkeypatch):
    monkeypatch.setattr(rapoo.RapooMouse.__init__, "__defaults__", (lambda _: None,))
    port = RapooSim()
    before, original = bytes(port.memory), port._frame

    def frame(data):
        original(data)
        if data[2] == 0xB5 and len(port.writes) == write:
            os.kill(os.getpid(), number)
    port._frame = frame
    handlers = {s: signal.getsignal(s) for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)}
    fallback = [signal.signal(s, signal.default_int_handler) for s in (signal.SIGTERM, signal.SIGHUP)]
    try:
        with pytest.raises(KeyboardInterrupt):
            selftest.check_mice([rapoo_node(port)], lambda _: None)
    finally:
        for s, handler in zip((signal.SIGTERM, signal.SIGHUP), fallback):
            signal.signal(s, handler)
    assert bytes(port.memory) == before
    assert {s: signal.getsignal(s) for s in handlers} == handlers


def test_einschlafen_im_selbsttest_wartet_auf_die_maus(monkeypatch):
    monkeypatch.setattr(rapoo.RapooMouse.__init__, "__defaults__", (lambda _: None,))
    port, lines = RapooSim(), []
    before, original = bytes(port.memory), port._frame

    def frame(data):
        original(data)
        if data[2] == 0xB5 and len(port.writes) == 1 and not lines[-1].endswith("zurückkommt."):
            port.asleep, port.busy = True, 10**9

    def wake(_):
        if naps.append(1) or len(naps) == 5:
            port.asleep, port.busy = False, 0
    naps = []
    port._frame = frame
    monkeypatch.setattr(selftest, "time", type("Zeit", (), {"sleep": staticmethod(wake)}), raising=False)
    selftest.check_mice([rapoo_node(port)], lines.append)
    assert bytes(port.memory) == before and any("Bewege sie" in line for line in lines)


def test_geschlossene_ausgabe_verhindert_das_zurueckstellen_nicht(monkeypatch):
    """``desktopmanager pruefen | head``: Beim ersten Fehler lässt sich nichts mehr ausgeben."""
    monkeypatch.setattr(rapoo.RapooMouse.__init__, "__defaults__", (lambda _: None,))
    port = RapooSim()
    before, original, broken = bytes(port.memory), port._frame, []

    def frame(data):
        original(data)
        if data[2] == 0xB5 and not broken:  # geschrieben, aber die Antwort ist gestört
            broken.append(1)
            raise HidError(errno.EIO, "gestört")

    def say(line):
        if broken:
            raise BrokenPipeError
    port._frame = frame
    with pytest.raises(BrokenPipeError):
        selftest.check_mice([rapoo_node(port)], say)
    assert bytes(port.memory) == before
