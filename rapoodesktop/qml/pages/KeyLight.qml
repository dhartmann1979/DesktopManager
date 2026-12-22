import QtQuick
import QtQuick.Layouts
import "../components"

PageArea {
    id: page
    title: "Beleuchtung"
    hint: "Wähle einen Effekt oder male jede Taste einzeln an."
    readonly property var light: page.dev.settings.lighting
    readonly property var effects: page.dev.caps.effects
    readonly property bool mine: light.source === "app"
    readonly property var names: ({
        keys: ["Je Taste", "key"], static: ["Eine Farbe", "drop"], breathe: ["Atmen", "moon"], cycle: ["Farbkreis", "refresh"],
        wave: ["Welle", "radio"], ripple: ["Echo", "target"], off: ["Aus", "close"]
    })
    property string brush: "#ff453a"

    function change(values) {
        app.send("lighting", Object.assign({}, light, { source: "app" }, values))
    }

    Glass {
        Layout.fillWidth: true
        implicitHeight: art.implicitHeight + 40
        KeyboardArt {
            id: art
            x: 20
            y: 20
            width: parent.width - 40
            height: implicitHeight
            tkl: page.dev.caps.tkl
            light: page.light
            mode: page.mine && page.light.effect === "keys" ? "paint" : "view"
            brushColor: page.brush
            onPainted: zones => {
                const keys = Object.assign({}, page.light.keys)
                zones.forEach(zone => keys[zone] = page.brush)
                page.change({ keys: keys })
            }
        }
    }

    Card {
        icon: "light"
        title: "Effekt"
        hint: page.mine ? (page.light.effect === "keys" ? "Pinselfarbe wählen und über die Tasten ziehen." : "RapooDesktop steuert das Licht.")
                        : "Zurzeit läuft das Profil aus dem Speicher der Tastatur. Mit einem Effekt übernimmt RapooDesktop."
        extra: Pill { visible: page.mine; text: "Tastatur-Profil nutzen"; onClicked: app.send("lighting", Object.assign({}, page.light, { source: "keyboard" })) }
        Flow {
            Layout.fillWidth: true
            spacing: 10
            Repeater {
                model: ["keys", "static", "breathe", "cycle", "wave", "ripple", "off"].filter(e => page.effects.indexOf(e) >= 0)
                Pill {
                    required property string modelData
                    height: 40
                    icon: page.names[modelData][1]
                    text: page.names[modelData][0]
                    selected: page.mine && page.light.effect === modelData
                    onClicked: page.change({ effect: modelData })
                }
            }
        }
    }

    GridLayout {
        Layout.fillWidth: true
        columns: page.width > 760 ? 2 : 1
        columnSpacing: 16
        rowSpacing: 16
        visible: page.mine && page.light.effect !== "off"

        Card {
            Layout.preferredWidth: 1
            Layout.alignment: Qt.AlignTop
            visible: ["keys", "static", "breathe", "ripple"].indexOf(page.light.effect) >= 0
            icon: "drop"
            title: page.light.effect === "keys" ? "Pinselfarbe" : "Farbe"
            ColorPick {
                Layout.fillWidth: true
                value: page.light.effect === "keys" ? page.brush : page.light.color
                onPicked: color => page.light.effect === "keys" ? page.brush = color : page.change({ color: color })
            }
            Flow {
                visible: page.light.effect === "keys"
                Layout.fillWidth: true
                spacing: 8
                Pill { text: "Alle Tasten füllen"; onClicked: page.change({ color: page.brush, keys: ({}) }) }
                Pill { text: "WASD"; onClicked: art.painted([23, 1, 19, 4]) }
                Pill { text: "F-Tasten"; onClicked: art.painted([55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66]) }
                Pill { text: "Pfeiltasten"; onClicked: art.painted([76, 77, 78, 79]) }
                Pill { visible: !page.dev.caps.tkl; text: "Ziffernblock"; onClicked: art.painted(Array.from({ length: 17 }, (_, i) => 80 + i)) }
                Pill { visible: !page.dev.caps.tkl; text: "G-Tasten"; onClicked: art.painted([180, 181, 182, 183, 184]) }
            }
        }
        Card {
            Layout.preferredWidth: 1
            Layout.alignment: Qt.AlignTop
            visible: ["breathe", "cycle", "wave", "ripple"].indexOf(page.light.effect) >= 0
            icon: "gauge"
            title: "Bewegung"
            Slide {
                label: "Tempo"
                from: 1; to: 100
                value: page.light.speed
                format: v => v + " %"
                onCommit: value => page.change({ speed: value })
            }
            Segments {
                visible: page.light.effect === "wave"
                options: [{ label: "Rechts", value: 1 }, { label: "Links", value: 6 }, { label: "Runter", value: 2 }, { label: "Hoch", value: 7 }]
                value: page.light.direction
                onPicked: value => page.change({ direction: value })
            }
        }
        Card {
            Layout.preferredWidth: 1
            Layout.alignment: Qt.AlignTop
            icon: "keyboard"
            title: "Logo und Pause"
            ColorPick {
                Layout.fillWidth: true
                value: page.light.logo
                onPicked: color => page.change({ logo: color })
            }
            Slide {
                label: "Licht aus bei Pause"
                hint: "Spart Akku. Der nächste Tastendruck schaltet es wieder ein."
                from: 0; to: 60
                value: page.light.idle_minutes
                format: v => v ? "nach " + v + " Min." : "nie"
                onCommit: value => page.change({ idle_minutes: value })
            }
        }
    }
    Card {
        visible: !!page.dev.caps.brightness
        icon: "light"
        title: "Helligkeit"
        Slide {
            from: page.dev.caps.brightness ? page.dev.caps.brightness[0] : 0
            to: page.dev.caps.brightness ? page.dev.caps.brightness[1] : 100
            label: "Gesamte Tastatur"
            value: page.dev.settings.brightness || 0
            format: v => Math.round(v / to * 100) + " %"
            onCommit: value => app.send("brightness", value)
        }
    }
}
