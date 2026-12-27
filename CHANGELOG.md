# Änderungen

## 1.22.1

- **Stadia Controller:** eigenes Gerätebild, alle Tasten mit Namen, auch Assistant und Aufnahme, und der Akkustand über Bluetooth. Bisher nur mit einem nachgebauten Gerät geprüft

## 1.22.0

- **Gamepads, Joysticks, Schubregler, Lenkräder, Pedale und 3D-Mäuse (Linux):** 870 Modelle mit Namen, alle anderen erkennt die App an ihren Achsen und Tasten. Dazu 17 neue Gerätebilder
- **Akkustand** über USB, Funk-Empfänger und Bluetooth, soweit das Gerät ihn meldet. Kennt es nur Stufen, steht dort zum Beispiel „Hoch“ statt einer Prozentzahl
- **Neue Seite „Eingaben“:** Sticks, Trigger, Pedale und Tasten live, gemessene Abtastrate, Vibrationstest und alle Angaben zum Gerät
- Lichtleiste und Spielerleuchten, bei Lenkrädern Lenkwinkel und Kräfte. Dafür einmal auf „Freigeben“ klicken
- Virtuelle Geräte wie die Tastatur von spacenavd und Tasten von Soundkarten erscheinen nicht mehr
- `desktopmanager status` ist schneller fertig, wenn viele Geräte mit Akku da sind
- Die Spielgeräte sind bisher nur mit nachgebauten Geräten geprüft

## 1.21.1

- **Schriftart in GNOME:** Der Schalter konnte die Schrift riesig machen, wenn deine bisherige Schrift eine eigene Strichstärke hatte. Jetzt bleibt deine Größe erhalten, und es wird nie eine Größe außerhalb von 6 bis 32 gesetzt
- Wählst du zwischendurch selbst eine andere Schrift, kommt beim Ausschalten diese zurück

## 1.21.0

- **Symbole in der Leiste:** Du wählst, welche Geräte ein Symbol haben, wie viele es höchstens sind und in welcher Reihenfolge sie stehen, einfach durch Ziehen. Das gilt für Tray, GNOME und KDE Plasma
- **Keine doppelten Akkustände:** Solange GNOME oder KDE Plasma sie selbst zeigt, blendet die App ihre Icons im Tray aus
- **Farben der Fenster:** Tafkardarso färbt in GNOME jetzt auch Programme in GTK 3 und Qt, mit einheitlichen Rundungen und weichen Übergängen
- **Schriftart:** IBM Plex Sans für den ganzen Desktop, einzeln schaltbar. Beim Ausschalten kommt die vorige Schrift zurück
- Unter GNOME und KDE nach dem Update einmal ab- und wieder anmelden

## 1.20.0

- **Firmware schreiben liegt jetzt hinter einem Service-Menü.** Es öffnet sich nur nach einer großen Warnung und deiner Zustimmung und schließt sich, sobald du die Seite verlässt. Vor jedem Schreiben fragt die App noch einmal groß nach
- Neue Firmware meldet die App nicht mehr von selbst. Hängt ein Gerät im Bootloader, findest du „Gerät zurückholen“ weiter direkt unter „Updates“
- **RK-M75: Jede Taste leuchtet ab Werk richtig.** Der Plan wurde an einer echten Tastatur Taste für Taste geprüft und ist jetzt fest eingebaut. Die Prüfung musst du nicht mehr selbst machen, sie bleibt für Tastaturen, die abweichen
- Der Regler „Untere Buchstabenreihe“ ist damit überflüssig und entfällt

## 1.19.0

- **Lichtstudio: Farbkraft je Gerät.** Manche Tastaturen geben Farben blass wieder, weil sie schwache Farbanteile zu hell zeigen. Der neue Regler neben der Helligkeit gleicht das aus
- **Licht an/aus bei Razer.** Hatte eine Zone wie Rad oder Logo ihre eigene Farbe, blieb sie beim Ausschalten an. Die Basilisk V3 und einige Tastaturen hatten gar keinen Knopf. Jetzt schalten alle Razer-Geräte mit einstellbarer Helligkeit ganz aus und danach wieder so ein wie zuvor, auch über Bluetooth
- Die RK-M75 startet mit 60 % Farbkraft und wirkt damit satter. Alle anderen Geräte bleiben, wie sie waren

## 1.18.0

- **Lichtstudio: Helligkeit je Gerät.** Unten bei „Geräte im Lichtstudio“ hat jedes Gerät seinen eigenen Regler. Er wirkt schon beim Ziehen und gilt für alle Szenen

## 1.17.5

- **V5008 für die RK-M75 ist zurückgezogen:** Sie nennt dieselbe Kennung, passt aber nicht. Auf einer echten M75 fehlte danach das Menü auf dem Display, und die Tastatur startete alle 37 Sekunden neu. Die App bietet sie nicht mehr an und schreibt sie nicht mehr
- „Sicherung V5000 wählen“ holt die alte Firmware ohne Suchen im Dateifenster
- Die Sperre hinter Docks und USB-Hubs aus 1.17.4 ist wieder weg. Schuld an den Abrissen war das Kabel. Vor dem Löschen liest die App weiterhin zweimal vollständig aus

## 1.17.4

- **RK-M75 hing nach „Neu schreiben“ wieder im Update-Modus:** Riss das Auslesen ab, kam auch der Neustart nicht mehr an. „Normal starten“ lässt das Auslesen jetzt weg, wenn die App die Tastatur selbst umgeschaltet und nichts gelöscht hat. Den Neustart wiederholt sie bei Bedarf
- Hinter einem Dock oder mehreren USB-Hubs beginnt das Update gar nicht erst. Die App bittet dann, die Tastatur direkt an den Rechner zu stecken

## 1.17.3

- **Firmware der RK-M75:** Vor dem Löschen liest die App die alte Firmware zweimal vollständig aus und macht nur bei gleichem Ergebnis weiter. Reißt das Lesen ab, beginnt sie es neu, höchstens dreimal
- „Normal starten“ sagt jetzt auch dann, dass die Tastatur wieder läuft, wenn dabei das Auslesen abgerissen ist
- Der Ablauf steht danach mit Zeit und Fehlernummer in `~/.local/state/desktopmanager/rettung/rk-protokoll.txt`

## 1.17.2

- **RK-M75 hing nach „Jetzt schreiben“ im Update-Modus:** Linux legt für den Bootloader dieser Tastatur keinen hidraw-Knoten an. Die App spricht ihn jetzt direkt über USB an
- „Normal starten“ holt eine solche Tastatur zurück: Firmware auslesen, sichern, neu starten. Gelöscht und geschrieben wird dabei nichts
- „Zugriff einrichten“ ist dafür einmal neu nötig

## 1.17.1

- „Einspielen“ in der Firmware-Sammlung sagt jetzt, wie es bei „Firmware schreiben“ weitergeht, und hebt den Kasten hervor. Vorher sah es so aus, als passiere nichts

## 1.17.0

- **Basilisk V3 Pro über Bluetooth:** macht im Lichtstudio mit, mit je einer Farbe für Mausrad, Logo und Unterlicht. Neu sind dort auch Farbkreis und Welle
- Die Maus vergisst ihr Licht über Bluetooth beim Ausschalten. Die App setzt es nach dem Verbinden wieder und meldet, wenn die Maus es nicht übernimmt
- **RK-M75 am Funk-Empfänger:** Effekt, Farbe, Helligkeit, Tempo, Licht an und aus, Schlafzeit und Tastensperren. Lichtstudio und Farbe je Taste gehen nur am USB-Kabel
- Behoben: Über Bluetooth erschien die RK-M75 als Gerät von Logitech, weil sie dessen Nummer benutzt. Ihr Akkustand stimmt dort
- Einstellen lässt sich die RK-M75 über Bluetooth nicht, sie bietet dafür keinen bekannten Weg an
- Licht über Bluetooth und Funk ist bisher nur an nachgebauten Geräten geprüft

## 1.16.0

- **Firmware der Royal Kludge RK-M75:** DesktopManager schreibt V5008 selbst in die RK-M75 mit ISO-Tasten (`258A:01AC`), ohne Windows. Vorher liest es die jetzige Firmware aus und hebt sie auf. Bisher nur an einer nachgebauten Tastatur geprüft, [Anleitung mit den Risiken](docs/HANDBUCH.md#firmware-der-rk-m75-schreiben)
- Dateien für andere RK-Tastaturen lehnt die App ab, auch die der deutschen M75 mit anderer Kennung
- Bricht das Schreiben ab, bietet die App die Tastatur im Bootloader zum Retten an
- Aus „Razer-Firmware schreiben“ ist „Firmware schreiben“ geworden

## 1.15.0

- GNOME 51: Erweiterung mit Akkuständen, DPI, Licht und Helligkeit in den Schnelleinstellungen, dazu das Tafkardarso-Design für Leiste, Fenster und Apps
- KDE Plasma 6: Widget, Eintrag in den Systemeinstellungen und globales Design „Tafkardarso“ mit Fenster-Dekoration
- Beides schaltest du unter „Einstellungen“ mit „Einbau in …“ ein, oder mit `desktopmanager einbauen`
- Windows 10 und 11: DesktopManager-Setup.exe mit Autostart, eigenen Updates und einem Design für Windows
- Behoben: Unter KDE beendete sich die App beim Start im Tray sofort
- RK-M75: Die Tastenprüfung erkennt die Taste neben der Eingabetaste („#“ auf deutschen Tastaturen). Für Fn, das nichts an den Rechner meldet, klickst du die Taste im Bild an
- RK-M75: „Gespeichertes Bild“ meldet keinen Fehler mehr, wenn die Tastatur ihre gespeicherten Farben nicht nennt
- Einbau in GNOME, KDE und Windows ist in Testumgebungen geprüft, noch nicht auf einem echten Rechner

## 1.14.0

- Royal Kludge RK-M75: geführte Tastenprüfung unter „Funktionen“. Eine Taste leuchtet, du drückst sie, dann kommt die nächste. Danach trifft das Lichtstudio jede Taste
- RK-M75: Knopf „Licht ausschalten“ in der Übersicht und im Tray, wie bei der G915. Beim Einschalten kommt das vorige Licht zurück, auch das Lichtstudio
- Lichtstudio: neue Gruppe „Rechner“. Balken für jeden CPU-Kern und den Arbeitsspeicher, und beim Drehen am Lautstärkeregler ein Balken für die Lautstärke. Läuft auf allen Geräten, die das Lichtstudio beleuchtet
- RK-M75: Die Firmware steht jetzt so da, wie Royal Kludge sie schreibt, zum Beispiel V5000 statt 50.00
- Neue Bilder, näher am Original: RK-M75 in Schwarz, Grau und Beige, Razer Basilisk und Razer Cobra
- RK-M75, Akku am USB-Kabel: An einer echten Tastatur 19 Lesebefehle ausprobiert, keiner nennt den Akkustand

## 1.13.0

- Royal Kludge RK-M75: eigene Zeichnung mit der Anordnung der echten Tastatur, also F-Tasten in Gruppen, Fn-Taste, Drehknopf, Display und tiefer gesetzte Pfeiltasten. Vorher stand dort die allgemeine 75-%-Tastatur

## 1.12.0

- Royal Kludge RK-M75: Akkustand und Laden am Funk-Empfänger (`258A:0148` und `258A:0150`), über Bluetooth, wenn die Tastatur ihn dem System meldet. Am USB-Kabel ist dafür kein Befehl bekannt
- Schläft die Tastatur, fragt die App nur noch alle fünf Minuten, damit sie nicht aufwacht
- Geprüft an einem nachgebauten Empfänger, an einem echten noch nicht

## 1.11.0

- Neu: Royal Kludge RK-M75 mit ISO-Tasten (`258A:01AC`) am USB-Kabel. Lichtstudio und Spiele färben jede Taste einzeln
- 17 Effekte der Tastatur mit Farbe, Helligkeit und Tempo, dazu Schlafzeit, Sperre der Super-Taste und Tausch von WASD und Pfeiltasten
- Das letzte Bild aus dem Lichtstudio lässt sich in der Tastatur speichern und leuchtet dann auch ohne App
- Auf Wunsch zeigt das Display der Tastatur die Lautstärke des Rechners
- An einer echten RK-M75 leuchten die Tasten und das Display zeigt die Lautstärke. Alles andere ist an einer nachgebauten geprüft

## 1.10.0

- Firmware-Sammlung unter „Einstellungen“, „Updates“: 162 Dateien von Razer, Logitech, SteelSeries, CORSAIR und Wacom. Die App lädt sie auf Wunsch direkt beim Hersteller, prüft die SHA-256-Summe und hebt sie auf dem Rechner auf
- „Meine Geräte“ zeigt nur Dateien, die zu deinen Geräten passen, und ob sie neuer, gleich oder älter sind als die Firmware im Gerät
- Neu installieren: über fwupd die gleiche Fassung oder eine ältere, bei Razer mit „Razer-Firmware schreiben“ (hieß „Razer retten“)
- Razer: Die App versteht jetzt 31 Updater, auch die für ein einzelnes Gerät, zum Beispiel für BlackWidow, Huntsman und Naga. Maus und Empfänger werden mit ihrer eigenen Version verglichen. Dateien, die sie nicht sicher versteht, schreibt sie nicht, sondern nennt den Grund
- Lichtvorlagen für jedes Gerät mit eigenen Effekten: fertige Lichter in sechs Gruppen, bei Razer mit eigenen Farben für Rad, Logo und Streifen. Eigene Lichter speichern und auf andere Geräte der Marke übertragen
- Razer-Farben: Jede Zone zeigt ihre Farbe als Punkt, „Farben tauschen“ dreht zwei Farben um
- Lichtstudio: „Anordnen“ zeigt einen Schreibtisch mit Raster. Geräte rasten beim Schieben ein und lassen sich drehen, auch mit Pfeiltasten und R. Tischgröße und Raster sind einstellbar
- Geprüft an nachgebauten Geräten. An echter Hardware ist bisher nur die Basilisk V3 Pro mit der App beschrieben worden

## 1.9.0

- Eingebaute Notebook-Geräte erscheinen als eigene Geräte: Tastatur, Trackpoint und Touchpad
- Tastaturlicht: Stufen, je nach Notebook auch Farbe, Umgebungslicht und Leuchtdauer. Auf Wunsch geht es in Pausen aus und beim nächsten Tastendruck wieder an
- Die App nennt die Sondertasten, die der Treiber kennt, und stellt FnLock und Tastenwiederholung ein
- Trackpoint: Empfindlichkeit, Tempo, Scrollen mit der mittleren Taste und Antippen. Die Empfindlichkeit bleibt über einen Neustart erhalten
- Touchpad: Tempo, Scrollen, Antippen, Ziehen, Rechtsklick und die Sperre beim Tippen
- Wacom und andere Stift-Tablets: Druck von Spitze und Radierer, Tasten am Stift, Bildschirm, Seitenverhältnis und Drehung
- Das geht unter GNOME, Cinnamon und KDE Plasma. Licht und Empfindlichkeit gehen überall
- Die Geräteliste rollt zum gewählten Gerät
- Geprüft ist das mit nachgebauten Geräten. An einem ThinkPad P14s ist nachgesehen, was Linux dort anbietet, ein echtes Wacom-Tablet war nicht dabei

## 1.8.0

- Lichtstudio: 180 Vorlagen statt 51, neu mit den Gruppen „Maus und Unterlicht“, „Reagiert auf dich“, „Musik“, „Neon“, „Edelsteine und Metall“ und „Vereins- und Landesfarben“. Die Vorschau zeigt jetzt Tastatur und Maus, dazu gibt es eine Suche
- 15 Farbwelten färben die ganze Galerie oder eine eigene Szene mit einem Klick um. „Überrasch mich“ würfelt Vorlage und Farben
- 15 neue Effekte: Musikpegel, Musikpuls, Tippwelle, Nordlicht, Umlauf, Perlenkette, Kaleidoskop, Lavalampe, Nebel, Farbwechsel, Brandung, Kerzenlicht, Tanzfläche, Leiterbahnen und Störung
- Licht zur Musik: Die App hört dafür mit, was der Rechner abspielt, nicht das Mikrofon, und nur, solange eine solche Szene läuft oder zu sehen ist
- „Tastendruck“ und „Tippwelle“ reagieren auch auf Mausklicks. Dann leuchten Mäuse und Matten auf
- Razer: Unterlicht, Logo und Mausrad bekommen je einen eigenen Effekt, eigene Farbe und eigene Helligkeit. Atmen und Sterne gehen je nach Modell auch mit zwei oder zufälligen Farben
- Razer im Lichtstudio: Die LEDs von 17 Mausmodellen liegen in der Vorschau dort, wo Rad, Logo und Streifen sind. Mäuse mit langer Wartezeit wie die Basilisk V3 Pro bekommen bis zu 20 statt 10 Bilder je Sekunde
- Das neue Licht ist an nachgebauten Geräten geprüft, noch nicht an einer echten Razer-Maus

## 1.7.0

- Razer retten: Hängt eine Razer-Maus oder ihr Funk-Empfänger nach einem Update im Bootloader, erkennt die App das und schreibt die Firmware neu, ohne Windows. Die Datei kommt aus dem Updater, den du bei Razer lädst. Zu finden unter „Einstellungen“ bei „Updates“
- Basilisk V3 Pro über Bluetooth einstellen: DPI-Stufen, Schlafzeit, Helligkeit und Farbe, dazu Akku und Laden. Am Kabel, am Empfänger und über Bluetooth bleibt sie ein einziges Gerät
- Basilisk V3 Pro: Die Firmware steht vollständig da (zum Beispiel 3.00.01), am Funk für Maus und Empfänger getrennt
- Behoben: Die Basilisk V3 Pro galt als getrennt und ließ sich nicht einstellen, weil sie eine einzelne Abfrage zur Helligkeit ablehnt. Das betraf wahrscheinlich auch verwandte Modelle
- Geprüft an einer echten Basilisk V3 Pro: Firmware schreiben am Kabel, Auslesen am Kabel und über Bluetooth. Das Einstellen über Bluetooth und alles am Empfänger ist bisher nur mit nachgebauten Geräten getestet

## 1.6.0

- Neues Design „Tafkardarso“ als Vorgabe: dunkel, kantig und mit Neonlicht. Das N8 Design bleibt mit allen sieben Farbwelten unter „Einstellungen“ wählbar. Wer bisher „N8 Night“ hatte, sieht nach dem Update einmal das neue Design
- Neues App-Icon, neuer Banner und ein eigenes Icon-Set mit 35 Symbolen. Die Seite „Über“ zeigt, von wem die App ist
- Schlankeres Menü: vier Bereiche statt sechs, keine Statuszeile mehr, links klappt nur das gewählte Gerät auf. Zusammengehörende Seiten wechselst du neben der Überschrift
- Lichtstudio und Beleuchtung: Die Vorschau schrumpft beim Scrollen und bleibt klein oben stehen, statt den halben Platz zu belegen
- Marken und Modelle stehen so da, wie die Hersteller sie schreiben, zum Beispiel CORSAIR, ROCCAT, LIGHTSPEED, AimPoint und VT0 Air Max
- Firmware genauer: Logitech-Geräte zeigen auch Bootloader, Funkteil und Build, alle USB-Geräte den Stand aus ihrer Beschreibung. Die App sagt dazu, ob ein Logitech-Gerät Updates annimmt und ob fwupd das Modell kennt
- Handbuch mit neuen Bildern


## 1.5.0

- Neue Vorlage „Sternenschild“ im Lichtstudio: roter, weißer und blauer Rundschild mit Stern, ein wandernder Lichtschein und Tasten, die beim Tippen aufblitzen. Farben, Größe und Tempo lassen sich ändern, darüber lässt sich malen
- Zwei neue Effekte für eigene Szenen: „Sternenschild“ und „Tastendruck“. Die Farbe des Blitzes ist frei wählbar, mit mehreren Farben wechselt sie von Taste zu Taste
- Für „Tastendruck“ liest die App mit, welche Taste gedrückt wurde, aber nur, solange eine Szene mit diesem Effekt läuft oder zu sehen ist. Nichts davon wird gespeichert oder verschickt
- Geprüft mit nachgebauten Tastaturen, noch nicht an einer echten

## 1.4.0

- Alle Geräte sind neu gezeichnet, als 3D-Modelle nach den Originalen: MMX 100, G915, VT0 Pro 4K, MX Master 3S, G502 X und Razer Nari, dazu alle übrigen Mäuse, Tastaturen und Headsets nach ihrer Bauform
- Fenster mit runden Ecken, weichem Schatten und eigenen Knöpfen. Unter GNOME ist das von Anfang an eingeschaltet, sonst unter „Einstellungen“ bei „Runde Fenster“
- Neue Seite „Spiele“: Spiele steuern das Licht aller Geräte. DesktopManager versteht Razer Chroma, SteelSeries GameSense, Logitech LED, Corsair iCUE (alt und neu), Alienware LightFX und OpenRGB
- Windows-Spiele aus Steam, Heroic, Lutris und Bottles lassen sich mit einem Schalter einrichten und spurlos zurücksetzen. Spiele mit erkanntem Anti-Cheat bekommen keine DLL
- Counter-Strike 2 und Dota 2 zeigen Leben, Munition, Mana, Bombe und Team auf der Tastatur
- Die Schnittstellen sind mit eigenen Testprogrammen unter Wine geprüft, noch nicht mit fertigen Spielen. Die runden Fenster sind noch nicht auf einem echten GNOME geprüft

## 1.3.0

- Profile im Speicher von Logitech-Geräten lassen sich löschen. Der Platz ist danach leer, und das Gerät überspringt ihn. Das gelöschte Profil bleibt als Sicherung auf dem Rechner
- War das gelöschte Profil aktiv, wechselt das Gerät vorher zum nächsten. Das letzte eingeschaltete Profil bleibt immer stehen
- Rückfragen auf der Seite „Profile“ verfallen, wenn man einen anderen Platz anklickt
- Logitech G915: Die Medientasten und die Taste für die Helligkeit leuchten jetzt mit, bei „Je Taste“ und im Lichtstudio. Bisher ließ die App sie dunkel. Sie lassen sich auch einzeln färben. Die Tastatur meldet diese fünf Lichter selbst, das Färben ist wie das Löschen von Profilen nur an nachgebauten Geräten geprüft
- Für Lightspeed, Bluetooth und Spielmodus meldet die G915 kein einzeln färbbares Licht, sie bleiben unverändert

## 1.2.0

- Neue Seite „Profile“ für Logitech-Geräte mit eigenem Speicher, zum Beispiel G915 und Gaming-Mäuse: Profile umbenennen, aktivieren, ein- und ausschalten, auf einen anderen Platz kopieren und auf Werk zurücksetzen
- Tasten (auch mit G-Shift), Licht, Abtastrate und bei Mäusen DPI lassen sich direkt im Profil ändern
- Vor der ersten Änderung sichert die App alle Profile auf dem Rechner. Eigene Sicherungen lassen sich benennen und zurückladen
- Der Effekt „Welle“ der G915 läuft jetzt mit dem eingestellten Tempo und in der eingestellten Richtung
- An einer echten G915 ist bisher nur das Lesen der Profile geprüft. Das Schreiben und die korrigierte Welle liefen nur an nachgebauten Geräten

## 1.1.1

- Logitech G915 und andere Tastaturen mit Licht je Taste: „Licht aus“ macht die Tasten jetzt dunkel. Bisher blieb bei laufender Animation das letzte Bild stehen. Dasselbe gilt für das Ausschalten des Lichtstudios und die Pause ohne Eingabe. Geprüft mit einer nachgebauten Tastatur
- Vorlagen für Rapoo-Mäuse merken sich, ob ihre Abtastrate für Funk oder Kabel gilt. Eine am Kabel gespeicherte Vorlage senkt die Rate per Funk nicht mehr. Ältere Vorlagen einmal neu speichern
- Zwei gleiche Logitech-Geräte an zwei Empfängern erscheinen getrennt, jedes mit eigenen Einstellungen
- Die Helligkeit von Logitech-Tastaturen kommt nach dem Ruhezustand des Rechners zurück
- Pinsel: Auch schnelle Striche färben jede Taste auf dem Weg

## 1.1.0

- Equalizer für Headsets auf einer eigenen Seite: zehn Bänder, live beim Ziehen, acht Klangbilder und eigene Kurven zum Speichern
- Hat ein Headset von Logitech oder ein Headset über HeadsetControl einen eigenen Equalizer, rechnet das Headset. Bei allen anderen, auch dem MMX 100 wireless und der Razer Nari, rechnet der Rechner über PipeWire (WirePlumber ab 0.5). Standardausgabe und Lautstärke bleiben unverändert
- Der Equalizer ist ab Werk aus. An einem echten Headset ist er noch nicht geprüft

## 1.0.3

- beyerdynamic MMX 100 wireless: Die App zeigt das Ladekabel jetzt immer an, im Tray und im Fenster: „am Kabel, lädt“, „voll, am Ladekabel“ oder „ohne Kabel“. Hat die App den Wechsel gesehen, steht die Uhrzeit dabei, zum Beispiel „ohne Kabel seit 13:03“

## 1.0.2

- Voller Akku am Ladekabel: Die App zeigt jetzt „voll, am Ladekabel“ statt weiter „lädt“, im Tray und im Fenster. Am MMX 100 wireless ist so auch bei 100 % zu sehen, ob das Kabel steckt

## 1.0.1

- beyerdynamic MMX 100 wireless: Akkustand und Laden erscheinen viel schneller. Die App hört alle 30 Sekunden statt alle 5 Minuten zu, bei offenem Fenster alle 5 Sekunden statt jede Minute
- Ist das Headset aus, verschwindet der alte Akkustand nach gut einer Minute, bei offenem Fenster nach etwa 20 Sekunden
- Ist ein anderes Audiogerät über Bluetooth verbunden, bleibt es beim seltenen Zuhören, damit der Ton nicht gestört wird

## 1.0.0

- beyerdynamic MMX 100 wireless: Akkustand und Ladeanzeige am Funk-Adapter. Das Headset sendet beides über Bluetooth aus, koppeln musst du nichts. An einem echten Headset gefunden und geprüft
- Seitenrad der VT0 Pro 4K: Erkennen und Umbelegen beider Richtungen sind jetzt an einer echten Maus bestätigt
- Alles aus den Versionen 0.2 bis 0.9: Mäuse, Tastaturen und Headsets von 13 Marken einstellen, Akkustände im Tray, Lichtstudio, Displays, Firmware-Stand und automatische Updates der App

## 0.9.1

- Entfernen löscht jetzt auch den Zwischenspeicher der Oberfläche und nennt, wo der Akkuverlauf liegt
- Handbuch und README: Stand der Prüfung an echter G915 und am MMX 100 wireless nachgetragen
- Aufgeräumt: ungenutzter Code entfernt

## 0.9.0

- Lichtstudio: Galerie mit 50 Vorlagen und bewegter Vorschau, ein Klick legt sie als eigene Szene an, darunter Feuerwerk, Gewitter, Warpsprung, Lava und Comic-Held
- 17 neue Effekte, zum Beispiel Feuerwerk, Meteore, Schnee, Blitze, Plasma, Spirale, Radar, Schlange, Herzschlag und Laufschrift mit eigenem Text
- Eigenes Bild, Logo oder GIF als Vorlage für die Tasten, auf Wunsch auch auf dem Display

Vorlagen und Effekte sind bisher nur mit nachgebauten Geräten geprüft.

## 0.8.1

- Handbuch: alle Bilder in der neuen Optik, dazu die Prüfung des Seitenrads, die DPI-Leiter, die Vorlagen-Karten und die Seite „Info“
- `desktopmanager status` ist nach etwa drei statt acht Sekunden fertig, wenn ein Gerät keinen Akkustand meldet

## 0.8.0

- VT0 Pro 4K neu gezeichnet: schräge Form, Daumenablage, Seitenrad und DPI-Taste, alle Tasten im Bild anklickbar
- Seitenrad der VT0 Pro 4K: Eine kurze Prüfung auf der Seite „Tasten“ findet heraus, wo die Maus es speichert, danach lassen sich beide Richtungen belegen. Bisher nur mit nachgebauter Maus geprüft
- G915, alle anderen Tastaturen, Mäuse und Headsets neu gezeichnet
- Alle Seiten überarbeitet: DPI-Leiter, Vorlagen als Karten, neue Navigation, Punkt am Reiter bei neuen Updates
- Die App braucht im Tray weniger als halb so viel Speicher und fast keine Rechenzeit mehr, schlafende Mäuse fragt sie viel seltener
- Startet eine neue Version zweimal nicht richtig, kommt die vorige von selbst zurück. „Nur melden“ lädt nichts mehr von selbst
- Nach dem Ruhezustand stellt die App Licht, G-Tasten und Regler wieder her
- Vorlagen fragen vor dem Überschreiben und Löschen nach, der Ausgangszustand ist geschützt
- Alles ist auch mit der Tastatur bedienbar
- Behoben: Der DPI-Regler bei Logitech- und Razer-Mäusen konnte die App beenden
- Behoben: Rapoo-Mäuse blieben nach Lesefehlern auf „Nur Anzeige“, DPI-Taste und Einschlafen beim Speichern wurden nicht immer bemerkt
- Behoben: Bei Logitech stoppte ein einzelner Lesefehler das ganze Gerät, nach dem Aufwachen gingen Abtastrate und DPI verloren, der Akkustand sprang beim Laden auf 0 %
- Behoben: Bei 76 Razer-Modellen kamen Firmware, Abtastrate oder DPI nicht an, bei 22 Matten und Docks blieb das Licht unverändert
- Behoben: Beim Anmelden wartet die App auf die Leiste, statt das Fenster zu öffnen. Die Tray-Icons sind auch auf hellen Leisten lesbar, und das Tray-Menü bleibt offen, während sich Akkustände ändern
- Behoben: Eine abgebrochene Installation oder Dateien von root löschen die App nicht mehr
- Handbuch mit nummerierten Bildern, Anleitung zum Loslegen und mehr Hilfe bei Problemen

## 0.7.0

- Neues Lichtstudio: zwölf Effekte in Ebenen übereinander, über alle Geräte mit RGB hinweg und mit Live-Vorschau
- Einzelne Tasten und LEDs bemalen, Effekte auf einen Bereich begrenzen, Geräte wie auf dem Tisch anordnen, Szenen speichern
- Displays: Uhr, Akkustände, Auslastung, Text, Bilder und eigene Zeichnungen auf SteelSeries Apex 5, 7 und Pro sowie Logitech G13, G15 und G510
- SteelSeries-Apex-Tastaturen: Farbe je Taste und Helligkeit
- Razer Nari Essential, Nari und Nari Ultimate: Akku am Funk-Adapter, eigene Stimme mithören und Ruhezustand bei Stille. Bei Nari und Nari Ultimate dazu Licht, bei der Ultimate auch die Vibration
- Redragon: M612 Predator, M724, M808 Storm, M901 Perdition und M908 Impact, dazu mit Akku M690 PRO, M910-KS und M719 RGB-PRO
- Sharkoon: Light² 200, Drakonia, Skiller Pro+ und Skiller Mech SGK3
- HXSJ: X600 mit DPI-Stufen, Tasten und Licht
- Handbuch mit Kapiteln zu Lichtstudio, Displays und den neuen Geräten

Lichtstudio, Displays und die neuen Geräte sind bisher nur mit nachgebauten Geräten geprüft.

## 0.6.0

- Behoben: Die G915 fehlte am USB-Kabel, und am Empfänger fehlten ihre Einstellungen. Das betraf auch andere Logitech-Geräte.
- Behoben: Der Funk-Adapter des MMX 100 wireless von beyerdynamic erscheint als Funk statt USB
- Alle Schieberegler, Farbfelder und das Bemalen der Tasten wirken schon beim Ziehen
- Roccat und Turtle Beach: Tastaturen der Reihen Vulcan und Magma, Mäuse der Reihen Kone, Burst und Kain
- Corsair: Akku der kabellosen Mäuse und Tastaturen, Headsets einstellen
- Headsets von SteelSeries, Corsair und Roccat: Akku, Mithörton, Klangbild und Licht über HeadsetControl
- Mäuse mit SinoWealth-Chip und die älteren Roccat Kone über ratbagd
- Licht vieler weiterer Geräte über OpenRGB

## 0.5.0

- ASUS: Mäuse der Reihen ROG, TUF, Strix und ProArt mit Akku, DPI-Stufen, Abtastrate, Tasten, Sensor und Licht, auch am Omni-Empfänger
- Headsets: Lautstärke, Mikrofon, Stummschalten und Bluetooth-Klang für alle MMX von beyerdynamic und für Headsets der anderen Marken
- Headsets am Klinkenanschluss, zum Beispiel MMX 300 PRO, wählst du unter „Einstellungen“ aus

## 0.4.0

- Saiggi TM-025: DPI-Stufen, Abtastrate, alle neun Tasten, Sensor, Seitendisplay, Schlafzeit und Akku
- SteelSeries: 76 Einträge der Serien Aerox, Prime, Rival, Sensei, Kana und Kinzu mit DPI, Farben, Tasten und Akku, je nach Modell
- beyerdynamic: Headsets über Bluetooth mit Akkustand, Funk-Adapter und USB-Kabel werden erkannt
- Geräte von Corsair, Asus, Redragon, HXSJ, Sharkoon, Roccat und Turtle Beach erscheinen in der Übersicht, einstellen lassen sie sich noch nicht
- Behoben: Beim Wechsel zwischen zwei Geräten mit derselben Seite blieben die Werte des vorigen stehen
- Nach dem Update unter „Einstellungen“ den Gerätezugriff einmal erneuern, damit die neuen Marken freigegeben sind

## 0.3.0

- Zeichnungen passend zum Modell: neun Mausformen und acht Tastaturgrößen, die G915 mit Logo, M-Tasten, Medientasten und Lautstärkerolle
- Was du am Gerät umstellst, steht sofort in der App
- Neues Logo in der N8-Familie, dazu App-Icon in allen Größen, einfarbiges Icon für die Leiste und Favicon
- [Handbuch](https://github.com/dhartmann1979/DesktopManager/blob/main/docs/HANDBUCH.md) mit erklärten Bildschirmfotos

## 0.2.0

- Aus RapooDesktop wird DesktopManager, deine Einstellungen ziehen mit um
- Die App hält sich über GitHub selbst aktuell
- Neue Seite „Updates“ mit den Firmware-Versionen aller Geräte und Empfänger, Einspielen über fwupd, wo der Hersteller es anbietet

## 0.1.0

- Rapoo-Gaming-Mäuse, Logitech G915 und alle Logitech-Geräte mit HID++, 278 Razer-Modelle
- Akkustände im Tray
