import json
import time

import pytest

from desktopmanager.core import hidpp, power
from desktopmanager.core.config import Config, History, autostart_file, set_autostart
from desktopmanager.core.demo import G915Sim, RapooSim, g915_nodes, rapoo_node
from desktopmanager.core.hid import NoAccess
from desktopmanager.core.manager import Manager, _merge_system

MOUSE, KEYBOARD = "rapoo-vt0-pro-4k-b", "logitech-g915"


def wait(check, seconds=6):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if result := check():
            return result
        time.sleep(0.02)
    raise AssertionError("Zeit abgelaufen")


class Rig:
    def __init__(self):
        self.mouse, self.keyboard = RapooSim(), G915Sim()
        self.nodes = [rapoo_node(self.mouse), *g915_nodes(self.keyboard)]
        self.messages = []
        self.manager = Manager(Config(), History(), scan=lambda: list(self.nodes), system=False,
                               message=lambda *m: self.messages.append(m))

    def state(self, device_id):
        return next((s for s in self.manager.devices() if s["id"] == device_id), None)

    def ready(self, device_id):
        return wait(lambda: (s := self.state(device_id)) and s["online"] and s["configurable"] and s)

    def send(self, device_id, key, value):
        self.messages.clear()
        self.manager.submit(device_id, key, value)
        return wait(lambda: next((m for m in self.messages if m[:2] == (device_id, key)), None))[2]


@pytest.fixture
def rig():
    rig = Rig()
    rig.manager.start()
    yield rig
    rig.manager.stop()


def test_beide_geraete_mit_akku(rig):
    mouse, keyboard = rig.ready(MOUSE), rig.ready(KEYBOARD)
    assert mouse["battery"]["percent"] == 73 and keyboard["battery"]["percent"] > 80
    assert (mouse["link"], keyboard["link"], keyboard["name"]) == ("radio", "radio", "Logitech G915")
    assert not any(f in (1, 5) for feature, f, _ in rig.keyboard.calls if feature == hidpp.RGB_EFFECTS)
    assert rig.mouse.writes == [] and not rig.keyboard.host_mode  # ohne Auftrag wird nichts verändert


def test_maus_einstellen_und_sichern(rig):
    rig.ready(MOUSE)
    assert rig.send(MOUSE, "sleep", 25) == ""
    assert rig.state(MOUSE)["settings"]["sleep"] == 25
    original = rig.manager.config.data["presets"][MOUSE]["Vor DesktopManager"]
    assert original["sleep"] == 10
    assert rig.send(MOUSE, "preset", original) == ""
    assert rig.state(MOUSE)["settings"]["sleep"] == 10
    assert "außerhalb" in rig.send(MOUSE, "sleep", 500)


def test_kabel_und_empfaenger_sind_ein_geraet(rig):
    rig.ready(MOUSE)
    rig.mouse.asleep = True
    cable = RapooSim(percent=80)
    rig.nodes.append(rapoo_node(cable, pid=0x4425, path="/dev/demo9"))
    rig.manager.rescan()
    state = wait(lambda: (s := rig.state(MOUSE))["link"] == "cable" and s["configurable"] and s)
    assert state["battery"]["percent"] == 80
    assert len([s for s in rig.manager.devices() if s["vendor"] == "rapoo"]) == 1


def test_licht_kommt_nach_dem_aufwachen_zurueck(rig):
    rig.ready(KEYBOARD)
    assert rig.send(KEYBOARD, "lighting", {"source": "app", "effect": "static", "color": "#00ff00"}) == ""
    assert rig.keyboard.zones[0][:4] == b"\x01\x00\xff\x00"
    rig.keyboard.zones.clear()
    rig.keyboard.push(hidpp.WIRELESS_STATUS, 0, b"\1\1\1")
    wait(lambda: rig.keyboard.zones.get(0, b"")[:4] == b"\x01\x00\xff\x00")
    assert rig.send(KEYBOARD, "lighting", {"source": "keyboard"}) == ""
    assert not rig.keyboard.host_mode and not rig.keyboard.controlled


def test_licht_umschalten(rig):
    rig.ready(KEYBOARD)
    rig.send(KEYBOARD, "lighting", {"source": "app", "effect": "wave", "color": "#00ff00"})
    for effect in (0, 4):
        rig.messages.clear()
        rig.manager.toggle_light(KEYBOARD)
        wait(lambda: rig.messages)
        assert rig.keyboard.zones[0][0] == effect


def test_g_tasten(rig):
    rig.ready(MOUSE), rig.ready(KEYBOARD)
    assert rig.send(KEYBOARD, "g_keys", {"enabled": True, "layer": 0, "map": {"1": {"2": {"type": "dpi"}}}}) == ""
    assert rig.keyboard.diverted and rig.keyboard.host_mode
    rig.keyboard.push(hidpp.M_KEYS, 0, b"\2")
    wait(lambda: rig.keyboard.m_leds == 2)
    rig.keyboard.push(hidpp.G_KEYS, 0, b"\2\0\0\0")
    wait(lambda: rig.state(MOUSE)["settings"]["stage"] == 2)


def test_ausstecken_und_wiederkommen(rig):
    rig.ready(MOUSE)
    nodes, rig.nodes = rig.nodes, rig.nodes[1:]
    rig.mouse.gone = True
    wait(lambda: rig.state(MOUSE) is None)
    rig.mouse.gone, rig.nodes = False, nodes
    rig.manager.rescan()
    rig.ready(MOUSE)


def test_beenden_gibt_die_tastatur_frei():
    rig = Rig()
    rig.manager.start()
    rig.ready(KEYBOARD)
    rig.send(KEYBOARD, "lighting", {"source": "app", "effect": "static"})
    rig.manager.stop()
    assert not rig.keyboard.host_mode and not rig.keyboard.controlled


def test_ohne_zugriff(rig, monkeypatch):
    port = RapooSim()
    node = rapoo_node(port, pid=0x4425, path="/dev/gibtsnicht")
    monkeypatch.setattr(type(node), "open", lambda self: (_ for _ in ()).throw(NoAccess(13, "x")))
    rig.nodes = [node]
    rig.manager.rescan()
    assert wait(lambda: (s := rig.state(MOUSE)) and not s["access"] and s)["battery"] is None


def battery(**fields):
    base = {"key": "b", "name": "x", "vendor": "logitech", "kind": "keyboard", "percent": 60, "charging": False,
            "bluetooth": False, "pid": 0x407C}
    return power.SystemBattery(**{**base, **fields})


def test_systemakku_ergaenzt():
    devices = {}
    _merge_system(devices, battery(vendor="rapoo", key="ralemo", name="Rapoo Ralemo", bluetooth=True, pid=0x4000))
    assert devices["system-ralemo"]["link"] == "bluetooth" and devices["system-ralemo"]["battery"]["percent"] == 60
    locked = {KEYBOARD: {"id": KEYBOARD, "access": False, "online": False, "battery": None}}
    _merge_system(locked, battery(), KEYBOARD)
    assert locked[KEYBOARD]["battery"]["percent"] == 60 and locked[KEYBOARD]["online"]


def test_kernel_akku(tmp_path):
    device = tmp_path / "devices/0003:046D:C547.0004/0003:046D:407C.000C/power_supply/hidpp_battery_0"
    device.mkdir(parents=True)
    for name, value in {"scope": "Device", "model_name": "G915 Keyboard", "capacity": "99", "status": "Full"}.items():
        (device / name).write_text(value + "\n")
    folder = tmp_path / "class"
    folder.mkdir()
    (folder / "hidpp_battery_0").symlink_to(device)
    (folder / "AC").mkdir()
    found = power.kernel_batteries(folder)
    assert [(b.pid, b.percent, b.kind, b.vendor) for b in found] == [(0x407C, 99, "keyboard", "logitech")]


def test_bluez():
    def entry(name, connected=True, **more):
        return {"org.bluez.Device1": {"Alias": {"data": name}, "Connected": {"data": connected},
                                      "Icon": {"data": "input-mouse"}, "Modalias": {"data": "usb:v24AEp4015d0110"}},
                **more}

    level = {"org.bluez.Battery1": {"Percentage": {"data": 45}}}
    reply = {"data": [{"/a": entry("Rapoo BT5.0 Mouse", **level), "/b": entry("Rapoo aus", False, **level),
                       "/c": {"org.bluez.Device1": {"Alias": {"data": "Kopfhörer"}, "Connected": {"data": True}}, **level}}]}
    found = power.parse_bluez(reply)
    assert [(b.name, b.percent, b.kind, b.vendor) for b in found] == [("Rapoo BT5.0 Mouse", 45, "mouse", "rapoo")]


def test_restlaufzeit():
    history = History()
    now = time.time()
    for hours, percent, charging in ((30, 50, True), (20, 90, False), (10, 80, False), (0, 70, False)):
        history.add("x", percent, charging, now - hours * 3600)
    assert history.hours_left("x") == pytest.approx(70, abs=1)
    assert History().hours_left("x") == pytest.approx(70, abs=1)
    assert history.hours_left("unbekannt") is None


def test_defekte_konfiguration_wird_aufgehoben():
    config = Config()
    config.save()
    config.path.write_text("{kaputt")
    assert Config().data["theme"] == "tafkardarso"
    assert config.path.with_suffix(".defekt").read_text() == "{kaputt"


def test_autostart():
    set_autostart(True)
    assert "--tray" in autostart_file().read_text()
    set_autostart(False)
    assert not autostart_file().exists()


def test_status_wartet_nicht_auf_akkus_die_nie_kommen(capsys):
    """Das MMX 100 am Funk-Adapter meldet keinen Akku."""
    from desktopmanager import app

    manager = app._manager(True)
    begin = time.monotonic()
    assert app._status(manager, True) == 0
    devices = json.loads(capsys.readouterr().out)
    assert any(d["battery"] is None for d in devices)
    assert any(d["battery"] for d in devices)
    assert time.monotonic() - begin < 7
