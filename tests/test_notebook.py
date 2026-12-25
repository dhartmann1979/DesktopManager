"""Eingebaute Geräte: Tastaturlicht, Sondertasten, Trackpoint, Touchpad und Stift-Digitizer"""

import time

import pytest

from desktopmanager.core import demo_notebook as demo
from desktopmanager.core import desktop, inputs, notebook
from desktopmanager.core.bluez import BusError
from desktopmanager.core.config import Config
from desktopmanager.core.workers import PanelError

LIGHT = "sys/class/leds/tpacpi::kbd_backlight"
WACOM = "org.gnome.desktop.peripherals.tablet:/org/gnome/desktop/peripherals/tablets/056a:0374/"
STYLUS = "org.gnome.desktop.peripherals.tablet.stylus:/org/gnome/desktop/peripherals/stylus/"


@pytest.fixture
def make(tmp_path, monkeypatch):
    def build(surface=None, config=None, **files):
        answers = []
        book = notebook.Notebook(config or Config(tmp_path / "config.json"), lambda: None, lambda *a: answers.append(a),
                                 root=demo.fill(tmp_path / "root", **files), surface=surface or demo.DemoGnome())
        book.answers = answers
        book._call = lambda *a: (_ for _ in ()).throw(BusError("kein UPower"))
        book.refresh()
        return book

    return build


def device(book, kind):
    return next(d for d in book.devices if d.kind == kind)


def order(book, kind, key, value, live=False):
    book.submit(device(book, kind).id, key, value, live)
    book._work(0)
    return book.answers[-1][2]


def test_finds_all_built_in_devices(make):
    book = make()
    assert [(d.kind, d.name, d.link) for d in book.devices] == [
        ("keyboard", "Notebook-Tastatur", "builtin"), ("touchpad", "Touchpad", "builtin"), ("trackpoint", "TrackPoint", "builtin"),
        ("tablet", "Wacom Intuos S", "cable")]
    assert "ThinkPad P14s Gen 2i" in device(book, "keyboard").note
    assert {"Mikrofon aus", "Tastaturlicht umschalten", "FnLock"} <= set(device(book, "keyboard").keys)


def test_desktop_computer_has_no_notebook_keyboard(make):
    book = make()
    (book.root / "sys/class/dmi/id/chassis_type").write_text("3")
    book.portable = inputs.portable(book.root)
    book.refresh()
    assert [d.kind for d in book.devices] == ["touchpad", "trackpoint", "tablet"]


def test_other_touchpads_are_left_alone():
    def pad(bus, vid, name):
        return inputs.parse(demo.block(name, bus, vid, 1, "/devices/x", 4, props=5, keys=(325,)))[0]

    assert inputs.ours(pad(0x18, 0x06CB, "SYNA8004:00 06CB:CD8B Touchpad"))
    assert inputs.ours(pad(5, 0x05AC, "Magic Trackpad"))
    assert not inputs.ours(pad(3, 0x046D, "Logitech T650"))
    assert not inputs.ours(pad(5, 0x054C, "DualSense Touchpad"))


def test_levels_of_the_light(make):
    book = make()
    assert order(book, "keyboard", "light", 2) == ""
    assert (book.root / LIGHT / "brightness").read_text() == "2"
    assert device(book, "keyboard").state()["settings"]["light"] == 2
    assert "nicht möglich" in order(book, "keyboard", "light", 7)


def test_many_levels_colour_and_timeout(make):
    book = make(light={"brightness": "100", "max_brightness": "255", "multi_index": "blue green red", "multi_intensity": "0 128 255",
                       "stop_timeout": "2m", "als_enabled": "0"})
    state = device(book, "keyboard").state()
    assert state["settings"]["light_color"] == "#ff8000" and state["settings"]["light_timeout"] == 120
    assert next(c for c in state["caps"]["controls"] if c["key"] == "light")["max"] == 255
    order(book, "keyboard", "light_color", "#0a1420")
    order(book, "keyboard", "light_timeout", 30)
    order(book, "keyboard", "light_sensor", True)
    texts = [(book.root / LIGHT / name).read_text() for name in ("multi_intensity", "stop_timeout", "als_enabled")]
    assert texts == ["32 20 10", "30s", "1"]


def test_light_through_upower(make, monkeypatch):
    book = make()
    calls = []

    def call(service, path, face, member, signature="", *values):
        calls.append((path, member, *values))
        if member == "Introspect":
            return ['<node><interface name="org.freedesktop.UPower.KbdBacklight"/><node name="tpacpiookbd_backlight"/></node>']
        return ["/sys/class/leds/tpacpi::kbd_backlight"] if member == "Get" else []

    monkeypatch.setattr(notebook, "_changeable", lambda path: False)
    book.lights.clear()
    book._call = call
    book.refresh()
    assert order(book, "keyboard", "light", 0) == ""
    assert calls[-1] == ("/org/freedesktop/UPower/KbdBacklight/tpacpiookbd_backlight", "SetBrightness", 0)


def test_locked_files_are_named_not_offered(make, monkeypatch):
    monkeypatch.setattr(notebook, "_changeable", lambda path: False)
    book = make()
    assert device(book, "keyboard").locked == ["Tastaturlicht"]
    assert device(book, "trackpoint").locked == ["Empfindlichkeit", "Antippen des Trackpoints klickt"]
    assert not [c for c in device(book, "trackpoint").controls if c.key.startswith("driver_")]


def test_trackpoint_is_remembered_after_a_restart(make, tmp_path):
    book = make()
    file = book.root / f"sys{demo.STICK}/sensitivity"
    order(book, "trackpoint", "driver_sensitivity", 190, live=True)
    assert file.read_text() == "190" and not (tmp_path / "config.json").exists()
    order(book, "trackpoint", "driver_sensitivity", 200)
    again = make(config=Config(tmp_path / "config.json"))  # der Treiber steht wieder auf 128
    assert file.read_text() == "200"
    assert device(again, "trackpoint").state()["settings"]["driver_sensitivity"] == 200
    file.write_text("90")  # später von anderer Hand geändert: das bleibt
    again.refresh()
    assert file.read_text() == "90"


def test_touchpad_writes_to_gnome(make):
    book = make()
    pad = "org.gnome.desktop.peripherals.touchpad"
    for key, value in (("speed", 35), ("tap_to_click", False), ("click_method", 2), ("disable_while_typing_timeout", 700), ("scroll_speed", 150)):
        assert order(book, "touchpad", key, value) == ""
    assert book.surface.orders == [("set", pad, "speed", "0.35"), ("set", pad, "tap-to-click", "false"), ("set", pad, "click-method", "'areas'"),
                                   ("set", pad, "disable-while-typing-timeout", "700"), ("set", pad, "scroll-speed", "1.5")]
    assert device(book, "touchpad").state()["settings"]["speed"] == 35


def test_pen_and_tablet(make, tmp_path, monkeypatch):
    cache = tmp_path / "cache/gnome-control-center/wacom"
    cache.mkdir(parents=True)
    (cache / "devices").write_text("[056a:0374]\nStyli=9a80f3c;0;\n")
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    book = make()
    order(book, "tablet", "pressure_curve", 1)
    order(book, "tablet", "output", 2)
    order(book, "tablet", "mapping", 1)
    assert book.surface.orders == [
        ("set", STYLUS + "9a80f3c/", "pressure-curve", "[0, 50, 50, 100]"), ("set", STYLUS + "default-056a:0374/", "pressure-curve", "[0, 50, 50, 100]"),
        ("set", WACOM, "output", "['DEL', 'DELL U2720Q', '1A2B3C']"), ("set", WACOM, "mapping", "'relative'")]
    assert device(book, "tablet").state()["settings"]["output"] == 2


def test_own_curve_is_shown_and_kept(make):
    surface = demo.DemoGnome()
    surface.stored[STYLUS + "default-056a:0374/"] = {"pressure-curve": "[10, 20, 90, 100]"}
    book = make(surface)
    assert device(book, "tablet").state()["settings"]["pressure_curve"] == 99
    order(book, "tablet", "pressure_curve", 99)
    assert not surface.orders


def test_pen_on_the_screen_needs_no_mapping(make):
    pen = demo.block("Wacom HID 52C2 Pen", 0x18, 0x056A, 0x52C2, "/devices/pci/i2c-1", 4, props=2, keys=(320, 331))
    keys = {c.key for c in device(make(devices=(pen,)), "tablet").controls}
    assert "pressure_curve" in keys and not keys & {"mapping", "output", "keep_aspect"}


def test_unknown_desktop_still_offers_the_driver(make):
    book = make(desktop.Plain())
    stick = device(book, "trackpoint")
    assert [c.key for c in stick.controls] == ["driver_sensitivity", "driver_press_to_select"] and "KDE Plasma" in stick.note
    assert "light_idle" not in [c.key for c in device(book, "keyboard").controls]


def test_kde(make, monkeypatch):
    kwin, sent = desktop.KWin(), []
    values = {"supportsPointerAcceleration": True, "pointerAcceleration": 0.2, "supportsPointerAccelerationProfileFlat": True,
              "pointerAccelerationProfileFlat": True, "pointerAccelerationProfileAdaptive": False, "tapFingerCount": 3, "tapToClick": False,
              "supportsNaturalScroll": True, "naturalScroll": True, "scrollFactor": 1.0}

    def call(service, path, face, member, signature, *args):
        if member == "GetAll":
            return [values if path.endswith("event5") else {}]
        sent.append((path, *args[1:]))
        return []

    monkeypatch.setattr(kwin, "_call", call)
    book = make(kwin)
    state = device(book, "touchpad").state()["settings"]
    assert state == {"pointerAcceleration": 20, "acceleration": 1, "naturalScroll": True, "scrollFactor": 100, "tapToClick": False}
    order(book, "touchpad", "tapToClick", True)
    order(book, "touchpad", "acceleration", 0)
    order(book, "touchpad", "pointerAcceleration", -40)
    path = "/org/kde/KWin/InputDevice/event5"
    assert sent == [(path, "tapToClick", ("b", True)), (path, "pointerAccelerationProfileAdaptive", ("b", True)), (path, "pointerAcceleration", ("d", -0.4))]


def test_light_goes_out_in_pauses_and_comes_back(make):
    book = make()
    file = book.root / LIGHT / "brightness"
    order(book, "keyboard", "light_idle", 10)
    book.surface.away = 9
    book._dim()
    assert file.read_text().strip() == "1" and 0.5 <= book._tick() <= 1
    book.surface.away = 11
    book._dim()
    book.refresh()
    assert file.read_text() == "0"
    assert device(book, "keyboard").state()["settings"]["light"] == 1  # die gewählte Stufe bleibt stehen
    book.surface.away = 0
    book._dim()
    assert file.read_text() == "1"


def test_hand_wins_over_the_pause(make):
    book = make()
    file = book.root / LIGHT / "brightness"
    order(book, "keyboard", "light_idle", 10)
    book.surface.away = 11
    book._dim()
    file.write_text("2")  # Fn und Leertaste
    book.surface.away = 0
    book._dim()
    assert file.read_text() == "2"


def test_light_returns_when_the_app_ends(make):
    book = make()
    order(book, "keyboard", "light_idle", 10)
    book.surface.away = 60
    book.start()
    file, end = book.root / LIGHT / "brightness", time.monotonic() + 5
    while file.read_text().strip() != "0" and time.monotonic() < end:
        time.sleep(0.02)
    assert file.read_text() == "0"
    book.stop()
    assert file.read_text() == "1"


def test_refusal_reaches_the_person(make, monkeypatch):
    book = make()
    monkeypatch.setattr(book.surface, "_run", lambda *a: (_ for _ in ()).throw(PanelError("Der Desktop hat abgelehnt: nein")) if a[0] == "set" else demo.DemoGnome._run(book.surface, *a))
    assert order(book, "touchpad", "speed", 10) == "Der Desktop hat abgelehnt: nein"
    assert order(book, "touchpad", "gibtsnicht", 1) == "Diese Einstellung gibt es gerade nicht."


@pytest.mark.parametrize(("names", "kind", "name"), [("ubuntu:GNOME", desktop.Gnome, "GNOME"), ("KDE", desktop.KWin, "KDE Plasma"),
                                                      ("X-Cinnamon", desktop.Gnome, "Cinnamon"), ("XFCE", desktop.Plain, "")])
def test_desktop_is_recognised(monkeypatch, names, kind, name):
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", names)
    found = desktop.current()
    assert type(found) is kind and found.name == name
