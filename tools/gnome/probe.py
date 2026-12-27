"""Bedient die Erweiterung in einer echten GNOME-Shell mit nachgebauten Geräten, prüft sie und macht Bilder nach /out."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

from gi.repository import Gio, GLib

CALLS = Path("/tmp/aufrufe")
os.environ["DEMO_AUFRUFE"] = str(CALLS)

HOME, OUT = Path(os.environ["HOME"]), Path("/out")
UUID = "desktopmanager@tafkardarso"
SCHEMA = "org.gnome.shell.extensions.desktopmanager"
# Nur für die Probe: führt JavaScript in der Shell aus und macht Bilder
HELPER = """
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import St from 'gi://St';
import Clutter from 'gi://Clutter';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
const XML = `<node><interface name="probe.Shell"><method name="Eval"><arg type="s" direction="in"/><arg type="s" direction="out"/></method></interface></node>`;
export default class {
    enable() {
        if (this.object)
            return; // die Shell schaltet sie beim Abschalten einer anderen Erweiterung kurz aus und ein
        this.object = Gio.DBusExportedObject.wrapJSObject(XML, this);
        this.object.export(Gio.DBus.session, '/probe');
        this.name = Gio.bus_own_name(Gio.BusType.SESSION, 'probe.Shell', 0, null, null, null);
    }
    disable() {}
    async EvalAsync([code], call) {
        let text;
        try {
            const run = new Function('Main', 'Gio', 'GLib', 'Shell', 'St', 'Clutter', `return (async () => { ${code} })()`);
            text = JSON.stringify({ok: await run(Main, Gio, GLib, Shell, St, Clutter) ?? null});
        } catch (error) {
            text = JSON.stringify({error: `${error}\\n${error.stack}`});
        }
        call.return_value(new GLib.Variant('(s)', [text]));
    }
}
"""


class Probe:
    def __init__(self):
        self.processes, self.failures = [], []
        folder = HOME / ".local/share/gnome-shell/extensions/probe@test"
        folder.mkdir(parents=True)
        (folder / "extension.js").write_text(HELPER)
        (folder / "metadata.json").write_text(json.dumps({"uuid": "probe@test", "name": "p", "description": "p", "shell-version": ["51"], "url": ""}))
        (HOME / ".local/share/applications").mkdir(parents=True)
        (HOME / ".local/share/applications/desktopmanager.desktop").write_text(
            Path("/repo/packaging/desktopmanager.desktop").read_text().replace("Exec=desktopmanager", "Exec=python3 -m desktopmanager --demo"))
        icons = HOME / ".local/share/icons"
        subprocess.run(["cp", "-r", "/repo/packaging/icons", str(icons)], check=True)
        # so, wie es bei Daniel eingerichtet wird
        self.run("python3", "-m", "desktopmanager", "einbauen")
        self.set("org.gnome.shell", "enabled-extensions", f"['{UUID}', 'probe@test']")
        self.set("org.gnome.shell", "welcome-dialog-last-shown-version", "'99'")
        self.set("org.gnome.shell", "favorite-apps", "['org.gnome.Nautilus.desktop', 'org.gnome.TextEditor.desktop', 'org.gnome.Calculator.desktop', 'desktopmanager.desktop']")
        self.set("org.gnome.desktop.interface", "color-scheme", "'prefer-dark'")
        self.set("org.gnome.desktop.wm.preferences", "button-layout", "'appmenu:minimize,maximize,close'")
        self.log = open("/out/shell.log", "w")
        self.start("gnome-shell", "--headless", "--wayland", "--no-x11", "--virtual-monitor", os.environ.get("SIZE", "1600x1000"), log=self.log)
        if not self.wait(lambda: self.js("return 1") == 1, "Shell"):
            sys.exit(Path("/out/shell.log").read_text())
        os.environ |= {"WAYLAND_DISPLAY": "wayland-0", "QT_QPA_PLATFORM": "wayland"}
        if scale := os.environ.get("SCALE"):
            self.run("gdctl", "set", "--logical-monitor", "--primary", "--scale", scale, "--monitor", "Meta-0")
        time.sleep(1)
        self.js("Main.overview.hide(); Main.messageTray.getSources().forEach(s => s.destroy()); return 0")

    def run(self, *command):
        return subprocess.run(command, check=True, capture_output=True, text=True).stdout.strip()

    def start(self, *command, log=None, **extra):
        self.processes.append(subprocess.Popen(command, stdout=log or subprocess.DEVNULL, stderr=subprocess.STDOUT if log else subprocess.DEVNULL, env=os.environ | extra))
        return self.processes[-1]

    def set(self, schema, key, value):
        folder = HOME / f".local/share/gnome-shell/extensions/{UUID}/schemas"
        self.run("gsettings", *(["--schemadir", str(folder)] if schema == SCHEMA else []), "set", schema, key, value)

    def js(self, code):
        try:
            bus = Gio.bus_get_sync(Gio.BusType.SESSION)
            reply = json.loads(bus.call_sync("probe.Shell", "/probe", "probe.Shell", "Eval", GLib.Variant("(s)", (code,)), None, 0, 20000).unpack()[0])
        except GLib.Error as error:
            return str(error)
        if "error" in reply:
            raise RuntimeError(reply["error"])
        return reply["ok"]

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
        self.js(f"""const stream = Gio.File.new_for_path('/out/{name}.png').replace(null, false, 0, null);
            await new Promise((done, failed) => new Shell.Screenshot().screenshot(false, stream, (shot, result) => {{ try {{ shot.screenshot_finish(result); done(); }} catch (e) {{ failed(e); }} }}));
            stream.close(null);""")

    def keys(self, *names):
        for name in names:
            for state in ("PRESSED", "RELEASED"):
                self.js(f"""globalThis.probe ??= global.stage.context.get_backend().get_default_seat().create_virtual_device(Clutter.InputDeviceType.KEYBOARD_DEVICE);
                    probe.notify_keyval(GLib.get_monotonic_time(), Clutter.KEY_{name}, Clutter.KeyState.{state}); return 0""")
                time.sleep(0.1)

    def app(self):
        self.start(sys.executable, "/repo/tools/demo.py", "--demo", "--tray", log=open("/out/app.log", "w"))
        self.wait(lambda: self.toggle("this_._items.size") not in (0, None), "App")
        time.sleep(3)

    def toggle(self, expression):
        """Wert aus dem Gerätemenü; ``this_`` ist die Kachel."""
        return self.js(f"const this_ = Main.extensionManager.lookup('{UUID}').stateObj?._indicator?.toggle; return this_ ? {expression} : null")

    def end(self):
        self.js(f"await Main.extensionManager.disableExtension('{UUID}'); return 0")
        for process in reversed(self.processes):
            process.terminate()
        log = Path("/out/shell.log").read_text()
        errors = [line for line in log.splitlines() if "desktopmanager" in line.lower() or "JS ERROR" in line or "CSS" in line]
        self.check(not errors, "Protokoll der Shell ohne Fehler der Erweiterung")
        print("\n".join(errors[:30]))
        print("Fehlgeschlagen:", self.failures or "nichts")
        sys.exit(bool(self.failures))
