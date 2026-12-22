"""Bedient die Oberfläche mit Maus und Tastatur und vergleicht sie mit dem, was die nachgebauten Geräte bekommen haben."""

import importlib
import json
import os
import time

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_QUICK_BACKEND"] = "software"
qt = pytest.importorskip("desktopmanager.qt")

from desktopmanager import app as app_module
from desktopmanager.backend import Backend
from desktopmanager.core.demo import DemoFwupd, DemoSource
from desktopmanager.updates import Updates

QtCore, QtGui, QtQml, QtWidgets = qt.QtCore, qt.QtGui, qt.QtQml, qt.QtWidgets
QTest = importlib.import_module(f"{qt.BINDING}.QtTest").QTest
Qt = QtCore.Qt
Key, LEFT, NONE = Qt.Key, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
MOUSE, KEYBOARD, RAZER, SAIGGI = "rapoo-vt0-pro-4k-b", "logitech-g915", "razer-basilisk-v3-pro", "saiggi-tm-025"
OFFICE, HEADSET = "logitech-b034", "logitech-0ab5"


def plain(value):
    return value.toVariant() if hasattr(value, "toVariant") else value


class Ui:
    def __init__(self):
        self.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(["test"])
        self.messages, self.sent, self.toasts = [], [], []
        QtCore.qInstallMessageHandler(lambda kind, context, text: self.messages.append(text))
        self.backend = Backend(app_module._manager(True), demo=True)
        self.manager = self.backend.manager
        self.nodes = self.manager.scan_nodes()
        submit = self.manager.submit

        def spy(device_id, key, value):
            self.sent.append((device_id, key, value))
            submit(device_id, key, value)

        self.manager.submit = spy
        self.backend.toast.connect(lambda text, failed: self.toasts.append((text, failed)))
        self.updates = Updates(self.backend, fwupd=DemoFwupd(), app=DemoSource)
        self.engine = QtQml.QQmlApplicationEngine()
        self.engine.rootContext().setContextProperty("backend", self.backend)
        self.engine.rootContext().setContextProperty("updates", self.updates)
        self.engine.load(QtCore.QUrl.fromLocalFile(str(app_module.PACKAGE / "qml/Main.qml")))
        assert self.engine.rootObjects(), self.messages
        self.window = self.engine.rootObjects()[0]
        self.window.show()
        self.window.requestActivate()
        self.manager.start()
        self.spin(lambda: sum(d["configurable"] for d in self.backend.devices) == 7 and len(self.backend.devices) == 8)

    def close(self):
        self.backend.manager.changed = lambda devices: None
        self.backend.manager.message = lambda *_: None
        self.manager.stop()
        self.window.close()
        self.app.processEvents()
        QtCore.qInstallMessageHandler(None)

    def spin(self, check, seconds=8):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.app.processEvents()
            if check():
                return
            time.sleep(0.01)
        raise AssertionError("Zeit abgelaufen")

    def wait(self, seconds=0.15):
        end = time.monotonic() + seconds
        self.spin(lambda: time.monotonic() > end, seconds + 5)

    def idle(self):
        self.spin(lambda: not self.backend._pending)

    def open(self, page, device_id=""):
        QtCore.QMetaObject.invokeMethod(
            self.window, "open", QtCore.Q_ARG("QVariant", page), QtCore.Q_ARG("QVariant", device_id))
        self.wait()

    def device(self, device_id):
        return next(d for d in self.backend.devices if d["id"] == device_id)

    def settings(self, device_id):
        return self.device(device_id)["settings"]

    def port(self, path):
        return next(n.port for n in self.nodes if n.path == path)

    def nudge(self):
        """Ein Stand kommt vom Gerät, bei dem sich nur etwas Nebensächliches geändert hat."""
        for device in self.backend._real:
            device["hours_left"] = (device["hours_left"] or 1) + 1
        self.backend._refresh()
        self.wait(0.05)

    # ---- Bedienelemente ----

    def items(self, root=None):
        root = root or self.window.contentItem()
        yield root
        for child in root.childItems():
            yield from self.items(child)

    def find(self, kind, visible=True, **properties):
        found = [i for i in self.items() if i.metaObject().className().startswith(kind) and (not visible or i.isVisible())
                 and all(plain(i.property(k)) == v for k, v in properties.items())]
        assert found, (kind, properties)
        return found[0]

    def spot(self, item, x=0.5, y=0.5):
        """Punkt im Fenster; rollt die Seite bei Bedarf dorthin."""
        size = (item.property("width") * x, item.property("height") * y)
        page = item
        while page and not page.metaObject().className().startswith("PageArea") and page.property("contentY") is None:
            page = page.parentItem()
        point = item.mapToScene(QtCore.QPointF(*size))
        if page and page.property("contentHeight"):
            top = page.mapToScene(QtCore.QPointF(0, 0)).y()
            if not top + 20 < point.y() < top + page.property("height") - 20:
                most = max(0, page.property("contentHeight") - page.property("height"))
                page.setProperty("contentY", max(0, min(most, page.property("contentY") + point.y() - top - 200)))
                self.wait(0.05)
                point = item.mapToScene(QtCore.QPointF(*size))
        return point.toPoint()

    def click(self, item, x=0.5, y=0.5):
        QTest.mouseClick(self.window, LEFT, NONE, self.spot(item, x, y))
        self.wait(0.05)

    def drag(self, item, *points):
        spots = [self.spot(item, *p) for p in points]
        QTest.mousePress(self.window, LEFT, NONE, spots[0])
        for spot in spots[1:]:
            QTest.mouseMove(self.window, spot)
            self.app.processEvents()
        QTest.mouseRelease(self.window, LEFT, NONE, spots[-1])
        self.wait(0.05)

    def key(self, key, modifiers=NONE):
        QTest.keyClick(self.window, key, modifiers)
        self.app.processEvents()

    def type(self, text):
        for letter in text:
            QTest.keyClick(self.window, letter)
        self.app.processEvents()

    def focus(self):
        return self.window.activeFocusItem()


@pytest.fixture
def ui():
    ui = Ui()
    yield ui
    ui.close()
    assert [m for m in ui.messages if ".qml" in m] == []


def test_dpi_regler_bei_logitech_und_razer(ui):
    for device_id in (OFFICE, RAZER):
        ui.open("Controls", device_id)
        slide = ui.find("Slide", label="DPI")
        ui.drag(slide, (0.2, 0.9), (0.4, 0.9), (0.5, 0.9), (0.6, 0.9))
        dpi = ui.settings(device_id)["dpi"]
        assert ui.sent == [(device_id, "dpi", dpi)]  # nur der letzte Wert geht zum Gerät
        ui.idle()
        assert ui.settings(device_id)["dpi"] == dpi and slide.property("live") == dpi
        ui.sent.clear()


def test_abgezogen_waehrend_ein_wert_unterwegs_ist(ui):
    before = ui.settings(RAZER)["idle"]
    port = ui.port("/dev/demo5")
    port.gone = True
    ui.backend.set(RAZER, "idle", str(before + 3))
    ui.spin(lambda: all(d["id"] != RAZER for d in ui.backend.devices))
    port.gone = False
    ui.manager.rescan()
    ui.spin(lambda: any(d["id"] == RAZER and d["configurable"] for d in ui.backend.devices))
    assert ui.settings(RAZER)["idle"] == before
