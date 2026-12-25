"""Beliebige Logitech-, Razer- und unbekannte Geräte, durchgespielt an Simulatoren auf Byte-Ebene."""

import json
import re
import time
from importlib import resources

import pytest

from desktopmanager.core import brands, controls, demo, hidpp, rapoo, razer
from desktopmanager.core.config import Config, History
from desktopmanager.core.hid import VID_LOGITECH, VID_RAPOO, VID_RAZER, Collection, HidNode
from desktopmanager.core.manager import Manager


def wait(check, seconds=6):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if result := check():
            return result
        time.sleep(0.01)
    raise AssertionError("Zeit abgelaufen")


@pytest.fixture
def start():
    managers = []

    def run(*nodes):
        messages = []
        manager = Manager(Config(), History(), scan=lambda: list(nodes), system=False,
                          message=lambda device, key, text: messages.append((key, text)))
        manager.start()
        managers.append(manager)

        def state(device_id):
            return next((s for s in manager.devices() if s["id"] == device_id), None)

        def ready(device_id):
            return wait(lambda: (s := state(device_id)) and s["configurable"] and s["online"] and s)

        def send(device_id, key, value):
            messages.clear()
            manager.submit(device_id, key, value)
            text = wait(lambda: [m for m in messages if m[0] == key])[0][1]
            return text or state(device_id)["settings"]

        return manager, state, ready, send

    yield run
    for manager in managers:
        manager.stop()


def bolt(port):
    return demo.hidpp_node(port, hidpp.BOLT, "/dev/bolt", "Logitech USB Receiver")


def sent(port, feature, function):
    return [args for f, n, args in port.calls if (f, n) == (feature, function)]


# ---- Logitech ----

def test_maus_am_bolt_empfaenger(start):
    port = demo.mx_master()
    _, _, ready, send = start(bolt(port))
    state = ready("logitech-b034")
    assert state["name"] == "Logitech MX Master 3S" and state["kind"] == "mouse" and state["link"] == "radio"
    assert state["battery"]["percent"] == 62
    dpi = next(c for c in state["caps"]["controls"] if c["key"] == "dpi")
    assert (dpi["min"], dpi["max"], dpi["step"]) == (200, 8000, 50)
    assert send("logitech-b034", "dpi", 1610)["dpi"] == 1600
    assert sent(port, hidpp.DPI, 3)[-1][:3] == bytes([0, 0x06, 0x40])
    assert send("logitech-b034", "smartshift", 50)["smartshift"] == 50
    assert sent(port, hidpp.SMART_SHIFT_2, 2)[-1][:3] == bytes([0, 255, 0])
    assert send("logitech-b034", "wheel_mode", 1)["wheel_mode"] == 1
    # Feines Scrollen (Bit 1) bleibt stehen, wenn nur die Richtung (Bit 2) wechselt
    assert send("logitech-b034", "wheel_invert", True)["wheel_hires"] and sent(port, hidpp.HIRES_WHEEL, 2)[-1][0] == 6
    assert send("logitech-b034", f"button_{0x53}", 0x52)[f"button_{0x53}"] == 0x52
    assert sent(port, hidpp.REMAP, 3)[-1][:5] == bytes([0, 0x53, 0, 0, 0x52])


def test_linksklick_bleibt(start):
    keys = {c["key"] for c in start(bolt(demo.mx_master()))[2]("logitech-b034")["caps"]["controls"]}
    assert f"button_{0x50}" not in keys and f"button_{0x51}" in keys


def test_unmoeglicher_wert(start):
    *_, ready, send = start(bolt(demo.mx_master()))
    ready("logitech-b034")
    assert "nicht möglich" in send("logitech-b034", "wheel_mode", 7)


def test_einstellungen_kehren_nach_dem_aufwachen_zurueck(start):
    port = demo.mx_master()
    _, state, ready, send = start(bolt(port))
    ready("logitech-b034")
    send("logitech-b034", "thumb_invert", True)
    port.online = False
    port.inbox.append(bytes([0x10, 2, 0x41, 0x10, 0x42, 0x34, 0xB0]))
    wait(lambda: not state("logitech-b034")["online"])
    port.table[hidpp.THUMB_WHEEL, 2](b"\0\0")  # vergisst alles
    port.online = True
    port.inbox.append(bytes([0x10, 2, 0x41, 0x10, 0x02, 0x34, 0xB0]))
    ready("logitech-b034")
    wait(lambda: port.table[hidpp.THUMB_WHEEL, 1](b"") == b"\0\1")
    assert len(sent(port, hidpp.DPI, 3)) == 0  # nur was gewählt wurde


def test_schlafende_geraete_stehen_trotzdem_in_der_liste(start):
    port = demo.mx_master()
    port.online = False
    _, state, _, _ = start(bolt(port))
    found = wait(lambda: state("logitech-b034"))
    assert found["name"] == "Logitech MX Master 3S" and not found["online"]


def test_geraetespeicher_oder_app(start):
    """Gaming-Maus: DPI geht erst, wenn DesktopManager steuert, und kommt danach wieder zurück."""
    mode, dpi = [1], [800]

    def set_mode(args):
        mode[0] = args[0]
        return b""

    def set_dpi(args):
        dpi[0] = int.from_bytes(args[1:3], "big")
        return b""

    port = demo.HidppSim({
        (hidpp.ONBOARD, 1): set_mode, (hidpp.ONBOARD, 2): lambda a: bytes(mode), (hidpp.ONBOARD, 4): b"\0\1",
        (hidpp.ONBOARD, 5): lambda a: b"\0\1\1" if a[3] == 0 else b"\xff\xff", (hidpp.DPI, 1): lambda a: b"\0" + bytes.fromhex("0064e06464000000"),
        (hidpp.DPI, 2): lambda a: b"\0" + dpi[0].to_bytes(2, "big") * 2, (hidpp.DPI, 3): set_dpi,
        (hidpp.RATE_EXTENDED, 1): b"\0\x7f", (hidpp.RATE_EXTENDED, 2): b"\3", (hidpp.RATE_EXTENDED, 3): b"",
    }, name="PRO X", ids=(0x40A9, 0xC094))
    manager, _, ready, send = start(demo.hidpp_node(port, 0xC094, "/dev/kabel"))
    state = ready("logitech-c094")
    assert state["caps"]["direct"] and not state["settings"]["direct"] and state["caps"]["onboard"] == [1]
    rate = next(c for c in state["caps"]["controls"] if c["key"] == "rate")
    assert [o[0] for o in rate["options"]] == list(controls.RATES)
    assert "steuern" in send("logitech-c094", "dpi", 1600) and dpi == [800]
    assert send("logitech-c094", "direct", True)["direct"] and mode == [2]
    assert send("logitech-c094", "dpi", 1600)["dpi"] == 1600 and dpi == [1600]
    assert not send("logitech-c094", "direct", False)["direct"] and mode == [1]
    # Über Funk hat dieselbe Maus eine andere Produkt-ID, bleibt aber dasselbe Gerät
    assert manager.config.data["aliases"]["40a9"] == "logitech-c094"


def test_altes_protokoll(start):
    port = demo.HidppSim({}, number=1, name="M705", receiver=0xC52B, pid=0x101B)
    port.old = True
    port.registers = {0x0D: b"\x46\0\x30", 0x01: b"\x02\0\0", 0xF1: b"\1\x17\x05"}
    _, _, ready, send = start(demo.hidpp_node(port, 0xC52B, "/dev/alt", "Logitech USB Receiver"))
    state = ready("logitech-101b")
    assert state["battery"]["percent"] == 70 and state["firmware"] == "17.05" and state["name"] == "Logitech M705"
    assert state["settings"]["side_scroll"] and not state["settings"]["wheel_hires"]
    assert send("logitech-101b", "wheel_hires", True)["wheel_hires"] and port.registers[0x01][0] == 0x42


def test_alte_akkuregister():
    assert hidpp.parse_level_register(b"\5\0\0") == hidpp.Battery(50, False)
    assert hidpp.parse_level_register(b"\3\x25\0").charging
    assert hidpp.parse_charge_register(b"\x64\0\x90").full


def test_headset(start):
    port = demo.headset()
    _, _, ready, send = start(demo.hidpp_node(port, 0x0AB5, "/dev/kopf"))
    state = ready("logitech-0ab5")
    assert state["kind"] == "headset" and state["link"] == "radio" and 50 <= state["battery"]["percent"] <= 60
    assert send("logitech-0ab5", "equalizer", [-4, 1, 0, 0, 3])["equalizer"] == [-4, 1, 0, 0, 3]
    assert sent(port, hidpp.EQUALIZER, 3)[-1][:6] == bytes([2, 0xFC, 1, 0, 0, 3])
    light = {**state["settings"]["lighting"], "source": "app", "effect": "static", "color": "#102030", "logo": "#405060"}
    send("logitech-0ab5", "lighting", light)
    assert sent(port, hidpp.LED_EFFECTS, 8)[-1][0] == 1
    assert [a[:5] for a in sent(port, hidpp.LED_EFFECTS, 3)] == [b"\0\1\x10\x20\x30", b"\1\1\x40\x50\x60"]
    send("logitech-0ab5", "lighting", {**light, "source": "keyboard"})
    assert sent(port, hidpp.LED_EFFECTS, 8)[-1][0] == 0


def test_ausgeschaltetes_headset():
    with pytest.raises(hidpp.Unreachable):
        hidpp.parse_adc(b"\0\0\0")


def test_dpi_liste_mit_schritten():
    answers = [b"\0" + bytes.fromhex("0064 0190 e064 0320 e0c8 07d0 07d0".replace(" ", "")), bytes(16)]
    port = demo.HidppSim({(hidpp.DPI, 1): lambda a: answers[min(a[2], 1)]})
    device = hidpp.HidppDevice(hidpp.Channel(port), hidpp.DIRECT)
    device.discover()
    values = controls._dpi_values(device, hidpp.DPI, 1, 0, 1)
    assert values[:3] == [100, 400, 500] and 800 in values and 1000 in values and values[-1] == 2000


def test_tastaturregler():
    """Tastaturfunktionen, die in keinem der Demo-Geräte stecken."""
    fn, set_fn = demo._cell(b"\0\1")
    light = [bytes([1, 0x0D, 0x3C, 0, 0, 2, 5, 0, 10, 0, 20, 0])]

    def set_light(args):
        light[0] = bytes([args[0], args[1], 0x3C, 0, 0, args[3], *args[4:10]])
        return b""

    os_now = [0]

    def set_os(args):
        os_now[0] = args[1]
        return b""

    def os_info(args):
        return [b"\0\0\x05\0\0\0\0\0", b"\1\0\x20\0\0\0\0\0"][args[0]]

    port = demo.HidppSim({
        (hidpp.FN_SWAP_HOSTS, 0): lambda a: bytes([a[0], fn(a)[1]]), (hidpp.FN_SWAP_HOSTS, 1): set_fn,
        (hidpp.HOSTS_INFO, 0): b"\0\0\3\1",
        (hidpp.BACKLIGHT_2, 0): lambda a: light[0], (hidpp.BACKLIGHT_2, 1): set_light, (hidpp.BACKLIGHT_2, 2): b"\x08",
        (hidpp.PLATFORM, 0): lambda a: bytes([2, 0, 2, 0, 0, 0, os_now[0]]), (hidpp.PLATFORM, 1): os_info, (hidpp.PLATFORM, 3): set_os,
        (hidpp.DISABLE_LOCKS, 0): b"\x11", (hidpp.DISABLE_LOCKS, 1): b"\1", (hidpp.DISABLE_LOCKS, 2): b"",
        (hidpp.POINTER_SPEED, 0): 7,  # nennt die Funktion, beantwortet sie aber nicht
    }, name="MX Keys", kind=0)
    device = hidpp.HidppDevice(hidpp.Channel(port), hidpp.DIRECT)
    device.discover()
    found = {c.key: c for c in controls.build(device)}
    assert "pointer_speed" not in found
    assert found["fn_swap"].read() and [c for c in found if c.startswith("disable")] == ["disable_1", "disable_16"]
    found["fn_swap"].write(False)
    assert sent(port, hidpp.FN_SWAP_HOSTS, 1)[-1][:2] == b"\1\0"
    assert found["platform"].options == [[0, "Linux / Windows"], [1, "macOS"]]
    found["platform"].write(1)
    assert found["platform"].read() == 1
    assert found["backlight"].read() == 1 and found["backlight_level"].max == 7
    found["backlight_level"].write(5)
    assert found["backlight"].read() == 3 and found["backlight_level"].read() == 5
    assert light[0][1] == 0x1D and light[0][6:] == bytes([5, 0, 10, 0, 20, 0])  # Zeiten und übrige Bits unverändert
    found["backlight"].write(255)
    assert found["backlight"].read() == 255


# ---- Razer ----

def device(pid):
    port = demo.RazerSim(pid)
    return razer.RazerDevice(port, port.model, sleep=lambda s: None), port


def test_razer_rahmen():
    data = razer.frame(0x1F, 0x07, 0x80, 2)
    assert len(data) == 90 and data[:8] == bytes([0, 0x1F, 0, 0, 0, 2, 7, 0x80]) and data[88] == 2 ^ 7 ^ 0x80


def test_razer_maus(start):
    port = demo.RazerSim(0x00AB)
    *_, ready, send = start(demo.razer_node(port))
    mouse = "razer-basilisk-v3-pro"
    now = ready(mouse)
    assert now["battery"]["percent"] == 78 and now["link"] == "radio" and now["settings"]["stages"] == [800, 1600, 3200]
    assert send(mouse, "stage", 2)["stage"] == 2 and port.sent[-2][8:11] != b""
    assert send(mouse, "stages", [400, 900])["stages"] == [400, 900]
    write = next(r for r in reversed(port.sent) if r[6:8] == b"\x04\x06")
    assert write[8:18] == bytes([1, 2, 2, 0, 0x01, 0x90, 0x01, 0x90, 0, 0])
    assert send(mouse, "dpi", 2000)["dpi"] == 2000 and send(mouse, "rate", 500)["rate"] == 500
    assert send(mouse, "idle", 10)["idle"] == 10 and port.memory[7, 3] == (600).to_bytes(2, "big")
    light = {**now["settings"]["lighting"], "source": "app", "effect": "static", "color": "#010203"}
    send(mouse, "lighting", light)
    assert any(r[6:8] == b"\x0f\x02" and r[8:17] == bytes([1, 10, 1, 0, 0, 1, 1, 2, 3]) for r in port.sent)
    port.asleep = True
    assert "nicht erreichbar" in send(mouse, "dpi", 800)


def test_razer_falsches_interface_wird_nicht_geoeffnet(start):
    port = demo.RazerSim(0x00AB)
    node = demo.razer_node(port)
    wrong = demo.SimNode("/dev/x", 3, VID_RAZER, 0x00AB, "Razer", "/dev/demo5/input1", port=port)
    _, _, ready, _ = start(wrong, node)
    ready("razer-basilisk-v3-pro")
    assert demo.razer_node(port).interface == port.model.index == 0


def test_razer_ohne_antwort_ist_aus():
    mouse, port = device(0x00AB)
    port.memory[7, 0] = b"\0\0"
    with pytest.raises(razer.Asleep):
        mouse.battery()
    port.memory[7, 0], port.busy = b"\0\xff", 2
    assert mouse.battery().percent == 100


@pytest.mark.parametrize("pid", sorted(pid for pid, model in razer.catalog().items() if model.configurable))
def test_jedes_razer_modell(pid):
    """Jede Einstellung jedes Katalogeintrags lässt sich lesen, schreiben und kommt im Simulator an."""
    subject, port = device(pid)
    model = port.model
    assert model.index in range(4) and model.link in ("cable", "radio", "bluetooth")
    for control in subject.controls():
        value = control.read()
        control.write(control.clean(control.options[0][0] if control.options else value))
    if model.bright:
        subject.set_brightness(100)
        assert subject.brightness() == 100
    if model.stages:
        subject.set_stages([500, 1000], 1)
        assert subject.stages()[0] == [500, 1000]
    for effect in subject.effects:
        before = len(port.sent)
        subject.show({"effect": effect, "color": "#ff0000", "logo": "#00ff00", "speed": 50, "direction": 1})
        assert len(port.sent) > before
    if model.battery:
        assert subject.battery().percent == 78


# ---- Unbekannte Geräte ----

def test_rapoo_ausserhalb_des_katalogs(start):
    port = demo.RapooSim(percent=41)
    _, state, _, _ = start(demo.rapoo_node(port, 0x9999, "/dev/fremd"))
    found = wait(lambda: (s := state("rapoo-gaming-device")) and s["battery"] and s)
    assert found["battery"]["percent"] == 41 and not found["configurable"] and "ändert nichts" in found["error"]
    assert port.frames == []  # nur zugehört


def test_geraete_ohne_protokoll_werden_gezeigt(start):
    keyboard = (Collection(1, 6),)
    _, state, _, _ = start(
        HidNode("/dev/a", 3, VID_RAPOO, 0x2001, "RAPOO Rapoo V500 Keyboard", "usb-1/input0", collections=keyboard),
        HidNode("/dev/b", 3, VID_RAZER, 0xFFFE, "Razer Neuheit", "usb-2/input0", collections=(Collection(1, 2),)),
        HidNode("/dev/c", 3, VID_LOGITECH, 0xC31C, "Logitech USB Keyboard", "usb-3/input0", collections=keyboard),
        HidNode("/dev/d", 3, VID_LOGITECH, 0xC52F, "Logitech USB Receiver", "usb-4/input0", collections=keyboard),
    )
    assert wait(lambda: state("rapoo-2001"))["name"] == "Rapoo V500 Keyboard"
    assert state("rapoo-2001")["kind"] == "keyboard" and state("razer-fffe")["kind"] == "mouse"
    assert state("logitech-c31c")["name"] == "Logitech USB Keyboard" and state("logitech-c52f") is None


def test_katalog_und_udev_regel():
    models = json.loads(resources.files("desktopmanager.data").joinpath("razer_models.json").read_text())
    assert len({m["pid"] for m in models}) == len(models) == len(razer.catalog())
    rule = resources.files("desktopmanager.data").joinpath("70-desktopmanager.rules").read_text()
    assert set(re.findall(r"\*:(\w{4}):\*", rule)) == {f"{v:04X}" for v in brands.VIDS if v != 0x04F3}
    # Elan-Touchpads bleiben außen vor
    assert set(re.findall(r"04F3:(\w{4})\.", rule)) == {f"{p:04X}" for p in brands.TM025_PIDS}
    assert not rapoo.unknown_model(1, "x").configurable


# ---- Änderungen direkt am Gerät ----

def test_live_rapoo(start):
    port = demo.RapooSim()
    manager, state, ready, _ = start(demo.rapoo_node(port))
    mouse = "rapoo-vt0-pro-4k-b"
    assert ready(mouse)["settings"]["stage"] == 1
    manager.watched = "*"
    port.next_push = 0
    wait(lambda: manager.workers and next(iter(manager.workers.values())).performance)
    port.memory[0x600 + rapoo.OFF_STAGE] = 3  # DPI-Taste
    wait(lambda: state(mouse)["settings"]["stage"] == 3, 9)


def test_live_logitech_meldung(start):
    """Eine Meldung des Geräts genügt, auch wenn das Fenster zu ist."""
    port = demo.mx_master()
    _, state, ready, _ = start(bolt(port))
    ready("logitech-b034")
    port.table[hidpp.DPI, 3](bytes([0, 0x07, 0xD0]))
    calls = len(port.calls)
    time.sleep(0.3)
    assert len(port.calls) == calls and state("logitech-b034")["settings"]["dpi"] == 1000  # ohne Anlass keine Abfragen
    port.inbox.append(bytes([0x11, 2, port.order.index(hidpp.DPI) + 1, 0]).ljust(20, b"\0"))
    wait(lambda: state("logitech-b034")["settings"]["dpi"] == 2000)


def test_live_razer(start):
    port = demo.RazerSim(0x00AB)
    manager, state, ready, _ = start(demo.razer_node(port))
    ready("razer-basilisk-v3-pro")
    razer.RazerDevice(port, port.model, sleep=lambda s: None).set_stages([800, 1600, 3200], 0)
    manager.watched = "razer-basilisk-v3-pro"
    wait(lambda: state("razer-basilisk-v3-pro")["settings"]["stage"] == 0)
