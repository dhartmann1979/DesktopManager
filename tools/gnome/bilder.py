"""Bilder für das Handbuch: docker run … -e SIZE=3200x2000 -e SCALE=2 … sh /repo/tools/gnome/probe.sh /repo/tools/gnome/bilder.py"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from probe import HOME, SCHEMA, UUID, Probe

p = Probe()
p.app()


def place(title, x, y, width, height):
    p.wait(lambda: p.js(f"return global.get_window_actors().some(a => a.meta_window.title?.includes('{title}'))"), title)
    time.sleep(1.5)  # erst muss das Fenster stehen
    p.js(f"""const w = global.get_window_actors().map(a => a.meta_window).find(w => w.title?.includes('{title}'));
        w.move_resize_frame(false, {x}, {y}, {width}, {height}); w.activate(global.get_current_time()); return 0""")


def quick(on):
    p.js(f"Main.panel.statusArea.quickSettings.menu.{'open' if on else 'close'}(); return 0")


quick(True)
p.toggle("this_.menu.open()")
p.toggle("this_._items.get('razer-basilisk-v3-pro').menu.open()")
p.picture("schnelleinstellungen-gnome", 1.5)
quick(False)

for key in ("shell-look", "window-frames"):
    p.set(SCHEMA, key, "true")
p.js(f"const m = await import('file://{HOME}/.local/share/gnome-shell/extensions/{UUID}/lib/apps.js'); m.dressApps(true, '{HOME}/.local/share/gnome-shell/extensions/{UUID}');"
     f"const s = await import('file://{HOME}/.local/share/gnome-shell/extensions/{UUID}/lib/system.js'); s.setFonts(Main.extensionManager.lookup('{UUID}').stateObj._settings, true); return 0")
p.app_call("setApp", "tray", '{"limit": 4}')
brief = HOME / "Notizen.txt"
brief.write_text("Einkaufen\n  Brot, Milch, Kaffee\n\nAm Wochenende\n  Headset laden\n  Lichtstudio: Szene für die G915\n")
p.start("gnome-text-editor", str(brief))
place("Notizen", 60, 90, 620, 480)
p.start("gnome-calculator")
place("Taschenrechner", 120, 480, 380, 470)
p.js(f"Main.extensionManager.openExtensionPrefs('{UUID}', '', {{}}); return 0")
place("DesktopManager", 480, 190, 920, 660)
p.picture("einstellungen", 2)
p.keys("Tab", "End", "Up")
p.picture("aussehen", 2)
quick(True)
p.toggle("this_.menu.open()")
p.toggle("this_._items.get('logitech-g915').menu.open()")
p.picture("schnelleinstellungen", 1.5)
p.toggle("this_.menu.close()")
p.picture("kacheln", 1)
quick(False)
p.js("Main.panel.statusArea.dateMenu.menu.open(); return 0")
p.picture("kalender", 1.5)
p.js("Main.panel.statusArea.dateMenu.menu.close(); Main.overview.show(); return 0")
p.picture("uebersicht", 2)
p.js("Main.overview.hide(); global.get_window_actors().forEach(a => a.meta_window.delete(global.get_current_time())); return 0")
time.sleep(2)
WINDOWS = "/repo/tools/gnome/fenster.py"
p.start("python3", WINDOWS, "gtk3")
place("GTK 3", 60, 70, 640, 440)
p.start("python3", WINDOWS, "qt")
place("Qt", 740, 70, 800, 440)
p.picture("fenster", 2)
p.end()
