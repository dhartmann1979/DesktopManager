"""Die geführte Prüfung des Seitenrads: Sie darf höchstens vier Plätze anfassen und muss immer zurückstellen."""

import json
import threading
import time

import pytest

from desktopmanager.core import rapoo, workers
from desktopmanager.core.config import Config, History, Journal
from desktopmanager.core.demo import RapooKeys, RapooSim, rapoo_node, rapoo_nodes
from desktopmanager.core.hid import HidError, NoAccess
from desktopmanager.core.manager import Manager

MOUSE = "rapoo-vt0-pro-4k-b"
PLACES = {0x600 + 4 * slot for slot in rapoo.SIDE_SLOTS}
BEFORE = {"7": "07000800", "8": "07000800", "11": "ffffffff", "12": "ffffffff"}


def wait(check, seconds=8):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if result := check():
            return result
        time.sleep(0.005)
    raise AssertionError("Zeit abgelaufen")


class Rig:
    def __init__(self, port=None, nodes=None):
        self.mouse = port or RapooSim(generation_b=False)
        self.nodes = nodes or rapoo_nodes(self.mouse)
        self.image = bytes(self.mouse.memory)
        self.messages = []
        self.manager = Manager(Config(), History(), scan=lambda: list(self.nodes), system=False,
                               message=lambda *m: self.messages.append(m))
        self.journal = Journal(self.manager.history.folder, f"seitenrad-{MOUSE}")

    @property
    def state(self):
        return next((s for s in self.manager.devices() if s["id"] == MOUSE), None)

    @property
    def phase(self):
        return ((self.state or {}).get("side_wheel") or {}).get("phase", "")

    @property
    def worker(self):
        return next(iter(self.manager.workers.values()))

    def ready(self):
        self.manager.start()
        return wait(lambda: (s := self.state) and s["online"] and s["configurable"] and s)

    def send(self, key, value):
        self.messages.clear()
        self.manager.submit(MOUSE, key, value)
        return wait(lambda: next((m for m in self.messages if m[1] == key), None))[2]

    def begin(self, phase="up"):
        assert self.send("side_wheel", "start") == ""
        wait(lambda: self.phase == phase)

    def end(self, phase):
        wait(lambda: self.phase == phase)
        wait(lambda: self.worker.ready)

    def turn(self, up, notches=2):
        self.mouse.keyboard.turn(up, notches)

    def untouched(self):
        return bytes(self.mouse.memory) == self.image and not self.journal.pending and \
            {address for address, _ in self.mouse.writes} <= PLACES


@pytest.fixture
def rig():
    rigs = []

    def build(*args, **fields):
        rigs.append(Rig(*args, **fields))
        return rigs[-1]

    yield build
    for one in rigs:
        one.manager.stop()


@pytest.fixture
def quick(monkeypatch):
    monkeypatch.setattr(workers.SideCheck, "LIMIT", 0.3)


@pytest.mark.parametrize("side", [(11, 12), (12, 11), (7, 8)])
@pytest.mark.parametrize("bitmap", [False, True])
def test_findet_die_plaetze(rig, side, bitmap):
    one = rig(RapooSim(generation_b=False, side=side))
    one.mouse.keyboard.bitmap = bitmap
    state = one.ready()
    assert state["caps"]["side_wheel"] and state["caps"]["side_slots"] == [] and "9" not in state["settings"]["buttons"]
    one.begin()
    assert {slot: one.mouse.memory[0x600 + 4 * slot : 0x604 + 4 * slot].hex() for slot in rapoo.SIDE_SLOTS} == {
        7: "02000068", 8: "02000069", 11: "0200006a", 12: "0200006b"}
    assert one.journal.read() == BEFORE
    one.turn(True, 5)
    wait(lambda: one.phase == "down")
    one.turn(True)  # noch einmal nach oben zählt nicht als unten
    one.turn(False)
    one.end("done")
    assert one.untouched()
    assert one.manager.config.device(MOUSE)["side_wheel"] == {"up": side[0], "down": side[1]}
    assert Config().device(MOUSE)["side_wheel"] == {"up": side[0], "down": side[1]}
    assert one.state["caps"]["buttons"][-3:] == [[9, "Seitenrad hoch"], [10, "Seitenrad runter"], [13, "Taste unten"]]


def test_belegen_nach_der_pruefung(rig):
    one = rig()
    one.manager.config.device(MOUSE)["side_wheel"] = {"up": 11, "down": 12}
    buttons = one.ready()["settings"]["buttons"]
    assert buttons["9"] == buttons["10"] == [255] * 4 and buttons["5"] == [8, 0, 3, 0] and "6" not in buttons
    assert one.send("buttons", {**buttons, "9": [4, 0, 0, 0xE9]}) == ""
    assert one.mouse.writes == [(0x62C, bytes([4, 0, 0, 0xE9]))]
    assert one.state["settings"]["buttons"]["9"] == [4, 0, 0, 0xE9]
    # Ein Linksklick auf dem Seitenrad zählt nicht, und Unbekanntes wird nie geschrieben
    assert "Linksklick" in one.send("buttons", {"9": [3, 0, 1, 0], "0": [7, 0, 0, 0]})
    assert "Ungültig" in one.send("buttons", {"9": [0x77, 0, 0, 0]})
    assert len(one.mouse.writes) == 1


@pytest.mark.parametrize("stored", [{"up": 0, "down": 1}, {"up": 11, "down": 11}, {"up": 11}, "x", None, {"up": [], "down": 3}])
def test_verbogenes_ergebnis_gilt_nicht(stored):
    assert rapoo.side_places(stored) == {}


def test_nichts_gefunden(rig, quick):
    one = rig(RapooSim(generation_b=False, side=None))
    one.ready()
    one.send("side_wheel", "start")
    one.turn(True)
    one.end("nothing")
    assert one.untouched() and "side_wheel" not in one.manager.config.device(MOUSE)


def test_nur_eine_richtung(rig, quick):
    one = rig()
    one.ready()
    one.begin()
    one.turn(True)
    one.end("half")
    assert one.untouched() and "side_wheel" not in one.manager.config.device(MOUSE)


def test_abbrechen(rig):
    one = rig()
    one.ready()
    one.begin()
    assert "Beende zuerst" in one.send("sleep", 20)
    assert one.send("side_wheel", "cancel") == ""
    one.end("cancelled")
    assert one.untouched() and one.send("sleep", 20) == ""


def test_beenden_stellt_zurueck(rig):
    one = rig()
    one.ready()
    one.begin()
    one.manager.stop()
    assert one.untouched()


def test_funkfehler_beim_schreiben(rig):
    """Der dritte Platz nimmt nichts an: Die ersten beiden müssen trotzdem wieder stimmen."""
    one = rig()
    one.ready()
    original = one.mouse._frame
    one.mouse._frame = lambda f: original(f[:2] + b"\xa4" + bytes(29) if f[2] == 0xA5 and f[4] == 0x2C and f[8] == 2 else f)
    assert one.send("side_wheel", "start") == ""
    one.end("error")
    assert one.untouched() and "nicht übernommen" in one.state["side_wheel"]["text"]


def test_fehler_am_zweiten_knoten(rig):
    one = rig()
    one.ready()
    one.begin()
    one.mouse.keyboard.gone = True
    one.end("error")
    assert one.untouched()


def test_abgezogen_und_wieder_da(rig):
    one = rig()
    one.ready()
    one.begin()
    nodes, one.nodes = one.nodes, []
    one.mouse.gone = True
    wait(lambda: one.state is None)
    assert one.journal.pending and bytes(one.mouse.memory) != one.image
    one.mouse.gone, one.nodes = False, nodes
    one.manager.rescan()
    wait(lambda: one.phase == "repaired")
    assert one.untouched()


def test_maus_schlaeft_mittendrin(rig):
    one = rig()
    one.ready()
    one.begin()
    one.mouse.asleep = True
    one.mouse.inbox.append(bytes([0xBB, 0, 0, 0, 0, 0, 0]))
    wait(lambda: one.phase == "waiting" and not one.state["online"])
    assert one.journal.pending
    one.mouse.asleep, one.mouse.busy, one.mouse.next_push = False, 0, 0
    one.end("error")
    assert one.untouched()


@pytest.mark.parametrize("written", [0, 2, 4])
def test_absturz_wird_beim_verbinden_repariert(rig, written):
    one = rig()
    one.journal.path.parent.mkdir(parents=True, exist_ok=True)
    one.journal.write(BEFORE)
    for slot in rapoo.SIDE_SLOTS[:written]:
        one.mouse.memory[0x600 + 4 * slot : 0x604 + 4 * slot] = rapoo.side_key(slot)
    one.ready()
    assert one.untouched() and len(one.mouse.writes) == written
    assert one.phase == ("repaired" if written else "")


def test_reparatur_ueberschreibt_keine_eigene_belegung(rig):
    one = rig()
    one.journal.path.parent.mkdir(parents=True, exist_ok=True)
    one.journal.write(BEFORE)
    one.mouse.memory[0x62C:0x630] = bytes([4, 0, 0, 0xE9])
    one.ready()
    assert one.mouse.writes == [] and not one.journal.pending


def test_reparatur_wartet_auf_laufende_pruefung(rig):
    one = rig()
    assert one.journal.hold()  # wie ein zweites Programm oder der Worker am Kabel
    one.journal.write(BEFORE)
    one.mouse.memory[0x62C:0x630] = rapoo.side_key(11)
    one.ready()
    time.sleep(0.2)
    assert one.mouse.writes == [] and one.journal.pending
    assert "zurückgestellt" in one.send("sleep", 20)
    one.journal.release()
    wait(lambda: not one.journal.pending)
    assert one.mouse.memory[0x62C:0x630] == b"\xff" * 4


def test_ohne_merkzettel_wird_nichts_geschrieben(rig, monkeypatch):
    one = rig()
    one.ready()

    def full(self, data):
        raise OSError(28, "Kein Platz")

    monkeypatch.setattr(Journal, "write", full)
    assert "nicht sichern" in one.send("side_wheel", "start")
    assert one.mouse.writes == [] and not one.worker.journal.held


def test_ein_anschluss_ohne_zugriff(rig, monkeypatch):
    one = rig()
    one.ready()
    real = type(one.nodes[1]).open
    monkeypatch.setattr(type(one.nodes[1]), "open",
                        lambda self: (_ for _ in ()).throw(NoAccess(13, "x")) if self.path.endswith("k") else real(self))
    assert "mithören" in one.send("side_wheel", "start")
    assert one.mouse.writes == [] and not one.journal.pending


def test_unbekannter_inhalt_bleibt_unberuehrt(rig):
    port = RapooSim(generation_b=False)
    port.memory[0x620] = 0x77
    one = rig(port)
    one.ready()  # sonst bleibt die Maus einstellbar
    assert "Unbekanntes" in one.send("side_wheel", "start")
    assert one.mouse.writes == [] and not one.journal.pending


def test_andere_modelle(rig):
    port = RapooSim(generation_b=False)
    device = rapoo.RapooMouse(port, rapoo.find_model(4625), sleep=lambda _: None)  # VT9 Pro 4K, gleiche Bytes
    device.read_settings()
    with pytest.raises(rapoo.RapooError):
        device.write_side(11, rapoo.side_key(11))
    assert port.writes == [] and not device.model.side_wheel
    assert {e["name"] for e in rapoo._catalog() if e.get("side_wheel")} == {"VT0 Pro 4K"}

    one = rig(port, [rapoo_node(port, 4625)])
    one.manager.start()
    state = wait(lambda: next((s for s in one.manager.devices() if s["configurable"]), None))
    one.manager.submit(state["id"], "side_wheel", "start")
    assert "kein Seitenrad" in wait(lambda: one.messages)[0][2]
    assert port.writes == [] and not state["caps"]["side_wheel"]


def test_schreiben_nur_nach_pruefung_und_nur_vier_plaetze():
    port = RapooSim(generation_b=False)
    device = rapoo.RapooMouse(port, rapoo.find_model(4645), sleep=lambda _: None)
    device.detect()
    with pytest.raises(rapoo.RapooError, match="geprüft"):
        device.write_side(11, rapoo.side_key(11))
    device.read_settings()
    for slot in set(range(14)) - set(rapoo.SIDE_SLOTS):
        with pytest.raises(rapoo.RapooError):
            device.write_side(slot, rapoo.side_key(11))
    port.memory[0x610] = 0x77  # auch die verborgene Taste muss bekannt aussehen
    with pytest.raises(rapoo.RapooError):
        device.read_settings()
    with pytest.raises(rapoo.RapooError):
        device.write_side(11, rapoo.side_key(11))
    assert port.writes == []


def test_alte_vorlage_mit_verborgener_taste(rig):
    one = rig()
    settings = one.ready()["settings"]
    old = {"buttons": {**settings["buttons"], "6": [7, 0, 0, 0], "9": [7, 0, 0, 0]}, "sleep": 33}
    assert one.send("preset", old) == ""
    assert one.state["settings"]["sleep"] == 33 and one.mouse.memory[0x610:0x614] == bytes([8, 0, 6, 0])


def test_tastaturmeldungen():
    boot = rapoo.KeyReports(keyboard_ids=frozenset({0}))
    assert boot.pressed(bytes([0, 0, 0x6A, 0, 0, 0, 0, 0])) == (0, {0x6A})
    numbered = rapoo.KeyReports(keyboard_ids=frozenset({3}))
    assert numbered.pressed(bytes([3, 0, 0, 0x6B, 0, 0, 0, 0, 0])) == (3, {0x6B})
    assert numbered.pressed(bytes([1, 0, 0, 0x6B, 0, 0, 0, 0, 0])) is None  # Mausbewegung
    both = rapoo.KeyReports(RapooKeys.DESCRIPTOR)
    assert both.pressed(bytes([1, 0, 0, 0x68, 0x6B, 0, 0, 0, 0]))[1] == {0x68, 0x6B}
    assert both.pressed(b"\2" + (1 << 0x69).to_bytes(15, "little"))[1] == {0x69}
    for raw in (b"", b"\1", b"\1\0\0", b"\2\1", b"\7" * 40):
        both.pressed(raw)  # Kurzes und Fremdes wirft nichts
    mouse = bytes.fromhex("05010902a1010901a1000509190129031500250195037501810295017505810305010930093115812 57f750895028106c0c0"
                          .replace(" ", ""))
    assert rapoo.KeyReports(mouse).pressed(bytes([0, 0x68, 0x6A])) is None
    assert rapoo.KeyReports().pressed(bytes([0, 0, 0x6A, 0, 0, 0, 0, 0])) is None


def test_demo_laeuft_von_selbst(rig):
    one = rig(RapooSim(turning=0.2))
    one.ready()
    one.send("side_wheel", "start")
    one.end("done")
    assert one.untouched() and one.state["caps"]["side_slots"] == [11, 12]


def test_keine_threads_bleiben_haengen(rig):
    one = rig()
    one.ready()
    one.begin()
    one.manager.stop()
    assert not any(t.name.startswith("hid-") for t in threading.enumerate())
    assert one.mouse.keyboard.closed and json.loads(Config().path.read_text())["devices"].get(MOUSE, {}) == {}


def torn(rig, text, slots=rapoo.SIDE_SLOTS):
    """Eine abgebrochene Prüfung mit beschädigtem Merkzettel"""
    one = rig()
    one.journal.path.parent.mkdir(parents=True, exist_ok=True)
    one.journal.path.write_text(text)
    for slot in slots:
        one.mouse.memory[0x600 + 4 * slot : 0x604 + 4 * slot] = rapoo.side_key(slot)
    one.ready()
    return one


@pytest.mark.parametrize("text", [
    "", "[]", '{"7": 5}', '{"7": "zz"}', '{"x": "07000800"}', '{"7": "070008"}', '{"7": "77000000"}', '{"0": "07000000"}'])
def test_beschaedigter_merkzettel_sperrt_die_maus_nicht(rig, text):
    one = torn(rig, text)
    assert not one.journal.pending and one.mouse.writes == []
    assert one.phase == "lost" and one.send("sleep", 20) == ""


def test_beschaedigter_eintrag_verhindert_die_uebrigen_nicht(rig):
    one = torn(rig, json.dumps({**BEFORE, "8": "kaputt"}))
    assert one.phase == "lost" and {address for address, _ in one.mouse.writes} == PLACES - {0x620}
    assert one.mouse.memory[0x62C:0x634] == b"\xff" * 8 and one.send("sleep", 20) == ""


def test_verbindung_weg_beim_zurueckstellen(rig, caplog):
    """Bricht die Verbindung nach dem Erkennen ab, endet der Worker geordnet und die nächste Verbindung räumt auf."""
    one = rig()
    one.ready()
    one.begin()
    real = one.worker.mouse.write_side

    def gone(slot, data):
        raise HidError(19, "weg")

    one.worker.mouse.write_side = gone
    one.manager.submit(MOUSE, "side_wheel", "cancel")
    wait(lambda: one.phase == "repaired")
    one.begin()
    one.worker.mouse.write_side = gone
    one.turn(True)
    wait(lambda: one.phase == "down")
    one.turn(False)
    wait(lambda: one.phase == "repaired")
    assert one.untouched() and real and "Fehler in" not in caplog.text


def test_zweiter_weg_uebernimmt_das_ergebnis(rig):
    """Funk und Kabel sind zwei Worker derselben Maus. Beide müssen die gefundenen Plätze kennen."""
    mouse = RapooSim(generation_b=False)
    cable = rapoo_node(RapooSim(generation_b=False), 0x4425, "/dev/demo9")
    one = rig(mouse, [*rapoo_nodes(mouse), cable])
    one.manager.start()
    both = wait(lambda: (found := list(one.manager.workers.values())) and
                len(found) == 2 and all(getattr(w, "ready", False) for w in found) and found)
    one.manager.config.device(MOUSE)["side_wheel"] = {"up": 11, "down": 12}
    wait(lambda: all("9" in w.devices[MOUSE]["settings"]["buttons"] for w in both))


def test_zwischen_zwei_programmen_zaehlt_der_merkzettel(rig, monkeypatch):
    """Stürzt das andere Programm genau vor dem Start ab, darf sein Merkzettel nicht überschrieben werden."""
    one = rig()
    one.ready()
    real = Journal.hold

    def hold(self):
        if done := real(self):
            self.write(BEFORE)
        return done

    monkeypatch.setattr(Journal, "hold", hold)
    monkeypatch.setattr(one.worker.mouse, "write_side", lambda *_: pytest.fail("geschrieben"))
    assert one.send("side_wheel", "start") != ""
    assert one.journal.read() == BEFORE or not one.journal.pending
