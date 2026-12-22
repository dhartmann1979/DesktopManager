"""Tray: je Gerät ein Icon mit Akkustand, dazu Menü und Warnung bei schwachem Akku."""

from __future__ import annotations

from . import APP_NAME
from .qt import QtCore, QtGui, QtWidgets
from .theme import battery_color

Qt = QtCore.Qt
LINKS = {"cable": "USB-Kabel", "radio": "Funk", "bluetooth": "Bluetooth"}
STYLES = {"number": "Zahl", "fill": "Füllstand", "ring": "Ring"}


def duration(hours: float | None) -> str:
    if not hours:
        return ""
    return f"noch ca. {round(hours / 24)} Tage" if hours >= 48 else f"noch ca. {max(1, round(hours))} Std."


def battery_text(state: dict) -> str:
    battery = state["battery"]
    if not state["access"] and not battery:
        return "Zugriff fehlt"
    if not battery and state["link"] == "cable":
        return "am Kabel" if state["online"] else "getrennt"
    if not battery:
        return "Akkustand unbekannt" if state["online"] else "schläft oder ist aus"
    parts = [f"{battery['percent']} %"]
    if battery["charging"]:
        parts.append("lädt")
    elif not state["online"]:
        parts.append("schläft")
    elif rest := duration(state["hours_left"]):
        parts.append(rest)
    return " · ".join(parts)


def _glyph(kind: str, box: QtCore.QRectF) -> QtGui.QPainterPath:
    path = QtGui.QPainterPath()
    if kind == "mouse":
        width = box.height() * 0.66
        shape = QtCore.QRectF(box.center().x() - width / 2, box.top(), width, box.height())
        path.addRoundedRect(shape, width / 2, width / 2)
    elif kind == "headset":
        side = min(box.width(), box.height())
        shape = QtCore.QRectF(box.center().x() - side / 2, box.center().y() - side / 2, side, side)
        path.addRoundedRect(QtCore.QRectF(shape.x(), shape.y() + side * 0.5, side * 0.27, side * 0.5), side * 0.1, side * 0.1)
        path.addRoundedRect(QtCore.QRectF(shape.right() - side * 0.27, shape.y() + side * 0.5, side * 0.27, side * 0.5),
                            side * 0.1, side * 0.1)
        path.moveTo(shape.x() + side * 0.08, shape.y() + side * 0.5)
        path.arcTo(QtCore.QRectF(shape.x() + side * 0.08, shape.y(), side * 0.84, side), 180, -180)
    elif kind != "keyboard":
        side = min(box.width(), box.height())
        path.addRoundedRect(QtCore.QRectF(box.center().x() - side / 2, box.center().y() - side / 2, side, side),
                            side * 0.28, side * 0.28)
    else:
        height = box.width() * 0.6
        shape = QtCore.QRectF(box.left(), box.center().y() - height / 2, box.width(), height)
        path.addRoundedRect(shape, height * 0.22, height * 0.22)
    return path


def _details(painter: QtGui.QPainter, kind: str, shape: QtCore.QRectF, color: QtGui.QColor, width: float) -> None:
    painter.setPen(QtGui.QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    x, y, w, h = shape.x(), shape.y(), shape.width(), shape.height()

    def line(x1: float, y1: float, x2: float, y2: float) -> None:
        painter.drawLine(QtCore.QPointF(x + w * x1, y + h * y1), QtCore.QPointF(x + w * x2, y + h * y2))

    if kind == "mouse":
        line(0.5, 0.2, 0.5, 0.4)
    elif kind == "keyboard":
        for column in (0.2, 0.4, 0.6, 0.8):
            line(column, 0.36, column + 0.001, 0.36)
        line(0.3, 0.68, 0.7, 0.68)


def draw(size: int, style: str, kind: str, percent: int | None, charging: bool, online: bool) -> QtGui.QPixmap:
    """Zeichnet ein Tray-Icon. Es muss bei 16 bis 22 Pixeln noch lesbar sein, daher wenige große Formen."""
    pixmap = QtGui.QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QtGui.QPainter(pixmap)
    painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    painter.scale(size / 22, size / 22)
    white = QtGui.QColor("#F5F7FB")
    color = QtGui.QColor(battery_color(percent, charging)) if percent is not None else QtGui.QColor("#8E8E93")
    if not online:
        painter.setOpacity(0.55)
    if style == "number":
        glyph = _glyph(kind, QtCore.QRectF(6.5, 0.8, 9, 8.6) if kind == "mouse" else QtCore.QRectF(1.5 if charging else 4, 0, 14, 9.4))
        painter.setPen(QtGui.QPen(white, 1.3))
        painter.drawPath(glyph)
        _details(painter, kind, glyph.boundingRect(), white, 1.2)
        if charging:
            bolt = QtGui.QPolygonF([QtCore.QPointF(*p) for p in ((20.6, 0), (17.6, 5.2), (19.4, 5.2), (18.4, 9.4),
                                                                 (21.8, 3.8), (20, 3.8))])
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawPolygon(bolt)
        text = "–" if percent is None else str(percent)
        font = QtGui.QFont("IBM Plex Sans")
        font.setPixelSize(100)
        font.setWeight(QtGui.QFont.Weight.Bold)
        letters = QtGui.QPainterPath()
        letters.addText(0, 0, font, text)
        box = letters.boundingRect()
        factor = min(11.4 / box.height(), 21.6 / box.width()) if percent is not None else 0.14
        painter.translate(11 - box.center().x() * factor, 16.2 - box.center().y() * factor)
        painter.scale(factor, factor)
        painter.fillPath(letters, color)
    elif style == "fill":
        glyph = _glyph(kind, QtCore.QRectF(1.2, 1.2, 19.6, 19.6))
        shape = glyph.boundingRect()
        level = shape.height() * (percent or 0) / 100
        painter.save()
        painter.setClipPath(glyph)
        painter.fillRect(shape, QtGui.QColor(255, 255, 255, 40))
        painter.fillRect(QtCore.QRectF(shape.left(), shape.bottom() - level, shape.width(), level), color)
        painter.restore()
        painter.setPen(QtGui.QPen(white, 1.5))
        painter.drawPath(glyph)
        _details(painter, kind, shape, white, 1.5)
    else:
        ring = QtCore.QRectF(1.6, 1.6, 18.8, 18.8)
        painter.setPen(QtGui.QPen(QtGui.QColor(255, 255, 255, 60), 2.6))
        painter.drawEllipse(ring)
        painter.setPen(QtGui.QPen(color, 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawArc(ring, 90 * 16, -round(360 * 16 * (percent or 0) / 100))
        glyph = _glyph(kind, QtCore.QRectF(6, 5.6, 10, 10.8))
        painter.setPen(QtGui.QPen(white, 1.3))
        painter.drawPath(glyph)
        _details(painter, kind, glyph.boundingRect(), white, 1.1)
    painter.end()
    return pixmap


def icon(style: str, state: dict) -> QtGui.QIcon:
    battery = state["battery"] or {}
    result = QtGui.QIcon()
    for size in (22, 44, 66):
        result.addPixmap(draw(size, style, "keyboard" if state["kind"] == "keypad" else state["kind"],
                              battery.get("percent"), battery.get("charging", False), state["online"]))
    return result


class Tray(QtCore.QObject):
    def __init__(self, backend, app_icon: QtGui.QIcon):
        super().__init__()
        self.backend = backend
        self.app_icon = app_icon
        self.icons: dict[str, QtWidgets.QSystemTrayIcon] = {}
        self.menus: dict[str, QtWidgets.QMenu] = {}
        self.signatures: dict[str, tuple] = {}
        self.warned: set[str] = set()
        backend.devicesChanged.connect(self.refresh)
        backend.appChanged.connect(self.refresh)
        self.refresh()

    def refresh(self) -> None:
        devices = [d for d in self.backend.devices if d["battery"] or d["configurable"] or not d["access"]]
        settings = self.backend.app["tray"]
        # Was am Kabel hängt und keinen Akku hat, steht nur im Menü
        own = [d for d in devices if d["battery"] or not d["access"] or d["link"] != "cable"]
        if settings["per_device"]:
            shown = {d["id"]: d for d in own}
        else:
            lowest = min(own, key=lambda d: d["battery"]["percent"] if d["battery"] else 101, default=None)
            shown = {"app": lowest} if lowest else {}
        shown = shown or {"app": None}
        for key in [k for k in self.icons if k not in shown]:
            self.icons.pop(key).hide()
            self.menus.pop(key).deleteLater()
            self.signatures.pop(key)
        for key, device in shown.items():
            self._show(key, device, devices, settings["style"])
        for device in devices:
            self._warn(device)

    def _show(self, key: str, device: dict | None, devices: list[dict], style: str) -> None:
        signature = (style, *self._summary(device), *(s for d in devices for s in self._summary(d)))
        if self.signatures.get(key) == signature:
            return
        self.signatures[key] = signature
        if key not in self.icons:
            self.menus[key] = QtWidgets.QMenu()
            self.icons[key] = QtWidgets.QSystemTrayIcon(self)
            self.icons[key].setContextMenu(self.menus[key])
            self.icons[key].activated.connect(self._activated)
        tray = self.icons[key]
        tray.setIcon(icon(style, device) if device else self.app_icon)
        tray.setToolTip("\n".join(f"{d['name']}: {battery_text(d)}" for d in devices) or f"{APP_NAME}: kein Gerät gefunden")
        self._fill(self.menus[key], devices)
        tray.show()

    @staticmethod
    def _summary(device: dict | None) -> tuple:
        if device is None:
            return ()
        settings = device["settings"]
        light = settings.get("lighting", {})
        return (device["id"], device["kind"], battery_text(device), device["online"], device["link"], device["configurable"],
                str(settings.get("stages")), settings.get("stage"), settings.get("stage_count"),
                light.get("source"), light.get("effect"))

    def _activated(self, reason) -> None:
        if reason != QtWidgets.QSystemTrayIcon.ActivationReason.Context:
            self.backend.openRequested.emit("")

    def _fill(self, menu: QtWidgets.QMenu, devices: list[dict]) -> None:
        menu.clear()
        for device in devices:
            line = menu.addAction(f"{device['name']}:  {battery_text(device)}  ({LINKS[device['link']]})")
            line.triggered.connect(lambda _=False, i=device["id"]: self.backend.openRequested.emit(i))
            settings = device["settings"]
            if device["configurable"] and "stages" in settings:
                submenu = menu.addMenu("    DPI-Stufe")
                for index, dpi in enumerate(settings["stages"][: settings["stage_count"]]):
                    entry = submenu.addAction(f"{index + 1}:  {dpi} DPI")
                    entry.setCheckable(True)
                    entry.setChecked(index == settings["stage"])
                    entry.triggered.connect(
                        lambda _=False, i=device["id"], n=index: self.backend.submit(i, "stage", n))
            if "off" in device["caps"].get("effects", ()):
                off = settings["lighting"]["source"] == "app" and settings["lighting"]["effect"] == "off"
                entry = menu.addAction("    Beleuchtung einschalten" if off else "    Beleuchtung ausschalten")
                entry.triggered.connect(lambda _=False, i=device["id"]: self.backend.toggleLight(i))
            menu.addSeparator()
        if not devices:
            menu.addAction("Kein Gerät gefunden").setEnabled(False)
            menu.addSeparator()
        menu.addAction(f"{APP_NAME} öffnen").triggered.connect(lambda: self.backend.openRequested.emit(""))
        menu.addAction("Beenden").triggered.connect(lambda: self.backend.quitRequested.emit())

    def _warn(self, device: dict) -> None:
        battery, settings = device["battery"], self.backend.app["warn"]
        if not battery or not settings["enabled"]:
            return
        if battery["charging"] or battery["percent"] > settings["percent"] + 5:
            self.warned.discard(device["id"])
        elif battery["percent"] <= settings["percent"] and device["online"] and device["id"] not in self.warned:
            self.warned.add(device["id"])
            tray = self.icons.get(device["id"]) or next(iter(self.icons.values()))
            tray.showMessage(f"{device['name']}: noch {battery['percent']} %", "Der Akku ist fast leer. Bitte bald laden.",
                             QtWidgets.QSystemTrayIcon.MessageIcon.Warning, 10000)
