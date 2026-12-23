"""Zu jeder Mausform gehört ein Bild, und ihre Tasten liegen dort, wo man sie sieht."""

import json
import re
from pathlib import Path

import pytest

import desktopmanager
from desktopmanager.qt import QtCore, QtGui, QtQml

ROOT = Path(desktopmanager.__file__).parent
SOURCE = (ROOT / "qml/components/shapes.js").read_text()
NAMES = re.findall(r"^    (\w+): \{", SOURCE, re.MULTILINE)
SCALE = 2


@pytest.fixture(scope="module")
def shapes():
    app = QtCore.QCoreApplication.instance() or QtGui.QGuiApplication(["test", "-platform", "offscreen"])
    engine = QtQml.QJSEngine()
    found = engine.evaluate(SOURCE.replace(".pragma library", "")
                            + "\nJSON.stringify(Object.keys(shapes).map(k => [k, Object.assign({}, shapes[k], { areas: areas(k) })]))")
    assert not found.isError(), found.toString()
    yield dict(json.loads(found.toString()))
    del engine, app


def outline(path: str) -> QtGui.QPainterPath:
    """SVG-Pfad mit den Befehlen, die shapes.js benutzt"""
    result, here, i, command = QtGui.QPainterPath(), QtCore.QPointF(), 0, ""
    parts = re.findall(r"[A-Za-z]|-?\d*\.?\d+", path)

    def take(count: int) -> list[float]:
        nonlocal i
        values = [float(v) for v in parts[i:i + count]]
        i += count
        return values

    while i < len(parts):
        if parts[i].isalpha():
            command = parts[i]
            i += 1
        base = here if command.islower() else QtCore.QPointF()
        kind = command.upper()
        if kind == "Z":
            result.closeSubpath()
            here = result.currentPosition()
            continue
        if kind in "HV":
            value = take(1)[0]
            here = (QtCore.QPointF(base.x() + value, here.y()) if kind == "H" else QtCore.QPointF(here.x(), base.y() + value))
            result.lineTo(here)
            continue
        if kind == "A":  # der Kreisbogen zählt als Sehne, für diese Prüfung genügt das
            take(5)
        points = [base + QtCore.QPointF(*take(2)) for _ in range({"C": 3, "Q": 2}.get(kind, 1))]
        here = points[-1]
        {"M": result.moveTo, "L": result.lineTo, "A": result.lineTo, "C": result.cubicTo, "Q": result.quadTo}[kind](*points)
    return result


def cover(path: str) -> set[tuple[int, int]]:
    """Rasterpunkte, die ganz in der Fläche liegen"""
    image = QtGui.QImage(240 * SCALE, 400 * SCALE, QtGui.QImage.Format.Format_Grayscale8)
    image.fill(0)
    painter = QtGui.QPainter(image)
    painter.scale(SCALE, SCALE)
    painter.fillPath(outline(path), QtGui.QColor("#fff"))
    painter.end()
    return {(x, y) for y in range(image.height()) for x, v in enumerate(bytes(image.constScanLine(y).asstring(image.width())
            if hasattr(image.constScanLine(y), "asstring") else image.constScanLine(y))[:image.width()]) if v}


@pytest.mark.parametrize("name", NAMES)
def test_picture(name):
    image = QtGui.QImage(str(ROOT / f"assets/devices/{name}.png"))
    assert (image.width(), image.height()) == (720, 1200)
    assert image.hasAlphaChannel() and image.pixelColor(0, 0).alpha() == 0


@pytest.mark.parametrize("name", NAMES)
def test_buttons_lie_on_the_body_and_apart(shapes, name):
    shape = shapes[name]
    body = cover(shape["body"])
    fields = {f"Taste {k}": cover(v) for k, v in shape["areas"].items()}
    fields |= {f"Daumentaste {i}": cover(v) for i, v in enumerate(shape.get("keys", []), 1)}
    assert {"Taste 0", "Taste 1", "Taste 2", "Taste 5", "Taste 11", "Taste 12"} <= set(fields)
    for key, field in fields.items():
        assert len(field) > 40 * SCALE, (key, "zu klein")
        assert not field - body, (key, "ragt über das Gehäuse")
    keys = list(fields)
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            assert not fields[a] & fields[b], (a, b)


@pytest.mark.parametrize("name", NAMES)
def test_lights_lie_on_the_body(shapes, name):
    shape = shapes[name]
    body = outline(shape["body"])
    assert shape["leds"]
    for x, y in shape["leds"]:
        assert body.contains(QtCore.QPointF(x, y)), (x, y)
    assert shape.get("text", 0) + 17 < body.boundingRect().bottom()


def test_mmo_has_twelve_thumb_keys(shapes):
    assert len(shapes["mmo"]["keys"]) == 12
