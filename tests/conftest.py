import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture(autouse=True)
def eigenes_zuhause(tmp_path, monkeypatch):
    """Kein Test darf echte Einstellungen anfassen."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    return tmp_path


@pytest.fixture(scope="session")
def oberflaeche():
    """Die ganze App mit nachgebauten Geräten, einmal je Prozess: In einem zweiten Fenster laufen die Zeitgeber von QML nicht."""
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QT_QUICK_BACKEND"] = "software"
    pytest.importorskip("desktopmanager.qt")
    from desktopmanager import app
    from desktopmanager.backend import Backend
    from desktopmanager.core.demo import DemoFwupd, DemoSource
    from desktopmanager.depot import Depot
    from desktopmanager.displays import Displays
    from desktopmanager.games import GamesBridge
    from desktopmanager.keycheck import KeyCheck
    from desktopmanager.padlive import PadLive
    from desktopmanager.qt import QtCore, QtQml, QtWidgets
    from desktopmanager.rescue import Rescue
    from desktopmanager.studio import StudioBridge
    from desktopmanager.updates import Updates

    application = QtWidgets.QApplication.instance() or QtWidgets.QApplication(["test"])
    messages: list[str] = []
    QtCore.qInstallMessageHandler(lambda kind, context, text: messages.append(text))
    manager = app._manager(True)
    nodes = manager.scan_nodes()  # dieselbe Liste, die die Suche liest
    backend = Backend(manager, demo=True)
    engine = QtQml.QQmlApplicationEngine()
    backend.displays = Displays(backend)
    backend.studio = StudioBridge(backend, backend.displays)
    backend.games = GamesBridge(backend)
    backend.updates = Updates(backend, fwupd=DemoFwupd(), app=DemoSource)
    backend.rescue = Rescue(backend.updates)
    backend.depot = Depot(backend.updates, backend.rescue)
    backend.keycheck = KeyCheck(backend)
    backend.padlive = PadLive(backend)
    for name, value in (("backend", backend), ("updates", backend.updates), ("studio", backend.studio), ("displays", backend.displays),
                        ("games", backend.games), ("rescue", backend.rescue), ("depot", backend.depot), ("keycheck", backend.keycheck), ("padlive", backend.padlive)):
        engine.rootContext().setContextProperty(name, value)
    engine.load(QtCore.QUrl.fromLocalFile(str(app.PACKAGE / "qml/Main.qml")))
    assert engine.rootObjects(), messages
    window = engine.rootObjects()[0]
    window.show()
    manager.start()
    yield SimpleNamespace(application=application, backend=backend, engine=engine, window=window, nodes=nodes, messages=messages)
    manager.changed = lambda devices: None
    manager.message = lambda *_: None
    manager.stop()
    # Erst die Oberfläche, dann die Brücken: Andersherum fragt QML beim Aufräumen halb zerstörte Objekte, und PyQt bricht ab
    window.close()
    engine.clearComponentCache()
    engine.deleteLater()
    application.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
    application.processEvents()
    QtCore.qInstallMessageHandler(None)
