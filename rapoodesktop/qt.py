"""Nimmt PyQt6 oder PySide6, je nachdem, was die Distribution installiert hat."""

import os

_wanted = os.environ.get("RAPOODESKTOP_QT", "")

try:
    if _wanted == "pyside6":
        raise ImportError
    from PyQt6 import QtCore, QtGui, QtNetwork, QtQml, QtQuick, QtQuickControls2, QtWidgets  # noqa: F401
    from PyQt6.QtCore import pyqtProperty as Property  # noqa: F401
    from PyQt6.QtCore import pyqtSignal as Signal  # noqa: F401
    from PyQt6.QtCore import pyqtSlot as Slot  # noqa: F401

    BINDING = "PyQt6"
except ImportError:
    from PySide6 import QtCore, QtGui, QtNetwork, QtQml, QtQuick, QtQuickControls2, QtWidgets  # noqa: F401
    from PySide6.QtCore import Property, Signal, Slot  # noqa: F401

    BINDING = "PySide6"
