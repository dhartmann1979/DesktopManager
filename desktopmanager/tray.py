"""Tray: je Gerät ein Icon mit Akkustand, dazu Menü und Warnung bei schwachem Akku."""

from __future__ import annotations

import shutil
import subprocess
import time

from . import APP_ID, APP_NAME
from .qt import QtCore, QtDBus, QtGui, QtWidgets
from .theme import battery_color

Qt = QtCore.Qt
LINKS = {"cable": "USB-Kabel", "radio": "Funk", "bluetooth": "Bluetooth", "builtin": "Eingebaut"}
STYLES = {"number": "Zahl", "fill": "Füllstand", "ring": "Ring"}


def available() -> bool:
    """Ob es eine Leiste für das Icon gibt. Qt bis 6.8 merkt sich seine erste Antwort für immer, bei der Anmeldung also oft
    ein Nein. Deshalb fragt die App selbst nach, bevor sie Qt nach dem Tray fragt."""
    bus = QtDBus.QDBusConnection.sessionBus() if QtDBus else None
    connected = bool(bus and bus.isConnected())
    if connected:
        reply = bus.interface().isServiceRegistered("org.kde.StatusNotifierWatcher")
        if reply.isValid() and reply.value():
            return True
    return (not connected or QtGui.QGuiApplication.platformName() == "xcb") and QtWidgets.QSystemTrayIcon.isSystemTrayAvailable()


def duration(hours: float | None) -> str:
    if not hours:
        return ""
    return f"noch ca. {round(hours / 24)} Tage" if hours >= 48 else f"noch ca. {max(1, round(hours))} Std."


def cable_text(battery: dict) -> str:
    """Zum Beispiel „ohne Kabel seit 13:03“. Leer, wenn das Gerät sein Kabel nicht meldet."""
    if battery.get("cable") is None:
        return ""
    text = "ohne Kabel" if not battery["cable"] else "voll, am Ladekabel" if battery["full"] else "am Kabel, lädt"
    since = battery.get("cable_since")
    if since is None:
        return text
    return f"{text} seit {time.strftime('%H:%M' if time.time() - since < 86400 else '%d.%m. %H:%M', time.localtime(since))}"


def battery_text(state: dict) -> str:
    battery = state["battery"]
    if not state["access"] and not battery:
        return "Zugriff fehlt"
    if not battery and state["link"] == "cable":
        return "am Kabel" if state["online"] else "getrennt"
    if not battery:
        return "Akkustand unbekannt" if state["online"] else "schläft oder ist aus"
    parts = [battery.get("level") or f"{battery['percent']} %"]
    if battery["charging"]:
        parts.append(cable_text(battery) or ("voll, am Ladekabel" if battery["full"] else "lädt"))
    elif not state["online"]:
        parts.append("schläft")
    elif rest := duration(state["hours_left"]):
        parts.append(rest)
    if not battery["charging"] and (cable := cable_text(battery)):
        parts.append(cable)
    return " · ".join(parts)


PADS = ("gamepad", "arcade", "joystick", "throttle", "wheel", "pedals", "yoke", "handbrake", "spacemouse")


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
    elif kind in PADS:
        side = min(box.width(), box.height() * 1.5)
        left, top, wide, high = box.center().x() - side / 2, box.center().y() - side * 0.31, side, side * 0.62
        path.moveTo(left + wide * 0.26, top)
        path.lineTo(left + wide * 0.74, top)
        path.cubicTo(left + wide * 0.95, top, left + wide, top + high * 0.55, left + wide, top + high * 0.82)
        path.cubicTo(left + wide, top + high * 1.1, left + wide * 0.82, top + high * 1.02, left + wide * 0.72, top + high * 0.7)
        path.lineTo(left + wide * 0.28, top + high * 0.7)
        path.cubicTo(left + wide * 0.18, top + high * 1.02, left, top + high * 1.1, left, top + high * 0.82)
        path.cubicTo(left, top + high * 0.55, left + wide * 0.05, top, left + wide * 0.26, top)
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


def draw(size: int, style: str, kind: str, percent: int | None, charging: bool, online: bool, stepped: bool = False) -> QtGui.QPixmap:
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
        if stepped and percent is not None:  # das Gerät nennt nur Stufen: vier Balken statt einer Zahl
            painter.setPen(Qt.PenStyle.NoPen)
            for step in range(4):
                painter.setBrush(color if percent > step * 25 else QtGui.QColor(255, 255, 255, 70))
                painter.drawRoundedRect(QtCore.QRectF(1.4 + step * 5, 11.6, 4.2, 9), 1.2, 1.2)
            painter.end()
            return pixmap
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
    return _outlined(pixmap, size / 22)


def _outlined(drawing: QtGui.QPixmap, width: float) -> QtGui.QPixmap:
    """Legt einen dunklen Rand unter die Zeichnung. Auf dunklen Leisten fällt er nicht auf, auf hellen macht er sie lesbar."""
    shadow = QtGui.QPixmap(drawing)
    painter = QtGui.QPainter(shadow)
    painter.setCompositionMode(QtGui.QPainter.CompositionMode.CompositionMode_SourceIn)
    painter.fillRect(shadow.rect(), QtGui.QColor("#1B2230"))
    painter.end()
    result = QtGui.QPixmap(drawing.size())
    result.fill(Qt.GlobalColor.transparent)
    painter = QtGui.QPainter(result)
    painter.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform)
    painter.setOpacity(0.4)
    for x, y in ((-1, 0), (1, 0), (0, -1), (0, 1), (-0.7, -0.7), (0.7, -0.7), (-0.7, 0.7), (0.7, 0.7)):
        painter.drawPixmap(QtCore.QPointF(x * width * 0.7, y * width * 0.7), shadow)
    painter.setOpacity(1)
    painter.drawPixmap(0, 0, drawing)
    painter.end()
    return result


def candidates(devices: list[dict], settings: dict) -> list[dict]:
    """Geräte, die ein Symbol haben können, in der gewählten Reihenfolge. Neue stehen am Ende.

    Was am Kabel hängt und keinen Akku hat, steht nur im Menü."""
    able = [d for d in devices if d["battery"] or not d["access"] or d["configurable"] and d["link"] != "cable" and not d["id"].startswith("notebook-")]
    order = {name: place for place, name in enumerate(settings["order"])}
    return sorted(able, key=lambda d: order.get(d["id"], len(order)))


def chosen(devices: list[dict], settings: dict) -> list[dict]:
    """Geräte, deren Symbol gerade zu sehen sein soll, im Tray genauso wie in der Leiste von GNOME und Plasma"""
    wanted = [d for d in candidates(devices, settings) if d["id"] not in settings["hidden"]]
    if not settings["per_device"]:
        return [min(wanted, key=lambda d: d["battery"]["percent"] if d["battery"] else 101)] if wanted else []
    return wanted[: settings["limit"] or None]


def move(order: list[str], visible: list[str], name: str, place: int) -> list[str]:
    """Neue Reihenfolge, nachdem ``name`` an ``place`` gerückt ist. Gerade nicht angeschlossene Geräte behalten ihren Platz."""
    moved = [n for n in visible if n != name]
    moved.insert(place, name)
    queue = iter(moved)
    return [next(queue) if n in visible else n for n in [*order, *(n for n in visible if n not in order)]]


def icon(style: str, state: dict) -> QtGui.QIcon:
    battery = state["battery"] or {}
    result = QtGui.QIcon()
    for size in (22, 44, 66):
        result.addPixmap(draw(size, style, "keyboard" if state["kind"] == "keypad" else state["kind"],
                              battery.get("percent"), battery.get("charging", False), state["online"], "level" in battery))
    return result


def announce(title: str, text: str) -> None:
    """Meldung des Desktops, ohne dass die App ein Icon im Tray braucht"""
    if tool := shutil.which("gdbus"):
        name = "org.freedesktop.Notifications"
        subprocess.Popen([tool, "call", "--session", "--dest", name, "--object-path", "/org/freedesktop/Notifications", "--method", f"{name}.Notify",
                          APP_NAME, "0", APP_ID, title, text, "[]", f"{{'desktop-entry': <'{APP_ID}'>}}", "10000"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class Tray(QtCore.QObject):
    def __init__(self, backend, app_icon: QtGui.QIcon, patience: int = 0):
        """``patience``: So viele Millisekunden bekommt der Einbau im Desktop, um sich zu melden, bevor eigene Icons erscheinen."""
        super().__init__()
        self.backend = backend
        self.app_icon = app_icon
        self.icons: dict[str, QtWidgets.QSystemTrayIcon] = {}
        self.menus: dict[str, QtWidgets.QMenu] = {}
        self.entries: dict[str, tuple[list, list]] = {}
        self.signatures: dict[str, tuple] = {}
        self.warned: set[str] = set()
        self.waiting = patience > 0
        backend.devicesChanged.connect(self.refresh)
        backend.appChanged.connect(self.refresh)
        self.refresh()
        if self.waiting:
            QtCore.QTimer.singleShot(patience, self._waited)

    def _waited(self) -> None:
        self.waiting = False
        self.refresh()

    def refresh(self) -> None:
        devices = [d for d in self.backend.devices if d["battery"] or d["configurable"] or not d["access"]]
        settings = self.backend.app["tray"]
        own = chosen(devices, settings)
        shown = {d["id"]: d for d in reversed(own)} if settings["per_device"] else {"app": own[0]} if own else {}
        shown = shown or {"app": None}
        if self.backend.panels or self.waiting:  # Erweiterung oder Widget zeigt sie schon
            shown = {}
        # Leisten stellen ein neues Icon links neben die alten. Für die gewählte Reihenfolge entstehen sie daher von rechts nach
        # links, und ab der ersten Abweichung noch einmal.
        same = next((n for n, (a, b) in enumerate(zip(self.icons, shown)) if a != b), min(len(self.icons), len(shown)))
        for key in list(self.icons)[same:]:
            self.icons[key].hide()
            for gone in (self.icons.pop(key), self.menus.pop(key)):
                gone.deleteLater()
            del self.entries[key], self.signatures[key]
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
        self._fill(key, devices)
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

    def _fill(self, key: str, devices: list[dict]) -> None:
        """Ein offenes Menü darf sich unter dem Zeiger nicht umbauen: Bleiben die Zeilen gleich, ändern sich nur ihre Texte."""
        menu, rows = self.menus[key], self._rows(devices)
        shape, entries = self.entries.get(key, ([], []))
        if [row[:2] for row in rows] != shape:
            for submenu in menu.findChildren(QtWidgets.QMenu):
                submenu.deleteLater()
            menu.clear()
            entries = self._build(menu, rows)
            self.entries[key] = ([row[:2] for row in rows], entries)
        for entry, (_, _, text, checked, _) in zip(entries, rows):
            if entry.text() != text:
                entry.setText(text)
            if checked:
                entry.setChecked(True)

    def _rows(self, devices: list[dict]) -> list[tuple]:
        """Zeilen des Menüs als (Art, Kennung, Text, gewählt, Aktion)"""
        rows, backend = [], self.backend
        for device in [d for d in devices if not d["id"].startswith("notebook-")]:  # die haben keinen Akku, das Menü bleibt kurz
            name, settings = device["id"], device["settings"]
            rows.append(("line", name, f"{device['name']}:  {battery_text(device)}  ({LINKS[device['link']]})", False,
                         lambda i=name: backend.openRequested.emit(i)))
            if device["configurable"] and "stages" in settings:
                rows.append(("menu", name, "    DPI-Stufe", False, None))
                for index, dpi in enumerate(settings["stages"][: settings["stage_count"]]):
                    rows.append(("stage", index, f"{index + 1}:  {dpi} DPI", index == settings["stage"],
                                 lambda i=name, n=index: backend.submit(i, "stage", n)))
            if device["caps"].get("switch") or "off" in device["caps"].get("effects", ()):
                off = settings["dark"] if device["caps"].get("switch") else settings["lighting"]["source"] == "app" and settings["lighting"]["effect"] == "off"
                rows.append(("light", name, "    Beleuchtung einschalten" if off else "    Beleuchtung ausschalten", False,
                             lambda i=name: backend.toggleLight(i)))
            rows.append(("separator", name, "", False, None))
        if not devices:
            rows += [("none", "", "Kein Gerät gefunden", False, None), ("separator", "", "", False, None)]
        rows.append(("line", "", f"{APP_NAME} öffnen", False, lambda: backend.openRequested.emit("")))
        rows.append(("line", "quit", "Beenden", False, lambda: backend.quitRequested.emit()))
        return rows

    @staticmethod
    def _build(menu: QtWidgets.QMenu, rows: list[tuple]) -> list[QtGui.QAction]:
        entries = []
        for kind, _, text, _, action in rows:
            if kind == "separator":
                entry = menu.addSeparator()
            elif kind == "menu":
                submenu = menu.addMenu(text)
                group = QtGui.QActionGroup(submenu)  # genau eine Stufe ist gewählt, auch nach einem Klick auf die aktuelle
                entry = submenu.menuAction()
            elif kind == "stage":
                entry = submenu.addAction(text)
                entry.setCheckable(True)
                group.addAction(entry)
            else:
                entry = menu.addAction(text)
                entry.setEnabled(kind != "none")
            if action:
                entry.triggered.connect(lambda _=False, run=action: run())
            entries.append(entry)
        return entries

    def notify(self, text: str, failed: bool) -> None:
        """Meldung, solange das Fenster zu ist"""
        self._tell("", APP_NAME, text, failed)

    def _tell(self, key: str, title: str, text: str, urgent: bool) -> None:
        tray = self.icons.get(key) or next(iter(self.icons.values()), None)
        if tray:
            level = QtWidgets.QSystemTrayIcon.MessageIcon
            tray.showMessage(title, text, level.Warning if urgent else level.Information, 10000)
        else:  # ohne eigenes Icon geht die Meldung direkt an den Desktop
            announce(title, text)

    def _warn(self, device: dict) -> None:
        battery, settings = device["battery"], self.backend.app["warn"]
        if not battery or not settings["enabled"]:
            return
        if battery["charging"] or battery["percent"] > settings["percent"] + 5:
            self.warned.discard(device["id"])
        elif battery["percent"] <= settings["percent"] and device["online"] and device["id"] not in self.warned:
            self.warned.add(device["id"])
            left = f"Akku {battery['level'].lower()}" if "level" in battery else f"noch {battery['percent']} %"
            self._tell(device["id"], f"{device['name']}: {left}", "Der Akku ist fast leer. Bitte bald laden.", True)
