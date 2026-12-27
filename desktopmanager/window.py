"""Das Fenster. Es entsteht erst beim Öffnen und gibt seinen Speicher wieder frei, wenn es eine Weile zu ist."""

from __future__ import annotations

import ctypes
import sys
from pathlib import Path

from .qt import QtCore, QtGui, Signal

PACKAGE = Path(__file__).resolve().parent
KEEP = 30_000  # Millisekunden nach dem Schließen; wer gleich wieder öffnet, findet alles vor


class Window(QtCore.QObject):
    visibleChanged = Signal()

    def __init__(self, **context):
        super().__init__()
        self.context = context  # was die Oberfläche unter diesen Namen kennt
        self.engine = self.window = None
        self._last: dict = {}  # Größe und Seite beim letzten Mal
        self._timer = QtCore.QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.unload)

    def load(self) -> bool:
        if self.window is not None:
            return True
        from .qt import QtQml

        fonts = PACKAGE / "assets/fonts"
        for font in () if self._last else ("IBMPlexSans-600", "JetBrainsMono-400", "JetBrainsMono-600", "Exo2-700-italic", "Exo2-800-italic"):
            QtGui.QFontDatabase.addApplicationFont(str(fonts / f"{font}.ttf"))
        self.engine = QtQml.QQmlApplicationEngine()
        for name, value in self.context.items():
            self.engine.rootContext().setContextProperty(name, value)
        self.engine.load(QtCore.QUrl.fromLocalFile(str(PACKAGE / "qml/Main.qml")))
        if not self.engine.rootObjects():
            self.engine = None
            return False
        self.window = self.engine.rootObjects()[0]
        self.engine.rootObjects()[0].gripChanged.connect(self._grip)
        self._grip()
        if sys.platform == "win32":
            self.window.colorChanged.connect(self._title_bar)
        for name, value in self._last.items():
            self.window.setProperty(name, value)
        self.window.visibleChanged.connect(self._visible_changed)
        return True

    def _grip(self) -> None:
        """Unter Wayland gehen Klicks auf den Schatten an das Fenster dahinter. X11 würde den Schatten damit abschneiden."""
        if self.window is None or not QtGui.QGuiApplication.platformName().startswith("wayland"):
            return
        left, top, width, height = (int(v) for v in self.window.property("grip").getRect())
        self.window.setMask(QtGui.QRegion(left, top, width, height) if left > 0 else QtGui.QRegion())

    def _title_bar(self, *_) -> None:
        if sys.platform == "win32" and self.window.isVisible():
            from .core.winsys import title_bar

            title_bar(int(self.window.winId()), self.window.property("color").getRgb()[:3])

    def isVisible(self) -> bool:
        return self.window is not None and self.window.isVisible()

    def show(self, device_id: str = "") -> None:
        if not self.load():
            return
        if device_id:
            self.window.setProperty("wantedDevice", device_id)
        self.window.show()
        self._title_bar()
        self.window.raise_()
        self.window.requestActivate()

    def _visible_changed(self) -> None:
        if self.window.isVisible():
            self._timer.stop()
        else:
            self._timer.start(KEEP)
        self.visibleChanged.emit()

    def unload(self) -> None:
        self._timer.stop()
        if self.window is None:
            return
        value = self.window.property
        self._last = {"width": value("width"), "height": value("height"), "wantedPage": f"{value('page')}|{value('deviceId')}"}
        self.window.visibleChanged.disconnect(self._visible_changed)
        self.window = None
        self.engine.deleteLater()
        QtCore.QCoreApplication.sendPostedEvents(self.engine, QtCore.QEvent.Type.DeferredDelete.value)
        self.engine = None
        try:
            ctypes.CDLL(None).malloc_trim(0)  # sonst behält die glibc den freien Speicher
        except (AttributeError, TypeError):  # musl, Windows
            pass
