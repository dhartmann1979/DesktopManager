"""Brücke zwischen dem Lichtstudio und der Oberfläche"""

from __future__ import annotations

import base64
import copy
import json
import random
import time

from .core import studio as core
from .core import templates
from .qt import Property, QtCore, QtGui, QtWidgets, Signal, Slot

MOUSE_GAP, MOUSE_W, MOUSE_H, DOT = 1.0, 4.5, 6.5, 2  # Maus neben der Tastatur, in Tastenbreiten, und ihre Kästchen in Bildpunkten
CELL = 6  # Bildpunkte je Tastenbreite in der Vorschau einer Vorlage
STILL, MOVING, FRAMES = (46, 24), (30, 16), 24  # größtes Raster für Bilder und für GIFs, höchste Zahl der Einzelbilder


def _url(image: QtGui.QImage) -> str:
    buffer = QtCore.QBuffer()
    buffer.open(QtCore.QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return "data:image/png;base64," + base64.b64encode(bytes(buffer.data())).decode()


def _points(image: QtGui.QImage) -> bytes:
    image = image.convertToFormat(QtGui.QImage.Format.Format_RGBA8888)
    found = bytearray()
    for y in range(image.height()):
        for x in range(image.width()):
            found += bytes(image.pixelColor(x, y).getRgb())
    return bytes(found)


def _frame_color(image: QtGui.QImage) -> QtGui.QColor | None:
    """Die Farbe am Rand, wenn er rundum gleich aussieht"""
    right, low = image.width() - 1, image.height() - 1
    edge = [image.pixelColor(right * i // 8, y) for i in range(9) for y in (0, low)] + [image.pixelColor(x, low * i // 8) for i in range(9) for x in (0, right)]
    return edge[0] if all(_near(color, edge[0]) for color in edge) else None


def _near(a: QtGui.QColor, b: QtGui.QColor) -> bool:
    if a.alpha() < 24 and b.alpha() < 24:
        return True
    return all(abs(x - y) < 40 for x, y in zip(a.getRgb(), b.getRgb(), strict=True))


def _content(image: QtGui.QImage) -> QtCore.QRect:
    """Der Teil des Bildes ohne einfarbigen Rand: Sonst bliebe für ein Logo auf wenigen Tasten kein Platz."""
    color, whole = _frame_color(image), image.rect()
    if color is None:
        return whole
    small = image.scaled(min(160, image.width()), min(160, image.height()))
    inside = [(x, y) for y in range(small.height()) for x in range(small.width()) if not _near(small.pixelColor(x, y), color)]
    if not inside:
        return whole
    (left, right), (top, low) = ((min(side), max(side) + 1) for side in zip(*inside, strict=True))
    wide, tall = image.width() / small.width(), image.height() / small.height()
    return QtCore.QRect(int(left * wide), int(top * tall), max(1, round((right - left) * wide)), max(1, round((low - top) * tall))) & whole


def read_image(path: str) -> tuple[dict, str] | None:
    """Ein Bild oder GIF als kleines Raster für die Ebene „Bild“ und die Farbe seines Randes"""
    reader = QtGui.QImageReader(path)
    reader.setAutoTransform(True)
    frames, pace = [], 0.0
    image = reader.read()
    room = MOVING if reader.supportsAnimation() and reader.imageCount() != 1 else STILL
    if image.isNull():
        return None
    border = _frame_color(image)
    color = border.name() if border and border.alpha() > 200 else "#000000"
    part = _content(image) if room is STILL else image.rect()  # ein GIF bewegt sich auch am Rand
    size = None
    while not image.isNull() and len(frames) < FRAMES:
        small = image.copy(part).scaled(size or QtCore.QSize(*room), QtCore.Qt.AspectRatioMode.IgnoreAspectRatio if size else QtCore.Qt.AspectRatioMode.KeepAspectRatio,
                             QtCore.Qt.TransformationMode.SmoothTransformation)
        size = small.size()
        frames.append(base64.b64encode(_points(small)).decode())
        pace += max(20, reader.nextImageDelay()) / 1000
        if room is STILL:
            break
        image = reader.read()
    return {"w": size.width(), "h": size.height(), "frames": frames, "pace": max(0.03, pace / len(frames))}, color


class StudioBridge(QtCore.QObject):
    changed = Signal()
    _outside = Signal()  # Tray oder G-Taste, auch aus anderen Threads
    STEPS = 30  # so viele Schritte lassen sich zurücknehmen

    def __init__(self, backend, displays=None, choose=None):
        super().__init__()
        self.backend, self.displays = backend, displays
        self._choose = choose or self._dialog
        self.templates = {t["name"]: t for t in templates.catalog()}
        self._samples: dict[str, core.Scene] = {}
        self._palette = ""
        plan = core.boards()["full"]
        self._keys = [(k["zone"], k["x"], plan["head"] + k["y"], k["w"], k["h"]) for k in plan["keys"]]
        self._mouse = core.around("mouse", list(range(13)), plan=["wheel", "logo", "strip:11"])
        self._glow = self._mouse_glow()
        self.studio = backend.manager.studio
        self._before: list[dict] = []
        self._resting = copy.deepcopy(self._scenes())
        self._places = ""
        backend.devicesChanged.connect(self._devices)
        self.manager = backend.manager
        self._outside.connect(self.changed)
        self.studio.changed = self._outside.emit

    def _scenes(self) -> dict:
        return {key: self.studio.config[key] for key in ("scenes", "current")}

    def _devices(self) -> None:
        places = json.dumps(self.studio.scene().places)
        if places != self._places:
            self._places = places
            self.changed.emit()

    @Property(str, notify=changed)
    def json(self) -> str:
        return json.dumps({**self.studio.config, "places": self.studio.scene().places, "undo": bool(self._before)})

    @Property(str, constant=True)
    def staticJson(self) -> str:
        return json.dumps({
            "effects": [{"key": key, "label": name, "icon": icon, "controls": controls, "colors": colors, "group": group}
                        for group, keys in core.GROUPS.items() for key in keys for name, icon, controls, colors in [core.EFFECTS[key]]],
            "blends": [{"value": key, "label": label} for key, label in core.BLENDS.items()],
            "layer": core.LAYER, "templates": [{"name": t["name"], "group": t["group"]} for t in self.templates.values()],
            "palettes": [{"name": name, "colors": colors} for name, colors in templates.PALETTES.items()],
            "mask": self._mask(), "share": self._extent()[1] / self._extent()[0],
        })

    # ---- Vorlagen ----

    def _mask(self) -> str:
        """Gehäuse der kleinen Tastatur mit Löchern, durch die das Licht der Vorschau scheint"""
        scale = CELL * 4
        image = QtGui.QImage(*(round(side * scale) for side in self._extent()), QtGui.QImage.Format.Format_ARGB32)
        image.fill(QtGui.QColor("#0a0f1c"))
        painter = QtGui.QPainter(image)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.setPen(QtCore.Qt.PenStyle.NoPen)
        painter.setBrush(QtGui.QColor("black"))
        painter.setCompositionMode(QtGui.QPainter.CompositionMode.CompositionMode_DestinationOut)
        for _, x, y, w, h in self._keys:
            painter.drawRoundedRect(QtCore.QRectF((x + 0.08) * scale, (y + 0.08) * scale, (w - 0.16) * scale, (h - 0.16) * scale), 0.2 * scale, 0.2 * scale)
        # Maus: heller Ring außen, dunkles Gehäuse, darin Rad und Logo
        cut, fill = QtGui.QPainter.CompositionMode.CompositionMode_DestinationOut, QtGui.QPainter.CompositionMode.CompositionMode_SourceOver
        for mode, color, (x, y, w, h), round_ in (
                (cut, "black", (0, 0, MOUSE_W, MOUSE_H), 0.48), (fill, "#131a2c", (0.38, 0.38, MOUSE_W - 0.76, MOUSE_H - 0.76), 0.48),
                (cut, "black", (MOUSE_W / 2 - 0.22, 0.9, 0.44, 1.1), 0.5), (cut, "black", (MOUSE_W / 2 - 0.45, 4.1, 0.9, 0.9), 0.5)):
            painter.setCompositionMode(mode)
            painter.setBrush(QtGui.QColor(color))
            painter.drawRoundedRect(QtCore.QRectF((self._board + MOUSE_GAP + x) * scale, y * scale, w * scale, h * scale),
                                    w * round_ * scale, min(w, h) * round_ * scale)
        painter.end()
        return _url(image)

    def _extent(self) -> tuple[float, float]:
        return self._board + MOUSE_GAP + MOUSE_W, max(MOUSE_H, *(y + h for _, _, y, _, h in self._keys))

    def _mouse_glow(self) -> list[tuple[int, int, int]]:
        """Die Maus der Vorschau in kleinen Kästchen: Bildpunkt und die LED, die ihm am nächsten ist"""
        self._board = max(x + w for _, x, _, w, _ in self._keys)
        width, height = self._mouse["size"]
        found = []
        for row in range(round(MOUSE_H * CELL / DOT)):
            for column in range(round(MOUSE_W * CELL / DOT)):
                x, y = (column + 0.5) * DOT / CELL / MOUSE_W, (row + 0.5) * DOT / CELL / MOUSE_H
                edge = ((x - 0.5) * 2) ** 2 + ((y - 0.5) * 2) ** 2 > 0.45
                leds = [led for led in self._mouse["list"] if (led[0] > 1) == edge]
                led = min(leds, key=lambda led: (led[1] - x * width) ** 2 + (led[2] - y * height) ** 2)[0]
                found.append((round((self._board + MOUSE_GAP) * CELL) + column * DOT, row * DOT, led))
        return found

    @Slot(str, result=str)
    def samples(self, names: str) -> str:
        """Das jetzige Bild der genannten Vorlagen auf einer kleinen Tastatur mit Maus, alle untereinander in einem Bild:
        Viele einzelne lädt Qt nur nacheinander, auf langsamen Rechnern bliebe die Galerie sonst dunkel."""
        wanted, now = json.loads(names), time.monotonic() - self.studio.started_at + 40
        width, height = (round(side * CELL) for side in self._extent())
        image = QtGui.QImage(width, height * len(wanted), QtGui.QImage.Format.Format_RGB32)
        image.fill(0xFF000000)
        painter = QtGui.QPainter(image)
        for row, name in enumerate(wanted):
            if name not in self._samples:
                layers = templates.recolor(templates.fit(self.templates[name]["layers"], ["k"]), self._palette)
                self._samples[name] = core.Scene(layers, {"k": core.key_leds("full"), "m": [tuple(led) for led in self._mouse["list"]]},
                                                 {"k": [0, 1], "m": [self._board + 1.5, 0]}, {"k": 68, "m": 84}, {"m": self._mouse["size"]})
            found = self._samples[name].frame(now)
            colors, mouse = found["k"], found["m"]
            for zone, x, y, w, h in self._keys:
                painter.fillRect(round(x * CELL), row * height + round(y * CELL), round(w * CELL), round(h * CELL), QtGui.QColor(*colors[zone]))
            for x, y, led in self._glow:
                painter.fillRect(x, row * height + y, DOT, DOT, QtGui.QColor(*mouse[led]))
        painter.end()
        return json.dumps({"names": wanted, "source": _url(image)})

    def _add(self, name: str, layers: list[dict]) -> None:
        scenes = self.studio.config["scenes"]
        names, wanted, count = {s["name"] for s in scenes}, name, 2
        while name in names:
            name, count = f"{wanted} {count}", count + 1
        self.set(json.dumps({"scenes": [*scenes, {"name": name, "layers": layers}], "current": len(scenes)}))

    @Slot(str)
    def applyTemplate(self, name: str) -> None:
        """Legt eine Vorlage als neue Szene an und wählt sie. Liegt sie unverändert schon da, wird nur gewählt."""
        keyboards = [d["id"] for d in self.manager.snapshot if (d["caps"].get("leds") or {}).get("kind") == "keys"]
        layers = templates.recolor(templates.fit(self.templates[name]["layers"], keyboards), self._palette)
        if self._palette:
            name = f"{name} {self._palette}"[:24].strip()
        for place, scene in enumerate(self.studio.config["scenes"]):
            if scene["name"] == name and scene["layers"] == layers:
                self.set(json.dumps({"current": place}))
                return
        self._add(name, layers)

    @Slot(str)
    def usePalette(self, name: str) -> None:
        """Farbwelt für die Galerie, leer für die Farben ab Werk"""
        if name != self._palette:
            self._palette = name if name in templates.PALETTES else ""
            self._samples.clear()

    @Slot(result=str)
    def surprise(self) -> str:
        """Legt irgendeine Vorlage in irgendeiner Farbwelt an."""
        self.usePalette(random.choice(["", *templates.PALETTES]))
        name = random.choice(list(self.templates))
        self.applyTemplate(name)
        return self._palette

    @Slot(str)
    def recolor(self, palette: str) -> None:
        """Färbt die gewählte Szene um. „Rückgängig“ nimmt es zurück."""
        scenes = copy.deepcopy(self.studio.config["scenes"])
        scene = scenes[self.studio.config["current"]]
        scene["layers"] = templates.recolor(scene["layers"], palette)
        self.set(json.dumps({"scenes": scenes}))

    def _open(self) -> tuple[str, tuple[dict, str] | None]:
        path = self._choose()
        found = read_image(path) if path else None
        if path and found is None:
            self.backend.toast.emit("Das Bild lässt sich nicht öffnen.", True)
        return path, found

    @Slot(bool, result=bool)
    def pictureTemplate(self, screens: bool) -> bool:
        """Macht aus einem Bild vom Rechner eine Szene, auf Wunsch auch eine Seite auf den Displays."""
        path, found = self._open()
        if found is None:
            return False
        name = QtCore.QFileInfo(path).completeBaseName()[:24] or "Bild"
        self._add(name, [core.layer("static", colors=[found[1]]), core.layer("picture", picture=found[0])])
        if screens and self.displays:
            self.displays.show(path)
        return True

    @Slot(int)
    def loadPicture(self, layer: int) -> None:
        """Bild für eine Ebene der gewählten Szene"""
        _, found = self._open()
        scenes = copy.deepcopy(self.studio.config["scenes"])
        layers = scenes[self.studio.config["current"]]["layers"]
        if found and 0 <= layer < len(layers):
            layers[layer]["picture"] = found[0]
            self.set(json.dumps({"scenes": scenes}))

    @staticmethod
    def _dialog() -> str:
        return QtWidgets.QFileDialog.getOpenFileName(None, "Bild für die Beleuchtung", "", "Bilder (*.png *.jpg *.jpeg *.webp *.bmp *.gif *.svg)")[0]

    # ---- Szenen ----

    def _read(self, text: str) -> dict:
        values = json.loads(text)
        for key in ("places", "turns", "levels", "vivid"):
            if values.get(key):  # die Seite kennt nur die verbundenen Geräte
                values[key] = {**self.studio.config[key], **values[key]}
        return values

    @Slot(str)
    def set(self, values: str) -> None:
        """Übernimmt Änderungen und merkt sich den Stand davor."""
        values = self._read(values)
        back = [d for d in self.studio.config["skip"] if d not in values["skip"]] if "skip" in values else []
        self.studio.change(values)
        for device_id in back:
            self.manager.wake_light(device_id)
        now = self._scenes()
        if now["scenes"] != self._resting["scenes"]:
            self._before = [*self._before, self._resting][-self.STEPS :]
        self._resting = copy.deepcopy(now)
        self.changed.emit()

    @Slot(str)
    def tryOut(self, values: str) -> None:
        """Zeigt einen Wert schon während des Ziehens, ohne ihn zu speichern."""
        self.studio.change(self._read(values), save=False)

    @Slot()
    def undo(self) -> None:
        if self._before:
            self._resting = self._before.pop()
            self.studio.change(copy.deepcopy(self._resting))
            self.changed.emit()

    @Slot(result=str)
    def frame(self) -> str:
        """Das aktuelle Bild: {Gerät: {LED: Farbe}}, dasselbe, das die Geräte bekommen"""
        return json.dumps({device: {led: "#" + bytes(color).hex() for led, color in colors.items()}
                           for device, colors in self.studio.preview().items()})
