"""Marken neben Rapoo, Logitech und Razer: Erkennung, Saiggi TM-025 und SteelSeries."""

import pytest
from test_devices import start, wait  # noqa: F401

from desktopmanager.core import asus, brands, demo, power, saiggi, steelseries
from desktopmanager.core.hid import Collection, HidError, HidNode

SAIGGI, AEROX = "saiggi-tm-025", "steelseries-aerox-3-wireless"
MOUSE = (Collection(1, 2),)


def test_marken_erkennen():
    assert brands.of(0x1038, 0x1838, "") == "steelseries" and brands.of(0x258A, 1, "Redragon M711") == "redragon"
    assert brands.of(0x25A7, 1, "HXSJ 2.4G Mouse") == "hxsj" and brands.of(0x258A, 1, "USB Mouse") == "other"
    assert brands.wanted(0x04F3, 0x026D) and not brands.wanted(0x04F3, 0x3195) and not brands.wanted(0x1234, 1)
    assert brands.strip("asus", "ASUS ROG Harpe Ace") == "ROG Harpe Ace"
    assert brands.strip("beyerdynamic", "beyerdynamic MMX 200 wireless") == "MMX 200 wireless"
    assert all(brands.named(n) == "beyerdynamic" for n in ("AVENTHO 300", "Amiron 300", "Verio 200", "MMX 150", "Blue BYRD"))


def test_nur_mause_und_tastaturen_anzeigen(start):  # noqa: F811
    _, state, _, _ = start(
        HidNode("/dev/a", 3, 0x258A, 0x1006, "Redragon M686", "usb-1/input0", collections=MOUSE),
        HidNode("/dev/b", 3, 0x258A, 0x1008, "USB Gaming Mouse", "usb-2/input0", collections=MOUSE),
        HidNode("/dev/c", 3, 0x1B1C, 0x0C10, "Corsair Commander", "usb-3/input0", collections=(Collection(0xFF42, 1),)),
    )
    found = wait(lambda: state("redragon-1006"))
    assert found["name"] == "Redragon M686" and not found["configurable"] and state("258a-1008")["name"] == "USB Gaming Mouse"
    assert state("corsair-0c10") is None


# ---- ASUS ----

def by_name(text):
    return next(m for m in asus.catalog() if text in m.name)


def test_asus(start):  # noqa: F811
    port = demo.AsusSim(by_name("Keris Wireless Aimpoint (Wireless)"))
    _, state, ready, send = start(demo.asus_node(port))
    mouse = "asus-rog-keris-wireless-aimpoint"
    found = ready(mouse)
    assert found["name"] == "ASUS ROG Keris Wireless AimPoint" and found["battery"]["percent"] == 75
    assert found["settings"]["stages"] == [400, 800, 1600, 3200] and found["settings"]["stage"] == 1
    assert not any(data[0] in (0x50, 0x51) for data in port.sent)  # beim Öffnen nur lesen
    assert send(mouse, "stages", [400, 850, 1600, 3200])["stages"][1] == 850
    assert port.sent[-2] == b"\x51\x31\1\0\x10\0\4\5\6" and port.sent[-1] == b"\x50\3"  # mit der Farbe der Stufe
    assert "feste Zahl" in send(mouse, "stages", [400, 800])
    assert send(mouse, "angle", -7)["angle"] == -7 and port.pointer[18:20] == b"\xf9\xff"
    assert send(mouse, "light0", "#ff0010")["light0"] == "#ff0010" and port.lights[0][2:] == b"\xff\0\x10"
    assert "Linksklick" in send(mouse, "button1f0", 0)
    assert send(mouse, "button1e4", 0xF4)["button1e4"] == 0xF4 and port.buttons[3] == 0xF4
    port.active = 2
    port.inbox.append(b"\x12\x02\0")  # so meldet sich die Maus nach einem Druck auf die DPI-Taste
    wait(lambda: state(mouse)["settings"]["stage"] == 2)


def test_asus_omni(start):  # noqa: F811
    port = demo.AsusSim(by_name("Harpe Ace Extreme (OMNI)"), omni=True)
    _, _, ready, send = start(demo.asus_node(port))
    found = ready("asus-omni")
    assert found["name"] == "ASUS ROG Harpe Ace Extreme" and send("asus-omni", "rate", 8000)["rate"] == 8000


def test_asus_schlaeft_und_unbekannt():
    port = demo.AsusSim(by_name("ROG Keris (Wireless)"))
    port.asleep = True
    with pytest.raises(asus.Asleep):
        asus.AsusMouse(port, {}, port.model).start()
    assert asus.find(0x1234) is None and asus.find(0x1AD0, "ROG HARPE II EXTREME").name.startswith("HARPE II EXTREME")


@pytest.mark.parametrize("model", asus.catalog(), ids=lambda m: m.name)
def test_jedes_asus_modell(model):
    """Jeder Regler jedes Modells nimmt jeden Wert an, und ein neues Auslesen liefert ihn wieder."""
    port = demo.AsusSim(model, omni=bool(model.omni))
    port.read = lambda timeout: port.inbox.popleft() if port.inbox else None
    mouse = asus.AsusMouse(port, {}, None if model.omni else model)
    mouse.start()
    for control in mouse.controls:
        values = [o[0] for o in control.options]
        if control.type == "range":
            values = [control.min, control.max]
        elif control.type == "color":
            values = ["#12ab34"]
        elif control.type == "switch":
            values = [True, False]
        for value in values:
            if control.key == "button1f0" and value != asus.LEFT or control.key == "motion" and mouse.values["rate"] == 8000:
                continue
            control.write(control.clean(value))
            again = asus.AsusMouse(port, {}, None if model.omni else model)
            again.start()
            now = next(c for c in again.controls if c.key == control.key).read()
            assert now == value, (control.key, value, now)
    low, high, step = mouse.dpi
    values = [max(low, step), *mouse.stages()[0][1:-1], high]
    mouse.set_stages(values, len(values) - 1)
    again = asus.AsusMouse(port, {}, None if model.omni else model)
    again.start()
    assert again.stages() == (values, len(values) - 1)


# ---- beyerdynamic ----

def test_beyerdynamic_am_funk_und_bluetooth(start):  # noqa: F811
    port = demo.BeyerSim()
    manager, state, _, _ = start(demo.beyer_node(port))
    headset = "beyerdynamic-002f"
    found = wait(lambda: state(headset))
    assert found["name"] == "beyerdynamic MMX 200 wireless" and found["kind"] == "headset" and not found["battery"]
    port.inbox.append(b"\x55\x6b\1\x48" + b"MMX 200 wireless".ljust(28, b"\0"))
    wait(lambda: not state(headset)["online"])
    port.inbox.append(b"\x55\x6b\0\x48" + b"MMX 200 wireless".ljust(28, b"\0"))
    wait(lambda: state(headset)["online"])
    manager.system = [power.SystemBattery("mmx", "MMX 200 wireless", "beyerdynamic", "headset", 71, False, True, 0x0099)]
    assert len(manager.devices()) == 1 and state(headset)["battery"]["percent"] == 71 and not state(headset)["error"]


def test_beyerdynamic_am_kabel_und_nur_bluetooth(start):  # noqa: F811
    manager, state, _, _ = start(HidNode("/dev/a", 3, 0x2E50, 0x0123, "beyerdynamic MMX 330", "usb-1/input3", collections=(Collection(12, 1),)))
    found = wait(lambda: state("beyerdynamic-0123"))
    assert found["name"] == "beyerdynamic MMX 330" and found["kind"] == "headset" and found["link"] == "cable"
    manager.system = [power.SystemBattery("aventho", "AVENTHO 300", "beyerdynamic", "headset", 40, False, True)]
    assert state("system-aventho")["battery"]["percent"] == 40


# ---- Saiggi TM-025 ----

def test_saiggi(start):  # noqa: F811
    port = demo.Tm025Sim()
    _, state, ready, send = start(demo.saiggi_node(port))
    ready(SAIGGI)
    wait(lambda: (state(SAIGGI)["battery"] or {}).get("percent") == 66)
    assert not port.frames  # beim Öffnen wird nichts geschrieben
    assert send(SAIGGI, "stages", [400, 1630])["stages"] == [400, 1600]
    across, down = port.frames[-2:]
    assert across[1:4] == bytes([2, 0, 2]) and down[3] == 0x12
    assert across[5:11] == bytes([1, 3, 3, 0, 15, 0])  # Stufe 2 von 2, 400 und 1600 DPI
    assert send(SAIGGI, "rate", 500)["rate"] == 500 and port.frames[-1][5] == 2
    assert send(SAIGGI, "angle_snap", True)["angle_snap"] and port.frames[-1][5:8] == b"\1\1\0"
    assert send(SAIGGI, "display", 0)["display"] == 0 and port.frames[-1][5:9] == b"\0\0\x42\1"
    assert send(SAIGGI, "sleep", 4)["sleep"] == 4 and port.frames[-1][5:7] == b"\4\0"
    assert send(SAIGGI, "button3", 0x80E200)["button3"] == 0x80E200
    assert port.frames[-1][5:32] == bytes.fromhex("10010010020010040080e200101000600800400100600700600600")
    assert "Linksklick" in send(SAIGGI, "button0", 0)
    port.stage = 0
    wait(lambda: state(SAIGGI)["settings"]["stage"] == 0)


def test_saiggi_fremder_empfaenger(start):  # noqa: F811
    port = demo.Tm025Sim()
    port.ident = bytes(32)
    _, state, _, send = start(demo.saiggi_node(port))
    assert "ändert an ihm nichts" in wait(lambda: (s := state(SAIGGI)) and s["error"])
    assert isinstance(send(SAIGGI, "rate", 500), str) and not port.frames


def test_saiggi_schlaeft():
    port = demo.Tm025Sim()
    port.asleep = True
    mouse = saiggi.Tm025(port, {}, sleep=lambda s: None)
    with pytest.raises(saiggi.Asleep):
        mouse.command(saiggi.RATE, b"\1")
    assert not mouse.memory and len(port.frames) == 4


# ---- SteelSeries ----

def test_steelseries(start):  # noqa: F811
    port = demo.SteelSeriesSim()
    manager, _, ready, send = start(demo.steelseries_node(port))
    state = ready(AEROX)
    assert state["name"] == "SteelSeries Aerox 3 Wireless" and state["link"] == "radio" and state["battery"]["percent"] == 85
    battery = bytes(port.profile["battery_level"]["command"])
    assert all(data.startswith(battery) for data in port.sent)  # nur gelesen
    assert send(AEROX, "stages", [400, 800, 3200])["stages"] == [400, 800, 3200]
    save = bytes(port.profile["save_command"]["command"])
    assert port.sent[-1].startswith(save) and port.sent[-2][1:3] == b"\3\0"
    assert send(AEROX, "z1_color", "#ff8000")["z1_color"] == "#ff8000" and b"\xff\x80\0" in port.sent[-2]
    assert send(AEROX, "reactive_color", "off")["reactive_color"] == "off"
    mute = next(i for i, a in enumerate(steelseries.ACTIONS) if a[0] == "mute")
    assert send(AEROX, "key_button4", mute)["key_button4"] == mute
    assert "Linksklick" in send(AEROX, "key_button1", mute)
    assert manager.config.device(AEROX)["memory"]["z1_color"] == "#ff8000"


@pytest.mark.parametrize("pid", sorted(pid for _, pid in steelseries.devices.PROFILES))
def test_jedes_steelseries_modell(pid):
    """Jeder Regler jedes Modells nimmt jeden angebotenen Wert an."""
    port = demo.SteelSeriesSim(pid)
    port.read = lambda timeout: None  # ohne Wartezeit, es sind Tausende Werte
    mouse = steelseries.SteelSeriesMouse(port, {}, pid, sleep=lambda s: None)
    assert len({c.key for c in mouse.controls}) == len(mouse.controls)
    for control in mouse.controls:
        public = control.public()
        assert control.read() == control.clean(control.read()) or control.type == "color"
        values = [o[0] for o in control.options]
        if control.type == "range":
            values = [public["min"], public["max"]]
        elif control.type == "color":
            values.append("#12ab34")
        for value in values:
            if control.key == "key_button1" and steelseries.SteelSeriesMouse._action(value) not in ("button1", "default"):
                continue
            port.sent.clear()
            control.write(control.clean(value))
            assert port.sent and control.read() == value, (control.key, value)
    if mouse.max_stages:
        low, high, _ = mouse.dpi
        mouse.set_stages([low, high][: mouse.max_stages], 0)
        assert mouse.stages()[0][0] == low


def test_getrennt():
    port = demo.Tm025Sim()
    port.gone = True
    with pytest.raises(HidError):
        saiggi.Tm025(port, {}).poll()


@pytest.mark.parametrize(("vendor", "name", "shown"), [
    ("rapoo", "Rapoo VT0 Air MAX MASTER V2", "Rapoo VT0 Air Max Master V2"), ("rapoo", "Rapoo VT3 SAir MAX", "Rapoo VT3S Air Max"),
    ("rapoo", "Rapoo VT0 Pro 4K", "Rapoo VT0 Pro 4K"), ("asus", "ASUS TUF GAMING M3", "ASUS TUF Gaming M3"),
    ("asus", "ASUS Strix Impact", "ASUS ROG Strix Impact"), ("asus", "ASUS ROG Strix Impact II", "ASUS ROG Strix Impact II"),
    ("corsair", "Corsair Dark Core RGB PRO SE", "CORSAIR DARK CORE RGB PRO SE"), ("logitech", "Logitech G522 Lightspeed", "Logitech G522 LIGHTSPEED"),
    ("razer", "Razer Deathstalker Expert", "Razer DeathStalker Expert"), ("redragon", "Redragon Predator M612", "Redragon M612 Predator"),
    ("roccat", "Roccat Kone EMP", "ROCCAT Kone EMP"), ("other", "Irgendwas MAX", "Irgendwas MAX"),
])
def test_schreibweise_der_hersteller(vendor, name, shown):
    assert brands.spell(vendor, name) == shown
    assert brands.spell(vendor, shown) == shown
