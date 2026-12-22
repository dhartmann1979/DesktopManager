"""Mäuse über ratbagd. Der Dienst ist nachgebaut, seine Antworten stammen aus einem echten ratbagd mit Testgerät."""

import json

import pytest
from test_devices import wait

from desktopmanager.core import ratbag
from desktopmanager.core.config import Config, History
from desktopmanager.core.demo import SimNode, SimPort
from desktopmanager.core.manager import Manager
from desktopmanager.core.workers import PanelError

R = "/org/freedesktop/ratbag1"
TYPES = {"Button": [1, 2, 3, 4], "Resolution": []}


def cell(kind, data):
    return {"type": kind, "data": data}


class FakeBus(ratbag.Bus):
    def __init__(self, model="usb:1e7d:2e24:0"):
        super().__init__()
        self.commits, self.refuse = 0, False
        stage = {"IsDefault": cell("b", False), "Resolutions": cell("au", [*range(200, 1000, 100), *range(1000, 4001, 500)]), "Capabilities": cell("au", [2])}
        profile = {"Name": cell("s", ""), "Disabled": cell("b", False), "IsDirty": cell("b", False), "ReportRates": cell("au", [125, 500, 1000]),
                   "AngleSnapping": cell("i", 0), "Debounce": cell("i", -1), "Debounces": cell("au", [])}
        self.objects = {
            R: {"APIVersion": cell("i", 2), "Devices": cell("ao", [f"{R}/device/hidraw3"])},
            f"{R}/device/hidraw3": {"Model": cell("s", model), "Name": cell("s", "Roccat Kone EMP"), "FirmwareVersion": cell("s", "1.02"),
                                    "Profiles": cell("ao", [f"{R}/profile/p0", f"{R}/profile/p1"])},
            f"{R}/profile/p0": {**profile, "Index": cell("u", 0), "IsActive": cell("b", True), "ReportRate": cell("u", 1000),
                                "Resolutions": cell("ao", [f"{R}/resolution/r{i}" for i in range(3)]),
                                "Buttons": cell("ao", [f"{R}/button/b{i}" for i in range(4)]), "Leds": cell("ao", [f"{R}/led/l0"])},
            f"{R}/profile/p1": {**profile, "Index": cell("u", 1), "IsActive": cell("b", False), "ReportRate": cell("u", 125),
                                "Resolutions": cell("ao", [f"{R}/resolution/q0"]), "Buttons": cell("ao", [f"{R}/button/c{i}" for i in range(4)]),
                                "Leds": cell("ao", [f"{R}/led/m0"])},
            **{f"{R}/resolution/{n}": {**stage, "Index": cell("u", i), "IsActive": cell("b", i == 0), "IsDisabled": cell("b", i == 2),
                                       "Resolution": cell("v", cell("u", v))} for n, i, v in (("r0", 0, 400), ("r1", 1, 800), ("r2", 2, 1500), ("q0", 0, 3000))},
            **{f"{R}/led/{n}": {"Index": cell("u", 0), "Modes": cell("au", [0, 1, 2, 3]), "Mode": cell("u", 1), "Color": cell("(uuu)", [255, 0, 0]),
                                "ColorDepth": cell("u", 1), "EffectDuration": cell("u", 1000), "Brightness": cell("u", 80)} for n in ("l0", "m0")},
        }
        for name in "bc":
            for i, mapping in enumerate(([1, cell("u", 1)], [1, cell("u", 2)], [2, cell("u", ratbag.SPECIAL + 7)], [4, cell("a(uu)", [[1, 48]])])):
                self.objects[f"{R}/button/{name}{i}"] = {"Index": cell("u", i), "Mapping": cell("(uv)", mapping), "ActionTypes": cell("au", [0, 1, 2, 3, 4])}

    def call(self, verb, service, path, interface, method, *args):
        if method == "GetAll":
            return json.dumps(cell("a{sv}", [self.objects[path]]))
        if verb == "set-property":
            kind, *values = args
            entry = self.objects[path][method]
            assert entry["type"] == kind
            if self.refuse:
                return ""
            if kind == "(uv)":
                entry["data"] = [int(values[0]), cell(values[1], int(values[2]))]
            elif kind == "v":
                entry["data"] = cell(values[0], int(values[1]))
            elif kind == "(uuu)":
                entry["data"] = [int(v) for v in values]
            else:
                entry["data"] = values[0] == "true" if kind == "b" else int(values[0])
        elif method == "SetActive":
            for other, entry in self.objects.items():
                if other.rpartition("/")[0] == path.rpartition("/")[0] and ("profile" in path or other[-2] == path[-2]):
                    entry["IsActive"]["data"] = other == path
        else:
            assert method == "Commit"
            self.commits += 1
        return ""


@pytest.fixture
def maus(monkeypatch):
    bus = FakeBus()
    monkeypatch.setattr(ratbag, "Bus", lambda: bus)
    messages = []
    nodes = [SimNode(f"/dev/hidraw{i}", 3, 0x1E7D, 0x2E24, "ROCCAT Kone EMP", f"usb-1/input{i}", port=SimPort()) for i in (3, 4)]
    manager = Manager(Config(), History(), scan=lambda: nodes, system=False, message=lambda *m: messages.append(m))
    manager.start()

    def state():
        return next((s for s in manager.devices() if s["id"] == "roccat-2e24"), None)

    def send(key, value):
        messages.clear()
        manager.submit("roccat-2e24", key, value)
        return wait(lambda: messages)[0][2]

    wait(lambda: (s := state()) and (s["configurable"] or s["error"]))
    yield bus, state, send
    manager.stop()


def test_lesen(maus):
    _, state, _ = maus
    found = state()
    assert found["name"] == "Roccat Kone EMP" and found["firmware"] == "1.02"
    settings = found["settings"]
    assert settings["stages"] == [400, 800] and settings["stage"] == 0
    assert (settings["rate"], settings["button_2"], settings["button_3"], settings["color_0"]) == (1000, ratbag.SPECIAL + 7, -1, "#ff0000")
    assert "debounce" not in settings


@pytest.mark.parametrize(("key", "value"), [("rate", 500), ("snap", True), ("button_1", 5), ("button_3", 0), ("button_2", ratbag.SPECIAL + 1),
                                            ("light_0", 3), ("color_0", "#10ff20"), ("brightness_0", 200), ("duration_0", 2500)])
def test_schreiben(maus, key, value):
    bus, state, send = maus
    assert send(key, value) == "" and state()["settings"][key] == value and bus.commits == 1


def test_dpi_stufen(maus):
    _, state, send = maus
    assert send("stages", [600, 1700, 4000]) == "" and state()["settings"]["stages"] == [600, 1500, 4000]
    assert send("stage", 2) == "" and state()["settings"]["stage"] == 2
    assert send("stages", [900]) == "" and state()["settings"]["stages"] == [900] and state()["settings"]["stage"] == 0


def test_profil_wechselt_alle_werte(maus):
    _, state, send = maus
    assert send("profile", 1) == ""
    wait(lambda: state()["settings"]["rate"] == 125)
    assert state()["settings"]["stages"] == [3000]


def test_linksklick_bleibt_und_ablehnung_wird_sichtbar(maus):
    bus, state, send = maus
    assert "Linksklick" in send("button_0", 2)
    bus.refuse = True
    send("rate", 125)
    assert state()["settings"]["rate"] == 1000


def test_dienst_fehlt_oder_kennt_die_maus_nicht(monkeypatch):
    class Gone:
        returncode, stdout, stderr = 1, "", "Call failed: The name org.freedesktop.ratbag1 was not provided by any .service files"

    monkeypatch.setattr(ratbag.subprocess, "run", lambda *a, **k: Gone())
    with pytest.raises(PanelError, match="libratbag"):
        ratbag.RatbagMouse(SimPort(), {}, 0x1E7D, 0x2E24).start()
    with pytest.raises(PanelError, match="kein Einstellprotokoll"):
        ratbag.RatbagMouse(SimPort(), {}, 0x258A, 0x0027, FakeBus()).start()
