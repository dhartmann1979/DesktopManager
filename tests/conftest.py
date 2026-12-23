import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def pytest_collection_modifyitems(items):
    """test_fix_ui.py baut sein eigenes Fenster. Neben dem gemeinsamen Fenster unten stünden darin die Zeitgeber still, deshalb zuerst."""
    items.sort(key=lambda item: item.path.name != "test_fix_ui.py")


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
    from desktopmanager.displays import Displays
    from desktopmanager.qt import QtCore, QtQml, QtWidgets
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
    backend.updates = Updates(backend, fwupd=DemoFwupd(), app=DemoSource)
    for name, value in (("backend", backend), ("updates", backend.updates), ("studio", backend.studio), ("displays", backend.displays)):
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
    QtCore.qInstallMessageHandler(None)
