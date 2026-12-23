"""Nimmt PyQt6 oder PySide6, je nachdem, was die Distribution installiert hat."""

import os
from importlib import import_module
from importlib.util import find_spec

_wanted = os.environ.get("DESKTOPMANAGER_QT", "")

try:
    if _wanted == "pyside6":
        raise ImportError
    if not (find_spec("PyQt6.QtQml") and find_spec("PyQt6.QtQuick")):
        raise ImportError
    from PyQt6 import QtCore, QtGui, QtNetwork, QtWidgets
    from PyQt6.QtCore import pyqtProperty as Property
    from PyQt6.QtCore import pyqtSignal as Signal
    from PyQt6.QtCore import pyqtSlot as Slot

    BINDING = "PyQt6"
except ImportError:
    if not (find_spec("PySide6.QtQml") and find_spec("PySide6.QtQuick")):
        raise
    from PySide6 import QtCore, QtGui, QtNetwork, QtWidgets  # noqa: F401
    from PySide6.QtCore import Property, Signal, Slot  # noqa: F401

    BINDING = "PySide6"

try:  # manche Distributionen liefern es getrennt aus
    if BINDING == "PyQt6":
        from PyQt6 import QtDBus
    else:
        from PySide6 import QtDBus
except ImportError:
    QtDBus = None

def __getattr__(name: str):
    """Qt Quick kostet Zeit und Speicher und wird erst geladen, wenn das Fenster aufgeht."""
    if name not in ("QtQml", "QtQuick"):
        raise AttributeError(name)
    for module in ("QtQml", "QtQuick"):  # beide, sonst sind Fenster aus QML in Python nur ein QWindow
        globals()[module] = import_module(f"{BINDING}.{module}")
    return globals()[name]
