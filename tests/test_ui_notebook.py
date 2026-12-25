"""Die Seiten der eingebauten Geräte in der ganzen App"""

import json
import time

import pytest

TABLET = "notebook-tablet-056a-0374"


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

    oberflaeche.spin = spin
    spin(lambda: sum(d["id"].startswith("notebook-") for d in oberflaeche.backend.devices) == 4)
    return oberflaeche


def state(app, device):
    return next(d for d in app.backend.devices if d["id"] == device)


def test_built_in_devices_come_last(app):
    assert [d["id"] for d in app.backend.devices[-4:]] == ["notebook-keyboard", "notebook-touchpad", "notebook-trackpoint", TABLET]


@pytest.mark.parametrize("device", ["notebook-keyboard", "notebook-touchpad", "notebook-trackpoint", TABLET])
def test_page_opens_without_complaints(app, device):
    from desktopmanager.qt import QtCore

    del app.messages[:]
    QtCore.QMetaObject.invokeMethod(app.window, "open", QtCore.Q_ARG("QVariant", "Controls"), QtCore.Q_ARG("QVariant", device))
    app.spin(lambda: app.window.property("deviceId") == device)
    end = time.monotonic() + 0.3
    app.spin(lambda: time.monotonic() > end)
    assert not [m for m in app.messages if "Error" in m or "Unable" in m]


@pytest.mark.parametrize(("device", "key", "value"), [
    ("notebook-keyboard", "light", 2), ("notebook-touchpad", "speed", 40), ("notebook-trackpoint", "driver_sensitivity", 180), (TABLET, "output", 2)])
def test_change_arrives(app, device, key, value):
    assert state(app, device)["settings"][key] != value
    app.backend.set(device, key, json.dumps(value))
    app.spin(lambda: state(app, device)["settings"][key] == value)
