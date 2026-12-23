"""Startpunkt: Kommandozeile, Einzelinstanz, Fenster und Tray."""

from __future__ import annotations

import argparse
import json
import logging
import os
import signal
import sys
import tempfile
import time
from pathlib import Path

from . import APP_ID, APP_NAME, __version__
from .core.config import Config, History
from .core.manager import Manager

RESTART = 77  # Rückgabewert, nach dem die App neu startet
PACKAGE = Path(__file__).resolve().parent


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog=APP_ID, description="Mäuse, Tastaturen und Headsets einstellen, Akkustände im Tray.")
    parser.add_argument("command", nargs="?", choices=["status", "pruefen"],
                        help="status: Akkustände ausgeben; pruefen: Rapoo-Maus testen (Lesen und kurzes Schreiben)")
    parser.add_argument("--json", action="store_true", help="status als JSON ausgeben")
    parser.add_argument("--tray", action="store_true", help="nur im Tray starten")
    parser.add_argument("--demo", action="store_true", help="mit nachgebauten Geräten starten")
    parser.add_argument("--verbose", action="store_true", help="Protokoll ausgeben")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    return parser.parse_args()


def _manager(demo: bool) -> Manager:
    if not demo:
        return Manager(Config(), History())
    from .core.demo import DemoAudio, demo_nodes, fill_demo

    folder = Path(tempfile.mkdtemp(prefix=f"{APP_ID}-demo-"))
    config, history = Config(folder / "config.json"), History(folder)
    fill_demo(config, history)
    nodes = demo_nodes()
    manager = Manager(config, history, scan=lambda: nodes, system=False)
    manager.audio = DemoAudio(config, manager._announce, manager.report)
    return manager


def _status(manager: Manager, as_json: bool) -> int:
    """Liest nur. Gespeicherte Licht- und G-Tasten-Einstellungen werden dafür nicht an die Tastatur geschickt."""
    from .tray import LINKS, battery_text

    manager.config.data["devices"] = {}
    manager.studio.config["on"] = False
    manager.config.save = lambda: None
    manager.start()
    end = time.monotonic() + 8
    while time.monotonic() < end:
        time.sleep(0.25)
        devices = manager.devices()
        if devices and all(d["battery"] or not d["access"] for d in devices) and time.monotonic() > end - 5:
            break
    manager.stop()
    if as_json:
        print(json.dumps(devices, ensure_ascii=False, indent=1))
    for device in [] if as_json else devices:
        print(f"{device['name']:<28} {LINKS[device['link']]:<10} {battery_text(device)}")
    if not devices and not as_json:
        print("Kein unterstütztes Gerät gefunden.")
    return 0 if devices else 1


def _again() -> None:
    """Startet die App neu und behält die Aufrufoptionen."""
    os.execv(sys.executable, [sys.executable, "-m", APP_ID, *sys.argv[1:]])


def main() -> int:
    options = _arguments()
    logging.basicConfig(level=logging.DEBUG if options.verbose else logging.WARNING, format="%(name)s: %(message)s")
    if options.command == "status":
        return _status(_manager(options.demo), options.json)

    if options.command == "pruefen":
        from .core.demo import RapooSim, rapoo_node
        from .core.hid import enumerate_nodes
        from .core.selftest import check_mice

        print("Der Test ändert kurz Schlafzeit, Abhebehöhe, Abtastrate, DPI und die DPI-Taste und stellt alles zurück.\n"
              "Beweg die Maus dabei.")
        passed = check_mice([rapoo_node(RapooSim())] if options.demo else enumerate_nodes())
        print("Bestanden." if passed else "Nicht bestanden.")
        return 0 if passed else 1

    try:
        from .qt import QtCore, QtGui, QtNetwork, QtQml, QtWidgets
    except ImportError:
        print("Es fehlt PyQt6 oder PySide6 mit Qt Quick. Die Paketnamen stehen in der README.", file=sys.stderr)
        return 1
    from .backend import Backend
    from .core import update
    from .displays import Displays
    from .studio import StudioBridge
    from .tray import Tray
    from .updates import Updates

    applications = QtCore.QStandardPaths.StandardLocation.ApplicationsLocation
    if not QtCore.QStandardPaths.locate(applications, f"{APP_ID}.desktop"):
        # Aus dem Quellordner gestartet: Ohne Starter kann Qt die App nicht beim Portal anmelden und warnt davor.
        QtCore.QLoggingCategory.setFilterRules("qt.qpa.services.warning=false")
    QtGui.QGuiApplication.setDesktopFileName(APP_ID)
    app = QtWidgets.QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)

    server_name = f"{APP_ID}-{os.getuid()}" + ("-demo" if options.demo else "")
    socket = QtNetwork.QLocalSocket()
    socket.connectToServer(server_name)
    if socket.waitForConnected(300):
        socket.write(b"" if options.tray else b"show")
        socket.waitForBytesWritten(300)
        socket.disconnectFromServer()
        return 0
    # Erst jetzt steht fest, dass keine zweite App läuft, der man die Dateien wegtauschen würde
    if not options.demo and update.activate():
        _again()
    QtNetwork.QLocalServer.removeServer(server_name)
    server = QtNetwork.QLocalServer()
    server.setSocketOptions(QtNetwork.QLocalServer.SocketOption.UserAccessOption)
    server.listen(server_name)

    for font in sorted((PACKAGE / "assets/fonts").glob("*.ttf")):
        QtGui.QFontDatabase.addApplicationFont(str(font))
    app.setFont(QtGui.QFont("IBM Plex Sans", 10))
    icon = QtGui.QIcon()
    for size in (16, 22, 24, 32, 48, 64, 128, 256):
        drawing = "desktopmanager-klein.svg" if size <= 24 else "desktopmanager.svg"
        icon.addPixmap(QtGui.QIcon(str(PACKAGE / "assets" / drawing)).pixmap(size, size))
    app.setWindowIcon(icon)

    backend = Backend(_manager(options.demo), demo=options.demo)
    engine = QtQml.QQmlApplicationEngine()
    if options.demo:
        from .core.demo import DemoFwupd, DemoSource

        updates = Updates(backend, fwupd=DemoFwupd(), app=DemoSource)
    else:
        updates = Updates(backend)
        updates.start()
    engine.rootContext().setContextProperty("backend", backend)
    engine.rootContext().setContextProperty("updates", updates)
    displays = Displays(backend)
    studio = StudioBridge(backend, displays)
    engine.rootContext().setContextProperty("studio", studio)
    engine.rootContext().setContextProperty("displays", displays)
    engine.load(QtCore.QUrl.fromLocalFile(str(PACKAGE / "qml/Main.qml")))
    if not engine.rootObjects():
        return 1
    window = engine.rootObjects()[0]
    tray = Tray(backend, icon)

    def has_tray() -> bool:
        return QtWidgets.QSystemTrayIcon.isSystemTrayAvailable()

    def show(device_id: str = "") -> None:
        if device_id:
            window.setProperty("wantedDevice", device_id)
        window.show()
        window.raise_()
        window.requestActivate()

    def incoming() -> None:
        connection = server.nextPendingConnection()

        def read() -> None:
            if bytes(connection.readAll()).startswith(b"show"):
                show()

        connection.readyRead.connect(read)
        connection.disconnected.connect(connection.deleteLater)
        read()

    server.newConnection.connect(incoming)
    backend.openRequested.connect(show)
    backend.quitRequested.connect(app.quit)
    updates.restartRequested.connect(lambda: app.exit(RESTART))
    # Ohne Tray gäbe es nach dem Schließen keinen Weg zurück ins Fenster, dann endet die App damit.
    app.setQuitOnLastWindowClosed(False)
    window.visibleChanged.connect(lambda: None if window.isVisible() or has_tray() else app.quit())
    if not options.tray or not has_tray():
        show()

    signal.signal(signal.SIGINT, lambda *_: app.quit())
    signal.signal(signal.SIGTERM, lambda *_: app.quit())
    ticker = QtCore.QTimer()  # gibt Python Gelegenheit, Signale zu bearbeiten
    ticker.timeout.connect(lambda: None)
    ticker.start(500)

    if sys.stdout.isatty():
        print(f"{APP_NAME} läuft{' im Tray' if options.tray and has_tray() else ''}. Beenden mit Strg+C.")
    backend.manager.start()
    code = app.exec()
    backend.manager.changed = lambda devices: None
    backend.manager.message = lambda *_: None
    for item in tray.icons.values():
        item.hide()
    backend.manager.stop()
    del engine
    if code == RESTART:
        server.close()
        _again()
    return code
