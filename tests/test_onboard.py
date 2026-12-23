"""Profile im Speicher von Logitech-Geräten, an einem Nachbau mit den Bytes einer echten G915."""

import pytest
from test_fix_logitech import KEYBOARD, start, wait  # noqa: F401

from desktopmanager.core import demo, hidpp, onboard
from desktopmanager.core.lighting import effect_params

INFO = bytes.fromhex("0104010303081000ff36040000000000")
# Profil 2 und Verzeichnis einer echten G915, dort so ausgelesen
REAL = bytes.fromhex("01" + "00" * 17 + "ff" * 10 + "3c002c018002001e8002001f800200208002002180020022900d0001900d0002900d0003" + "ff" * 144
                     + "0a00dcff0bb801640000000a00dcff0bb801640000000a00dcff0bb801320000000a00dcff0bb80132000000ffc47f")
REAL_LIST = bytes.fromhex("000101ff000201ff000301" + "ff" * 242 + "ca61")
WAVE = bytes.fromhex("04ff00000000ff34016408")
ZONES = [{i: i for i in (0, 1, 3, 4, 10, 11)}] * 2


def memory(port=None, *, filled=True, info=INFO, mouse=False, factory=demo.G915_FACTORY, guard=lambda *_: None):
    port = port or demo.ProfileMemory(info, factory, filled=filled)
    sim = demo.HidppSim({(hidpp.ONBOARD, n): (lambda args, n=n: port.call(n, args)) for n in (0, 5, 6, 7, 8)})
    device = hidpp.HidppDevice(hidpp.Channel(sim), hidpp.DIRECT)
    device.discover()
    found = onboard.Memory(device, mouse=mouse, guard=guard)
    found.load()

    return found, port


def edit(found, number, **changes):
    found.edit(number, changes, rates=[125, 250, 500, 1000], snap=lambda v: round(v / 50) * 50, zones=ZONES)


def mouse_profile():
    data = bytearray(b"\xff" * 255)
    data[:13] = bytes([1, 1, 0]) + b"".join(v.to_bytes(2, "little") for v in (400, 800, 1600, 0, 0))
    data[32:44] = bytes.fromhex("800100018001000280010004")
    return bytes(data)


# ---- Aufbau ----

def test_pruefsumme_stimmt_mit_der_echten_tastatur():
    assert onboard.intact(REAL) and onboard.intact(REAL_LIST) and not onboard.intact(REAL[:-1] + b"\0")


def test_echtes_profil_wird_richtig_gelesen():
    found, _ = memory()
    shown = found.describe(REAL, 2)
    assert shown["name"] == "" and shown["rate"] == 1000 and "dpi" not in shown
    assert shown["keys"][0] == {"type": "keys", "mods": 0, "usage": 0x1E}
    assert shown["keys"][5:] == [{"type": "function", "code": 0x0D, "data": n} for n in (1, 2, 3)]
    assert shown["lights"][0]["effect"] == "breathe" and shown["lights"][0]["color"] == "#00dcff"


def test_welle_wie_im_werksprofil():
    """Dauer 2100 ms, nach rechts: Die Hälften der Dauer stehen getrennt um Richtung und Helligkeit."""
    speed = onboard.light(WAVE)["speed"]
    assert onboard.light(WAVE)["effect"] == "wave" and onboard.light(WAVE)["direction"] == 1
    data = effect_params(0x04, "#000000", speed, 1)
    assert abs((data[9] << 8 | data[6]) - 0x0834) < 100 and data[7:9] == bytes([1, 100])


@pytest.mark.parametrize("raw", ["ffffffff", "80010008", "80020517", "800300cd", "900d0002", "900a0000"])
def test_belegung_hin_und_zurueck(raw):
    assert onboard.wire(onboard.action(bytes.fromhex(raw))).hex() == raw


@pytest.mark.parametrize("effect", ["off", "static", "breathe", "cycle", "wave", "ripple"])
def test_licht_hin_und_zurueck(effect):
    wanted = {"effect": effect, "color": "#ff8000", "speed": 60, "direction": 6, "level": 70}
    found = onboard.light(onboard.light_wire(wanted, ZONES[0]))
    assert found["effect"] == effect
    if effect in ("static", "breathe", "ripple"):
        assert found["color"] == "#ff8000"
    if effect in ("breathe", "cycle", "wave"):
        assert abs(found["speed"] - 60) <= 1 and found["level"] == 70


# ---- Ändern ----

def test_aenderung_laesst_alles_andere_stehen():
    found, port = memory()
    before = port.sectors[2]
    edit(found, 1, name="Büro", keys={"0": {"type": "media", "usage": 0xCD}})
    after = port.sectors[2]
    changed = {i for i, (a, b) in enumerate(zip(before, after, strict=True)) if a != b}
    assert changed <= {*range(32, 36), *range(160, 208), 253, 254} and onboard.intact(after)
    assert port.writes == [2] and found.slots[1].state == "own"
    shown = found.public(2)[1]
    assert shown["name"] == "Büro" and shown["keys"][0] == {"type": "media", "usage": 0xCD}
    edit(found, 1, name="")
    assert found.public(2)[1]["name"] == "" and port.sectors[2][160:208] == b"\xff" * 48


def test_gleicher_inhalt_schreibt_nicht():
    found, port = memory()
    edit(found, 0, rate=1000)
    assert port.writes == []


def test_licht_gilt_auch_gedimmt_in_der_pause():
    found, port = memory()
    edit(found, 0, lights={"1": {"effect": "breathe", "color": "#ff0000", "speed": 50, "level": 80}})
    data = port.sectors[1]
    assert data[219] == data[241] == 0x0A and data[219 + 7] == 80 and data[241 + 7] == 40
    assert data[208:219] == demo.G915_FACTORY[0][208:219]


def test_ungueltiges_wird_abgelehnt():
    found, port = memory()
    for changes in ({"rate": 333}, {"keys": {"8": {"type": "none"}}}, {"keys": {"0": {"type": "macro"}}}, {"lights": {"2": {"effect": "off"}}},
                    {"keys": {"0": {"type": "keys", "mods": 0, "usage": 0}}}, {"lights": {"0": {"effect": "gibtsnicht"}}}):
        with pytest.raises(onboard.OnboardError):
            edit(found, 0, **changes)
    assert port.writes == []


def test_kopieren_zuruecksetzen_und_schalten():
    found, port = memory()
    found.copy(1, 2)
    assert port.sectors[3] == port.sectors[2]
    found.reset(2)
    assert port.sectors[3] == onboard.sealed(demo.G915_FACTORY[2])
    found.enable(2, False)
    assert [s.enabled for s in found.slots] == [True, True, False] and port.sectors[0][:12] == bytes.fromhex("000101ff000201ff000300ff")
    found.enable(1, False)
    with pytest.raises(onboard.OnboardError):
        found.enable(0, False)


def test_leerer_speicher_wird_erst_beim_aendern_gefuellt():
    found, port = memory(filled=False)
    assert [s.state for s in found.slots] == ["factory"] * 3 and port.writes == []
    assert found.public(2)[0]["sector"] == 0x101
    edit(found, 0, name="Neu")
    assert [s.state for s in found.slots] == ["own"] * 3 and found.public(2)[0]["name"] == "Neu"
    assert port.sectors[2] == onboard.sealed(demo.G915_FACTORY[1])


def test_makros_auf_dem_naechsten_platz_bleiben():
    info = bytearray(INFO)
    info[3] = 5
    port = demo.ProfileMemory(bytes(info), demo.G915_FACTORY)
    port.sectors[4] = b"\x43\0\4" + b"\xff" * 252
    found, _ = memory(port)
    assert [s.state for s in found.slots][3:] == ["empty", "empty"]
    with pytest.raises(onboard.OnboardError, match="Makros"):
        found.copy(0, 3)
    port.sectors[4] = b"\xff" * 255
    with pytest.raises(onboard.OnboardError, match="davor"):
        found.copy(0, 4)
    found.copy(0, 3)
    assert found.slots[3].state == "own" and port.sectors[4] == port.sectors[1]


def test_maus_dpi_und_linksklick():
    found, _ = memory(mouse=True, factory=(mouse_profile(),))
    assert found.public(0)[0]["dpi"] == {"stages": [400, 800, 1600], "stage": 1, "shift": 0}
    edit(found, 0, dpi={"stages": [410, 3200], "stage": 1})
    assert found.public(0)[0]["dpi"] == {"stages": [400, 3200], "stage": 1, "shift": 0}
    with pytest.raises(onboard.OnboardError, match="Linksklick"):
        edit(found, 0, keys={"0": {"type": "none"}})


# ---- Löschen ----

def test_geloeschtes_profil_ist_leer_und_wird_uebersprungen():
    found, port = memory()
    others = port.sectors[1], port.sectors[3]
    edit(found, 1, name="Weg", shift={"0": {"type": "media", "usage": 0xCD}})
    found.clear(1)
    assert [s["state"] for s in found.public(2)] == ["own", "empty", "own"] and not found.slots[1].enabled
    assert port.sectors[0][:12] == bytes.fromhex("000101ff000200ff000301ff") and onboard.intact(port.sectors[0])
    left = found.describe(port.sectors[2], 2)
    assert onboard.intact(port.sectors[2]) and left["name"] == "" and [x["effect"] for x in left["lights"]] == ["off", "off"]
    assert {k["type"] for k in left["keys"][:5] + left["shift"]} == {"none"} and left["keys"][5]["type"] == "function"
    assert (port.sectors[1], port.sectors[3]) == others
    found.load()
    assert found.slots[1].state == "cleared"
    for change in (lambda: found.clear(1), lambda: found.enable(1, True), lambda: found.copy(1, 0), lambda: edit(found, 1, name="A")):
        with pytest.raises(onboard.OnboardError):
            change()


@pytest.mark.parametrize("fill", [lambda m: m.copy(0, 1), lambda m: m.reset(1)])
def test_leerer_platz_laesst_sich_neu_belegen(fill):
    found, _ = memory()
    found.clear(1)
    fill(found)
    assert found.slots[1].state == "own" and found.slots[1].enabled


def test_letztes_profil_bleibt():
    found, port = memory()
    found.clear(0)
    found.clear(2)
    before = dict(port.sectors)
    with pytest.raises(onboard.OnboardError, match="letzte"):
        found.clear(1)
    assert port.sectors == before


def test_loeschen_aus_werksprofilen_und_bei_beschaedigtem_inhalt():
    found, _ = memory(filled=False)
    found.clear(2)
    assert [s.state for s in found.slots] == ["own", "own", "cleared"]
    found, port = memory()
    port.sectors[2] = b"\0" * 255
    found.load()
    found.clear(1)
    assert found.slots[1].state == "cleared"


def test_maus_behaelt_beim_loeschen_den_linksklick():
    found, port = memory(mouse=True, factory=(mouse_profile(), mouse_profile()))
    found.clear(1)
    assert port.sectors[2][32:44] == bytes.fromhex("80010001ffffffffffffffff") and port.sectors[2][:13] == mouse_profile()[:13]


# ---- Fehler beim Schreiben ----

def test_ein_fehlschlag_wird_wiederholt_zwei_stellen_den_alten_stand_her():
    found, port = memory()
    before = port.sectors[1]
    port.fail = 1
    edit(found, 0, name="A")
    assert found.public(2)[0]["name"] == "A"
    before, port.fail = port.sectors[1], 2
    with pytest.raises(onboard.OnboardError):
        edit(found, 0, name="B")
    assert port.sectors[1] == before


def test_abbruch_mitten_im_schreiben_wird_nachgeholt():
    notes = {}

    def guard(sector, data):
        notes.pop(sector, None) if data is None else notes.update({sector: data})

    found, port = memory(guard=guard)
    call = found.device.call

    def cut(feature, function, args=b"", **more):
        if function == 7 and port.got:
            raise hidpp.Unreachable
        return call(feature, function, args, **more)

    found.device.call = cut
    with pytest.raises(hidpp.Unreachable):
        edit(found, 1, name="Halb")
    found.device.call = call
    found.load()
    assert found.slots[1].state == "damaged" and list(notes) == [2]
    found.repair(2, notes[2])
    found.load()
    assert found.public(2)[1]["name"] == "Halb" and notes == {}


def test_unbekannter_aufbau_wird_nicht_angefasst():
    for place, value in ((0, 2), (1, 7), (2, 9)):
        info = bytearray(INFO)
        info[place] = value
        assert not memory(info=bytes(info))[0].known
    port = demo.ProfileMemory(INFO, demo.G915_FACTORY)
    port.sectors[0] = onboard.sealed(b"\0\x20\1\xff" + b"\xff" * 251)
    with pytest.raises(onboard.OnboardError):
        memory(port)


# ---- In der App ----

@pytest.fixture
def rig(start):  # noqa: F811
    port = demo.G915Sim()
    rig = start(*demo.g915_nodes(port))
    rig.ready(KEYBOARD)
    rig.port = port
    rig.job = lambda **job: rig.send(KEYBOARD, "profile", job)
    rig.profiles = lambda: rig.state(KEYBOARD)["settings"]["profiles"]
    return rig


def test_app_liest_profile_erst_auf_wunsch(rig):
    state = rig.state(KEYBOARD)
    assert state["caps"]["profiles"]["buttons"] == ["G1", "G2", "G3", "G4", "G5", "M1", "M2", "M3"]
    assert [light["label"] for light in state["caps"]["profiles"]["lights"]] == ["Tasten", "Logo"] and "profiles" not in state["settings"]
    assert rig.job(do="read") == "" and len(rig.profiles()) == 3 and rig.port.memory.writes == []


def test_app_sichert_vor_der_ersten_aenderung_und_laedt_neu(rig):
    original = rig.port.memory.sectors[1]
    assert rig.job(do="edit", slot=0, changes={"name": "Spiel"}) == ""
    files = rig.state(KEYBOARD)["settings"]["profile_files"]
    assert [f["name"] for f in files] == [f"Vor DesktopManager, Profil {n}" for n in (1, 2, 3)] and all(f["original"] for f in files)
    assert (hidpp.ONBOARD, 3) in [(f, n) for f, n, _ in rig.port.calls]
    rig.job(do="forget", name=files[0]["name"])
    assert rig.job(do="load", slot=0, name=files[0]["name"]) == "" and rig.port.memory.sectors[1] == original


def test_app_schaltet_das_aktive_profil_nicht_aus(rig):
    assert "aktiv" in rig.job(do="enable", slot=0, on=False)
    assert rig.job(do="enable", slot=1, on=False) == ""
    assert rig.state(KEYBOARD)["caps"]["onboard"] == [1, 3]
    rig.manager.submit(KEYBOARD, "onboard", 3)
    wait(lambda: rig.port.profile == 3)


def test_app_laedt_erst_nach_dem_zurueckgeben_neu(rig):
    light = rig.state(KEYBOARD)["settings"]["lighting"]
    rig.send(KEYBOARD, "lighting", {**light, "source": "app", "effect": "static"})
    rig.port.calls.clear()
    rig.job(do="edit", slot=0, changes={"name": "Spiel"})
    assert (hidpp.ONBOARD, 3) not in [(f, n) for f, n, _ in rig.port.calls]
    rig.send(KEYBOARD, "lighting", {**light, "source": "keyboard"})
    calls = [(f, n) for f, n, _ in rig.port.calls]
    assert calls.index((hidpp.ONBOARD, 1)) < calls.index((hidpp.ONBOARD, 3))


def test_app_sichert_unter_eigenem_namen(rig):
    assert rig.job(do="save", slot=1, name="Büro") == "" and rig.job(do="load", slot=2, name="Büro") == ""
    assert rig.port.memory.sectors[3] == rig.port.memory.sectors[2]
    rig.job(do="forget", name="Büro")
    assert "Büro" not in [f["name"] for f in rig.state(KEYBOARD)["settings"]["profile_files"]]


def test_schnelle_auftraege_gehen_nicht_verloren(rig):
    """Zwei Änderungen, bevor die erste dran war: Bei Werten gilt nur die letzte, hier zählen beide."""
    rig.job(do="read")
    rig.messages.clear()
    for job in ({"slot": 0, "changes": {"name": "A"}}, {"slot": 0, "changes": {"rate": 500}}, {"slot": 1, "changes": {"name": "B"}}):
        rig.manager.submit(KEYBOARD, "profile", {"do": "edit", **job})
    wait(lambda: len(rig.messages) == 3)
    assert [p["name"] for p in rig.profiles()] == ["A", "B", ""] and rig.profiles()[0]["rate"] == 500


def test_aenderung_liest_nur_das_eine_profil(rig):
    rig.job(do="read")
    rig.job(do="edit", slot=1, changes={"name": "A"})
    rig.port.calls.clear()
    rig.job(do="edit", slot=1, changes={"name": "B"})
    assert {bytes(args[:2]) for f, n, args in rig.port.calls if (f, n) == (hidpp.ONBOARD, 5)} <= {b"\0\0", b"\0\2"}
    assert len([1 for f, _, _ in rig.port.calls if f == hidpp.ONBOARD]) < 90


def test_app_loescht_das_aktive_profil_und_hebt_es_auf(rig):
    rig.job(do="edit", slot=0, changes={"name": "Spiel"})
    edited = rig.port.memory.sectors[1]
    assert rig.job(do="clear", slot=0) == ""
    state = rig.state(KEYBOARD)
    assert rig.port.profile == 2 == state["settings"]["onboard"] and state["caps"]["onboard"] == [2, 3]
    assert rig.profiles()[0]["state"] == "empty"
    assert "Spiel, gelöscht" in [f["name"] for f in state["settings"]["profile_files"]]
    assert rig.job(do="load", slot=0, name="Spiel, gelöscht") == "" and rig.port.memory.sectors[1] == edited
    assert rig.state(KEYBOARD)["caps"]["onboard"] == [1, 2, 3]


def test_app_loescht_das_gewaehlte_profil_nicht_waehrend_sie_steuert(rig):
    light = rig.state(KEYBOARD)["settings"]["lighting"]
    rig.send(KEYBOARD, "lighting", {**light, "source": "app", "effect": "static"})
    assert "selbst steuern" in rig.job(do="clear", slot=0) and rig.port.memory.writes == []
    assert rig.job(do="clear", slot=1) == "" and rig.profiles()[1]["state"] == "empty"


def test_app_laesst_das_letzte_profil_stehen(rig):
    assert rig.job(do="clear", slot=1) == "" and rig.job(do="clear", slot=2) == ""
    assert "letzte" in rig.job(do="clear", slot=0) and rig.port.profile == 1


def test_app_loescht_das_aktive_werksprofil(rig):
    """Der Speicher ist noch leer: Das Gerät landet auf dem eigenen Profil 2, nicht auf dem Werksprofil."""
    memory = rig.port.memory
    memory.sectors |= dict.fromkeys(range(4), b"\xff" * 255)
    rig.port.profile = 0x101
    assert rig.job(do="clear", slot=0) == "" and rig.port.profile == 2
