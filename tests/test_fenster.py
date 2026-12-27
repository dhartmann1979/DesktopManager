"""Bedient die Oberfläche mit Maus und Tastatur und vergleicht sie mit dem, was die nachgebauten Geräte bekommen haben."""

import importlib
import json
import os
import time
from types import SimpleNamespace
from typing import ClassVar

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_QUICK_BACKEND"] = "software"
qt = pytest.importorskip("desktopmanager.qt")

from desktopmanager import app as app_module
from desktopmanager.backend import Backend
from desktopmanager.core.demo import DemoFwupd, DemoSource
from desktopmanager.depot import Depot
from desktopmanager.displays import Displays
from desktopmanager.games import GamesBridge
from desktopmanager.keycheck import KeyCheck
from desktopmanager.padlive import PadLive
from desktopmanager.rescue import Rescue
from desktopmanager.studio import StudioBridge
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

        def spy(device_id, key, value, live=False):
            if not live:  # Zwischenwerte beim Ziehen zählen nicht
                self.sent.append((device_id, key, value))
            submit(device_id, key, value, live=live)

        self.manager.submit = spy
        self.backend.toast.connect(lambda text, failed: self.toasts.append((text, failed)))
        self.updates = Updates(self.backend, fwupd=DemoFwupd(), app=DemoSource)
        self.updates.toast.connect(lambda text, failed: self.toasts.append((text, failed)))
        self.engine = QtQml.QQmlApplicationEngine()
        self.engine.rootContext().setContextProperty("backend", self.backend)
        self.engine.rootContext().setContextProperty("updates", self.updates)
        self.extra = StudioBridge(self.backend), Displays(self.backend), GamesBridge(self.backend), Rescue(self.updates)
        self.extra += (Depot(self.updates, self.extra[3]), KeyCheck(self.backend), PadLive(self.backend))
        for name, bridge in zip(("studio", "displays", "games", "rescue", "depot", "keycheck", "padlive"), self.extra):
            self.engine.rootContext().setContextProperty(name, bridge)
        self.engine.load(QtCore.QUrl.fromLocalFile(str(app_module.PACKAGE / "qml/Main.qml")))
        assert self.engine.rootObjects(), self.messages
        self.window = self.engine.rootObjects()[0]
        self.window.show()
        self.window.requestActivate()
        self.manager.start()
        used = {MOUSE, KEYBOARD, RAZER, SAIGGI, OFFICE, HEADSET}
        self.spin(lambda: used <= {d["id"] for d in self.backend.devices if d["configurable"]})

    def close(self):
        self.backend.manager.changed = lambda devices: None
        self.backend.manager.message = lambda *_: None
        self.manager.stop()
        self.window.close()
        self.engine.deleteLater()
        QtCore.QCoreApplication.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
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
    problems = [m for m in ui.messages if ".qml" in m]
    ui.close()
    assert problems == []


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


def press(ui, scan, key, modifiers=NONE):
    """Tastendruck mit Scancode, wie ihn X11 und Wayland liefern (Linux-Code + 8)"""
    for kind in (QtCore.QEvent.Type.KeyPress, QtCore.QEvent.Type.KeyRelease):
        event = QtGui.QKeyEvent(kind, key.value if hasattr(key, "value") else key, modifiers, scan + 8, 0, 0)
        QtCore.QCoreApplication.sendEvent(ui.window, event)
    ui.wait(0.05)


def command_field(ui):
    ui.open("KeyMacros", KEYBOARD)
    ui.find("KeyMacros").setProperty("chosen", 3)
    ui.wait(0.05)
    field = ui.find("Field", text="gnome-calculator")
    ui.click(field)
    QtCore.QMetaObject.invokeMethod(field, "selectAll")
    ui.type("firefox")
    return field


def command(ui, number="3"):
    return ui.settings(KEYBOARD)["g_keys"]["map"]["0"].get(number)


def test_befehl_bleibt_stehen_wenn_das_geraet_etwas_meldet(ui):
    field = command_field(ui)
    ui.nudge()
    assert field.property("text") == "firefox"


def test_befehl_gilt_auch_ohne_enter(ui):
    command_field(ui)
    ui.click(ui.find("Txt", text="G2"))  # Klick daneben: gehört noch zu G3
    assert ui.find("KeyMacros").property("chosen") == 2
    assert command(ui) == {"type": "command", "command": "firefox"} and command(ui, "2")["type"] == "keys"


def test_befehl_gilt_auch_beim_seitenwechsel(ui):
    command_field(ui)
    ui.open("Controls", RAZER)  # so öffnet auch das Tray ein anderes Gerät
    ui.idle()
    assert command(ui)["command"] == "firefox" and {device_id for device_id, *_ in ui.sent} == {KEYBOARD}


def test_getippte_dpi(ui):
    ui.open("MousePower", MOUSE)
    field = ui.find("Field")
    ui.click(field)
    QtCore.QMetaObject.invokeMethod(field, "selectAll")
    ui.type("3000")
    ui.click(ui.find("Txt", text="800"))  # die Kachel der ersten Stufe
    ui.idle()
    settings = ui.settings(MOUSE)
    assert settings["stages"][:2] == [800, 3000] and settings["stage"] == 0
    ui.click(field)
    QtCore.QMetaObject.invokeMethod(field, "selectAll")
    ui.key(Key.Key_Backspace)
    ui.click(ui.find("Txt", text="Leistung"))
    assert field.property("text") == "800"  # leer ist keine DPI


def test_unfertiger_farbwert_bleibt_nicht_stehen(ui):
    ui.open("KeyLight", HEADSET)
    field = ui.find("Field", text="#bf5af2")
    for typed, shown in (("#12", "#bf5af2"), ("00ff00", "#00ff00")):
        ui.click(field)
        QtCore.QMetaObject.invokeMethod(field, "selectAll")
        ui.type(typed)
        ui.key(Key.Key_Return)
        assert field.property("text") == shown
    ui.idle()
    assert ui.settings(HEADSET)["lighting"]["color"] == "#00ff00"


def test_tastenkuerzel_aufnehmen(ui):
    ui.open("KeyMacros", KEYBOARD)
    ui.find("KeyMacros").setProperty("chosen", 2)
    ui.wait(0.05)
    ui.sent.clear()
    label = [i for i in ui.items() if i.property("text") == "Strg + Alt + T"][-1]  # davor steht die Liste der Tasten
    box = label.parentItem()

    def capturing():
        return label.property("text") == "Kürzel jetzt drücken"

    # Mit Tab vorbeigehen ändert nichts
    box.forceActiveFocus()
    press(ui, 15, Key.Key_Tab)
    assert ui.sent == [] and not box.property("activeFocus")
    # Ein Klick woanders hin bricht die Aufnahme ab
    ui.click(box)
    assert capturing()
    ui.click(ui.find("Txt", text="Was soll die Taste tun?"))
    press(ui, 30, Key.Key_A)
    assert ui.sent == [] and not capturing()
    # Aufgenommen werden auch Tab, Escape und AltGr; ein Umschalter allein zählt noch nicht
    shift, altgr = Qt.KeyboardModifier.ShiftModifier, Qt.KeyboardModifier.GroupSwitchModifier
    for scan, key, modifiers, mods, usage in ((15, Key.Key_Tab, NONE, 0, 0x2B), (1, Key.Key_Escape, shift, 2, 0x29), (16, Key.Key_At, altgr, 64, 0x14)):
        ui.click(box)
        press(ui, 42, Key.Key_Shift, shift)
        assert capturing()
        press(ui, scan, key, modifiers)
        assert command(ui, "2") == {"type": "keys", "mods": mods, "usage": usage}
    # Ohne Maus beginnt die Aufnahme mit der Leertaste
    box.forceActiveFocus()
    press(ui, 57, Key.Key_Space)
    press(ui, 25, Key.Key_P)
    assert command(ui, "2") == {"type": "keys", "mods": 0, "usage": 0x13}


def popups(ui):
    return [i for i in ui.items() if i.metaObject().className().startswith("QQuickListView") and i.isVisible()]


def test_auswahlliste_schliesst_beim_zweiten_klick(ui):
    ui.open("MouseButtons", MOUSE)
    pick = ui.find("Pick")
    ui.click(pick)
    ui.spin(lambda: popups(ui))
    ui.click(pick)
    ui.wait(0.4)
    assert not popups(ui)


def test_auswahlliste_mit_der_tastatur(ui):
    ui.open("MouseButtons", MOUSE)
    ui.click(ui.find("Txt", text="Mausrad-Klick"))
    ui.wait(0.05)
    pick = ui.find("Pick")
    pick.forceActiveFocus()
    ui.key(Key.Key_Space)
    ui.spin(lambda: popups(ui))
    for _ in range(2):
        ui.key(Key.Key_Down)
    ui.key(Key.Key_Return)
    ui.idle()
    assert ui.settings(MOUSE)["buttons"]["2"] == [3, 0, 16, 0]  # Mittelklick, Zurück, Vorwärts
    ui.spin(lambda: not popups(ui))
    # Die Liste öffnet beim gewählten Eintrag, auch wenn er weiter unten steht
    ui.backend.set(MOUSE, "buttons", json.dumps({**ui.settings(MOUSE)["buttons"], "2": [7, 0, 0, 0]}))
    ui.idle()
    ui.key(Key.Key_Space)
    ui.spin(lambda: popups(ui))
    assert popups(ui)[0].property("contentY") > 100
    ui.key(Key.Key_Escape)


def test_vorlagen_ueberschreiben_und_loeschen_nur_mit_rueckfrage(ui):
    ui.open("MousePresets", MOUSE)
    ui.backend.set(MOUSE, "sleep", "20")
    ui.idle()
    first = json.loads(ui.backend.presetsJson)[MOUSE]["Vor DesktopManager"]

    def saved():
        return json.loads(ui.backend.presetsJson)[MOUSE]

    def store(name):
        ui.click(ui.find("Field"))
        ui.type(name)
        ui.key(Key.Key_Return)

    store("Arbeit")
    assert saved()["Arbeit"]["sleep"] == 20
    ui.backend.set(MOUSE, "sleep", "30")
    ui.idle()
    store("Arbeit")
    assert saved()["Arbeit"]["sleep"] == 20
    ui.click(ui.find("Pill", text="Wirklich ersetzen?"))
    assert saved()["Arbeit"]["sleep"] == 30
    # Den Ausgangszustand kann man nicht überschreiben
    for _ in range(2):
        ui.backend.savePreset(MOUSE, "Vor DesktopManager")
    assert saved()["Vor DesktopManager"] == first and ui.toasts[-1][1]
    trash = [i for i in ui.items() if i.metaObject().className().startswith("Pill") and i.property("icon") == "trash"]
    ui.click(trash[1])
    assert set(saved()) == {"Vor DesktopManager", "Arbeit"}
    ui.click(ui.find("Pill", text="Wirklich löschen?"))
    assert set(saved()) == {"Vor DesktopManager"}


def test_langer_vorlagenname_laeuft_nicht_in_den_knopf(ui):
    ui.window.setWidth(980)
    ui.backend.savePreset(MOUSE, "W" * 40)
    ui.open("MousePresets", MOUSE)
    name = ui.find("Txt", text="W" * 40)
    card = name
    while not card.metaObject().className().startswith("PresetCard"):
        card = card.parentItem()
    end = name.mapToScene(QtCore.QPointF(min(name.property("width"), name.property("contentWidth")), 0)).x()
    assert end < card.mapToScene(QtCore.QPointF(card.property("width"), 0)).x()


def test_leeres_kuerzel_wird_benannt(ui):
    ui.open("MouseButtons", MOUSE)
    ui.click(ui.find("Txt", text="Mausrad-Klick"))
    ui.backend.set(MOUSE, "buttons", json.dumps({**ui.settings(MOUSE)["buttons"], "2": [2, 0, 0, 0]}))
    ui.idle()
    ui.wait(0.05)
    assert ui.find("Card", hint="Aktuell: Kürzel fehlt")


def test_alles_mit_tab_erreichbar(ui):
    """Tasten, Stufen und Farben lassen sich ohne Maus wählen, und die Seite rollt mit."""
    ui.window.setHeight(640)

    def walk(until, most=80):
        for _ in range(most):
            ui.key(Key.Key_Tab)
            if until(ui.focus()):
                return ui.focus()
        raise AssertionError("mit Tab nicht erreichbar")

    ui.open("MousePower", MOUSE)
    walk(lambda i: i.property("tone") is not None and i.property("index") == 2)
    ui.key(Key.Key_Space)
    ui.idle()
    assert ui.settings(MOUSE)["stage"] == 2
    ui.open("KeyMacros", KEYBOARD)
    walk(lambda i: i.property("number") == 4)
    ui.key(Key.Key_Space)
    assert ui.find("KeyMacros").property("chosen") == 4
    ui.open("MouseButtons", MOUSE)
    last = walk(lambda i: i.property("button") is not None and i.property("index") == 8)
    ui.key(Key.Key_Space)
    assert ui.find("MouseButtons").property("chosen") == 9  # das Seitenrad
    ui.wait(0.2)  # die Karte darüber wechselt, danach rollt die Seite nach
    bottom = last.mapToScene(QtCore.QPointF(0, last.property("height"))).y()
    assert bottom <= ui.window.height()
    ui.open("KeyLight", HEADSET)
    walk(lambda i: i.property("modelData") == "#ff453a")
    ui.key(Key.Key_Space)
    ui.idle()
    assert ui.settings(HEADSET)["lighting"]["color"] == "#ff453a"


class Source:
    """Eine App-Version steht bereit."""

    loaded: ClassVar[list] = []

    @staticmethod
    def kind():
        return "installed"

    @classmethod
    def staged(cls):
        return "9.9.9" if cls.loaded else ""

    @staticmethod
    def latest():
        return SimpleNamespace(version="9.9.9", notes="Neues")

    @classmethod
    def fetch(cls, release):
        cls.loaded.append(release.version)


def test_nur_melden_laedt_auch_beim_suchen_nichts(ui):
    Source.loaded = []
    ui.updates.source = Source
    ui.backend.setApp("updates", '"notify"')
    ui.open("Updates")
    ui.click(ui.find("Pill", text="Suchen"))
    ui.spin(lambda: ui.updates.checked and not ui.updates.state)
    assert Source.loaded == [] and "9.9.9 ist da" in ui.toasts[-1][0]
    ui.click(ui.find("Pill", text="Laden"))
    ui.spin(lambda: ui.updates.ready)
    assert Source.loaded == ["9.9.9"]
    ui.wait(0.05)
    assert ui.find("Pill", text="Jetzt neu starten")


def test_rueckfrage_gilt_nur_dem_angetippten_geraet(ui):
    installed = []
    ui.updates.fwupd.install = installed.append
    known = [{"vendor": "logitech", "updatable": True, "problem": "", "id": letter * 40, "name": f"Gerät {letter}",
              "version": "1", "pids": [], "update": "2", "minutes": 1} for letter in "bc"]
    ui.updates.fwupd.devices = lambda: list(known)
    ui.open("Service")
    ui.updates.openService()
    ui.spin(lambda: len(ui.updates.known) == 2)
    ui.wait(0.05)
    ui.click(next(i for i in ui.items() if i.property("text") == "Aktualisieren" and i.metaObject().className().startswith("Pill")))
    assert any("Gerät b wirklich" in str(i.property("title")) for i in ui.items() if i.isVisible())
    # Das erste hat inzwischen ein anderes Programm aktualisiert, das zweite rückt an seine Stelle
    ui.updates.known = [{**known[0], "update": ""}, known[1]]
    ui.updates.changed.emit()
    ui.wait(0.05)
    next(i for i in ui.items() if i.metaObject().className().startswith("Switch8") and i.isVisible() and "Kabel sitzt fest" in i.property("label")).toggled.emit(True)
    ui.click(ui.find("Pill", text="Jetzt schreiben"))
    assert not ui.updates.flashing and installed == []


def test_schneller_strich_auf_der_tastatur_laesst_keine_taste_aus(ui):
    ui.backend.set(KEYBOARD, "lighting", json.dumps({**ui.settings(KEYBOARD)["lighting"], "source": "app", "effect": "keys", "keys": {}}))
    ui.idle()
    ui.open("KeyLight", KEYBOARD)
    art = ui.find("KeyboardArt")
    keys, unit = plain(art.property("keys")), art.property("unit")
    left, right = (next(k for k in keys if k.get("usage") == usage) for usage in (0x04, 0x0B))  # A und H
    area = next(i for i in ui.items(art) if i.metaObject().className().startswith("QQuickMouseArea") and i.width() > unit * 10)
    ui.drag(area, *(((k["x"] + k["w"] / 2) * unit / area.width(), (k["y"] + k["h"] / 2) * unit / area.height()) for k in (left, right)))
    ui.idle()
    assert len(ui.settings(KEYBOARD)["lighting"]["keys"]) == 6  # A S D F G H


def test_symbole_in_der_leiste_mit_der_maus_ordnen(ui):
    ui.open("Settings")
    ui.spin(lambda: len(json.loads(ui.backend.iconsJson)) > 5)

    def order():
        return [d["id"] for d in json.loads(ui.backend.iconsJson)]

    def shown():
        rows = [i for i in ui.items() if i.isVisible() and i.property("over") is not None and i.property("place") is not None]
        return [r.property("name") for r in sorted(rows, key=lambda r: r.property("y"))]

    before = order()
    assert shown() == before
    listing = next(i for i in ui.items() if i.property("held") is not None and i.property("limit") is not None)
    step, height = listing.property("step"), listing.height()
    ui.drag(listing, *((0.3, (20 + step * place) / height) for place in (0, 0.4, 1, 1.6, 2)))
    assert order() == [*before[1:3], before[0], *before[3:]]
    ui.wait(0.4)  # die Zeilen gleiten an ihren Platz
    assert shown() == order()
    QTest.mouseClick(ui.window, LEFT, NONE, ui.spot(listing, 1 - 30 / listing.width(), 20 / height))
    ui.wait()
    assert ui.backend.app["tray"]["hidden"] == [order()[0]]
    assert not [m for m in ui.messages if "IconOrder" in m or "Settings.qml" in m]
