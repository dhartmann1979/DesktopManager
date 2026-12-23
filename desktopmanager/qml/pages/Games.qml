import QtQuick
import QtQuick.Layouts
import "../components"

// Spiele steuern das Licht: was gerade ankommt, welche Schnittstellen offen sind, welche Spiele eingerichtet sind
PageArea {
    id: page
    title: "Spiele"
    hint: "Spiele färben Tastatur, Maus und Headset passend zum Geschehen. Beendest du das Spiel, kehrt dein eigenes Licht zurück."
    readonly property var setup: JSON.parse(games.json)
    readonly property var devices: app.devices.filter(d => !!d.caps.leds)
    readonly property var places: JSON.parse(studio.json).places
    function set(values) { games.set(JSON.stringify(values)) }
    function skipped(id) { return setup.skip.indexOf(id) >= 0 }
    Component.onCompleted: games.scan()

    readonly property var ways: [
        { key: "chroma", name: "Razer Chroma", hint: "Die meisten Spiele mit eigener Beleuchtung sprechen diese Sprache." },
        { key: "local", name: "SteelSeries GameSense", hint: "Treffer, Leben und Munition als Farben." },
        { key: "bridge", name: "Logitech LED", hint: "Für Spiele, die Logitech-Tastaturen beleuchten." },
        { key: "bridge", name: "CORSAIR iCUE", hint: "Alte und neue Fassung." },
        { key: "bridge", name: "Alienware LightFX", hint: "Für ältere Spiele." },
        { key: "local", name: "Spielstand von Valve", hint: "Counter-Strike 2 und Dota 2, ganz ohne eigene Beleuchtung im Spiel." }
    ]

    Card {
        icon: "gamepad"
        title: page.setup.playing ? page.setup.playing.name + " steuert das Licht" : !page.setup.on ? "Ausgeschaltet" : "Bereit für dein Spiel"
        hint: page.setup.playing ? (page.setup.playing.api === "Vorführung" ? "So sieht es aus, wenn ein Spiel Leben, Munition und Team zeigt." : "Angesprochen über " + page.setup.playing.api)
            : !page.setup.on ? "Spiele erreichen deine Geräte gerade nicht." : "Sobald ein Spiel Farben schickt, erscheinen sie hier und auf deinen Geräten."
        extra: [
            Pill { icon: "light"; text: "Vorführung"; enabled: page.setup.on && page.devices.length > 0; onClicked: games.demo() }
        ]
        StudioStage {
            Layout.fillWidth: true
            Layout.preferredHeight: Math.max(220, Math.min(380, width * bounds.h / bounds.w))
            visible: page.devices.length > 0
            enabled: false
            devices: page.devices
            places: page.places
            marking: false
        }
        Txt { visible: page.devices.length === 0; Layout.fillWidth: true; text: "Hier fehlt noch ein Gerät mit Farblicht."; color: Theme.dim; wrapMode: Text.Wrap }
        Switch8 { label: "Spiele dürfen das Licht steuern"; hint: "Die Anschlüsse dafür sind nur auf diesem Rechner erreichbar."; on: page.setup.on; onToggled: value => page.set({ on: value }) }
    }

    Card {
        visible: page.setup.on && page.devices.length > 1
        icon: "light"
        title: "Welche Geräte machen mit?"
        hint: "Geräte mit ausgeschaltetem Licht bleiben auch im Spiel dunkel."
        Flow {
            Layout.fillWidth: true
            spacing: 8
            Repeater {
                model: page.devices
                Pill {
                    required property var modelData
                    readonly property bool out: page.skipped(modelData.id)
                    icon: out ? "" : "check"
                    text: modelData.name
                    selected: !out
                    onClicked: page.set({ skip: out ? page.setup.skip.filter(d => d !== modelData.id) : page.setup.skip.concat([modelData.id]) })
                }
            }
        }
    }

    Card {
        icon: "display"
        title: "Deine Spiele"
        hint: "Windows-Spiele unter Proton brauchen einmal unsere Brücke in ihrer Umgebung. Ein Schalter legt sie an und nimmt sie wieder ganz heraus."
        extra: [
            Pill { icon: "refresh"; text: page.setup.busy ? "Sucht …" : "Neu suchen"; enabled: !page.setup.busy; onClicked: games.scan() }
        ]
        Repeater {
            model: page.setup.library
            ColumnLayout {
                id: entry
                required property var modelData
                required property int index
                Layout.fillWidth: true
                spacing: 12
                Rectangle { visible: entry.index > 0; Layout.fillWidth: true; implicitHeight: 1; color: Theme.line }
                Switch8 {
                    enabled: page.setup.on && !page.setup.busy
                    label: entry.modelData.name
                    hint: entry.modelData.from
                        + (entry.modelData.state ? " · schickt Leben, Munition und Spielzüge"
                         : entry.modelData.clues.length ? " · gefunden: " + entry.modelData.clues.join(", ") : "")
                        + (entry.modelData.guarded ? " · mit Anti-Cheat, deshalb nur Chroma und GameSense über das Netz, keine Dateien im Spiel" : "")
                    on: entry.modelData.ready
                    onToggled: value => games.prepare(entry.modelData.id, value)
                }
            }
        }
        Txt {
            visible: page.setup.library.length === 0
            Layout.fillWidth: true
            text: page.setup.busy ? "Suche in Steam, Heroic, Lutris und Bottles …" : "Kein Spiel gefunden. Gesucht wird in Steam, Heroic, Lutris und Bottles. Starte ein neues Spiel einmal, damit seine Umgebung entsteht."
            color: Theme.dim
            wrapMode: Text.Wrap
        }
    }

    Card {
        icon: "radio"
        title: "Schnittstellen"
        hint: "DesktopManager versteht die Sprachen der Hersteller und übersetzt sie für alle deine Geräte, egal von welcher Marke."
        GridLayout {
            Layout.fillWidth: true
            columns: page.width > 900 ? 3 : page.width > 620 ? 2 : 1
            columnSpacing: 12
            rowSpacing: 12
            Repeater {
                model: page.ways
                Rectangle {
                    id: way
                    required property var modelData
                    readonly property string problem: page.setup.problems[modelData.key] || ""
                    readonly property bool live: page.setup.on && problem === ""
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.preferredWidth: 1
                    implicitHeight: words.implicitHeight + 28
                    radius: Theme.round(14)
                    color: Theme.panel
                    border.color: Theme.line
                    Rectangle { x: 14; y: 19; width: 9; height: 9; radius: 5; color: way.problem ? Theme.red : way.live ? Theme.green : Theme.faint }
                    Column {
                        id: words
                        x: 34; y: 13
                        width: parent.width - 48
                        spacing: 2
                        Txt { width: parent.width; text: way.modelData.name; font.weight: 600; wrapMode: Text.Wrap }
                        Txt { width: parent.width; text: way.problem || way.modelData.hint; color: Theme.dim; font.pixelSize: 12; wrapMode: Text.Wrap }
                    }
                }
            }
        }
        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.line }
        Switch8 {
            enabled: page.setup.on
            label: "Für OpenRGB-Programme"
            hint: page.setup.problems.openrgb ? page.setup.problems.openrgb + " Beende OpenRGB und schalte es hier noch einmal ein."
                : "Programme und Mods, die OpenRGB steuern, färben dann deine Geräte. Lass es aus, wenn du OpenRGB selbst benutzt."
            on: page.setup.openrgb
            onToggled: value => page.set({ openrgb: value })
        }
    }
}
