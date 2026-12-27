"""Startpunkt: Kommandozeile, Einzelinstanz, Fenster und Tray."""

from __future__ import annotations

import argparse
import json
import logging
import os
import signal
import socket as sockets
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

from . import APP_ID, APP_NAME, __version__
from .core.config import WINDOWS, Config, History, lock_file
from .core.manager import Manager

TRAY_PATIENCE = 20_000  # so lange darf die Leiste nach der Anmeldung auf sich warten lassen (Millisekunden)
RESTART = 77  # Rückgabewert, nach dem die App neu startet
PACKAGE = Path(__file__).resolve().parent


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog=APP_ID, description="Mäuse, Tastaturen und Headsets einstellen, Akkustände im Tray.")
    parser.add_argument("command", nargs="?", choices=["status", "pruefen", "einbauen", "ausbauen"],
                        help="status: Akkustände ausgeben; pruefen: Rapoo-Maus testen (Lesen und kurzes Schreiben); "
                             "einbauen: Erweiterung für GNOME, Widget für KDE Plasma oder Design für Windows einrichten; ausbauen: wieder entfernen")
    parser.add_argument("--json", action="store_true", help="status als JSON ausgeben")
    parser.add_argument("--tray", action="store_true", help="nur im Tray starten")
    parser.add_argument("--demo", action="store_true", help="mit nachgebauten Geräten starten")
    parser.add_argument("--verbose", action="store_true", help="Protokoll ausgeben")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    return parser.parse_args()


def _manager(demo: bool) -> Manager:
    if not demo:
        return Manager(Config(), History())
    from .core import demo_gamepads, demo_notebook, notebook
    from .core.demo import DemoAudio, demo_nodes, fill_demo

    folder = Path(tempfile.mkdtemp(prefix=f"{APP_ID}-demo-"))
    config, history = Config(folder / "config.json"), History(folder)
    fill_demo(config, history)
    nodes = demo_nodes()
    manager = Manager(config, history, scan=lambda: nodes, system=False)
    manager.audio = DemoAudio(config, manager._announce, manager.report)
    if WINDOWS:  # eingebaute Geräte stellt dort Windows selbst ein
        return manager
    manager.notebook = notebook.Notebook(config, manager._announce, manager.report, lambda: bool(manager.watched),
                                         root=demo_notebook.fill(folder / "notebook"), surface=demo_notebook.DemoGnome())
    manager.gamepads = demo_gamepads.DemoGamepads(config, manager._announce, manager.report, lambda: bool(manager.watched),
                                                  root=demo_gamepads.fill(folder / "gamepads"), bluez=lambda: {"data": [{}]})
    return manager


def _status(manager: Manager, as_json: bool) -> int:
    """Liest nur. Gespeicherte Licht- und G-Tasten-Einstellungen werden dafür nicht an die Tastatur geschickt."""
    from .tray import LINKS, battery_text

    manager.config.data["devices"] = {}
    manager.config.data["equalizer"]["headsets"] = {}  # den Filter betreibt die laufende App
    manager.config.data["notebook"] = {"idle": 0, "saved": {}}
    manager.config.data["pads"] = {}
    manager.studio.config["on"] = manager.games.config["on"] = False
    manager.config.save = lambda: None
    manager.start()
    start = changed = time.monotonic()
    seen = None
    while time.monotonic() < start + 8:
        time.sleep(0.25)
        devices = manager.devices()
        # Ohne den Zeitpunkt der Messung, der ändert sich bei jedem Lesen
        now = [(d["id"], d["access"], d["online"], {**(d["battery"] or {}), "at": None}) for d in devices]
        if now != seen:
            seen, changed = now, time.monotonic()
        # Manche Geräte melden nie einen Akku. Dann genügt es, dass sich zwei Sekunden lang nichts mehr tut
        searching = any(w.searching and w.is_alive() for w in list(manager.workers.values()))
        complete = all(d["battery"] or not d["access"] for d in devices)
        if devices and not searching and time.monotonic() > max(start + 3, changed + (0 if complete else 2)):
            break
    manager.stop()
    if as_json:
        print(json.dumps(devices, ensure_ascii=False, indent=1))
    for device in [] if as_json else devices:
        print(f"{device['name']:<28} {LINKS[device['link']]:<10} {battery_text(device)}")
    if not devices and not as_json:
        print("Kein unterstütztes Gerät gefunden.")
    return 0 if devices else 1


def _embed(on: bool) -> int:
    from . import desk

    try:
        print(desk.embed(on))
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"Das hat nicht geklappt: {error}", file=sys.stderr)
        return 1
    return 0


def _again() -> None:
    """Startet die App neu und behält die Aufrufoptionen."""
    if WINDOWS:  # execv gäbe es dort zwar, es startet aber daneben ein zweites Programm
        from .core.winsys import command

        subprocess.Popen(command(*sys.argv[1:]), close_fds=True)
        sys.exit(0)
    os.execv(sys.executable, [sys.executable, "-m", APP_ID, *sys.argv[1:]])


def _first(lock, hand_over: Callable[[], bool]) -> bool:
    """Ob diese App die einzige ist. Wartet, solange eine andere startet, sich beendet oder eine neue Version einspielt."""
    end = time.monotonic() + 30
    waited = False
    while not hand_over():
        try:
            lock_file(lock)
        except OSError:
            if time.monotonic() > end:  # die andere hängt
                return True
            waited = True
            time.sleep(0.2)
            continue
        if waited:
            _again()  # inzwischen können andere Dateien installiert sein
        return True
    return False


def main() -> int:
    options = _arguments()
    logging.basicConfig(level=logging.DEBUG if options.verbose else logging.WARNING, format="%(name)s: %(message)s")
    if options.command == "status":
        return _status(_manager(options.demo), options.json)

    if options.command in ("einbauen", "ausbauen"):
        return _embed(options.command == "einbauen")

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
        from .qt import QtCore, QtGui, QtNetwork, QtWidgets
    except ImportError:
        print("Es fehlt PyQt6 oder PySide6 mit Qt Quick. Die Paketnamen stehen in der README.", file=sys.stderr)
        return 1
    from . import desk
    from .backend import Backend
    from .bus import Service
    from .core import update
    from .depot import Depot
    from .displays import Displays
    from .games import GamesBridge
    from .keycheck import KeyCheck
    from .padlive import PadLive
    from .rescue import Rescue
    from .studio import StudioBridge
    from .tray import Tray, available
    from .updates import Updates
    from .window import Window

    applications = QtCore.QStandardPaths.StandardLocation.ApplicationsLocation
    if not QtCore.QStandardPaths.locate(applications, f"{APP_ID}.desktop"):
        # Aus dem Quellordner gestartet: Ohne Starter kann Qt die App nicht beim Portal anmelden und warnt davor.
        QtCore.QLoggingCategory.setFilterRules("qt.qpa.services.warning=false")
    QtGui.QGuiApplication.setDesktopFileName(APP_ID)
    if WINDOWS:
        from .core.winsys import identify

        identify()
    app = QtWidgets.QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)

    server_name = f"{APP_ID}-{os.environ.get('USERNAME', '') if WINDOWS else os.getuid()}" + ("-demo" if options.demo else "")

    def hand_over() -> bool:
        socket = QtNetwork.QLocalSocket()
        socket.connectToServer(server_name)
        if not socket.waitForConnected(300):
            return False
        socket.write(b"" if options.tray else b"show")
        socket.waitForBytesWritten(300)
        socket.disconnectFromServer()
        return True

    runtime = QtCore.QStandardPaths.writableLocation(QtCore.QStandardPaths.StandardLocation.RuntimeLocation)
    lock = open(Path(runtime or tempfile.gettempdir()) / f"{server_name}.lock", "w")  # noqa: SIM115 – gilt bis zum Ende
    if not _first(lock, hand_over):
        return 0
    # Erst jetzt steht fest, dass keine zweite App läuft, der man die Dateien wegtauschen würde
    if not options.demo and (update.activate() or update.revert()):
        _again()
    QtNetwork.QLocalServer.removeServer(server_name)
    server = QtNetwork.QLocalServer()
    server.setSocketOptions(QtNetwork.QLocalServer.SocketOption.UserAccessOption)
    server.listen(server_name)

    for weight in (400, 700):  # für Menü und Tray, den Rest lädt das Fenster
        QtGui.QFontDatabase.addApplicationFont(str(PACKAGE / f"assets/fonts/IBMPlexSans-{weight}.ttf"))
    app.setFont(QtGui.QFont("IBM Plex Sans", 10))
    icon = QtGui.QIcon()
    for size in (16, 22, 24, 32, 48, 64, 128, 256):
        drawing = "desktopmanager-klein.svg" if size <= 24 else "desktopmanager.svg"
        icon.addPixmap(QtGui.QIcon(str(PACKAGE / "assets" / drawing)).pixmap(size, size))
    app.setWindowIcon(icon)

    backend = Backend(_manager(options.demo), demo=options.demo)
    if options.demo:
        from .core.demo import DemoFwupd, DemoSource

        updates = Updates(backend, fwupd=DemoFwupd(), app=DemoSource)
    else:
        updates = Updates(backend)
        updates.start()
    displays = Displays(backend)
    rescue = Rescue(updates)
    depot = Depot(updates, rescue)
    window = Window(backend=backend, updates=updates, rescue=rescue, depot=depot, keycheck=KeyCheck(backend), padlive=PadLive(backend), studio=StudioBridge(backend, displays), displays=displays, games=GamesBridge(backend))
    if not options.tray and not window.load():
        return 1
    tray: Tray | None = None

    def has_tray() -> bool:
        """Bei der Anmeldung kommt die Leiste oft erst nach der App, bei GNOME mit der Erweiterung sogar immer."""
        nonlocal tray
        ready = available()
        if ready and tray is None:
            # Die Leiste des Desktops meldet sich gleich nach dem Start. Ohne die kurze Pause blitzten die eigenen Icons auf
            tray = Tray(backend, icon, 3000 if backend.embedded() and not WINDOWS else 0)
        return ready or bool(backend.panels)  # Erweiterung und Widget öffnen die App auch ohne Tray

    def inform(text: str, failed: bool) -> None:
        if tray and not window.isVisible():
            tray.notify(text, failed)

    def leave() -> None:
        if updates.flashing:
            QtCore.QTimer.singleShot(0, show)
            updates.toast.emit("Das Firmware-Update läuft noch. Beende die App danach.", True)
        else:
            app.quit()

    def show(device_id: str = "") -> None:
        window.show(device_id)

    def incoming() -> None:
        # Ohne Rückruf an der Verbindung: Den räumt Python weg, bevor die Nachricht da ist, und PyQt stürzt damit ab
        connection = server.nextPendingConnection()
        if not connection.bytesAvailable():
            connection.waitForReadyRead(300)
        wanted = bytes(connection.readAll()).startswith(b"show")
        connection.deleteLater()
        if wanted:
            show()

    server.newConnection.connect(incoming)
    backend.openRequested.connect(show)
    backend.quitRequested.connect(leave)
    updates.toast.connect(inform)
    service = Service(backend)
    service.start()
    if not options.demo:
        desk.refresh()
    updates.restartRequested.connect(lambda: app.exit(RESTART))
    # Ohne Tray gäbe es nach dem Schließen keinen Weg zurück ins Fenster, dann endet die App damit.
    app.setQuitOnLastWindowClosed(False)
    # Unter KDE halten auch kurze Aufträge des Desktops die App am Leben. Ohne diese Zeile endet sie mit dem ersten davon.
    app.setQuitLockEnabled(False)
    window.visibleChanged.connect(lambda: None if window.isVisible() or has_tray() else leave())
    has_tray()
    waiter = QtCore.QTimer()
    waiter.timeout.connect(lambda: waiter.stop() if has_tray() else None)

    def give_up() -> None:
        if not has_tray():
            waiter.start(10_000)
            if options.tray:
                show()

    if not tray:
        waiter.start(1000)
        QtCore.QTimer.singleShot(TRAY_PATIENCE, give_up)
    if not options.tray:
        show()

    signal.signal(signal.SIGINT, lambda *_: app.quit())
    signal.signal(signal.SIGTERM, lambda *_: app.quit())
    # Python bearbeitet Signale erst, wenn wieder Python-Code läuft. Diese Klingel weckt es nur dann, wenn eins kommt.
    alarm, bell = sockets.socketpair()
    alarm.setblocking(False)
    bell.setblocking(False)
    signal.set_wakeup_fd(bell.fileno())
    notifier = QtCore.QSocketNotifier(alarm.fileno(), QtCore.QSocketNotifier.Type.Read)
    notifier.activated.connect(lambda *_: alarm.recv(64))

    if sys.stdout and sys.stdout.isatty():
        print(f"{APP_NAME} läuft{' im Tray' if options.tray and tray else ''}. Beenden mit Strg+C.")
    backend.manager.start()
    if not options.demo:
        QtCore.QTimer.singleShot(update.PROVEN_SECONDS * 1000, update.proven)
    code = app.exec()
    service.stop()
    depot.stop()
    rescue.finish()
    if not options.demo:
        update.proven()  # ordentlich beendet
    server.close()  # wer jetzt neu startet, soll warten statt sich an eine App zu wenden, die gerade endet
    backend.manager.changed = lambda devices: None
    backend.manager.message = lambda *_: None
    for item in tray.icons.values() if tray else ():
        item.hide()
    backend.manager.stop()
    window.unload()
    signal.set_wakeup_fd(-1)
    if code == RESTART:
        _again()
    return code
