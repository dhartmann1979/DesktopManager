"""Bedient Widget und Design in einem echten Plasma mit nachgebauten Geräten, prüft beides und macht Bilder nach /out."""

import json
import os
import socket
import struct
import subprocess
import sys
import time
from pathlib import Path

from gi.repository import Gio, GLib

CALLS = Path("/tmp/aufrufe")
os.environ["DEMO_AUFRUFE"] = str(CALLS)

HOME, OUT = Path(os.environ["HOME"]), Path("/out")
DATA = HOME / ".local/share"
SERVICE = "de.tafkardarso.DesktopManager"
WIDTH, HEIGHT = map(int, os.environ.get("SIZE", "1600x1000").split("x"))
SCALE = float(os.environ.get("SCALE", "1"))


class Pointer:
    """Zeiger über KWins Protokoll für nachgemachte Eingaben, ohne weitere Pakete."""

    def __init__(self):
        self.socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.socket.connect(f"{os.environ['XDG_RUNTIME_DIR']}/wayland-0")
        self.send(1, 1, struct.pack("<I", 2))  # wl_display.get_registry
        self.send(1, 0, struct.pack("<I", 3))  # wl_display.sync
        data, name = b"", None
        while True:
            data += self.socket.recv(65536)
            done = False
            while len(data) >= 8:
                target, head = struct.unpack("<II", data[:8])
                size = head >> 16
                if len(data) < size:
                    break
                body, data = data[8:size], data[size:]
                if target == 2 and head & 0xFFFF == 0:
                    length = struct.unpack("<I", body[4:8])[0]
                    if body[8:8 + length - 1] == b"org_kde_kwin_fake_input":
                        name = struct.unpack("<I", body[:4])[0]
                done |= target == 3
            if done:
                break
        self.send(2, 0, struct.pack("<I", name) + self.text("org_kde_kwin_fake_input") + struct.pack("<II", 4, 4))
        self.send(4, 0, self.text("probe") + self.text("probe"))

    @staticmethod
    def text(value):
        raw = value.encode() + b"\0"
        return struct.pack("<I", len(raw)) + raw + b"\0" * (-len(raw) % 4)

    def send(self, target, opcode, body):
        self.socket.sendall(struct.pack("<II", target, (len(body) + 8) << 16 | opcode) + body)

    def move(self, x, y):
        self.send(4, 9, struct.pack("<ii", int(x * 256), int(y * 256)))
        time.sleep(0.15)

    def press(self, down, button=0x110):
        self.send(4, 2, struct.pack("<II", button, down))
        time.sleep(0.1)

    def click(self, x, y, button=0x110):
        self.move(x - 2, y)
        self.move(x, y)
        self.press(1, button)
        self.press(0, button)


class Probe:
    def __init__(self, look=True):
        self.processes, self.failures = [], []
        (DATA / "applications").mkdir(parents=True)
        (DATA / "applications/desktopmanager.desktop").write_text(
            Path("/repo/packaging/desktopmanager.desktop").read_text().replace("Exec=desktopmanager", "Exec=python3 -m desktopmanager --demo"))
        subprocess.run(["cp", "-r", "/repo/packaging/icons", str(DATA / "icons")], check=True)
        # so, wie es bei Daniel eingerichtet wird
        self.run("python3", "-m", "desktopmanager", "einbauen")
        # Ohne Grafikkarte zeichnet KWin nur in ein X11-Fenster verlässlich, Bildschirmfotos kommen deshalb von dort
        size = [str(int(WIDTH * SCALE)), str(int(HEIGHT * SCALE))]
        self.start("Xvfb", ":7", "-screen", "0", "x".join([*size, "24"]), "-nolisten", "tcp", name="xvfb")
        self.wait(lambda: Path("/tmp/.X11-unix/X7").exists(), "Bildschirm")
        self.start("kwin_wayland", "--x11-display", ":7", "--width", str(WIDTH), "--height", str(HEIGHT), "--scale", str(SCALE), "--no-lockscreen", name="kwin")
        self.wait(lambda: Path(os.environ["XDG_RUNTIME_DIR"], "wayland-0").exists(), "KWin")
        os.environ |= {"WAYLAND_DISPLAY": "wayland-0", "QT_QPA_PLATFORM": "wayland"}
        if SCALE != 1:
            self.run("kscreen-doctor", f"output.1.scale.{SCALE:g}")
        self.pointer = Pointer()
        if look:
            self.run("plasma-apply-lookandfeel", "-a", "de.tafkardarso.desktop")
        self.start("plasmashell", "--no-respawn", name="plasmashell")
        self.wait(lambda: self.owned("org.kde.plasmashell"), "Plasma", 40)
        time.sleep(4)

    def run(self, *command):
        done = subprocess.run(command, capture_output=True, text=True, timeout=60)
        if done.returncode:
            print(command, done.stdout, done.stderr)
        return done.stdout.strip()

    def start(self, *command, name, **extra):
        self.processes.append(subprocess.Popen(command, stdout=open(OUT / f"{name}.log", "w"), stderr=subprocess.STDOUT, env=os.environ | extra))
        return self.processes[-1]

    def call(self, service, path, interface, member, signature="()", *args):
        return Gio.bus_get_sync(Gio.BusType.SESSION).call_sync(service, path, interface, member, GLib.Variant(signature, args), None, 0, 20000).unpack()

    def owned(self, name):
        return self.call("org.freedesktop.DBus", "/", "org.freedesktop.DBus", "NameHasOwner", "(s)", name)[0]

    def shell(self, script):
        """Führt ein Skript in plasmashell aus"""
        return self.call("org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell", "evaluateScript", "(s)", script)[0]

    def device(self, part):
        state = json.loads(self.call(SERVICE, "/" + SERVICE.replace(".", "/"), SERVICE + "1", "GetState")[0])
        return next(d for d in state["devices"] if part in d["name"])

    def wait(self, test, what, seconds=15):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if test():
                print("ok   ", what, flush=True)
                return True
            time.sleep(0.3)
        self.check(False, f"{what} kam nicht")
        return False

    def check(self, good, what):
        print("ok   " if good else "FEHLT", what, flush=True)
        if not good:
            self.failures.append(what)

    def app_call(self, *call):
        """Ruft in der App auf, was sonst ein Klick in ihren Einstellungen auslöst"""
        with CALLS.open("a") as file:
            file.write(json.dumps(call) + "\n")

    def tray_icons(self):
        """Wie viele eigene Icons die App im Tray hat"""
        bus, asks = Gio.bus_get_sync(Gio.BusType.SESSION), "org.freedesktop.DBus.Properties"

        def get(service, path, interface, key):
            return bus.call_sync(service, path, asks, "Get", GLib.Variant("(ss)", (interface, key)), None, 0, 5000).unpack()[0]

        items = get("org.kde.StatusNotifierWatcher", "/StatusNotifierWatcher", "org.kde.StatusNotifierWatcher", "RegisteredStatusNotifierItems")
        titles = [get(item.split("/")[0], "/" + item.split("/", 1)[1], "org.kde.StatusNotifierItem", "Title") for item in items]
        return titles.count("DesktopManager")

    def picture(self, name, pause=1.0):
        time.sleep(pause)
        grab = "import sys; from PyQt6.QtGui import QGuiApplication as A; a = A(sys.argv); a.primaryScreen().grabWindow(0).save(sys.argv[1])"
        subprocess.run([sys.executable, "-c", grab, f"/out/{name}.png"], env=os.environ | {"DISPLAY": ":7", "QT_QPA_PLATFORM": "xcb"}, check=True, stderr=subprocess.DEVNULL, timeout=20)

    def app(self):
        self.start(sys.executable, "/repo/tools/demo.py", "--demo", "--tray", name="app")
        self.wait(lambda: self.owned(SERVICE), "App")
        time.sleep(3)

    def end(self):
        for process in reversed(self.processes):
            process.terminate()
        lines = [line for line in (OUT / "plasmashell.log").read_text().splitlines() if "tafkardarso" in line.lower() or "desktopmanager" in line.lower()]
        self.check(not lines, "Protokoll von Plasma ohne Fehler des Widgets")
        print("\n".join(lines[:30]))
        print("Fehlgeschlagen:", self.failures or "nichts")
        sys.exit(bool(self.failures))
