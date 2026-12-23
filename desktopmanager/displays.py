"""Displays von Geräten: Was zu sehen ist, wird hier gemalt und läuft als Bild an das Gerät und in die Vorschau."""

from __future__ import annotations

import base64
import copy
import json
import time

from .qt import Property, QtCore, QtGui, QtWidgets, Signal, Slot

PAGES = {"clock": "Uhr", "battery": "Akkustände", "system": "Auslastung", "text": "Text", "image": "Bild", "draw": "Zeichnung"}
DEFAULTS = {"on": False, "every": 8, "invert": False, "pages": [{"type": "clock"}, {"type": "battery"}, {"type": "system"}]}
REPEAT = 5  # Sekunden, nach denen ein stehendes Bild noch einmal gesendet wird
DAYS = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")
Format = QtGui.QImage.Format
Align = QtCore.Qt.AlignmentFlag


def pack(image: QtGui.QImage) -> bytes:
    """Zeilenweise ein Bit je Pixel, links das höchste"""
    gray = image.convertToFormat(Format.Format_Grayscale8)
    data, stride = bytes(gray.constBits().asarray(gray.sizeInBytes())) if hasattr(gray.constBits(), "asarray") else bytes(gray.constBits()), gray.bytesPerLine()
    out = bytearray(gray.width() * gray.height() // 8)
    for y in range(gray.height()):
        for x in range(gray.width()):
            if data[y * stride + x] > 127:
                out[(y * gray.width() + x) // 8] |= 0x80 >> x % 8
    return bytes(out)


def unpack(rows: bytes, width: int, height: int) -> QtGui.QImage:
    image = QtGui.QImage(width, height, Format.Format_RGB32)
    image.fill(0xFF000000)
    for place, byte in enumerate(rows[: width * height // 8]):
        for bit in range(8):
            if byte & 0x80 >> bit:
                image.setPixel((place * 8 + bit) % width, (place * 8 + bit) // width, 0xFFFFFFFF)
    return image


class System:
    """Auslastung aus /proc"""

    def __init__(self) -> None:
        self._last = (0, 0)
        self.cpu = 0

    def read(self) -> tuple[int, int]:
        try:
            with open("/proc/stat") as file:
                values = [int(v) for v in file.readline().split()[1:9]]
            total, idle = sum(values), values[3] + values[4]
            if total > self._last[0]:
                self.cpu = round(100 - 100 * (idle - self._last[1]) / (total - self._last[0]))
            self._last = total, idle
            with open("/proc/meminfo") as file:
                memory = {line.split(":")[0]: int(line.split()[1]) for line in file}
            return self.cpu, round(100 - 100 * memory["MemAvailable"] / memory["MemTotal"])
        except (OSError, ValueError, KeyError, IndexError):
            return self.cpu, 0


class Displays(QtCore.QObject):
    changed = Signal()  # Einstellungen
    drawn = Signal()  # neues Bild

    def __init__(self, backend, choose=None):
        super().__init__()
        self.backend, self.manager = backend, backend.manager
        self.config = self.manager.config.data.setdefault("displays", {})
        self.system = System()
        self._usage = (0, 0)
        self._rows: dict[str, bytes] = {}
        self._sent: dict[str, tuple[float, bytes]] = {}
        self._fixed: dict[str, int] = {}  # Seite, die gerade bearbeitet wird
        self._choose = choose or self._dialog
        self.timer = QtCore.QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.tick)
        backend.devicesChanged.connect(self._devices)

    def _screens(self) -> dict[str, dict]:
        return {d["id"]: d["caps"]["screen"] for d in self.backend.devices if d["caps"].get("screen")}

    def _of(self, device_id: str) -> dict:
        stored = self.config.get(device_id)
        found = {**copy.deepcopy(DEFAULTS), **(copy.deepcopy(stored) if isinstance(stored, dict) else {})}
        pages = [p for p in found["pages"] if isinstance(p, dict) and p.get("type") in PAGES] if isinstance(found["pages"], list) else []
        found["pages"] = pages or copy.deepcopy(DEFAULTS["pages"])
        found["every"] = found["every"] if isinstance(found["every"], (int, float)) else DEFAULTS["every"]
        return found

    @staticmethod
    def _rows_of(page: dict) -> bytes:
        try:
            return base64.b64decode(page.get("rows") or "")
        except (ValueError, TypeError):
            return b""

    def _devices(self) -> None:
        screens = bool(self._screens())
        if screens != self.timer.isActive():  # ohne Display gibt es nichts zu tun
            self.timer.start() if screens else self.timer.stop()
        if set(self._screens()) - set(self._rows):
            self.changed.emit()
            self.tick()

    # ---- Malen ----

    def tick(self) -> None:
        screens = self._screens()
        if not screens:
            return
        self._usage = self.system.read()
        for device_id, screen in screens.items():
            config = self._of(device_id)
            rows = self.render(device_id, screen, config)
            self._rows[device_id] = rows
            self._send(device_id, rows if config["on"] else None)
        self.drawn.emit()

    def _send(self, device_id: str, rows: bytes | None) -> None:
        at, last = self._sent.get(device_id, (0.0, b""))
        if rows is None:
            if device_id in self._sent:
                del self._sent[device_id]
                self.manager.show_screen(device_id, None)
        elif rows != last or time.monotonic() - at >= REPEAT:
            self._sent[device_id] = time.monotonic(), rows
            self.manager.show_screen(device_id, rows)

    def render(self, device_id: str, screen: dict, config: dict) -> bytes:
        width, height, pages = screen["width"], screen["height"], config["pages"]
        image = QtGui.QImage(width, height, Format.Format_RGB32)
        image.fill(0xFF000000)
        if pages:
            fixed = self._fixed.get(device_id)
            number = fixed if fixed is not None and fixed < len(pages) else int(time.time() / max(2, config["every"])) % len(pages)
            page = pages[number]
            if page["type"] in ("image", "draw"):
                image = unpack(self._rows_of(page), width, height)
            else:
                painter = QtGui.QPainter(image)
                painter.setRenderHint(QtGui.QPainter.RenderHint.TextAntialiasing, False)
                painter.setPen(QtGui.QColor("white"))
                # Wandert jede Minute um ein Pixel, damit sich nichts einbrennt
                painter.translate((0, 1, 1, 0)[int(time.time() / 60) % 4], (0, 0, 1, 1)[int(time.time() / 60) % 4])
                getattr(self, f"_{page['type']}")(painter, QtCore.QRect(0, 0, width - 1, height - 1), page)
                painter.end()
        if config["invert"]:
            image.invertPixels()
        return pack(image)

    @staticmethod
    def _font(size: int, bold: bool = True) -> QtGui.QFont:
        font = QtGui.QFont("IBM Plex Sans")
        font.setPixelSize(size)
        font.setBold(bold)
        font.setKerning(False)
        font.setHintingPreference(QtGui.QFont.HintingPreference.PreferFullHinting)
        font.setStyleStrategy(QtGui.QFont.StyleStrategy.NoAntialias)
        return font

    def _clock(self, painter, area, page) -> None:
        now = time.localtime()
        big = round(area.height() * 0.68)
        painter.setFont(self._font(big))
        painter.drawText(area.adjusted(0, -3, 0, -10), Align.AlignCenter, time.strftime("%H:%M", now))
        painter.setFont(self._font(11, False))
        painter.drawText(area, Align.AlignHCenter | Align.AlignBottom, f"{DAYS[now.tm_wday]}, {now.tm_mday}.{now.tm_mon}.{now.tm_year}")

    def _bars(self, painter, area, entries: list[tuple[str, int]]) -> None:
        painter.setFont(self._font(11, False))
        step = area.height() // max(1, len(entries))
        for i, (label, percent) in enumerate(entries):
            line = QtCore.QRect(2, i * step, area.width() - 4, step)
            middle = line.center().y()
            painter.drawText(line.adjusted(0, 0, -58, 0), Align.AlignVCenter, label)
            painter.drawRect(line.right() - 54, middle - 3, 25, 6)
            painter.fillRect(line.right() - 53, middle - 2, round(24 * max(0, min(100, percent)) / 100), 5, QtGui.QColor("white"))
            painter.drawText(line, Align.AlignVCenter | Align.AlignRight, f"{percent}%")

    def _battery(self, painter, area, page) -> None:
        known = [d for d in self.backend.devices if d["battery"]]
        room = max(1, area.height() // 13)
        shift = int(time.time() / 4) % max(1, -(-len(known) // room)) * room
        entries = [(d["name"].split(" ", 1)[-1], d["battery"]["percent"]) for d in known][shift : shift + room]
        if entries:
            self._bars(painter, area, entries)
        else:
            self._text(painter, area, {"text": "Kein Akku in Sicht"})

    def _system(self, painter, area, page) -> None:
        self._bars(painter, area, [("Prozessor", self._usage[0]), ("Speicher", self._usage[1])])

    def _text(self, painter, area, page) -> None:
        text = page.get("text") or "Dein Text"
        flags = Align.AlignCenter | QtCore.Qt.TextFlag.TextWordWrap
        for size in range(area.height() - 4, 8, -1):  # die größte Schrift, die passt
            painter.setFont(self._font(size))
            found = painter.boundingRect(area, flags, text)
            if found.width() <= area.width() and found.height() <= area.height():
                break
        painter.drawText(area, flags, text)

    # ---- Oberfläche ----

    @Property(str, notify=changed)
    def json(self) -> str:
        return json.dumps({device_id: self._of(device_id) for device_id in self._screens()})

    @Property(str, constant=True)
    def pagesJson(self) -> str:
        return json.dumps([{"value": key, "label": label} for key, label in PAGES.items()])

    @Slot(str, result=str)
    def picture(self, device_id: str) -> str:
        """Das aktuelle Bild als Adresse für ein Image"""
        screen = self._screens().get(device_id)
        if not screen or device_id not in self._rows:
            return ""
        buffer = QtCore.QBuffer()
        buffer.open(QtCore.QIODevice.OpenModeFlag.WriteOnly)
        unpack(self._rows[device_id], screen["width"], screen["height"]).save(buffer, "PNG")
        return "data:image/png;base64," + base64.b64encode(bytes(buffer.data())).decode()

    @Slot(str, str)
    def set(self, device_id: str, values: str) -> None:
        self.config[device_id] = {**self._of(device_id), **{k: v for k, v in json.loads(values).items() if k in DEFAULTS}}
        self.manager.save()
        self.changed.emit()
        self.tick()

    @Slot(str, int)
    def edit(self, device_id: str, page: int) -> None:
        """Hält eine Seite fest, solange sie bearbeitet wird. -1: wieder reihum."""
        if page < 0:
            self._fixed.pop(device_id, None)
        else:
            self._fixed[device_id] = page
        self.tick()

    @Slot(str, int, int, int, int, int, bool)
    def line(self, device_id: str, page: int, x1: int, y1: int, x2: int, y2: int, on: bool) -> None:
        """Zeichnet einen Strich auf eine Seite mit eigener Zeichnung."""
        screen, config = self._screens().get(device_id), self._of(device_id)
        if not screen or page >= len(config["pages"]) or config["pages"][page]["type"] not in ("draw", "image"):
            return
        width, height = screen["width"], screen["height"]
        image = unpack(self._rows_of(config["pages"][page]), width, height)
        painter = QtGui.QPainter(image)
        painter.setPen(QtGui.QColor("white" if on else "black"))
        painter.drawPoint(x1, y1) if (x1, y1) == (x2, y2) else painter.drawLine(x1, y1, x2, y2)
        painter.end()
        config["pages"][page]["rows"] = base64.b64encode(pack(image)).decode()
        self.config[device_id] = config
        self.tick()

    @Slot()
    def keep(self) -> None:
        self.manager.save()
        self.changed.emit()

    @Slot(str, int)
    def loadImage(self, device_id: str, page: int) -> None:
        screen, config = self._screens().get(device_id), self._of(device_id)
        path = self._choose() if screen and page < len(config["pages"]) else ""
        if not path:
            return
        source = QtGui.QImage(path)
        if source.isNull():
            self.backend.toast.emit("Das Bild lässt sich nicht öffnen.", True)
            return
        config["pages"][page]["rows"] = base64.b64encode(self.fit(source, screen["width"], screen["height"])).decode()
        self.set(device_id, json.dumps(config))

    def show(self, path: str) -> None:
        """Zeigt ein Bild auf allen Displays: als neue Seite, die anderen bleiben erhalten."""
        source = QtGui.QImage(path)
        for device_id, screen in self._screens().items():
            if not source.isNull():
                rows = base64.b64encode(self.fit(source, screen["width"], screen["height"])).decode()
                self.set(device_id, json.dumps({"on": True, "pages": [*self._of(device_id)["pages"], {"type": "image", "rows": rows}]}))

    @staticmethod
    def fit(source: QtGui.QImage, width: int, height: int) -> bytes:
        """Passt ein Bild ein und rastert es, damit Grautöne erkennbar bleiben."""
        small = source.convertToFormat(Format.Format_ARGB32).scaled(
            width, height, QtCore.Qt.AspectRatioMode.KeepAspectRatio, QtCore.Qt.TransformationMode.SmoothTransformation)
        image = QtGui.QImage(width, height, Format.Format_RGB32)
        image.fill(0xFF000000)
        painter = QtGui.QPainter(image)
        painter.drawImage((width - small.width()) // 2, (height - small.height()) // 2, small)
        painter.end()
        return pack(image.convertToFormat(Format.Format_Mono, QtCore.Qt.ImageConversionFlag.DiffuseDither))

    @staticmethod
    def _dialog() -> str:
        return QtWidgets.QFileDialog.getOpenFileName(None, "Bild für das Display", "", "Bilder (*.png *.jpg *.jpeg *.webp *.bmp *.gif *.svg)")[0]
