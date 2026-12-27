"""Bedient Lichtstudio und Display-Seite mit echten Mausereignissen. Jede QML-Meldung gilt als Fehler."""

import importlib
import json
import os
import sys
import time

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_QUICK_BACKEND"] = "software"
qt = pytest.importorskip("desktopmanager.qt")

from desktopmanager.core import studio as core
from desktopmanager.displays import DEFAULTS, unpack

QtCore = qt.QtCore
QTest = importlib.import_module(qt.BINDING + ".QtTest").QTest
LEFT, RIGHT = QtCore.Qt.MouseButton.LeftButton, QtCore.Qt.MouseButton.RightButton
PLAIN, SHIFT = QtCore.Qt.KeyboardModifier.NoModifier, QtCore.Qt.KeyboardModifier.ShiftModifier
APEX, MOUSE, G915 = "steelseries-apex-pro", "razer-basilisk-v3-pro", "logitech-g915"
W, A, S, D, H = 23, 1, 19, 4, 8  # LEDs der Tasten


def plain(value):
    return value.toVariant() if hasattr(value, "toVariant") else value


def items(item):
    waiting = [item]
    while waiting:
        item = waiting.pop()
        yield item
        waiting += reversed(item.childItems())


class Bedienung:
    """Findet Bedienelemente nach Art und Beschriftung und klickt sie an."""

    def __init__(self, application, window, backend, nodes, messages):
        self.application, self.window, self.backend = application, window, backend
        self.nodes, self.messages, self.page = nodes, messages, None

    def spin(self, check=None, seconds=6.0):
        """Ohne Bedingung: kurz warten, bis alles neu gezeichnet ist."""
        end = time.monotonic() + (seconds if check else 0.012)
        while time.monotonic() < end:
            self.application.processEvents()
            self.application.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete.value)
            if check and (found := check()):
                return found
            time.sleep(0.003)
        assert not check, "Zeit abgelaufen"
        return None

    def open(self, name, device_id="", title=""):
        QtCore.QMetaObject.invokeMethod(self.window, "open", QtCore.Q_ARG("QVariant", name), QtCore.Q_ARG("QVariant", device_id))
        self.spin()
        self.page = title and next(i for i in items(self.window.contentItem()) if i.property("title") == title)

    def all(self, kind, within=None, **wanted):
        return [i for i in items(within or self.window.contentItem())
                if i.metaObject().className().startswith(kind) and i.isVisible() and i.width() > 0
                and all(i.property(k) == v for k, v in wanted.items())]

    def find(self, kind, within=None, **wanted):
        found = self.all(kind, within, **wanted)
        assert found, f"{kind} {wanted} nicht gefunden"
        return found[0]

    def show(self, item):
        """Rollt die Seite, bis das Element zu sehen ist."""
        def spot(it, part):
            return it.mapToItem(self.page, QtCore.QPointF(0, it.height() * part)).y()

        stage = next(iter(self.all("StudioStage", self.page)), None)
        below = stage is not None and spot(item, 0) > spot(stage, 1)  # die Bühne bleibt beim Rollen oben stehen
        covered = stage is not None and not below and item is not stage and self.page.property("contentY") > 0
        middle, top = spot(item, 0.5), spot(stage, 1) + 35 if below else 20
        if covered or not top < middle < self.page.height() - 20 or item.height() > 200:
            room = max(0, self.page.property("contentHeight") - self.page.height())
            goal = self.page.property("contentY") + middle - (self.page.height() - 50 if below else self.page.height() / 2)
            self.page.setProperty("contentY", 0 if covered else max(0, min(room, goal)))
            self.spin()
            self.spin()  # die Bühne rückt erst danach nach
            if covered:
                self.show(item)

    def at(self, item, x=0.5, y=0.5):
        self.show(item)
        return item.mapToScene(QtCore.QPointF(item.width() * x, item.height() * y)).toPoint()

    def click(self, item, x=0.5, y=0.5, button=LEFT):
        if callable(item):  # nach dem Rollen noch einmal suchen, die Liste kann neu entstanden sein
            self.show(item())
            item = item()
        QTest.mouseClick(self.window, button, PLAIN, self.at(item, x, y))
        self.spin()

    def pill(self, text):
        self.click(self.find("Pill", self.page, text=text))

    def segment(self, label):
        self.click(next(t for t in self.all("Txt", self.page, text=label) if t.parentItem().property("on") is not None))

    def pick(self, fallback, label):
        self.click(self.find("Pick", self.page, fallback=fallback))

        def entry():
            for view in self.all("QQuickListView"):
                text = next((t for t in self.all("Txt", view, text=label)), None)
                if text and 0 <= text.mapToItem(view, QtCore.QPointF(0, 0)).y() < view.height() - 16:
                    return text
                rest = view.property("contentHeight") - view.height()
                view.setProperty("contentY", 0 if view.property("contentY") >= rest else min(rest, view.property("contentY") + 150))
            return None

        self.spin(entry)
        self.spin()
        text = self.spin(entry)  # die Liste kann inzwischen neu entstanden sein
        QTest.mouseClick(self.window, LEFT, PLAIN, text.mapToScene(QtCore.QPointF(20, 8)).toPoint())
        self.spin(lambda: not self.all("QQuickListView"))

    def drag(self, points, button=LEFT, keys=PLAIN, release=True):
        QTest.mousePress(self.window, button, keys, points[0])
        for point in points[1:]:
            QTest.mouseMove(self.window, point)
            self.application.processEvents()
        if release:
            QTest.mouseRelease(self.window, button, keys, points[-1])
            self.spin()

    def type(self, field, text, enter=True):
        self.click(field)
        field.selectAll()
        for letter in text:
            QTest.keyClick(self.window, letter)
        if enter:
            QTest.keyClick(self.window, QtCore.Qt.Key.Key_Return)
        self.spin()

    # Lichtstudio

    @property
    def config(self):
        return self.backend.studio.studio.config

    @property
    def scene(self):
        return self.config["scenes"][self.config["current"]]

    @property
    def layers(self):
        return self.scene["layers"]

    @property
    def stage(self):
        return self.find("StudioStage", self.page)

    def led(self, device_id, led):
        """Bildpunkt einer LED auf der Bühne"""
        stage = self.stage
        self.show(stage)
        spot = next(s for s in plain(stage.property("spots")) if s["device"] == device_id and s["led"] == led)
        return stage.mapToScene(QtCore.QPointF(*(stage.property(shift) + (spot[a] + spot[b] / 2) * stage.property("unit")
                                                 for shift, a, b in (("shiftX", "x", "w"), ("shiftY", "y", "h"))))).toPoint()

    def row(self, place):
        """Zeile einer Ebene, 0 ist die unterste"""
        return next(i for i in items(self.page) if i.property("place") == place and i.property("entry") is not None)

    def scenes(self, *scenes, current=0, **values):
        self.backend.studio.set(json.dumps({**core.defaults(), "scenes": [{"name": n, "layers": ls} for n, ls in scenes],
                                            "current": current, **values}))
        self.backend.studio._before.clear()
        self.backend.studio.changed.emit()
        self.spin()

    # Display

    @property
    def screen(self):
        return self.backend.displays._of(APEX)

    def screens(self, *pages, **values):
        self.backend.displays.set(APEX, json.dumps({**DEFAULTS, "pages": list(pages), **values}))
        self.spin()


@pytest.fixture(scope="module")
def app(oberflaeche):
    messages = oberflaeche.messages
    hook, sys.excepthook = sys.excepthook, lambda kind, error, trace: messages.append(f"qml-Aufruf: {error!r}")
    ui = Bedienung(oberflaeche.application, oberflaeche.window, oberflaeche.backend, oberflaeche.nodes, messages)
    ui.spin(lambda: sum(d["configurable"] for d in ui.backend.devices) == 14, 10)
    note = next(i for i in items(ui.window.contentItem()) if i.property("failed") is not None)
    ui.spin(lambda: not note.isVisible(), 9)  # eine Meldung der vorigen Prüfdatei läge sonst über den Knöpfen
    yield ui
    ui.backend.studio.set(json.dumps(core.defaults()))
    ui.open("About")
    sys.excepthook = hook


@pytest.fixture
def ui(app):
    app.messages.clear()
    yield app
    problems = [m for m in app.messages if "qml" in m.lower() and "propagateSizeHints" not in m]
    assert problems == []


@pytest.fixture
def studio(ui):
    ui.scenes(("Eins", [core.layer("static"), core.layer("wave")]), ("Zwei", [core.layer("static", colors=["#101010"])]), ("Leer", []))
    ui.open("About")  # sonst bliebe die Seite vom vorigen Test stehen
    ui.open("Studio", title="Lichtstudio")
    return ui


@pytest.fixture
def display(ui):
    ui.screens({"type": "clock"}, {"type": "text", "text": "Hallo"}, {"type": "draw"})
    ui.open("About")  # sonst bliebe die Seite vom vorigen Test stehen
    ui.open("Screen", APEX, title="Display")
    return ui


# ---- Bühne ----


def test_malen_und_radieren(studio):
    studio.segment("Malen")  # legt die fehlende Mal-Ebene an
    assert [e["effect"] for e in studio.layers] == ["static", "wave", "paint"] and studio.page.property("chosen") == 2
    studio.drag([studio.led(APEX, led) for led in (A, S, D)])
    assert studio.layers[2]["keys"] == {APEX: {str(led): "#ff453a" for led in (A, S, D)}}
    studio.drag([studio.led(APEX, S), studio.led(APEX, S) + QtCore.QPoint(1, 0)], RIGHT, release=False)
    studio.spin(lambda: set(studio.layers[2]["keys"][APEX]) == {str(A), str(D)})  # wirkt schon vor dem Loslassen
    QTest.mouseRelease(studio.window, RIGHT, PLAIN, studio.led(APEX, S))
    studio.spin()
    assert set(studio.layers[2]["keys"][APEX]) == {str(A), str(D)}
    studio.pill("Rückgängig")
    assert set(studio.layers[2]["keys"][APEX]) == {str(A), str(S), str(D)}
    studio.pill("Alles füllen")
    assert len(studio.layers[2]["keys"]) == len(studio.backend.studio.studio.scene().places)
    studio.pill("Alles radieren")
    assert studio.layers[2]["keys"] == {}


def test_malen_ueber_zwei_geraete_mit_anderer_farbe(studio):
    studio.segment("Malen")
    studio.click(next(i for i in studio.all("QQuickRectangle", studio.page) if i.property("modelData") == "#30d158"))
    assert studio.page.property("brush") == "#30d158"
    def points():
        return [studio.led(APEX, A), studio.led(G915, A)]

    studio.spin(lambda: points() == points())  # beim Zurückrollen wandert die Bühne noch
    for place in (0, 1):
        studio.drag([points()[place]] * 2)
    assert studio.layers[2]["keys"] == {APEX: {str(A): "#30d158"}, G915: {str(A): "#30d158"}}


def test_schneller_strich_laesst_keine_taste_aus(studio):
    studio.segment("Malen")
    studio.drag([studio.led(APEX, A), studio.led(APEX, H)])  # ein einziger Sprung: A S D F G H
    assert set(studio.layers[2]["keys"][APEX]) == {str(led) for led in (A, S, D, 6, 7, H)}


def test_malwerkzeug_malt_immer_oder_ist_aus(studio):
    """Ein Strich mit dem Pinsel darf nicht spurlos verschwinden, nur weil jetzt eine andere Ebene gewählt ist."""
    studio.segment("Malen")
    studio.click(next(i for i in items(studio.page) if i.property("tones") is not None and i.property("index") == 1))
    assert studio.config["current"] == 1
    studio.drag([studio.led(APEX, A)] * 2)
    assert studio.page.property("tool") != "paint" or any(e["keys"] for e in studio.layers)


def test_bereich_aufziehen_und_mit_umschalt_ergaenzen(studio):
    studio.click(studio.row(1))
    a, d = studio.led(APEX, A), studio.led(APEX, D)
    step = QtCore.QPoint(4, 4)
    studio.drag([a - step, a, d + step])
    assert set(studio.layers[1]["targets"][APEX]) == {A, S, D} and studio.layers[0]["targets"] is None
    studio.drag([studio.led(APEX, W)], keys=SHIFT)
    studio.drag([studio.led(G915, A)], keys=SHIFT)
    assert set(studio.layers[1]["targets"][APEX]) == {A, S, D, W} and studio.layers[1]["targets"][G915] == [A]
    studio.drag([studio.led(APEX, W)])
    assert studio.layers[1]["targets"] == {APEX: [W]}
    studio.pill("Überall")
    assert studio.layers[1]["targets"] is None


def test_geraet_verschieben(studio):
    studio.segment("Anordnen")
    before = studio.backend.studio.studio.scene().places[MOUSE]
    start = erste_led(studio, MOUSE)
    unit = studio.stage.property("unit")
    studio.drag([start, start + QtCore.QPoint(5, 5), start + QtCore.QPoint(round(4 * unit), round(2 * unit))])
    after = studio.config["places"][MOUSE]
    assert abs(after[0] - before[0] - 4) <= 0.5 and abs(after[1] - before[1] - 2) <= 0.5
    studio.pill("Anordnung zurücksetzen")
    assert studio.config["places"] == {} and studio.backend.studio.studio.scene().places[MOUSE] == before


def erste_led(ui, device_id):
    return ui.led(device_id, next(s["led"] for s in plain(ui.stage.property("spots")) if s["device"] == device_id))


def test_buehne_ohne_ebenen(studio):
    studio.scenes(("Leer", []))
    for tool in ("Bereich wählen", "Anordnen"):
        studio.segment(tool)
        studio.drag([studio.led(APEX, A)] * 2)
        studio.drag([studio.led(APEX, A)], RIGHT)
        assert studio.layers == []
    studio.segment("Malen")
    studio.drag([studio.led(APEX, A)] * 2)
    assert [e["effect"] for e in studio.layers] == ["paint"] and studio.layers[0]["keys"] == {APEX: {str(A): "#ff453a"}}


# ---- Ebenen ----


def test_ebenen_anlegen_ordnen_ausblenden_loeschen(studio):
    def effects():
        return [e["effect"] for e in studio.layers]

    studio.pick("Neue Ebene hinzufügen", "Atmen")
    assert effects() == ["static", "wave", "breathe"] and studio.page.property("layerIndex") == 2
    studio.pill("Nach hinten")
    studio.pill("Nach hinten")
    assert effects() == ["breathe", "static", "wave"] and studio.page.property("layerIndex") == 0
    studio.pill("Nach vorn")
    assert effects() == ["static", "breathe", "wave"] and studio.page.property("layerIndex") == 1
    eye = next(i for i in items(studio.row(2)) if i.width() == 34 and i.height() == 20)
    studio.click(eye)
    assert [e["on"] for e in studio.layers] == [True, True, False] and studio.page.property("layerIndex") == 1
    studio.click(studio.find("Pill", studio.page, text="", icon="plus"))
    assert effects() == ["static", "breathe", "breathe", "wave"]
    for _ in range(4):
        studio.click(studio.find("Pill", studio.page, text="", icon="trash"))
    assert studio.layers == [] and not studio.all("Pill", studio.page, text="", icon="trash")
    studio.pill("Rückgängig")
    assert len(studio.layers) == 1 and studio.all("Pill", studio.page, text="", icon="trash")


def test_gewaehlte_ebene_ausserhalb_nach_szenenwechsel(studio):
    studio.click(studio.row(1))
    studio.backend.studio.set('{"current": 1}')  # nicht über die Seite: die Wahl bleibt bei Ebene 1
    studio.spin()
    assert studio.page.property("chosen") == 1 and studio.page.property("layerIndex") == 0
    studio.click(studio.row(0))
    studio.pick("Effekt wählen", "Feuer")
    assert [e["effect"] for e in studio.layers] == ["fire"]
    studio.backend.studio.set('{"current": 2}')
    studio.spin()
    studio.drag([studio.led(APEX, A)] * 2)
    assert studio.layers == [] and studio.page.property("active") is None


# ---- Einstellungen einer Ebene ----


def test_regler_vorschau_uebernehmen_zuruecknehmen(studio):
    saved = []
    save, studio.backend.manager.save = studio.backend.manager.save, lambda: saved.append(1)
    try:
        slide = studio.find("Slide", studio.page, label="Deckkraft")
        studio.drag([studio.at(slide, x, 0.8) for x in (0.9, 0.7, 0.5)], release=False)
        studio.spin(lambda: studio.layers[0]["opacity"] <= 55)
        shown = studio.layers[0]["opacity"]
        assert 45 <= shown <= 55 and not saved and not studio.backend.studio._before
        QTest.mouseRelease(studio.window, LEFT, PLAIN, studio.at(slide, 0.5, 0.8))
        studio.spin()
        assert studio.layers[0]["opacity"] == shown and saved and len(studio.backend.studio._before) == 1
    finally:
        studio.backend.manager.save = save
    studio.pill("Rückgängig")
    assert studio.layers[0]["opacity"] == 100 and slide.property("live") == 100
    assert not studio.find("Pill", studio.page, text="Rückgängig").isEnabled()


def test_helligkeit_je_geraet_schon_beim_ziehen(studio):
    saved = []
    save, studio.backend.manager.save = studio.backend.manager.save, lambda: saved.append(1)
    try:
        name = next(d["name"] for d in studio.backend.devices if d["id"] == APEX)
        slide = next(i for i in studio.all("Slide", studio.page) if i.property("label") == "Helligkeit" and i.parentItem().parentItem().property("dev").toVariant()["name"] == name)
        studio.drag([studio.at(slide, x, 0.8) for x in (0.9, 0.7, 0.4)], release=False)
        studio.spin(lambda: 30 <= studio.config["levels"].get(APEX, 100) <= 50)
        studio.backend.devicesChanged.emit()  # neue Messwerte brechen das Ziehen nicht ab
        studio.spin()
        assert slide.property("dragging") and not saved and set(studio.config["levels"]) == {APEX}
        QTest.mouseRelease(studio.window, LEFT, PLAIN, studio.at(slide, 0.4, 0.8))
        studio.spin()
        assert saved and studio.config["levels"][APEX] == slide.property("live")
    finally:
        studio.backend.manager.save = save


def farbe(ui, color):
    ui.click(next(i for i in ui.all("QQuickRectangle", ui.page) if i.property("modelData") == color and i.width() == 28))


def test_farben_aendern(studio):
    studio.click(studio.row(1))
    tones = [i for i in studio.all("QQuickRectangle", studio.page) if i.width() == 34 and i.height() == 34]
    assert len(tones) == len(core.RAINBOW)
    studio.click(tones[2])
    farbe(studio, "#bf5af2")
    assert studio.layers[1]["colors"] == [*core.RAINBOW[:2], "#bf5af2", *core.RAINBOW[3:]]
    plane = next(i for i in studio.all("QQuickRectangle", studio.find("ColorPick", studio.page)) if i.height() == 130)
    studio.drag([studio.at(plane, 0.5, 0.5), studio.at(plane, 0.9, 0.9), studio.at(plane, 0.0, 0.0)])
    assert studio.layers[1]["colors"][2] in ("#ffffff", "#fefefe", "#fefdff")


def test_farbe_nach_szenenwechsel(studio):
    """Die gewählte Farbe Nummer 5 gibt es in der nächsten Szene nicht."""
    studio.scenes(("Bunt", [core.layer("wave")]), ("Schlicht", [core.layer("static")]))
    studio.click([i for i in studio.all("QQuickRectangle", studio.page) if i.width() == 34 and i.height() == 34][4])
    studio.click(next(i for i in items(studio.page) if i.property("tones") is not None and i.property("index") == 1))
    farbe(studio, "#30d158")
    assert studio.layers[0]["colors"] == ["#30d158"]


def test_getippte_farbe_beim_loeschen_der_letzten_ebene(studio):
    studio.scenes(("Eine", [core.layer("static")]))
    studio.type(studio.find("Field", studio.find("ColorPick", studio.page)), "#123456", enter=False)
    studio.click(studio.find("Pill", studio.page, text="", icon="trash"))
    assert studio.layers == []


# ---- Szenen ----


def test_szenen_anlegen_duplizieren_umbenennen_loeschen(studio):
    def names():
        return [s["name"] for s in studio.config["scenes"]], studio.config["current"]

    studio.pill("Leere Szene")
    assert names() == (["Eins", "Zwei", "Leer", "Szene"], 3) and studio.layers == []
    studio.click(next(i for i in items(studio.page) if i.property("tones") is not None and i.property("index") == 0))
    studio.click(next(p for p in studio.all("Pill", studio.page, text="Duplizieren") if p.property("icon") == "gallery"))
    assert names() == (["Eins", "Zwei", "Leer", "Szene", "Eins 2"], 4) and studio.layers == studio.config["scenes"][0]["layers"]
    studio.pill("Umbenennen")
    studio.type(next(f for f in studio.all("Field", studio.page) if f.property("maximumLength") == 24), "Abend")
    assert names()[0][4] == "Abend" and not studio.page.property("naming")
    studio.pill("Szene löschen")
    assert names() == (["Eins", "Zwei", "Leer", "Szene"], 3)
    studio.pill("Rückgängig")
    assert names() == (["Eins", "Zwei", "Leer", "Szene", "Abend"], 4)


# ---- Vorlagen ----


@pytest.fixture
def gallery(studio):
    studio.open("Templates", title="Vorlagen")
    studio.page.setProperty("group", "")
    return studio


def tile(ui, name):
    return next(i for i in items(ui.page) if i.property("modelData") is not None and i.property("cellWidth") is None
                and isinstance(plain(i.property("modelData")), dict) and plain(i.property("modelData")).get("name") == name)


def test_vorlage_mit_einem_klick(gallery):
    gallery.click(tile(gallery, "Feuerwerk"))
    assert gallery.scene["name"] == "Feuerwerk" and [e["effect"] for e in gallery.layers] == ["gradient", "starlight", "fireworks"]
    assert gallery.window.property("page") == "Studio"
    # Unverändert noch einmal gewählt: keine zweite Szene. Nach einer Änderung bleibt die eigene erhalten.
    count = len(gallery.config["scenes"])
    gallery.backend.studio.applyTemplate("Feuerwerk")
    assert len(gallery.config["scenes"]) == count
    scenes = json.loads(json.dumps(gallery.config["scenes"]))
    scenes[-1]["layers"][2]["speed"] = 99
    gallery.backend.studio.set(json.dumps({"scenes": scenes}))
    gallery.backend.studio.applyTemplate("Feuerwerk")
    assert [s["name"] for s in gallery.config["scenes"]][-2:] == ["Feuerwerk", "Feuerwerk 2"]


def test_vorschau_bewegt_sich_und_rechnet_nur_sichtbares(gallery):
    gallery.spin(lambda: "Feuerwerk" in plain(gallery.page.property("frames"))["names"])
    first = plain(gallery.page.property("frames"))
    assert len(first["names"]) < len(plain(gallery.page.property("catalog"))["templates"])
    gallery.spin(lambda: plain(gallery.page.property("frames"))["source"] != first["source"])
    gallery.pill("Natur")
    gallery.spin(lambda: "Gewitter" in plain(gallery.page.property("frames"))["names"])
    assert "Feuerwerk" not in plain(gallery.page.property("frames"))["names"]


def test_vorlage_nur_fuer_tasten(gallery):
    gallery.backend.studio.applyTemplate("WASD-Fokus")
    assert gallery.layers[2]["targets"] == {G915: [23, 1, 19, 4], APEX: [23, 1, 19, 4]}


def logo(path, animated=False):
    from PIL import Image

    red, blue = Image.new("RGB", (400, 400), "#101060"), Image.new("RGB", (400, 400), "#0000e0")
    red.paste("#e00000", (100, 150, 300, 250))  # der einfarbige Rand fällt weg
    red.save(path, save_all=animated, **({"append_images": [blue], "duration": 200} if animated else {}))


@pytest.mark.parametrize("animated", [False, True])
def test_eigenes_bild_fuer_tasten_und_display(gallery, tmp_path, animated):
    pytest.importorskip("PIL")
    path = tmp_path / ("Mein Logo.gif" if animated else "Mein Logo.png")
    logo(path, animated)
    bridge = gallery.backend.studio
    before = bridge._choose
    gallery.screens({"type": "clock"})
    bridge._choose = lambda: str(path)
    try:
        assert bridge.pictureTemplate(True)
    finally:
        bridge._choose = before
    assert gallery.scene["name"] == "Mein Logo" and gallery.layers[1]["effect"] == "picture"
    assert len(gallery.layers[1]["picture"]["frames"]) == 1 + animated
    assert core.clean(json.loads(json.dumps(gallery.config))) == gallery.config
    frame = core.Scene(gallery.layers, {"k": core.key_leds("full")}, {}, {}).frame(0)["k"]
    assert gallery.layers[0]["colors"] == ["#101060"] or animated  # GIFs haben eine eigene Palette
    if not animated:
        assert frame[H][0] > 200 and frame[H][1] < 20 and frame[38] == (16, 16, 96)  # das Logo füllt die Höhe, daneben die Farbe des Randes
    assert [p["type"] for p in gallery.screen["pages"]] == ["clock", "image"]


def test_bild_abgebrochen_oder_kaputt(gallery, tmp_path):
    bridge = gallery.backend.studio
    before = bridge._choose
    broken = tmp_path / "kaputt.png"
    broken.write_text("kein Bild")
    saved = json.dumps(gallery.config)
    try:
        for path in ("", str(broken)):
            bridge._choose = lambda path=path: path
            assert not bridge.pictureTemplate(True)
    finally:
        bridge._choose = before
    assert json.dumps(gallery.config) == saved
    note = next(i for i in items(gallery.window.contentItem()) if i.property("failed") is not None)
    gallery.spin(lambda: not note.isVisible(), 9)


def test_laufschrift_tippen(studio):
    studio.pick("Effekt wählen", "Laufschrift")
    studio.type(next(f for f in studio.all("Field", studio.page) if f.property("maximumLength") == 80), "Hallo Du", enter=False)
    assert studio.layers[0]["text"] == "Hallo Du"


def test_rueckgaengig_nach_geloeschter_szene(studio):
    before = json.dumps(studio.config["scenes"])
    studio.pill("Szene löschen")
    studio.pill("Szene löschen")
    assert [s["name"] for s in studio.config["scenes"]] == ["Leer"]
    assert not studio.find("Pill", studio.page, text="Szene löschen").isEnabled()
    studio.pill("Rückgängig")
    studio.pill("Rückgängig")
    assert json.dumps(studio.config["scenes"]) == before and studio.config["current"] == 0
    studio.pill("Rückgängig")  # nichts mehr da
    assert json.dumps(studio.config["scenes"]) == before


# ---- Geräte ----


def switch(ui, name):
    return next(s for s in ui.all("Switch8", ui.page) if name in s.property("label"))


def test_geraet_macht_nicht_mit(studio):
    studio.click(lambda: switch(studio, "Apex"))
    assert studio.config["skip"] == [APEX] and not switch(studio, "Apex").property("on")
    studio.click(lambda: switch(studio, "Apex"))
    assert studio.config["skip"] == [] and switch(studio, "Apex").property("on")


def test_licht_vom_tray_aus_bei_offener_seite(studio):
    """Der Umschalter im Tray ändert ``skip``. Die offene Seite muss das zeigen und darf es nicht überschreiben."""
    studio.config["on"] = True
    try:
        studio.backend.toggleLight(G915)
        assert studio.config["skip"] == [G915]
        studio.spin(lambda: not studio.backend._pending)
        studio.spin()
        assert not switch(studio, "G915").property("on")
        studio.click(lambda: switch(studio, "Apex"))
        assert set(studio.config["skip"]) == {G915, APEX}
    finally:
        studio.config["skip"] = [G915]
        studio.backend.toggleLight(G915)  # bringt auch das Licht der Tastatur zurück
        studio.scenes(("Eins", []))


@pytest.fixture
def ohne_maus(ui):
    """Zieht ein Gerät ab und steckt es danach wieder an."""
    nodes = [n for n in ui.nodes if n.vid == 0x1532]

    def known():
        return any(d["id"] == MOUSE and d["configurable"] for d in ui.backend.devices)

    def away():
        for node in nodes:
            ui.nodes.remove(node)
        ui.backend.rescan()
        ui.spin(lambda: not known())
        ui.spin()

    def back():
        ui.nodes.extend(n for n in nodes if n not in ui.nodes)
        ui.backend.rescan()
        ui.spin(known)
        ui.spin()

    yield away, back
    back()


def test_geraet_verschwindet_bei_offener_seite(studio, ohne_maus):
    away, back = ohne_maus
    studio.segment("Anordnen")
    start = erste_led(studio, MOUSE)
    studio.drag([start, start + QtCore.QPoint(30, 10)], release=False)
    away()
    QTest.mouseRelease(studio.window, LEFT, PLAIN, start)
    studio.spin()
    assert MOUSE not in {s["device"] for s in plain(studio.stage.property("spots"))}
    back()
    assert MOUSE in {s["device"] for s in plain(studio.stage.property("spots"))}


def test_platz_eines_getrennten_geraets_bleibt(studio, ohne_maus):
    away, _ = ohne_maus
    studio.scenes(("Eins", []), places={MOUSE: [50, 3]})
    away()
    studio.segment("Anordnen")
    start = studio.led(APEX, A)
    studio.drag([start, start + QtCore.QPoint(40, 20)])
    assert APEX in studio.config["places"]
    assert studio.config["places"].get(MOUSE) == [50, 3]


# ---- Display ----


def kinds(ui):
    return [p["type"] for p in ui.screen["pages"]]


def test_seiten_anlegen_ordnen_loeschen(display):
    display.pick("Seite hinzufügen", "Auslastung")
    assert kinds(display) == ["clock", "text", "draw", "system"] and display.page.property("chosen") == 3
    assert display.backend.displays._fixed == {APEX: 3}
    display.pill("Weiter vorn")
    display.pill("Weiter vorn")
    assert kinds(display) == ["clock", "system", "text", "draw"] and display.backend.displays._fixed == {APEX: 1}
    display.pill("Weiter hinten")
    assert kinds(display) == ["clock", "text", "system", "draw"]
    display.pill("Seite löschen")
    assert kinds(display) == ["clock", "text", "draw"] and display.page.property("chosen") == -1
    assert display.backend.displays._fixed == {}
    for _ in range(2):
        display.click(next(p for p in display.all("Pill", display.page) if p.property("text").startswith("1. ")))
        display.pill("Seite löschen")
    display.click(next(p for p in display.all("Pill", display.page) if p.property("text").startswith("1. ")))
    display.pill("Seite löschen")  # die letzte bleibt
    assert kinds(display) == ["draw"]


def test_zeichnen_und_radieren(display):
    display.pill("3. Zeichnung")
    image = next(i for i in display.all("QQuickImage", display.page) if i.width() > 200)
    places = [None]

    def still():  # die Seite gleitet beim Öffnen noch ein paar Pixel herein
        places.append(display.at(image, 0, 0))
        return len(places) > 8 and len(set(places[-8:])) == 1

    display.spin(still)
    dot = image.width() / 128

    def pixel(x, y):
        rows = display.backend.displays._rows[APEX]
        return unpack(rows, 128, 40).pixelColor(x, y).red() == 255

    def spot(x, y):
        return display.at(image, (x + 0.5) * dot / image.width(), (y + 0.5) * dot / image.height())

    display.drag([spot(10, 10), spot(20, 10), spot(20, 20)])
    assert all(pixel(x, 10) for x in range(10, 21)) and pixel(20, 20) and not pixel(9, 10)
    display.drag([spot(15, 10)], RIGHT)
    assert not pixel(15, 10) and pixel(14, 10)
    display.segment("Radierer")
    display.drag([spot(20, 12), spot(20, 200)])  # über den Rand hinaus
    assert not pixel(20, 15) and pixel(20, 11)
    assert display.screen["pages"][2]["rows"]
    display.pill("Leeren")
    assert not pixel(10, 10)


def test_text_eingeben(display):
    display.pill("2. Text")
    field = display.find("Field", display.page)
    assert field.property("text") == "Hallo"
    display.type(field, "Moin")
    assert display.screen["pages"][1] == {"type": "text", "text": "Moin"}


@pytest.mark.parametrize("target", ["3. Text", "Übersicht"])
def test_getippter_text_ueberlebt_den_wechsel(display, target):
    """Ohne Eingabetaste gleich weitergeklickt: Der Text gehört zu seiner Seite."""
    display.screens({"type": "clock"}, {"type": "text", "text": "Hallo"}, {"type": "text", "text": "Zwei"})
    display.pill("2. Text")
    display.type(display.find("Field", display.page), "Moin", enter=False)
    if target == "Übersicht":
        QTest.mouseClick(display.window, LEFT, PLAIN, display.find("NavTabs").mapToScene(QtCore.QPointF(20, 10)).toPoint())
        display.spin()
    else:
        display.pill(target)
    assert display.screen["pages"] == [{"type": "clock"}, {"type": "text", "text": "Moin"}, {"type": "text", "text": "Zwei"}]


def test_schalter_und_wechselzeit(display):
    display.click(display.find("Switch8", display.page, label="Das Gerät zeigt sein eigenes Bild"))
    display.click(display.find("Switch8", display.page, label="Farben umkehren"))
    slide = display.find("Slide", display.page, label="Seite wechseln nach")
    display.drag([display.at(slide, x, 0.8) for x in (0.1, 0.5, 0.999)])
    assert (display.screen["on"], display.screen["invert"], display.screen["every"]) == (True, True, 60)
    display.click(display.find("Switch8", display.page, label="DesktopManager zeigt das Bild auf dem Gerät"))
    assert not display.screen["on"]


def test_seite_verlassen_loest_die_festgehaltene(display):
    display.pill("2. Text")
    assert display.backend.displays._fixed == {APEX: 1}
    display.open("Overview")
    display.spin()
    assert display.backend.displays._fixed == {}


def test_tastatur_verschwindet_bei_offener_displayseite(display):
    display.pill("3. Zeichnung")
    node = next(n for n in display.nodes if n.pid == 0x1610)
    display.nodes.remove(node)
    try:
        display.backend.rescan()
        display.spin(lambda: not any(d["id"] == APEX for d in display.backend.devices))
        display.spin()
        assert display.window.property("page") == "Overview" and display.backend.displays._fixed == {}
    finally:
        display.nodes.append(node)
        display.backend.rescan()
        display.spin(lambda: any(d["id"] == APEX and d["configurable"] for d in display.backend.devices))
    display.open("Screen", APEX, title="Display")
    assert kinds(display) == ["clock", "text", "draw"]


def test_suche_farbwelt_und_zufall(gallery):
    gallery.type(gallery.find("Field", gallery.page, placeholderText="Vorlage suchen"), "nordlicht")
    assert [t["name"] for t in plain(gallery.page.property("shown"))] == ["Nordlicht", "Nordlicht in Rot"]
    gallery.spin(lambda: plain(gallery.page.property("frames"))["names"] == ["Nordlicht", "Nordlicht in Rot"])
    gallery.page.setProperty("wanted", "")
    gallery.click(gallery.find("PaletteChip", gallery.page, name="Eis"))
    assert gallery.page.property("dyed") == "Eis"
    gallery.backend.studio.applyTemplate("Glut" if "Glut" in gallery.backend.studio.templates else "Lava")
    assert gallery.scene["name"] == "Lava Eis" and all(int(c[1:3], 16) <= int(c[5:7], 16) for c in gallery.layers[1]["colors"])
    count = len(gallery.config["scenes"])
    gallery.pill("Überrasch mich")
    assert len(gallery.config["scenes"]) == count + 1 and gallery.window.property("page") == "Studio"
    gallery.backend.studio.usePalette("")


def test_szene_umfaerben(studio):
    before = json.dumps(studio.layers)
    studio.pick("Umfärben", "Gold")
    assert json.dumps(studio.layers) != before
    studio.pill("Rückgängig")
    assert json.dumps(studio.layers) == before


def test_razer_zonen(studio):
    studio.backend.studio.set(json.dumps({"on": False}))
    studio.open("KeyLight", MOUSE, title="Beleuchtung")

    def light():
        return next(d for d in studio.backend.manager.snapshot if d["id"] == MOUSE)["settings"]["lighting"]

    before = light()["effect"]
    studio.pill("Unterlicht")
    studio.click(studio.find("EffectTile", studio.page, effect="wave"))
    studio.spin(lambda: light()["zones"].get("strip", {}).get("effect") == "wave")
    assert light()["effect"] == before
    studio.pill("Alle Zonen")
    studio.click(studio.find("EffectTile", studio.page, effect="cycle"))
    studio.spin(lambda: light()["effect"] == "cycle" and light()["zones"] == {})
