import pytest

from rapoodesktop.core import rapoo
from rapoodesktop.core.demo import RapooSim

REV_B, REV_A, VT0_MAX = 0x1225, 0x1202, 0x1420


def mouse(pid=REV_B, **sim):
    model = rapoo.find_model(pid)
    port = RapooSim(n54=model.dialect is rapoo.N54, generation_b=model.dialect is rapoo.GEN_B, **sim)
    return rapoo.RapooMouse(port, model, sleep=lambda _: None), port


def test_modell_auf_daniels_pc():
    model = rapoo.find_model(REV_B)
    assert model.name == "VT0 Pro 4K" and model.dialect is rapoo.GEN_B and not model.cable
    assert max(model.rates) == 4000
    assert rapoo.find_model(0x4425).cable and rapoo.find_model(0xFFFF) is None


@pytest.mark.parametrize("pid", [REV_B, REV_A, VT0_MAX])
def test_lesen(pid):
    device, _ = mouse(pid)
    device.detect()
    settings = device.read_settings()
    assert settings["stages"] == [800, 1600, 2400, 3200, 5000, 12000, 26000]
    assert (settings["stage_count"], settings["stage"]) == (5, 1)
    assert not settings["angle_snap"] and not settings["ripple"]
    assert settings["buttons"]["0"] == [3, 0, 1, 0]
    assert device.firmware() == "1.45"


@pytest.mark.parametrize("pid", [REV_B, REV_A, VT0_MAX])
@pytest.mark.parametrize("key, value, read", [
    ("rate", 500, 500), ("lift", 4, 4), ("motion_sync", False, False), ("debounce_down", 8, 8), ("debounce_up", 2, 2),
    ("sleep", 30, 30), ("angle_snap", True, True), ("ripple", True, True), ("angle", -12, -12), ("glass", True, True),
    ("battery_light", False, False), ("stage", 3, 3),
])
def test_schreiben(pid, key, value, read):
    device, port = mouse(pid)
    device.detect()
    before = device.read_settings()
    image = bytes(port.memory)
    device.apply(key, value)
    after = device.read_settings()
    assert after[key] == read
    assert {k for k in after if after[k] != before[k]} == {key}
    assert sum(a != b for a, b in zip(image, port.memory)) == 1  # nur das eine Byte ändert sich


def test_dpi_und_unveraenderte_werte():
    device, port = mouse()
    device.read_settings()
    device.apply("dpi", {"stages": [401, 800, 1600, 3200, 6400, 12800, 99999], "stage_count": 3, "stage": 6})
    settings = device.read_settings()
    assert settings["stages"] == [400, 800, 1600, 3200, 6400, 12800, 26000]
    assert (settings["stage_count"], settings["stage"]) == (3, 2)
    assert port.memory[0x8C8:0x8D6] == port.memory[0x888:0x896]
    port.writes.clear()
    device.apply("rate", settings["rate"])
    assert port.writes == []


def test_akku_und_meldungen():
    device, port = mouse(percent=42)
    device.detect()
    assert device.battery() == rapoo.Battery(42, False)
    port.charging = True
    assert device.battery().charging
    assert rapoo.parse_status(bytes([0xBB, 0, 0, 0, 0, 0, 0])).asleep
    assert rapoo.parse_status(bytes([0xBB, 0, 0, 1, 0, 2, 55])).battery == rapoo.Battery(55, True)
    assert rapoo.parse_status(b"\xbd\0").changed
    assert rapoo.parse_status(b"\x01\0\0\0") is None


def test_erkennt_generation_a_trotz_katalog_b():
    model = rapoo.find_model(REV_B)
    port = RapooSim(generation_b=False)
    device = rapoo.RapooMouse(port, model, sleep=lambda _: None)
    device.detect()
    assert device.dialect is rapoo.GEN_A


def test_verschluckte_rahmen_liefern_nie_alte_daten():
    device, _ = mouse(drop=(1, 3, 4, 7, 8, 12))
    settings = device.read_settings()
    assert settings == mouse()[0].read_settings()


def test_schlafende_maus():
    device, port = mouse()
    port.asleep = True
    with pytest.raises(rapoo.Asleep):
        device.detect()


def test_fremder_speicher_wird_nie_beschrieben():
    device, port = mouse()
    port.memory[0x880] = 0x77
    with pytest.raises(rapoo.RapooError):
        device.read_settings()
    with pytest.raises(rapoo.RapooError):
        device.apply("lift", 3)
    assert port.writes == []


def test_tasten():
    device, port = mouse()
    buttons = device.read_settings()["buttons"]
    buttons["7"] = [2, 0, 1, 6]  # Strg+C
    device.apply("buttons", buttons)
    assert port.writes == [(0x614, bytes([2, 0, 1, 6]))]
    with pytest.raises(rapoo.RapooError, match="Linksklick"):
        device.apply("buttons", {"0": [7, 0, 0, 0]})
    port.writes.clear()
    device.apply("buttons", {"0": [3, 0, 2, 0], "1": [3, 0, 1, 0]})
    assert port.writes == [(0x608, bytes([3, 0, 1, 0])), (0x600, bytes([3, 0, 2, 0]))]  # neuer Linksklick zuerst


def test_n54_tastenkuerzel_und_profile():
    device, port = mouse(VT0_MAX)
    buttons = device.read_settings()["buttons"]
    device.apply("buttons", {**buttons, "7": [2, 0, 1, 6], "8": [2, 0, 0, 0x3E]})
    assert port.memory[0x614:0x618] == bytes([2, 6, 1, 0])
    assert port.memory[0x618:0x61C] == bytes([0x0D, 0x3E, 0, 0])
    assert device.read_settings()["buttons"]["7"] == [2, 0, 1, 6]
    device.apply("profile", 2)
    device.read_settings()
    device.apply("lift", 9)
    assert port.memory[0x600 + 0x800 + 0x284] == 9 and port.memory[0x884] == 1


def test_kabel_schreibt_kabel_abtastrate():
    device, port = mouse(0x4425)
    device.read_settings()
    device.apply("rate", 250)
    assert (port.memory[0x880], port.memory[0x882]) == (0x82, 0x04)
    with pytest.raises(rapoo.RapooError):
        device.apply("rate", 4000)
