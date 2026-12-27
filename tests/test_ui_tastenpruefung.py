"""Geführte Tastenprüfung in der echten Oberfläche, mit nachgebauter RK-M75. Jede QML-Meldung gilt als Fehler."""

import json
import time

import pytest

pytest.importorskip("desktopmanager.qt")
from test_ui_sammlung import ui  # noqa: F401

from desktopmanager.core import demo, kludge
from desktopmanager.core.keys import zone_of

BOARD = "royalkludge-rk-m75"


@pytest.fixture
def board(ui, oberflaeche):  # noqa: F811
    port = demo.KludgeSim()
    nodes = demo.kludge_nodes(port)
    oberflaeche.nodes.extend(nodes)
    ui.backend.manager.rescan()
    ui.port = port
    ui.spin(lambda: [d for d in ui.backend.devices if d["id"] == BOARD and d["configurable"]], 30)
    ui.open("Controls", BOARD)
    ui.card = ui.spin(lambda: ui.find("KeyCheckCard"))[0]
    ui.check = ui.backend.keycheck
    ui.info = lambda: json.loads(ui.check.property("json"))
    yield ui
    ui.check.stop()
    for node in nodes:
        oberflaeche.nodes.remove(node)
    ui.backend.manager.rescan()
    ui.spin(lambda: not [d for d in ui.backend.devices if d["id"] == BOARD and d["online"]])


def lit(port):
    frame = port.of(kludge.FRAME)[-1][8:]
    return [led for led in range(kludge.LEDS) if frame[3 * led] == 255]


def test_einmal_durch(board):
    truth = {led: zone_of(usage) for usage, led in kludge.KEYS.items()}
    truth[10], truth[16] = truth[16], truth[10]  # eine Tastatur, die anders zählt
    board.press("Prüfung starten")
    assert board.info()["of"] == len(kludge.CHECK_FIRST)
    for led in kludge.CHECK_FIRST:
        board.spin(lambda led=led: board.port.of(kludge.FRAME) and lit(board.port) == [led])
        assert board.info()["silent"] == (led == kludge.KEYS[0x65])
        board.check.press(truth.get(led, 0))
    result = board.info()["result"]
    assert result["count"] == len(kludge.CHECK_FIRST) and result["moved"] == 2 and result["missing"] == []
    device = board.spin(lambda: [d for d in board.backend.devices if d["id"] == BOARD and d["caps"]["key_check"]["checked"]])[0]
    assert device["caps"]["key_check"]["moved"] == 2
    board.spin(lambda: board.find("Pill", text="Neu prüfen"))
    board.press("Prüfung vergessen")
    board.spin(lambda: not next(d for d in board.backend.devices if d["id"] == BOARD)["caps"]["key_check"]["checked"])


def test_zurueck_abbrechen_und_seite_verlassen(board):
    board.press("Prüfung starten")
    board.press("Nichts leuchtet")
    assert board.info()["at"] == 2
    board.press("Zurück")
    assert board.info()["at"] == 1
    board.check.press(99999)
    assert "kennt der Plan nicht" in board.info()["note"] and board.info()["at"] == 1
    board.check.lit_at = time.monotonic() - 1
    board.check._pressed.emit(zone_of(0x29))
    board.spin(lambda: board.info()["at"] == 2)
    board.press("Abbrechen")
    assert board.info()["device"] == "" and board.info()["result"] is None
    board.press("Prüfung starten")
    board.open("Overview")
    board.spin(lambda: board.info()["device"] == "")
