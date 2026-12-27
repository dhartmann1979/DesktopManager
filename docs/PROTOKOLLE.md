# Protokolle, Quellen und offene Punkte

DesktopManager spricht über Linux `hidraw` direkt mit den Geräten. Diese Seite hält fest, woher das Wissen stammt und was noch niemand an echter Hardware bestätigt hat.

## Quellen

| Projekt | Lizenz | Genutzt für |
| --- | --- | --- |
| [pedro3z0/rapoo-software-linux](https://github.com/pedro3z0/rapoo-software-linux) | MIT | Speicheraufteilung und Befehle der Mäuse |
| [matheusgomes062/rvt](https://github.com/matheusgomes062/rvt) | MIT | N54-Dialekt, an einer VT7 MAX geprüft |
| [nico2525nn/rapoo-control](https://github.com/nico2525nn/rapoo-control) | MIT | 4K-Serie, an einer VT9 Pro 4K geprüft, Modellliste |
| [OpenMouse-Project/mouse-protocol](https://github.com/OpenMouse-Project/mouse-protocol) | AGPL-3.0, nur Fakten | Mäuse von Redragon (Stand `f9aa90b`), Gegenprobe für Rapoo |
| [weaponmasterjax/rapoo-mouse-GUI](https://github.com/weaponmasterjax/rapoo-mouse-GUI) | keine | Gegenprobe |
| [axel-dd/sharkoon-light2-200](https://github.com/axel-dd/sharkoon-light2-200) | GPL-3.0 | Sharkoon Light² 200 (Stand `8b1b8ff`) |
| [glockma98/lindwurm](https://github.com/glockma98/lindwurm) | MIT | Sharkoon Drakonia (Stand `523e175`) |
| [anyc/skiller-ctl](https://github.com/anyc/skiller-ctl) | GPL-3.0 | Sharkoon Skiller Pro+ (Stand `47960f7`) |
| [thiagovespa/sgk3-rgb](https://github.com/thiagovespa/sgk3-rgb) | MIT | Sharkoon Skiller Mech SGK3 (Stand `9891698`) |
| [F1tixx/x600-linux-config](https://github.com/F1tixx/x600-linux-config) | MIT | HXSJ X600, Speicherabbild für die Tests (Stand `0ddc201`) |
| [Lightning-13/rk-m75](https://github.com/Lightning-13/rk-m75) | MIT | Bilder je Taste, an einer RK-M75 `258A:0163` geprüft |
| [eatmyaspirin/rk_m75](https://github.com/eatmyaspirin/rk_m75) | MIT | Profil, Kennung und Versuche mit dem Display, an derselben Fassung geprüft |
| [El-Hondo/rk-studio](https://github.com/El-Hondo/rk-studio), [Thre4dripper/KludgeSmith-MacApp](https://github.com/Thre4dripper/KludgeSmith-MacApp) | MIT | Aufbau des Profils, Effekte, Werte für das Display, an der RK S98 geprüft |
| [jandre0815/rk-r98pro-tools](https://github.com/jandre0815/rk-r98pro-tools) | GPL-2.0, nur Fakten | Gespeicherte Farben und Verhalten bei schwarzen Bildern, an der RK R98 Pro geprüft |
| Gerätedatei `Dev/01AC/KB.ini` von Royal Kludge, gelesen in [3StanTech/RK-Config](https://github.com/3StanTech/RK-Config) | keine, nur Fakten | Kennung, Tastenplan und Fähigkeiten der RK-M75 mit ISO-Tasten |
| [krisgfx9/Wireless-Device-Battery-Monitor](https://github.com/krisgfx9/Wireless-Device-Battery-Monitor), [battery-hub/battery-hub](https://github.com/battery-hub/battery-hub) | GPL-3.0, MIT | Akkufrage an Funk-Empfänger mit Report `13`, an anderen Marken geprüft, bei Royal Kludge noch nicht |
| [Modzeleczek/RazerNariBatteryLevel](https://github.com/Modzeleczek/RazerNariBatteryLevel) | keine, nur Fakten | Akku der Razer Nari (Stand `0540d42`) |
| [indina853/NariMeter](https://github.com/indina853/NariMeter) | MIT | Akku und Ladezustand der Nari (Stand `481977c`) |
| [d22592/NariCTL](https://github.com/d22592/NariCTL) | GPL-3.0 | Licht und Vibration der Nari Ultimate (Stand `6a034ae`) |
| [A1mAssist/OpenSynapse](https://github.com/A1mAssist/OpenSynapse) | AGPL-3.0, nur Fakten | Befehle der drei Nari-Modelle (Stand `4f0d7b7`) |
| [pwr-Solaar/Solaar](https://github.com/pwr-Solaar/Solaar) | GPL-2.0 oder neuer | HID++ 1.0 und 2.0 der Logitech-Geräte |
| [libratbag/libratbag](https://github.com/libratbag/libratbag) | MIT | Profilspeicher der Logitech-Geräte |
| [openrazer/openrazer](https://github.com/openrazer/openrazer) | GPL-2.0 oder neuer | Befehle und Modellliste der Razer-Geräte |
| [gh123man/OpenSnek](https://github.com/gh123man/OpenSnek) | Apache-2.0, nur Beschreibung benutzt | Basilisk V3 Pro über Bluetooth, LED-Nummern der Basilisk-V3-Familie (gelesen am 25.12.2026) |
| razer-updater-extract, Copyright (c) 2026 razer-updater-extract contributors | MIT | Adressen und Prüfsummen der Updater von Razer |
| [silverrrsurferrr/TM-025-Control-Center](https://github.com/silverrrsurferrr/TM-025-Control-Center) | MIT, Copyright (c) 2026 Trevor D | Befehle der Saiggi TM-025 |
| [seerge/g-helper](https://github.com/seerge/g-helper) | GPL-3.0 | Befehle und Modellliste der ASUS-Mäuse |
| [eruption-project/eruption](https://github.com/eruption-project/eruption) | GPL-3.0 | Mäuse und Tastaturen von ROCCAT |
| [CalcProgrammer1/OpenRGB](https://gitlab.com/CalcProgrammer1/OpenRGB) | GPL-2.0 oder neuer | Lage der Leuchten, Profile und Vulcan-Tastaturen, Netzwerkprotokoll des OpenRGB-Servers |
| [kevincardwell/apex-oled](https://github.com/kevincardwell/apex-oled) | keine Angabe geprüft | Gegenprobe zum OLED der Apex 7, kein Quelltext übernommen |
| [milescoviello/apex-oled](https://github.com/milescoviello/apex-oled) | MIT | Bildformat der Apex Pro Gen 3 |
| [g13-linux](https://pypi.org/project/g13-linux/) | keine Angabe geprüft | Bildformat der LCDs von G13, G15 und G510, kein Quelltext übernommen |
| [flozz/rivalcfg](https://github.com/flozz/rivalcfg) | WTFPL | SteelSeries, Quelltext in `desktopmanager/vendor/rivalcfg` |
| [Sapd/HeadsetControl](https://github.com/Sapd/HeadsetControl) | GPL-3.0 | Headsets, als eigenes Programm aufgerufen, dazu die Produkt-IDs |
| [ckb-next/ckb-next](https://github.com/ckb-next/ckb-next) | GPL-2.0 | Bragi-Protokoll von CORSAIR |
| [jurkovic-nikola/OpenLinkHub](https://github.com/jurkovic-nikola/OpenLinkHub) | GPL-3.0 | Modellliste und Gegenprobe für CORSAIR |
| [MoridaDE/mmx200-battery-tray](https://github.com/MoridaDE/mmx200-battery-tray) | MIT | Meldungen des Funk-Adapters von beyerdynamic |
| [Razer Chroma SDK REST](https://assets.razerzone.com/dev_portal/REST/html/index.html), [razerofficial/CChromaEditor](https://github.com/razerofficial/CChromaEditor) | Doku, MIT | Anfragen, Raster und Aufbau der Effekte |
| [SteelSeries/gamesense-sdk](https://github.com/SteelSeries/gamesense-sdk) | Doku | Ereignisse und Zonen von GameSense |
| [CorsairOfficial/cue-sdk](https://github.com/CorsairOfficial/cue-sdk) | Doku | Funktionen und LED-Nummern der Fassungen 3 und 4 |
| [Aurora-RGB/Aurora-Wrappers](https://github.com/Aurora-RGB/Aurora-Wrappers), [Artemis.Plugins.Wrappers](https://github.com/Artemis-RGB/Artemis.Plugins.Wrappers), [LogiLed2Corsair](https://github.com/VRocker/LogiLed2Corsair), [lightfx-extender](https://github.com/Archomeda/lightfx-extender) | verschieden | Namen der Funktionen von Logitech LED und LightFX, Registry-Eintrag. Kein Quelltext übernommen |
| Linux-Kernel: [xpad](https://github.com/torvalds/linux/blob/master/drivers/input/joystick/xpad.c), hid-playstation, hid-nintendo, hid-steam, hid-lg4ff | GPL-2.0 | Namen und Kennungen der Controller aus `xpad.c`, sonst nur Fakten: Namen der Leuchten und Dateien, Bedeutung der Akkustufen |
| [SDL](https://github.com/libsdl-org/SDL) | Zlib | Kennungen und Bauart von Controllern, Ausschlussliste, Akku in den Meldungen von 8BitDo |
| [systemd, udev-builtin-input_id.c](https://github.com/systemd/systemd/blob/main/src/udev/udev-builtin-input_id.c) | GPL-2.0 oder neuer, nur Fakten | Woran ein Joystick zu erkennen ist |
| [xone](https://github.com/dlundqvist/xone), [xpadneo](https://github.com/atar-axis/xpadneo) | GPL-2.0, GPL-3.0, nur Fakten | Akkustufen und Leuchte der Xbox-Controller |
| [new-lg4ff](https://github.com/berarma/new-lg4ff), [hid-tmff2](https://github.com/Kimplul/hid-tmff2) | GPL-2.0, GPL-3.0, nur Fakten | Dateien und Wertebereiche der Lenkräder |
| [stadiaController](https://github.com/imcmurray/stadiaController) | MIT, nur Fakten | Tasten und Eigenheiten des Stadia Controllers über Bluetooth |
| [spacenavd](https://github.com/FreeSpacenav/spacenavd) | GPL-3.0, nur Fakten | Kennungen der 3D-Mäuse, Protokoll 0 am Socket |

Bis auf rivalcfg und die Gerätelisten von Kernel und SDL wurden Fakten über die Protokolle übernommen, kein Quelltext. Von rivalcfg stammen die Modelldaten und die Umrechnung der Werte (Stand `189ff05`, unverändert), das Senden übernimmt DesktopManager.

## Rapoo

| Dialekt | Serie | Report | Lesen, Schreiben, Akku |
| --- | --- | --- | --- |
| `GEN_A` | 4K-Serie, Revision A, auch die VT0 Pro 4K `24ae:1225` | `BA` | `A4`, `A5`, `AA` |
| `GEN_B` | 4K-Serie, Teile der Revision B | `BA` | `B4`, `B5`, `BA` |
| `N54` | VT0 bis VT9, MAX, Air, V2 | `06`, Antwort in Feature-Report `08` | `A4`, `A5`, Akku nur als Meldung |

- Ein Rahmen besteht aus Report-ID, Weg (`FF` Kabel, `A5` Funk), Befehl und Argumenten.
- Der Empfänger verschluckt manchmal Rahmen und liefert dann die alte Antwort. Eine Antwort gilt nur, wenn vorher „beschäftigt“ (`02`) zu sehen war oder drei Anläufe dasselbe liefern.
- Die Maus meldet den Akku etwa alle drei Sekunden von selbst: 4K-Serie Report `BB`, N54 Report `07`.
- Der Empfänger hat nur einen Antwortpuffer. Jede Anfrage sperrt den Knoten deshalb mit `flock`, bis die Antwort da ist. So stören sich App, `status` und `pruefen` nicht.
- N54 am Empfänger: Erreicht er die Maus nicht, meldet er das nicht als „beschäftigt“, sondern lehnt den Befehl ab, und die Akkumeldungen bleiben aus (laut rvt an einer VT7 MAX gesehen). Die App zeigt sie dann als nicht verbunden.
- Die Profile liegen ab `0x600`, jedes 0x400 Byte lang. Die 4K-Serie nutzt hier nur das erste: An einer echten VT0 Pro 4K sind die Plätze dahinter leer oder nicht lesbar.

### Schutz vor falschem Schreiben

1. Zuerst wird nur gelesen. Passt der Inhalt nicht zur erwarteten Aufteilung, bleibt das Schreiben gesperrt.
2. Vor jeder Änderung wird der Block gelesen, nur das betroffene Byte ersetzt und danach durch Zurücklesen geprüft.
3. Vor der ersten Änderung sichert die App den Zustand als Vorlage „Vor DesktopManager“.
4. Beim Ändern der DPI-Stufen gibt es die aktive Stufe zu jedem Zeitpunkt. Sonst passt der Speicher nach einem Abbruch nicht mehr zur erwarteten Aufteilung.
5. Der Selbsttest stellt jeden Wert vor dem nächsten zurück, auch bei Strg+C oder geschlossenem Terminal.
6. Zurücksetzen auf Werk, Firmware-Update und Koppeln sind nicht eingebaut.

### Seitenrad der VT0 Pro 4K

Die Tabelle der Tasten beginnt bei `0x600`, vier Byte je Platz.

| Plätze | Inhalt der echten Maus | Bedeutung |
| --- | --- | --- |
| 0 bis 2, 5, 6 | `03 00 xx 00` | Links, Mitte, Rechts, Vorwärts, Zurück |
| 3 | `08 00 03 00` | Die einzige DPI-Taste, schaltet reihum |
| 4 | `08 00 06 00` | Wohl keine Taste an dieser Maus. Die App bietet sie nicht an und lässt die Bytes stehen. |
| 9, 10 | `FF FF FF FF` | Mausrad hoch und runter |
| 13 | `0A 00 00 00` | Taste auf der Unterseite, schaltet ab Werk die Abtastrate um |
| 11, 12 | `FF FF FF FF` | Seitenrad hoch und runter, an einer echten Maus bestätigt |
| 7, 8 | `07 00 08 00` | Unbekannt. Die Prüfung fragt sie für andere Mäuse mit ab. |

Bekannt ist, dass die Maus ein Seitenrad hat und der Hersteller elf belegbare Funktionen nennt, darunter beide Drehrichtungen. Wo sie im Speicher liegen, sagt keine Quelle. Die Bytes beweisen nichts: In der VT9 Pro 4K ohne Seitenrad stehen dieselben. Deshalb gibt es eine geführte Prüfung, die nur auf Knopfdruck startet:

1. Der Aufbau des Speichers wird noch einmal geprüft. Die Bytes der vier Plätze kommen in `seitenrad-<Gerät>.json` im Zustandsordner.
2. Die Plätze 7, 8, 11 und 12 bekommen F13 bis F16 als `02 00 00 Taste`. Sonst wird nichts geschrieben.
3. Du drehst hoch, dann runter. Die App hört an allen Knoten derselben Maus mit. Welche Taste ankommt, verrät den Platz.
4. Die vier Plätze werden zurückgestellt und zurückgelesen, auch nach Zeitablauf (20 Sekunden je Richtung), Abbruch, Fehler und beim Beenden.
5. Klappt das nicht, weil die Maus schläft, abgezogen wurde oder die App abstürzte, holt die App es beim nächsten Verbinden nach. Sie ersetzt dabei nur ihre eigenen Testtasten.

Kommt nicht aus beiden Richtungen eine Taste an, speichert die App nichts und das Seitenrad bleibt, wie es ist.

**An einer echten VT0 Pro 4K hat die Prüfung am 23.12.2026 beide Richtungen auf den Plätzen 11 und 12 erkannt, und danach gewählte Belegungen wirken.** Offen ist noch, ob die Codes `0B` und `0C` für senkrechtes und seitliches Scrollen dort wirken. Manche Desktops öffnen bei F13 bis F16 etwas, GNOME bei F13 zum Beispiel die Einstellungen. F13 liegt deshalb auf dem unwahrscheinlichsten Platz.

### Offen

- **VT0 Pro 4K:** Das Schreiben von Entprellen, Motion Sync, Glasmodus, Sensorwinkel, Linien, Zittern und Warnlicht ist noch nicht an der echten Maus geprüft, ebenso das Kabel.
- **Abtastrate am Kabel, `GEN_A`:** Die echte Maus hält in Byte 2 den Wert `81`, laut Tabelle 8000 Hz. Das passt nicht zu den 1000 Hz, die der Katalog für das Kabel nennt.
- **Entprellen bei `GEN_A`:** Der Rohwert `08` der echten Maus ergibt nach der Tabelle 4 ms. Das ist plausibel, aber nicht gemessen.
- **Entprellen bei `GEN_B`:** Eine Quelle nennt „Rohwert minus 2“ Millisekunden, eine andere den Rohwert. Die App rechnet minus 2.
- **Linien begradigen und Zittern glätten, 4K-Serie:** Die Quellen vertauschen die beiden Bits. Die App nimmt Bit 0 für Linien, wie die Mehrheit.
- **Ladezustand bei `N54`:** Die Quellen deuten Byte 7 verschieden. Die App zeigt „lädt“, wenn die Meldung vom Kabel kommt und der Akku nicht voll ist.
- **DPI-Taste, 4K-Serie:** Laut Quellen meldet die Maus das mit Report `BD`. An der echten Maus ist das nicht geprüft. Bei offenem Fenster sieht die App zusätzlich im Speicher nach.
- **Bluetooth:** Rapoo-Mäuse haben dort keinen bekannten Kanal für Einstellungen. Die App zeigt den Akkustand aus BlueZ.
- **Makros** in der Maus sind nicht eingebaut.

### Andere Rapoo-Modelle

Büromäuse, Tastaturen und Modelle außerhalb des Katalogs bekommen nie einen Befehl. Die App hört nur zu und zeigt den Akku, wenn eine Meldung in einem der beiden bekannten Formate kommt. Ob ein bestimmtes Büromodell das tut, ist nicht bekannt.

## Logitech G915

Benutzt werden diese HID++-2.0-Funktionen: `0003` Firmware, `0005` Name, `1000`/`1001`/`1004` Akku, `1814` Verbindungen, `1D4B` Aufwachen, `4522` gesperrte Tasten, `8010` G-Tasten, `8020` M-Tasten, `8040` Helligkeit, `8060` Abtastrate, `8071` Effekte, `8081` Farbe je Taste, `8100` Profile.

An einer echten G915 blieb beim Ausschalten einer Animation das letzte Bild stehen, obwohl der Aus-Effekt (`8071`) gesetzt war. Vermutlich lässt er die Farben aus `8081` stehen. Zum Ausschalten färbt die App deshalb erst jede Taste schwarz.

Die echte G915 meldet über `8081` Funktion 0 die Zonen 0–111, 153, 155–158, 180–184 (G1–G5) und 210 (Logo). Nach OpenRGB (`RGBController_LogitechG915.cpp`) ist 153 die Helligkeitstaste, 155 Wiedergabe, 156 Stumm, 157 Weiter, 158 Zurück.

- Licht und G-Tasten brauchen den Host-Modus. In dieser Zeit ruht das Profil in der Tastatur, auch dessen eigene Tastenbelegung. Beim Beenden gibt die App die Tastatur wieder frei.
- Den Akkustand in Prozent nimmt die App vom Kernel, wenn er ihn kennt. So zeigen GNOME und DesktopManager dieselbe Zahl.
- Welle (`04`): Die Dauer ist geteilt. Byte 6 ist die untere, Byte 9 die obere Hälfte, dazwischen stehen Richtung und Helligkeit. So steht es in den Werksprofilen und in OpenRGB.
- Bluetooth und Kabel nutzen dieselben Befehle. Am Kabel ist das Lesen an echter Hardware bestätigt, Bluetooth noch nicht.

### Profilspeicher (`8100`)

Aufbau nach Solaar und libratbag, am 23.12.2026 mit dem ausgelesenen Speicher einer echten G915 (`046d:c33e`) verglichen. Umbenennen ist an der echten G915 bestätigt, die übrigen Änderungen sind nur an nachgebauten Geräten geprüft.

| Sektor | Inhalt der echten G915 |
| --- | --- |
| `0000` | Verzeichnis, je Profil vier Byte: Sektor, eingeschaltet, `FF`. Danach `FF` |
| `0001` bis `0003` | die drei Profile |
| `0004` bis `000F` | leer, bei anderen Geräten auch Makros |
| `0100` bis `0103` | Verzeichnis und Profile ab Werk, nur lesbar und ohne Prüfsumme |

Ein Sektor hat 255 Byte. Die letzten zwei sind CRC-16/CCITT (Startwert `FFFF`) über den Rest.

| Byte im Profil | Bedeutung |
| --- | --- |
| 0 | Abstand der Meldungen in Millisekunden |
| 1, 2, 3 bis 12 | Startstufe, zweite Stufe, fünf DPI-Werte (nur Mäuse) |
| 32 bis 95 | Tasten, vier Byte je Taste. G915: G1 bis G5, dann M1 bis M3 |
| 96 bis 159 | dasselbe mit G-Shift |
| 160 bis 207 | Name, UTF-16 |
| 208 bis 251 | vier Lichter zu je 11 Byte: zwei Zonen, danach dieselben für die Pause mit halber Helligkeit |

- Tasten: `80 01` Maustaste, `80 02` Umschalttasten und Taste, `80 03` Medientaste, `90` Funktion des Geräts (`0D` wählt ein Profil), `FF FF FF FF` frei, `0x` Makro.
- Die App schreibt nur das Verzeichnis und die Sektoren der Profile. Kennt sie Speicher-, Profil- oder Makroformat nicht, fehlt die Seite.
- Löschen schaltet den Eintrag im Verzeichnis aus und leert Name, Tasten und Licht im Sektor. Der Eintrag bleibt stehen, damit die Profile dahinter ihre Plätze behalten. Linksklick und Profilwahl bleiben belegt.
- Vor der ersten Änderung sichert sie alle Profile. Jeder Sektor wird nach dem Schreiben zurückgelesen, nach zwei Fehlversuchen kommt der alte Inhalt zurück.
- Reißt die Verbindung mitten im Schreiben ab, vollendet die App den Sektor beim nächsten Öffnen der Seite.
- Offen: Ob das Gerät ein geändertes aktives Profil nach erneutem Auswählen sofort benutzt, ist an echter Hardware noch nicht geprüft.

## Andere Logitech-Geräte

Ein HID++-2.0-Gerät nennt seine Funktionen selbst. Die App baut daraus die Regler. Lehnt das Gerät eine Funktion beim Lesen ab, fehlt der Regler.

| Bereich | Funktionen |
| --- | --- |
| Akku | `1000`, `1001`, `1004`, `1F20` |
| Zeiger | `2201`, `2202`, `2205`, `8060`, `8061` |
| Rad | `2110`, `2111`, `2120`, `2121`, `2150`, `4600` |
| Tasten | `1B04`, `40A0`, `40A2`, `40A3`, `4521`, `4530`, `4531` |
| Licht | `1981`, `1982`, `1983`, `8070`, `8071`, `8081` |
| Headset | `8300`, `8310` |

- Geräte hinter einem Empfänger findet die App über den Kernel. Kennt er sie nicht, liest sie die Liste der gekoppelten Geräte aus dem Empfänger. Koppeln ist nicht eingebaut.
- Meldet sich ein Gerät mit HID++ 1.0, gibt es Akku, Version und wenige Radoptionen.
- Speichert eine Gaming-Maus ihre Profile selbst, ändert die App erst dann etwas, wenn du „DesktopManager steuert“ wählst.
- Manche Einstellungen vergisst das Gerät beim Ausschalten. Die App setzt nach dem Aufwachen nur die Werte wieder, die du geändert hast.
- `1000` nennt den Akkustand nur beim Entladen. Beim Laden steht dort 0, dann zeigt die App den letzten bekannten Wert.
- Die DPI-Liste von `2201` und `2202` läuft über mehrere Antworten, ein Wert kann an der Grenze zerschnitten sein.
- Zwei gleiche Geräte an einem Empfänger bekommen getrennte Einstellungen, das zweite trägt die Nummer seines Platzes im Namen. An zwei verschiedenen Empfängern gelten sie noch als ein Gerät.
- Der Linksklick lässt sich nicht umlegen, damit die Maus bedienbar bleibt.
- Neuere Headsets sprechen ein anderes Protokoll und fehlen.

## Razer

Feature-Reports mit 90 Byte: Kennung, Länge, Klasse, Befehl, Daten und eine XOR-Prüfsumme über Byte 2 bis 87. `razer_models.json` nennt je Modell Interface, Kennung, Funktionen und Effekte. Die Liste entstand aus dem OpenRazer-Treiber.

- Ein Modell außerhalb der Liste bekommt keinen Befehl.
- Atmen und Sterne kennen drei Arten, Byte für Byte wie in `razerchromacommon.c`: eine Farbe, zwei Farben, zufällig. Jede Zone bekommt ihren eigenen Befehl, deshalb kann sie einen eigenen Effekt zeigen.
- `razer_places.json` nennt je Maus, welche LED zu Rad, Logo und Streifen gehört, in der Reihenfolge aus OpenRGB (`RazerDevices.cpp`). Wo der Streifen beginnt und in welche Richtung er läuft, steht dort nicht. In der Zeichnung läuft er von vorn links hinten herum nach vorn rechts.
- Bilder des Lichtstudios warten nicht die volle Pause des Modells ab, sondern sehen alle 4 ms nach der Antwort, so ähnlich wie OpenRGB (alle 2 ms).
- Läuft der OpenRazer-Dienst, greifen beide auf dasselbe Gerät zu. Dann bitte nur ein Programm benutzen.
- Die Helligkeit einiger Modelle lässt sich nicht abfragen. Dann steht dort, was zuletzt in der App gewählt wurde.
- Matten, Sockel und anderes Zubehör nehmen Farben laut OpenRazer erst im Treibermodus an. Er wird beim ersten Ändern eingeschaltet.
- Headsets nutzen andere Protokolle und werden nur angezeigt.
- Farbe je Taste, Makros und Tastenbelegung sind nicht eingebaut.
- Die Basilisk V3 Pro lehnt die Helligkeit für LED `00` ab. Ihre LEDs sind `01` Mausrad, `04` Logo und `0A` Leuchtstreifen. Lehnt ein Modell eine Zone ab, geht es mit den übrigen weiter.
- Die volle Version nennt Klasse `00`, Befehl `87` mit Länge 8 in den ersten drei Bytes, die des Empfängers Befehl `93`. So fragt auch Razers Updater. Benutzt wird das nur bei der Basilisk V3 Pro.

**Bluetooth:** Die Basilisk V3 Pro meldet sich als `068E:00AC`. Eingestellt wird sie über den Dienst `52401523-F97C-7F90-0E7F-6C6F4E36DB1C`, Anfragen gehen an `…1524…`, Antworten kommen als Meldung von `…1525…`. Eine Anfrage besteht aus Nummer, Länge, zwei Nullen und einem Schlüssel aus vier Byte, danach folgen die Daten in Stücken zu 20 Byte. Im Kopf der Antwort steht der Stand in Byte 7: `02` erledigt, `03` abgelehnt, `05` unbekannt.

| Schlüssel lesen | Schlüssel schreiben | Daten |
| --- | --- | --- |
| `0B 84 01 00` | `0B 04 01 00` | aktive Stufe, Anzahl, fünfmal Kennung, DPI waagerecht und senkrecht (Little Endian), zwei Byte Rest |
| `00 81 00 00` | | Firmware, drei Byte |
| `05 84 00 00` | `05 04 00 00` | Schlafzeit in Sekunden, Little Endian |
| `05 81 00 01`, `05 85 00 01` | | Akku von 0 bis 255, lädt ja oder nein |
| `10 85 01 LED` | `10 05 01 LED` | Helligkeit |
| `10 83 00 LED` | `10 03 00 LED` | zehn Byte, mit Nullen aufgefüllt: `01 00 00 01`, Rot, Grün, Blau für eine Farbe, `03` für den Farbkreis, `04`, Richtung, `28` für die Welle |

Die feste Farbe ist von OpenSnek an der Basilisk V3 Pro geprüft, Farbkreis und Welle an Schwestermodellen (Naga V3 Pro, Basilisk Mobile) mit demselben Befehl. Die Basilisk V4 HyperSpeed bestätigt Licht, übernimmt es aber nicht. Deshalb liest die App jede Änderung zurück und meldet einen Fehler, wenn sie nicht ankam. Im Schlüssel steht an dritter Stelle der Platz: `00` gilt nur bis zum Ausschalten. In gespeicherte Profile schreibt die App nicht.

Die App spricht dafür selbst mit BlueZ (`core/bluez.py`). Sie koppelt und verbindet nichts.

## Saiggi TM-025

Empfänger `04F3:026D`, `026E` und `026F`. Die Kennung `04F3` gehört dem Chip-Hersteller Elan und steckt auch in Touchpads. Deshalb prüft die App erst, ob der Empfänger sich im Report `05` als „1010“ meldet, und schreibt sonst nichts.

- Befehle gehen als Feature-Report `06` mit Zähler und Prüfsumme hinaus. Danach nennt derselbe Report eine Quittung.
- Akku, DPI-Stufe und Abtastrate kommen von selbst im Report `04`.
- Koppeln und Firmware sind bekannt, aber absichtlich nicht eingebaut.

## SteelSeries

Die Mäuse nehmen Befehle an und lassen sich nicht auslesen. Nur Akku und Firmware beantworten einige Modelle. In den Tests nimmt jeder Eintrag jeden angebotenen Wert an.

## ASUS

Rahmen von 64 Byte. `12 xx` liest, `51 xx` ändert, `50 03` speichert, `FF AA` heißt abgelehnt. `asus_models.json` entstand aus den Modellklassen von G-Helper (Stand `ddece35`), Abweichungen älterer Modelle stehen dort als `quirks`. Meldet die Maus mit `12 xx` von selbst etwas, liest die App neu. Am Omni-Empfänger `1ACE` nennt der Report `01 A0` die gekoppelte Maus. In den Tests nimmt jedes Modell jeden Wert an und liefert ihn beim Auslesen wieder.

## Redragon

- **Kabelmäuse mit Holtek-Chip (`04D9`):** Feature-Report 2 mit 16 Byte. `F3` schreibt, `F2` liest, `F5` öffnet und schließt die Sitzung, `F1` übernimmt die Werte. Die Zahl der DPI-Stufen liegt fest.
- **M690 PRO und M910-KS (`258A:002E`, `258A:002F`):** Feature-Report 5 nimmt Befehle an, Report 8 liefert Blöcke von 154 Byte (Werte) und 88 Byte (Tasten). Befehl `01` nennt das Modell. Nur bei bekannter Antwort wird geschrieben.
- **M719 RGB-PRO (`25A7:FA7E`, `25A7:FAB0`):** Pakete von 17 Byte mit der Quersumme `55`. Befehl `08` liest und `07` schreibt den Speicher, `04` nennt den Akkustand. Befehl `09` setzt die Maus zurück und kommt in der App nicht vor.

## ROCCAT und Turtle Beach

Quellen sind Eruption (Stand `4884ace`) und OpenRGB (Stand `a4d6ce2`). Eingestellt wird über Feature-Reports.

| Report | Bedeutung |
| --- | --- |
| `04` | Byte 1 ist `01`, sobald das Gerät bereit ist |
| `06` | Profil der Maus, die letzten zwei Bytes sind die Summe aller anderen |
| `09`, erste Vulcan-Reihe `0F` | Firmware, bei Tastaturen in Byte 6 das Layout |
| `0D` | Farben der Maus, werden nicht gespeichert |
| `0E`, erste Vulcan-Reihe `15` | eigenes Licht oder Farben vom Rechner |
| `11`, erste Vulcan-Reihe `0D` | gespeicherter Effekt der Tastatur |

- **Tastaturen:** Die Farben je Taste gehen in Paketen zu 64 Byte mit `A1` an einen zweiten Knoten. Welche Leuchte zu welcher Taste gehört, steht in `roccat_keys.json`. Die Tastatur verrät ihren Effekt nicht, die App merkt ihn sich.
- **Profil der Mäuse:** Die App liest es, ersetzt nur die betroffenen Bytes und prüft danach, ob die Maus sie übernommen hat. Hat es eine andere Länge als erwartet, schreibt die App nichts.
- **Kone Pro Air:** `90 0A` liefert den Akku in Byte 10, `90 70` den Funk. **Kain 200:** `08 03 40` liefert ihn in Fünfteln.
- **Licht der Funkmäuse:** Es ist kein Befehl bekannt, der ihnen ihr eigenes Licht zurückgibt. Deshalb bleibt es unverändert.
- **Kova:** Farben gehen nur über das gespeicherte Profil. Die Modelle werden deshalb nur angezeigt.
- **Kone EMP, Pure und XTD** übernimmt libratbag.

Nicht an echter Hardware geprüft:

- **DPI der Kone XP:** Einheit 50 DPI, abgeleitet aus den Werten ab Werk.
- **Zurückgeben des Lichts** mit `0E` bei Kone AIMO, Kone Pure Ultra und Kain 100: belegt ist es nur für Burst, Kone Pro und Kone XP.
- **Kone Pure Ultra:** Eruption schreibt ohne Prüfsumme. Die App rechnet sie nur nach, wenn die Maus eine benutzt.
- **Tempo der Burst und Kone Pro:** Die Quelle nennt 11 als schnellsten Wert, bei der Kone XP ist es 1.

## CORSAIR

Kabellose Mäuse und Tastaturen am Slipstream-Empfänger oder am Kabel, Interface 1, Rahmen von 64 Byte ohne Report-ID.

- Anfrage: `08 | Platz`, `02`, Wert. Antwort: Platz, `02`, Fehler (`00` heißt gut), ab Byte 3 der Wert, niedriges Byte zuerst. Platz 0 ist der Empfänger selbst oder das Gerät am Kabel.
- Gelesen werden Akku in Zehntelprozent (`0F`), Laden (`10`, 1 heißt ja), Kennung (`11`, `12`), Firmware (`13`) und am Empfänger die belegten Plätze als Bits (`36`).
- Die App schreibt nichts. Einstellungen nimmt ein Gerät erst an, wenn ein Programm es ganz übernimmt (Wert `03` auf 2). Dann müsste es auch Tasten und Licht selbst bedienen.
- Offen: ckb-next und OpenLinkHub übernehmen das Gerät, bevor sie den Akku lesen. Für die Virtuoso-Headsets ist belegt, dass es auch ohne geht. Für Mäuse und Tastaturen fehlt der Nachweis an echter Hardware.
- Antworten nennen den gefragten Wert nicht. Läuft gleichzeitig ckb-next oder OpenLinkHub, können sich die Programme stören.

## Sharkoon und HXSJ

- **Light² 200** (`2EA8:2203`): 64 Byte über Report `04`, `A0 01 01` liest, `A0 01 02` schreibt alle Werte auf einmal.
- **Drakonia** (`04D9:A067`): Feature-Report `07`, der Inhalt ist verwürfelt. Antworten gibt es nicht.
- **Skiller Pro+** (`04D9:A096`): Feature-Report `07`, unverschlüsselt, ohne Antwort.
- **Skiller Mech SGK3** (`0C45:8513`): 64 Byte über Report `04` mit Prüfsumme, lesbar.
- **HXSJ X600** (`1BCF:08A0`): Feature-Report `04`. Die App liest die 258 Byte Speicher, ändert nur die nötigen Bytes samt Prüfsumme und schreibt alles zurück.

`04D9`, `0C45` und `1BCF` gehören den Chip-Herstellern. Dort zählen nur diese genauen Produkt-IDs.

## Royal Kludge RK-M75

`258A:01AC`, in der Modellliste von RK „RK-M75N ISO Return Keyboard“. Alles geht über Feature-Report `09` an Interface 1, 520 Byte: `09`, Befehl, Teil, Profil, `01 00`, Länge (zwei Byte, niedriges zuerst), Daten.

| Befehl | Was | Gespeichert |
| --- | --- | --- |
| `82` | Kennung (6 Byte) und Firmware (Byte 8 und 9). Diese Fassung meldet `06 00 00 00 00 1E` | |
| `84`, `04` | Profil mit 128 Byte lesen und schreiben, Ende `5A A5` | ja |
| `86`, `06` | Farben je Taste lesen und schreiben: 126 Rotwerte, dann Grün, dann Blau | ja |
| `08` | ein Bild: 126 mal Rot, Grün, Blau | nein, hält etwa eine Sekunde |
| `0B` | Lautstärke, CPU, Speicher, Jahr (zwei Byte), Monat, Tag, Stunde, Minute, Sekunde, Wochentag (Sonntag ist 0), drei Nullen | nein |

- **Profil:** 9 eigene Farben an, 10 Effekt, 15 Sperre der Super-Taste, 17 WASD und Pfeiltasten, 24 Schlafzeit in halben Minuten. Steht in Byte 5 eine 0, hat jeder Effekt ab 56 zwei eigene Bytes: Helligkeit (0 bis 20), dann Tempo und Farbe je in einem halben Byte. Steht dort eine 1, gelten 6, 7 und 8 für alle.
- Die App schreibt nur, wenn die Kennung stimmt. Vor jeder Änderung liest sie das Profil, danach prüft sie es.
- **Leuchten:** Spalte mal sechs plus Reihe. Für die Reihe über der Leertaste nennt die Gerätedatei zwei Zählungen: „<“ auf 76 und Y ab 10, oder „<“ auf 10 und Y ab 16. An der baugleich gezählten S98 mit ISO-Tasten gilt die erste.
- **Display:** Die Gerätedatei sieht Befehl `0B` alle zwei Sekunden vor, aber keinen Bildschirm für Bilder (`ShowScreen` und `siScreen` fehlen, bei Modellen mit Bildern stehen sie da). An einer echten M75 `0163` blieben die Bildbefehle `0C` und `0D` ohne jede Wirkung.
- **Akku am Funk-Empfänger** (`258A:0148`, `258A:0150`): Report `13` mit 20 Byte, das letzte ist die Summe der anderen. `13 4A 01` oder `13 4A 00` fragt, die Antwort ist `13 CA 01 00 02`, Prozent, Zustand (oberes Halbbyte: lädt). Von selbst kommt `13 0A 01 00 04 05`, Prozent, Zustand. `13 05 01` nennt die Kennung ab Byte 5. Nach drei Fragen ohne Antwort wartet die App fünf Minuten oder bis zur nächsten Meldung.
- **Einstellungen am Funk-Empfänger**, abgelesen aus RKs Webprogramm: `13 44 01` holt dieselben 128 Byte wie am Kabel. Sie kommen in zehn Nachrichten: `13 44`, Anzahl, Nummer, Länge, bis zu 14 Byte. Geschrieben wird gleich aufgebaut mit `13 04`, jede Nachricht wird mit `04` bestätigt. Ist in der Anzahl das oberste Bit gesetzt, schickt die App den Teil noch einmal. Bilder ohne Speichern kennt dieser Weg nicht, gespeicherte Farben (`02`) benutzt die App hier nicht.
- **Bluetooth:** RKs Webprogramm kennt für die M75 nur Kabel und Funk-Empfänger, einen Weg zum Einstellen über Bluetooth gibt es dort nicht. Eine echte M75 meldet sich dort als „RK-M75RGB“ mit der Kennung `046D:B35A`, die eigentlich Logitech gehört. Die App geht deshalb nach dem Namen. Den Akku nennt sie über den üblichen Bluetooth-Dienst.
- **Firmware-Datei mit Funk-Chip** (`.upf`, 247036 Byte): Kopf mit 128 Byte im Klartext (`5A A5 BLESINO`, Kennung, Version), danach verschlüsselt in Blöcken zu 8 Byte. Gleiche Blöcke ergeben gleichen Geheimtext, der Füllblock kommt 8407-mal vor. Der Updater schickt sie unverändert in Paketen zu 1024 Byte mit CRC-16 (YMODEM) über Report `06`, eine Entschlüsselung ist in ihm nicht zu finden. Demnach steckt der Schlüssel im Bootloader der Tastatur, und aus der Datei lässt sich nichts über die Befehle lernen. DesktopManager schreibt diese Firmware nicht.
- An einer echten `01AC` zeigt das Display aus `0B` nur die Lautstärke, weder Uhrzeit noch Auslastung. Die App schickt für CPU und Speicher deshalb 0.
- **Lesebefehle an einer echten `01AC` (27.12.2026, Firmware V5000, am Kabel, Display zeigte 100 %):** `80` bis `92` einmal mit Länge `80` gefragt. Belegt sind `82`, `83` (Tastenbelegung, HID-Codes) und `84`. `85` bis `89` antworten mit Nullen. Die übrigen liefern nur Reste einer Farbfolge aus dem Speicher. Keine Antwort enthält den Wert 100. Bei `93` kam ein USB-Fehler (Errno 71), deshalb endet der Durchlauf dort. Danach antwortete die Tastatur wieder normal, das Profil war unverändert.
- **Version:** Byte 8 und 9 aus `82` sind an dieser Tastatur `50 00`, passend zu `bcdDevice`. RK benennt seine Updates genauso, zum Beispiel `V5006`.
- **Firmware des Tastatur-Chips** (SH68F90, 60 KB, Updater `V5008` für `01AC` und `V60.08` für `02E6`, 27.12.2026 zerlegt; `V5008` passt nicht zu jeder `01AC`, siehe GEDAECHTNIS.md): Kopf `5A A5 SINO`, Hersteller, Kennung, Länge, danach das Programm in verschlüsselten Blöcken zu 8 Byte (TEA, der Schlüssel steht dahinter). Der Updater entschlüsselt sie selbst, deshalb ist der Inhalt lesbar.
  - Lesen kann V5008 am Kabel nur `82`, `83`, `84`, `85` und `8A`. Ein Akkubefehl ist nicht dabei, und `86` fehlt.
  - Schreiben: `03` Tasten, `04` Profil, `05` Makros, `06` Farben je Taste, `08` Bild, `0A` Farben der Effekte, `0B`. Aus `0B` nimmt das Programm nur das erste Byte, die Lautstärke.
  - Ablauf des Updates über Report `05` und `06`: löschen (`05 45`), 30 Seiten zu 2048 Byte schreiben, alles zurücklesen, freigeben (`05 55`), neu starten (`05 5A`). Die obersten 4 KB des Chips gehören nicht zum Abbild.
  - Umschalten mit `05 75 00 00 00 00` an die laufende Tastatur. Der Bootloader meldet sich als `0603:1020` mit Report `05` (6 Byte) und `06` (2050 Byte). Lesen: `05 52 00 00 00 F0`, dann je Seite Report `06`, Byte 1 ist `72`. Schreiben: `05 57 00 00 00 F0`, dann je Seite `06 77`. RK schreibt die erste Seite zuerst mit leerem ersten Byte und am Ende noch einmal ganz. Denselben Bootloader beschreibt [sinowealth-kb-tool](https://crates.io/crates/sinowealth-kb-tool) (MIT), dort sind mehrere andere RK-Modelle erprobt.
  - Linux legt für `0603:1020` keinen hidraw-Knoten an, an einer echten M75 gesehen (27.12.2026): Die USB-Beschreibung nennt null Endpunkte, `usbhid` bricht mit „couldn't find an input interrupt endpoint“ ab. DesktopManager schickt die Reports deshalb selbst über `/dev/bus/usb` (`core/usbraw.py`), so wie das Werkzeug oben über libusb.
  - Nach `05 75` bleibt eine echte M75 auch nach dem Umstecken im Bootloader. Zurück geht es mit `05 55` und `05 5A`.
  - An derselben M75 brach das Auslesen nach `05 55` acht Mal mit EPROTO ab, immer an anderer Stelle (`0000` bis `6800`). Laut Besitzer lag es am Kabel, danach klappte es hinter ebenso vielen Hubs in 0,4 Sekunden je Durchgang. Nach einem Abriss lief der nächste Befehl stets in die Wartezeit, der übernächste kam an. So ging auch `05 5A` verloren. DesktopManager wiederholt es deshalb und startet beim Zurückholen ohne Auslesen neu.
  - `05 5A` endet auch bei Erfolg mit EPROTO.
  - RKs Updater beginnt das Vergleichen bei einem Fehler neu, bis zu zehnmal, ohne neu zu löschen. DesktopManager macht das dreimal und liest vor dem Löschen zweimal aus.
  - `05 55` macht das Programm startbar und erlaubt, es ohne Löschen auszulesen. DesktopManager schickt es deshalb nur, wenn das alte Programm noch läuft oder das neue verglichen ist (`core/sinowealth.py`).
  - RKs Updater schreibt danach noch acht Byte ab `FF80` neu, darunter die Kennung. DesktopManager lässt das weg, weil es den Bereich des Bootloaders berührt und die Kennung gleich bleibt. Das Werkzeug oben kommt auch ohne aus.
- **Fassungen der M75** laut Web-Treiber von RK (`drive.rkgaming.com`): `0163` US, `01AC` UK, `02C0` ES, `02C3` PT, `02E5` FR, `02E6` DE. Die Tastenbelegung ab Werk ist in den Firmwares für UK und DE Byte für Byte gleich, nur auf der Fn-Ebene unterscheidet sich die rechte Umschalttaste.
- **Tastenprüfung:** Die App zeigt mit `08` je eine weiße Leuchte. Das Ergebnis steht in den eigenen Einstellungen der App (`keymap`), nicht in der Tastatur.
- **Tastenplan:** An einer echten `01AC` mit der geführten Prüfung bestätigt (27.12.2026). Alle 82 Tasten haben eine Leuchte, Leuchte 88 gibt es nicht. In der Reihe über der Leertaste stimmt die Zählung mit „<“ auf 10 und Minus auf 70.
- **Wer das Display steuert:** Aus der ausgelesenen V5000 gelesen (nur Analyse, nichts daran geändert). Im Prozessor der Tastatur stehen weder Schrift noch Bilder. Er spricht über eine serielle Leitung mit einem zweiten Baustein, Rahmen `5A Befehl Länge Daten Prüfsumme`. Dreh am Knopf (`B1`), Wahl der Verbindung (`B7`), Schlaf (`B6`) und Lautstärke (`C4`) gehen als ein Byte dorthin. Menü und Anzeige liegen also sehr wahrscheinlich in diesem zweiten Baustein, dessen Firmware nicht vorliegt.
- **Befehl `0B`:** Die V5000 liest daraus nur das erste Byte, die Lautstärke, und reicht es als `C4` weiter. Uhrzeit, CPU und Speicher verwirft sie. Eine geänderte Firmware der Tastatur könnte daran nichts ändern, solange der zweite Baustein kein anderes Paket kennt.
- **Tempo:** Beide USB-Endpunkte der V5000 melden 1 ms, also schon 1000 Abfragen je Sekunde.
- Offen: die gespeicherten Farben und das Profil an einer echten `01AC`, die Akkufrage an einem echten Empfänger, ein Akkustand am Kabel, die Tastenbelegung (Befehl `03`), Licht über Funk.

## Razer Nari

Funk-Adapter `1532:051A` (Ultimate), `051C` (Nari) und `051E` (Essential), Feature-Report `FF` mit 64 Byte: `FF 0A 00`, `FD` lesen oder `FF` schreiben, `04`, Bereich, `F1`, Länge, Befehl, Daten.

- Der Adapter reicht die Frage per Funk weiter. Beginnt die Antwort mit `FF 01`, ist es eine alte Kopie. Die App fragt dann nach.
- Akku: Bereich `12`, Befehl `05`. Eine Spannung von 0 mV heißt, dass das Headset aus ist.
- Belegt ist das Protokoll an Nari und Nari Ultimate. Für die Essential führt OpenSynapse dieselben Befehle, ein Nachweis an einem echten Gerät fehlt.
- Befehle zum Koppeln sendet die App nie.

## Headsets über HeadsetControl

Die App ruft `headsetcontrol -o json` auf, höchstens einmal je Minute, und baut aus `capabilities` die Regler. Geprüft gegen den Stand `580e62d` mit dem eingebauten Testgerät. Ändern geht einzeln, zum Beispiel mit `--sidetone 64`, bei mehreren Headsets mit `-d VID:PID`.

- Nur Mithörton, Klangbild, Rauschfilter und Lautstärke lassen sich bei manchen Modellen auslesen. Alles andere merkt sich DesktopManager.
- Meldet das Programm keinen Akkustand, gilt das Headset als ausgeschaltet. Dann fragt die App alle 20 Sekunden nach.
- Logitech-Headsets mit HID++ bedient DesktopManager selbst.
- Der parametrische Equalizer, der Benachrichtigungston und die Belegung der ANC-Taste sind nicht eingebaut.

## OpenRGB

Licht, das die App nicht selbst steuern kann, kommt vom OpenRGB-Server auf `127.0.0.1:6742`. Jedes Paket beginnt mit `ORGB`, Gerät, Befehl und Länge. Beide Seiten nennen ihre Fassung, die App spricht höchstens Fassung 5. Der Server antwortet auch in neueren Versionen in der gewünschten Fassung.

- Zugeordnet wird über den hidraw-Knoten, den OpenRGB nennt. Beleuchtet die App ein Gerät selbst, übergeht sie den Eintrag von OpenRGB. Dasselbe gilt für alles an einem Empfänger mit mehreren Geräten und für Geräte, die gerade ein Firmware-Update bekommen.
- Nach jeder Änderung liest die App nach, ob OpenRGB sie übernommen hat. Der Befehl zum dauerhaften Speichern (`1102`) kommt nicht vor. Manche Effekte speichert ein Gerät trotzdem von selbst.
- Einzeln gefärbt wird nur in Modi, die nicht jedes Bild im Gerät speichern. Danach stellt die App den vorigen Effekt wieder her.
- Die Tests laufen gegen einen Server, der nach dem Quelltext (Stand `a4d6ce2`) nachgebaut ist, in den Fassungen 1, 3, 4, 5 und 6.

## Lichtstudio

Jede Geräteklasse nennt in `caps["leds"]` ihre LEDs mit Lage in Tastenbreiten und nimmt über `draw()` ein Bild entgegen. `core/studio.py` rechnet, `Manager.show_frame()` verteilt. Es zählt immer nur das neueste Bild, und nur an Geräte aus den Modelllisten.

| Geräte | Befehl | Gespeichert |
| --- | --- | --- |
| Logitech je Taste | HID++ 0x8081: Funktion 1 (vier Tasten), 6 (dreizehn Tasten einer Farbe), 7 (anzeigen) | nein |
| Logitech je Zone | 0x8071 oder 0x8070, Byte 12 der Nachricht ist 0 | nein |
| Razer | eigene Bilder je Reihe: 0x0F/0x03, 0x03/0x0B oder 0x03/0x0C, danach einschalten mit 0x0F/0x02 oder 0x03/0x0A. Raster aller Modelle in `razer_matrix.json`, erzeugt aus openrazer 3.7.0 | nein |
| SteelSeries-Mäuse | Farbbefehl aus rivalcfg ohne den Speicherbefehl danach | nein |
| SteelSeries Apex | Feature-Report 0x3A, 0x40 oder 0x61 mit Taste und Farbe, 0x3B oder 0x41 gibt zurück | nein |
| ASUS | Farbe je Zone ohne 0x50 0x03 | nein |
| Royal Kludge RK-M75 | Feature-Report 0x09, Befehl 0x08, alle 0,25 Sekunden wiederholt | nein |

Ändert man bei SteelSeries oder ASUS während des Lichtstudios etwas anderes, speichert das Gerät alles, was gerade gilt. Deshalb zeigt die App davor kurz das eigene Licht und danach wieder das Bild.

Für den Effekt „Tastendruck“ öffnet `core/strokes.py` die Tastaturknoten ein zweites Mal, nur zum Lesen. Wo im Report die Tasten stehen, sagt der Report-Descriptor. Der Thread läuft nur, solange eine Szene mit diesem Effekt gezeigt wird, und endet sonst nach drei Sekunden.

## Spiele

`core/games` nimmt Farben an und übersetzt sie in ein `Frame`: Tasten nach HID-Code, alles andere auf einer Fläche von 0 bis 1. Das Lichtstudio zeigt es statt der Szene. Alle Anschlüsse liegen auf `127.0.0.1`. Anfragen mit `Origin` oder fremdem `Host` werden abgelehnt, damit Webseiten nicht herankommen.

| Anschluss | Was |
| --- | --- |
| 54235 | Razer Chroma als REST, eine Sitzung endet 15 Sekunden nach dem letzten Lebenszeichen |
| 54237 | SteelSeries GameSense, Adresse aus `coreProps.json`. Unter `/spielstand/cs2` und `/spielstand/dota2` die Game State Integration von Valve |
| 54238 | Brücken aus `tools/bruecke`: je Zeile ein JSON-Objekt, höchstens 30 je Sekunde |
| 6742 | OpenRGB-Server in Fassung 4, ab Werk aus |

Unter Proton ist `127.0.0.1` derselbe Rechner. Eingerichtet wird je Umgebung: `RzChromaSDK64.dll`, `RzChromaSDK.dll` und `LightFX.dll` in `system32` und `syswow64`, `LogitechLed.dll` in `Program Files/DesktopManager` mit dem Registry-Eintrag, über den der Logitech-Wrapper im Spiel sie findet, und `coreProps.json`. Vorhandene Dateien bekommen die Endung `.vor-desktopmanager` und kommen beim Ausschalten zurück.

Geprüft unter Wine 9 mit eigenen Testprogrammen, je Brücke in 64 und 32 Bit, samt Registry und Entfernen. Offen: fertige Spiele, Effekte, die auf Tastendrücke warten (Chroma „Reactive“ bleibt dunkel), Bildschirme und Vibration über GameSense.

## Displays

| Geräte | Befehl |
| --- | --- |
| Apex mit OLED | Feature-Report 0x61 mit 640 Byte, Zeile für Zeile, links das höchste Bit. Apex Pro Gen 3 in Seiten zu acht Zeilen, oben das niedrigste Bit |
| G13, G15, G510 | Ausgabe-Report 0x03 mit 992 Byte: 32 Byte Kopf, danach Seiten zu acht Zeilen |

Offen: Apex Pro TKL 2023 und Gen 3, Apex Pro TKL ab Firmware 1.19.7, Arctis Nova Pro, Logitech G19. Für sie fehlt eine belegte Quelle, deshalb sendet die App ihren Displays nichts.

Lichtstudio und Displays sind bisher nur mit nachgebauten Geräten geprüft.

## Ton

Lautstärke und Mikrofon laufen über `pactl`, also PipeWire oder PulseAudio. Ein Headset zählt, wenn Marke und Bauform oder Name passen, denn ASUS baut unter derselben Kennung auch den Klang von Mainboards.

## Equalizer auf dem Rechner

Je Headset startet die App `pipewire -c` mit dem Modul filter-chain: ein Vorverstärker und zehn Glockenfilter (`bq_peaking`, 31 Hz bis 16 kHz, Güte 1,41). `filter.smart` und `filter.smart.target` sorgen dafür, dass WirePlumber (ab 0.5) den Filter nur vor den Ausgang dieses Headsets hängt. Änderungen gehen mit `pw-cli s <Name> Props` an den laufenden Filter. Der Vorverstärker senkt um den höchsten Punkt der berechneten Gesamtkurve ab.

- Gemessen am 23.12.2026 mit PipeWire 1.6.2 und WirePlumber 0.5.13 an einem nachgebauten Ausgang mit dem Namen des MMX-100-Adapters: 1-kHz-Ton mit drei Kurven auf 0,01 dB wie berechnet, eine Änderung braucht rund 20 ms, ausgeschaltet kommt der Ton unverändert an. Nach einem Absturz des Filters startet ihn die App neu, nach einem Absturz der App bleibt keiner übrig.
- Unter PulseAudio und älterem WirePlumber bietet die App ihn nicht an.

## beyerdynamic

Der Funk-Adapter des MMX 200 wireless (`2E50:002F`) meldet im Report `55`, ob das Headset verbunden ist (Byte 2: `00` ja, `01` nein). Am Kabel meldet es sich als `2E50:002D`. Einen Akkustand nennt der Adapter nicht. Die App sendet ihm nichts.

Der Funk-Adapter des MMX 100 wireless (`2E50:003C`) bietet nur Ton und Medientasten (Reports `01` und `03`), am 23.12.2026 an einem echten Gerät nachgesehen. Das Headset selbst sendet aber ungekoppelt über Bluetooth LE aus, auch während der Ton über den Adapter läuft. Name `MMX 100 wireless`, Herstellerdaten `03F4`, 27 Byte:

```
5b 12 00 00 00 22 bb xx xx xx 00  94  00 00 d4 01 00 00 00  4c 86 50 b3 29 3a 23 8c
```

- Byte 11: Prozent in den unteren sieben Bits, Bit 7 heißt „Ladekabel steckt“ und ist auch bei vollem Akku gesetzt: `64` ohne Kabel, `e4` mit, auch bei grüner Ladeleuchte. Unter 100 Prozent zeigt die App dann „am Kabel, lädt“, bei 100 „voll, am Ladekabel“. Gefunden am 23.12.2026 an einem echten Headset: ohne Kabel fiel der Wert von `14` auf `0a`, mit Ladekabel wurde daraus `8a` und in 35 Minuten nach und nach `b2`, also 50 Prozent. Das Headset nennt nur Zehnerschritte.
- Die letzten acht Bytes ändern sich mit dem Akkustand, Byte 14 selten und nicht mit dem Kabel. Ihre Bedeutung ist offen.
- Google Fast Pair (`FE2C`) sendet es ebenfalls, dessen Akkufeld bleibt aber auf 0. Einen Akku-Dienst (`180F`) gibt es nicht.
- Equalizer: Die App von beyerdynamic stellt ihn über Bluetooth ein, gespeichert wird er laut Testbericht im Headset. Am Adapter gibt es dafür nichts: Die USB-Audio-Beschreibung nennt nur Lautstärke und Stummschalten, der HID-Teil nur Tasten und Leuchten. Wie die Handy-App ihn über Bluetooth überträgt, ist offen. Öffentliche Beschreibungen gibt es nur für ältere Modelle von beyerdynamic mit anderer Technik.
- Die App hört alle 30 Sekunden etwa eine Sekunde lang mit `bluetoothctl scan le` zu, bei offenem Fenster alle 5 Sekunden. Läuft Ton eines anderen Geräts über Bluetooth, sind es fünf Minuten und eine Minute, damit das Suchen ihn nicht stört. Am echten Headset kamen Abziehen und Einstecken des Kabels jeweils bei der nächsten Suche an, 75 von 76 Suchen fanden es nach einer Sekunde, die eine ohne Fund lag beim Ausschalten. Rein passives Mithören (`AdvertisementMonitor`) geht nur, wenn BlueZ mit `Experimental` läuft. Sie koppelt und verbindet nichts.

## Notebook, Trackpoint, Touchpad und Stift-Tablets

Erkannt wird alles aus `/proc/bus/input/devices`: Trackpoint an `INPUT_PROP_POINTING_STICK` oder dem Namen, Touchpad an `BTN_TOOL_FINGER` mit `INPUT_PROP_POINTER`, Stift an `BTN_TOOL_PEN`. Eine Notebook-Tastatur gibt es nur, wenn das SMBIOS eine tragbare Bauform nennt (`chassis_type` 8, 9, 10, 14, 30, 31 oder 32). Sondertasten sind die Tasten, die Treiber am Bus `0019` anmelden, etwa `ThinkPad Extra Buttons`.

| Was | Weg | Quelle |
| --- | --- | --- |
| Stufe des Tastaturlichts | `/sys/class/leds/*kbd_backlight*/brightness`, ohne Schreibrecht `SetBrightness` an `org.freedesktop.UPower.KbdBacklight` | Kernel, UPower |
| Farbe | `multi_intensity` in der Reihenfolge aus `multi_index`, bis `max_brightness` | Kernel, LED-Klasse multicolor |
| Leuchtdauer, Umgebungslicht | `stop_timeout`, `als_enabled` | Kernel, `sysfs-platform-dell-laptop` |
| FnLock | `fn_lock` am Plattformgerät oder am HID-Gerät einer Lenovo-Tastatur | Kernel, `sysfs-platform-ideapad-laptop`, `hid-lenovo.c` |
| Trackpoint | `sensitivity`, `speed`, `inertia`, `press_to_select` am Gerät `serio` | Kernel, `trackpoint.c` |
| Touchpad, Tempo, Tastenwiederholung | `gsettings`, Schema `org.gnome.desktop.peripherals` oder `org.cinnamon.desktop.peripherals` | gsettings-desktop-schemas, cinnamon-desktop |
| Stift und Tablet unter GNOME | dieselben Schemas, Pfad je Tablet `…/tablets/vvvv:pppp/` und je Stift `…/stylus/<Nummer>/`, ohne Nummer `…/stylus/default-vvvv:pppp/` | mutter, `meta-input-settings.c` |
| Dasselbe unter KDE Plasma | Eigenschaften von `org.kde.KWin.InputDevice` unter `/org/kde/KWin/InputDevice/eventN` | KWin, `libinput/device.h` |
| Pause ohne Eingabe | `GetIdletime` an `org.gnome.Mutter.IdleMonitor` oder `org.cinnamon.Muffin.IdleMonitor` | mutter |

- Angeboten wird nur, was es am Rechner gibt: Schlüssel, die das Schema nicht hat, und Eigenschaften, die KWin nicht als unterstützt meldet, fehlen.
- Die Nummern der Stifte liest die App aus dem Zwischenspeicher der GNOME-Einstellungen (`~/.cache/gnome-control-center/wacom/devices`). Sie öffnet keine Eingabegeräte.
- Nicht dabei: `kbd_rgb_mode` von ASUS, weil sich der Stand nicht auslesen lässt, und die Tasten am Tablet selbst.

## Gamepads, Joysticks, Lenkräder und 3D-Mäuse

Gelesen wird aus `/proc/bus/input/devices`, dem Ordner des Geräts in `/sys` und, solange die Seite „Eingaben“ offen ist, aus `/dev/input/event*`. Ein Gerät bekommt nie einen eigenen Befehl, das Sprechen übernimmt der Treiber des Kernels.

- **Nicht gezählt:** Eingänge am Bus `0006` und unter `/devices/virtual/input/` (uinput: spacenavd, Steam), alles ohne USB und Bluetooth (HD-Audio, PC-Lautsprecher, Einschalttaste) und Geräte mit weniger als zwei Joystick-Tasten oder -Achsen. Bluetooth-Geräte liegen unter `/devices/virtual/misc/uhid/` und zählen mit.
- **Namen und Bilder:** `data/controllers.json`, gebaut von `tools/controller_liste.py`. Unbekannte Modelle ordnet der Name zu, sonst Achsen und Tasten.

| Was | Weg | Quelle |
| --- | --- | --- |
| Akku | `power_supply/*/capacity`, sonst `capacity_level` am Gerät | Kernel, xone, xpadneo |
| Akku über Bluetooth | `org.bluez.Battery1`, nur wenn der Kernel nichts nennt | BlueZ |
| Akku von 8BitDo `2dc8:6011`, `6012`, `202f`, `2067` | Meldung `01`, `03` oder `04`, Byte 14: Bit 7 lädt, darunter Prozent. Die App hört höchstens 0,4 s mit, alle 30 s bei offenem Fenster, sonst alle 5 min | SDL, `SDL_hidapi_8bitdo.c` |
| Stadia Controller `18d1:9400` | Achsen X, Y, Z, RZ, Gas (R2) und Bremse (L2). `BTN_TRIGGER_HAPPY1` bis `4` sind Assistant, Aufnahme, R2 und L2. Akku nur über BlueZ. Gleich nach dem ersten Koppeln kann die Kennung `0000:0000` lauten, dann zählt der Name „Stadia…“ | SDL, `testevdev.c`; stadiaController |
| Lichtleiste | `leds/*:rgb:indicator`, beim DUALSHOCK 4 auch `*:red`, `*:green`, `*:blue` | hid-playstation |
| Spielerleuchten | `leds/*:player-1` bis `-5`, Muster je Spieler wie beim Hersteller | hid-playstation, hid-nintendo |
| Leuchtring der Xbox 360 | `leds/xpadN/brightness`, 0 bis 15 | xpad |
| Taste in der Mitte | `leds/gip*:white:status`, `leds/*:blue:player-5` | xone, hid-nintendo |
| Lenkrad | `range`, `gain`, `autocenter` (bis 65535), `spring_level`, `damper_level`, `friction_level` (bis 100), `combine_pedals` | hid-lg4ff, new-lg4ff, hid-tmff2 |
| Vibration, Zug | `EVIOCSFF` mit `FF_RUMBLE` oder `FF_CONSTANT`, höchstens eine halbe Sekunde | Kernel, `input.h` |
| 3D-Maus bei laufendem spacenavd | `/run/spnav.sock`, acht Zahlen je Meldung | spacenavd |

- Die gemessene Abtastrate ist der Median der Abstände zwischen zwei Meldungen. Sie zählt nur, solange sich etwas bewegt.
- **Nicht dabei**, weil es dafür eigene Befehle an das Gerät bräuchte: Akku von Flydigi und NVIDIA SHIELD, Profile und Tastenbelegung im Gerät.
- **Noch an keinem echten Gerät geprüft.**

## Firmware-Updates

Geschrieben wird nur über [fwupd](https://github.com/fwupd/fwupd). Dessen Logitech-Modul kennt die Unifying- und Bolt-Empfänger und einzelne Bürogeräte. Die G915 (`407C`) und ihr LIGHTSPEED-Empfänger (`C547`) fehlen dort (Stand 22.12.2026), ebenso alle Geräte von Rapoo und Razer. Während eines Updates lässt die App alle Geräte dieses Herstellers los. An echter Hardware ist noch kein Update gelaufen.

**Was die Geräte über sich sagen:** Logitech nennt über Funktion `0003` alle Teile mit eigenem Stand (Firmware, Bootloader, Hardware, Funk). Gibt es eine der Funktionen `00C0` bis `00C3`, `00D0` oder `00D1`, nimmt das Gerät Updates an. Die App fragt nur, ob es sie gibt, und ruft sie nie auf. Dazu kommt `bcdDevice` aus der USB-Beschreibung. Bei der G915 am Kabel steht dort `0904`, passend zu Firmware 09.04.

**Razer-Bootloader 2.0** (USB `1532:110E`, „Razer bootloader“), gelesen aus Razers Updater für die Basilisk V3 Pro, Version 3.00.01_r1. Maus und Empfänger melden sich im Bootloader mit derselben Nummer. Es gilt der übliche Razer-Bericht mit 90 Bytes, Klasse `10`, Transaktion `00`. Adressen stehen mit dem höchsten Byte vorn.

| Befehl | Größe | Werte | Wirkung |
| --- | --- | --- | --- |
| `80` | 9 | Antwort: Modell in Byte 7 und 8, `00AA` Maus, `00AB` Empfänger | erkennen |
| `01` | 8 | Anfang (4), Ende (4) | Programmteil löschen |
| `02` | 8 | Länge (1), Adresse (4), bis zu 64 Bytes | schreiben |
| `83` | 5 | Länge (1), Adresse (4), Antwort ab Byte 5 | auslesen zum Vergleichen |
| `05` | 0 | | Bootloader verlassen |

Aus dem laufenden Betrieb führt Klasse `00`, Befehl `04`, Wert `01` in den Bootloader. Die Firmware liegt als Intel-HEX in `DeviceUpdater.resources` im Updater: Maus `0x27000` bis `0x4D66C`, Empfänger `0x10000` bis `0x1F3A4`. Der Bootloader selbst wird nicht überschrieben. `desktopmanager/core/rescue.py` geht genau diesen Weg unter Linux, nur mit dem Updater von Razer. Ein Empfänger, der sein Modell nicht mehr kennt, nennt `00FD`; dann gilt wie im Updater die Firmware des Empfängers. Am 25.12.2026 an einer echten Basilisk V3 Pro bestätigt, die im Bootloader hing: gesichert, geschrieben, verglichen, danach meldete sie sich wieder als `1532:00AA`. Der Bericht des Bootloaders hat 90 Bytes ohne Nummer. Der Empfänger ist nicht geprüft.

**Dateien der Hersteller, nachgesehen am 23.12.2026:**

- **Linux Vendor Firmware Service**, 4565 Einträge: für Eingabegeräte nur die Unifying-Empfänger (`RQR12`, `RQR24`), der Bolt-Empfänger, SteelSeries Aerox 3 Wireless, Arctis Nova 5 und Nova 3P, CORSAIR KATAR PRO XT, SABRE PRO und SABRE RGB PRO. Nichts für `C33E`, `407C`, `C547`, `24AE:1225` und `2E50:003C`.
- **Logitech G HUB**, Installationsprogramm mit 71 MB: enthält keine Firmware. Es lädt je Gerät einzelne Pakete nach. Eine eigene Datei für die G915 oder ihren Empfänger veröffentlicht Logitech nicht, das frühere Firmware Update Tool wird nicht mehr gepflegt.
- **Rapoo**: Die Download-Seite führt nur Treiberprogramme, keine Firmware. Der Server für die Dateien verweigerte den Abruf (Fehler 403), die Programme selbst sind deshalb nicht untersucht.

**Firmware-Sammlung** (25.12.2026): `desktopmanager/data/firmware.json` enthält nur Adressen, Größen und SHA-256-Summen, gebaut von `tools/firmware_liste.py`.

- **Razer:** 81 Updater von `dl.razerzone.com`, alle geladen, alle Summen richtig. Modell und Version stehen in `DeviceUpdater.resources`: Dateien für mehrere Geräte zählen sie durch (`DeviceNum`, `BCDPID_BL1`, `DevFWVer1`, `Dev1FWLine0`), Dateien für eines lassen die Nummer weg (`BCDPID_BL`, `DevFWVer`, `DevFWLine0`). 31 passen zum Bootloader 2.0 oben und beginnen mit einer glaubhaften Sprungtabelle, nur die schreibt die App. Nicht geschrieben werden: Bootloader `110D`, Firmware mit Lücken oder anderem Anfang und Dateien mit zwei Fassungen für dieselbe Produkt-ID (Huntsman Mini, Viper V3 HyperSpeed, Wolverine V3 Pro), weil der Bootloader die Bauart nicht nennt. Für Basilisk V3 Pro und 35K gibt es 3.00.01, aber ohne feste öffentliche Adresse.
- **Logitech:** 22 Updater von `download01.logi.com`. Die Firmware steckt darin in Blöcken wie `U127_D1` oder `MPM14_D0`, die Marke entspricht dem Namen, den das Gerät über Funktion `0003` nennt. Daran erkennt die App, welche Datei passt. Das Schreiben (HID++ DFU) ist nicht gebaut.
- **LVFS:** 59 Dateien, je Gerät die beiden neuesten. Eingespielt mit `fwupdmgr local-install`, vor fwupd 1.8 `install`. Der Server lehnt Abrufe ab, die sich als Browser ausgeben, und leitet auf `r2.fwupd.org` weiter. Aus der Cloud ließ sich nur die Weiterleitung prüfen, nicht die Übertragung.

Ein Weg, G915, LIGHTSPEED-Empfänger, VT0 Pro 4K oder MMX 100 unter Linux sicher zu aktualisieren, ist damit nicht bekannt.

## Was an echter Hardware bestätigt ist

**Rapoo VT0 Pro 4K, `24ae:1225`, Firmware 2.22, am Funk-Empfänger (22.12.2026):**

- Der Katalog führt sie als Revision B, sie antwortet aber mit den Befehlen von `GEN_A`. Die App erkennt das selbst.
- Akkustand und Speicher lassen sich lesen. DPI-Stufen, Abtastrate, Tasten und Sensorwerte liegen an den erwarteten Stellen.
- DPI-Stufen, aktive Stufe, Abtastrate, Schlafzeit, Abhebehöhe und Tastenbelegung (geprüft an der DPI-Taste) lassen sich schreiben und zurückstellen. Geprüft ist, dass die Maus den Wert speichert, nicht wie er sich beim Benutzen auswirkt.
- Hinter der zweiten DPI-Tabelle steht `00` statt der Stufenzahl. Die App lässt dieses Byte bei `GEN_A` unverändert.

**Logitech G915, `046d:c33e`, Firmware MPK 09.04, am USB-Kabel (23.12.2026):**

- Akkustand, Abtastrate, Helligkeit, Profil und die Liste der Effekte lassen sich lesen. Geschrieben wurde dabei nichts.

**Razer Basilisk V3 Pro, `1532:00aa`, am USB-Kabel und über Bluetooth (25.12.2026):**

- Firmware 3.00.01 aus dem Bootloader heraus geschrieben und verglichen.
- Firmware, Akkustand, Laden, DPI-Stufen, Abtastrate, Schlafzeit, Mausrad und Helligkeit je LED lassen sich lesen. Einstellungen wurden dabei nicht geschrieben.
- Über Bluetooth (`068e:00ac`) lassen sich Firmware, Akku, Laden, DPI-Stufen, Schlafzeit und Helligkeit lesen. Geschrieben wurde dabei nichts.
- Der Funk-Empfänger ist noch nicht geprüft.

**Royal Kludge RK-M75, `258a:01ac`, am USB-Kabel (26.12.2026), nach Angabe des Besitzers:**

- Die LEDs lassen sich steuern, das Display zeigt die Lautstärke des Rechners. Einzelne Einstellungen sind noch nicht durchgegangen.

**ThinkPad P14s Gen 2i mit GNOME 51 (25.12.2026), nur gelesen:**

- Tastaturlicht mit drei Stufen in `/sys` und in UPower, Trackpoint von Elan mit `sensitivity` und `press_to_select`, Touchpad von Synaptics, alle Schlüssel von GNOME.
- `UPower` nennt das Objekt `tpacpiookbd_backlight`. Die App findet es über `NativePath`.

**Alles andere** ist noch nicht an echter Hardware bestätigt. Alle Funktionen laufen in Tests gegen Simulatoren, die auf Byte-Ebene nach den Quellen oben gebaut sind. Bei Razer durchlaufen alle 269 einstellbaren Modelle jede Einstellung im Simulator. Das belegt die richtige Bauform der Befehle, nicht die Reaktion eines echten Geräts.
