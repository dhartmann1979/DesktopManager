<p align="center"><img src="marke/banner.png" alt="DesktopManager"></p>

# Handbuch

1. [Installieren](#installieren)
2. [Tray](#tray)
3. [Übersicht](#übersicht)
4. [Rapoo-Maus](#rapoo-maus)
5. [Logitech G915](#logitech-g915)
6. [Andere Logitech-Geräte](#andere-logitech-geräte)
7. [Razer](#razer)
8. [Saiggi TM-025](#saiggi-tm-025)
9. [SteelSeries](#steelseries)
10. [ASUS](#asus)
11. [Roccat, Turtle Beach und Corsair](#roccat-turtle-beach-und-corsair)
12. [Headsets](#headsets)
13. [Redragon, Sharkoon und HXSJ](#redragon-sharkoon-und-hxsj)
14. [Lichtstudio](#lichtstudio)
15. [Displays](#displays)
16. [Zusatzprogramme](#zusatzprogramme)
17. [Updates](#updates)
18. [Einstellungen](#einstellungen)
19. [Wenn etwas nicht klappt](#wenn-etwas-nicht-klappt)
20. [Entfernen](#entfernen)

Die Bilder zeigen die App mit nachgebauten Geräten. So kannst du sie auch selbst ansehen: `desktopmanager --demo`

## Installieren

**1. Qt installieren**

```sh
# Arch, CachyOS
sudo pacman -S --needed python-pyqt6 qt6-declarative qt6-svg
# Fedora
sudo dnf install python3-pyqt6 qt6-qtdeclarative qt6-qtsvg
```

**2. App laden und installieren**

```sh
mkdir -p /tmp/desktopmanager && cd /tmp/desktopmanager
curl -L https://github.com/dhartmann1979/DesktopManager/releases/latest/download/desktopmanager.tar.gz | tar xz --strip-components=1
./install.sh
```

Die App landet in deinem Benutzerkonto, `sudo` ist dafür nicht nötig. Danach steht sie im Anwendungsmenü.

**3. Nur bei GNOME: Tray sichtbar machen**

GNOME zeigt Tray-Icons mit der Erweiterung [AppIndicator](https://extensions.gnome.org/extension/615/appindicator-support/). KDE Plasma braucht nichts weiter.

**4. Zugriff auf die Geräte erlauben**

Linux sperrt den direkten Zugriff auf Mäuse und Tastaturen zunächst. Die App zeigt dann „Zugriff einrichten“. Ein Klick, dein Kennwort, fertig. Das ist nur einmal nötig.

## Tray

![Drei Arten, den Akku im Tray zu zeigen](bilder/tray.webp)

Jedes Gerät bekommt sein eigenes Icon. Unter „Einstellungen“ wählst du, ob es den Akku als **Zahl**, **Füllstand** oder **Ring** zeigt.

- **Grün:** genug Akku
- **Orange:** bald laden
- **Rot:** fast leer
- **Blau:** lädt gerade
- **Blass:** das Gerät schläft oder ist aus, der Wert ist der letzte bekannte

Ein Klick auf das Icon öffnet die App. Im Menü stehen alle Geräte mit Akkustand, dazu die DPI-Stufen der Maus und ein Schalter für das Licht.

## Übersicht

![Übersicht](bilder/uebersicht.webp)

- **Links** stehen alle gefundenen Geräte. Ein Klick klappt ihre Seiten auf.
- **Die Leiste oben** zeigt die Akkustände auf jeder Seite.
- **Die Kurve** zeigt, wie sich der Akku in den letzten Tagen geleert hat.
- **Der Ring rechts** zeigt den Stand und, sobald genug Werte da sind, die geschätzte Restzeit.
- **Die DPI-Knöpfe** schalten die Maus sofort um.

„Nur Anzeige“ heißt: Die App kennt das Gerät, darf es aber nicht einstellen, weil sein Protokoll nicht bekannt ist.

Stellst du etwas am Gerät um, zum Beispiel mit der DPI-Taste, ändert sich die Anzeige von selbst.

### Regler

Schieberegler und Farbfelder wirken schon beim Ziehen. Geräte, die jeden Wert dauerhaft speichern, bekommen dabei höchstens alle 0,4 Sekunden einen neuen. Das schont ihren Speicher. Beim Loslassen gilt immer der letzte Wert.

## Rapoo-Maus

Alle Änderungen landen im Speicher der Maus und gelten auch an anderen Rechnern. Vor der ersten Änderung sichert die App den Ausgangszustand als Vorlage „Vor DesktopManager“.

### Leistung

![Leistung](bilder/leistung.webp)

- **DPI-Stufen:** Ein Klick auf eine Stufe benutzt sie und öffnet den Regler darunter. Mit − und + änderst du die Anzahl, bis zu sieben sind möglich.
- **Abtastrate:** So oft meldet die Maus ihre Position. Hohe Werte reagieren schneller und leeren den Akku früher. Es erscheinen nur Raten, die deine Maus an diesem Empfänger kann.

### Tasten

![Tasten](bilder/tasten.webp)

Klicke in der Zeichnung oder in der Liste auf eine Taste und wähle rechts ihre neue Aufgabe: Klicks, DPI, Medientasten oder ein Tastenkürzel.

### Sensor und Energie

![Sensor und Energie](bilder/sensor.webp)

- **Abhebehöhe:** Ab dieser Höhe reagiert die Maus beim Anheben nicht mehr.
- **Sensorwinkel:** gleicht aus, wenn du die Maus schräg hältst.
- **Motion Sync:** gleichmäßigere Bewegung bei minimal mehr Verzögerung.
- **Glasmodus:** für Glas und spiegelnde Flächen.
- **Entprellen:** Klickt die Maus manchmal doppelt, erhöhe den Wert.
- **Schlafen nach:** kürzere Zeiten sparen Akku.

Was dein Modell nicht kann, wird nicht angezeigt.

### Vorlagen

![Vorlagen](bilder/vorlagen.webp)

Speichere die komplette Einstellung unter einem Namen, zum Beispiel „Büro“ und „Shooter“, und hole sie mit einem Klick zurück.

## Logitech G915

### Beleuchtung

![Beleuchtung der G915](bilder/licht.webp)

- **Je Taste:** Wähle eine Pinselfarbe und ziehe über die Tasten. Logo und Pause-Licht haben eine eigene Farbe.
- **Eine Farbe, Atmen, Farbkreis, Welle, Echo:** fertige Effekte mit Tempo und Helligkeit.
- **Geräteprofil nutzen:** gibt das Licht an die Tastatur zurück.

### G-Tasten

![G-Tasten](bilder/gtasten.webp)

G1 bis G5 lösen Tastenkürzel, Medientasten, Programme oder einen DPI-Wechsel aus. M1 bis M3 schalten zwischen drei Ebenen um. Das gilt, solange DesktopManager läuft.

Für Kürzel und Medientasten muss die App Tastendrücke senden dürfen. Der Knopf „Freigeben“ richtet das ein. Danach dürfen das alle Programme deines Benutzers, deshalb fragt die App vorher.

### Spielmodus

![Spielmodus](bilder/spielmodus.webp)

Klicke auf Tasten, die im Spiel nichts tun sollen, zum Beispiel die Super-Taste. Den Spielmodus selbst schaltest du an der Tastatur mit der Gamepad-Taste ein.

### Verbindung

![Verbindung](bilder/verbindung.webp)

Hier stehen Firmware und Abtastrate, das Profil im Gerät und der Wechsel zu einem anderen gekoppelten Rechner. Nach dem Wechsel holst du die Tastatur nur mit ihren eigenen Tasten zurück.

## Andere Logitech-Geräte

![Funktionen einer Logitech-Maus](bilder/logitech.webp)

Logitech-Geräte sagen selbst, was sie können. Deshalb sieht die Seite „Funktionen“ bei jedem Modell anders aus. Bei Headsets stehen dort zum Beispiel der Equalizer und das Mithören der eigenen Stimme.

![Funktionen eines Headsets](bilder/headset.webp)

## Razer

![Funktionen einer Razer-Maus](bilder/razer.webp)

Einstellbar sind DPI, DPI-Stufen, Abtastrate, Mausrad, Schlafzeit, Akkuwarnung und Licht, je nach Modell. Tastenbelegung und Makros gehen nicht.

![Beleuchtung einer Razer-Maus](bilder/razerlicht.webp)

## Saiggi TM-025

![Funktionen der Saiggi TM-025](bilder/saiggi.webp)

- **DPI-Stufen und Abtastrate:** Was du an der Maus umschaltest, zeigt die App sofort.
- **Tasten:** alle neun, auch die beiden Richtungen des Daumenrads. Eine Taste muss Linksklick bleiben.
- **Display:** an, atmend oder aus, auf Wunsch dunkel, solange du die Maus bewegst. Eigene Texte oder Bilder kann es nicht.

Einstellen geht nur am Funk-Empfänger. Dieselbe Maus gibt es auch unter den Namen MiniLuxis, avakot, TSQQST und SIBEITU. Andere Saiggi-Modelle zeigt die App nur an, wenn sie sich mit ihrem Namen melden.

## SteelSeries

![Funktionen einer SteelSeries-Maus](bilder/steelseries.webp)

Je nach Modell stellst du DPI-Stufen, Abtastrate, Farben der einzelnen Zonen, Effekte, Tasten und Schlafzeit ein. Klicke auf ein Farbfeld, um die Farbe zu wählen.

**Gut zu wissen:** SteelSeries-Mäuse und die TM-025 verraten nicht, was in ihnen gespeichert ist. Die App zeigt deshalb, was du zuletzt in ihr gewählt hast. Hast du vorher mit einem anderen Programm etwas geändert, sieht sie das nicht.

## ASUS

![Funktionen einer ASUS-Maus](bilder/asus.webp)

Mäuse der Reihen ROG, TUF, Strix und ProArt zeigen, was in ihnen gespeichert ist. Drückst du die DPI-Taste, springt die Anzeige mit.

- **DPI-Stufen:** Die Zahl der Stufen liegt bei den meisten Modellen fest.
- **Licht:** ein Effekt für die ganze Maus und eine Farbe je Zone, zum Beispiel für Logo und Mausrad. Welle und Komet laufen immer über alle Zonen.
- **Tasten:** Eine Taste muss Linksklick bleiben. Bei Chakram, Chakram X und Spatha X lassen sich die Tasten noch nicht belegen.
- **Omni-Empfänger:** Die App fragt ihn, welche Maus gekoppelt ist.

## Roccat, Turtle Beach und Corsair

| Modell | Was geht |
| --- | --- |
| **Kone XP** | DPI-Stufen, Abtastrate, Linien begradigen, Effekt, Farben |
| **Kone Pro, Burst Core, Burst Pro** | Effekt, Tempo, Helligkeit und Farben |
| **Kone Pure Ultra** | DPI-Stufe, Abtastrate, Linien begradigen |
| **Kone EMP, Kone Pure, Kone XTD** | DPI, Tasten, Abtastrate und Licht, je nach Modell, mit ratbagd |
| **Kone Pro Air, Kain 200** | Akku |
| **Vulcan (alle Reihen), Pyro, Magma**, auch von Turtle Beach | Effekt, Farbe, Tempo und Helligkeit |
| **Corsair, kabellose Mäuse und Tastaturen** | Akku und Firmware-Stand |

- **Effekte der Tastaturen** speichert die Tastatur. Welcher gerade läuft, verrät sie nicht. Die App zeigt deine letzte Wahl.
- **Corsair:** Lass ckb-next oder OpenLinkHub nicht gleichzeitig laufen, sonst stören sich die Programme.

## Headsets

![Regler eines Headsets](bilder/mmx.webp)

Lautstärke, Mikrofon und Stummschalten gehen bei jedem Headset der unterstützten Marken. Es sind dieselben Regler wie in den Systemeinstellungen, Änderungen dort erscheinen sofort. Bei Bluetooth wählst du dazu, ob das Mikrofon mitläuft. Mit Mikrofon klingt Musik dumpfer.

### Razer Nari

| Modell | Was geht |
| --- | --- |
| **Nari Essential** | Akku, Lautstärke, Mikrofon, eigene Stimme mithören, Ruhezustand bei Stille, Firmware-Version |
| **Nari** | dazu Effekt, Farbe und Helligkeit des Lichts |
| **Nari Ultimate** | dazu Licht und Stärke der Vibration |

- **Akku:** Das Headset meldet nur grobe Stufen: 100, 80, 50, 30 und 10 Prozent.
- **Was fehlt:** Die Nari Essential hat weder Licht noch Vibration. THX Spatial Audio rechnet das Windows-Programm von Razer, nicht das Headset. Unter Linux gibt es das nicht.
- **Regler fehlen:** Die App zeigt nur, worauf dein Headset antwortet. Schalte es ein und warte bis zu einer Minute.

Eingebaut nach beschriebenen Protokollen und mit nachgebauten Headsets geprüft, noch nicht mit echten.

### beyerdynamic MMX

| Modell | Bluetooth | Funk-Adapter | USB-Kabel | Klinke |
| --- | --- | --- | --- | --- |
| **MMX 100 wireless, 130 wireless, 150 wireless, 230 wireless** | Akku¹, Ton, Mikrofon | Ton, Mikrofon | Ton, Mikrofon | Ton, Mikrofon |
| **MMX 200 wireless** | Akku¹, Ton, Mikrofon | dazu, ob das Headset an ist | Ton, Mikrofon | Ton, Mikrofon |
| **MMX 100, 150, 300, 300 PRO, 330 PRO mit Kabel** | – | – | Ton und Mikrofon, wo es einen USB-Anschluss gibt | Ton, Mikrofon |

¹ Das Headset muss den Akkustand an Linux melden.

- **Akku am Funk-Adapter:** Die Adapter des MMX 100 wireless und des MMX 200 wireless bieten dem Rechner keinen Akkustand an. Über Bluetooth erscheint er beim selben Gerät.
- **Klinkenstecker:** Der Rechner kann ein solches Headset nicht erkennen. Wähle es unter „Einstellungen“, „Headset mit Klinkenstecker“ aus.
- **Equalizer, Tastenbelegung und Geräuschunterdrückung** gehen nur in der App von beyerdynamic auf dem Handy. Das Protokoll dafür ist nicht bekannt.

## Redragon, Sharkoon und HXSJ

### Redragon

DesktopManager liest alle Werte aus der Maus und prüft nach jeder Änderung, ob sie angekommen ist. Die DPI-Taste an der Maus zeigt sich sofort in der App.

| Modell | Was geht |
|---|---|
| M612 Predator, M724, M808 Storm, M901 Perdition, M908 Impact | fünf DPI-Stufen, Abtastrate, Abhebehöhe, Tasten, Profile und Licht, je nach Modell |
| M690 PRO, M910-KS | fünf DPI-Stufen, Abtastrate, Tasten, Licht und Akku, über Funk und am Kabel |
| M719 RGB-PRO | bis zu fünf DPI-Stufen, Abtastrate, Tasten, Licht und Akku in Schritten von 10 Prozent |

- **Linksklick:** Eine Taste muss Linksklick bleiben, damit du die Maus immer bedienen kannst.
- **Eigene Belegung:** So heißt eine Taste, die du mit dem Programm von Redragon mit etwas belegt hast, das DesktopManager nicht kennt, zum Beispiel einem Makro. Sie bleibt erhalten, solange du nichts anderes wählst.
- **Akku am Kabel:** M690 PRO und M910-KS nennen beim Laden keinen Prozentwert. Die App zeigt dann nur, wenn der Akku voll ist.

### Sharkoon und HXSJ

| Modell | Was geht |
|---|---|
| Sharkoon Light² 200 | sieben DPI-Stufen, Abhebehöhe und Licht |
| Sharkoon Drakonia | Profil, Abtastrate, Farbe und Licht |
| Sharkoon Skiller Pro+ | Profil, Abtastrate und Licht je Profil |
| Sharkoon Skiller Mech SGK3 | Profil und Licht mit allen Effekten |
| HXSJ X600 | sechs DPI-Stufen, Tasten und Licht |

- **Drakonia und Skiller Pro+** verraten ihre Werte nicht. Die App zeigt deine letzte Wahl.
- **Tasten der Drakonia** stellt die App nicht um, weil das Makros in der Tastatur überschreiben würde.

Diese Modelle sind nach der Beschreibung des Protokolls eingebaut und mit nachgebauten Mäusen geprüft, noch nicht mit echten.

## Lichtstudio

![Lichtstudio mit allen Geräten](bilder/lichtstudio.webp)

Hier leuchten alle Geräte zusammen. Eine Szene besteht aus Ebenen, die übereinander liegen, zum Beispiel ein Verlauf mit funkelnden Sternen darauf. Die Vorschau läuft immer mit, auch wenn das Lichtstudio aus ist. Du kannst also alles in Ruhe vorbereiten.

1. Oben eine **Szene** wählen: Polarlicht, Regenbogen, Glut, Tiefsee oder Datenregen. „Vorlagen“ öffnet die Galerie mit 50 weiteren, „Leere Szene“ fängt bei null an.
2. Den **Schalter** oben rechts einschalten. Erst jetzt geht das Bild an die Geräte.
3. Darunter die Ebenen nach deinem Geschmack ändern. „Rückgängig“ nimmt bis zu 30 Schritte zurück.

### Vorlagen

![Galerie der Vorlagen, jede mit bewegter Vorschau](bilder/studiovorlagen.webp)

Die Galerie zeigt jede Vorlage als kleine Tastatur, auf der das Licht schon läuft. Oben filterst du nach Festen, Natur, Weltraum und Technik, Spiel und Action, Ruhig oder Bunt. Ein Klick legt die Vorlage als neue Szene an. Danach gehört sie dir: Farben, Tempo, Texte und Ebenen lassen sich ändern, und „Rückgängig“ nimmt sie wieder zurück.

![Das Feuerwerk läuft über alle Geräte](bilder/studiofeuerwerk.webp)

**Eigener Text:** Vorlagen wie „Comic-Held“, „Silvester“ und „Geburtstag“ haben eine Laufschrift. Wähle links die Ebene „Laufschrift“ und tippe rechts deinen Text, höchstens 80 Zeichen. Lesbar ist er auf Tastaturen mit einzeln beleuchteten Tasten.

![Text und Farbe der Laufschrift ändern](bilder/studiotext.webp)

**Eigenes Bild oder Logo:** „Bild wählen“ oben in der Galerie macht aus einem Bild von deinem Rechner eine Szene. Eine Taste ist dabei ein Bildpunkt, deshalb wirken einfache Logos mit kräftigen Farben am besten. Ein einfarbiger Rand fällt weg, und seine Farbe füllt den Rest der Tastatur. GIFs bewegen sich, mit höchstens 24 Einzelbildern. Hast du ein Gerät mit Display, bringt „Auch auf dem Display zeigen“ das Bild als neue Seite dorthin. Das Bild wird nirgendwo hochgeladen.

### Bereich wählen

![Eine Ebene wirkt nur auf WASD und die Pfeiltasten](bilder/studiobereich.webp)

Mit „Bereich wählen“ bestimmst du, wo die gewählte Ebene wirkt. Klicke eine Taste oder LED an oder ziehe einen Rahmen auf, auch über mehrere Geräte. Was dazugehört, ist hell hinterlegt. Mit gedrückter Umschalttaste kommt etwas dazu. Ganz unten bei „Wo die Ebene wirkt“ wählst du ganze Geräte oder wieder „Überall“.

### Malen

![Einzeln bemalte Tasten über einer Szene](bilder/studiomalen.webp)

Mit „Malen“ ziehst du die Pinselfarbe über Tasten und LEDs. Die rechte Maustaste radiert. Das Gemalte ist eine eigene Ebene und liegt über den anderen, darunter läuft der Effekt weiter.

### Ebenen einstellen

![Effekt einstellen, die Vorschau bleibt oben stehen](bilder/studioebenen.webp)

Beim Rollen bleibt die Vorschau oben stehen, damit du jede Änderung sofort siehst.

| Einstellung | Bedeutung |
| --- | --- |
| Effekt: Grundlagen | Eine Farbe, Malen, Verlauf, Laufschrift, Bild, Akkustand |
| Effekt: Bewegung | Welle, Farbrad, Farbkreis, Atmen, Ringe, Spirale, Plasma, Streifen, Scanner, Schlange |
| Effekt: Natur | Sterne, Regen, Schnee, Feuer, Blasen, Meteore, Blitze |
| Effekt: Besonderes | Feuerwerk, Warpsprung, Radar, Pegel, Herzschlag, Blaulicht |
| Farben | bis zu acht je Effekt, mit Plus und Minus |
| Tempo, Größe, Dichte, Richtung | je nach Effekt |
| Deckkraft | wie stark die Ebene die unteren verdeckt |
| Mischmodus | „Normal“ deckt ab, „Aufhellen“ zählt das Licht dazu, „Abdunkeln“ filtert die Farben darunter |
| Akku von | nur beim Akkustand: Jedes Gerät zeigt seinen eigenen Akku oder alle den eines bestimmten Geräts, zum Beispiel die Tastatur den der Maus |

### Geräte anordnen

Mit „Anordnen“ schiebst du die Geräte so hin, wie sie auf deinem Tisch stehen. Eine Welle läuft dann richtig von der Tastatur zur Maus. Ganz unten nimmst du Geräte aus dem Lichtstudio heraus. Sie behalten ihr eigenes Licht.

### Gut zu wissen

- Schaltest du das Lichtstudio aus oder beendest die App, bekommt jedes Gerät das Licht zurück, das du dafür eingestellt hast. Hast du für ein Razer-Gerät noch nie einen Effekt in der App gewählt, zeigt es bis zum nächsten Aus- und Einschalten den Farbkreis, weil es den vorigen Effekt nicht verrät.
- Bilder aus dem Lichtstudio werden nicht dauerhaft im Gerät gespeichert.
- Bewegtes Licht kostet bei Funkgeräten Akku. Weniger „Bilder pro Sekunde“ hilft.
- Bei Mäusen und Headsets ist die Lage der LEDs ungefähr gezeichnet, denn die Geräte nennen nur ihre Zahl.
- Mitmachen können Logitech-Geräte mit RGB, viele Modelle von Razer, SteelSeries, ASUS und Roccat und Geräte, die OpenRGB steuert. Rapoo-Mäuse haben kein RGB, das sich steuern lässt.
- Gewitter, Blaulicht und Feuerwerk blitzen. Wer empfindlich auf Lichtblitze reagiert, stellt das Tempo niedrig oder nimmt eine ruhige Vorlage.
- Der „Pegel“ tanzt nach dem Zufall, nicht nach der Musik.
- Effekte, die auf Tastendruck, Musik oder den Bildschirm reagieren, gibt es nicht.

## Displays

![Akkustände auf dem Display einer Tastatur](bilder/display.webp)

Hat eine Tastatur ein Display, das die App kennt, steht bei ihr die Seite „Display“. Die Vorschau zeigt jedes Pixel so, wie es am Gerät ankommt.

| Seite | Inhalt |
| --- | --- |
| Uhr | Uhrzeit und Datum |
| Akkustände | die Akkus aller verbundenen Geräte |
| Auslastung | Prozessor und Speicher |
| Text | ein eigener Text, so groß wie möglich |
| Bild | ein Bild von deinem Rechner, gerastert auf Schwarz und Weiß |
| Zeichnung | selbst gezeichnet, Pixel für Pixel |

![Eigener Text auf dem Display](bilder/displaytext.webp)

Klicke eine Seite an, um sie zu bearbeiten. „Alle im Wechsel“ zeigt sie reihum. In ein Bild oder eine Zeichnung malst du direkt in der Vorschau, die rechte Maustaste radiert.

| Gerät | Display |
| --- | --- |
| SteelSeries Apex 5, Apex 7, Apex 7 TKL, Apex Pro, Apex Pro TKL (bis Firmware 1.19.6), Apex Pro Gen 3 | OLED, 128 × 40 |
| Logitech G13, G15, G510 | LCD, 160 × 43 |
| Saiggi TM-025 | nur an, atmend und aus, siehe [dort](#saiggi-tm-025) |

Die Displays der Apex Pro TKL 2023, der Apex Pro TKL Gen 3, der Arctis-Basisstation und der Logitech G19 gehen noch nicht, weil ihre Befehle nicht sicher bekannt sind.

## Zusatzprogramme

Manche Geräte bedient DesktopManager über ein anderes freies Programm. Es erkennt sie von selbst, sobald sie installiert sind.

| Programm | Wofür | Installieren unter Arch und CachyOS |
| --- | --- | --- |
| **HeadsetControl** | Akku, Mithörton, Klangbild und Licht der Headsets von SteelSeries, Corsair und Roccat | Paket `headsetcontrol` aus dem AUR |
| **ratbagd** | Kone EMP, Pure und XTD, Mäuse mit SinoWealth-Chip | `sudo pacman -S libratbag`, danach DesktopManager neu starten |
| **OpenRGB** | Licht von Geräten, die DesktopManager nicht selbst beleuchtet, zum Beispiel von Corsair und Redragon | `sudo pacman -S openrgb` |

- **OpenRGB** muss mit seinem Server laufen: `openrgb --server`. Welche Modelle gehen, bestimmt OpenRGB.
- **Headsets** verraten die meisten Werte nicht. Die App zeigt dann deine letzte Wahl. Nach dem Einschalten kann es bis zu einer Minute dauern, bis das Headset erscheint.

## Updates

![Updates](bilder/updates.webp)

**Die App** sieht einmal am Tag auf GitHub nach, lädt eine neue Version, prüft ihre Prüfsumme und startet beim nächsten Mal mit ihr. Mit „Nur melden“ entscheidest du jedes Mal selbst.

**Die Firmware** von Geräten und Empfängern zeigt die App mit Version an. Das Einspielen geht nur, wenn der Hersteller die Datei für Linux bereitstellt. Dann erscheint „Aktualisieren“, und der Dienst fwupd prüft die Signatur des Herstellers. Lass den Empfänger dabei stecken und das Gerät an. Bei „Beim Hersteller“ öffnet der Knopf dessen Seite, dort brauchst du meist Windows.

## Einstellungen

![Einstellungen](bilder/einstellungen.webp)

- **Farbprofil:** sieben Farbwelten, „Daylight“ ist hell.
- **Tray:** Art der Anzeige, ein Icon je Gerät oder nur eines für das Gerät mit dem niedrigsten Akku.
- **Beim Anmelden starten:** startet still im Tray.
- **Warnung bei schwachem Akku:** ab welchem Stand du eine Nachricht bekommst.
- **Beim Beenden freigeben:** Die Tastatur kehrt zu ihrem eigenen Profil zurück, wenn du die App beendest.
- **Gerätezugriff:** erneuert die Zugriffsregel, zum Beispiel wenn neue Marken dazukommen.

## Wenn etwas nicht klappt

| Was du siehst | Was hilft |
| --- | --- |
| Kein Icon im Tray bei GNOME | Erweiterung AppIndicator einschalten |
| „Zugriff fehlt“ | „Zugriff einrichten“ klicken, danach das Gerät oder den Empfänger einmal neu einstecken |
| „Schläft oder ist aus“ | Maus bewegen oder eine Taste drücken |
| Gerät fehlt | Empfänger prüfen, dann unter „Info“ auf „Geräte neu suchen“ |
| Gerät einer neuen Marke fehlt nach einem App-Update | „Einstellungen“, „Gerätezugriff“ erneuern |
| Einstellungen springen zurück | Solaar, OpenRGB oder OpenRazer beenden. Je Gerät darf nur ein Programm steuern |
| Über Bluetooth nur der Akkustand | Bei Rapoo und Razer geht Einstellen nur mit Empfänger oder Kabel |
| Rapoo-Maus verhält sich seltsam | Vorlage „Vor DesktopManager“ laden |

Eine Rapoo-Maus prüft `desktopmanager pruefen`. Beende vorher die App. Der Test verstellt kurz einige Werte und stellt sie zurück.

Mehr Meldungen zeigt `desktopmanager --verbose` im Terminal.

## Entfernen

Lade das Paket wie bei der Installation und starte `./install.sh --uninstall`. Deine Einstellungen bleiben in `~/.config/desktopmanager`, bis du den Ordner löschst.
