"""Fehler im Kern: Threads, Verbindungswechsel, kaputte oder volle Ablage, Start und Ende."""

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import pytest
from test_manager import KEYBOARD, MOUSE, Rig, wait

from desktopmanager.core import actions, config, hidpp, power
from desktopmanager.core import manager as manager_module
from desktopmanager.core.config import Config, History, autostart_file
from desktopmanager.core.demo import (G915Sim, HidppSim, RapooSim, RazerSim, SteelSeriesSim, mx_master, g915_nodes,
                                      hidpp_node, rapoo_node, razer_node, steelseries_node)
from desktopmanager.core.hid import HidError, NoAccess
from desktopmanager.core.manager import Manager

RAZER, OFFICE, AEROX = "razer-basilisk-v3-pro", "logitech-b034", "steelseries-aerox-3-wireless"


@pytest.fixture
def rig():
    rig = Rig()
    rig.manager.start()
    yield rig
    rig.manager.stop()


@pytest.fixture
def voll(monkeypatch):
    """Der Datenträger ist voll oder schreibgeschützt."""
    def write(path, text):
        raise OSError(28, "Kein Platz")
    monkeypatch.setattr(config, "_write", write)


def answers(rig, device_id, key):
    return [m[2] for m in rig.messages if m[:2] == (device_id, key)]


# ---- Oberfläche, Start und Ende ----

def test_dpi_einer_logitech_maus_in_der_oberflaeche():
    """Dort ist „dpi“ eine Zahl. Die Ausnahme beim Vorzeigen des neuen Werts hat die App beendet."""
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    pytest.importorskip("desktopmanager.qt")
    from desktopmanager.backend import Backend

    manager = Manager(Config(), History(), scan=lambda: [], system=False)
    backend = Backend(manager)
    backend._take([{"id": OFFICE, "battery": None, "settings": {"dpi": 1000}}])
    manager.submit = lambda *_: None
    backend.set(OFFICE, "dpi", "1600")
    assert backend.devices[0]["settings"] == {"dpi": 1600}
    backend._take([{"id": MOUSE, "battery": None, "settings": {"stage": 0}}])
    backend.set(MOUSE, "dpi", '{"stages": [800], "stage": 0}')
    assert backend.devices[0]["settings"] == {"stages": [800], "stage": 0}
