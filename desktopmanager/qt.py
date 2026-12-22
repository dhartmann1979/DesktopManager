"""Nimmt PyQt6 oder PySide6, je nachdem, was die Distribution installiert hat."""

import os

_wanted = os.environ.get("DESKTOPMANAGER_QT", "")

try:
    if _wanted == "pyside6":
        raise ImportError
    from PyQt6 import QtCore, QtGui, QtNetwork, QtQml, QtQuick, QtWidgets
    from PyQt6.QtCore import pyqtProperty as Property
    from PyQt6.QtCore import pyqtSignal as Signal
    from PyQt6.QtCore import pyqtSlot as Slot

    BINDING = "PyQt6"
except ImportError:
    from PySide6 import QtCore, QtGui, QtNetwork, QtQml, QtQuick, QtWidgets  # noqa: F401
    from PySide6.QtCore import Property, Signal, Slot  # noqa: F401

    BINDING = "PySide6"

try:  # manche Distributionen liefern es getrennt aus
    if BINDING == "PyQt6":
        from PyQt6 import QtDBus
    else:
        from PySide6 import QtDBus
except ImportError:
    QtDBus = None
