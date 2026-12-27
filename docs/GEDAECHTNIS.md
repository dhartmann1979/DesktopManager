# Gedächtnis: Royal Kludge RK-M75

Übergabe für die nächste Sitzung, Stand 27.12.2026, Version 1.17.2. Byte für Byte steht das Protokoll in [PROTOKOLLE.md](PROTOKOLLE.md#royal-kludge-rk-m75), die Bedienung im [Handbuch](HANDBUCH.md#royal-kludge-rk-m75). Hier steht, was davon sicher ist, was fehlt und warum etwas so gebaut ist.

## Gerät

- RK-M75 mit ISO-Tasten, USB `258A:01AC`, meldet sich als „SINO WEALTH Gaming KB“. RK nennt diese Fassung „RK-M75N ISO Return Keyboard“, 82 Tasten.
- Zwei HID-Interfaces: 0 ist die normale Tastatur, 1 hat Medientasten und Feature-Report `09` mit 520 Byte.
- Keine Seriennummer. Nach dem Umstecken wechselt der hidraw-Pfad, deshalb immer neu suchen.
- Die echte Tastatur meldet Firmware `50 00` (Befehl `82`), gezeigt als V5000. `bcdDevice` ist hier gleich. RK bietet V5008 an, mehr dazu unter „Firmware von RK“.
- Die Tasten sind deutsch beschriftet, die Kennung ist trotzdem die der britischen Fassung (`01AC`). Die deutsche Firmware V60.08 gehört zur Kennung `02E6` und nicht auf diese Tastatur.
- Die M75 mit ANSI-Tasten ist `258A:0163` und hat eine andere Kennung. DesktopManager stellt dort nichts ein.

## Was sicher ist und was nicht

| Thema | Stand |
| --- | --- |
| LEDs steuern | an der echten Tastatur bestätigt (26.12.2026) |
| Display zeigt die Lautstärke | bestätigt, Uhrzeit und Auslastung erscheinen nicht |
| Effekte, Farbe, Helligkeit, Tempo | nur an der nachgebauten Tastatur geprüft |
| Schlafzeit, Super-Sperre, WASD-Tausch | nur nachgebaut |
| Gespeichertes Bild | nur nachgebaut |
| Tastenplan | an der echten Tastatur Taste für Taste bestätigt (27.12.2026), seit 1.20.0 fest in `KEYS` |
| Akku am Funk-Empfänger | nur nachgebaut, Kennung des echten Empfängers unbekannt |
| Effekt, Farbe, Helligkeit am Funk-Empfänger | nur nachgebaut |
| Einstellen über Bluetooth | kein Weg bekannt, siehe Sackgassen |
| Akku über Bluetooth | an der echten Tastatur bestätigt (27.12.2026), 100 % wie auf ihrem Display |
| Akku am USB-Kabel | Lesebefehle `80` bis `92` an der echten Tastatur probiert, keiner nennt ihn |
| Tastenprüfung | an der echten Tastatur durchgegangen (27.12.2026) |
| Licht an/aus | nur nachgebaut |

## Versionen

- **1.11.0:** Licht je Taste, Effekte, Lautstärke auf dem Display
- **1.12.0:** Akku am Funk-Empfänger `258A:0148` und `258A:0150`
- **1.13.0:** eigene Zeichnung `m75` mit Drehknopf, Display, Fn-Taste und tiefer gesetzten Pfeiltasten
- **1.14.0:** geführte Tastenprüfung, Licht an/aus, Balken für CPU, Speicher und Lautstärke, neue Bilder für RK-M75, Basilisk und Cobra
- **1.20.0:** Service-Menü vor allem, was Firmware schreibt (`pages/Service.qml`, `Updates.service`), auf Wunsch des Besitzers. Tastenplan fest eingebaut
- **1.17.2:** Bootloader direkt über USB, „Normal starten“
- **1.17.0:** Einstellungen am Funk-Empfänger
- **1.16.0:** Firmware sichern und schreiben
- **1.15.0:** Rautetaste in der Tastenprüfung, gespeichertes Bild ohne Gegenlesen

## Wo was liegt

| Datei | Inhalt |
| --- | --- |
| `desktopmanager/core/kludge.py` | `RkM75` am Kabel, `RkRadio` am Empfänger, Tastenplan `KEYS` |
| `desktopmanager/core/factory.py`, `brands.py`, `art.py`, `firmware.py` | Anmeldung von Gerät, Marke, Zeichnung und Hinweis zu Updates |
| `desktopmanager/core/keys.py` | Form `m75` (`_m75`, `M75_PARTS`) |
| `desktopmanager/assets/keyboard/m75.png` | Bild, gerechnet mit `python tools/tastaturen3d.py m75` (Python 3.13, `bpy`) |
| `desktopmanager/core/demo.py` | nachgebaute Geräte `KludgeSim` und `KludgeRadioSim` |
| `desktopmanager/keycheck.py`, `KeyCheckCard.qml` | geführte Tastenprüfung |
| `desktopmanager/core/load.py` | CPU, Speicher und Lautstärke messen |
| `tests/test_kludge.py`, `tests/test_ui_tastenpruefung.py`, `tests/test_load.py` | Tests dazu |

## Entscheidungen und Gründe

- **Erst die Kennung, dann schreiben:** Die App schreibt nur, wenn Befehl `82` mit `06 00 00 00 00 1E` antwortet.
- **Profil schonen:** Vor jeder Änderung frisch lesen, nur die nötigen Bytes ersetzen, danach gegenlesen. Gleiche Werte werden nicht noch einmal gespeichert.
- **Bilder wiederholen:** Ein Bild hält etwa eine Sekunde. Die App schickt es alle 0,25 Sekunden nach, höchstens 25 Bilder je Sekunde.
- **Blasse Farben:** Neben einer G915 wirkten sie dem Besitzer blass. Vermutung: Die M75 gibt die Werte linear an die LEDs, im Bild-Befehl `08` ist keine Helligkeit oder Gammastufe bekannt. `RkM75.vivid` gleicht das mit Gamma 2,2 aus (`studio.curve`), der Wert 60 ist geschätzt und nicht gemessen.
- **Nie ganz schwarz:** Ganz schwarze Bilder flackern an der R98 Pro. Deshalb bekommt Platz 125, an dem keine Leuchte sitzt, den Wert 1. Wirklich aus geht das Licht mit Effekt 0. Ob das an der `01AC` so ist, ist ungeprüft.
- **Lautstärke ist ab Werk aus** und lässt sich einschalten. Die Uhrzeit geht im selben Paket mit, wird aber nicht angezeigt.
- **Akkufrage mit Pause:** Nach drei Fragen ohne Antwort wartet die App fünf Minuten, weil jede Frage die Tastatur wecken kann.

## Sackgassen, nicht noch einmal versuchen

- **Eigene Bilder auf dem Display:** Die Gerätedatei von RK sieht für `01AC` keine vor. An einer echten `0163` blieben die Befehle `0C` und `0D` ohne Wirkung.
- **Befehle aus der `.upf` mit 247036 Byte lesen:** Der Schlüssel steckt vermutlich im Bootloader der Tastatur. Der Updater V5008 lässt sich dagegen entschlüsseln, siehe PROTOKOLLE.md.
- **Akku am Kabel:** Die Firmware V5008 hat dafür keinen Lesebefehl. An der echten Tastatur mit V5000 nannte ihn auch keiner, ab `93` kam ein USB-Fehler.

- **Licht über Bluetooth:** Die echte Tastatur bietet dort keinen Report für Einstellungen, nur Tasten, Zeiger, Anzeigen und einen Report `03` mit einem Byte von 1 bis 100. RKs Webprogramm kennt den Weg auch nicht. Daneben gibt es einen eigenen Dienst `F200` mit `F202` (lesen und schreiben). Wofür er da ist, ist unbekannt, vielleicht für Firmware. Nicht auf Verdacht hineinschreiben.

## Firmware von RK

**V5008 gehört nicht auf diese Tastatur.** Am 27.12.2026 vom Besitzer mit 1.17.3 geschrieben, Vergleich fehlerfrei. Danach hing das Display in der Auswahl der Verbindung (USB, 2.4G, BT1 bis BT3), und die Tastatur meldete sich alle 37 Sekunden neu an. Kennung und „UK“ im Namen reichen als Prüfung also nicht. Nur 12532 von 61440 Byte sind in V5000 und V5008 gleich, die Seiten 27 bis 29 sind nur in V5000 belegt. Der Updater steht in `UNFIT` und fehlt in der Sammlung.

Der Schreibweg selbst (`core/sinowealth.py`) ist damit an echter Hardware bestätigt: umschalten, zweimal auslesen, sichern, löschen, schreiben, vergleichen, neu starten. Offen ist „Retten“ nach einem Abbruch mitten im Schreiben.

## Offen

1. **Akku am Empfänger:** Empfänger einstecken, Tastatur auf 2.4G stellen, eine Taste drücken. Erscheint nichts, die Kennung mit `lsusb | grep -i 258a` nachsehen und in `RADIO_PIDS` und `brands.py` ergänzen.
2. **Restliche Regler** an der echten Tastatur durchgehen, auch ob das gespeicherte Bild das Umstecken übersteht.
3. **Nicht gebaut:** Tastenbelegung (Befehl `03`), Licht über Funk.

**Eigene Firmware (27.12.2026 untersucht, nicht begonnen):** Das Display gehört einem zweiten Baustein, siehe PROTOKOLLE.md, „Wer das Display steuert“. Die Firmware der Tastatur zu ändern, brächte dort keine eigenen Bilder. Startet eine geänderte Firmware nicht, ist kein belegter Weg zurück ohne Zusatzgerät bekannt. Auch „Retten“ braucht einen erreichbaren Bootloader.

## Arbeitsweise

- Änderungen gehen direkt auf `main`, ohne Pull Request.
- Ändert sich `__version__` in `desktopmanager/__init__.py` auf `main`, erscheint automatisch ein Release für alle. `CHANGELOG.md` braucht dafür einen Abschnitt mit derselben Nummer. Reine Doku ändert die Nummer nicht.
- Tests wie in der CI getrennt starten: erst alles ohne `test_ui*` und `test_fenster.py`, dann `test_fenster.py`, dann `test_ui*.py`. In einem einzigen Prozess kann Qt abstürzen. Das geschah auch mit dem Stand vor der RK-M75, sobald 13 leere Tests dazukamen.

## Quellen

Alle Quellen mit Lizenz stehen in [PROTOKOLLE.md](PROTOKOLLE.md). Am wichtigsten sind die Gerätedatei `Dev/01AC/KB.ini` von RK (gelesen in [3StanTech/RK-Config](https://github.com/3StanTech/RK-Config)), [Lightning-13/rk-m75](https://github.com/Lightning-13/rk-m75) und [eatmyaspirin/rk_m75](https://github.com/eatmyaspirin/rk_m75).
