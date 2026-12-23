"""Headsets und andere Geräte ohne Maus und Tastatur haben ein gerendertes Bild und, wo es leuchtet, eine Lichtmaske."""

import os
import re
import time
from pathlib import Path

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_QUICK_BACKEND"] = "software"

import desktopmanager
from desktopmanager import app as app_module
from desktopmanager.backend import Backend
from desktopmanager.core import art
from desktopmanager.qt import QtCore, QtGui, QtQuick, QtWidgets

ROOT = Path(desktopmanager.__file__).parent
IMAGES = ("headset", "headphones", "mousemat", "touchpad", "keypad", "chip")


@pytest.mark.parametrize(("vendor", "kind", "name", "form"), [
    ("logitech", "headset", "G733 Gaming Headset", "headset"), ("razer", "headset", "Razer BlackShark V2 Pro", "headset"),
    ("beyerdynamic", "headset", "beyerdynamic MMX 150 wireless", "headphones"), ("other", "headset", "MMX 300 PRO", "headphones"),
    ("other", "headset", "Anderes Headset", "headset"), ("razer", "mousemat", "Razer Goliathus", "mousemat"),
    ("logitech", "touchpad", "Wireless Touchpad", "touchpad"), ("razer", "keypad", "Razer Tartarus V2", "keypad"),
    ("logitech", "other", "Logitech-Empfänger", "chip"), ("razer", "accessory", "Razer Base Station", "chip"), ("other", "", "", "chip"),
])
def test_picture_for_device(vendor, kind, name, form):
    assert art.of(vendor, kind, name) == form
    assert form in IMAGES


@pytest.mark.parametrize("name", IMAGES)
def test_images_are_square_transparent_and_small(name):
    files = [ROOT / f"assets/devices/{name}.png"]
    if name != "headphones":
        files.append(ROOT / f"assets/devices/{name}-licht.png")
    for file in files:
        image = QtGui.QImage(str(file))
        assert (image.width(), image.height()) == (600, 600) and image.hasAlphaChannel()
        assert all(image.pixelColor(x, y).alpha() == 0 for x in (0, 599) for y in (0, 599))
        assert max(image.pixelColor(x, y).alpha() for x in range(0, 600, 3) for y in range(0, 600, 3)) > 200
        assert file.stat().st_size < 400_000


def test_only_headphones_have_no_light():
    unlit = {name for name in IMAGES if not (ROOT / f"assets/devices/{name}-licht.png").exists()}
    assert unlit == set(re.findall(r'root\.shape !== "(\w+)"', (ROOT / "qml/components/RenderArt.qml").read_text())) == {"headphones"}


@pytest.mark.parametrize(("effect", "online", "glows"), [("static", True, True), ("off", True, False), ("static", False, False)])
def test_light_takes_the_colour_of_the_device(tmp_path, effect, online, glows):
    application = QtWidgets.QApplication.instance() or QtWidgets.QApplication(["test"])
    page = tmp_path / "Probe.qml"
    page.write_text(f"""import QtQuick
import "{QtCore.QUrl.fromLocalFile(str(ROOT / 'qml/components')).toString()}"
DeviceArt {{ width: 300; height: 300; dev: ({{ kind: "mousemat", art: "mousemat", online: {str(online).lower()}, caps: {{}},
    settings: {{ lighting: {{ source: "app", effect: "{effect}", color: "#ff0000" }} }} }}) }}""")
    view = QtQuick.QQuickView()
    backend = Backend(app_module._manager(True), demo=True)
    view.rootContext().setContextProperty("backend", backend)
    view.setSource(QtCore.QUrl.fromLocalFile(str(page)))
    assert not view.errors()
    view.show()

    def red(view):
        image = view.grabWindow()
        colours = (image.pixelColor(x, y) for x in range(0, 300, 2) for y in range(0, 300, 2))
        return sum(c.red() - c.green() > 130 for c in colours)

    end = time.monotonic() + (5 if glows else 0.8)
    while time.monotonic() < end and not red(view):
        application.processEvents()
        time.sleep(0.02)
    found = red(view)
    view.close()
    del view  # vor dem Backend, sonst meldet Theme Fehler
    assert bool(found) == glows
