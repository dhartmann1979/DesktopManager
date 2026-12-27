"""Gamepads, Joysticks, Lenkräder und 3D-Mäuse in der ganzen App"""

import json
import time

import pytest

PAD, XBOX, WHEEL, STICK, SPACE = "pad-054c-0ce6-123456", "pad-045e-0b12", "pad-046d-c24f", "pad-044f-0402", "pad-256f-c63a-345678"


@pytest.fixture(scope="module")
def app(oberflaeche):
    def spin(check, seconds=8):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            oberflaeche.application.processEvents()
            if check():
                return
            time.sleep(0.01)
        raise AssertionError("Zeit abgelaufen")

    def show(page, device=""):
        from desktopmanager.qt import QtCore

        QtCore.QMetaObject.invokeMethod(oberflaeche.window, "open", QtCore.Q_ARG("QVariant", page), QtCore.Q_ARG("QVariant", device))
        end = time.monotonic() + 0.4
        spin(lambda: time.monotonic() > end)

    def texts():
        def walk(item):
            for child in item.childItems():
                if child.isVisible():
                    yield child
                    yield from walk(child)
        return [i.property("text") for i in walk(oberflaeche.window.contentItem()) if isinstance(i.property("text"), str)]

    oberflaeche.spin, oberflaeche.show, oberflaeche.texts = spin, show, texts
    spin(lambda: {PAD, XBOX, WHEEL, STICK, SPACE} <= {d["id"] for d in oberflaeche.backend.devices})
    return oberflaeche


def state(app, device):
    return next(d for d in app.backend.devices if d["id"] == device)


def test_virtual_and_sound_inputs_stay_out(app):
    names = " ".join(d["name"] for d in app.backend.devices).lower()
    assert "spacenavd" not in names and "hdmi" not in names and "virtual" not in names


@pytest.mark.parametrize("device", [PAD, XBOX, WHEEL, STICK, SPACE])
@pytest.mark.parametrize("page", ["Pad", "Controls"])
def test_pages_open_without_complaints(app, device, page):
    del app.messages[:]
    app.show(page, device)
    assert app.window.property("deviceId") == device
    assert not [m for m in app.messages if "Error" in m or "Unable" in m or "Cannot" in m]


def test_reads_only_while_the_page_is_open(app):
    app.show("Pad", PAD)
    before = json.dumps(app.backend.padlive.axes)
    app.spin(lambda: json.dumps(app.backend.padlive.axes) != before)
    assert app.backend.padlive.reader and app.backend.padlive.keys
    assert "Gemessen: 250 Meldungen je Sekunde, während du etwas bewegst." in app.texts()
    app.show("Overview")
    assert app.backend.padlive.reader is None


def test_buttons_carry_the_names_of_the_maker(app):
    app.show("Pad", PAD)
    assert {"Kreuz", "Kreis", "Linker Stick", "Rechter Trigger", "Vibration testen"} <= set(app.texts())


def test_missing_rights_offer_the_rule(app, monkeypatch):
    import errno

    def refuse(device_id):
        raise PermissionError(errno.EACCES, "Permission denied")

    monkeypatch.setattr(app.backend.manager.gamepads, "open", refuse)
    app.show("Pad", STICK)
    assert app.backend.padlive.error == "rights" and "Freigeben" in app.texts()
    app.show("Overview")


def test_level_is_shown_as_a_word(app):
    app.show("Pad", XBOX)
    texts = app.texts()
    assert state(app, XBOX)["battery"]["level"] == "Hoch"
    assert "Hoch" in texts and "80 %" not in texts


@pytest.mark.parametrize(("device", "key", "value"), [(WHEEL, "pad_range", 540), (WHEEL, "pad_gain", 60), (PAD, "pad_color", "#ff3300")])
def test_change_arrives(app, device, key, value):
    assert state(app, device)["settings"][key] != value
    app.backend.set(device, key, json.dumps(value))
    app.spin(lambda: state(app, device)["settings"][key] == value)
