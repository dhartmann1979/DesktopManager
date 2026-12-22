"""Namen der Aktionen, die Logitech-Tasten auslösen können."""

TASKS = {
    0x01: "Lauter", 0x02: "Leiser", 0x03: "Ton aus", 0x04: "Wiedergabe / Pause", 0x05: "Nächster Titel",
    0x06: "Voriger Titel", 0x07: "Stopp", 0x08: "Fenster wechseln", 0x0A: "Rechner", 0x0B: "Kalender",
    0x0C: "Fenster schließen", 0x0D: "Auswerfen", 0x0E: "E-Mail", 0x0F: "Hilfe", 0x13: "Rückgängig",
    0x14: "Wiederholen", 0x15: "Drucken", 0x16: "Speichern", 0x18: "Favoriten", 0x1A: "Startseite", 0x1D: "Musik",
    0x20: "Menü", 0x22: "Eigene Dateien", 0x24: "Kamera", 0x27: "Mein Computer", 0x29: "Suche", 0x2B: "Neu laden",
    0x2D: "Dateien suchen", 0x2F: "Standby", 0x30: "Laden abbrechen", 0x32: "Zoom", 0x33: "Vergrößern",
    0x34: "Vergrößern", 0x35: "Verkleinern", 0x36: "Verkleinern", 0x37: "Zoom zurücksetzen", 0x38: "Linksklick",
    0x39: "Rechtsklick", 0x3A: "Mittelklick", 0x3B: "Zurück", 0x3C: "Zurück", 0x3D: "Vorwärts", 0x3E: "Vorwärts",
    0x3F: "Nach links scrollen", 0x40: "Nach rechts scrollen", 0x41: "Schnellwechsel", 0x42: "Akkustand",
    0x43: "Desktop zeigen", 0x44: "Bildschirm sperren", 0x48: "Maustaste", 0x4D: "Neu", 0x4E: "Kopieren",
    0x51: "Ausschneiden", 0x52: "Keine Funktion", 0x53: "Bild ab", 0x54: "Bild auf", 0x55: "Einfügen",
    0x57: "Antworten", 0x59: "Zurückspulen", 0x5A: "Vorspulen", 0x5B: "Senden", 0x5C: "Systemsteuerung",
    0x5E: "Automatisch scrollen", 0x5F: "Taste", 0x60: "Nächster Titel", 0x61: "Voriger Titel", 0x62: "Keine Funktion",
    0x63: "Links andocken", 0x64: "Rechts andocken", 0x7B: "Rechner", 0x80: "Startmenü", 0x94: "Fenster minimieren",
    0x95: "Fenster maximieren", 0x96: "App-Wechsler", 0x97: "Startbildschirm", 0x98: "Menü", 0x99: "Zurück",
    0x9A: "Sprache wechseln", 0x9B: "Bildschirmfoto", 0x9C: "Gestentaste", 0x9D: "Rasterung umschalten",
    0x9E: "Fensterübersicht", 0x9F: "Smart-Zoom", 0xA0: "Nachschlagen", 0xA1: "Mikrofon", 0xA2: "WLAN",
    0xA3: "Dunkler", 0xA4: "Heller", 0xA5: "Bildschirm umschalten", 0xA6: "Offene Apps", 0xA7: "Alle offenen Apps",
    0xA8: "App wechseln", 0xA9: "Gestentaste", 0xAA: "Fn umkehren", 0xAB: "Zurück", 0xAC: "Vorwärts",
    0xAD: "Gestentaste", 0xAE: "Zu Rechner 1", 0xAF: "Zu Rechner 2", 0xB0: "Zu Rechner 3", 0xB1: "Suche",
    0xB2: "Startbildschirm / Mission Control", 0xB3: "Menü / Launchpad", 0xB4: "Gestentaste", 0xB5: "Cursor",
    0xB6: "Pfeil rechts", 0xB7: "Hervorheben", 0xB8: "Pfeil links", 0xBA: "Sprache wechseln", 0xBB: "Hervorheben",
    0xBC: "Vorspulen", 0xBD: "Zurückspulen", 0xBF: "Aufgabenansicht", 0xC0: "App-Übersicht",
    0xC1: "Tastenlicht dunkler", 0xC2: "Tastenlicht heller", 0xC3: "Kontextmenü", 0xC4: "DPI ändern", 0xC5: "Neuer Tab",
    0xC6: "F2", 0xC7: "F3", 0xC8: "F4", 0xC9: "F5", 0xCA: "F6", 0xCB: "F7", 0xCC: "F8", 0xCD: "F1", 0xCE: "Laser",
    0xD0: "Präsentation starten", 0xD1: "Bildschirm schwarz", 0xD2: "DPI umschalten", 0xD3: "Desktop zeigen",
    0xD4: "App wechseln / Dashboard", 0xD5: "App wechseln", 0xD6: "Fn umkehren", 0xD7: "Links- und Rechtsklick",
    0xD8: "Diktat", 0xDD: "Emoji", 0xDE: "App wechseln / Launchpad", 0xDF: "Bildschirmausschnitt", 0xE0: "Gravis",
    0xE1: "Tabulator", 0xE2: "Feststelltaste", 0xE3: "Umschalt links", 0xE4: "Strg links", 0xE5: "Super links",
    0xE6: "Alt links", 0xE7: "Alt rechts", 0xE8: "Super rechts", 0xE9: "Strg rechts", 0xEA: "Umschalt rechts",
    0xEB: "Einfügen", 0xEC: "Entfernen", 0xED: "Pos1", 0xEE: "Ende", 0xEF: "Bild auf", 0xF0: "Bild ab",
    0xF1: "Mikrofon stumm", 0xF2: "Nicht stören", 0xF3: "Backslash", 0xF4: "Neu laden", 0xF5: "Tab schließen",
    0xF6: "Sprache wechseln", 0xF8: "Super rechts", 0xF9: "Alt links", 0xFA: "Alt rechts", 0xFB: "Super links",
    0xFC: "Super rechts",
}


def task_name(task: int) -> str:
    return TASKS.get(task, f"Funktion {task:02X}")
