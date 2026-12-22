# Protokolle, Quellen und offene Punkte

RapooDesktop spricht über Linux `hidraw` direkt mit den Geräten. Diese Seite hält fest, woher das Wissen stammt und was noch niemand an echter Hardware bestätigt hat.

## Quellen

| Projekt | Lizenz | Genutzt für |
| --- | --- | --- |
| [pedro3z0/rapoo-software-linux](https://github.com/pedro3z0/rapoo-software-linux) | MIT | Speicheraufteilung und Befehle der Mäuse |
| [matheusgomes062/rvt](https://github.com/matheusgomes062/rvt) | MIT | N54-Dialekt, an einer VT7 MAX geprüft |
| [nico2525nn/rapoo-control](https://github.com/nico2525nn/rapoo-control) | MIT | 4K-Serie, an einer VT9 Pro 4K geprüft, Modellliste |
| [OpenMouse-Project/mouse-protocol](https://github.com/OpenMouse-Project/mouse-protocol) | AGPL-3.0 | Gegenprobe |
| [weaponmasterjax/rapoo-mouse-GUI](https://github.com/weaponmasterjax/rapoo-mouse-GUI) | keine | Gegenprobe |
| [pwr-Solaar/Solaar](https://github.com/pwr-Solaar/Solaar) | GPL-2.0 oder neuer | HID++ 2.0 der Logitech-Geräte |

Übernommen wurden Fakten über die Protokolle, kein Quelltext.

## Rapoo

| Dialekt | Serie | Report | Lesen, Schreiben, Akku |
| --- | --- | --- | --- |
| `GEN_A` | 4K-Serie, Revision A | `BA` | `A4`, `A5`, `AA` |
| `GEN_B` | 4K-Serie, Revision B, zum Beispiel VT0 Pro 4K `24ae:1225` | `BA` | `B4`, `B5`, `BA` |
| `N54` | VT0 bis VT9, MAX, Air, V2 | `06`, Antwort in Feature-Report `08` | `A4`, `A5`, Akku nur als Meldung |

- Ein Rahmen besteht aus Report-ID, Weg (`FF` Kabel, `A5` Funk), Befehl und Argumenten.
- Der Empfänger verschluckt manchmal Rahmen und liefert dann die alte Antwort. Eine Antwort gilt nur, wenn vorher „beschäftigt“ (`02`) zu sehen war oder drei Anläufe dasselbe liefern.
- Die Maus meldet den Akku etwa alle drei Sekunden von selbst: 4K-Serie Report `BB`, N54 Report `07`.
- Die Profile liegen ab `0x600`, jedes 0x400 Byte lang. Die 4K-Serie nutzt hier nur das erste.

### Schutz vor falschem Schreiben

1. Zuerst wird nur gelesen. Passt der Inhalt nicht zur erwarteten Aufteilung, bleibt das Schreiben gesperrt.
2. Vor jeder Änderung wird der Block gelesen, nur das betroffene Byte ersetzt und danach durch Zurücklesen geprüft.
3. Vor der ersten Änderung sichert die App den Zustand als Vorlage „Vor RapooDesktop“.
4. Zurücksetzen auf Werk, Firmware-Update und Koppeln sind nicht eingebaut.

### Offen

- **VT0 Pro 4K:** Die Werte stammen von einer Schwester aus derselben Serie. Das Schreiben ist an einer VT0 Pro 4K noch nicht geprüft.
- **Entprellen bei `GEN_B`:** Eine Quelle nennt „Rohwert minus 2“ Millisekunden, eine andere den Rohwert. Die App rechnet minus 2.
- **Linien begradigen und Zittern glätten, 4K-Serie:** Die Quellen vertauschen die beiden Bits. Die App nimmt Bit 0 für Linien, wie die Mehrheit.
- **Ladezustand bei `N54`:** Die Quellen deuten Byte 7 verschieden. Die App zeigt „lädt“, wenn die Meldung vom Kabel kommt und der Akku nicht voll ist.
- **Bluetooth:** Rapoo-Mäuse haben dort keinen bekannten Kanal für Einstellungen. Die App zeigt den Akkustand aus BlueZ.
- **Makros** in der Maus sind nicht eingebaut.

## Logitech G915

Benutzt werden diese HID++-2.0-Funktionen: `0003` Firmware, `0005` Name, `1000`/`1001`/`1004` Akku, `1814` Verbindungen, `1D4B` Aufwachen, `4522` gesperrte Tasten, `8010` G-Tasten, `8020` M-Tasten, `8040` Helligkeit, `8060` Abtastrate, `8071` Effekte, `8081` Farbe je Taste, `8100` Profile.

- Licht und G-Tasten brauchen den Host-Modus. In dieser Zeit ruht das Profil in der Tastatur, auch dessen eigene Tastenbelegung. Beim Beenden gibt die App die Tastatur wieder frei.
- Den Akkustand in Prozent nimmt die App vom Kernel, wenn er ihn kennt. So zeigen GNOME und RapooDesktop dieselbe Zahl.
- Profile im Speicher der Tastatur lassen sich auswählen, aber nicht bearbeiten.
- Bluetooth und Kabel nutzen dieselben Befehle, sind aber noch nicht an echter Hardware geprüft.
