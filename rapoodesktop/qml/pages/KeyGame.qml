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
        implicitHeight: art.implicitHeight + 40
        KeyboardArt {
            id: art
            x: 20
            y: 20
            width: parent.width - 40
            height: implicitHeight
            tkl: page.dev.caps.tkl
            light: ({ source: "keyboard" })
            mode: "pick"
            marked: page.blocked
            onPicked: usage => app.send("disabled_keys", page.blocked.indexOf(usage) >= 0 ? page.blocked.filter(u => u !== usage) : page.blocked.concat([usage]))
        }
    }
    Card {
        icon: "lock"
        title: page.blocked.length === 1 ? "Eine Taste gesperrt" : page.blocked.length + " Tasten gesperrt"
        hint: "Die Tastatur verrät nicht, was dort bisher gesperrt war. Angezeigt wird, was du hier eingestellt hast."
        Flow {
            Layout.fillWidth: true
            spacing: 8
            Pill { text: "Super-Tasten sperren"; onClicked: app.send("disabled_keys", Array.from(new Set(page.blocked.concat([227, 231])))) }
            Pill { text: "Feststelltaste sperren"; onClicked: app.send("disabled_keys", Array.from(new Set(page.blocked.concat([57])))) }
            Pill { text: "Alle freigeben"; enabled: page.blocked.length > 0; onClicked: app.send("disabled_keys", []) }
        }
    }
}
