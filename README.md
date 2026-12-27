<p align="center"><img src="docs/marke/banner.png" alt="DesktopManager"></p>

<p align="center">
  <a href="https://github.com/dhartmann1979/DesktopManager/releases/latest">Download</a> ·
  <a href="docs/HANDBUCH.md">Handbuch</a> ·
  <a href="CHANGELOG.md">Änderungen</a>
</p>

# DesktopManager

Tray-App für Linux und Windows von **Tafkardarso**. Sie zeigt die Akkustände deiner Mäuse, Tastaturen und Headsets im Tray und stellt sie ein. Dabei sind Rapoo, Logitech, Razer, ASUS, SteelSeries, ROCCAT, Turtle Beach, CORSAIR, Redragon, Sharkoon, HXSJ, Saiggi und beyerdynamic.

![Übersicht](docs/bilder/start-uebersicht.webp)

## Was geht

**Tray**
- Ein Icon je Gerät mit Akkustand als Zahl, Füllstand oder Ring
- Menü mit Restlaufzeit, DPI-Stufen und Lichtschalter
- Warnung, wenn ein Akku schwach wird
- Was du am Gerät umstellst, steht sofort in der App

**Zwei Designs**
- Tafkardarso: kantig, dunkel und mit Neonlicht, dazu ein eigenes [Icon-Set](docs/marke/README.md)
- N8 Design: rund und aus Glas, in sieben Farbwelten

**Zu Hause in deinem Desktop** ([Anleitung](docs/HANDBUCH.md#einbau-in-den-desktop))
- GNOME: Akkustände, DPI und Licht in den Schnelleinstellungen, dazu Leiste, Fenster und Apps im Tafkardarso-Design
- KDE Plasma: Widget in der Kontrollleiste, eigener Eintrag in den Systemeinstellungen und ein globales Design mit Fenster-Dekoration
- Windows: Setup, Autostart, Updates und ein Design für ganz Windows

**Lichtstudio** ([Anleitung](docs/HANDBUCH.md#lichtstudio))
- 183 Vorlagen mit bewegter Vorschau in 15 Farbwelten, vom Feuerwerk bis zum Schild, dessen Tasten beim Tippen aufblitzen, dazu eigene Bilder, GIFs und Laufschrift
- Licht, das auf Musik, Tippen und Mausklicks reagiert, dazu Balken für CPU, Arbeitsspeicher und Lautstärke
- 48 Effekte in Ebenen übereinander, über alle Geräte mit RGB hinweg, mit Live-Vorschau
- Einzelne Tasten und LEDs bemalen, Szenen speichern, Geräte auf einem Schreibtisch mit Raster schieben und drehen
- Fertige Lichtvorlagen für das Licht im Gerät selbst, bei Razer mit eigenen Farben je Zone

**Spiele steuern das Licht** ([Anleitung](docs/HANDBUCH.md#spiele))
- Versteht Razer Chroma, Logitech LED, CORSAIR iCUE, SteelSeries GameSense, Alienware LightFX und OpenRGB und übersetzt alles für deine Geräte
- Windows-Spiele unter Proton mit einem Schalter einrichten und wieder zurücksetzen, aus Steam, Heroic, Lutris und Bottles
- Counter-Strike 2 und Dota 2 zeigen Leben, Munition, Mana und Bombe auf der Tastatur

**Displays** ([Anleitung](docs/HANDBUCH.md#displays))
- Uhr, Akkustände, Auslastung, Text, Bilder und Zeichnungen auf Tastaturen der Reihe SteelSeries Apex und auf Logitech G13, G15 und G510

**Rapoo-Gaming-Mäuse** (VT- und V-Serie, 115 einstellbare Modelle, darunter alle VT0)
- Bis zu sieben DPI-Stufen, Abtastrate, Abhebehöhe, Motion Sync, Glasmodus, Sensorwinkel
- Tastenbelegung mit Klicks, DPI, Medientasten und Kürzeln, bei der VT0 Pro 4K nach einer kurzen Prüfung auch für das Seitenrad
- Entprellen, Schlafzeit, Warnlicht
- Vorlagen, der Ausgangszustand wird automatisch gesichert

**Logitech G915 und G915 TKL**
- Sechs Effekte und Farbe je Taste, mit dem Pinsel über die Tastatur gemalt
- G-Tasten mit Kürzeln, Medientasten und Programmen auf drei Ebenen
- Profile im Speicher der Tastatur: umbenennen, Tasten und Licht ändern, kopieren, zurücksetzen, löschen, sichern
- Gesperrte Tasten im Spielmodus, Abtastrate, Wechsel zwischen verbundenen Rechnern

**Alle anderen Logitech-Geräte mit HID++**

Diese Geräte nennen ihre Funktionen selbst. Die App fragt sie ab und zeigt die passenden Regler, zum Beispiel DPI, Abtastrate, SmartShift, Scrollrichtung, Tastenbelegung, Fn-Tasten, Tastenlicht, Mithören, Equalizer und RGB. Gaming-Mäuse mit eigenem Speicher bekommen dazu eine Seite für ihre Profile.

**Razer** (269 einstellbare Modelle aus dem OpenRazer-Katalog)
- DPI, DPI-Stufen, Abtastrate, Schlafzeit und Akkuwarnung
- Helligkeit und Effekte, je nach Modell auch für das Logo

**ASUS** (ROG, TUF, Strix und ProArt)
- Akku, DPI-Stufen, Abtastrate, Tasten, Sensor, Schlafzeit und Licht je Zone, je nach Modell

**Redragon**
- Fünf Kabelmäuse und drei Funkmäuse mit DPI-Stufen, Abtastrate, Tastenbelegung und Licht, bei den Funkmäusen mit Akku

**Sharkoon und HXSJ**
- Light² 200 mit DPI-Stufen, Abhebehöhe und Licht, Tastaturen Drakonia, Skiller Pro+ und Skiller Mech SGK3
- HXSJ X600 mit DPI-Stufen, Tasten und Licht

**ROCCAT, Turtle Beach und CORSAIR**
- Vulcan-Tastaturen mit Effekten, ROCCAT-Mäuse je nach Modell mit DPI, Abtastrate und Licht
- Akku der kabellosen Mäuse und Tastaturen von CORSAIR

**Headsets**
- Razer Nari Essential, Nari und Nari Ultimate mit Akku, Mithörton und Ruhezustand
- Akku, Mithörton, Klangbild und Licht bei Modellen von SteelSeries, CORSAIR und ROCCAT, mit HeadsetControl
- Lautstärke, Mikrofon, Stummschalten und Bluetooth-Klang, zum Beispiel für alle MMX von beyerdynamic

**Saiggi TM-025** (auch als MiniLuxis, avakot, TSQQST und SIBEITU)
- DPI-Stufen, Abtastrate, alle neun Tasten, Sensor, Seitendisplay, Schlafzeit

**SteelSeries** (76 Einträge aus dem rivalcfg-Katalog)
- DPI-Stufen, Abtastrate, Farben je Zone, Effekte, Tasten und Schlafzeit, je nach Modell

**Notebook und Wacom**
- Tastaturlicht mit Stufen, Farbe und Abschalten in Pausen, dazu Tastenwiederholung und erkannte Sondertasten
- Trackpoint mit Empfindlichkeit, Tempo und Scrollen, Touchpad mit Gesten, Antippen und Sperre beim Tippen
- Stift-Tablets von Wacom und anderen mit Druckkurve, Tasten am Stift und Zuordnung zum Bildschirm

**Gamepads, Joysticks, Lenkräder und 3D-Mäuse** ([Anleitung](docs/HANDBUCH.md#gamepads-joysticks-und-lenkräder), nur Linux)
- 870 Modelle mit Namen, alle anderen erkennt die App an ihren Achsen und Tasten. 17 Gerätebilder von Xbox bis Schubregler
- Akkustand über USB, Funk-Empfänger und Bluetooth, soweit das Gerät ihn meldet
- Sticks, Trigger, Pedale und Tasten live, gemessene Abtastrate, Vibrationstest
- Lichtleiste und Spielerleuchten, bei Lenkrädern Lenkwinkel und Kräfte

## Welche Modelle gehen

| | Einstellen | Nur Anzeige | Geht nicht |
| --- | --- | --- | --- |
| **Rapoo** | 115 Gaming-Mäuse der VT- und V-Serie | Büromäuse, Tastaturen und unbekannte Modelle. Akku, wenn das Gerät ihn von selbst oder über Bluetooth meldet | Büromodelle einstellen, dafür ist kein Protokoll bekannt |
| **Logitech** | Mäuse, Tastaturen und Headsets mit HID++ 2.0, direkt oder an Unifying, Bolt und LIGHTSPEED. Ältere Geräte mit HID++ 1.0: Akku und Radoptionen | Einfache Geräte ohne HID++ | Neuere Headsets mit eigenem Protokoll, zum Beispiel PRO X 2 |
| **Razer** | 269 Mäuse, Tastaturen, Tastenfelder, Mauspads und Zubehör, 86 Einträge mit Akku. Headsets Nari Essential, Nari und Nari Ultimate mit Akku | Andere Headsets und Modelle, die OpenRazer nicht kennt | Tastenbelegung, Makros und Farbe je Taste |
| **ASUS** | Mäuse der Reihen ROG, TUF, Strix und ProArt, am Kabel, am Empfänger und am Omni-Empfänger | Tastaturen und andere Mäuse | Tasten von Chakram, Chakram X und Spatha X |
| **SteelSeries** | 76 Einträge der Serien Aerox, Prime, Rival, Sensei, Kana und Kinzu | Tastaturen und andere Mäuse | Headsets einstellen |
| **Saiggi** | TM-025 am Funk-Empfänger | andere Modelle, wenn sie sich mit ihrem Namen melden | andere Modelle einstellen, dafür ist kein Protokoll bekannt |
| **beyerdynamic** | Lautstärke, Mikrofon, Bluetooth-Klang und Equalizer auf dem Rechner | Akku des MMX 100 wireless am Funk-Adapter, wenn Bluetooth am Rechner an ist. Sonst Akku über Bluetooth, wenn das Headset ihn meldet. Der Funk-Adapter des MMX 200 meldet, ob es an ist | Akku der anderen Modelle am Funk-Adapter, Equalizer im Headset und Geräuschunterdrückung, dafür ist kein Protokoll bekannt |
| **ROCCAT, Turtle Beach** | Tastaturen Vulcan und Magma, Mäuse Kone XP, Kone Pro, Burst, Kone Pure Ultra. Kone EMP, Pure und XTD mit [ratbagd](docs/HANDBUCH.md#zusatzprogramme) | Akku von Kone Pro Air und Kain 200, andere Modelle | Makros, Tastenbelegung der neueren Mäuse |
| **CORSAIR** | Headsets VOID, HS70, HS80 MAX und Virtuoso mit [HeadsetControl](docs/HANDBUCH.md#zusatzprogramme), Licht mit OpenRGB | Akku der kabellosen Mäuse und Tastaturen | Tasten und DPI |
| **Redragon** | M612 Predator, M724, M808 Storm, M901 Perdition, M908 Impact, mit Akku M690 PRO, M910-KS und M719 RGB-PRO. Weitere Mäuse mit SinoWealth-Chip über ratbagd, Licht mit OpenRGB | Mäuse und Tastaturen, die sich mit Kennung oder Namen zu erkennen geben | Makros |
| **Sharkoon** | Light² 200, Drakonia, Skiller Pro+, Skiller Mech SGK3. Mäuse mit SinoWealth-Chip über ratbagd, Licht mit OpenRGB | andere Modelle, die sich mit Kennung oder Namen zu erkennen geben | Makros |
| **Royal Kludge** | RK-M75 mit ISO-Tasten (`258A:01AC`) am USB-Kabel: Farbe je Taste, Effekte, Lautstärke auf dem Display | Akku, Effekt und Farbe der RK-M75 am Funk-Empfänger. Über Bluetooth, wenn die Tastatur ihn meldet. Andere Modelle mit ihrem Namen | Bilder auf dem Display, Tastenbelegung, Einstellen über Bluetooth |
| **Gamepads, Joysticks, Schubregler, Lenkräder, Pedale, 3D-Mäuse** | Licht von DualSense, DUALSHOCK 4, Switch- und Xbox-Controllern, Lenkwinkel und Kräfte von Lenkrädern, soweit der Linux-Treiber sie anbietet | Eingaben live und alle Angaben, bei jedem Modell, das Linux als Spielgerät erkennt. Akku, wenn Treiber oder Bluetooth ihn melden, bei vier 8BitDo-Modellen direkt vom Gerät | Tastenbelegung und Profile im Gerät. Akku von Xbox-360-Controllern, Flydigi und NVIDIA SHIELD |
| **HXSJ** | X600. Mäuse mit SinoWealth-Chip, die ratbagd kennt, Licht mit OpenRGB | Mäuse und Tastaturen, die sich mit Kennung oder Namen zu erkennen geben | andere Modelle, für sie gibt es keine Beschreibung |

Über Bluetooth lassen sich Logitech-Geräte und die Razer Basilisk V3 Pro einstellen. Bei Rapoo und den anderen Razer-Geräten zeigt die App dann den Akkustand, wenn das Gerät ihn an das System meldet.

An einer echten Rapoo VT0 Pro 4K am Funk-Empfänger sind Akku und Auslesen bestätigt, dazu das Schreiben von DPI-Stufen, Abtastrate, Tastenbelegung samt Seitenrad, Schlafzeit und Abhebehöhe. An einer echten G915 am USB-Kabel ist das Auslesen samt Akku bestätigt, an einem echten MMX 100 wireless Akkustand und Laden. An einer echten Razer Basilisk V3 Pro sind Auslesen und Akku am Kabel und über Bluetooth bestätigt, dazu das Schreiben der Firmware am Kabel. An einer echten Royal Kludge RK-M75 sind Tastenlicht, Lautstärke auf dem Display und das Auslesen bestätigt. Alles andere ist bisher nur mit nachgebauten Geräten auf Byte-Ebene getestet. Was an echter Hardware noch offen ist, steht in [docs/PROTOKOLLE.md](docs/PROTOKOLLE.md).

![Beleuchtung](docs/bilder/start-licht.webp)
![Tasten](docs/bilder/start-tasten.webp)

Alle Seiten mit Bildern erklärt das [Handbuch](docs/HANDBUCH.md).

## Installieren

### Windows 10 und 11

[DesktopManager-Setup.exe](https://github.com/dhartmann1979/DesktopManager/releases/latest/download/DesktopManager-Setup.exe) laden und starten. Das Setup ist nicht signiert, deshalb warnt Windows davor: „Weitere Informationen“, „Trotzdem ausführen“. Was unter Windows noch fehlt, steht im [Handbuch](docs/HANDBUCH.md#windows).

### Linux

Du brauchst Python 3.10 und Qt 6.6 oder neuer.

```sh
# Arch, CachyOS
sudo pacman -S --needed python-pyqt6 qt6-declarative qt6-svg
# Fedora
sudo dnf install python3-pyqt6 qt6-qtdeclarative qt6-qtsvg

mkdir -p /tmp/desktopmanager && cd /tmp/desktopmanager
curl -L https://github.com/dhartmann1979/DesktopManager/releases/latest/download/desktopmanager.tar.gz | tar xz --strip-components=1
./install.sh
```

GNOME zeigt Tray-Icons nur mit der Erweiterung [AppIndicator](https://extensions.gnome.org/extension/615/appindicator-support/). KDE Plasma braucht nichts weiter.

### Zugriff auf die Geräte

Linux sperrt den direkten Zugriff zunächst. Die App bietet dann „Zugriff einrichten“ an und fragt nach deinem Kennwort. Von Hand geht es so:

```sh
sudo install -m644 desktopmanager/data/70-desktopmanager.rules /etc/udev/rules.d/
sudo udevadm control --reload && sudo udevadm trigger --subsystem-match=hidraw
```

Kürzel und Medientasten auf den G-Tasten brauchen zusätzlich `70-desktopmanager-uinput.rules`. Damit dürfen alle Programme deines Benutzers Tastendrücke erzeugen, deshalb ist das getrennt.

Empfindlichkeit des Trackpoints und FnLock eines Notebooks brauchen `70-desktopmanager-notebook.rules`, danach `sudo udevadm trigger --subsystem-match=serio --subsystem-match=platform --subsystem-match=hid --subsystem-match=leds`. Die Gruppe `wheel` oder `sudo` darf diese Werte dann ändern.

Licht von Controllern, Einstellungen von Lenkrädern und 3D-Mäuse brauchen `70-desktopmanager-gamepad.rules`, danach `sudo udevadm trigger --subsystem-match=hid --subsystem-match=leds --subsystem-match=input --subsystem-match=hidraw`. Auch hier gilt die Gruppe `wheel` oder `sudo`. Gamepads und Joysticks lesen darfst du ohne Regel.

### Updates

Die App sieht einmal am Tag auf GitHub nach einer neuen Version, prüft die Datei und spielt sie beim nächsten Start ein. Startet die neue Version zweimal nicht richtig, kommt die vorige zurück. Unter „Einstellungen“, „Updates“ stellst du das auf „Nur melden“ oder „Aus“.

### Firmware der Geräte und Empfänger

**Achtung:** Firmware schreiben kann ein Gerät dauerhaft unbrauchbar machen. Deshalb liegt es hinter dem [Service-Menü](docs/HANDBUCH.md#service-menü) mit eigener Zustimmung und einer Rückfrage vor jedem Schreiben. Nur ein Gerät, das schon im Bootloader hängt, lässt sich ohne das Menü zurückholen.

Das Service-Menü zeigt die Version jedes Geräts und Empfängers, je nach Gerät auch Bootloader und Funkteil. Die [Firmware-Sammlung](docs/HANDBUCH.md#firmware-sammlung) kennt 162 Dateien der Hersteller, lädt sie direkt dort, prüft sie und hebt sie auf. Einspielen geht, wenn der Hersteller die Datei für Linux bereitstellt. Das läuft über den Dienst [fwupd](https://fwupd.org), der die Signatur des Herstellers prüft. Ausnahme ist Razer: 31 der Updater kann die App [selbst schreiben](docs/HANDBUCH.md#razer-firmware-schreiben), auch wenn ein Gerät im Bootloader hängt. Für die Royal Kludge RK-M75 (`258A:01AC`) gibt es [denselben Weg](docs/HANDBUCH.md#firmware-der-rk-m75-schreiben), bisher nur an einer nachgebauten Tastatur geprüft.

| | Update aus der App | Weg beim Hersteller |
| --- | --- | --- |
| **Logitech** | Bolt- und Unifying-Empfänger und die Geräte daran, die fwupd kennt, zum Beispiel M550, M650, M750 und K650 | G915, LIGHTSPEED-Empfänger und andere G-Geräte |
| **Rapoo** | keine | alle Mäuse und Empfänger |
| **Razer** | Basilisk V3 Pro und ihr Empfänger, mit der Datei von Razer | alle anderen Geräte und Empfänger |
| **SteelSeries** | wenige, Aerox 3 Wireless, Arctis Nova 5 und Arctis Nova 3P | alle anderen |
| **CORSAIR** | KATAR PRO XT, SABRE PRO und SABRE RGB PRO | neuere Geräte im Browser auf der Seite von CORSAIR |
| **beyerdynamic** | keine | App auf dem Handy |
| **Saiggi und HXSJ** | keine, denn die Herkunft der Dateien lässt sich nicht prüfen | keiner |

## Benutzen

```sh
desktopmanager            # Fenster und Tray
desktopmanager --tray     # nur Tray
desktopmanager --demo     # mit nachgebauten Geräten ausprobieren
desktopmanager pruefen    # Rapoo-Maus testen, vorher die App beenden
desktopmanager status     # Akkustände im Terminal, auch mit --json
```

Einstellungen liegen in `~/.config/desktopmanager`. Die App hieß bis Version 0.1 RapooDesktop und übernimmt deren Einstellungen beim ersten Start. Entfernen: `./install.sh --uninstall`

Laufen gleichzeitig Solaar, OpenRGB oder OpenRazer, überschreiben sich die Programme gegenseitig. Benutze je Gerät nur eines davon.

## Andere Projekte

Geräte unter Linux einzustellen ist keine neue Idee. Diese Projekte waren vorher da und können manches besser:

- [Piper](https://github.com/libratbag/piper) und [libratbag](https://github.com/libratbag/libratbag): Gaming-Mäuse vieler Marken
- [Solaar](https://github.com/pwr-Solaar/Solaar): Logitech-Geräte und ihre Empfänger
- [OpenRazer](https://openrazer.github.io/) und [Polychromatic](https://polychromatic.app/): Razer
- [OpenRGB](https://openrgb.org/): RGB-Licht fast aller Hersteller
- [HeadsetControl](https://github.com/Sapd/HeadsetControl): Headsets
- [fwupd](https://fwupd.org/): Firmware
- [Oversteer](https://github.com/berarma/oversteer): Lenkräder
- [spacenavd](https://github.com/FreeSpacenav/spacenavd): 3D-Mäuse
- [xone](https://github.com/dlundqvist/xone), [xpadneo](https://github.com/atar-axis/xpadneo), [new-lg4ff](https://github.com/berarma/new-lg4ff) und [hid-tmff2](https://github.com/Kimplul/hid-tmff2): Treiber für Controller und Lenkräder

Ihre Dokumentation und ihr Quelltext haben geholfen, die Protokolle zu verstehen. Woher welches Wissen stammt, steht in [PROTOKOLLE.md](docs/PROTOKOLLE.md).

## Entwickeln

```sh
pip install -e '.[test]'
pytest --ignore-glob='tests/test_ui*' --ignore=tests/test_fenster.py
pytest tests/test_fenster.py
pytest tests/test_ui*.py
```

Die Bedienungstests brauchen eigene Läufe, weil die Zeitgeber von QML nur im ersten Fenster eines Prozesses laufen.

- `desktopmanager/core`: Geräteschicht ohne Qt, mit Simulatoren in `demo.py`
- `desktopmanager/qml`: Oberfläche
- `desktopmanager/tray.py`: Tray
- `tools/brand.py` zeichnet Logo, Banner und Icons neu, `tools/bilder.py` macht die Bildschirmfotos samt ihren Nummern
- `tools/headsets3d.py`, `maeuse3d.py`, `tastaturen3d.py`, `kleingeraete3d.py` und `controller3d.py` modellieren und fotografieren die Geräte mit Blender (`pip install bpy numpy scipy scikit-image pillow`)
- `tools/gnome` und `tools/plasma` starten einen echten Desktop im Container und bedienen dort Erweiterung und Widget: `docker build -t plasma tools/plasma`, der Rest steht in `probe.sh`
- `packaging/windows` baut das Programm und das Setup, `.github/workflows/windows.yml` testet beides auf einem echten Windows
- `tools/bruecke`: Quelltext der Windows-DLLs, durch die Spiele unter Proton das Licht steuern. `bauen.py` übersetzt sie mit MinGW

## Lizenz

[GPL-3.0](LICENSE). Die Schriften IBM Plex Sans und JetBrains Mono stehen unter der SIL Open Font License. Unabhängiges Projekt, keine Verbindung zu den Herstellern der Geräte. Marken und Produktnamen gehören ihren Inhabern und bezeichnen hier nur, welche Geräte und Schnittstellen die App versteht. Die Gerätebilder sind eigene Zeichnungen.
