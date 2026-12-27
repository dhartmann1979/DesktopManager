"""Was die App unter Windows selbst macht. Läuft nur dort, zum Beispiel im Workflow windows.yml."""

import ctypes
import os
import sys
import threading
import time

import pytest

if sys.platform != "win32":
    pytest.skip("nur unter Windows", allow_module_level=True)

from desktopmanager import windows
from desktopmanager.core import config, hid, winhid, winsys
from desktopmanager.core.keys import KEYS, MEDIA, MODIFIERS
from desktopmanager.core.wake import Uevents, Wake


def test_wecker():
    wake = Wake()
    assert not wake.wait(0.05)
    wake.set()
    assert wake.wait(0) and not wake.wait(0)
    threading.Timer(0.1, wake.set).start()
    start = time.monotonic()
    assert wake.wait(float("inf")) and time.monotonic() - start < 2


def test_meldungen_lassen_sich_anmelden():
    events = Uevents()
    assert events.read() == {} and not Wake().wait(0.05, events)
    events._told()
    Wake().wait(5, events)
    assert "hidraw" in events.read() and events.read() == {}


def test_jede_taste_hat_eine_entsprechung():
    assert ctypes.sizeof(winsys._Input) == 40
    codes = {c for _, c in KEYS.values()} | {c for _, c, _ in MODIFIERS.values()} | {c for _, _, c in MEDIA.values()}
    assert not [code for code in codes if winsys.key(code, True) is None]


def test_autostart():
    before = config.autostart()
    config.set_autostart(True)
    assert config.autostart()
    config.set_autostart(False)
    assert not config.autostart()
    config.set_autostart(before)


def test_sperre(tmp_path):
    with open(tmp_path / "a.lock", "w") as one, open(tmp_path / "a.lock", "w") as two:
        config.lock_file(one)
        with pytest.raises(OSError):
            config.lock_file(two)
    journal = config.Journal(tmp_path, "probe")
    assert journal.hold() and not config.Journal(tmp_path, "probe").hold()
    journal.write({"a": 1})
    journal.release()


def test_suche_findet_die_geraete_des_rechners():
    nodes = hid.enumerate_nodes(lambda *_: True)
    for node in nodes:
        assert node.path.startswith("\\\\?\\") and node.collections and node.place
    assert len({n.key for n in nodes}) == len(nodes)
    assert winsys.slept() >= 0


def test_unbekannter_pfad():
    with pytest.raises(hid.HidError):
        winhid.WindowsPort("\\\\?\\gibt-es-nicht")


def test_design(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(os, "startfile", lambda path: None)
    places = [windows._get(*place) for place in windows.SWITCHES.values()]
    windows.install()
    assert windows.installed() and "Tafkardarso" in windows._file().read_text(encoding="utf-16")
    windows.remove()
    assert not windows.installed() and [windows._get(*p) or 0 for p in windows.SWITCHES.values()] == [p or 0 for p in places]


@pytest.mark.skipif(not os.environ.get("VIGEM"), reason="braucht den Treiber für nachgebaute Gamepads")
def test_echter_hid_verkehr():
    """Ein nachgebautes DualShock 4 am echten HID-Stapel von Windows: finden, lesen, schreiben, abziehen."""
    import vgamepad

    events = Uevents()
    pad = vgamepad.VDS4Gamepad()
    assert not Wake().wait(10, events)
    assert events.read()
    end = time.monotonic() + 10
    while not (found := hid.enumerate_nodes(lambda vid, pid: vid == 0x054C)) and time.monotonic() < end:
        time.sleep(0.2)
    (node,) = found
    assert node.pid == 0x05C4 and node.bus == winhid.BUS_USB and node.has(page=1, input=1) and node.has(feature=2)
    port = node.open()
    pad.press_button(vgamepad.DS4_BUTTONS.DS4_BUTTON_CROSS)
    pad.update()
    seen, end = [], time.monotonic() + 5
    while time.monotonic() < end and not any(r[5] & 0x20 for r in seen):
        if report := port.read(0.5):
            seen.append(report)
    assert any(r[0] == 1 and len(r) == 64 and r[5] & 0x20 for r in seen)
    answer = port.get_feature(0x02, 37)
    assert answer[0] == 2 and len(answer) == 37 and any(answer[1:])
    port.write(bytes([5, 0xFF, 0, 0, 10, 20, 30, 40, 50]))
    del pad
    with pytest.raises(hid.HidError):
        for _ in range(2000):
            port.read(0.01)
    port.close()
    port.close()
