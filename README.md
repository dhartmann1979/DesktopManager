<p align="center"><img src="rapoodesktop/assets/rapoodesktop.svg" width="120" alt="RapooDesktop"></p>

# RapooDesktop

Tray-App für Linux im N8 Design. Sie zeigt die Akkustände deiner Rapoo-Maus und deiner Logitech G915 im Tray und stellt beide Geräte ein.

![Übersicht](docs/bilder/uebersicht.png)

## Was geht

**Tray**
- Ein Icon je Gerät mit Akkustand als Zahl, Füllstand oder Ring
- Menü mit Restlaufzeit, DPI-Stufe und Lichtschalter
- Warnung, wenn ein Akku schwach wird

**Rapoo-Gaming-Mäuse** (VT- und V-Serie, 115 einstellbare Modelle, darunter alle VT0)
- Bis zu sieben DPI-Stufen, Abtastrate, Abhebehöhe, Motion Sync, Glasmodus, Sensorwinkel
- Tastenbelegung mit Klicks, DPI, Medientasten und Kürzeln
- Entprellen, Schlafzeit, Warnlicht
- Vorlagen, der Ausgangszustand wird automatisch gesichert

**Logitech G915 und G915 TKL**
- Sechs Effekte und Farbe je Taste, mit dem Pinsel über die Tastatur gemalt
- G-Tasten mit Kürzeln, Medientasten und Programmen auf drei Ebenen
- Gesperrte Tasten im Spielmodus, Abtastrate, Profil, Wechsel zwischen verbundenen Rechnern

| | Kabel | Funk-Empfänger | Bluetooth |
| --- | --- | --- | --- |
| Rapoo-Maus | Akku und Einstellungen | Akku und Einstellungen | nur Akku |
| Logitech G915 | Akku und Einstellungen | Akku und Einstellungen | Akku und Einstellungen |

Getestet ist bisher mit nachgebauten Geräten auf Byte-Ebene. Was an echter Hardware noch offen ist, steht in [docs/PROTOKOLLE.md](docs/PROTOKOLLE.md).

![Beleuchtung](docs/bilder/licht.png)
![Tasten](docs/bilder/tasten.png)

## Installieren

Du brauchst Python 3.10 und Qt 6.6 oder neuer.

```sh
# Arch, CachyOS
sudo pacman -S --needed python-pyqt6 qt6-declarative qt6-svg
# Fedora
sudo dnf install python3-pyqt6 qt6-qtdeclarative qt6-qtsvg

git clone https://github.com/dhartmann1979/rapoo_tool_linux_gnome.git
cd rapoo_tool_linux_gnome
./install.sh
```

GNOME zeigt Tray-Icons nur mit der Erweiterung [AppIndicator](https://extensions.gnome.org/extension/615/appindicator-support/). KDE Plasma braucht nichts weiter.

### Zugriff auf die Geräte

Linux sperrt den direkten Zugriff zunächst. Die App bietet dann „Zugriff einrichten“ an und fragt nach deinem Kennwort. Von Hand geht es so:

```sh
sudo install -m644 rapoodesktop/data/70-rapoodesktop.rules /etc/udev/rules.d/
sudo udevadm control --reload && sudo udevadm trigger --subsystem-match=hidraw
```

Kürzel und Medientasten auf den G-Tasten brauchen zusätzlich `70-rapoodesktop-uinput.rules`. Damit dürfen alle Programme deines Benutzers Tastendrücke erzeugen, deshalb ist das getrennt.

## Benutzen

```sh
rapoodesktop            # Fenster und Tray
rapoodesktop --tray     # nur Tray
rapoodesktop --demo     # mit nachgebauten Geräten ausprobieren
rapoodesktop pruefen    # Rapoo-Maus testen, vorher die App beenden
rapoodesktop status     # Akkustände im Terminal, auch mit --json
```

Einstellungen liegen in `~/.config/rapoodesktop`. Entfernen: `./install.sh --uninstall`

Läuft gleichzeitig Solaar oder OpenRGB, überschreiben sich die Programme gegenseitig das Licht der Tastatur. Benutze dafür nur eines davon.

## Entwickeln

```sh
pip install -e '.[test]'
pytest
```

- `rapoodesktop/core`: Geräteschicht ohne Qt, mit Simulatoren in `demo.py`
- `rapoodesktop/qml`: Oberfläche
- `rapoodesktop/tray.py`: Tray

## Lizenz

[GPL-3.0](LICENSE). Die Schriften IBM Plex Sans und JetBrains Mono stehen unter der SIL Open Font License. Unabhängiges Projekt, keine Verbindung zu Rapoo oder Logitech.
