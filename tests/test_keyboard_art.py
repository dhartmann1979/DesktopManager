"""Die gezeichnete Tastatur: Plan der G915, Farben je Zone, Rand und Treffer unter der Maus."""

import json
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")
qt = pytest.importorskip("desktopmanager.qt")

from desktopmanager.app import PACKAGE
from desktopmanager.core.keys import boards
from desktopmanager.theme import THEMES

QtCore, QtGui, QtQml, QtWidgets = qt.QtCore, qt.QtGui, qt.QtQml, qt.QtWidgets
FORMS = ["g915", "g915-tkl", "full", "tkl", "75", "65", "60", "laptop"]


@pytest.fixture(scope="module")
def draw():
    """Zeichnet eine Tastatur in ein eigenes Fenster und gibt Fenster, Tastatur und Meldungen zurück."""
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(["test"])
    messages, kept = [], []
    before = QtCore.qInstallMessageHandler(lambda kind, context, text: messages.append(text))

    def make(properties: str, width: int = 950):
        engine = QtQml.QQmlApplicationEngine()
        source = json.dumps({"themes": THEMES, "boards": boards()})
        folder = QtCore.QUrl.fromLocalFile(str(PACKAGE / "qml/components")).toString()
        # Theme liest beides aus der App
        backend = QtQml.QQmlPropertyMap()
        backend.insert("staticJson", source)
        backend.insert("appJson", '{"theme": "n8"}')
        engine.rootContext().setContextProperty("backend", backend)
        engine.loadData(f"""import QtQuick
import "{folder}"
Window {{ width: {width}; height: 400; visible: true; color: "#000000"
    property string seen: ""
    KeyboardArt {{ objectName: "art"; width: parent.width; height: implicitHeight; {properties}
        onPainted: zones => parent.Window.window.seen = "paint " + zones.join(",")
        onPicked: usage => parent.Window.window.seen = "pick " + usage }} }}""".encode(), QtCore.QUrl.fromLocalFile(str(PACKAGE / "test.qml")))
        assert engine.rootObjects(), messages
        window = engine.rootObjects()[0]
        kept.append((engine, backend, window))
        wait = QtCore.QEventLoop()
        QtCore.QTimer.singleShot(250, wait.quit)
        wait.exec()
        return window, window.findChild(QtCore.QObject, "art"), messages

    yield make
    for _, _, window in kept:
        window.close()
    app.processEvents()
    QtCore.qInstallMessageHandler(before)


def center(art, zone, dx=0.5, dy=0.5):
    plan = boards()[art.property("board")]
    key = next(k for k in plan["keys"] + plan["lamps"] if k["zone"] == zone)
    unit, pad = art.property("unit"), art.property("pad")
    return QtCore.QPoint(round(pad + (key["x"] + dx * key["w"]) * unit), round(pad + (plan["head"] + key["y"] + dy * key["h"]) * unit))


def click(window, point):
    left, none, no = QtCore.Qt.MouseButton.LeftButton, QtCore.Qt.MouseButton.NoButton, QtCore.Qt.KeyboardModifier.NoModifier
    for kind, buttons in ((QtCore.QEvent.Type.MouseButtonPress, left), (QtCore.QEvent.Type.MouseButtonRelease, none)):
        spot = QtCore.QPointF(point)
        QtCore.QCoreApplication.sendEvent(window, QtGui.QMouseEvent(kind, spot, spot, left, buttons, no))


@pytest.mark.parametrize("tkl", [False, True])
def test_parts_lie_free_on_the_plate(tkl):
    plan = boards()["g915-tkl" if tkl else "g915"]
    boxes = [(p["x"], p["y"], p["x"] + p["w"], p["y"] + p["h"]) for p in plan["extras"]]
    keys = [(k["x"], k["y"] + plan["head"], k["x"] + k["w"], k["y"] + k["h"] + plan["head"]) for k in plan["keys"]]
    assert max(b[2] for b in boxes) <= max(k[2] for k in keys)
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:] + keys:
            assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1], (a, b)


def test_g915_has_the_proportions_of_the_real_one(draw):
    _, art, _ = draw('board: "g915"')
    assert art.property("width") / art.property("implicitHeight") == pytest.approx(475 / 150, rel=0.04)


@pytest.mark.parametrize("form", FORMS)
@pytest.mark.parametrize("width", [200, 950])
def test_every_board_draws_without_warnings(draw, form, width):
    window, _, messages = draw(f'board: "{form}"', width)
    assert not window.grabWindow().isNull()
    assert not messages


def test_colors_go_before_light(draw):
    window, art, _ = draw('light: ({source: "app", effect: "static", color: "#0000ff", speed: 50, direction: 1, keys: {}}); colors: ({1: "#ff0000"})')
    image, unit = window.grabWindow(), art.property("unit")
    scale = image.width() / window.width()

    def gap(zone):  # im Spalt über der Taste
        point = center(art, zone, 0.5, 0) + QtCore.QPoint(0, 1)
        return image.pixelColor(round(point.x() * scale), round(point.y() * scale))

    assert unit > 20
    assert gap(1).red() > 2 * gap(1).blue()  # A
    assert max(gap(4).red(), gap(4).blue()) < 70  # D fehlt in der Karte und bleibt dunkel


@pytest.mark.parametrize("board", ["g915", "g915-tkl"])
def test_media_keys_shine_through_and_can_be_painted(draw, board):
    window, art, _ = draw(f'board: "{board}"; mode: "paint"; colors: ({{155: "#ff0000"}})')
    image = window.grabWindow()
    scale = image.width() / window.width()

    def reddest(zone):
        at, reach = center(art, zone), int(art.property("unit") * 0.2)
        return max(c.red() - c.blue() for dx in range(-reach, reach) for dy in range(-reach, reach)
                    for c in [image.pixelColor(round((at.x() + dx) * scale), round((at.y() + dy) * scale))])

    assert reddest(155) > 120 and reddest(156) < 30
    click(window, center(art, 155))
    assert window.property("seen") == "paint 155"


def test_plate_has_a_small_edge(draw):
    _, art, _ = draw("")
    assert art.property("unit") == pytest.approx(950 / (art.property("cols") + 0.7))
    assert art.property("pad") == pytest.approx(0.35 * art.property("unit"))


def test_mouse_hits_the_key_below(draw):
    window, art, _ = draw('mode: "paint"')
    click(window, center(art, 1))
    assert window.property("seen") == "paint 1"
    window, art, _ = draw('mode: "pick"')
    click(window, center(art, 1))
    assert window.property("seen") == "pick 4"
    click(window, center(art, 37, -0.1, 0.2))  # Ecke der Enter-Taste
    assert window.property("seen") == "pick 40"
