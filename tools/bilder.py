"""Macht die Bildschirmfotos für Handbuch und README mit den nachgebauten Geräten.

Aufruf: QT_SCALE_FACTOR=2 python tools/bilder.py [--nach Ordner] [Name ...]
Ohne Bildschirm davor: dbus-run-session -- xvfb-run -a -s "-screen 0 2700x4200x24"

Die Nummern in den Bildern stehen in MARKS. Sie gehören zur nummerierten Liste unter dem Bild im
Handbuch, tests/test_handbuch.py vergleicht die Anzahl. Steht ein Text nicht mehr auf der Seite,
bricht das Skript mit seinem Namen ab.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from fnmatch import fnmatchcase
from os import environ
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs/bilder"
sys.path.insert(0, str(ROOT))

from desktopmanager.qt import QtCore, QtGui, QtQml, QtQuick, QtWidgets

MOUSE, KEYBOARD, MASTER = "rapoo-vt0-pro-4k-b", "logitech-g915", "logitech-b034"
HEADSET, RAZER = "logitech-0ab5", "razer-basilisk-v3-pro"
APEX = "steelseries-apex-pro"
KLUDGE = "royalkludge-rk-m75"
SAIGGI, STEELSERIES = "saiggi-tm-025", "steelseries-aerox-3-wireless"
PAGES = {
    "uebersicht": ("Overview", ""), "leistung": ("MousePower", MOUSE), "tasten": ("MouseButtons", MOUSE), "seitenrad": ("MouseButtons", MOUSE),
    "sensor": ("MouseSensor", MOUSE), "vorlagen": ("MousePresets", MOUSE), "licht": ("KeyLight", KEYBOARD),
    "lichtstudio": ("Studio", ""), "studiobereich": ("Studio", ""), "studiotisch": ("Studio", ""), "studiomalen": ("Studio", ""), "studioebenen": ("Studio", ""),
    "studiovorlagen": ("Templates", ""), "studiofarbwelt": ("Templates", ""), "studiomusik": ("Studio", ""), "studiofeuerwerk": ("Studio", ""), "studiotext": ("Studio", ""), "studioschild": ("Studio", ""), "studiovorschau": ("Studio", ""), "studiohelligkeit": ("Studio", ""),
    "display": ("Screen", APEX), "displaytext": ("Screen", APEX),
    "gtasten": ("KeyMacros", KEYBOARD), "spielmodus": ("KeyGame", KEYBOARD), "profile": ("Profiles", KEYBOARD), "verbindung": ("KeyLink", KEYBOARD),
    "logitech": ("Controls", MASTER), "headset": ("Controls", HEADSET), "razer": ("Controls", RAZER),
    "asus": ("Controls", "asus-rog-keris-wireless-aimpoint"), "mmx": ("Controls", "audio-beyerdynamic-mmx-150-wireless"),
    "equalizer": ("Tone", "audio-beyerdynamic-mmx-150-wireless"),
    "saiggi": ("Controls", SAIGGI), "steelseries": ("Controls", STEELSERIES), "razerlicht": ("KeyLight", RAZER), "updates": ("Updates", ""), "einstellungen": ("Settings", ""), "info": ("About", ""), "spiele": ("Games", ""),
    "servicemenue": ("Service", ""), "firmwarestand": ("Service", ""), "sammlung": ("Service", ""), "lichtvorlagen": ("KeyLight", RAZER),
    "tastenpruefung": ("Controls", KLUDGE),  # die Tastatur steckt nur für dieses Bild
    "tastaturfirmware": ("Service", ""),
    "rettung": ("Updates", ""),
    "notebook": ("Controls", "notebook-keyboard"), "touchpad": ("Controls", "notebook-touchpad"),
    "trackpoint": ("Controls", "notebook-trackpoint"), "wacom": ("Controls", "notebook-tablet-056a-0374"),
    "eingaben": ("Pad", "pad-054c-0ce6-123456"), "lenkrad": ("Controls", "pad-046d-c24f"),
    "designn8": ("Overview", ""),  # zuletzt, denn danach bleibt das andere Design eingestellt
}


WASD, ARROWS = [23, 1, 19, 4], [76, 77, 78, 79]
PAINTED = {str(zone): color for zones, color in ((WASD, "#ff453a"), (ARROWS, "#ffd60a"), ((180, 181, 182, 183, 184), "#bf5af2")) for zone in zones}
# Was vor dem Bild auf der Seite passiert: Aufrufe ihrer Funktionen und gesetzte Eigenschaften
STEPS = {
    "seitenrad": ([("pick", 9)], {}),
    "equalizer": ([("send", "audio_eq_curve", [-4, -3, -2, 0, 0.5, 2, 4.5, 5, 2.5, 0]), ("fill", "Shooter")], {}),
    "profile": ([("studio.set", '{"on": false}'), ("send", "lighting", {"source": "keyboard"}), ("send", "g_keys", {"enabled": False}),
                 ("edit", {"name": "Arbeit", "keys": {"0": {"type": "media", "usage": 0xCD}, "1": {"type": "keys", "mods": 1, "usage": 0x06}}}),
                 ("send", "profile", {"do": "edit", "slot": 1, "changes": {"name": "Shooter"}}),
                 ("send", "profile", {"do": "clear", "slot": 2})], {}),
    "vorlagen": ([("fill", "Shooter"), ("send", "rate", 1000), ("fill", "Büro")], {}),
    "lichtstudio": ([("set", {"on": True, "current": 1})], {}),
    "studiotisch": ([("set", {"places": {RAZER: [55, 21], KEYBOARD: [20, 24], APEX: [28, 7]}, "turns": {RAZER: 15, APEX: 345}})], {"tool": "move"}),
    "studiobereich": ([("set", {"current": 2}), ("addLayer", "static"), ("choose", {KEYBOARD: WASD + ARROWS}, False)], {}),
    "studiomalen": ([("set", {"current": 3}), ("usePaint",), ("change", {"keys": {KEYBOARD: PAINTED}})], {}),
    "studioebenen": ([("set", {"current": 0})], {"tool": "area", "chosen": 1, "contentY": 285}),
    "studioschild": ([("studio.applyTemplate", "Sternenschild")], {"chosen": 2, "contentY": 285}),
    "studiofeuerwerk": ([("studio.applyTemplate", "Feuerwerk")], {}),
    "studiotext": ([("studio.applyTemplate", "Comic-Held")], {"chosen": 1, "contentY": 285}),
    "studiofarbwelt": ([("dye", "Neon")], {"group": "Maus und Unterlicht"}),
    "studiomusik": ([("studio.applyTemplate", "Festival")], {"chosen": 1, "contentY": 285}),
    "razerlicht": ([("studio.set", '{"on": false}'), ("send", "lighting", {"source": "app", "effect": "wave", "direction": 1, "color": "#5ac8fa", "logo": "#5ac8fa", "speed": 50, "idle_minutes": 5,
                    "zones": {"logo": {"effect": "static", "color": "#ff2d9b"}}})], {"zone": "logo"}),
    "spiele": ([("games.demo",)], {}),
    "lichtvorlagen": ([("studio.set", '{"on": false}')], {}),
    "firmwarestand": ([("updates.openService",)], {"contentY": 120}),
    "sammlung": ([("updates.openService",)], {"contentY": 1810}),
    "tastaturfirmware": ([("updates.openService",)], {"contentY": 1330}),
    "rettung": ([("rescue.demo", True)], {"contentY": 200}),
    "studiovorschau": ([("set", {"current": 0})], {"chosen": 1, "contentY": 560}),
    "studiohelligkeit": ([("set", {"on": True, "current": 1, "levels": {KEYBOARD: 70, RAZER: 40}, "vivid": {KEYBOARD: 20}, "skip": [APEX]})], {"contentY": 1100}),
    "tastenpruefung": ([("studio.set", '{"on": false}'), ("keycheck.start", KLUDGE), *(("keycheck.press", zone) for zone in (38, *range(55, 67), 73, 50, 27, 28, 29, 30))], {}),
    "designn8": ([("rescue.demo", False), ("backend.setApp", "theme", '"n8"')], {}),
    "display": ([("set", {"on": True}), ("choose", 1)], {}),
    "displaytext": ([("set", {"pages": [{"type": "clock"}, {"type": "text", "text": "Bin gleich zurück"}]}), ("choose", 1)], {}),
}
LOW = ("uebersicht", "updates", "firmwarestand", "sammlung", "tastaturfirmware", "rettung", "studiovorschau", "studiohelligkeit", "designn8")  # bleiben so hoch wie das Fenster beim Öffnen, alle anderen Seiten sind ganz zu sehen
HIGHEST = 2050
# Bildschirme echter Desktops, gemacht mit tools/gnome, tools/plasma und tools/windows
DESKTOPS = ("gnome", "gnomemenue", "gnomefenster", "plasma", "plasmaeinstellungen", "windows")
PLAIN = ("uebersicht", "licht", "tasten")  # für das README auch ohne Nummern
# Nummern im Bild: Text auf der Seite (mit * am Ende für einen Anfang), wo die Nummer steht und der wievielte Treffer von oben
MARKS: dict[str, list[tuple]] = {
    "tastenpruefung": [("* von *", "right"), ("Nichts leuchtet", "below"), ("Zurück", "below"), ("Bis hier speichern", "below")],
    "eingaben": [("Live",), ("Linker Stick", "left"), ("R3",), ("Vibration testen",), ("Alles über dieses Gerät",)],
    "lenkrad": [("Lenkwinkel",), ("Kraft insgesamt",), ("Pedale zusammenlegen",)],
    "notebook": [("Tastaturlicht",), ("In Pausen ausschalten",), ("Pause bis zur Wiederholung",), ("Sondertasten",)],
    "touchpad": [("Touchpad", "right", 2), ("Geschwindigkeit",), ("Beim Tippen sperren",), ("Inhalt folgt den Fingern",), ("Antippen klickt",), ("Rechtsklick durch",)],
    "trackpoint": [("Empfindlichkeit",), ("Geschwindigkeit",), ("Scrollen mit der mittleren Taste",), ("Antippen des Trackpoints klickt",)],
    "wacom": [("Der Stift bewegt den Zeiger",), ("Zeichnet auf",), ("Seitenverhältnis des Bildschirms halten",), ("Druck der Spitze",), ("Untere Taste",)],
    "uebersicht": [("Rapoo VT0 Pro 4K",), ("noch ca. *",), ("Stufe 2 von 5",), ("Einstellen", "below"), ("800 DPI · 1000 Hz",), ("Spiele", "below"), ("Einstellungen", "below")],
    "leistung": [("DPI-Stufen",), ("5 Stufen", 64), ("Stufe 2 von 5",), ("1920 Pixel weit*", "left"), ("Abtastrate",), ("In 8 ms*",)],
    "tasten": [("Alle Tasten",), ("Aktuell: *",), ("Seitenrad",), ("auf der Unterseite",)],
    "sensor": [("Abhebehöhe",), ("Sensorwinkel",), ("Motion Sync",), ("Linien begradigen",), ("Zittern glätten",), ("Glasmodus",), ("Entprellen",), ("Schlafen nach",), ("Licht bei schwachem Akku",)],
    "equalizer": [("Klang auf dem Rechner",), ("An", "below"), ("1 kHz", "left"), ("Schritte hören",), ("Shooter",), ("Speichern", "below")],
    "vorlagen": [("Aktuellen Stand speichern",), ("Shooter",), ("Übernehmen", "below")],
    "licht": [("Effekt",), ("Geräteprofil nutzen", "left"), ("Helligkeit",), ("Lichtstudio öffnen", "below"), ("Pinselfarbe",), ("Logo und Pause*",)],
    "gtasten": [("G-Tasten über DesktopManager",), ("Freigeben", "below"), ("Ebene M1",), ("Wiedergabe/Pause",), ("G1 belegen",)],
    "profile": [("Aktiv",), ("Ist aktiv", "below"), ("Name",), ("Auf Platz 2 kopieren", "below"), ("Tasten",), ("G1 belegen",), ("Licht im Profil",), ("Abtastrate im Profil",), ("Sicherungen auf diesem Rechner",)],
    "verbindung": [("Funk-Empfänger",), ("Abtastrate",), ("Profil im Gerät",), ("Zu anderem Gerät wechseln",)],
    "lichtstudio": [("Das Lichtstudio steuert deine Geräte",), ("Rückgängig", "below"), ("Datenregen",), ("Bereich wählen", "below"), ("Malen", "below"), ("Anordnen", "below")],
    "studioebenen": [("Ebenen",), ("Effekt dieser Ebene",), ("Farbe",), ("Tempo",), ("Deckkraft",), ("Mischmodus",)],
    "studiohelligkeit": [("1 LED",), ("Helligkeit",), ("Farbkraft",)],
    "studiovorlagen": [("Überrasch mich",), ("Vereins- und Landesfarben",), ("Farbwelt",), ("Eigenes Bild oder Logo",)],
    "razerlicht": [("Effekt",), ("Mausrad",), ("Helligkeit dieser Zone",), ("Farbe",), ("Lichtstudio öffnen", "below")],
    "studiotisch": [("Anordnen", "below"), ("Breite",), ("Raster",)],
    "display": [("DesktopManager zeigt das Bild auf dem Gerät",), ("Seiten",), ("Seite wechseln nach",), ("Farben umkehren",), ("Seite 2: *",)],
    "updates": [("[0-9]*.[0-9]*.[0-9]*",), ("Neue Versionen",), ("Zum Service-Menü", "below")],
    "servicemenue": [("Ich habe das gelesen*",), ("Zurück, nichts ändern", "below"), ("Service-Menü öffnen", "below")],
    "firmwarestand": [("Firmware",), ("Aktualisieren", "below"), ("Beim Hersteller", "left")],
    "sammlung": [("Meine Geräte", "below"), ("Laden", "below"), ("2.01.01", "left")],
    "lichtvorlagen": [("Zweifarbig", "below"), ("Jetziges Licht speichern", "left")],
    "tastaturfirmware": [("01ac-V5000*",), ("Royal Kludge RK-M75", "right", 1), ("Neu schreiben", "below")],
    "rettung": [("Gerät zurückholen",), ("Razer-Seite öffnen", "below"), ("Andere Datei", "below"), ("BasiliskV3Pro_*",), ("Empfänger von Razer*",), ("Retten", "below")],
    "spiele": [("* steuert das Licht",), ("Vorführung", "below"), ("Spiele dürfen das Licht steuern",), ("Welche Geräte machen mit?",), ("Sternenkurier",),
               ("Razer Chroma",), ("Für OpenRGB-Programme",)],
    "info": [("Eine Software von Tafkardarso",), ("* Geräte gefunden",), ("Neu suchen", "below")],
    "einstellungen": [("Updates", "below"), ("Design",), ("Symbole in der Leiste",), ("Ein Symbol je Gerät",), ("Höchstens anzeigen",), ("Akku im Tray",), ("Warnung bei schwachem Akku",), ("Beim Anmelden starten",), ("Runde Fenster",), ("Tastatur beim Beenden freigeben",), ("Gerätezugriff",), ("Headset mit Klinkenstecker",)],
}


def items(item: QtQuick.QQuickItem):
    yield item
    for child in item.childItems():
        yield from items(child)


def spot(window: QtQuick.QQuickWindow, name: str, text: str, side: str | int = "right", nth: int = 0) -> QtCore.QPointF:
    """Wo die Nummer zu einem Text auf der Seite steht. Eine Zahl als ``side`` ist der Abstand nach links."""
    found = []
    for item in items(window.contentItem()):
        shown = item.property("text")
        width = item.property("contentWidth")  # nur Texte haben das, Knöpfe enthalten einen
        if not item.isVisible() or not isinstance(shown, str) or not width or not fnmatchcase(shown, text):
            continue
        place = item.mapToScene(QtCore.QPointF(0, 0))
        if 0 <= place.x() < window.width() and 0 <= place.y() < window.height():
            found.append((place.y(), place.x(), min(width, item.width()), item.height()))
    if len(found) <= nth:
        raise SystemExit(f"Bild {name}: „{text}“ steht nicht auf der Seite. Bitte MARKS in tools/bilder.py anpassen.")
    y, x, width, height = sorted(found)[nth]
    if side == "below":
        return QtCore.QPointF(x + width / 2, y + height + 22)
    return QtCore.QPointF(x + width + 22 if side == "right" else x - (28 if side == "left" else side), y + height / 2)


def number(image: QtGui.QImage, spots: list[QtCore.QPointF]) -> None:
    painter = QtGui.QPainter(image)
    painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    font = QtGui.QFont("IBM Plex Sans")
    font.setPixelSize(15)
    font.setBold(True)
    painter.setFont(font)
    for index, place in enumerate(spots, 1):
        circle = QtCore.QRectF(place.x() - 12, place.y() - 12, 24, 24)
        painter.setPen(QtGui.QPen(QtGui.QColor("#1a1400"), 2))
        painter.setBrush(QtGui.QColor("#ffd60a"))
        painter.drawEllipse(circle)
        painter.drawText(circle, QtCore.Qt.AlignmentFlag.AlignCenter, str(index))
    painter.end()


def tray_sheet() -> None:
    """Die drei Arten, den Akku im Tray zu zeigen"""
    from desktopmanager.tray import STYLES, draw

    states = [("mouse", 73, False), ("mouse", 22, False), ("mouse", 8, False), ("mouse", 40, True), ("keyboard", 99, False), ("headset", 54, False)]
    sheet = QtGui.QImage(1200, 440, QtGui.QImage.Format.Format_ARGB32)
    sheet.fill(QtGui.QColor("#12162a"))
    painter = QtGui.QPainter(sheet)
    painter.setFont(QtGui.QFont("IBM Plex Sans", 18))
    for row, (style, label) in enumerate(STYLES.items()):
        painter.setPen(QtGui.QColor("#e8eefc"))
        painter.drawText(QtCore.QRect(40, 20 + row * 135, 220, 120), QtCore.Qt.AlignmentFlag.AlignVCenter, label)
        for column, (kind, percent, charging) in enumerate(states):
            painter.drawPixmap(270 + column * 150, 32 + row * 135, draw(96, style, kind, percent, charging, True))
    painter.end()
    sheet.save(str(OUT / "tray.webp"), "WEBP", 90)


def main() -> None:
    global OUT
    parser = argparse.ArgumentParser(description="Macht die Bildschirmfotos für Handbuch und README")
    parser.add_argument("--nach", type=Path, default=OUT, help="anderer Ordner, zum Beispiel zum Ausprobieren")
    parser.add_argument("name", nargs="*", help=", ".join([*PAGES, "tray"]))
    args = parser.parse_args()
    OUT = args.nach
    wanted = args.name or [*PAGES, "tray"]
    if unknown := [name for name in wanted if name not in PAGES and name != "tray"]:
        parser.error(f"Unbekanntes Bild: {', '.join(unknown)}")
    steps = [name for name in wanted if name in PAGES]
    for name in ("XDG_CONFIG_HOME", "XDG_STATE_HOME"):  # die eigenen Einstellungen bleiben unberührt
        environ[name] = tempfile.mkdtemp()

    from desktopmanager.app import main as start
    from desktopmanager.core import demo, sinowealth
    from desktopmanager.core.rescue import Package

    failed: list[BaseException] = []

    def run(*_: object) -> int:
        app = QtWidgets.QApplication.instance()
        window = next(w for w in QtGui.QGuiApplication.topLevelWindows() if isinstance(w, QtQuick.QQuickWindow))
        height = window.height()

        def wait(ms: int) -> None:
            loop = QtCore.QEventLoop()
            QtCore.QTimer.singleShot(ms, loop.quit)
            loop.exec()

        def manager():
            return QtQml.qmlContext(window).contextProperty("backend").manager

        def shoot(name: str) -> None:
            page, device = PAGES[name]
            window.setHeight(height)
            if window.property("page") == page:  # sonst bliebe die Seite vom vorigen Bild mit ihrer Rollhöhe stehen
                QtCore.QMetaObject.invokeMethod(window, "open", QtCore.Q_ARG("QVariant", "About"), QtCore.Q_ARG("QVariant", ""))
                wait(300)
            nodes, plugged = manager().scan_nodes(), demo.kludge_nodes(demo.KludgeSim()) if device == KLUDGE or name == "tastaturfirmware" else []
            if plugged:
                nodes.extend(plugged)
                manager().rescan()
                wait(3000)
            QtCore.QMetaObject.invokeMethod(window, "open", QtCore.Q_ARG("QVariant", page), QtCore.Q_ARG("QVariant", device))
            wait(1500)
            view = next(i for i in items(window.contentItem()) if i.isVisible() and i.property("title") and i.property("contentY") is not None)
            calls, values = STEPS.get(name, ((), {}))
            if name == "tastaturfirmware":  # eine erfundene Sicherung für die nachgebaute RK-M75, der Zugriff gilt als eingerichtet
                sinowealth.reachable = lambda: True
                rescue = QtQml.qmlContext(window).contextProperty("rescue")
                rescue.package = Package("01ac-V5000-20261227-154006-7d0cf861debe.bin", (sinowealth.program(demo.kludge_program(0x5000)),), True)
                rescue.changed.emit()
                wait(800)
            for call, *args in calls:
                if "." in call:  # Aufruf der Brücke statt der Seite
                    bridge, call = call.split(".")
                    getattr(QtQml.qmlContext(window).contextProperty(bridge), call)(*args)
                elif call == "fill":  # Eingabefeld der Seite ausfüllen und speichern
                    next(i for i in items(view) if i.property("placeholderText")).setProperty("text", args[0])
                    QtCore.QMetaObject.invokeMethod(view, "store")
                    wait(400)
                elif call == "send":  # Einstellung des Geräts ändern
                    QtCore.QMetaObject.invokeMethod(window, "send", *(QtCore.Q_ARG("QVariant", a) for a in args))
                    wait(1200)
                else:
                    QtCore.QMetaObject.invokeMethod(view, call, *(QtCore.Q_ARG("QVariant", a) for a in args))
            if calls:
                wait(5000 if calls[0][0] == "fill" else 1200)  # bis die Meldung „gespeichert“ wieder weg ist
            for _ in range(0 if name in LOW else 2):  # zweimal, denn mit der Höhe ordnet sich manche Seite neu
                missing = view.property("contentHeight") - view.height()
                if missing > 0:
                    window.setHeight(min(HIGHEST, window.height() + int(missing)))
                    wait(500)
            for key, value in values.items():
                view.setProperty(key, value)
            wait(500)
            image = window.grabWindow()
            if name in PLAIN:
                image.save(str(OUT / f"start-{name}.webp"), "WEBP", 88)
            number(image, [spot(window, name, *mark) for mark in MARKS.get(name, [])])
            image.save(str(OUT / f"{name}.webp"), "WEBP", 88)
            if plugged:
                del nodes[-len(plugged):]
                manager().rescan()

        def work() -> None:
            try:
                if "tray" in wanted:
                    tray_sheet()
                for name in steps:
                    shoot(name)
            except BaseException as error:  # noqa: BLE001 - sonst schluckt Qt den Fehler und das Fenster bleibt offen
                failed.append(error)
            app.quit()

        QtCore.QTimer.singleShot(3500, work)
        return original()

    original = QtWidgets.QApplication.exec
    QtWidgets.QApplication.exec = run
    sys.argv = [sys.argv[0], "--demo"]
    OUT.mkdir(parents=True, exist_ok=True)
    start()
    if failed:
        raise failed[0]


if __name__ == "__main__":
    main()
