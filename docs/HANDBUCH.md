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
11. [ROCCAT, Turtle Beach und CORSAIR](#roccat-turtle-beach-und-corsair)
12. [Headsets](#headsets)
13. [Redragon, Sharkoon, HXSJ und Royal Kludge](#redragon-sharkoon-hxsj-und-royal-kludge)
14. [Notebook und Wacom](#notebook-und-wacom)
15. [Gamepads, Joysticks und Lenkräder](#gamepads-joysticks-und-lenkräder)
16. [Lichtstudio](#lichtstudio)
17. [Spiele](#spiele)
18. [Displays](#displays)
19. [Zusatzprogramme](#zusatzprogramme)
20. [Updates](#updates)
21. [Einstellungen](#einstellungen)
22. [Einbau in den Desktop](#einbau-in-den-desktop)
23. [Über](#über)
24. [Wenn etwas nicht klappt](#wenn-etwas-nicht-klappt)
25. [Entfernen](#entfernen)

Die Bilder zeigen die App mit nachgebauten Geräten. Die gelben Nummern gehören zur Liste darunter. So kannst du dir alles ohne eigene Geräte ansehen: `desktopmanager --demo`

## Installieren

Unter Windows genügt das Setup, siehe [Windows](#windows). Unter Linux geht es so:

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

**5. Loslegen**

1. Öffne die App. In der Übersicht erscheinen deine Geräte nach wenigen Sekunden. Schläft eines, bewege es kurz.
2. Klicke bei einem Gerät auf „Einstellen“ und ändere, was du möchtest. Einen Knopf zum Speichern gibt es nicht, alles gilt sofort.
3. Schalte unter „Einstellungen“ „Beim Anmelden starten“ ein. Dann hast du die Akkustände immer im Blick.

## Tray

![Drei Arten, den Akku im Tray zu zeigen](bilder/tray.webp)

Jedes Gerät bekommt sein eigenes Icon. Unter „Einstellungen“ wählst du, ob es den Akku als **Zahl**, **Füllstand** oder **Ring** zeigt.

Dort bestimmst du auch, welche Geräte ein Symbol haben, wie viele es höchstens sind und in welcher Reihenfolge sie stehen. Bei GNOME mit AppIndicator stehen die Icons genau so. KDE Plasma und Windows sortieren Tray-Icons selbst, dort wirken Auswahl und Anzahl.

Ist DesktopManager in GNOME oder KDE Plasma [eingebaut](#einbau-in-den-desktop), zeigt die Leiste des Desktops die Akkustände, und die Icons im Tray verschwinden. Schaltest du den Einbau aus, sind sie wieder da.

- **Grün:** genug Akku
- **Orange:** bald laden
- **Rot:** fast leer
- **Blau:** lädt gerade
- **Blass:** das Gerät schläft oder ist aus, der Wert ist der letzte bekannte

Ein Klick auf das Icon öffnet die App. Im Menü stehen alle Geräte mit Akkustand, dazu die DPI-Stufen der Maus und ein Schalter für das Licht. Schließt du das Fenster, läuft die App im Tray weiter. Ganz beenden kannst du sie im Menü.

Im Tray braucht die App fast keine Rechenzeit. Schlafende Geräte fragt sie nur selten ab, damit sie Akku sparen. Der Wert eines Geräts, das gerade aufwacht, kann deshalb einen Moment alt sein.

## Übersicht

![Übersicht](bilder/uebersicht.webp)

1. **Geräte:** Hier stehen alle gefundenen Geräte. Der Ring um das Symbol ist der Akku. Ein Klick klappt ihre Seiten auf.
2. **Restzeit und Verlauf:** So hat sich der Akku in den letzten Tagen geleert, und so lange reicht er noch ungefähr. Die Restzeit erscheint, sobald genug Werte da sind.
3. **DPI-Stufen:** Ein Klick auf einen Balken schaltet die Maus sofort um.
4. **Einstellen:** öffnet die Seiten dieses Geräts.
5. **Weitere Geräte:** Ein Klick auf eine Karte zeigt das Gerät groß. Die Knöpfe darin schalten das Licht um und öffnen die Einstellungen.
6. **Lichtstudio und Spiele:** gelten für alle Geräte zusammen.
7. **Einstellungen:** Hier findest du auch [Updates](#updates) und [Über](#über). Ein Punkt am Reiter heißt, dass eine neue Version da ist oder ein Gerät im Bootloader hängt.

### So ist die App aufgebaut

- **Oben** stehen vier Bereiche: Übersicht, Lichtstudio, Spiele und Einstellungen.
- **Links** stehen deine Geräte. Ein Klick klappt die Seiten des Geräts auf, das vorige klappt zu.
- **Rechts neben der Überschrift** wechselst du zwischen Seiten, die zusammengehören. So liegen G-Tasten und Spielmodus beieinander, Szenen und Vorlagen, Einstellungen, Updates und Über.

„Nur Anzeige“ heißt: Die App kennt das Gerät, darf es aber nicht einstellen, weil sein Protokoll nicht bekannt ist.

Stellst du etwas am Gerät um, zum Beispiel mit der DPI-Taste, ändert sich die Anzeige von selbst.

### Regler

Schieberegler und Farbfelder wirken schon beim Ziehen. Geräte, die jeden Wert dauerhaft speichern, bekommen dabei höchstens alle 0,4 Sekunden einen neuen. Das schont ihren Speicher. Beim Loslassen gilt immer der letzte Wert.

### Mit der Tastatur bedienen

| Taste | Wirkung |
| --- | --- |
| Tab und Umschalt + Tab | zum nächsten oder vorigen Bedienelement |
| Leertaste | drücken, umschalten, auswählen oder eine Liste öffnen |
| Pfeil links und rechts | Regler verstellen |

## Rapoo-Maus

Alle Änderungen landen im Speicher der Maus und gelten auch an anderen Rechnern. Vor der ersten Änderung sichert die App den Ausgangszustand als Vorlage „Vor DesktopManager“.

### Leistung

![Leistung](bilder/leistung.webp)

1. **DPI-Stufen:** Ein Klick auf eine Stufe benutzt sie. Mehr DPI heißt, der Zeiger ist schneller.
2. **Anzahl:** Mit − und + änderst du, wie viele Stufen die DPI-Taste durchschaltet. Bis zu sieben sind möglich.
3. **Gewählte Stufe:** Ihren Wert änderst du mit dem Regler auf der Leiste oder mit der Zahl rechts. Die Linien zeigen, wo jede Stufe auf der Leiste liegt.
4. **Handweg:** So weit bewegst du die Maus für 1920 Pixel. Das hilft beim Vergleichen.
5. **Abtastrate:** So oft meldet die Maus ihre Position. Hohe Werte reagieren schneller und leeren den Akku früher. Es erscheinen nur Raten, die deine Maus an diesem Empfänger kann.
6. **Schaubild:** Jeder Punkt ist eine Meldung der Maus.

### Tasten

![Tasten](bilder/tasten.webp)

1. **Taste wählen:** Klicke in der Liste oder direkt in der Zeichnung auf die Taste. In der Liste steht rechts, was sie gerade tut.
2. **Neue Aufgabe:** Wähle Klicks, DPI, Medientasten oder ein Tastenkürzel. Bei einem Kürzel klickst du in das Feld und drückst die Tasten.
3. **Seitenrad:** Bei der VT0 Pro 4K scrollt es seitlich. Vor dem Umbelegen ist eine kurze Prüfung nötig, siehe unten.
4. **Taste unten:** Sie sitzt auf der Unterseite und schaltet die Abtastrate um. Umbelegen lässt sie sich nicht.

Eine Taste muss Linksklick bleiben, damit du die Maus immer bedienen kannst.

#### Seitenrad der VT0 Pro 4K

![Prüfung des Seitenrads](bilder/seitenrad.webp)

Rapoo verrät nicht, wo die Maus das Seitenrad speichert. Die App findet es deshalb einmal gemeinsam mit dir heraus:

- Klicke beim Seitenrad auf „Prüfen“ und dann auf „Seitenrad prüfen“. Warte, bis die App dich zum Drehen auffordert.
- Drehe das Rad nach oben, also vom Handgelenk weg, und danach nach unten.
- Warte, bis die App „Fertig“ meldet. Sie stellt vorher alles zurück.

Danach bekommt jede Richtung ihre eigene Aufgabe. Kommt keine Taste an, lässt sich das Rad an diesen Speicherplätzen nicht umbelegen und scrollt weiter wie bisher. Schläft die Maus mitten in der Prüfung ein, bewege sie kurz, dann räumt die App auf. An einer echten VT0 Pro 4K sind Prüfung und Umbelegen bestätigt.

### Sensor und Energie

![Sensor und Energie](bilder/sensor.webp)

1. **Abhebehöhe:** Ab dieser Höhe reagiert die Maus beim Anheben nicht mehr. Hebst du sie beim Spielen oft an, nimm einen kleinen Wert.
2. **Sensorwinkel:** Läuft der Zeiger schräg, obwohl du gerade ziehst, gleiche es hier aus.
3. **Motion Sync:** gleichmäßigere Bewegung bei minimal mehr Verzögerung.
4. **Linien begradigen:** hilft beim Zeichnen gerader Linien. Beim Spielen besser aus.
5. **Zittern glätten:** beruhigt den Zeiger bei sehr hoher DPI.
6. **Glasmodus:** für Glas und spiegelnde Flächen.
7. **Entprellen:** Klickt die Maus manchmal doppelt, erhöhe den Wert. Kleine Werte reagieren schneller.
8. **Schlafen nach:** Kürzere Zeiten sparen Akku.
9. **Licht bei schwachem Akku:** Die Maus oder der Empfänger zeigt an, wenn der Akku leer wird.

Was dein Modell nicht kann, wird nicht angezeigt.

### Vorlagen

![Vorlagen](bilder/vorlagen.webp)

1. **Speichern:** Gib einen Namen ein, zum Beispiel „Büro“ oder „Shooter“. Gibt es ihn schon, fragt der Knopf mit „Wirklich ersetzen?“ nach.
2. **Deine Vorlagen:** Jede Karte zeigt DPI-Stufen, Abtastrate und die wichtigsten Werte. „Aktiv“ heißt, die Maus ist gerade genau so eingestellt. „Vor DesktopManager“ ist der Zustand vor deiner ersten Änderung. Mäuse mit eigener Rate für Funk und Kabel behalten die der anderen Verbindung.
3. **Übernehmen:** schreibt die ganze Vorlage in die Maus. Der Papierkorb löscht sie nach einer Rückfrage.

## Logitech G915

### Beleuchtung

![Beleuchtung der G915](bilder/licht.webp)

1. **Effekt:** „Je Taste“ färbt jede Taste einzeln. Die anderen sind fertige Effekte, je nach Effekt mit Farbe und Tempo.
2. **Geräteprofil nutzen:** gibt das Licht an die Tastatur zurück.
3. **Helligkeit:** gilt für die ganze Tastatur.
4. **Lichtstudio öffnen:** für Effekte über mehrere Geräte hinweg, siehe [Lichtstudio](#lichtstudio).
5. **Pinselfarbe:** Farbe wählen und oben über die Tasten ziehen. Die Knöpfe darunter färben ganze Gruppen, zum Beispiel WASD.
6. **Logo und Pause:** eigene Farbe für das Logo. „Licht aus bei Pause“ spart Akku.

Beim Scrollen bleibt die Tastatur klein oben stehen. So siehst du beim Einstellen immer, was sich ändert.

### G-Tasten

![G-Tasten](bilder/gtasten.webp)

1. **Schalter:** Die Belegung gilt, solange DesktopManager läuft. Danach tun die Tasten wieder, was in der Tastatur gespeichert ist.
2. **Freigeben:** Für Kürzel und Medientasten muss die App Tastendrücke senden dürfen. Danach dürfen das alle Programme deines Benutzers, deshalb fragt die App vorher.
3. **Ebenen:** M1 bis M3 sind drei Belegungen, zwischen denen du an der Tastatur umschaltest.
4. **G1 bis G5:** Klicke auf die Taste, die du belegen willst.
5. **Belegen:** Wähle, was die Taste tun soll: Tastenkürzel, Medientaste, Programm, DPI-Stufe der Maus oder Licht an und aus.

### Spielmodus

![Spielmodus](bilder/spielmodus.webp)

Du findest ihn unter „Tasten“, rechts neben der Überschrift. Klicke auf Tasten, die im Spiel nichts tun sollen, zum Beispiel die Super-Taste. Den Spielmodus selbst schaltest du an der Tastatur mit der Gamepad-Taste ein.

### Profile

![Profile im Gerät](bilder/profile.webp)

Die Profile liegen in der Tastatur selbst. Sie gelten auch ohne DesktopManager, nach einem Neustart und an anderen Rechnern.

1. **Plätze:** Klicke auf den Platz, den du bearbeiten willst. „Aktiv“ ist das Profil, das die Tastatur gerade benutzt.
2. **Aktivieren:** wechselt zum gewählten Profil. An der G915 geht das auch mit M1 bis M3. Solange DesktopManager das Licht oder die G-Tasten steuert, ruhen die Profile. „Gerät selbst steuern lassen“ beendet das.
3. **Name und Schalter:** bis zu 24 Zeichen. Ausgeschaltete Profile überspringt das Gerät.
4. **Kopieren, zurücksetzen und löschen:** ändert nach einer Rückfrage einen ganzen Platz. „Auf Werk zurücksetzen“ holt das Profil, mit dem das Gerät ausgeliefert wurde. „Profil löschen“ leert Name, Tasten und Licht, und das Gerät überspringt den Platz. War das Profil aktiv, wechselt das Gerät vorher zum nächsten. Ein Profil muss immer übrig bleiben. Auf einen leeren Platz kannst du ein Profil kopieren, eine Sicherung laden oder das Werksprofil legen.
5. **Tasten:** Wähle eine Taste. „Mit G-Shift“ ist die zweite Belegung. Sie gilt, solange du eine Taste gedrückt hältst, die du mit G-Shift belegt hast.
6. **Belegen:** Tastenkürzel, Medientaste, Mausklick oder eine Funktion des Geräts. Programme starten kann nur die Seite [G-Tasten](#g-tasten). Makros aus anderen Programmen bleiben erhalten, bis du die Taste neu belegst.
7. **Licht im Profil:** Effekt, Farbe, Tempo und Helligkeit, getrennt für Tasten und Logo. Farben je Taste speichert die App nicht im Gerät.
8. **Abtastrate im Profil:** gilt, solange dieses Profil aktiv ist.
9. **Sicherungen:** Vor deiner ersten Änderung sichert die App alle Profile, vor dem Löschen noch einmal das gelöschte. Mit „Laden“ holst du sie auf den gewählten Platz zurück.

Beim Ziehen eines Reglers zeigt die Seite den Wert sofort. In das Gerät kommt er beim Loslassen, weil dessen Speicher nicht für viele Schreibvorgänge je Sekunde gebaut ist.

Gaming-Mäuse von Logitech mit eigenem Speicher haben dieselbe Seite, dort mit bis zu fünf DPI-Stufen je Profil. Die Rapoo VT0 Pro 4K hat nur ein einziges Profil, das du auf den Seiten der Maus bearbeitest. Weitere Einstellungen hebst du als [Vorlagen](#vorlagen) auf.

### Verbindung

![Verbindung](bilder/verbindung.webp)

1. **Verbindung:** Zustand, Firmware und Kennung.
2. **Abtastrate:** änderbar, solange DesktopManager Licht oder G-Tasten steuert.
3. **Profil im Gerät:** Es gilt, sobald DesktopManager nicht mehr steuert. Solange die App steuert, ist die Auswahl gesperrt. „Verwalten“ öffnet die Seite [Profile](#profile).
4. **Zu anderem Gerät wechseln:** Danach gehört die Tastatur dem anderen Rechner. Zurück holst du sie nur mit ihren eigenen Tasten.

## Andere Logitech-Geräte

![Funktionen einer Logitech-Maus](bilder/logitech.webp)

Logitech-Geräte sagen selbst, was sie können. Deshalb sieht die Seite „Funktionen“ bei jedem Modell anders aus. Bei Headsets steht dort zum Beispiel das Mithören der eigenen Stimme, der [Equalizer](#equalizer) hat eine eigene Seite.

![Funktionen eines Headsets](bilder/headset.webp)

## Razer

![Funktionen einer Razer-Maus](bilder/razer.webp)

Einstellbar sind DPI, DPI-Stufen, Abtastrate, Mausrad, Schlafzeit, Akkuwarnung und Licht, je nach Modell. Tastenbelegung und Makros gehen nicht.

Oben steht die Firmware der Maus. Am Funk-Empfänger steht daneben auch die des Empfängers, bisher nur bei der Basilisk V3 Pro.

### Licht einer Razer-Maus

![Beleuchtung einer Razer-Maus, das Logo ist gewählt](bilder/razerlicht.webp)

1. **Effekt:** läuft in der Maus selbst, auch ohne die App. Angezeigt wird, was dein Modell kann.
2. **Zonen:** „Alle Zonen“ gilt für die ganze Maus. Oder du wählst eine Zone, dann bekommt sie ihren eigenen Effekt. Der Punkt zeigt ihre Farbe. So läuft unten eine Welle, während das Logo pink bleibt.
3. **Helligkeit dieser Zone:** Bei „Alle Zonen“ steht hier die Helligkeit für die ganze Maus.
4. **Farbe:** Bei „Atmen“ und „Sterne“ geht je nach Modell auch eine zweite oder eine zufällige Farbe.
5. **Lichtstudio öffnen:** für Vorlagen und bewegte Szenen, siehe [Lichtstudio](#lichtstudio).

### Lichtvorlagen

Fertige Lichter für das Licht, das im Gerät selbst läuft, auch ohne die App. Es gibt sie für jedes Gerät mit eigenen Effekten, nicht nur für Razer.

![Lichtvorlagen für eine Razer-Maus](bilder/lichtvorlagen.webp)

1. **Gruppen:** Ruhig, Zweifarbig, Bewegt, Sterne, Spiel und Jahreszeit. Ein Klick auf eine Vorlage stellt das Licht sofort ein. Kennt dein Modell einen Effekt nicht, nimmt die App den ähnlichsten.
2. **Jetziges Licht speichern:** Gib deinem eigenen Licht einen Namen. Es steht dann bei „Eigene“ und passt auch zu anderen Geräten.

Hast du mehrere Geräte einer Marke, überträgt ein Klick das Licht auf alle.

### Basilisk V3 Pro über Kabel, Empfänger und Bluetooth

Die Maus bleibt in der App ein einziges Gerät, egal wie sie verbunden ist. Zum Einstellen über Bluetooth koppelst du sie einmal in den Einstellungen deines Systems.

| | Kabel | Empfänger | Bluetooth |
| --- | --- | --- | --- |
| Akku und Laden | ja | ja | ja |
| Firmware | Maus | Maus und Empfänger | Maus |
| DPI-Stufen und aktive Stufe | ja | ja | ja |
| Schlafzeit | ja | ja | ja |
| Helligkeit | ja | ja | ja |
| Licht je Zone | alle Effekte, Lichtstudio | alle Effekte, Lichtstudio | feste Farbe, Farbkreis, Welle, aus und Lichtstudio mit einer Farbe je Zone |
| Abtastrate, Mausrad, Akkuwarnung | ja | ja | nein, dafür ist kein Befehl bekannt |

Das Licht über Bluetooth ist bisher nur mit einer nachgebauten Maus geprüft. Die Maus behält es dort nicht dauerhaft, deshalb setzt die App deine Wahl nach jedem Verbinden wieder. Bleibt eine Zone dunkel, sieh nach ihrer Helligkeit. Bewegte Bilder im Lichtstudio laufen langsamer als am Kabel und brauchen mehr Akku.

Andere Razer-Mäuse zeigen über Bluetooth nur ihren Akkustand.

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

## ROCCAT, Turtle Beach und CORSAIR

| Modell | Was geht |
| --- | --- |
| **Kone XP** | DPI-Stufen, Abtastrate, Linien begradigen, Effekt, Farben |
| **Kone Pro, Burst Core, Burst Pro** | Effekt, Tempo, Helligkeit und Farben |
| **Kone Pure Ultra** | DPI-Stufe, Abtastrate, Linien begradigen |
| **Kone EMP, Kone Pure, Kone XTD** | DPI, Tasten, Abtastrate und Licht, je nach Modell, mit ratbagd |
| **Kone Pro Air, Kain 200** | Akku |
| **Vulcan (alle Reihen), Pyro, Magma**, auch von Turtle Beach | Effekt, Farbe, Tempo und Helligkeit |
| **CORSAIR, kabellose Mäuse und Tastaturen** | Akku und Firmware-Stand |

- **Effekte der Tastaturen** speichert die Tastatur. Welcher gerade läuft, verrät sie nicht. Die App zeigt deine letzte Wahl.
- **CORSAIR:** Lass ckb-next oder OpenLinkHub nicht gleichzeitig laufen, sonst stören sich die Programme.

## Headsets

![Regler eines Headsets](bilder/mmx.webp)

Lautstärke, Mikrofon und Stummschalten gehen bei jedem Headset der unterstützten Marken. Es sind dieselben Regler wie in den Systemeinstellungen, Änderungen dort erscheinen sofort. Bei Bluetooth wählst du dazu, ob das Mikrofon mitläuft. Mit Mikrofon klingt Musik dumpfer.

### Equalizer

![Seite Equalizer mit Kurve und Klangbildern](bilder/equalizer.webp)

1. **Wo gerechnet wird:** „Klang im Headset“ oder „Klang auf dem Rechner“.
2. **An und Aus.** Hat das Headset einen eigenen Equalizer, wählst du hier zwischen „Im Headset“ und „Auf dem Rechner“.
3. **Kurve:** Zieh an einem Punkt, du hörst es sofort. Ein Doppelklick stellt das Band auf null. Mit der Tastatur gehen Pfeil hoch, Pfeil runter und Entf.
4. **Klangbilder:** acht fertige Kurven, die du danach weiter anpassen kannst.
5. **Eigene Klangbilder** gelten für alle Headsets und lassen sich wieder löschen.
6. **Speichern** hebt die aktuelle Kurve unter einem Namen auf.

| Headset | Im Headset | Auf dem Rechner |
| --- | --- | --- |
| **Logitech G** mit eigenem Equalizer, zum Beispiel G733 | ja | ja |
| **SteelSeries, CORSAIR und andere über HeadsetControl** | wenn HeadsetControl es für das Modell kann | ja |
| **beyerdynamic, Razer Nari und alle übrigen** | nein | ja |

- **Auf dem Rechner** hört jedes Programm die Kurve, solange DesktopManager läuft, auch nur im Tray. Standardausgabe und Lautstärke ändern sich nicht. Andere Ausgänge bleiben unverändert.
- **Leiser bei angehobenen Bändern:** Damit nichts verzerrt, senkt die App den Ton insgesamt so weit ab, wie die Kurve ihn anhebt.
- **Voraussetzung** ist PipeWire mit WirePlumber ab Version 0.5. In den Klangeinstellungen des Systems erscheint dann ein Ausgang „Equalizer für …“, den du nicht auswählen musst.
- **beyerdynamic:** Das MMX 100 wireless hat einen eigenen Equalizer, der sich bisher nur mit der App von beyerdynamic auf dem Handy einstellen lässt. Was du dort wählst, kommt zur Kurve auf dem Rechner dazu.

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
| **MMX 100 wireless** | Akku¹, Ton, Mikrofon | Akku², Ton, Mikrofon | Ton, Mikrofon | Ton, Mikrofon |
| **MMX 130 wireless, 150 wireless, 230 wireless** | Akku¹, Ton, Mikrofon | Ton, Mikrofon | Ton, Mikrofon | Ton, Mikrofon |
| **MMX 200 wireless** | Akku¹, Ton, Mikrofon | dazu, ob das Headset an ist | Ton, Mikrofon | Ton, Mikrofon |
| **MMX 100, 150, 300, 300 PRO, 330 PRO mit Kabel** | – | – | Ton und Mikrofon, wo es einen USB-Anschluss gibt | Ton, Mikrofon |

¹ Das Headset muss den Akkustand an Linux melden.<br>
² Bluetooth muss am Rechner an sein, koppeln musst du nichts.

- **Akku am Funk-Adapter:** Die Adapter selbst nennen keinen Akkustand. Das MMX 100 wireless sendet ihn aber nebenher über Bluetooth aus, dazu, ob das Ladekabel steckt. Neben dem Akkustand steht deshalb „am Kabel, lädt“, „voll, am Ladekabel“ oder „ohne Kabel“, dazu die Uhrzeit, seit der das so ist. Die Uhrzeit fehlt, wenn die App den Wechsel nicht selbst gesehen hat, etwa direkt nach dem Start. Die App hört dafür alle 30 Sekunden kurz zu, bei offenem Fenster alle 5 Sekunden. Ist gerade ein anderes Audiogerät über Bluetooth verbunden, hört sie seltener zu, um den Ton nicht zu stören. Bei den anderen Modellen ist das noch nicht geprüft. Meldet dein Headset ihn über Bluetooth an Linux, zeigt ihn die App.
- **Klinkenstecker:** Der Rechner kann ein solches Headset nicht erkennen. Wähle es unter „Einstellungen“, „Headset mit Klinkenstecker“ aus.
- **Tastenbelegung, Geräuschunterdrückung und der Equalizer im Headset** gehen nur in der App von beyerdynamic auf dem Handy. Das Protokoll dafür ist nicht bekannt. Den Klang stellst du stattdessen [auf dem Rechner](#equalizer) ein.

## Redragon, Sharkoon, HXSJ und Royal Kludge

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

Diese Modelle sind nach der Beschreibung des Protokolls eingebaut und mit nachgebauten Geräten geprüft, noch nicht mit echten.

### Royal Kludge RK-M75

Das gilt für die Fassung mit ISO-Tasten und der USB-Kennung `258A:01AC`, am USB-Kabel. Am Funk-Empfänger gehen Akku, Effekt, Farbe, Helligkeit, Tempo, Licht an und aus, Schlafzeit und Tastensperren. Lichtstudio und Farbe je Taste gehen dort nicht. Über Bluetooth zeigt die App nur den Akku.

- **Farbe je Taste:** im [Lichtstudio](#lichtstudio). Die Tastatur vergisst ein Bild nach etwa einer Sekunde, deshalb schickt die App es ständig nach. Danach zeigt die Tastatur wieder ihren eigenen Effekt.
- **Effekte:** Farbe, Helligkeit und Tempo merkt sich die Tastatur für jeden Effekt einzeln.
- **Gespeichertes Bild:** Male im Lichtstudio ein Bild und wähle dann diesen Effekt. Es bleibt in der Tastatur und leuchtet auch ohne App.
- **Licht aus und an:** Der Knopf mit der Lampe in der Übersicht und der Eintrag im Tray schalten das Licht aus und beim nächsten Mal wieder so ein, wie es war. Malte gerade das Lichtstudio, macht es danach weiter. Bei Razer-Geräten stellt der Knopf die Helligkeit auf 0 und merkt sich den Wert davor.
- **Display:** Auf Wunsch zeigt es die Lautstärke des Rechners, die App schickt sie alle zwei Sekunden. Uhrzeit, Auslastung, eigene Bilder und Texte zeigt es nicht. CPU und Arbeitsspeicher bringst du stattdessen als Balken auf die Tasten, mit der Vorlage „Rechner im Blick“ im [Lichtstudio](#lichtstudio).
- **Akku:** erscheint am Funk-Empfänger als eigenes Gerät. Am USB-Kabel verrät die Tastatur ihn nicht, dort steht er nur auf ihrem eigenen Display. Schläft sie, kann es bis zu fünf Minuten dauern, bis der Stand wieder kommt. Über Bluetooth zeigt die App ihn, wenn die Tastatur ihn dem System meldet.

#### Tasten prüfen

Normalerweise brauchst du das nicht: Der eingebaute Plan ist an einer echten RK-M75 Taste für Taste geprüft. Leuchtet bei dir im Lichtstudio trotzdem eine andere Taste als gewählt, geh die Tastatur einmal durch. Das dauert etwa zwei Minuten.

![Geführte Tastenprüfung, erkannte Tasten sind grün umrandet](bilder/tastenpruefung.webp)

1. **Fortschritt:** Unter „Funktionen“ auf „Prüfung starten“ klicken. Eine Taste leuchtet weiß. Drück sie, dann kommt die nächste. Deine Tastendrücke lösen dabei im Fenster der App nichts aus.
2. **Nichts leuchtet:** wenn du nirgends ein weißes Licht siehst. Bei einem Platz ohne Leuchte ist das richtig.
3. **Zurück:** wiederholt die letzte Taste.
4. **Bis hier speichern:** Für den Rest gilt weiter der eingebaute Plan.

Fn meldet sich nicht am Rechner. Klick sie im Bild an, wenn sie leuchtet. Die App liest während der Prüfung mit, welche Taste du drückst, und speichert nur, welche Leuchte zu welcher Taste gehört. „Prüfung vergessen“ bringt den eingebauten Plan zurück.

Akkustand und Einstellen am Funk-Empfänger sind noch nicht an einem echten geprüft. An einer echten RK-M75 leuchten die Tasten und das Display zeigt die Lautstärke. Die übrigen Einstellungen sind bisher nur mit einem nachgebauten Gerät geprüft.

## Notebook und Wacom

Tastatur, Touchpad und Trackpoint deines Notebooks und Tablets mit Stift stehen am Ende der Geräteliste. Eingebaute Geräte haben keinen eigenen Akku, deshalb erscheinen sie nicht im Tray.

| | GNOME | Cinnamon | KDE Plasma | andere Desktops |
| --- | --- | --- | --- | --- |
| **Tastaturlicht**, Empfindlichkeit des Trackpoints, FnLock | ja | ja | ja | ja |
| **Tastaturlicht in Pausen ausschalten** | ja | ja | nein | nein |
| **Touchpad**, Tempo, Scrollen, Antippen | ja | ja | ja | nein |
| **Wiederholung der Tasten** | ja | ja | nein | nein |
| **Stift und Tablet** | ja | ja | ja, ohne Belegung der Tasten | nein |

Es sind dieselben Werte wie in den Einstellungen deines Desktops. Was du dort änderst, erscheint in der App nach zwei Sekunden.

### Tastatur im Notebook

![Seite der Notebook-Tastatur mit Licht und Sondertasten](bilder/notebook.webp)

1. **Tastaturlicht:** so viele Stufen, wie dein Notebook hat. Bei farbigem Licht kommt die Farbe dazu. Das geht ohne Kennwort.
2. **In Pausen ausschalten:** Das Licht geht aus, wenn du eine Weile nichts tust, und beim nächsten Tastendruck wieder an.
3. **Tastenwiederholung:** wie lange du eine Taste halten musst, bis sie sich wiederholt, und wie schnell.
4. **Sondertasten:** Was der Treiber kennt, zum Beispiel „Mikrofon aus“. Er zählt auch Tasten auf, die es nur bei verwandten Modellen gibt.

Je nach Notebook kommen FnLock, das Licht nach Umgebungshelligkeit und die Leuchtdauer nach dem Tippen dazu. Ein Notebook ohne Tastaturlicht zeigt den Regler nicht.

### Touchpad

![Seite des Touchpads](bilder/touchpad.webp)

1. **Touchpad an oder aus**, auch nur solange eine Maus angeschlossen ist.
2. **Geschwindigkeit** des Zeigers, darunter die Beschleunigung.
3. **Beim Tippen sperren:** Der Handballen löst dann nichts mehr aus. Wie lange danach, stellst du darunter ein.
4. **Scrollen:** Richtung, Tempo und ob zwei Finger oder der rechte Rand scrollen.
5. **Antippen klickt**, auch mit zwei und drei Fingern oder zum Ziehen.
6. **Rechtsklick** mit zwei Fingern oder in der Ecke unten rechts.

### Trackpoint

![Seite des Trackpoints](bilder/trackpoint.webp)

1. **Empfindlichkeit:** wie stark der Trackpoint selbst auf Druck reagiert. Manche Modelle haben dazu Höchsttempo und Gegenschub.
2. **Geschwindigkeit** des Zeigers auf dem Bildschirm.
3. **Scrollen:** mittlere Taste halten und den Trackpoint kippen.
4. **Antippen klickt**, ohne die Tasten darunter.

Empfindlichkeit und Antippen darf unter Linux zunächst nur der Verwalter ändern. Die Karte „Noch gesperrt“ bietet dafür „Freigeben“ an. Danach dürfen es alle in der Gruppe `wheel` oder `sudo`. Weil Linux diese Werte beim Neustart vergisst, stellt die App sie beim Start wieder her.

### Wacom und andere Stift-Tablets

![Seite eines Wacom-Tablets](bilder/wacom.webp)

1. **Wie auf Papier** heißt: Jede Stelle auf dem Tablet gehört zu einer Stelle auf dem Bildschirm. „Wie eine Maus“ schiebt den Zeiger.
2. **Zeichnet auf:** welcher Bildschirm zum Tablet gehört. Das erscheint ab zwei Bildschirmen.
3. **Seitenverhältnis halten:** Kreise bleiben rund, dafür bleibt ein Rand frei.
4. **Druck** der Spitze und des Radierers, von sehr weich bis sehr hart.
5. **Tasten am Stift**.

Bei einem Stift, der direkt auf dem Bildschirm schreibt, fehlen die Punkte 1 bis 3, denn dort gibt es nichts zuzuordnen. GNOME merkt sich die Einstellungen je Stift. Setze einen neuen Stift deshalb einmal in den Systemeinstellungen unter „Grafiktablett“ auf, sonst kennt ihn auch die App nicht.

An einem ThinkPad P14s Gen 2 mit GNOME ist nachgesehen, welche Geräte und Werte Linux dort anbietet. Alles andere, auch Wacom und KDE Plasma, ist bisher nur nachgebaut geprüft.

## Gamepads, Joysticks und Lenkräder

Steck einen Controller an oder verbinde ihn über Bluetooth, dann steht er in der Geräteliste: Gamepads, Arcade-Sticks, Joysticks, Schubregler, Lenkräder, Pedale, Steuerhörner, Handbremsen und 3D-Mäuse. 870 Modelle kennt die App beim Namen. Alle anderen erkennt sie an ihren Achsen und Tasten und zeigt das passende Bild dazu.

Geräte, die es nur als Programm gibt, erscheinen nicht. Das sind zum Beispiel die Tastatur von spacenavd und die Controller, die Steam nachbildet. Auch die Tasten von Soundkarten, Monitoren und Docks bleiben draußen.

### Eingaben

![Seite eines DualSense mit Live-Anzeige](bilder/eingaben.webp)

1. **Live:** Sticks, Trigger, Achsen und Tasten bewegen sich mit. Darüber steht, wie viele Meldungen der Controller je Sekunde wirklich schickt. Gelesen wird nur, solange diese Seite offen ist.
2. **Sticks:** Der Punkt sollte in Ruhe in der Mitte stehen. Bleibt er daneben, driftet der Stick.
3. **Tasten:** Beschriftet sind sie, wo der Treiber die Belegung kennt, sonst durchgezählt.
4. **Vibration testen:** lässt je einen Motor eine halbe Sekunde laufen, bei einem Lenkrad gibt es einen kurzen Zug.
5. **Alles über dieses Gerät:** Treiber, Firmware, Kennung, Anschluss, Kraft-Effekte und mehr. Was das Gerät nicht verrät, fehlt.

Bei einer 3D-Maus hält der Dienst spacenavd das Gerät für sich. Die App liest dann bei ihm mit.

### Akku

Den Akkustand meldet das Gerät über seinen Linux-Treiber oder über Bluetooth. Die App schätzt nichts dazu:

| Gerät | Was es meldet |
| --- | --- |
| DualSense, DUALSHOCK 4 | Prozent in Schritten von 10 |
| Switch Pro Controller, Joy-Con | Stufen, zum Beispiel „Hoch“ |
| Xbox am Funkadapter mit dem Treiber xone | Stufen |
| Xbox über Bluetooth | Prozent, mit dem Treiber xpadneo Stufen |
| Steam Controller am Empfänger | Prozent |
| Stadia Controller | Prozent, nur über Bluetooth |
| 8BitDo Ultimate 2, Ultimate 2 Wireless, Ultimate 3-mode, Ultimate 3C+ | Prozent |
| 3Dconnexion SpaceMouse mit Akku | Prozent, wenn Linux es meldet |
| Xbox 360, Controller über den Treiber xpad, Flydigi, NVIDIA SHIELD | nichts, was sich ohne eigene Befehle lesen ließe |

Bei Stufen steht das Wort in der App und im Menü. Das Icon im Tray zeigt dann vier Balken statt einer Zahl.

**Stadia Controller:** Bluetooth geht nur, wenn er schon auf Bluetooth umgestellt wurde. Googles Seite dafür gibt es seit Januar 2026 nicht mehr. Sonst läuft er nur am USB-Kabel. Zum Koppeln hältst du die Stadia-Taste und Y zwei Sekunden, bis das Licht orange blinkt. Vibration braucht Linux 6.6 oder neuer.

### Licht und Lenkrad

![Einstellungen eines Lenkrads](bilder/lenkrad.webp)

1. **Lenkwinkel:** von Anschlag zu Anschlag, wirkt schon beim Ziehen.
2. **Kraft insgesamt**, Rückstellung, Federn, Dämpfung und Reibung. Welche Regler erscheinen, hängt vom Treiber ab. Mit `new-lg4ff` oder `hid-tmff2` sind es mehr als mit den Treibern im Kernel.
3. **Pedale zusammenlegen:** für alte Spiele.

Bei DualSense und DUALSHOCK 4 stellst du hier die Farbe der Lichtleiste ein, bei vielen Controllern auch die Spielerleuchten. Steht dort „Noch gesperrt“, klicke auf „Freigeben“. Treiber vergessen diese Werte beim Abstecken, deshalb setzt die App sie danach wieder.

Bisher ist das alles nur mit nachgebauten Geräten geprüft, noch an keinem echten Controller. Unter Windows gibt es diese Seiten noch nicht.

## Lichtstudio

![Lichtstudio mit allen Geräten](bilder/lichtstudio.webp)

Hier leuchten alle Geräte zusammen. Eine Szene besteht aus Ebenen, die übereinander liegen, zum Beispiel ein Verlauf mit funkelnden Sternen darauf. Die Vorschau läuft immer mit, auch wenn das Lichtstudio aus ist. Du kannst also alles in Ruhe vorbereiten.

1. **Schalter:** Erst wenn er an ist, geht das Bild an die Geräte.
2. **Rückgängig:** nimmt bis zu 30 Schritte zurück.
3. **Szenen:** Polarlicht, Regenbogen, Glut, Tiefsee oder Datenregen. „Vorlagen“ rechts neben der Überschrift öffnet die Galerie mit 183 Vorlagen, „Leere Szene“ fängt bei null an. „Umfärben“ taucht die gewählte Szene in eine von 15 Farbwelten.
4. **Bereich wählen:** bestimmt, wo eine Ebene wirkt.
5. **Malen:** färbt einzelne Tasten und LEDs.
6. **Anordnen:** schiebt die Geräte so hin, wie sie auf deinem Tisch stehen.

![Die Vorschau bleibt beim Scrollen klein oben stehen](bilder/studiovorschau.webp)

Scrollst du zu den Ebenen, schrumpft die Vorschau und bleibt oben stehen. Links daneben steht, an welcher Szene und Ebene du gerade arbeitest. Auch in der kleinen Vorschau kannst du malen und Tasten auswählen.

### Vorlagen

![Galerie der Vorlagen, jede mit bewegter Vorschau](bilder/studiovorlagen.webp)

1. **Überrasch mich:** nimmt irgendeine Vorlage in irgendeiner Farbwelt. Links daneben suchst du nach einem Namen.
2. **Gruppen:** zeigen nur einen Teil, zum Beispiel „Maus und Unterlicht“, „Musik“ oder „Reagiert auf dich“.
3. **Farbwelt:** färbt alle Vorlagen auf einmal um. „Eigene Farben“ bringt die ursprünglichen zurück.
4. **Eigenes Bild oder Logo:** macht aus einem Bild eine Szene, siehe unten.

Jede der 183 Vorlagen läuft schon in der Vorschau, auf einer kleinen Tastatur und einer Maus mit Licht rundum. Ein Klick legt die Vorlage als neue Szene an. Danach gehört sie dir: Farben, Tempo, Texte und Ebenen lassen sich ändern, und „Rückgängig“ nimmt sie wieder zurück.

![Vorlagen für Mäuse in der Farbwelt „Neon“](bilder/studiofarbwelt.webp)

![Das Feuerwerk läuft über alle Geräte](bilder/studiofeuerwerk.webp)

**Eigener Text:** Vorlagen wie „Comic-Held“, „Silvester“ und „Geburtstag“ haben eine Laufschrift. Wähle links die Ebene „Laufschrift“ und tippe rechts deinen Text, höchstens 80 Zeichen. Lesbar ist er auf Tastaturen mit einzeln beleuchteten Tasten.

![Text und Farbe der Laufschrift ändern](bilder/studiotext.webp)

**Schild mit Tastenblitz:** Die Vorlage „Sternenschild“ malt einen Rundschild mit Stern auf jedes Gerät. Darüber wandert ein Lichtschein, und jede Taste blitzt beim Tippen auf.

![Der Sternenschild, getippte Tasten blitzen gelb auf](bilder/studioschild.webp)

- **Farbe des Blitzes:** Wähle links die Ebene „Tastendruck“ und rechts die Farbe. Mit mehreren Farben wechselt sie von Taste zu Taste.
- **Tempo und Größe:** Das Tempo bestimmt, wie schnell der Blitz verlischt. Ab mittlerer Größe leuchten die Tasten ringsum schwächer mit.
- **Farben des Schilds:** Die Ebene „Sternenschild“ hat Farben für außen, den hellen Ring und die Mitte. Eine vierte Farbe färbt den Stern. Mit „Größe“ wird er größer oder kleiner.
- **Selbst weitermalen:** „Malen“ legt deine Farben darüber.

„Tastendruck“ lässt sich auch in jede andere Szene einbauen. Dafür liest die App mit, welche Taste gedrückt wurde, aber nur, solange eine Szene mit diesem Effekt läuft oder auf der Seite zu sehen ist. Sie merkt sich das wenige Sekunden im Arbeitsspeicher und speichert oder verschickt nichts. Es blitzen Tastaturen, die beim Lichtstudio mitmachen. Hast du zwei davon, blitzt dieselbe Taste auf beiden.

**Mausklicks:** „Tastendruck“ und „Tippwelle“ reagieren auch auf Klicks. Dann leuchten Mäuse, Matten und andere Geräte ohne Tasten auf. Bei „Tippwelle“ läuft von jeder Taste und jedem Klick ein Ring über alle Geräte. Mitgelesen wird unter denselben Regeln wie beim Tippen, Bewegungen der Maus zählen nicht.

![Musikpegel über einem Nebel](bilder/studiomusik.webp)

**Licht zur Musik:** Die Gruppe „Musik“ tanzt zu dem, was dein Rechner gerade abspielt. „Musikpegel“ zeigt links die tiefen und rechts die hohen Töne, „Musikpuls“ schlägt mit dem Bass. Die Lautstärke spielt keine Rolle. Die App nimmt dafür nur die Tonausgabe auf, nicht das Mikrofon, und nur, solange eine solche Szene läuft oder zu sehen ist. Gespeichert oder verschickt wird nichts. Es braucht das Programm `parec`, bei den meisten Systemen gehört es zu PipeWire oder PulseAudio (Paket `pulseaudio-utils` oder `libpulse`). In der Galerie bewegt sich das Licht zu einem gedachten Takt.

**Licht zum Rechner:** Die Gruppe „Rechner“ macht aus der Tastatur eine Anzeige. „Rechner im Blick“ zeigt für jeden CPU-Kern einen Balken, von grün bis rot, und in der rechten Spalte den Arbeitsspeicher. Hat der Prozessor mehr Kerne als die Tastatur Spalten, teilen sich mehrere eine Spalte, dann zählt der höchste Wert. Änderst du die Lautstärke, liegt für gut zwei Sekunden ein Balken darüber. Beides gibt es auch einzeln als Effekt, zum Beispiel „Lautstärke“ über einer eigenen Szene. Die App misst nur, solange eine solche Szene läuft oder zu sehen ist. Für die Lautstärke braucht sie `pactl`, bei den meisten Systemen gehört es zu `pulseaudio-utils` oder `libpulse`.

**Eigenes Bild oder Logo:** „Bild wählen“ oben in der Galerie macht aus einem Bild von deinem Rechner eine Szene. Eine Taste ist dabei ein Bildpunkt, deshalb wirken einfache Logos mit kräftigen Farben am besten. Ein einfarbiger Rand fällt weg, und seine Farbe füllt den Rest der Tastatur. GIFs bewegen sich, mit höchstens 24 Einzelbildern. Hast du ein Gerät mit Display, bringt „Auch auf dem Display zeigen“ das Bild als neue Seite dorthin. Das Bild wird nirgendwo hochgeladen.

### Bereich wählen

![Eine Ebene wirkt nur auf WASD und die Pfeiltasten](bilder/studiobereich.webp)

Mit „Bereich wählen“ bestimmst du, wo die gewählte Ebene wirkt. Klicke eine Taste oder LED an oder ziehe einen Rahmen auf, auch über mehrere Geräte. Was dazugehört, ist hell hinterlegt. Mit gedrückter Umschalttaste kommt etwas dazu. Ganz unten bei „Wo die Ebene wirkt“ wählst du ganze Geräte oder wieder „Überall“.

### Malen

![Einzeln bemalte Tasten über einer Szene](bilder/studiomalen.webp)

Mit „Malen“ ziehst du die Pinselfarbe über Tasten und LEDs. Die rechte Maustaste radiert. Das Gemalte ist eine eigene Ebene und liegt über den anderen, darunter läuft der Effekt weiter.

### Ebenen einstellen

![Effekt einstellen, die Vorschau bleibt oben stehen](bilder/studioebenen.webp)

1. **Ebenen:** Obere Ebenen verdecken die unteren. Hier fügst du neue hinzu, schiebst sie nach vorn oder hinten oder schaltest sie ab.
2. **Effekt:** 48 Stück, siehe die Liste darunter.
3. **Farben:** bis zu acht je Effekt, mit Plus und Minus.
4. **Tempo, Größe, Dichte, Richtung:** je nach Effekt.
5. **Deckkraft:** wie stark die Ebene die unteren verdeckt.
6. **Mischmodus:** „Normal“ deckt ab, „Aufhellen“ zählt das Licht dazu, „Abdunkeln“ filtert die Farben darunter.

| Gruppe | Effekte |
| --- | --- |
| Grundlagen | Eine Farbe, Malen, Verlauf, Laufschrift, Bild, Sternenschild, Akkustand |
| Bewegung | Welle, Farbrad, Farbkreis, Atmen, Ringe, Spirale, Plasma, Streifen, Scanner, Schlange, Umlauf, Perlenkette, Farbwechsel, Kaleidoskop |
| Natur | Sterne, Nordlicht, Nebel, Regen, Schnee, Brandung, Feuer, Kerzenlicht, Blasen, Lavalampe, Meteore, Blitze |
| Reagiert | Tastendruck, Tippwelle, Musikpegel, Musikpuls |
| Rechner | CPU und Speicher, Lautstärke |
| Besonderes | Feuerwerk, Warpsprung, Radar, Leiterbahnen, Tanzfläche, Störung, Pegel, Herzschlag, Blaulicht |

Beim Akkustand kommt „Akku von“ dazu: Jedes Gerät zeigt seinen eigenen Akku oder alle den eines bestimmten Geräts, zum Beispiel die Tastatur den der Maus. Beim Rollen bleibt die Vorschau oben stehen, damit du jede Änderung sofort siehst.

### Geräte anordnen

![Geräte auf dem Schreibtisch anordnen](bilder/studiotisch.webp)

1. **Anordnen:** Die Vorschau wird zum Schreibtisch, von oben gesehen. Schieb die Geräte so hin, wie sie bei dir liegen. Eine Welle läuft dann richtig von der Tastatur zur Maus.
2. **Breite und Tiefe:** die Größe deines Tisches in Zentimetern.
3. **Raster:** Beim Schieben rasten die Geräte ein. „Frei“ schaltet das aus.

Klickst du ein Gerät an, siehst du seinen Platz in Zentimetern und kannst es in Schritten von 15 Grad drehen. Mit der Tastatur geht es auch: Pfeiltasten schieben, R dreht nach rechts, Umschalt und R nach links. Vom Tisch herunter kommt kein Gerät. Die Geräte sind etwa maßstäblich gezeichnet.

„Anordnung zurücksetzen“ stellt alles wieder in Reihen auf. Ganz unten nimmst du Geräte aus dem Lichtstudio heraus. Sie behalten ihr eigenes Licht.

### Helligkeit und Farbkraft je Gerät

![Helligkeit je Gerät im Lichtstudio](bilder/studiohelligkeit.webp)

1. **Mitmachen:** nimmt ein Gerät ins Lichtstudio auf oder heraus.
2. **Helligkeit:** gilt nur für dieses Gerät und für alle Szenen. Du siehst sie schon beim Ziehen, auch in der Vorschau. So gleichst du aus, wenn die Maus heller strahlt als die Tastatur.
3. **Farbkraft:** macht blasse Farben satter und dunkle Stellen dunkler. Weiß und reine Farben bleiben gleich. Die Vorschau ändert sich dabei nicht, schau auf das Gerät. Die RK-M75 startet mit 60 %, alle anderen mit 0 %. Die Farbkraft gilt auch für Licht aus Spielen.

Die Helligkeit dämpft nur das Bild des Lichtstudios. Ist ein Gerät schon auf seiner eigenen Seite dunkel gestellt, wird es hier nicht heller als dort. Licht aus Spielen bleibt, wie das Spiel es schickt.

### Gut zu wissen

- Schaltest du das Lichtstudio aus oder beendest die App, bekommt jedes Gerät das Licht zurück, das du dafür eingestellt hast. Hast du für ein Razer-Gerät noch nie einen Effekt in der App gewählt, zeigt es bis zum nächsten Aus- und Einschalten den Farbkreis, weil es den vorigen Effekt nicht verrät.
- Bilder aus dem Lichtstudio werden nicht dauerhaft im Gerät gespeichert.
- Bewegtes Licht kostet bei Funkgeräten Akku. Weniger „Bilder pro Sekunde“ hilft.
- Bei Mäusen und Headsets ist die Lage der LEDs ungefähr gezeichnet, denn die Geräte nennen nur ihre Zahl.
- Mitmachen können Logitech-Geräte mit RGB, viele Modelle von Razer, SteelSeries, ASUS und ROCCAT und Geräte, die OpenRGB steuert. Rapoo-Mäuse haben kein RGB, das sich steuern lässt.
- Gewitter, Blaulicht und Feuerwerk blitzen. Wer empfindlich auf Lichtblitze reagiert, stellt das Tempo niedrig oder nimmt eine ruhige Vorlage.
- Der „Pegel“ tanzt nach dem Zufall, „Musikpegel“ nach der Musik.
- Effekte, die auf den Bildschirm reagieren, gibt es nicht.
- Über Bluetooth hat die Basilisk V3 Pro im Lichtstudio drei Farben: Mausrad, Logo und Unterlicht. Das Unterlicht zeigt den Durchschnitt seines Streifens.

## Spiele

Spiele färben deine Geräte passend zum Geschehen: Leben als Balken, Munition, Treffer, Team. DesktopManager versteht dafür die Schnittstellen von Razer, Logitech, CORSAIR, SteelSeries, Alienware und OpenRGB und übersetzt sie für jedes Gerät mit Farblicht, egal von welcher Marke. Beendest du das Spiel, kehrt dein eigenes Licht zurück.

![Spiele steuern das Licht](bilder/spiele.webp)

1. **Was gerade ankommt:** Hier steht das Spiel, darunter siehst du seine Farben live auf deinen Geräten.
2. **Vorführung:** zeigt acht Sekunden lang, wie es im Spiel aussieht.
3. **Spiele dürfen das Licht steuern:** Ausgeschaltet nimmt DesktopManager nichts an.
4. **Welche Geräte machen mit?** Ein Klick nimmt ein Gerät heraus. Was du ganz ausgeschaltet hast, bleibt auch im Spiel dunkel.
5. **Deine Spiele:** Der Schalter richtet ein Spiel ein. Beende es vorher.
6. **Schnittstellen:** Ein grüner Punkt heißt bereit. Rot heißt, dass ein anderes Programm den Anschluss belegt.
7. **Für OpenRGB-Programme:** DesktopManager tritt dann selbst als OpenRGB-Server auf. Lass es aus, wenn du OpenRGB benutzt.

### Ein Spiel einrichten

1. Schalte im Spiel die Beleuchtung ein. Sie heißt meist „Chroma“, „RGB“, „LED“ oder „Tastaturbeleuchtung“.
2. Starte ein Windows-Spiel einmal, damit seine Umgebung unter Proton entsteht, und beende es wieder.
3. Schalte es unter „Deine Spiele“ ein und starte es neu.

| Schnittstelle | So kommt sie ins Spiel |
| --- | --- |
| Razer Chroma über das Netz | sofort, ohne Einrichten |
| Razer Chroma als DLL, Logitech, Alienware, SteelSeries | nach dem Schalter |
| CORSAIR | nach dem Schalter. Die DLL des Spiels wird dabei gesichert und ersetzt |
| Counter-Strike 2 | nach dem Schalter: Leben auf den Zahlen, Munition auf F1 bis F12, Bombe, Blendgranate und Team |
| Dota 2 | nach dem Schalter: Leben auf den Zahlen, Mana auf F1 bis F12. Trage in Steam noch die Startoption `-gamestateintegration` ein |
| Programme für OpenRGB | nach dem Schalter „Für OpenRGB-Programme“ |

### Was du wissen solltest

- **Anti-Cheat:** Erkennt die App bei einem Spiel einen Anti-Cheat, legt sie dort keine DLL ab. Chroma über das Netz und GameSense gehen trotzdem. Manche Schutzprogramme erkennt sie nicht, zum Beispiel wenn sie erst beim Start geladen werden. Richte Online-Spiele deshalb nur ein, wenn du dir sicher bist.
- **Wieder entfernen:** Schalte das Spiel hier aus, bevor du DesktopManager löschst. Danach ist alles wie vorher.
- **Manche Chroma-Spiele lehnen ab:** Neuere Spiele prüfen, ob die DLL von Razer unterschrieben ist. Das umgeht DesktopManager nicht.
- **Nicht dabei** sind ASUS Aura, MSI Mystic Light und die dynamische Beleuchtung von Windows. Sie brauchen Teile von Windows, die es unter Proton nicht gibt.
- **Der Stand der Prüfung:** Die Brücken liefen unter Wine mit eigenen Testprogrammen in 64 und 32 Bit. Mit fertigen Spielen sind sie noch nicht geprüft.

## Displays

![Akkustände auf dem Display einer Tastatur](bilder/display.webp)

Hat eine Tastatur ein Display, das die App kennt, steht bei ihr die Seite „Display“. Die Vorschau zeigt jedes Pixel so, wie es am Gerät ankommt.

1. **Schalter:** Ist er aus, zeigt das Gerät wieder sein eigenes Bild.
2. **Seiten:** Klicke eine an, um sie zu bearbeiten. „Alle im Wechsel“ zeigt sie reihum.
3. **Seite wechseln nach:** So lange bleibt jede Seite stehen.
4. **Farben umkehren:** dunkle Schrift auf hellem Grund. Auf OLED-Displays altern leuchtende Flächen schneller.
5. **Gewählte Seite:** Hier änderst du ihren Inhalt und ihre Reihenfolge.

| Seite | Inhalt |
| --- | --- |
| Uhr | Uhrzeit und Datum |
| Akkustände | die Akkus aller verbundenen Geräte |
| Auslastung | Prozessor und Speicher |
| Text | ein eigener Text, so groß wie möglich |
| Bild | ein Bild von deinem Rechner, gerastert auf Schwarz und Weiß |
| Zeichnung | selbst gezeichnet, Pixel für Pixel |

![Eigener Text auf dem Display](bilder/displaytext.webp)

In ein Bild oder eine Zeichnung malst du direkt in der Vorschau, die rechte Maustaste radiert.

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
| **HeadsetControl** | Akku, Mithörton, Klangbild und Licht der Headsets von SteelSeries, CORSAIR und ROCCAT | Paket `headsetcontrol` aus dem AUR |
| **ratbagd** | Kone EMP, Pure und XTD, Mäuse mit SinoWealth-Chip | `sudo pacman -S libratbag`, danach DesktopManager neu starten |
| **OpenRGB** | Licht von Geräten, die DesktopManager nicht selbst beleuchtet, zum Beispiel von CORSAIR und Redragon | `sudo pacman -S openrgb` |

- **OpenRGB** muss mit seinem Server laufen: `openrgb --server`. Welche Modelle gehen, bestimmt OpenRGB.
- **Headsets** verraten die meisten Werte nicht. Die App zeigt dann deine letzte Wahl. Nach dem Einschalten kann es bis zu einer Minute dauern, bis das Headset erscheint.

## Updates

Klicke oben auf „Einstellungen“ und dann rechts auf „Updates“.

![Updates](bilder/updates.webp)

1. **Deine Version:** „Suchen“ sieht sofort nach einer neuen. Von selbst geschieht das einmal am Tag.
2. **Neue Versionen:** „Selbst einspielen“ lädt sie, prüft sie und benutzt sie ab dem nächsten Start. Bei „Nur melden“ wird nichts geladen, bis du „Laden“ klickst.
3. **Zum Service-Menü:** führt zu allem, was Firmware in Geräte schreibt, siehe [Service-Menü](#service-menü). Im Alltag brauchst du das nicht.

**Wenn eine neue Version der App nicht läuft:** Die App probiert jede neue Version vor dem Einspielen aus. Startet sie danach zweimal nicht richtig, holt der dritte Start die vorige zurück. Deine Einstellungen bleiben erhalten. Die fehlerhafte Version lässt die App aus und wartet auf die nächste.

### Service-Menü

> **Achtung:** Firmware schreiben kann ein Gerät dauerhaft unbrauchbar machen, auch mit einer Datei des Herstellers. Läuft dein Gerät, lass die Finger davon.

Alles, was Firmware schreibt, liegt hinter dieser Schranke. DesktopManager wirbt nicht dafür und meldet auch keine neue Firmware von selbst.

![Schranke vor dem Service-Menü](bilder/servicemenue.webp)

1. **Zustimmen:** Erst mit diesem Schalter lässt sich das Menü öffnen.
2. **Zurück, nichts ändern:** der richtige Knopf, wenn dein Gerät läuft.
3. **Service-Menü öffnen:** gilt nur, bis du die Seite verlässt. Danach ist wieder zu.

Vor jedem Schreiben fragt die App noch einmal groß nach. „Jetzt schreiben“ geht erst, wenn du dort bestätigst, dass das Kabel fest sitzt und der Akku geladen ist.

**Hängt ein Gerät im Bootloader,** brauchst du das Service-Menü nicht: Dann steht „Gerät zurückholen“ direkt unter „Updates“, und am Reiter ist ein Punkt.

### Stand der Firmware

![Firmware der Geräte](bilder/firmwarestand.webp)

1. **Firmware:** zeigt den Stand aller Geräte und Empfänger, soweit sie ihn verraten. Darunter stehen Einzelheiten, je nach Gerät Bootloader, Funkteil und der Stand aus der USB-Beschreibung.
2. **Aktualisieren:** erscheint nur, wenn der Hersteller die Datei für Linux bereitstellt. Der Dienst fwupd prüft dabei die Signatur. Lass den Empfänger stecken und das Gerät an. Der Akku sollte geladen sein.
3. **Beim Hersteller:** „Öffnen“ führt zu dessen Seite. Dort brauchst du meist Windows.

**Welche Firmware sich unter Linux einspielen lässt** (Stand 23.12.2026, aus der Liste des Linux Vendor Firmware Service):

| Hersteller | Mit Datei für Linux |
| --- | --- |
| **Logitech** | Unifying- und Bolt-Empfänger |
| **SteelSeries** | Aerox 3 Wireless mit Empfänger, Arctis Nova 5, Arctis Nova 3P mit Empfänger |
| **CORSAIR** | KATAR PRO XT, SABRE PRO, SABRE RGB PRO |

Für Razer gibt es dort auch keine Datei, dafür den eigenen Weg unter [Razer-Firmware schreiben](#razer-firmware-schreiben). Für G915, LIGHTSPEED-Empfänger, Rapoo, ROCCAT, Turtle Beach, Redragon, Sharkoon und beyerdynamic gibt es dort keine Datei. Meldet ein Logitech-Gerät, dass es sich aktualisieren lässt, sagt die App das dazu.

### Firmware-Sammlung

Die App kennt 162 Dateien: 81 Updater von Razer, 22 von Logitech und 59 Dateien des Linux Vendor Firmware Service für Logitech, SteelSeries, CORSAIR und Wacom. Mitgeliefert werden sie nicht, sie kommen auf Klick direkt vom Hersteller.

![Firmware-Sammlung mit den Dateien für die eigenen Geräte](bilder/sammlung.webp)

1. **Meine Geräte:** nur Dateien, die zu dem passen, was angeschlossen ist. Daneben wählst du einen Hersteller oder alles, was schon geladen ist.
2. **Laden:** Die App vergleicht die SHA-256-Summe. Stimmt sie nicht, wirft sie die Datei weg. „Alle laden“ holt, was in der Liste noch fehlt.
3. **Version:** grün heißt, im Gerät läuft dieselbe Fassung. Darunter steht die Größe.

Nach dem Laden liest die App aus der Datei, für welche Modelle sie ist und welche Version Maus und Empfänger bekommen. Was dann geht, hängt von der Datei ab:

| Datei | Einspielen |
| --- | --- |
| **fwupd** (Logitech, SteelSeries, CORSAIR, Wacom) | „Einspielen“ oder „Neu installieren“ in der Liste. fwupd prüft die Signatur, auch ältere Fassungen gehen |
| **Razer**, 31 Updater | „Einspielen“ öffnet [Razer-Firmware schreiben](#razer-firmware-schreiben) mit dieser Datei |
| **Razer**, die übrigen 50 | nur mit dem Updater unter Windows. Der Aufbau ist anders, und die App schreibt nichts, was sie nicht sicher versteht |
| **Logitech**, Updater für G-Geräte | nur unter Windows |

- **Selbst schreiben kann die App bei Razer:** Basilisk Ultimate, Basilisk V3 Pro und 35K, Cobra HyperSpeed, Cobra Pro, DeathAdder V2 Pro und V3 Pro, Mamba Wireless, Naga Pro, Naga V2 Pro, Pro Click, Viper Mini Signature Edition, Viper V2 Pro und V3 Pro, BlackWidow (2019), BlackWidow V3 und V3 Pro, BlackWidow V4 Low-profile HyperSpeed (auch Tenkeyless), DeathStalker V2 Pro (auch Tenkeyless), Huntsman, Huntsman Elite, Huntsman Mini Analog, Huntsman V2 Analog, Joro, Kitsune und Turret für Xbox One. An echter Hardware ist das nur mit der Basilisk V3 Pro geprüft.
- **Basilisk V3 Pro und V3 Pro 35K:** Es gibt eine neuere Fassung, 3.00.01. Razer bietet sie nur auf der Supportseite an. Lade sie dort und wähle sie unter „Firmware schreiben“ mit „Updater wählen“.
- **Ohne passende öffentliche Datei:** RK-M75, G915 und LIGHTSPEED-Empfänger, Rapoo, ASUS, ROCCAT, Turtle Beach, Redragon, Sharkoon, HXSJ, Saiggi und beyerdynamic.
- **Ordner:** `~/.local/share/desktopmanager/firmware`. Alle Dateien zusammen brauchen etwa 1,2 GB.

### Razer-Firmware schreiben

Bricht ein Firmware-Update bei Razer ab, bleibt die Maus oder ihr Empfänger im Bootloader hängen und reagiert nicht mehr. DesktopManager erkennt das und schreibt die Firmware neu, ohne Windows. Dasselbe geht auch, wenn das Gerät läuft, aber noch alte Firmware hat.

![Razer-Empfänger im Bootloader](bilder/rettung.webp)

1. **Gerät zurückholen:** erscheint unter „Updates“, sobald ein Gerät im Bootloader hängt. Für Geräte, die laufen, heißt derselbe Bereich „Firmware schreiben“ und steht im [Service-Menü](#service-menü).
2. **Razer-Seite öffnen:** Dort gibt es den Updater für dein Modell. Einfacher ist die [Firmware-Sammlung](#firmware-sammlung) im Service-Menü.
3. **Datei wählen:** Die App startet den Updater nicht, sie liest nur die Firmware heraus.
4. **Inhalt:** welche Versionen in der Datei stehen. Ein Schloss heißt, dass genau diese Datei aus der Sammlung stammt oder schon geprüft ist. Bei anderen warnt die App: Nimm sie nur, wenn sie direkt von Razer kommt.
5. **Gerät:** Den Namen nennt das Gerät selbst. Passt die Firmware nicht dazu, lässt sich nichts schreiben.
6. **Retten:** anklicken, die Warnung lesen, den Schalter umlegen und „Jetzt schreiben“ klicken. Die App sichert den alten Inhalt, löscht, schreibt, vergleicht alles und startet das Gerät neu. Das dauert etwa eine Minute. Zieh so lange nichts ab.

- **Maus in den Bootloader bringen:** ausschalten, linke und rechte Taste und das Mausrad etwa 7 Sekunden gedrückt halten und dabei das Kabel anstecken.
- **Empfänger:** direkt an den Rechner stecken. Läuft er noch, schaltet die App ihn selbst um. Meldet er sich am USB gar nicht mehr, kommt auch diese Rettung nicht an ihn heran.
- **Wenn etwas schiefgeht:** Das Gerät bleibt im Bootloader, und du kannst es noch einmal versuchen. Der alte Inhalt liegt in `~/.local/state/desktopmanager/rettung`.
- **Geprüft:** an einer echten Basilisk V3 Pro am Kabel mit Razers Updater 3.00.01. Empfänger und andere Modelle mit demselben Bootloader sind bisher nur nachgebaut getestet.

### Firmware der RK-M75 schreiben

Geht nur mit der RK-M75 mit ISO-Tasten (`258A:01AC`) am USB-Kabel und nur unter Linux. Andere RK-Tastaturen lehnt die App ab, auch die M75 mit anderer Kennung.

**V5008 von RK nicht einspielen.** Sie nennt dieselbe Kennung, passt aber nicht: Auf einer echten M75 fehlte danach das Menü auf dem Display, und die Tastatur startete alle 37 Sekunden neu. DesktopManager lehnt die Datei ab. Der Weg hier dient dazu, eine eigene Sicherung zurückzuschreiben.

![Firmware der RK-M75](bilder/tastaturfirmware.webp)

1. **Datei:** Klicke auf „Sicherung V5000 wählen“. Der Knopf erscheint, wenn eine Sicherung mit einer anderen Version da ist. Das schreibt noch nichts.
2. **Tastatur:** Steht dort „Zugriff einrichten“, klicke zuerst darauf. Ohne diese Freigabe käme die App nach dem Umschalten nicht an die Tastatur.
3. **Neu schreiben:** anklicken, die Warnung lesen, den Schalter umlegen und „Jetzt schreiben“ klicken. Die Tastatur tippt so lange nicht, nimm die Maus. Lass das Kabel stecken.

Die App liest zuerst die jetzige Firmware aus und speichert sie. Klappt das nicht, löscht sie nichts. Danach löscht und schreibt sie, vergleicht jedes Byte und gibt die neue Firmware erst dann frei.

- **Tastatur hängt, gelöscht ist nichts:** Dann steht dort „Normal starten“. Die App startet die Tastatur neu, ohne etwas zu löschen oder zu schreiben. Umstecken allein hilft nicht. Reißt das Auslesen ab, nimm ein anderes USB-Kabel. Steht dort „Zugriff einrichten“, klicke zuerst darauf.
- **Bricht das Schreiben ab:** Die Tastatur sollte im Bootloader bleiben. Lass sie stecken und klicke auf „Retten“. An einer echten M75 ist das noch nicht bestätigt.
- **Sicherungen:** liegen in `~/.local/state/desktopmanager/rettung` und beginnen mit `01ac-`. Mit „Andere Datei“ wählst du eine bestimmte.

## Einstellungen

![Einstellungen](bilder/einstellungen.webp)

1. **Bereiche:** Hier wechselst du zwischen Einstellungen, Updates und Über.
2. **Design:** „Tafkardarso“ ist kantig und leuchtet in Neon. Das runde N8 Design gibt es in sieben Farbwelten, „Daylight“ ist hell.
3. **Symbole in der Leiste:** Ziehe die Geräte in deine Reihenfolge. Der Schalter in der Zeile blendet ein Gerät aus. Mit der Tastatur verschieben die Pfeiltasten, die Leertaste schaltet. Es gilt für den Tray und für den Einbau in GNOME und KDE Plasma.
4. **Ein Symbol je Gerät:** Ausgeschaltet bleibt ein einziges Symbol für das Gerät mit dem niedrigsten Akku.
5. **Höchstens anzeigen:** So viele Symbole erscheinen, von oben gezählt.
6. **Akku im Tray:** als Zahl, Füllstand oder Ring.
7. **Warnung bei schwachem Akku:** ab welchem Stand du eine Nachricht bekommst.
8. **Beim Anmelden starten:** startet still im Tray.
9. **Runde Fenster:** DesktopManager zeichnet seinen Rahmen selbst, mit runden Ecken und weichem Schatten. Unter GNOME ist das von Anfang an so, woanders kommt der Rahmen vom System.
10. **Tastatur beim Beenden freigeben:** Die Tastatur kehrt zu ihrem eigenen Profil zurück, wenn du die App beendest.
11. **Gerätezugriff:** erneuert die Zugriffsregel, zum Beispiel wenn neue Marken dazukommen.
12. **Headset mit Klinkenstecker:** Der Rechner erkennt ein solches Headset nicht. Wähle hier dein Modell.

![Dieselbe App im N8 Design](bilder/designn8.webp)

So sieht dieselbe App im Design „N8 Night“ aus. Wechseln geht jederzeit, es ändert nur das Aussehen.

## Einbau in den Desktop

DesktopManager fügt sich in GNOME, KDE Plasma und Windows ein. Unter „Einstellungen“ gibt es dafür einen Schalter. Er erscheint, wenn die App einen dieser Desktops erkennt. Im Terminal heißt dasselbe `desktopmanager einbauen` und `desktopmanager ausbauen`. Updates der App halten den Einbau aktuell. Mit den Geräten spricht weiter die App. Erweiterung und Widget zeigen ihren Stand an und reichen Klicks weiter. Läuft die App nicht, bleiben sie leer.

Welche Akkustände in der Leiste stehen, wie viele und in welcher Reihenfolge, stellst du unter „Einstellungen“, „Symbole in der Leiste“ ein. Solange Erweiterung oder Widget laufen, blendet die App ihre eigenen Icons im Tray aus. „Auswählen“ neben „Tafkardarso für den ganzen Desktop“ führt direkt zu Design, Fenstern und Farben.

### GNOME

![GNOME im Tafkardarso-Design](bilder/gnome.webp)

Nach dem Einschalten einmal abmelden und wieder anmelden. Nötig ist GNOME 51.

![Geräte in den Schnelleinstellungen](bilder/gnomemenue.webp)

In den Schnelleinstellungen steht eine Kachel mit deinen Geräten. Ein Klick auf ein Gerät zeigt DPI-Stufen, Licht und Helligkeit. In der Leiste stehen die Geräte, die du in der App ausgewählt hast. Ganz unten kannst du DesktopManager beenden.

Was du davon haben möchtest, wählst du in der App „Erweiterungen“ bei DesktopManager unter „Aussehen“. Alles lässt sich einzeln ausschalten:

- **GNOME-Shell:** Leiste, Schnelleinstellungen, Kalender und Übersicht
- **Fensterrahmen:** Neonkante um jedes Fenster
- **Farben der Fenster:** Titelleisten, Hintergrund, Seitenleisten und Knöpfe, mit gleichen Rundungen und weichen Übergängen. Gilt ab dem nächsten Öffnen eines Programms und nur im dunklen Stil, der dabei mit eingeschaltet wird
- **Schriftart:** IBM Plex Sans in Menüs, Fenstern und Titelleisten, in deiner eingestellten Größe. Die Schrift ist frei und liegt der App bei

Beim Ausschalten kommen deine vorige Schrift, dein voriger Stil und deine eigene `gtk.css` zurück.

![Programme in GTK 3 und Qt in den Farben von Tafkardarso](bilder/gnomefenster.webp)

Nicht jedes Programm lässt sich umfärben:

- Firefox, Chrome, Steam, Discord, VS Code und andere Programme mit eigenem Design übernehmen die Farben gar nicht oder nur zum Teil. Der Neonrahmen gilt auch für sie
- Qt-Programme zeichnen ihre Titelleiste selbst, sie bleibt grau. Programme von KDE nehmen oft ihr eigenes Farbschema
- Textfelder von Editoren und Terminals haben eigene Farbschemata
- Flatpak-Programme sehen deine Dateien nicht. Mit `flatpak override --user --filesystem=xdg-config/gtk-4.0:ro --filesystem=xdg-config/gtk-3.0:ro` erlaubst du ihnen das Lesen der Farben

In die Einstellungen von GNOME selbst lässt GNOME keine fremden Seiten, deshalb liegt dieses Fenster bei den Erweiterungen.

### KDE Plasma

![Widget und Design in KDE Plasma](bilder/plasma.webp)

Nach dem Einschalten einmal abmelden und wieder anmelden. Das Widget erscheint von selbst im Systemabschnitt der Kontrollleiste. Unter dem Symbol steht je ausgewähltem Gerät ein kleiner Balken, denn dort hat jedes Widget nur ein Feld. Möchtest du Symbole mit Prozentzahl nebeneinander, füge das Widget „DesktopManager“ direkt zur Kontrollleiste hinzu. Ein Klick öffnet die Liste mit DPI, Licht und Helligkeit.

![DesktopManager in den Systemeinstellungen](bilder/plasmaeinstellungen.webp)

In den Systemeinstellungen steht DesktopManager unter „Eingabe & Ausgabe“ und öffnet die App.

Das Design wählst du unter „Farben & Designs“, „Globales Design“, „Tafkardarso“. Es bringt Farben, Fenster-Dekoration und Plasma-Stil mit. Jeder Teil lässt sich auch einzeln wählen. Die Kontrollleiste übernimmt es manchmal erst nach dem nächsten Anmelden. Vor dem Ausbauen wähle ein anderes Design, solange bleiben seine Dateien liegen.

### Windows

![DesktopManager unter Windows](bilder/windows.webp)

Lade [DesktopManager-Setup.exe](https://github.com/dhartmann1979/DesktopManager/releases/latest/download/DesktopManager-Setup.exe) und starte es. Es braucht keine Administratorrechte. Weil das Setup nicht signiert ist, warnt Windows davor: „Weitere Informationen“, „Trotzdem ausführen“. Neue Versionen spielt die App selbst ein.

Der Schalter „Design für Windows“ richtet das Design „Tafkardarso“ ein: dunkel, blaue Akzente, farbige Titelleisten und ein eigener Hintergrund. Zurück geht es unter „Personalisierung“, „Designs“. Danach kannst du den Schalter ausschalten.

Unter Windows fehlt noch einiges:

- Equalizer und Lautstärke von Headsets am Rechner, Licht zur Musik, Akkustände reiner Bluetooth-Geräte
- Firmware schreiben. Nimm dafür das Programm des Herstellers
- Seiten für Touchpad, Trackpoint und Notebook-Tasten. Dafür hat Windows eigene Einstellungen
- Gamepads, Joysticks und Lenkräder
- Licht, das auf Tippen reagiert: Windows lässt Programme nicht bei Tastaturen mitlesen

Beende G HUB, Synapse und ähnliche Programme. Sonst überschreiben sich die Einstellungen gegenseitig.

## Über

![Über DesktopManager, mit allen gefundenen Geräten](bilder/info.webp)

1. **Von wem die App ist:** DesktopManager ist eine Software von Tafkardarso. Darunter steht deine Version.
2. **Gefundene Geräte:** mit Verbindung, Kennung und Firmware. Diese Angaben helfen, wenn du ein Problem meldest.
3. **Neu suchen:** sucht noch einmal nach allen Geräten.

## Wenn etwas nicht klappt

| Was du siehst | Was hilft |
| --- | --- |
| Kein Icon im Tray bei GNOME | Erweiterung AppIndicator einschalten |
| Statt des Icons erscheint nach dem Anmelden das Fenster | Es gibt keinen Tray. Bei GNOME fehlt die Erweiterung AppIndicator |
| „Zugriff fehlt“ | „Zugriff einrichten“ klicken, danach das Gerät oder den Empfänger einmal neu einstecken |
| „Schläft oder ist aus“ | Maus bewegen oder eine Taste drücken |
| Gerät fehlt | Empfänger prüfen, dann unter „Über“ auf „Neu suchen“ |
| Gerät einer neuen Marke fehlt nach einem App-Update | „Einstellungen“, „Gerätezugriff“ erneuern |
| Einstellungen springen zurück | Solaar, OpenRGB oder OpenRazer beenden. Je Gerät darf nur ein Programm steuern |
| Über Bluetooth nur der Akkustand | Bei Rapoo und den meisten Razer-Geräten geht Einstellen nur mit Empfänger oder Kabel. Ausnahme ist die Basilisk V3 Pro |
| Razer-Maus oder Empfänger reagiert nach einem Update nicht mehr | [Razer-Firmware schreiben](#razer-firmware-schreiben) |
| „Die Funkverbindung zur Maus ist gerade zu schlecht“ | Empfänger näher an die Maus, am besten mit dem Verlängerungskabel. Danach noch einmal versuchen |
| „Diese Maus wurde noch nicht geprüft“ | Das Modell ist der App nicht sicher bekannt. Sie schreibt dann absichtlich nichts hinein |
| „Der Speicher dieser Maus ist anders aufgebaut als erwartet“ | Die Maus wird nicht verändert. Melde bitte Modell und Firmware aus „Über“ |
| Abtastrate der G915 lässt sich nicht ändern | Zuerst Licht oder G-Tasten über DesktopManager einschalten |
| Trackpoint lässt sich nur teilweise einstellen | Auf seiner Seite auf „Freigeben“ klicken. Dein Benutzer muss zur Gruppe `wheel` oder `sudo` gehören |
| Keine Live-Anzeige bei einer 3D-Maus | Auf der Seite „Eingaben“ auf „Freigeben“ klicken |
| Kürzel auf G-Tasten tun nichts | Auf der Seite „G-Tasten“ auf „Freigeben“ klicken |
| Licht reagiert nicht auf die Seite „Beleuchtung“ | Das Lichtstudio ist an. Schalte es aus oder nimm das Gerät dort heraus |
| Ein Spiel ändert das Licht nicht | Beleuchtung im Spiel einschalten, das Spiel unter „Spiele“ einrichten und neu starten. „Vorführung“ zeigt, ob deine Geräte mitmachen |
| „Anschluss 54235 ist schon belegt“ | Ein anderes Programm nimmt Chroma entgegen. Beende es und schalte „Spiele dürfen das Licht steuern“ einmal aus und ein |
| „GitHub ist gerade nicht erreichbar“ | Später noch einmal „Suchen“ klicken. Die App läuft normal weiter |
| Nach einer abgebrochenen Prüfung tut das Seitenrad nichts | Maus bewegen und kurz warten, sonst die Prüfung wiederholen |
| Rapoo-Maus verhält sich seltsam | Vorlage „Vor DesktopManager“ laden |

Eine Rapoo-Maus prüft `desktopmanager pruefen`. Beende vorher die App. Der Test verstellt kurz einige Werte und stellt sie zurück.

Mehr Meldungen zeigt `desktopmanager --verbose` im Terminal.

## Entfernen

Unter Windows: „Einstellungen“, „Apps“, „DesktopManager“, „Deinstallieren“.

Unter Linux: Lade das Paket wie bei der Installation und starte `./install.sh --uninstall`. Deine Einstellungen bleiben in `~/.config/desktopmanager` und der Akkuverlauf in `~/.local/state/desktopmanager`, bis du die Ordner löschst. Die Zugriffsregeln entfernst du mit `sudo rm -f /etc/udev/rules.d/70-desktopmanager*.rules`.
