"""Installation, App-Updates, Firmware und Tray: Fälle, die im Alltag schiefgingen."""

import http.client
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_QUICK_BACKEND"] = "software"
qt = pytest.importorskip("desktopmanager.qt")

from desktopmanager import tray as tray_module
from desktopmanager.core import actions, firmware, update
from desktopmanager.core.demo import DemoFwupd, DemoSource
from desktopmanager.tray import Tray, battery_text
from desktopmanager.updates import Updates

QtCore, QtGui, QtWidgets = qt.QtCore, qt.QtGui, qt.QtWidgets
ROOT = Path(__file__).resolve().parents[1]


def wait(check, seconds=8):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if application := QtCore.QCoreApplication.instance():
            application.processEvents()
        if check():
            return True
        time.sleep(0.02)
    return False


# ---- Installation ----

@pytest.fixture
def home(tmp_path):
    """Benutzer mit Leerzeichen im Pfad. install.sh lehnt root ab, in Containern sind Tests oft root."""
    tools = tmp_path / "tools"
    tools.mkdir()
    tool(tools, "id", "echo 1000")
    base = tmp_path / "Mein Zuhause"
    base.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith("XDG_") and k != "PYTHONPATH"}
    env |= {"HOME": str(base), "PATH": f"{tools}:{Path(sys.executable).parent}:{os.environ['PATH']}"}
    return base, env, tools


def tool(folder, name, script):
    (folder / name).write_text(f"#!/bin/sh\n{script}\n")
    (folder / name).chmod(0o755)


def install(env, *args, source=ROOT):
    return subprocess.run(["sh", str(source / "install.sh"), *args], env=env, capture_output=True, text=True, check=False)


def test_start_aus_dem_entpackten_ordner_nimmt_die_installierte_app(home, tmp_path):
    base, env, _ = home
    assert install(env).returncode == 0
    package = tmp_path / "entpackt/desktopmanager"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("")
    (package / "__main__.py").write_text("print('falsche App')")
    run = subprocess.run([str(base / ".local/bin/desktopmanager"), "--version"], cwd=package.parent, env=env,
                         capture_output=True, text=True, check=False)
    assert run.stdout.startswith("DesktopManager "), run.stdout + run.stderr


def test_programme_der_g_tasten_starten_im_eigenen_ordner(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(actions.subprocess, "Popen", lambda command, **options: seen.update(options))
    actions.run_command("true")
    assert seen["cwd"] == tmp_path


def test_abgebrochene_installation_laesst_die_alte_app_stehen(home):
    base, env, tools = home
    assert install(env).returncode == 0
    installed = base / ".local/share/desktopmanager/desktopmanager"
    # Der letzte Schritt des Tauschs misslingt, etwa weil die Platte voll ist
    real = shutil.which("mv")
    tool(tools, "mv", f'case "$1" in */alt) ;; */neu*/desktopmanager) exit 1;; esac\nexec {real} "$@"')
    assert install(env).returncode != 0
    assert (installed / "__main__.py").exists()
    assert [p.name for p in installed.parent.iterdir()] == ["desktopmanager"]


def test_fremde_dateien_in_der_app_zerstoeren_sie_nicht(home):
    """Nach einem Start mit sudo gehört __pycache__ root und lässt sich nicht löschen"""
    base, env, tools = home
    assert install(env).returncode == 0
    installed = base / ".local/share/desktopmanager/desktopmanager"
    (installed / "app.py").write_text("alt")
    real = shutil.which("rm")
    tool(tools, "rm", 'for last; do :; done\ncase "$last" in\n  */desktopmanager/desktopmanager) '
                      f'{real} "$last/__main__.py"; exit 1;;\n  */neu.??????) exit 1;;\nesac\nexec {real} "$@"')
    install(env)
    assert (installed / "__main__.py").exists() and (installed / "app.py").read_text() != "alt"


def test_umstieg_von_rapoodesktop_erst_nach_erfolg(home):
    base, env, tools = home
    old = base / ".local/share/rapoodesktop/rapoodesktop"
    old.mkdir(parents=True)
    tool(tools, "cp", "exit 1")
    assert install(env).returncode != 0 and old.exists()
    (tools / "cp").unlink()
    assert install(env).returncode == 0 and not old.exists()


def test_entfernen_raeumt_auch_den_alten_autostart_auf(home):
    base, env, _ = home
    env["XDG_CONFIG_HOME"] = str(base / "Meine Konfig")
    start = base / "Meine Konfig/autostart/rapoodesktop.desktop"
    start.parent.mkdir(parents=True)
    start.write_text("alt")
    assert install(env).returncode == 0 and start.exists()  # die App übernimmt ihn beim ersten Start
    run = install(env, "--uninstall")
    assert run.returncode == 0 and not start.exists() and "Meine Konfig/desktopmanager" in run.stdout
    assert not [p for p in base.rglob("*desktopmanager*")]


def test_entfernen_trotz_fremder_dateien(home):
    base, env, tools = home
    assert install(env).returncode == 0
    tool(tools, "rm", f'case "$*" in *share/desktopmanager/desktopmanager*) exit 1;; esac\nexec {shutil.which("rm")} "$@"')
    run = install(env, "--uninstall")
    assert not (base / ".local/bin/desktopmanager").exists() and "sudo rm -rf" in run.stderr


def test_installation_nennt_den_weg_ohne_path(home):
    base, env, _ = home
    assert f"{base}/.local/bin/desktopmanager" in install(env).stdout
    env["PATH"] += f":{base}/.local/bin"
    assert f"{base}/.local/bin/desktopmanager" not in install(env).stdout


# ---- App-Updates ----

def source_tree(tmp_path):
    source = tmp_path / "neu/desktopmanager-99.0"
    shutil.copytree(ROOT / "desktopmanager", source / "desktopmanager", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(ROOT / "install.sh", source)
    init = source / "desktopmanager/__init__.py"
    init.write_text(re.sub(r'__version__ = "[^"]*"', '__version__ = "99.0"', init.read_text()))
    return source


def test_version_mit_kaputter_oberflaeche_wird_verworfen(tmp_path):
    source = source_tree(tmp_path)
    update._probe(source, "99.0")
    (source / "desktopmanager/qml/Main.qml").write_text("import FehltHier 9.9\nItem {}\n")
    with pytest.raises(update.UpdateError, match="startet nicht"):
        update._probe(source, "99.0")


def test_abgerissene_verbindung(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))

    def torn(*_):
        raise http.client.IncompleteRead(b"")

    monkeypatch.setattr(update, "_get", torn)
    with pytest.raises(update.UpdateError, match="nicht erreichbar"):
        update.latest()
    with pytest.raises(update.UpdateError, match="nicht laden"):
        update.fetch(update.Release("99.0", "", "", ""))
    assert not update._staged().exists()


class FakeManager:
    def receivers(self):
        return []


class FakeBackend(QtCore.QObject):
    devicesChanged = qt.Signal()
    appChanged = qt.Signal()
    openRequested = qt.Signal(str)
    quitRequested = qt.Signal()

    def __init__(self, devices=()):
        super().__init__()
        self.panels = set()
        self.manager, self.devices, self.calls = FakeManager(), list(devices), []
        self.app = {"updates": "auto", "tray": {"style": "number", "per_device": True, "order": [], "hidden": [], "limit": 0}, "warn": {"enabled": True, "percent": 15}}

    def submit(self, *call):
        self.calls.append(call)

    def toggleLight(self, device_id):
        self.calls.append(device_id)


class Source(DemoSource):
    """GitHub mit einer neuen Version"""

    problem = ""

    def latest(self):
        if self.problem:
            raise update.UpdateError(self.problem)
        return update.Release("99.0", "Neu", "", "")

    def fetch(self, release):
        raise update.UpdateError("Die neue Version startet nicht. Sie wurde verworfen.")


@pytest.fixture(scope="module")
def application():
    yield QtWidgets.QApplication.instance() or QtWidgets.QApplication(["test"])


@pytest.fixture
def updates(application):
    service = Updates(FakeBackend(), fwupd=DemoFwupd(), app=Source())
    service.seen = []
    service.toast.connect(lambda text, failed: service.seen.append(text))
    return service


def daily(service):
    service._daily()
    assert wait(lambda: not service.state)


@pytest.mark.parametrize("setting", ["notify", "auto"])
def test_dieselbe_meldung_kommt_nicht_jeden_tag(updates, setting):
    updates.backend.app["updates"] = setting
    for _ in range(3):
        daily(updates)
    assert len(updates.seen) == 1 and "99.0" in updates.seen[0]
    updates.checkApp()  # wer selbst sucht, bekommt immer eine Antwort
    assert wait(lambda: not updates.state) and len(updates.seen) == 2


def test_ohne_netz_bei_der_anmeldung_sucht_die_app_bald_noch_einmal(updates):
    updates.start()
    updates.backend.app["updates"], updates.source.problem = "notify", "GitHub ist gerade nicht erreichbar."
    daily(updates)
    assert updates._timer.interval() <= 3600 * 1000 and updates.seen == []
    updates.source.problem = ""
    daily(updates)
    assert updates._timer.interval() == 24 * 3600 * 1000 and len(updates.seen) == 1


# ---- Firmware ----

def test_firmware_findet_geraete_auch_ohne_die_angaben_fuer_root(monkeypatch):
    """fwupd nennt InstanceIds nur root und vertrauten Benutzern. Alle anderen bekommen nur die GUIDs."""

    def device(name, letter, instance):
        return {"Name": name, "DeviceId": letter * 40, "VendorIds": ["HIDRAW:0x046D"], "Version": "2", "Flags": ["updatable"],
                "Guid": [str(uuid.uuid5(uuid.NAMESPACE_DNS, instance))]}

    known = {"Devices": [device("Bolt Receiver", "a", "HIDRAW\\VEN_046D&DEV_C548"),
                         device("M650", "b", "HIDRAW\\VEN_046D&MOD_B02A00000000")]}
    monkeypatch.setattr(firmware.Fwupd, "_json", lambda self, *args: known if args[0] == "get-devices" else {})
    ours = {"vendor": "logitech", "firmware": "1", "kind": "mouse"}
    rows = firmware.rows([{**ours, "id": "m", "name": "M650", "usb": "046d:b02a"}, {**ours, "id": "g", "name": "G915", "usb": "046d:407c"}],
                         [{**ours, "name": "Bolt", "usb": "046d:c548"}], firmware.Fwupd().devices(), usable=True)
    assert {r["name"]: r["state"] for r in rows} == {"M650": "current", "Bolt": "current", "G915": "elsewhere"}
    assert len(rows) == 3


# ---- Tray ----

def test_voller_akku_am_kabel():
    def text(percent, charging, full):
        return battery_text(device(battery={"percent": percent, "charging": charging, "full": full}))

    assert text(90, True, False) == "90 % · lädt"
    assert text(100, True, True) == "100 % · voll, am Ladekabel"
    assert text(100, False, False) == "100 %"

    def cable(plugged, since=None):  # nur Geräte, die das Kabel sicher erkennen
        return battery_text(device(battery={"percent": 90, "charging": plugged, "full": False, "cable": plugged, "cable_since": since}))

    assert cable(True) == "90 % · am Kabel, lädt" and cable(False) == "90 % · ohne Kabel"
    now = time.time()
    assert cable(False, now) == f"90 % · ohne Kabel seit {time.strftime('%H:%M', time.localtime(now))}"
    assert cable(True, now - 90000).endswith(time.strftime("am Kabel, lädt seit %d.%m. %H:%M", time.localtime(now - 90000)))


def device(**changes):
    return {"id": "maus", "name": "Maus", "kind": "mouse", "vendor": "rapoo", "access": True, "online": True, "link": "radio",
            "configurable": True, "hours_left": None, "battery": {"percent": 50, "charging": False},
            "caps": {"effects": ["off", "static"]},
            "settings": {"stages": [400, 800], "stage": 0, "stage_count": 2, "lighting": {"source": "app", "effect": "static"}},
            **changes}


@pytest.fixture
def tray(application):
    return Tray(FakeBackend([device()]), QtGui.QIcon())


def change(tray, *devices):
    tray.backend.devices = list(devices)
    tray.backend.devicesChanged.emit()


def stages(tray):
    submenu = next(a.menu() for a in tray.menus["maus"].actions() if a.menu())
    return submenu.actions()


def test_neuer_akkustand_baut_das_offene_menue_nicht_um(tray):
    before, inside = tray.menus["maus"].actions(), stages(tray)
    settings = {**device()["settings"], "stage": 1, "lighting": {"source": "app", "effect": "off"}}
    change(tray, device(battery={"percent": 49, "charging": False}, settings=settings))
    assert tray.menus["maus"].actions() == before and stages(tray) == inside
    texts = [a.text() for a in before]
    assert "49 %" in texts[0] and "    Beleuchtung einschalten" in texts
    assert [a.isChecked() for a in inside] == [False, True]
    before[0].trigger()
    inside[0].trigger()
    assert tray.backend.calls == [("maus", "stage", 0)]


def test_menues_sammeln_sich_nicht_an(tray):
    for count in (2, 1, 2, 1, 2, 1):
        change(tray, *[device(id=name) for name in ("maus", "zweite")[:count]])
    QtCore.QCoreApplication.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete.value)
    assert len(tray.menus["maus"].findChildren(QtWidgets.QMenu)) == 1
    assert len(tray.findChildren(QtWidgets.QSystemTrayIcon)) == 1


def test_reihenfolge_anzahl_und_ausblenden(tray):
    change(tray, *[device(id=name) for name in "abc"])
    assert list(tray.icons) == ["c", "b", "a"]  # die Leiste stellt neue Icons links dazu, das erste Gerät kommt also zuletzt
    kept = tray.icons["c"]
    tray.backend.app["tray"]["order"] = ["b", "a", "c"]
    tray.backend.appChanged.emit()
    assert list(tray.icons) == ["c", "a", "b"] and tray.icons["c"] is kept
    tray.backend.app["tray"] |= {"hidden": ["b"], "limit": 1}
    tray.backend.appChanged.emit()
    assert list(tray.icons) == ["a"]


def test_einbau_im_desktop_ersetzt_die_icons(tray, monkeypatch):
    told = []
    monkeypatch.setattr(tray_module, "announce", lambda *text: told.append(text))
    tray.backend.panels.add("gnome")
    tray.backend.appChanged.emit()
    assert not tray.icons
    tray.notify("Neue Version ist da", False)
    change(tray, device(battery={"percent": 5, "charging": False}))
    assert [t[0] for t in told] == ["DesktopManager", "Maus: noch 5 %"]
    tray.backend.panels.clear()
    tray.backend.appChanged.emit()
    assert list(tray.icons) == ["maus"]


def test_icons_warten_kurz_auf_den_einbau(application):
    tray = Tray(FakeBackend([device()]), QtGui.QIcon(), 50)
    assert not tray.icons
    end = time.monotonic() + 3
    while not tray.icons and time.monotonic() < end:
        application.processEvents()
    assert list(tray.icons) == ["maus"]


def test_klick_auf_die_aktuelle_stufe_laesst_den_haken_stehen(tray):
    stages(tray)[0].trigger()
    assert [a.isChecked() for a in stages(tray)] == [True, False]


@pytest.mark.parametrize("style", tray_module.STYLES)
def test_icon_auf_heller_und_dunkler_leiste_lesbar(tray, style):
    drawing = tray_module.draw(22, style, "mouse", 73, False, True).toImage()
    for panel in ("#EFF0F1", "#1B1E20"):
        canvas = QtGui.QImage(22, 22, QtGui.QImage.Format.Format_RGB32)
        canvas.fill(QtGui.QColor(panel))
        painter = QtGui.QPainter(canvas)
        painter.drawImage(0, 0, drawing)
        painter.end()
        light = QtGui.QColor(panel).lightness()
        # in der oberen Hälfte steht der Umriss der Maus
        visible = sum(abs(QtGui.QColor(canvas.pixel(x, y)).lightness() - light) > 50 and
                      QtGui.QColor(canvas.pixel(x, y)).hslSaturation() < 120 for x in range(6, 17) for y in range(11))
        assert visible >= 8, panel


# ---- Der ganze Start ----

DRIVER = """
import sys, os
sys.argv = ["desktopmanager", *{options!r}]
from desktopmanager import app, tray, updates
from desktopmanager.qt import QtCore, QtGui
{code}
sys.exit(app.main())
"""


def start(tmp_path, code="", options=("--demo",)):
    # Der Pfad eines Sockets darf nur 108 Zeichen lang sein
    folder = tmp_path / "t"
    folder.mkdir(exist_ok=True, mode=0o700)
    env = {**os.environ, "TMPDIR": str(folder), "XDG_RUNTIME_DIR": str(folder), "PYTHONPATH": str(ROOT)}
    return subprocess.Popen([sys.executable, "-c", DRIVER.format(options=list(options), code=code)], env=env, cwd=tmp_path,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def finish(process, seconds=15):
    try:
        out, err = process.communicate(timeout=seconds)
        return process.returncode, out, err
    except subprocess.TimeoutExpired:
        process.kill()
        return None, *process.communicate()


def test_zwei_starts_zugleich_ergeben_eine_app(tmp_path):
    apps = [start(tmp_path) for _ in range(3)]
    try:
        wait(lambda: sum(a.poll() is None for a in apps) == 1, 10)
        time.sleep(0.5)
        assert sum(a.poll() is None for a in apps) == 1
    finally:
        for process in apps:
            process.kill()
            process.communicate()


def test_neustart_waehrend_die_alte_app_noch_endet(tmp_path):
    slow = """
from desktopmanager.core.manager import Manager
stop = Manager.stop
def slow(self):
    print("endet", flush=True)
    import time; time.sleep(2)
    stop(self)
Manager.stop = slow
"""
    old = start(tmp_path, slow)
    assert wait(lambda: list((tmp_path / "t").glob("desktopmanager-*-demo")))
    time.sleep(1.5)
    old.send_signal(signal.SIGTERM)
    assert old.stdout.readline() == "endet\n"
    new = start(tmp_path)
    try:
        assert finish(old)[0] == 0
        time.sleep(1.5)
        assert new.poll() is None  # und nicht mit der alten zusammen verschwunden
    finally:
        new.kill()
        new.communicate()


def test_zweiter_start_laesst_die_laufende_app_nicht_abstuerzen(tmp_path):
    """Räumt Python zwischen Verbindung und Nachricht auf, endete die App mit einem Speicherzugriffsfehler"""
    app = start(tmp_path, "import gc; collect = QtCore.QTimer(); collect.timeout.connect(gc.collect)\n"
                          "from desktopmanager import backend\nbackend.Backend.collect = collect\n"
                          "app.signal.signal = lambda *_: collect.start(20)")
    try:
        assert wait(lambda: list((tmp_path / "t").glob("desktopmanager-*-demo")))
        time.sleep(2)
        for _ in range(3):
            with socket.socket(socket.AF_UNIX) as client:
                client.connect(str(next((tmp_path / "t").glob("desktopmanager-*-demo"))))
                time.sleep(0.15)
                client.send(b"show")
            time.sleep(0.2)
        assert app.poll() is None
    finally:
        app.kill()
        app.communicate()


LATE = """
import time
born, ready = time.monotonic(), [False]
Qt = app  # die Leiste erscheint nach 1,5 Sekunden
def late(): return time.monotonic() - born > {delay}
tray.available = late
from desktopmanager.qt import QtWidgets
QtWidgets.QSystemTrayIcon.isSystemTrayAvailable = staticmethod(late)
app.TRAY_PATIENCE = 3000
class Seen(tray.Tray):
    def __init__(self, *args):
        print("Tray", late(), flush=True); super().__init__(*args)
tray.Tray = Seen
def look():
    print("Fenster", any(w.isVisible() for w in QtGui.QGuiApplication.topLevelWindows()), flush=True)
    os._exit(0)
start = updates.Updates.__init__
def init(self, *args, **more):
    start(self, *args, **more); QtCore.QTimer.singleShot(5000, look)
updates.Updates.__init__ = init
"""


def test_leiste_kommt_erst_nach_der_app(tmp_path):
    """GNOME lädt die AppIndicator-Erweiterung erst nach den Autostart-Programmen"""
    _, out, err = finish(start(tmp_path, LATE.replace("{delay}", "1.5"), ("--demo", "--tray")))
    assert out.split("\n")[:2] == ["Tray True", "Fenster False"], err


def test_ohne_leiste_kommt_das_fenster(tmp_path):
    _, out, err = finish(start(tmp_path, LATE.replace("{delay}", "99"), ("--demo", "--tray")))
    assert "Fenster True" in out, err


FLASH = """
start = updates.Updates.__init__
def init(self, backend, **more):
    start(self, backend, **more)
    self.flashing = "a" * 40
    self.toast.connect(lambda text, failed: print(text, flush=True))
    QtCore.QTimer.singleShot(500, backend.quitRequested.emit)
    def done():
        print("fertig", flush=True); self.flashing = ""; backend.quitRequested.emit()
    QtCore.QTimer.singleShot(1500, done)
updates.Updates.__init__ = init
"""


def test_beenden_wartet_auf_das_firmware_update(tmp_path):
    code, out, err = finish(start(tmp_path, FLASH))
    assert code == 0 and "Firmware-Update läuft noch" in out and out.strip().endswith("fertig"), out + err


NOTE = """
tray.available = lambda: True
tray.Tray.notify = lambda self, text, failed: print(text, flush=True)
start = updates.Updates.__init__
def init(self, backend, **more):
    start(self, backend, **more)
    QtCore.QTimer.singleShot(500, lambda: self.toast.emit("Neue Version ist da", False))
    QtCore.QTimer.singleShot(1000, backend.quitRequested.emit)
updates.Updates.__init__ = init
"""


@pytest.mark.parametrize("options, expected", [(("--demo", "--tray"), "Neue Version ist da"), (("--demo",), "")])
def test_meldung_bei_geschlossenem_fenster_kommt_ueber_das_tray(tmp_path, options, expected):
    code, out, err = finish(start(tmp_path, NOTE, options))
    assert code == 0 and out.strip() == expected, err


def test_warnung_nur_einmal_je_entladung(tray):
    """auch mit einem Icon für alle und nach dem Schlafen"""
    tray.backend.app["tray"]["per_device"] = False
    tray.backend.appChanged.emit()
    seen = []
    tray.icons["app"].showMessage = lambda *args: seen.append(args[0])
    for battery, online in ((14, True), (14, False), (13, True), (16, True), (12, True)):
        change(tray, device(battery={"percent": battery, "charging": False}, online=online))
    assert seen == ["Maus: noch 14 %"]
