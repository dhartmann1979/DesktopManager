"""Prüft Einbau, Widget, Bedienung und Entfernen in Plasma. Positionen gelten für 1600x1000."""

import sys

sys.path.insert(0, "/repo/tools/plasma")
from probe import DATA, HOME, Probe, time

probe = Probe()
probe.app()
config = (HOME / ".config/kdedefaults/kwinrc").read_text()
probe.check("__aurorae__svg__Tafkardarso" in config, "Globales Design wählt die Fenster-Dekoration")
probe.check("plugin=de.tafkardarso.desktopmanager" in (HOME / ".config/plasma-org.kde.plasma.desktop-appletsrc").read_text(), "Widget erscheint von selbst im Systemabschnitt")

probe.wait(lambda: probe.tray_icons() == 0, "keine eigenen Icons im Tray, solange das Widget läuft")
WIDGET, TOP, ROW = (1425, 964), 567, 45
probe.pointer.click(*WIDGET)
probe.picture("widget")
# G915 aufklappen: Licht und Helligkeit
probe.pointer.click(1300, TOP + 3 * ROW)
probe.picture("tastatur")
light = probe.device("G915")["light"]
probe.pointer.click(1210, TOP + 3 * ROW + 38)
probe.wait(lambda: probe.device("G915")["light"] is (not light), "Licht der G915 umgeschaltet", 5)
probe.pointer.click(1210, TOP + 3 * ROW + 38)
probe.wait(lambda: probe.device("G915")["light"] is light, "Licht zurückgeschaltet", 5)
probe.pointer.move(1400, TOP + 3 * ROW + 68)
probe.pointer.press(1)
seen = set()
for x in range(1400, 1280, -10):
    probe.pointer.move(x, TOP + 3 * ROW + 68)
    seen.add(probe.device("G915")["brightness"]["value"])
probe.pointer.press(0)
probe.check(len(seen) > 2, f"Helligkeit folgt dem Ziehen: {sorted(seen)}")
probe.picture("gezogen")
probe.pointer.click(1300, TOP + 3 * ROW)  # zuklappen
time.sleep(0.5)
probe.pointer.click(1300, TOP + ROW)
time.sleep(1)
probe.pointer.click(1420, TOP + ROW + 41)
probe.wait(lambda: probe.device("Keris")["stage"] == 2, "DPI-Stufe über das Widget gewechselt", 5)

app = probe.processes[-1]
app.terminate()
app.wait()
probe.picture("ohne-app", 2)
probe.app()
probe.picture("wieder-da", 1)

probe.app_call("setApp", "tray", '{"limit": 3}')
probe.app_call("moveIcon", "logitech-g915", 0)
probe.shell("const p = panels()[0]; p.addWidget('de.tafkardarso.desktopmanager')")
probe.picture("leiste", 4)
probe.check(probe.tray_icons() == 0, "auch das Widget direkt in der Leiste ersetzt die Icons")
probe.shell("panels()[0].widgets('de.tafkardarso.desktopmanager').forEach(w => w.remove())")

try:
    probe.run("python3", "-m", "desktopmanager", "ausbauen")
finally:
    probe.check(not (DATA / "plasma/plasmoids/de.tafkardarso.desktopmanager").exists(), "Entfernen nimmt das Widget weg")
    probe.call("org.kde.plasmashell", "/MainApplication", "org.qtproject.Qt.QCoreApplication", "quit")
    probe.wait(lambda: not probe.owned("org.kde.plasmashell"), "Plasma beendet")
    probe.check((DATA / "aurorae/themes/Tafkardarso").exists(), "Das noch gewählte Design bleibt liegen")
probe.run("plasma-apply-lookandfeel", "-a", "org.kde.breezedark.desktop")
probe.run("python3", "-m", "desktopmanager", "ausbauen")
rest = [str(p) for p in DATA.rglob("*") if "tafkardarso" in p.name.lower()]
probe.check(not rest, f"Danach bleibt nichts übrig {rest}")
probe.end()
