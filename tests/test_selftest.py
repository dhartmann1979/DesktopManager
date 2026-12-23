import pytest

from desktopmanager.core import rapoo
from desktopmanager.core.config import History, Journal
from desktopmanager.core.demo import RapooSim, rapoo_node
from desktopmanager.core.selftest import check_mice


@pytest.mark.parametrize("pid, generation_b", [(0x1225, True), (0x4425, True), (0x1202, False), (0x4402, False)])
def test_vt0_pro_4k_auf_allen_wegen(pid, generation_b):
    port, lines = RapooSim(generation_b=generation_b), []
    before = bytes(port.memory)
    assert check_mice([rapoo_node(port, pid=pid)], lines.append), lines
    assert bytes(port.memory) == before and lines[-1].startswith("  Schreiben buttons: OK")
    assert sum("OK, zurückgestellt" in line for line in lines) == 6
    assert rapoo.find_model(pid).name == "VT0 Pro 4K"


def test_nicht_uebernommenes_schreiben_faellt_auf():
    port, lines = RapooSim(), []
    original = port._frame
    port._frame = lambda frame: original(frame if frame[2] != 0xB5 else frame[:3] + b"\0" * 29)
    assert not check_mice([rapoo_node(port)], lines.append)
    assert any("nicht übernommen" in line for line in lines)


def test_ohne_maus():
    lines = []
    assert not check_mice([], lines.append) and "gefunden" in lines[0]


@pytest.mark.parametrize("running", [True, False])
def test_seitenrad_pruefung_geht_vor(running):
    """Sonst merkte sich der Test die Testtasten als alten Stand und schriebe sie am Ende zurück."""
    journal = Journal(History().folder, "seitenrad-rapoo-vt0-pro-4k-b")
    assert journal.hold()
    journal.write({"11": "ffffffff"})
    if not running:
        journal.release()
    port, lines = RapooSim(), []
    assert not check_mice([rapoo_node(port)], lines.append)
    assert port.writes == [] and any("Seitenrad" in line for line in lines)
    journal.release()
