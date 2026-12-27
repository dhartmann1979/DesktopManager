"""Startet die App mit nachgebauten Geräten und lässt sie von außen einstellen, für die Proben in GNOME und Plasma.

Jede Zeile in der Datei DEMO_AUFRUFE ist ein Aufruf des Backends als JSON, zum Beispiel ["setApp", "tray", "{\\"limit\\": 2}"]."""

import json
import os
import sys
from pathlib import Path

from desktopmanager import app, backend
from desktopmanager.qt import QtCore

CALLS = Path(os.environ["DEMO_AUFRUFE"])


class Remote(backend.Backend):
    def __init__(self, *args, **options):
        super().__init__(*args, **options)
        CALLS.write_text("")
        self._done = 0
        self._look = QtCore.QTimer(self)
        self._look.timeout.connect(self._read)
        self._look.start(200)

    def _read(self):
        lines = CALLS.read_text().splitlines()
        for line in lines[self._done:]:
            name, *values = json.loads(line)
            getattr(self, name)(*values)
        self._done = len(lines)


backend.Backend = Remote
sys.exit(app.main())
