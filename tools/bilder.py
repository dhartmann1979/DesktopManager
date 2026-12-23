"""Macht die Bildschirmfotos für Handbuch und README mit den nachgebauten Geräten.

Aufruf: QT_SCALE_FACTOR=2 python tools/bilder.py [Name ...]
BILDER_ZIEL=/pfad legt sie woanders ab. Ohne Bildschirm davor: dbus-run-session -- xvfb-run -a -s "-screen 0 2700x1800x24"
"""

from __future__ import annotations

import sys
import tempfile
from os import environ
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(environ.get("BILDER_ZIEL", ROOT / "docs/bilder"))
sys.path.insert(0, str(ROOT))
for name in ("XDG_CONFIG_HOME", "XDG_STATE_HOME"):  # die eigenen Einstellungen bleiben unberührt
    environ[name] = tempfile.mkdtemp()

from desktopmanager.qt import QtCore, QtGui, QtQml, QtQuick, QtWidgets

MOUSE, KEYBOARD, MASTER = "rapoo-vt0-pro-4k-b", "logitech-g915", "logitech-b034"
HEADSET, RAZER = "logitech-0ab5", "razer-basilisk-v3-pro"
APEX = "steelseries-apex-pro"
SAIGGI, STEELSERIES = "saiggi-tm-025", "steelseries-aerox-3-wireless"
PAGES = {
    "uebersicht": ("Overview", ""), "leistung": ("MousePower", MOUSE), "tasten": ("MouseButtons", MOUSE),
    "sensor": ("MouseSensor", MOUSE), "vorlagen": ("MousePresets", MOUSE), "licht": ("KeyLight", KEYBOARD),
    "lichtstudio": ("Studio", ""), "studiobereich": ("Studio", ""), "studiomalen": ("Studio", ""), "studioebenen": ("Studio", ""),
    "studiovorlagen": ("Templates", ""), "studiofeuerwerk": ("Studio", ""), "studiotext": ("Studio", ""),
    "display": ("Screen", APEX), "displaytext": ("Screen", APEX),
    "gtasten": ("KeyMacros", KEYBOARD), "spielmodus": ("KeyGame", KEYBOARD), "verbindung": ("KeyLink", KEYBOARD),
    "logitech": ("Controls", MASTER), "headset": ("Controls", HEADSET), "razer": ("Controls", RAZER),
    "asus": ("Controls", "asus-rog-keris-wireless-aimpoint"), "mmx": ("Controls", "audio-beyerdynamic-mmx-150-wireless"),
    "saiggi": ("Controls", SAIGGI), "steelseries": ("Controls", STEELSERIES), "razerlicht": ("KeyLight", RAZER), "updates": ("Updates", ""), "einstellungen": ("Settings", ""), "info": ("About", ""),
}


SCROLL = ("saiggi",)  # Bilder vom unteren Ende der Seite
WASD, ARROWS = [23, 1, 19, 4], [76, 77, 78, 79]
PAINTED = {str(zone): color for zones, color in ((WASD, "#ff453a"), (ARROWS, "#ffd60a"), ((180, 181, 182, 183, 184), "#bf5af2")) for zone in zones}
# Was vor dem Bild auf der Seite passiert: Aufrufe ihrer Funktionen und gesetzte Eigenschaften
STEPS = {
    "lichtstudio": ([("set", {"on": True, "current": 1})], {}),
    "studiobereich": ([("set", {"current": 2}), ("addLayer", "static"), ("choose", {KEYBOARD: WASD + ARROWS}, False)], {}),
    "studiomalen": ([("set", {"current": 3}), ("usePaint",), ("change", {"keys": {KEYBOARD: PAINTED}})], {}),
    "studioebenen": ([("set", {"current": 0})], {"tool": "area", "contentY": 520}),
    "studiofeuerwerk": ([("studio.applyTemplate", "Feuerwerk")], {"contentY": 0}),
    "studiotext": ([("studio.applyTemplate", "Comic-Held")], {"chosen": 1, "contentY": 350}),
    "display": ([("set", {"on": True}), ("choose", 1)], {}),
    "displaytext": ([("set", {"pages": [{"type": "clock"}, {"type": "text", "text": "Bin gleich zurück"}]}), ("choose", 1)], {}),
}


def items(item: QtQuick.QQuickItem):
    yield item
    for child in item.childItems():
        yield from items(child)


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
    from desktopmanager.app import main as start

    wanted = sys.argv[1:] or [*PAGES, "tray"]
    steps = [name for name in wanted if name in PAGES]

    def run(*_: object) -> int:
        app = QtWidgets.QApplication.instance()
        window = next(w for w in QtGui.QGuiApplication.topLevelWindows() if isinstance(w, QtQuick.QQuickWindow))
        if "tray" in wanted:
            tray_sheet()

        def show() -> None:
            if not steps:
                app.quit()
                return
            page, device = PAGES[steps[0]]
            QtCore.QMetaObject.invokeMethod(window, "open", QtCore.Q_ARG("QVariant", page), QtCore.Q_ARG("QVariant", device))
            QtCore.QTimer.singleShot(1500, snap)

        def snap() -> None:
            calls, values = STEPS.get(steps[0], ((), {}))
            if calls:
                page = next(i for i in items(window.contentItem()) if i.property("title") in ("Lichtstudio", "Display") and i.property("contentY") is not None)
                for name, *args in calls:
                    if name.startswith("studio."):  # Aufruf der Brücke statt der Seite
                        getattr(QtQml.qmlContext(window).contextProperty("studio"), name[7:])(*args)
                        continue
                    QtCore.QMetaObject.invokeMethod(page, name, *(QtCore.Q_ARG("QVariant", a) for a in args))
                for name, value in values.items():
                    page.setProperty(name, value)
                loop = QtCore.QEventLoop()
                QtCore.QTimer.singleShot(1200, loop.quit)
                loop.exec()
            if steps[0] in SCROLL:
                page = next(i for i in items(window.contentItem()) if i.property("title") == "Funktionen")
                page.setProperty("contentY", max(0, page.property("contentHeight") - page.height()))
                app.processEvents()
            window.grabWindow().save(str(OUT / f"{steps.pop(0)}.webp"), "WEBP", 88)
            show()

        QtCore.QTimer.singleShot(3500, show)
        return original()

    original = QtWidgets.QApplication.exec
    QtWidgets.QApplication.exec = run
    sys.argv = [sys.argv[0], "--demo"]
    OUT.mkdir(parents=True, exist_ok=True)
    start()


if __name__ == "__main__":
    main()
