import QtQuick
import QtQuick.Layouts
import "../components"

PageArea {
    id: page
    title: "Spielmodus"
    hint: "Klicke auf Tasten, die im Spielmodus nichts tun sollen. Den Spielmodus schaltest du an der Tastatur ein, mit der Taste mit dem Gamepad."
    readonly property var blocked: page.dev.settings.disabled_keys

    Glass {
        Layout.fillWidth: true
        implicitHeight: art.implicitHeight + 56
        LightStage { anchors.fill: parent; floor: height - 40; reach: width * 0.55 }
        KeyboardArt {
            id: art
            x: 24
            y: 28
            width: parent.width - 48
            height: implicitHeight
            board: page.dev.art
            light: ({ source: "keyboard" })
            mode: "pick"
            marked: page.blocked
            onPicked: usage => app.send("disabled_keys", page.blocked.indexOf(usage) >= 0 ? page.blocked.filter(u => u !== usage) : page.blocked.concat([usage]))
        }
    }
    Card {
        icon: "lock"
        title: page.blocked.length === 0 ? "Keine Taste gesperrt" : page.blocked.length === 1 ? "Eine Taste gesperrt" : page.blocked.length + " Tasten gesperrt"
        hint: "Die Tastatur verrät nicht, was dort bisher gesperrt war. Angezeigt wird, was du hier eingestellt hast."
        extra: Pill { text: "Alle freigeben"; enabled: page.blocked.length > 0; onClicked: app.send("disabled_keys", []) }
        Flow {
            visible: page.blocked.length > 0
            Layout.fillWidth: true
            spacing: 8
            Repeater {
                model: page.blocked
                Pill {
                    required property int modelData
                    danger: true
                    icon: "close"
                    text: Theme.statics.keys[modelData] || ({ 57: "Feststelltaste", 227: "Super links", 231: "Super rechts" })[modelData] || "Taste " + modelData
                    Accessible.name: text + " freigeben"
                    onClicked: app.send("disabled_keys", page.blocked.filter(u => u !== modelData))
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            Txt { text: "Schnell sperren"; color: Theme.dim; rightPadding: 6 }
            Pill { icon: "lock"; text: "Super-Tasten"; Accessible.name: "Super-Tasten sperren"; onClicked: app.send("disabled_keys", Array.from(new Set(page.blocked.concat([227, 231])))) }
            Pill { icon: "lock"; text: "Feststelltaste"; Accessible.name: "Feststelltaste sperren"; onClicked: app.send("disabled_keys", Array.from(new Set(page.blocked.concat([57])))) }
            Item { Layout.fillWidth: true }
        }
    }
}
