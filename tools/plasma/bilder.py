"""Bilder für Handbuch und Vorschau. Aufruf mit SCALE=2 für scharfe Bilder."""

import sys

sys.path.insert(0, "/repo/tools/plasma")
from probe import Probe, time

probe = Probe()
probe.app()
probe.app_call("setApp", "tray", '{"limit": 4}')
probe.start("dolphin", "/usr/share/icons", name="dolphin")
time.sleep(3)
probe.pointer.click(1158, 288)  # Hinweis im Container: Dolphin läuft als root
probe.start("kcalc", name="kcalc")
probe.picture("vorschau", 3)
probe.pointer.click(1425, 964)
time.sleep(1)
probe.pointer.click(1300, 702)
probe.picture("widget", 2)
probe.pointer.click(1425, 964)
for process in probe.processes[-2:]:
    process.terminate()
probe.start("systemsettings", name="systemsettings")
probe.picture("systemeinstellungen", 5)
probe.end()
