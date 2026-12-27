"""Ruhe im Tray: nichts wacht ohne Anlass auf, und trotzdem kommt jede Änderung sofort an."""

import math
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from collections import Counter
from pathlib import Path

import pytest

from desktopmanager.core import demo, hid, hidpp, power, wake, workers
from desktopmanager.core import manager as manager_module
from desktopmanager.core.config import Config, History
from desktopmanager.core.manager import Manager

ROOT = Path(__file__).resolve().parents[1]
MOUSE, KEYBOARD, RAZER = "rapoo-vt0-pro-4k-b", "logitech-g915", "razer-basilisk-v3-pro"


def wait(check, seconds=6):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if result := check():
            return result
        time.sleep(0.005)
    raise AssertionError("Zeit abgelaufen")


def settled(devices):
    """Alle Demo-Geräte sind gelesen"""
    return len(devices) >= 8 and all(d["configurable"] or d["error"] for d in devices)


class Knoten(hid.HidrawPort):
    """Ein nachgebautes Gerät hinter einem echten Dateideskriptor, auf den man wie auf hidraw warten kann"""

    def __init__(self, sim):
        self.sim = sim
        self.near, self.far = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        self._fd = self.near.fileno()

    def _call(self, name, *args):
        result = getattr(self.sim, name)(*args)
        while self.sim.inbox:
            self.far.send(self.sim.inbox.popleft())
        return result

    def close(self):
        self._fd = -1
        self.near.close()


for name in ("write", "set_output", "set_feature", "get_input", "get_feature"):
    setattr(Knoten, name, lambda self, *args, name=name: self._call(name, *args))


@pytest.fixture
def rig(monkeypatch):
    managers, ports, ticks = [], {}, Counter()

    def opened(node):
        ports[node.path] = Knoten(node.port)
        return ports[node.path]

    def counted(kind):
        original = kind.tick

        def tick(self):
            ticks[self.node.path] += 1
            original(self)

        monkeypatch.setattr(kind, "tick", tick)

    from desktopmanager.core.beyer import BeyerWorker
    from desktopmanager.core.panel import PanelWorker

    monkeypatch.setattr(demo.SimNode, "open", opened)
    from desktopmanager.core.corsair import CorsairWorker

    for kind in (workers.RapooWorker, workers.RazerWorker, workers.LogitechWorker, PanelWorker, BeyerWorker, CorsairWorker):
        counted(kind)

    def start(*nodes, **options):
        manager = Manager(Config(), History(), **{"scan": lambda: list(nodes), "system": False, **options})
        managers.append(manager)
        manager.start()

        def ready(device_id):
            return wait(lambda: next((s for s in manager.devices() if s["id"] == device_id and s["configurable"]), None))

        return manager, ready, ports, ticks

    yield start
    for manager in managers:
        manager.stop()


def rest(ticks, seconds=1.0):
    """Wie oft in dieser Zeit ein Thread der Geräteschicht aufwacht"""
    time.sleep(0.2)
    before = sum(ticks.values())
    time.sleep(seconds)
    return sum(ticks.values()) - before


def test_im_tray_schlafen_alle_threads(rig):
    manager, _, _, ticks = rig(*demo.demo_nodes(), demo.beyer_node(demo.BeyerSim()))
    wait(lambda: settled(manager.devices()))
    assert rest(ticks) == 0


def test_schlafende_geraete_wecken_niemanden(rig):
    razer, mouse, keyboard = demo.RazerSim(), demo.RapooSim(), demo.G915Sim()
    razer.asleep = mouse.asleep = True
    keyboard.online = False
    manager, _, _, ticks = rig(demo.razer_node(razer), demo.rapoo_node(mouse), *demo.g915_nodes(keyboard))
    wait(lambda: len(manager.devices()) == 3 and len(mouse.frames) > 0 and len(razer.sent) > 0)
    time.sleep(1)
    assert rest(ticks) == 0


def test_auftrag_weckt_sofort(rig):
    messages = []
    manager, ready, _, ticks = rig(demo.razer_node(demo.RazerSim()), message=lambda *m: messages.append(m))
    ready(RAZER)
    assert rest(ticks, 0.3) == 0
    began = time.monotonic()
    manager.submit(RAZER, "brightness", 7)
    wait(lambda: messages)
    assert messages[0] == (RAZER, "brightness", "") and time.monotonic() - began < 1


def test_beenden_weckt_sofort(rig):
    manager, ready, _, _ = rig(*demo.g915_nodes(demo.G915Sim()), demo.razer_node(demo.RazerSim()))
    ready(KEYBOARD), ready(RAZER)
    began = time.monotonic()
    manager.stop()
    assert time.monotonic() - began < 1


def test_meldung_der_maus_kommt_sofort_an(rig):
    port = demo.RapooSim()
    manager, ready, ports, _ = rig(demo.rapoo_node(port))
    ready(MOUSE)
    began = time.monotonic()
    ports["/dev/demo0"].far.send(bytes([0xBB, 0, 0, 1, 0, 1, 41, 0, 0]))
    wait(lambda: manager.devices()[0]["battery"]["percent"] == 41)
    assert time.monotonic() - began < 1


def test_g_taste_waehrend_einer_abfrage_geht_nicht_verloren(rig, monkeypatch):
    """Die Meldung kommt vor der Antwort auf einen Auftrag und liegt dann schon im Kanal, nicht mehr im Knoten."""
    port, pressed = demo.G915Sim(), []
    manager, ready, _, _ = rig(*demo.g915_nodes(port))
    ready(KEYBOARD)
    monkeypatch.setattr(workers.LogitechWorker, "_g_key", lambda self, unit, number: pressed.append(number))
    port.foreign.append(bytes([0x11, 1, port.ORDER.index(hidpp.G_KEYS) + 1, 0, 2]).ljust(20, b"\0"))
    manager.submit(KEYBOARD, "brightness", 40)
    wait(lambda: pressed == [2], 1)


def test_seite_oeffnen_fragt_die_maus_sofort(rig):
    """Der Thread schläft da gerade fünf Minuten lang."""
    port = demo.RazerSim()
    manager, ready, _, ticks = rig(demo.razer_node(port))
    ready(RAZER)
    assert rest(ticks, 0.2) == 0
    port.memory[0x07, 0x03] = b"\x01\x40"
    port.memory[0x04, 0x06] = b"\2" + port.memory[0x04, 0x06][1:]
    began = time.monotonic()
    manager.watched = RAZER
    wait(lambda: manager.devices()[0]["settings"]["stage"] == 1)
    assert time.monotonic() - began < 1


@pytest.mark.parametrize(("device_id", "build"), [
    (RAZER, lambda: [demo.razer_node(demo.RazerSim())]), (KEYBOARD, lambda: demo.g915_nodes(demo.G915Sim()))])
def test_offene_seite_fragt_weiter_aber_nicht_ewig(rig, monkeypatch, device_id, build):
    monkeypatch.setattr(workers, "WATCH_INTERVAL", 0.1)
    monkeypatch.setattr(workers, "WATCH_LIMIT", 1.0)
    nodes = build()
    manager, ready, _, _ = rig(*nodes)
    ready(device_id)
    asked = nodes[0].port.sent if device_id == RAZER else nodes[0].port.calls
    before = len(asked)
    manager.watched = device_id
    counts = []
    for _ in range(2):
        time.sleep(0.35)
        counts.append(len(asked))
    assert before < counts[0] < counts[1]
    time.sleep(0.8)
    idle = len(asked)
    time.sleep(0.4)
    assert len(asked) == idle  # das Fenster steht vergessen offen, das Gerät darf schlafen
    manager.watched = device_id  # wieder nach vorn geholt
    wait(lambda: len(asked) > idle, 1)


@pytest.mark.parametrize(("device_id", "build"), [
    (RAZER, lambda: demo.razer_node(demo.RazerSim())),
    ("steelseries-aerox-3-wireless", lambda: demo.steelseries_node(demo.SteelSeriesSim()))])
def test_mausbewegung_kostet_nichts_und_trennen_faellt_auf(rig, device_id, build):
    node = build()
    manager, ready, ports, ticks = rig(node)
    ready(device_id)
    assert rest(ticks, 0.2) == 0
    port, before = ports[node.path], sum(ticks.values())
    for _ in range(20):
        port.far.send(b"\1\2\3\4\5\6\7\x08")
    time.sleep(0.3)
    assert sum(ticks.values()) == before
    port.sim.gone = True
    port.far.close()
    wait(lambda: not manager.devices(), 1)


def test_schlafende_rapoo_maus_wird_nicht_befragt(rig, monkeypatch):
    monkeypatch.setattr(workers, "BATTERY_INTERVAL", 0.3)
    port = demo.RapooSim()
    manager, ready, ports, _ = rig(demo.rapoo_node(port))
    ready(MOUSE)
    far = ports["/dev/demo0"].far
    port.asleep = True
    far.send(bytes([0xBB, 0, 0, 0, 0, 1, 73, 0, 0]))
    wait(lambda: not manager.devices()[0]["online"])
    asked = len(port.frames)
    time.sleep(0.8)
    assert len(port.frames) == asked and manager.devices()[0]["battery"]["percent"] == 73
    port.asleep = False
    far.send(bytes([0xBB, 0, 0, 1, 0, 1, 72, 0, 0]))
    wait(lambda: manager.devices()[0]["online"] and manager.devices()[0]["battery"]["percent"] == 72, 0.5)
    wait(lambda: len(port.frames) > asked, 1)  # wach wird wieder gefragt


def test_gleiche_meldung_baut_nichts_neu(rig):
    seen = []
    _, ready, ports, _ = rig(demo.rapoo_node(demo.RapooSim()), changed=seen.append)
    ready(MOUSE)
    far = ports["/dev/demo0"].far
    far.send(bytes([0xBB, 0, 0, 1, 0, 1, 60, 0, 0]))
    wait(lambda: seen[-1][0]["battery"]["percent"] == 60)
    count = len(seen)
    for _ in range(5):
        far.send(bytes([0xBB, 0, 0, 1, 0, 1, 60, 0, 0]))
    time.sleep(0.3)
    assert len(seen) == count
    far.send(bytes([0xBB, 0, 0, 1, 0, 1, 59, 0, 0]))
    wait(lambda: seen[-1][0]["battery"]["percent"] == 59, 0.5)


# ---- Ein- und Ausstecken ----

class Kernel(wake.Uevents):
    """Statt Netlink ein Socket, in den der Test schreibt"""

    def __init__(self):
        self.socket, self.far = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        self.socket.setblocking(False)

    def send(self, action="add", subsystem="hidraw", udev=False, more=""):
        head = b"libudev\0\xfe\xed\xca\xfe" + bytes(28) if udev else f"{action}@/devices/x\0".encode()
        self.far.send(head + f"\0ACTION={action}\0DEVPATH=/devices/x\0SUBSYSTEM={subsystem}\0{more}SEQNUM=1\0".encode())


@pytest.fixture
def plugs(rig, monkeypatch):
    kernel, nodes, scans, asked = Kernel(), [], [], []
    monkeypatch.setattr(manager_module, "Uevents", lambda: kernel)
    monkeypatch.setattr(manager_module, "_plugged", list)
    monkeypatch.setattr(manager_module, "SCAN_INTERVAL", 0.4)
    monkeypatch.setattr(power, "kernel_batteries", lambda: asked.append("kernel") or [])
    monkeypatch.setattr(power, "bluetooth_batteries", lambda: asked.append("bluetooth") or [])

    def scan():
        scans.append(time.monotonic())
        return list(nodes)

    manager, ready, _, _ = rig(scan=scan, system=True)
    wait(lambda: scans)
    return manager, ready, kernel, nodes, scans, asked


def test_ohne_anlass_keine_suche(plugs):
    _, _, _, _, scans, asked = plugs
    time.sleep(1)
    assert len(scans) == 1 and asked == ["bluetooth", "kernel"]


def test_einstecken_wirkt_sofort(plugs):
    _, ready, kernel, nodes, scans, _ = plugs
    nodes.append(demo.razer_node(demo.RazerSim()))
    began = time.monotonic()
    kernel.send()
    kernel.send(udev=True)
    ready(RAZER)
    assert scans[1] - began < 1
    wait(lambda: len(scans) == 3)  # einmal nachsehen, dann ist Ruhe
    time.sleep(0.6)
    assert len(scans) == 3


def test_ohne_udev_reicht_die_meldung_des_kernels(plugs):
    _, ready, kernel, nodes, _, _ = plugs
    nodes.append(demo.razer_node(demo.RazerSim()))
    kernel.send()
    ready(RAZER)


def test_fremde_meldungen_stoeren_nicht(plugs):
    _, _, kernel, _, scans, _ = plugs
    kernel.send("change", "block")
    kernel.send("change", "power_supply", more="POWER_SUPPLY_NAME=BAT0\0")  # Akku des Notebooks
    time.sleep(0.5)
    assert len(scans) == 1


def test_neuer_akkustand_vom_kernel(plugs):
    _, _, kernel, _, _, asked = plugs
    time.sleep(0.1)
    kernel.send("change", "power_supply", more="POWER_SUPPLY_SCOPE=Device\0")
    wait(lambda: asked == ["bluetooth", "kernel", "kernel"], 1)


def test_abgestuerzter_worker_kommt_wieder(plugs):
    manager, ready, _, nodes, _, _ = plugs
    nodes.append(demo.razer_node(demo.RazerSim()))
    manager.rescan()
    ready(RAZER)
    time.sleep(0.6)
    worker = next(iter(manager.workers.values()))
    worker.port.far.close()
    wait(lambda: manager.workers and next(iter(manager.workers.values())) is not worker, 2)
    ready(RAZER)


def test_gescheiterte_suche_dreht_nicht_durch(plugs, monkeypatch, caplog):
    manager, _, _, _, scans, _ = plugs
    monkeypatch.setattr(manager, "scan_nodes", lambda: scans.append(0) or 1 / 0)
    manager.rescan()
    time.sleep(1)
    assert 2 <= len(scans) <= 5


def test_stummer_kernel_wird_ersetzt(rig, monkeypatch):
    """In manchen Containern kommen keine Meldungen an, dann wird wieder nach neuen Knoten gesehen."""
    there = []
    monkeypatch.setattr(manager_module, "Uevents", Kernel)
    monkeypatch.setattr(manager_module, "_plugged", lambda: list(there))
    monkeypatch.setattr(manager_module, "QUIET_INTERVAL", 0.3)
    monkeypatch.setattr(power, "kernel_batteries", list)
    monkeypatch.setattr(power, "bluetooth_batteries", list)
    manager, _, _, _ = rig(system=True)
    wait(lambda: manager.uevents)
    there.append("hidraw7")
    wait(lambda: manager.uevents is None, 2)


def test_bluetooth_wird_nach_dem_verbinden_oefter_gefragt():
    manager = Manager(Config(), History(), scan=list)
    now = time.monotonic()
    manager._last_system = now
    assert manager._system_due() == now + 300
    manager.watched = "*"
    assert manager._system_due() == now + 30
    manager.watched = ""
    manager._heard({"bluetooth": 0.05})
    assert 4 < manager._system_due() - time.monotonic() <= 5


def test_ohne_bluetooth_verbindung_kein_busctl(tmp_path, monkeypatch):
    started = []
    monkeypatch.setattr(subprocess, "run", lambda *args, **_: started.append(args) or subprocess.CompletedProcess([], 0, "{}"))
    monkeypatch.setattr(power, "parse_bluez", lambda reply: ["Akku"])
    (tmp_path / "hci0").mkdir()
    assert power.bluetooth_batteries(tmp_path) == [] and not started
    (tmp_path / "hci0:12").mkdir()
    assert power.bluetooth_batteries(tmp_path) == ["Akku"] and len(started) == 1


def test_wecken_vor_dem_schlafen_geht_nicht_verloren():
    bell = wake.Wake()
    assert not bell.wait(-math.inf)  # längst fällig
    bell.set()
    assert bell.wait(math.inf)
    assert not bell.wait(0)
    threading.Timer(0.05, bell.set).start()
    began = time.monotonic()
    assert bell.wait(5) and time.monotonic() - began < 1


def test_echte_meldungen_lassen_sich_abonnieren():
    try:
        events = wake.Uevents()
    except OSError:
        pytest.skip("kein Netlink")
    assert isinstance(events.read(), dict)


# ---- Fenster ----

def test_start_im_tray_laedt_weder_qt_quick_noch_netz():
    code = ("import sys, desktopmanager.app, desktopmanager.backend, desktopmanager.updates, desktopmanager.tray, desktopmanager.window\n"
            "print([m for m in sys.modules if m.endswith(('.QtQml', '.QtQuick')) or m in ('ssl', 'urllib.request')"
            " or 'rivalcfg' in m])")
    run = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
    assert run.stdout.strip() == "[]"


@pytest.fixture
def window(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("QT_QUICK_BACKEND", "software")
    qt = pytest.importorskip("desktopmanager.qt")
    from desktopmanager.app import _manager
    from desktopmanager.backend import Backend
    from desktopmanager.depot import Depot
    from desktopmanager.displays import Displays
    from desktopmanager.games import GamesBridge
    from desktopmanager.keycheck import KeyCheck
    from desktopmanager.padlive import PadLive
    from desktopmanager.rescue import Rescue
    from desktopmanager.studio import StudioBridge
    from desktopmanager.updates import Updates
    from desktopmanager.window import Window

    application = qt.QtWidgets.QApplication.instance() or qt.QtWidgets.QApplication(["test"])
    messages = []
    qt.QtCore.qInstallMessageHandler(lambda kind, context, text: messages.append(text))
    backend = Backend(_manager(True), demo=True)
    updates = Updates(backend, fwupd=demo.DemoFwupd(), app=demo.DemoSource)
    rescue = Rescue(updates)
    window = Window(backend=backend, updates=updates, rescue=rescue, depot=Depot(updates, rescue), keycheck=KeyCheck(backend), padlive=PadLive(backend),
                    studio=StudioBridge(backend), displays=Displays(backend), games=GamesBridge(backend))
    backend.manager.start()

    def spin(check):
        def step():
            application.processEvents()
            return check()

        return wait(step, 8)

    spin(lambda: settled(backend.devices))
    yield window, backend, spin
    window.unload()
    backend.manager.changed = lambda devices: None
    backend.manager.message = lambda *_: None
    backend.manager.stop()
    qt.QtCore.qInstallMessageHandler(None)
    assert [m for m in messages if "qml" in m.lower() and "propagateSizeHints" not in m] == []


def test_fenster_kommt_nach_dem_entladen_genauso_wieder(window):
    window, backend, spin = window
    seen = []
    window.visibleChanged.connect(lambda: seen.append(window.isVisible()))
    assert window.window is None and not window.isVisible() and backend.manager.watched == ""
    window.show(RAZER)
    assert window.isVisible() and window.window.property("deviceId") == RAZER
    spin(lambda: backend.manager.watched == RAZER)
    page = window.window.property("page")
    window.window.setProperty("width", 1111)
    window.window.close()
    spin(lambda: backend.manager.watched == "")
    assert window.window is not None  # wer gleich wieder öffnet, wartet nicht
    window.unload()
    assert window.engine is None and window.window is None and not window.isVisible()
    window.show()
    assert (window.window.property("deviceId"), window.window.property("page")) == (RAZER, page)
    assert window.window.property("width") == 1111 and window.window.property("current") is not None
    spin(lambda: backend.manager.watched == RAZER)
    window.window.close()
    window.unload()
    window.show(MOUSE)  # aus dem Tray gewählt
    assert window.window.property("deviceId") == MOUSE
    assert seen == [True, False, True, False, True]


def test_zugemachtes_fenster_wird_nach_einer_weile_entladen(window, monkeypatch):
    from desktopmanager import window as window_module

    window, _, spin = window
    monkeypatch.setattr(window_module, "KEEP", 200)
    window.show()
    window.window.close()
    window.show()  # rechtzeitig zurück
    end = time.monotonic() + 0.4
    spin(lambda: time.monotonic() > end)
    assert window.isVisible()
    window.window.close()
    spin(lambda: window.window is None)


def test_strg_c_beendet_die_ruhende_app(tmp_path):
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software", "XDG_DATA_HOME": str(tmp_path)}
    run = subprocess.Popen([sys.executable, "-m", "desktopmanager", "--demo"], cwd=ROOT, env=env)
    time.sleep(2.5)
    began = time.monotonic()
    run.send_signal(signal.SIGINT)
    assert run.wait(10) == 0 and time.monotonic() - began < 2
