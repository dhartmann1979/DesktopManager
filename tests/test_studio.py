"""Lichtstudio und Displays: Rechnen, Anordnen und die Bilder, die bei den nachgebauten Geräten ankommen."""

import itertools
import math
import sys
import time

import pytest

from desktopmanager.core import apex, asus, demo, effects, hidpp, listen, razer, studio, templates
from desktopmanager.core.config import Config, History
from desktopmanager.core.keys import zone_of
from desktopmanager.core.lighting import EXTRA, Lighting
from desktopmanager.core.manager import Manager


def until(check, seconds=6):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if check():
            return
        time.sleep(0.01)
    raise AssertionError("Zeit abgelaufen")


@pytest.fixture
def run(tmp_path):
    managers = []

    def start(*nodes, **config):
        stored = Config(tmp_path / "config.json")
        manager = Manager(stored, History(tmp_path), scan=lambda: list(nodes), system=False)
        for device_id, values in config.items():
            stored.device(device_id.replace("_", "-")).update(values)
        managers.append(manager)
        manager.start()
        until(lambda: manager.snapshot and all(s["configurable"] for s in manager.snapshot))
        return manager

    yield start
    for manager in managers:
        manager.stop()


def plain(color="#102030", **values):
    return {"on": True, "scenes": [{"name": "Test", "layers": [studio.layer("static", colors=[color], **values)]}], "current": 0}


# ---- Rechnen ----


def test_jeder_effekt_hat_eine_gruppe():
    assert sorted(e for group in studio.GROUPS.values() for e in group) == sorted(studio.EFFECTS)


@pytest.mark.parametrize("entry", templates.catalog(), ids=lambda t: t["name"])
def test_vorlagen(entry):
    """Jede Vorlage übersteht das Speichern unverändert und leuchtet, auch ohne Tastatur ohne Fehler."""
    layers = templates.fit(entry["layers"], ["k"])
    assert studio.clean({"scenes": [{"name": entry["name"], "layers": layers}]})["scenes"] == [{"name": entry["name"], "layers": layers}]
    scene = studio.Scene(layers, {"k": studio.key_leds("full"), "m": studio.matrix_leds(1, 13)}, {}, {"k": 50, "m": 50})
    assert max(sum(max(c) for c in scene.frame(t * 0.37)["k"].values()) for t in range(12)) > 1500
    studio.Scene(templates.fit(entry["layers"], []), {"m": studio.matrix_leds(1, 1)}, {}, {}).frame(3)


def test_namen_der_vorlagen_sind_eindeutig():
    names = [t["name"] for t in templates.catalog()]
    assert len(set(names)) == len(names) and max(map(len, names)) <= 24


def test_laufschrift_ist_lesbar():
    """Der Buchstabe L steht als senkrechter Strich mit Fuß auf den Tasten."""
    assert ["".join(column) for column, _ in effects.columns("L")] == ["#####", "....#", "....#", "....#", "....."]
    scene = studio.Scene([studio.layer("text", text="L")], {"k": studio.key_leds("full")}, {}, {})
    assert max(sum(c == (255, 255, 255) for c in scene.frame(t / 5)["k"].values()) for t in range(100)) >= 7


@pytest.mark.parametrize("raw", [None, 5, {}, {"w": 2, "h": 1, "frames": ["%%"]}, {"w": 2, "h": 1, "frames": ["AAAA"]}, {"w": 999, "h": 1, "frames": []},
                                 {"w": 1, "h": 1, "frames": [3]}, {"w": True, "h": "x", "frames": None}])
def test_kaputtes_bild_wird_verworfen(raw):
    assert studio.layer("picture", picture=raw) and studio.clean({"scenes": [{"name": "x", "layers": [{"effect": "picture", "picture": raw}]}]})["scenes"][0]["layers"][0]["picture"] is None


@pytest.mark.parametrize("effect", studio.EFFECTS)
def test_jeder_effekt_liefert_gueltige_farben(effect):
    devices = {"a": studio.key_leds("g915"), "b": studio.matrix_leds(1, 13)}
    paint = {"a": {"23": "#ff0000"}}
    picture = {"w": 1, "h": 1, "frames": ["/wD//w=="], "pace": 0.1}
    scene = studio.Scene([studio.layer(effect, keys=paint, source="a", speed=80, picture=picture)], devices, {}, {"a": 40})
    lit = False
    for t in (0, 0.4, 3.7, 5000.2, *range(20)):
        frame = scene.frame(t)
        assert {d: list(colors) for d, colors in frame.items()} == {d: [led[0] for led in leds] for d, leds in devices.items()}
        values = [v for colors in frame.values() for color in colors.values() for v in color]
        assert all(isinstance(v, int) and 0 <= v <= 255 for v in values)
        lit = lit or any(values)
    assert lit


@pytest.mark.parametrize("effect", [e for e in studio.EFFECTS if studio.Painter(studio.layer(e), [], {}).moving])
def test_bewegte_effekte_bewegen_sich(effect):
    scene = studio.Scene([studio.layer(effect, speed=70)], {"a": studio.key_leds("full")}, {}, {})
    assert scene.moving and any(scene.frame(t / 5) != scene.frame(t / 5 + 0.6) for t in range(20))


def test_ebenen_mischen():
    one = {"a": [(1, 0.5, 0.5)]}

    def color(*layers):
        return studio.Scene(list(layers), one, {}, {}).frame(0)["a"][1]

    base = studio.layer("static", colors=["#640000"])
    top = {"colors": ["#006400"]}
    assert color(base, studio.layer("static", **top)) == (0, 100, 0)
    assert color(base, studio.layer("static", opacity=50, **top)) == (50, 50, 0)
    assert color(base, studio.layer("static", blend="add", **top)) == (100, 100, 0)
    assert color(base, studio.layer("static", blend="multiply", colors=["#800000"])) == (50, 0, 0)
    assert color(base, studio.layer("static", on=False, **top)) == (100, 0, 0)
    assert color(base, studio.layer("static", targets={"b": None}, **top)) == (100, 0, 0)
    assert color(base, studio.layer("static", targets={"a": [2]}, **top)) == (100, 0, 0)
    assert color(base, studio.layer("static", targets={"a": [1]}, **top)) == (0, 100, 0)


def test_welle_laeuft_ueber_mehrere_geraete():
    strip = studio.matrix_leds(1, 4)
    wave = studio.layer("wave", colors=["#000000", "#ffffff"], size=100)
    side = studio.Scene([wave], {"a": strip, "b": strip}, {"a": [0, 0], "b": [10, 0]}, {}).frame(0)
    same = studio.Scene([wave], {"a": strip, "b": strip}, {"a": [0, 0], "b": [0, 0]}, {}).frame(0)
    assert same["a"] == same["b"] and side["a"] == same["a"] and side["b"] != side["a"]


def test_geraete_ohne_platz_ueberlappen_nicht():
    devices = {"a": studio.key_leds("g915"), "b": studio.matrix_leds(1, 13), "c": studio.matrix_leds(2, 3)}
    places = studio.arrange(devices, {"b": [3, 9]})
    assert places["b"] == (3.0, 9.0)
    spans = sorted((places[d][0], places[d][0] + studio.extent(devices[d])[0]) for d in devices)
    assert all(a[1] < b[0] for a, b in itertools.pairwise(spans))


# ---- Logitech ----


def test_g915_bekommt_nur_geaenderte_tasten():
    sim = demo.G915Sim()
    device = hidpp.HidppDevice(hidpp.Channel(sim), 1)
    device.discover()
    lighting = Lighting(device)
    lighting.discover()
    lighting.start_frames()
    leds = [led for led, _, _ in studio.key_leds("g915")]
    lighting.frame({led: (led % 256, 7, 9) for led in leds})
    assert {z: tuple(c) for z, c in sim.keys.items()} == {led: (led % 256, 7, 9) for led in leds} and sim.frames == 1
    sim.calls.clear()
    lighting.frame({led: (led % 256, 7, 9) for led in leds})
    assert not sim.calls
    lighting.frame({led: (led % 256, 7, 9) if led != 23 else (200, 0, 0) for led in leds})
    assert len(sim.calls) == 2 and sim.keys[23] == b"\xc8\0\0"
    sim.calls.clear()
    lighting.frame(dict.fromkeys(leds, (1, 90, 3)))
    assert len(sim.calls) <= len(leds) // 13 + 2


def test_studio_uebernimmt_und_gibt_zurueck(run):
    sim = demo.G915Sim()
    manager = run(*demo.g915_nodes(sim))
    assert not sim.host_mode
    manager.studio.change(plain("#102030"))
    until(lambda: sim.keys.get(23) == b"\x10\x20\x30" and sim.host_mode)
    manager.submit("logitech-g915", "lighting", {"source": "keyboard", "effect": "static"})
    time.sleep(0.2)
    assert sim.host_mode  # Studio behält das Licht
    manager.studio.change({"on": False})
    until(lambda: not sim.host_mode and not sim.controlled)


def test_helligkeit_je_geraet(run):
    sim = demo.G915Sim()
    manager = run(*demo.g915_nodes(sim))
    manager.studio.change(plain("#10c880"))
    until(lambda: sim.keys.get(23) == b"\x10\xc8\x80")
    manager.studio.change({"levels": {"logitech-g915": 50, "nicht-da": 20}})
    until(lambda: sim.keys.get(23) == b"\x08\x64\x40")
    assert manager.studio.preview()["logitech-g915"][23] == (8, 100, 64)  # die Vorschau zeigt dasselbe
    manager.studio.change({"levels": {"logitech-g915": 0}})
    until(lambda: sim.keys.get(23) == bytes(3))
    manager.studio.change({"levels": {"logitech-g915": 100}})
    until(lambda: sim.keys.get(23) == b"\x10\xc8\x80")
    assert manager.studio.config["levels"] == {}
    assert studio.clean({"levels": {"a": 140, "b": -3, "c": "hell", "d": 33.4}})["levels"] == {"b": 0, "d": 33}


def test_farbkraft_je_geraet(run):
    assert studio.curve(0) == bytes(range(256))
    assert all(studio.curve(v)[0] == 0 and studio.curve(v)[255] == 255 and list(studio.curve(v)) == sorted(studio.curve(v)) for v in (1, 60, 100))
    sim = demo.G915Sim()
    manager = run(*demo.g915_nodes(sim))
    manager.studio.change({**plain("#ff8000"), "vivid": {"logitech-g915": 60}})
    until(lambda: sim.keys.get(23) == bytes((255, studio.curve(60)[128], 0)))
    assert studio.curve(60)[128] == 56 and manager.studio.preview()["logitech-g915"][23] == (255, 128, 0)
    assert studio.clean({"vivid": {"a": 0, "b": 101, "c": "x", "d": 40.2}})["vivid"] == {"a": 0, "d": 40}
    assert studio.settle({"kind": "keys", "fps": 9, "vivid": 60, "list": [[4, 0, 0]]}, "keyboard", "m75")["vivid"] == 60


def test_studio_gibt_den_effekt_der_app_zurueck(run):
    sim = demo.G915Sim()
    manager = run(*demo.g915_nodes(sim), logitech_g915={"lighting": {"source": "app", "effect": "static", "color": "#0a0b0c"}})
    until(lambda: sim.zones.get(0, b"")[1:4] == b"\x0a\x0b\x0c")
    manager.studio.change(plain())
    until(lambda: sim.keys.get(23) == b"\x10\x20\x30")
    assert sim.zones[0][0] == 0
    manager.studio.change({"skip": ["logitech-g915"]})
    until(lambda: sim.zones[0][1:4] == b"\x0a\x0b\x0c")
    assert sim.host_mode


def test_nach_dem_aufwachen_malt_das_studio_sofort_weiter(run):
    sim = demo.G915Sim()
    manager = run(*demo.g915_nodes(sim), logitech_g915={"lighting": {"source": "keyboard", "idle_minutes": 0.001}})
    manager.studio.change(plain())
    until(lambda: sim.keys.get(23) == b"\x10\x20\x30")
    sim.push(hidpp.RGB_EFFECTS, 1, b"\0")
    worker = next(iter(manager.workers.values()))
    until(lambda: next(iter(worker.units.values())).dimmed)
    sim.keys.clear()
    sim.push(hidpp.RGB_EFFECTS, 1, b"\1")
    until(lambda: sim.keys.get(23) == b"\x10\x20\x30", 1.5)


def test_zonen_werden_nicht_gespeichert(run):
    sim = demo.headset()
    manager = run(demo.hidpp_node(sim, 0x0AB5, "/dev/t", "G733 Gaming Headset"))
    manager.studio.change(plain("#334455"))
    until(lambda: any(c[:2] == (hidpp.LED_EFFECTS, 3) and c[2][2:5] == b"\x33\x44\x55" for c in sim.calls))
    sent = [c[2] for c in sim.calls if c[:2] == (hidpp.LED_EFFECTS, 3)]
    assert all(args[12] == 0 for args in sent)


# ---- Razer ----


@pytest.mark.parametrize("pid", sorted(razer.matrices()))
def test_razer_raster(pid):
    sim = demo.RazerSim(pid)
    device = razer.RazerDevice(sim, razer.catalog()[pid], sleep=lambda s: None)
    leds = device.leds["list"]
    matrix = device.matrix
    assert len({led[0] for led in leds}) == len(leds) == matrix.rows * matrix.columns
    device.frame({led[0]: (1, 2, 3) for led in leds})
    assert len(sim.sent) == matrix.rows + 1
    for request in sim.sent[:-1]:
        head = {(0x0F, 3): 5, (0x03, 0x0B): 4, (0x03, 0x0C): 2}[request[6], request[7]]
        assert request[8 + head : 8 + head + 3 * matrix.columns] == b"\1\2\3" * matrix.columns
    assert (sim.sent[-1][6], sim.sent[-1][7]) in ((0x0F, 2), (0x03, 0x0A))
    device.frame({led[0]: (1, 2, 3) for led in leds})
    assert len(sim.sent) == matrix.rows + 1


def test_razer_tastatur_trifft_die_tasten():
    sim = demo.RazerSim(0x0203)
    device = razer.RazerDevice(sim, razer.catalog()[0x0203], sleep=lambda s: None)
    device.frame({zone_of(0x04): (9, 8, 7)})  # A: Reihe 3, Spalte 2
    row = next(r for r in sim.sent if r[7] == 0x0B and r[9] == 3)
    assert row[12 + 6 : 12 + 9] == b"\x09\x08\x07" and not any(row[12 : 12 + 6])


def test_razer_im_studio(run):
    sim = demo.RazerSim()
    manager = run(demo.razer_node(sim))
    manager.studio.change(plain())
    until(lambda: any(r[6:8] == b"\x0f\x03" for r in sim.sent))
    sim.sent.clear()
    manager.studio.change({"on": False})
    until(lambda: any(r[6:8] == b"\x0f\x02" and r[10] == 3 for r in sim.sent))
    assert not any(r[6:8] == b"\x0f\x02" and r[8] == razer.STORE for r in sim.sent)  # der Effekt im Gerät bleibt, wie er war


# ---- SteelSeries ----


def test_steelseries_maus_speichert_studiofarben_nicht(run):
    sim = demo.SteelSeriesSim()
    manager = run(demo.steelseries_node(sim))
    save = bytes(sim.profile["save_command"]["command"])
    sim.sent.clear()
    manager.studio.change(plain("#112233"))
    until(lambda: any(b"\x11\x22\x33" in s for s in sim.sent))
    manager.studio.change({"on": False})
    time.sleep(0.5)
    assert not any(s.startswith(save) and not any(s[len(save):]) for s in sim.sent)


@pytest.mark.parametrize("pid", sorted(apex.MODELS))
def test_apex_farben(run, pid):
    sim = demo.ApexSim(pid)
    manager = run(demo.apex_node(sim))
    manager.studio.change(plain())
    until(lambda: sim.keys.get(0x04) == b"\x10\x20\x30" and sim.keys.get(0xE0) == b"\x10\x20\x30")
    manager.studio.change({"on": False})
    until(lambda: sim.own)


def test_apex_neue_firmware_und_helligkeit(run):
    sim = demo.ApexSim(0x1614, firmware=b"1.19.7")
    manager = run(demo.apex_node(sim))
    state = manager.snapshot[0]
    assert state["firmware"] == "1.19.7" and "screen" not in state["caps"] and state["settings"]["brightness"] == 7
    manager.submit(state["id"], "brightness", 3)
    until(lambda: sim.brightness == 3)
    manager.studio.change(plain())
    until(lambda: 0x40 in sim.commands)
    assert 0x4B in sim.commands and 0x3A not in sim.commands


# ---- Displays ----


def test_seiten_und_zeilen():
    rows = bytearray(128 * 40 // 8)
    rows[9 * 16] = 0x80  # x 0, y 9
    rows[0] = 0x01  # x 7, y 0
    found = apex.pages(bytes(rows), 128, 40)
    assert found[128] == 0b10 and found[7] == 1 and sum(map(bool, found)) == 2


@pytest.mark.parametrize("build", ["rows", "pages", "lcd"])
def test_bild_kommt_am_display_an(run, build):
    sim = demo.LcdSim() if build == "lcd" else demo.ApexSim(0x1610 if build == "rows" else 0x1640)
    manager = run(demo.lcd_node(sim) if build == "lcd" else demo.apex_node(sim))
    state = manager.snapshot[0]
    screen = state["caps"]["screen"]
    rows = bytes(range(1, 9)) * (screen["width"] * screen["height"] // 64) + bytes(screen["width"] * screen["height"] // 8 % 8)
    manager.show_screen(state["id"], rows)
    until(lambda: any(sim.screen))
    assert sim.screen == (rows if build == "rows" else apex.pages(rows, screen["width"], screen["height"]))
    manager.show_screen(state["id"], None)
    until(lambda: not any(sim.screen))


def test_leds_ohne_taste_haben_eigene_nummern():
    assert all(led >= EXTRA for led, _, _ in studio.matrix_leds(2, 4))


def test_licht_umschalten_nimmt_das_geraet_aus_dem_studio(run):
    sim = demo.G915Sim()
    manager = run(*demo.g915_nodes(sim))
    manager.studio.change(plain())
    until(lambda: sim.keys.get(23) == b"\x10\x20\x30")
    manager.toggle_light("logitech-g915")
    until(lambda: manager.snapshot[0]["settings"]["lighting"]["effect"] == "off" and sim.zones[0][0] == 0)
    until(lambda: not next(iter(next(iter(manager.workers.values())).units.values())).live)
    sim.keys.clear()
    manager.toggle_light("logitech-g915")
    until(lambda: sim.keys.get(23) == b"\x10\x20\x30")
    assert manager.studio.config["skip"] == []


@pytest.mark.parametrize(("kind", "count"), [("mouse", 1), ("mouse", 2), ("mouse", 13), ("mousemat", 15), ("headset", 2), ("accessory", 4)])
def test_leds_liegen_auf_der_zeichnung(kind, count):
    found = studio.around(kind, list(range(1000, 1000 + count)))
    width, height = found["size"]
    assert len({(x, y) for _, x, y in found["list"]}) == count
    assert all(0 <= x <= width and 0 <= y <= height for _, x, y in found["list"])


# ---- Was bei der Prüfung aufgefallen ist ----


def test_langsames_geraet_kommt_trotz_bildern_zum_einstellen(run):
    sim = demo.G915Sim()
    manager = run(*demo.g915_nodes(sim))
    device_id = manager.snapshot[0]["id"]
    worker = manager._owner(device_id)
    draw = worker.draw
    worker.draw = lambda *args: (time.sleep(0.08), draw(*args))  # ein Bild dauert länger als der Abstand zum nächsten
    manager.studio.change({"on": True, "fps": 30, "scenes": [{"name": "W", "layers": [studio.layer("wave", speed=100)]}]})
    until(lambda: worker.latest)
    manager.submit(device_id, "brightness", 30)
    until(lambda: manager.snapshot[0]["settings"]["brightness"] == 30, 3)


@pytest.mark.parametrize("node, sim, key, value", [
    (demo.steelseries_node, demo.SteelSeriesSim, "rate", 500), (demo.asus_node, lambda: demo.AsusSim(asus.find(0x1A68)), "rate", 500)])
def test_einstellen_speichert_die_studiofarben_nicht(run, node, sim, key, value):
    port = sim()
    manager = run(node(port))
    device_id = manager.snapshot[0]["id"]
    worker, order = manager._owner(device_id), []
    manager.studio.change(plain())
    until(lambda: worker.painting)
    draw, write = worker.panel.draw, worker._set
    worker.panel.draw = lambda colors: (order.append("bild" if colors else "eigenes"), draw(colors))
    worker._set = lambda *args: (order.append("einstellen"), write(*args))
    manager.submit(device_id, key, value)
    until(lambda: "einstellen" in order and order[-1] == "bild")
    place = order.index("einstellen")
    assert order[place - 1] == "eigenes" and order[place + 1] == "bild"


def test_licht_kommt_nach_pause_und_neuverbindung_wieder(run):
    sim = demo.G915Sim()
    manager = run(*demo.g915_nodes(sim))
    worker = manager._owner(manager.snapshot[0]["id"])
    unit = next(iter(worker.units.values()))
    manager.studio.change({"on": True, "scenes": [{"name": "W", "layers": [studio.layer("wave", speed=90)]}]})
    until(lambda: unit.live)
    unit.dimmed = True
    unit.ready, unit.next_check = False, 0
    until(lambda: unit.ready and unit.live and not unit.dimmed)


def test_ausschalten_waehrend_die_tastatur_schlaeft(run):
    sim = demo.G915Sim()
    manager = run(*demo.g915_nodes(sim))
    worker = manager._owner(manager.snapshot[0]["id"])
    unit = next(iter(worker.units.values()))
    manager.studio.change(plain())
    until(lambda: unit.live and unit.lighting.controlled)
    unit.ready, unit.next_check = False, time.monotonic() + 1
    manager.studio.change({"on": False})
    time.sleep(0.3)
    assert unit.owed
    until(lambda: unit.ready and not unit.owed)
    assert not unit.lighting.controlled


BROKEN = [None, [], {"scenes": []}, {"scenes": [{"name": "x"}]}, {"current": 99}, {"fps": 0}, {"places": {"a": []}}, {"skip": None},
          {"scenes": [{"name": "x", "layers": [{}, None, {"effect": "gibtsnicht"}, {"effect": "wave", "colors": ["", "#fff", None]}]}]},
          {"scenes": [{"name": "x", "layers": [{"effect": "wave", "speed": "schnell", "size": None, "angle": float("nan"), "keys": 3, "targets": 4}]}]}]


@pytest.mark.parametrize("stored", BROKEN)
def test_beschaedigte_einstellungen(stored):
    found = studio.clean(stored)
    assert studio.clean(found) == found and found["scenes"] and 5 <= found["fps"] <= 30
    studio.Scene(found["scenes"][found["current"]]["layers"], {"a": studio.matrix_leds(1, 5)}, found["places"], {}).frame(1)


def test_fertige_szenen_bleiben_wie_sie_sind():
    assert studio.clean(studio.defaults()) == studio.defaults()


def test_akkustand_je_geraet():
    layers = [studio.layer("battery", colors=["#ffffff"])]
    leds = {"voll": studio.matrix_leds(1, 10), "halb": studio.matrix_leds(1, 10), "kabel": studio.matrix_leds(1, 10)}
    frame = studio.Scene(layers, leds, {}, {"voll": 100, "halb": 50}).frame(0)
    lit = {d: sum(c[0] > 200 for c in colors.values()) for d, colors in frame.items()}
    assert lit == {"voll": 10, "halb": 5, "kabel": 0}


def test_orte_anderer_klassen_passen_zur_zeichnung():
    mouse = studio.settle({"kind": "matrix", "fps": 5, "list": [[0, 0.5, 0.6], [1, 0.5, 3.4]]}, "mouse", "slim")
    assert mouse["kind"] == "mouse" and mouse["size"] == [6.2, 9.2] and [led[1] for led in mouse["list"]] == [3.1, 3.1]
    keys = studio.settle({"kind": "keys", "fps": 5, "list": [[zone_of(4), 0, 0]]}, "keyboard", "full")
    assert keys["list"][0][1:] == next([x, y] for zone, x, y in studio.key_leds("full") if zone == zone_of(4))


# ---- Farbwelten, Maus und Musik ----


@pytest.mark.parametrize("name", templates.PALETTES)
def test_farbwelten(name):
    """Umgefärbte Vorlagen bleiben gültig, hell bleibt hell und dunkel bleibt dunkel."""
    for entry in templates.catalog():
        layers = templates.recolor(templates.fit(entry["layers"], ["k"]), name)
        assert studio.clean({"scenes": [{"name": "x", "layers": layers}]})["scenes"][0]["layers"] == layers
        for old, new in zip(templates.fit(entry["layers"], ["k"]), layers, strict=True):
            for before, after in zip(old["colors"], new["colors"], strict=True):
                assert (max(studio.rgb(before)) < 115) >= (max(studio.rgb(after)) < 80)


def test_leds_der_basilisk_liegen_an_ihrem_platz():
    leds = razer.RazerDevice(demo.RazerSim(0x00AA), razer.catalog()[0x00AA]).leds
    (_, wheel_x, wheel_y), (_, logo_x, logo_y), *strip = leds["list"]
    assert (wheel_x, logo_x) == (3.1, 3.1) and wheel_y < logo_y and len(strip) == 11
    assert strip[0][1] < 3.1 < strip[-1][1] and max(led[2] for led in strip) > logo_y


def test_orte_passen_zur_zahl_der_leds():
    for pid, plan in razer.places().items():
        matrix = razer.matrices()[int(pid, 16)]
        assert sum(int(part.partition(":")[2] or 1) for part in plan) == matrix.columns and matrix.rows == 1


def test_klick_leuchtet_auf_der_maus_und_nicht_auf_der_tastatur():
    devices = {"k": studio.key_leds("full"), "m": [tuple(led) for led in studio.around("mouse", list(range(13)))["list"]]}
    scene = studio.Scene([studio.layer("touch")], devices, {}, {}, taps=lambda t: [(2001, 0.02, 1)])
    frame = scene.frame(0)
    assert any(map(any, frame["m"].values())) and not any(map(any, frame["k"].values()))
    scene = studio.Scene([studio.layer("splash", size=100)], devices, {}, {}, taps=lambda t: [(1, 0.05, 1)])
    assert scene.typed and any(map(any, scene.frame(0)["k"].values()))


def test_musikpegel_folgt_dem_ton():
    low = [math.sin(math.tau * 100 * i / listen.RATE) for i in range(listen.SIZE)]
    high = [math.sin(math.tau * 4000 * i / listen.RATE) for i in range(listen.SIZE)]
    levels, bass = listen.Meter().feed(low)
    assert levels.index(max(levels)) <= 2 and bass > 0.4
    levels, bass = listen.Meter().feed(high)
    assert levels.index(max(levels)) >= 9 and bass < 0.1
    assert listen.Meter().feed([0.0] * listen.SIZE) == listen.SILENCE
    scene = studio.Scene([studio.layer("spectrum")], {"k": studio.key_leds("full")}, {}, {}, sound=lambda t: listen.SILENCE)
    assert scene.heard and sum(map(sum, scene.frame(0)["k"].values())) < 1500


def test_mithoeren_nur_solange_noetig():
    """Ein Programm, das endlos denselben Ton schickt, statt des Soundservers"""
    code = ("import array, math, sys, time\nwhile True:\n sys.stdout.buffer.write(array.array('h', [int(20000 * math.sin(math.tau * 100 * i / 12000)) "
            "for i in range(1200)]).tobytes()); sys.stdout.flush(); time.sleep(0.05)")
    ear = listen.Listener((sys.executable, "-c", code))
    ear.IDLE = 1.0
    ear.use()
    until(lambda: ear.now[1] > 0.5)
    until(lambda: not ear.active, 4)
    assert ear.now == listen.SILENCE
    missing = listen.Listener(("gibt-es-nicht",))
    missing.use()
    assert not missing.active
