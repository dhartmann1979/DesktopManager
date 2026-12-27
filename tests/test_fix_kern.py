"""Fehler im Kern: Threads, Verbindungswechsel, kaputte oder volle Ablage, Start und Ende."""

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

from desktopmanager.core import config, hidpp, power
from desktopmanager.core import manager as manager_module
from desktopmanager.core.config import Config, History, autostart_file
from desktopmanager.core.demo import (
    RapooSim,
    RazerSim,
    SteelSeriesSim,
    hidpp_node,
    mx_master,
    rapoo_node,
    razer_node,
    steelseries_node,
)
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


# ---- Aufträge und getrennte Geräte ----

def test_auftraege_beim_ausstecken_werden_abgemeldet(rig):
    """Sonst zeigt die Oberfläche den nie übernommenen Wert für immer an."""
    rig.ready(MOUSE)
    rig.nodes = rig.nodes[1:]
    rig.mouse.gone = True
    worker = next(w for w, s in rig.manager.states.items() if MOUSE in s)
    worker.submit(MOUSE, "sleep", 25)
    worker.submit(MOUSE, "lift", 3)
    wait(lambda: not worker.is_alive())
    worker.submit(MOUSE, "angle", 5)  # der Auftrag war schon unterwegs, als der Thread endete
    for key in ("sleep", "lift", "angle"):
        assert answers(rig, MOUSE, key) == ["Das Gerät ist nicht verbunden."]


def test_g_taste_ohne_befehl_wirft_die_tastatur_nicht_raus(rig):
    rig.ready(KEYBOARD)
    assert rig.send(KEYBOARD, "g_keys", {"enabled": True, "layer": 0, "map": {"0": {"1": {"type": "command", "command": ""}}}}) == ""
    worker = next(w for w, s in rig.manager.states.items() if KEYBOARD in s)
    rig.messages.clear()
    rig.keyboard.push(hidpp.G_KEYS, 0, b"\1\0\0\0")
    wait(lambda: rig.messages)
    assert "Programm" in rig.messages[0][2]
    time.sleep(0.2)
    assert worker.is_alive()


def test_g_taste_dpi_nimmt_die_wache_maus(rig):
    """Die Rapoo steht in der Liste vorn, liegt aber ausgeschaltet daneben."""
    razer = RazerSim()
    rig.ready(MOUSE)
    rig.mouse.asleep = True
    rig.nodes.append(razer_node(razer))
    rig.ready(RAZER)
    wait(lambda: not rig.state(MOUSE)["online"])
    before = rig.state(RAZER)["settings"]["stage"]
    rig.manager.trigger(KEYBOARD, {"type": "dpi"})
    wait(lambda: rig.state(RAZER)["settings"]["stage"] == (before + 1) % 3)


@pytest.mark.parametrize("pid", [0x00AA, 0x00AB, 0x0099, 0x00A3, 0x00AF, 0x00B0, 0x00DA, 0x011B, 0x027A])
def test_licht_umschalten_bei_razer_kommt_zurueck(pid):
    """Mit und ohne den Effekt „aus“ im Gerät, und auch dann, wenn eine Zone ihre eigene Wahl hat"""
    razer = RazerSim(pid)
    rig = Rig()
    rig.nodes = [razer_node(razer)]
    rig.manager.start()
    dark = lambda: next(d["settings"]["dark"] for d in rig.manager.devices())
    level = lambda: razer.memory[0x0E, 0x04][1] if pid == 0x027A else razer.memory[0x03, 0x03][2]
    try:
        wait(lambda: rig.manager.devices() and rig.manager.devices()[0]["online"])
        state = rig.manager.devices()[0]
        zones = {zone["key"]: {"effect": "static", "color": "#ff0000"} for zone in state["caps"]["zones"][:1]}
        rig.manager.submit(state["id"], "lighting", {"source": "app", "effect": "static", "zones": zones})
        rig.manager.submit(state["id"], "brightness", 120)
        wait(lambda: level() == 120)
        assert state["caps"]["switch"] and not dark()
        for _ in range(2):
            razer.sent.clear()
            rig.manager.toggle_light(state["id"])
            wait(dark)
            assert level() == 0
            effects = [r for r in razer.sent if (r[6], r[7]) == (0x0F, 0x02)]
            assert all(r[10] == 0 for r in effects)  # keine Zone bekommt noch eine Farbe
            rig.manager.toggle_light(state["id"])
            wait(lambda: not dark())
            assert level() == 120
            assert rig.manager.devices()[0]["settings"]["lighting"]["zones"] == zones
        rig.manager.toggle_light(state["id"])
        wait(dark)
        rig.manager.submit(state["id"], "lighting", {"source": "app", "effect": "static"})  # wer einen Effekt wählt, will ihn sehen
        wait(lambda: not dark())
        assert level() == 120
    finally:
        rig.manager.stop()


def test_licht_einschalten_nach_alter_fassung_und_dunklem_regler():
    razer = RazerSim()
    rig = Rig()
    rig.nodes = [razer_node(razer)]
    rig.manager.config.device(RAZER)["lighting"] = {"source": "app", "effect": "off", "before_off": {"source": "app", "effect": "wave"}}
    rig.manager.start()
    try:
        rig.ready(RAZER)
        assert rig.state(RAZER)["settings"]["dark"]
        rig.send(RAZER, "brightness", 0)
        rig.manager.toggle_light(RAZER)
        wait(lambda: not rig.state(RAZER)["settings"]["dark"])
        assert rig.state(RAZER)["settings"]["lighting"]["effect"] == "wave" and rig.state(RAZER)["settings"]["brightness"] == 255
    finally:
        rig.manager.stop()


# ---- Verbindungen ----

def test_nie_zwei_threads_an_einem_empfaenger(rig):
    """Meldet sich ein weiteres Gerät am Empfänger, startet der Thread neu. Der alte gibt vorher das Licht ab."""
    rig.ready(KEYBOARD)
    rig.send(KEYBOARD, "lighting", {"source": "app", "effect": "static", "color": "#00ff00"})
    old = next(w for w, s in rig.manager.states.items() if KEYBOARD in s)
    finish, gate = old.finish, threading.Event()
    old.finish = lambda: (gate.wait(1), finish())  # der alte Thread hängt noch in einer Antwort des Geräts
    child = rig.nodes[2]
    rig.nodes.append(type(child)(child.path + "2", 3, child.vid, 0x4099, "Logitech Maus", "demo/input2:2",
                                 sysfs=child.sysfs.replace("0002", "0003"), collections=child.collections, port=child.port))
    rig.manager.rescan()
    wait(lambda: old not in rig.manager.states)
    wait(lambda: any(w.node.path == old.node.path and w is not old and w.port for w in rig.manager.workers.values()))
    assert not old.is_alive()
    rig.ready(KEYBOARD)
    wait(lambda: not old.is_alive())
    time.sleep(0.2)
    assert rig.keyboard.host_mode and rig.keyboard.controlled


def test_aenderung_am_kabel_gilt_danach_auch_am_funk(rig):
    """Maus am Kabel umgestellt und abgezogen: Am Empfänger erscheint der neue Stand, nicht der vor dem Kabel."""
    rig.ready(MOUSE)
    cable = RapooSim()
    cable.memory = rig.mouse.memory  # dieselbe Maus
    node = rapoo_node(cable, pid=0x4425, path="/dev/demo9")
    rig.nodes.append(node)
    rig.manager.rescan()
    wait(lambda: (s := rig.state(MOUSE))["link"] == "cable" and s["configurable"])
    assert rig.send(MOUSE, "sleep", 25) == ""
    rig.nodes.remove(node)
    cable.gone = True
    wait(lambda: rig.state(MOUSE)["link"] == "radio")
    wait(lambda: rig.state(MOUSE)["settings"]["sleep"] == 25, 3)


def test_panel_uebernimmt_aenderung_von_der_anderen_verbindung():
    rig = Rig()
    radio, cable = SteelSeriesSim(0x1838), SteelSeriesSim(0x183A)
    rig.nodes = [steelseries_node(radio)]
    rig.manager.start()
    try:
        rig.ready(AEROX)
        node = steelseries_node(cable, "/dev/demo9")
        rig.nodes = [*rig.nodes, node]
        rig.manager.rescan()
        wait(lambda: (s := rig.state(AEROX))["link"] == "cable" and s["configurable"])
        assert rig.send(AEROX, "stages", [400, 900]) == ""
        rig.nodes = rig.nodes[:1]
        cable.gone = True
        rig.manager.rescan()
        wait(lambda: rig.state(AEROX)["link"] == "radio")
        wait(lambda: rig.state(AEROX)["settings"]["stages"] == [400, 900], 3)
    finally:
        rig.manager.stop()


def test_abgezogenes_geraet_bleibt_nicht_als_systemakku_stehen(monkeypatch):
    rig = Rig()
    rig.manager.use_system = True
    found = [power.SystemBattery("hidpp_battery_0", "G915", "logitech", "keyboard", 60, False, False, 0x407C)]
    monkeypatch.setattr(power, "kernel_batteries", lambda: list(found))
    monkeypatch.setattr(power, "bluetooth_batteries", list)
    rig.manager.start()
    try:
        assert rig.ready(KEYBOARD)["battery"]["percent"] == 60
        found.clear()
        rig.nodes = rig.nodes[:1]
        rig.keyboard.gone = True
        wait(lambda: rig.state(KEYBOARD) is None)
    finally:
        rig.manager.stop()


def test_nach_dem_ruhezustand_gelten_die_einstellungen_wieder(rig, monkeypatch):
    """Am Kabel meldet sich die Tastatur nach dem Aufwachen nicht neu, hat aber Licht und G-Tasten vergessen."""
    rig.ready(KEYBOARD)
    rig.send(KEYBOARD, "lighting", {"source": "app", "effect": "static", "color": "#00ff00"})
    rig.send(KEYBOARD, "g_keys", {"enabled": True, "layer": 0, "map": {}})
    rig.keyboard.host_mode = rig.keyboard.controlled = rig.keyboard.diverted = False
    rig.keyboard.zones.clear()
    clock = time.clock_gettime
    monkeypatch.setattr(time, "clock_gettime", lambda which: clock(which) + (3600 if which == time.CLOCK_BOOTTIME else 0))
    rig.manager.rescan()
    wait(lambda: rig.keyboard.diverted and rig.keyboard.host_mode and rig.keyboard.zones.get(0, b"")[:4] == b"\x01\x00\xff\x00")


def test_firmware_update_beginnt_waehrend_ein_geraet_dazukommt(rig, monkeypatch):
    """Der frisch gefundene Knoten darf dem Update nicht mehr dazwischenfunken."""
    rig.ready(KEYBOARD)
    create, holding = manager_module.create_worker, []

    def slow(manager, node, nodes):
        worker = create(manager, node, nodes)
        if node.path == "/dev/demo3":
            thread = threading.Thread(target=manager.hold, args=(node.vid,))
            thread.start()
            holding.append(thread)
            wait(lambda: manager._held)
        return worker

    monkeypatch.setattr(manager_module, "create_worker", slow)
    office = mx_master()
    rig.nodes.append(hidpp_node(office, hidpp.BOLT, "/dev/demo3", "Logitech USB Receiver"))
    rig.manager.rescan()
    wait(lambda: holding)
    holding[0].join(5)
    time.sleep(0.3)
    assert not [w for w in rig.manager.workers.values() if w.node.vid == 0x046D]
    assert office.calls == []


# ---- Ablage ----

def test_voller_datentraeger_laesst_die_geraete_da(voll):
    rig = Rig()
    rig.manager.start()
    try:
        rig.ready(MOUSE), rig.ready(KEYBOARD)
        worker = next(w for w, s in rig.manager.states.items() if MOUSE in s)
        rig.mouse.percent = 71
        rig.mouse.next_push = 0
        wait(lambda: rig.state(MOUSE)["battery"]["percent"] == 71)
        assert worker.is_alive()
    finally:
        rig.manager.stop()


def test_voller_datentraeger_wird_einmal_gemeldet(rig, voll):
    rig.ready(MOUSE)
    for minutes in (25, 26):
        rig.manager.submit(MOUSE, "sleep", minutes)
        wait(lambda minutes=minutes: rig.state(MOUSE)["settings"]["sleep"] == minutes)
    rig.manager.save()
    assert [m[2] for m in rig.messages if "nicht gespeichert" in m[2]] == ["Einstellungen nicht gespeichert: Kein Platz"]


@pytest.mark.parametrize("text", [
    "[]", "null", '"n8"', '{"devices": null, "presets": [], "aliases": 3}', '{"theme": null, "tray": "ring"}',
    '{"warn": {"enabled": true, "percent": "15"}}', '{"presets": {"x": null, "y": {"a": 1}}, "devices": {"x": []}}',
])
def test_gueltiges_json_mit_falschem_aufbau(text):
    path = Config().path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    data = Config().data
    assert data["theme"] == "tafkardarso" and data["tray"]["per_device"] is True and data["warn"]["percent"] == 15
    assert not any(data[key] for key in ("devices", "aliases")) and not any(data["presets"].values())


def test_richtige_werte_neben_falschen_bleiben():
    path = Config().path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{"theme": "daylight", "tray": 1, "warn": {"percent": 20}, "neu": [1], "devices": {"a": {"direct": true}, "b": 1}}')
    data = Config().data
    assert (data["theme"], data["warn"], data["neu"]) == ("daylight", {"enabled": True, "percent": 20}, [1])
    assert data["devices"] == {"a": {"direct": True}}


def test_schreibgeschuetztes_zuhause_startet_trotzdem(eigenes_zuhause, monkeypatch):
    old = eigenes_zuhause / "config/rapoodesktop"
    old.mkdir(parents=True)
    (old / "config.json").write_text("{kaputt")
    (eigenes_zuhause / "config/autostart").mkdir()
    autostart_file("rapoodesktop").write_text("x")

    def refuse(*args, **kwargs):
        raise OSError(30, "Read-only file system")

    monkeypatch.setattr(config.shutil, "copytree", refuse)
    monkeypatch.setattr(Path, "unlink", refuse)
    monkeypatch.setattr(Path, "replace", refuse)
    monkeypatch.setattr(Path, "mkdir", refuse)
    assert Config().data["theme"] == "tafkardarso"  # ohne Umzug
    Path.write_text(old / "config.json", "{}")
    monkeypatch.setattr(config, "APP_ID", "rapoodesktop")  # Ordner vorhanden, alter Autostart nicht löschbar
    assert Config().data["theme"] == "tafkardarso"
    Path.write_text(old / "config.json", "{kaputt")
    assert Config().data["theme"] == "tafkardarso"


@pytest.mark.parametrize("text", ["null", "{}", '[1, 2]', '[[1700000000, 80]]', '[["a", "b", "c"]]'])
def test_akkuverlauf_mit_falschem_aufbau(text):
    history = History()
    history.folder.mkdir(parents=True)
    (history.folder / "akku-x.json").write_text(text)
    history.add("x", 70, False)
    assert [p[1:] for p in history.points("x")] == [[70, False]] and history.hours_left("x") is None


def test_akkuverlauf_nach_falscher_uhrzeit():
    """Windows stellt die Uhr des Rechners auf Ortszeit: Bis zur Zeitabfrage geht Linux zwei Stunden vor."""
    history, now = History(), time.time() - 6 * 3600
    history.add("x", 60, True, now - 3600)
    history.add("x", 100, False, now + 2 * 3600)
    for hour, percent in ((0, 99), (1, 97), (3, 94)):
        history.add("x", percent, False, now + hour * 3600)
    times = [p[0] for p in history.points("x")]
    assert times == sorted(times)
    assert history.hours_left("x") == pytest.approx(94 * 3 / 5, abs=0.5)


def test_leere_uhr_loescht_den_verlauf_nicht():
    """Ohne Pufferbatterie startet der Rechner Jahre zurück und stellt sich erst später."""
    history, now = History(), time.time()
    history.add("x", 80, False, now - 7200)
    history.add("x", 78, False, now - 3600)
    history.add("x", 77, False, now - 5 * 365 * 86400)
    history.add("x", 76, False, now)
    assert [p[1] for p in history.points("x")] == [80, 78, 76]


# ---- Oberfläche, Start und Ende ----

def test_dpi_einer_logitech_maus_in_der_oberflaeche():
    """Dort ist „dpi“ eine Zahl. Die Ausnahme beim Vorzeigen des neuen Werts hat die App beendet."""
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    pytest.importorskip("desktopmanager.qt")
    from desktopmanager.backend import Backend

    manager = Manager(Config(), History(), scan=list, system=False)
    backend = Backend(manager)
    base = {"name": "Maus", "kind": "mouse", "link": "radio", "access": True, "configurable": True}
    backend._take([base | {"id": OFFICE, "battery": None, "settings": {"dpi": 1000}}])
    manager.submit = lambda *_, **__: None
    backend.set(OFFICE, "dpi", "1600")
    assert backend.devices[0]["settings"] == {"dpi": 1600}
    backend._take([base | {"id": MOUSE, "battery": None, "settings": {"stage": 0}}])
    backend.set(MOUSE, "dpi", '{"stages": [800], "stage": 0}')
    assert backend.devices[0]["settings"] == {"stages": [800], "stage": 0}


def test_start_waehrend_die_alte_app_noch_endet():
    """Wer beendet und gleich wieder startet, bekam gar kein Fenster: Der zweite Start meldete sich bei der sterbenden App."""
    pytest.importorskip("desktopmanager.qt")
    from desktopmanager.qt import QtNetwork

    folder = tempfile.mkdtemp(prefix="dm-")  # kurzer Pfad, Sockets erlauben nur 107 Zeichen
    code = ("import sys, time; from desktopmanager import app; from desktopmanager.core.manager import Manager\n"
            "stop = Manager.stop\n"
            "Manager.stop = lambda self: (print('endet', flush=True), time.sleep(3), stop(self))\n"
            "start = Manager.start\n"
            "Manager.start = lambda self: (start(self), print('bereit', flush=True))\n"
            "sys.argv = ['desktopmanager', '--demo']; sys.exit(app.main())")
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software", "TMPDIR": folder,
           "PYTHONPATH": str(Path(__file__).resolve().parents[1])}
    process = subprocess.Popen([sys.executable, "-c", code], env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)

    def reachable():
        socket = QtNetwork.QLocalSocket()
        socket.connectToServer(f"{folder}/desktopmanager-{os.getuid()}-demo")
        return socket.waitForConnected(300)

    try:
        assert process.stdout.readline() == "bereit\n"
        time.sleep(0.3)
        assert reachable()
        process.send_signal(signal.SIGTERM)
        assert process.stdout.readline() == "endet\n"
        assert not reachable()
    finally:
        process.kill()
        process.wait()
        shutil.rmtree(folder)


def test_neue_vorgabe_loest_nur_die_alte_ab():
    path = Config().path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{"theme": "n8"}')  # nie selbst gewählt, das war die Vorgabe
    found = Config()
    assert found.data["theme"] == "tafkardarso"
    found.data["theme"] = "n8"  # jetzt bewusst gewählt
    found.save()
    assert Config().data["theme"] == "n8"
    path.write_text('{"theme": "ocean"}')
    assert Config().data["theme"] == "ocean"
