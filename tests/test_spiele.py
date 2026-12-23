"""Spiele steuern das Licht: jede Schnittstelle, die Übersetzung auf die Geräte und das Einrichten in Proton."""

import json
import socket
import time
import urllib.error
import urllib.request

import pytest

from desktopmanager.core import openrgb, studio
from desktopmanager.core.games import Games, chroma, clean, gamesense, proton, states
from desktopmanager.core.games.frame import G_KEY, LOGO, Frame, address, key_at, render, spots
from desktopmanager.core.keys import boards, zone_of

RED, GREEN, BLUE = (255, 0, 0), (0, 255, 0), (0, 0, 255)
A, W, F1 = 0x04, 0x1A, 0x3A


def device(kind="keyboard", leds=None, name="k", **settings):
    leds = leds or studio.public(studio.key_leds("g915"), "keys")
    return {"id": name, "name": f"Gerät {name}", "kind": kind, "online": True, "battery": None, "caps": {"leds": leds}, "settings": settings}


MOUSE = device("mouse", {**studio.public([(0, 3.1, 2.0), (1, 3.1, 7.5)], "mouse"), "size": [6.2, 9.2]}, "m")


def until(check, seconds=5):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if found := check():
            return found
        time.sleep(0.01)
    raise AssertionError("Zeit abgelaufen")


@pytest.fixture
def games(tmp_path):
    found = Games(clean({"openrgb": True}), lambda: [device(), MOUSE], {"chroma": 0, "local": 0, "bridge": 0, "openrgb": 0})
    found.library.home = tmp_path
    found.apply()
    assert not found.problems
    yield found
    found.stop()


def call(games, path, body=None, method="POST", port="local", **headers):
    data = body if isinstance(body, bytes) else json.dumps(body).encode() if body is not None else None
    target = path if path.startswith("http") else f"http://127.0.0.1:{games.ports[port]}{path}"
    request = urllib.request.Request(target, data, headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=5) as answer:
            return answer.status, json.loads(answer.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


def shown(games, dev=None):
    found = games.current()
    return render(found[1], dev or device()) if found else None


# ---- Tasten ----


def test_jede_taste_hat_eine_led():
    for form in ("g915", "full"):
        for key in boards()[form]["keys"]:
            if key["usage"]:
                assert address(key["zone"]) == key["usage"]
    assert address(180) == G_KEY + 1 and address(210) == LOGO
    for usage, (u, v) in spots().items():
        assert key_at(u, v) == usage


def test_raster_von_chroma_kennt_jede_taste_der_g915():
    missing = {address(k["zone"]) for k in boards()["g915"]["keys"]} - set(chroma.GRID.values())
    assert not missing
    assert chroma.GRID[3, 2] == A and chroma.GRID[2, 3] == W


# ---- Chroma ----


def test_chroma_von_der_anmeldung_bis_zum_abschied(games):
    assert call(games, "/razer/chromasdk", method="GET", port="chroma")[1]["version"]
    status, session = call(games, "/razer/chromasdk", {"title": "Testspiel"}, port="chroma")
    assert status == 200 and session["sessionid"]
    uri = session["uri"].replace("localhost", "127.0.0.1")
    assert games.current() is None  # angemeldet, aber noch ohne Farben
    assert call(games, uri + "/keyboard", {"effect": "CHROMA_STATIC", "param": {"color": 0x0000FF}}, "PUT")[1] == {"result": 0}
    assert set(shown(games).values()) == {RED}
    assert set(shown(games, MOUSE).values()) == {RED}  # an die Maus hat das Spiel nicht gedacht

    grid = [[0] * 22 for _ in range(6)]
    grid[3][2] = 0xFF0000
    made = call(games, uri + "/keyboard", {"effect": "CHROMA_CUSTOM", "param": grid})[1]
    assert made["result"] == 0 and set(shown(games).values()) == {RED}  # POST legt nur an
    assert call(games, uri + "/effect", {"id": made["id"]}, "PUT")[1] == {"result": 0}
    colors = shown(games)
    assert colors[zone_of(A)] == BLUE and colors[zone_of(W)] == (0, 0, 0)
    assert call(games, uri + "/effect", {"id": made["id"]}, "DELETE")[1] == {"result": 0}
    assert call(games, uri + "/effect", {"id": made["id"]}, "PUT")[1]["result"] != 0

    assert call(games, uri + "/heartbeat", method="PUT")[1] == {"tick": 1}
    assert call(games, uri, method="DELETE")[1] == {"result": 0}
    assert games.current() is None
    assert call(games, uri + "/heartbeat", method="PUT")[0] == 404


@pytest.mark.parametrize("body", [
    {}, {"effect": "CHROMA_CUSTOM", "param": [[1]]}, {"effect": "CHROMA_STATIC"}, {"effect": "CHROMA_STATIC", "param": {"color": "rot"}},
    {"effect": "CHROMA_CUSTOM", "param": [[float("inf")] * 22] * 6}, {"effect": 7}, {"effect": "CHROMA_CUSTOM_KEY", "param": {"color": [], "key": 3}},
    {"effects": [{"effect": "X"}, 5]},
])
def test_chroma_haelt_unsinn_aus(games, body):
    uri = call(games, "/razer/chromasdk", {}, port="chroma")[1]["uri"]
    status, answer = call(games, uri, None, "GET")
    status, answer = call(games, uri + "/keyboard", body, "PUT")
    results = answer.get("results", [answer])
    assert status == 200 and all(r["result"] for r in results)
    assert games.current() is None


def test_chroma_taste_ueberdeckt_flaeche():
    grid, over = [[0x00FF00] * 22 for _ in range(6)], [[0] * 22 for _ in range(6)]
    over[2][3] = 0x01000000 | 0x0000FF
    effect = chroma.Effect("keyboard", {"effect": "CHROMA_CUSTOM_KEY", "param": {"color": grid, "key": over}})
    assert effect.keys[W] == RED and effect.keys[A] == GREEN


@pytest.mark.parametrize("name", ["SPECTRUMCYCLING", "WAVE", "BREATHING"])
def test_chroma_bewegt_sich(name):
    session = chroma.Session("x")
    session.show(chroma.Effect("keyboard", {"effect": f"CHROMA_{name}", "param": {"color1": 255, "color2": 0xFF00}}))
    assert session.moving and session.frame(0.2).cells != session.frame(1.4).cells


def test_ohne_lebenszeichen_kehrt_das_licht_zurueck(games):
    session = chroma.Session("x")
    session.show(chroma.Effect("keyboard", {"effect": "CHROMA_STATIC", "param": {"color": 255}}))
    games.add(session)
    assert games.current()
    session.seen -= chroma.SILENCE + 1
    assert games.current() is None


def test_webseiten_kommen_nicht_heran(games):
    assert call(games, "/razer/chromasdk", {}, port="chroma", Origin="https://example.org")[0] == 403
    assert call(games, "/razer/chromasdk", {}, port="chroma", Host="example.org")[0] == 403
    assert call(games, "/razer/chromasdk", b"{kaputt", port="chroma")[0] == 400
    assert not games.sources


# ---- GameSense ----


def bind(games, *handlers, event="HEALTH"):
    assert call(games, "/bind_game_event", {"game": "TEST", "event": event, "handlers": list(handlers)})[0] == 200


def send(games, value, event="HEALTH", **data):
    assert call(games, "/game_event", {"game": "TEST", "event": event, "data": {"value": value, **data}})[0] == 200


FADE = {"gradient": {"zero": {"red": 255, "green": 0, "blue": 0}, "hundred": {"red": 0, "green": 255, "blue": 0}}}


def test_gamesense_balken_auf_den_funktionstasten(games):
    bind(games, {"device-type": "keyboard", "zone": "function-keys", "color": FADE, "mode": "percent"},
         {"device-type": "mouse", "zone": "logo", "color": {"red": 0, "green": 0, "blue": 255}, "mode": "color"})
    assert games.current() is None
    send(games, 50)
    colors = shown(games)
    assert [bool(any(colors[zone_of(F1 + i)])) for i in range(12)] == [True] * 6 + [False] * 6
    assert set(shown(games, MOUSE).values()) == {BLUE}
    send(games, 0)
    assert not any(any(c) for c in shown(games).values())


def test_gamesense_bereiche_blinken_und_bild(games):
    bind(games, {"device-type": "rgb-per-key-zones", "custom-zone-keys": [A, W], "mode": "color",
                 "color": [{"low": 0, "high": 10, "color": {"red": 255, "green": 0, "blue": 0}}], "rate": {"frequency": 1, "repeat_limit": 1}})
    send(games, 5)
    assert shown(games)[zone_of(A)] == RED
    game = games.gamesense.known["TEST"]
    game.values["HEALTH"] = 5, {}, time.monotonic() - 0.7
    assert shown(games)[zone_of(A)] == (0, 0, 0)
    bind(games, {"device-type": "rgb-per-key-zones", "mode": "partial-bitmap", "excluded-events": ["HEALTH"]}, event="ALLES")
    game.values["HEALTH"] = 5, {}, time.monotonic()
    send(games, 1, "ALLES", frame={"bitmap": [[0, 0, 255]] * 132})
    colors = shown(games)
    assert colors[zone_of(A)] == RED and colors[zone_of(F1)] == BLUE


def test_gamesense_haelt_unsinn_aus(games):
    assert call(games, "/game_event", {"game": "klein", "event": "X"})[0] == 400
    assert call(games, "/bind_game_event", {"game": "TEST", "event": "X", "handlers": [3, "{"]})[0] == 400
    bind(games, {"device-type": "keyboard", "zone": "gibt-es-nicht", "color": 5, "mode": "percent"}, {"device-type": "rgb-0-zone"})
    send(games, 5)
    assert not games.current()


def test_jede_zone_von_gamesense_gibt_es():
    known = set(gamesense.GROUPS["all"]) | {0x31}
    assert set(gamesense.SINGLE.values()) <= known
    for name in ("function-keys", "main-keyboard", "keypad", "number-keys", "macro-keys", "nav-cluster", "arrows"):
        assert gamesense.GROUPS[name]


# ---- Spielstand ----


def strike(life=100, clip=30, **values):
    return {"map": {"name": "de_dust2"}, "round": values.get("round", {}), "player": {
        "activity": values.get("activity", "playing"), "team": "CT", "state": {"health": life, "flashed": values.get("flashed", 0)},
        "weapons": {"weapon_1": {"state": "active", "ammo_clip": clip, "ammo_clip_max": 30}}}}


def test_counter_strike_zeigt_leben_und_munition(games):
    assert call(games, "/spielstand/cs2", strike(50, 15))[0] == 200
    colors = shown(games)
    lit = lambda first, count: sum(any(colors[zone_of(first + i)]) for i in range(count))
    assert lit(0x1E, 10) == 5 and lit(F1, 12) == 6
    call(games, "/spielstand/cs2", strike(flashed=255))
    assert set(shown(games).values()) == {(255, 255, 255)}
    call(games, "/spielstand/cs2", strike(round={"bomb": "planted"}))
    assert games.current()[0].moving
    call(games, "/spielstand/cs2", strike(activity="menu"))
    assert games.current() is None


def test_dota_zeigt_leben_und_mana(games):
    call(games, "/spielstand/dota2", {"map": {"name": "x"}, "player": {"team_name": "radiant"}, "hero": {"alive": True, "health_percent": 100, "mana_percent": 50}})
    colors = shown(games)
    assert colors[zone_of(F1)] == states.BLUE and colors[zone_of(F1 + 11)] == (0, 0, 0)
    assert call(games, "/spielstand/anderes", {})[0] == 404
    assert call(games, "/spielstand/cs2", {"map": 5, "player": [1], "round": "x"})[0] == 200


# ---- Brücke ----


def test_bruecke_nimmt_farben_und_effekte(games):
    with socket.create_connection(("127.0.0.1", games.ports["bridge"])) as link:
        link.sendall(b'{"api":"logitech","app":"C:\\\\Spiele\\\\Rennen-Win64-Shipping.exe"}\n{"keys":{"4":16711680},"base":255,"zones":{"mouse":[[0.5,0.2,65280]]}}\n')
        source, _ = until(games.current)
        assert (source.name, source.api) == ("Rennen", "Logitech LED")
        assert shown(games)[zone_of(A)] == RED and shown(games)[zone_of(W)] == BLUE
        assert set(shown(games, MOUSE).values()) == {GREEN}
        link.sendall(b'{"keys":{"x":1}}\nkaputt\n{"base":65280,"keys":{}}\n')
        until(lambda: set(shown(games).values()) == {GREEN})
    until(lambda: games.current() is None)
    with socket.create_connection(("127.0.0.1", games.ports["bridge"])) as link:
        link.sendall(b'{"api":"chroma","app":"a.exe"}\n{"device":"keyboard","effect":"CHROMA_STATIC","param":{"color":255}}\n')
        until(lambda: games.current() and set(shown(games).values()) == {RED})


# ---- OpenRGB ----


def test_openrgb_programme_sehen_und_faerben_die_geraete(games):
    client = openrgb.Client(("127.0.0.1", games.ports["openrgb"]))
    lights = client.lights()
    assert [light.name for light in lights] == ["Gerät k", "Gerät m"]
    assert [m.name for m in lights[0].modes] == ["Direct"] and lights[0].canvas() == 0
    leds = [led[0] for led in device()["caps"]["leds"]["list"]]
    assert len(lights[0].colors) == len(leds)
    assert games.current() is None
    client.set_colors(lights[0], [0x0000FF] * len(leds))
    assert set(until(lambda: shown(games)).values()) == {RED}
    client.close()
    until(lambda: games.current() is None)


# ---- Vorrang, Geräte, Studio ----


def test_dunkle_und_abgewaehlte_geraete_bleiben_aussen_vor(games):
    assert games.covers(device())
    assert not games.covers(device(lighting={"effect": "off"}))
    games.change({"skip": ["k"]})
    assert not games.covers(device())


def test_ausschalten_schliesst_die_anschluesse(games):
    games.demo()
    assert games.current()
    games.change({"on": False})
    assert games.current() is None and not games.serves("chroma")
    with pytest.raises(OSError):
        call(games, "/razer/chromasdk", method="GET", port="chroma")
    games.change({"on": True})
    assert not games.problems
    assert call(games, "/razer/chromasdk", method="GET", port="chroma")[0] == 200


def test_belegter_anschluss_wird_gemeldet():
    with socket.socket() as other:
        other.bind(("127.0.0.1", 0))
        other.listen()
        games = Games(clean({}), ports={"chroma": other.getsockname()[1], "local": 0, "bridge": 0})
        games.apply()
        assert "belegt" in games.problems["chroma"] and games.serves("local")
        games.stop()


def test_raster_ohne_tastennummern_trifft_die_tasten():
    leds = studio.public(studio.matrix_leds(6, 22), "matrix")
    grid = [[0] * 22 for _ in range(6)]
    grid[3][2] = 255
    effect = chroma.Effect("keyboard", {"effect": "CHROMA_CUSTOM", "param": grid})
    colors = render(Frame(cells=effect.cells), device(leds=leds))
    assert [led for led, color in colors.items() if any(color)] == [1000 + 3 * 22 + 2]


def test_studio_zeigt_das_spiel_und_danach_wieder_die_szene():
    class Manager:
        use_system = False
        config = type("C", (), {"data": {}})

        def __init__(self):
            self.snapshot = [device(), device(name="aus", lighting={"effect": "off"})]
            self.shown = []

        def show_frame(self, name, colors):
            self.shown.append((name, colors))

    manager = Manager()
    found = studio.Studio(manager)
    manager.games = Games(clean({}), lambda: manager.snapshot)
    found.step()
    assert manager.shown == []
    session = chroma.Session("x")
    session.show(chroma.Effect("keyboard", {"effect": "CHROMA_STATIC", "param": {"color": 255}}))
    manager.games.add(session)
    found.step()
    assert [(name, set(colors.values())) for name, colors in manager.shown] == [("k", {RED})]
    assert set(found.preview()["k"].values()) == {RED}
    session.close()
    found.step()
    assert manager.shown[-1] == ("k", None)


# ---- Proton ----

REG = b"WINE REGISTRY Version 2\n;; relative to \\\\Machine\n\n#arch=win64\n\n[Software\\\\Andere] 1700000000\n\"Wert\"=\"\xc3\xa4\"\n"


@pytest.fixture
def steam(tmp_path):
    root = tmp_path / ".local/share/Steam/steamapps"
    prefix = root / "compatdata/42/pfx"
    for folder in ("windows/system32", "windows/syswow64", "ProgramData"):
        (prefix / "drive_c" / folder).mkdir(parents=True)
    (prefix / "system.reg").write_bytes(REG)
    (root / "common/Rennen/bin").mkdir(parents=True)
    (root / "common/Rennen/bin/CUESDK.x64_2019.dll").write_bytes(b"echt")
    (root / "common/Rennen/LogitechLedEnginesWrapper.dll").write_bytes(b"echt")
    (root / "appmanifest_42.acf").write_text('"AppState"\n{\n"appid" "42"\n"name" "Rennen"\n"installdir" "Rennen"\n}')
    (root / "common/Counter-Strike Global Offensive/game/csgo/cfg").mkdir(parents=True)
    (root / "appmanifest_730.acf").write_text('"appid" "730"\n"name" "Counter-Strike 2"\n"installdir" "Counter-Strike Global Offensive"')
    (root / "appmanifest_7.acf").write_text('"appid" "7"\n"name" "Proton 9.0"\n"installdir" "Proton"')
    return tmp_path


def tree(folder):
    return {str(p.relative_to(folder)): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def test_spiel_einrichten_und_spurlos_entfernen(games, steam):
    told = []
    games.library.report = lambda text, error: told.append(error)
    (steam / ".local/share/Steam/steamapps/compatdata/42/pfx/drive_c/windows/system32/LightFX.dll").write_bytes(b"fremd")
    before = tree(steam)
    games.library.scan()
    found = until(lambda: games.library.found)
    assert [g["name"] for g in found] == ["Counter-Strike 2", "Rennen"]
    race = found[1]
    assert race["clues"] == ["CORSAIR", "Logitech"] and not race["guarded"] and not race["ready"]
    for name in ("steam-42", "steam-730"):
        games.library.switch(name, True)
        until(lambda name=name: any(g["id"] == name and g["ready"] for g in games.library.found))
    after = tree(steam)
    hive = next(v for k, v in after.items() if k.endswith("system.reg"))
    assert hive.startswith(REG) and proton.CLSID.encode() in hive
    assert any(k.endswith("CUESDK.x64_2019.dll") and proton.MARK in v for k, v in after.items())
    props = json.loads(next(v for k, v in after.items() if k.endswith("coreProps.json")))
    assert props["address"] == f"127.0.0.1:{games.ports['local']}"
    assert any("gamestate_integration" in k and b"/spielstand/cs2" in v for k, v in after.items())
    for name in ("steam-42", "steam-730"):
        games.library.switch(name, False)
        until(lambda name=name: any(g["id"] == name and not g["ready"] for g in games.library.found))
    assert tree(steam) == before and told == [False] * 4


def test_anti_cheat_bekommt_keine_dll(games, steam):
    folder = steam / ".local/share/Steam/steamapps/common/Rennen"
    (folder / "EasyAntiCheat").mkdir()
    before = tree(steam)
    games.library.scan()
    assert until(lambda: games.library.found)[1]["guarded"]
    games.library.switch("steam-42", True)
    until(lambda: all(g["ready"] for g in games.library.found if g["id"] == "steam-42"))
    assert [k.rsplit("/", 1)[-1] for k in tree(steam).keys() - before.keys()] == ["coreProps.json"]
    assert before.items() <= tree(steam).items()


def test_registry_bleibt_sonst_unveraendert():
    once = proton.registry(REG, present=True)
    assert proton.registry(once, present=True) == once
    assert proton.registry(once, present=False) == REG
    assert b"Wow6432Node" not in proton.registry(REG.replace(b"win64", b"win32"), present=True)


def test_bruecken_liegen_bei_und_tragen_das_kennzeichen():
    for kind, extra in (("x64", "RzChromaSDK64.dll"), ("x86", "RzChromaSDK.dll")):
        for name in (extra, "LogitechLed.dll", "LightFX.dll", "CUESDK.dll", "iCUESDK.dll"):
            assert proton.MARK in (proton.ASSETS / kind / name).read_bytes()


@pytest.mark.parametrize("raw", [None, 5, {"on": 1, "skip": "x"}, {"skip": [1, "a"]}])
def test_beschaedigte_einstellungen(raw):
    assert clean(raw)["skip"] in ([], ["a"])
