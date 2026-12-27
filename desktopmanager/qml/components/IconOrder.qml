import QtQuick
import QtQuick.Layouts

// Geräte mit Symbol in der Leiste: ziehen ordnet sofort um, der Schalter blendet eins aus
Item {
    id: root
    property var entries: []
    // Die Zeilen bleiben beim Umordnen dieselben und wandern nur, deshalb hängen sie an der Kennung und nicht am Platz
    readonly property var names: entries.map(e => e.id).sort()
    readonly property int limit: Theme.settings.tray.per_device && Theme.settings.tray.limit || entries.length
    readonly property int step: 52
    property string held: ""
    property real at: 0   // oberer Rand der gezogenen Zeile
    Layout.fillWidth: true
    implicitHeight: Math.max(0, names.length * step - 6)
    implicitWidth: 260

    Repeater {
        model: root.names.length
        Rectangle {
            id: row
            required property int index
            readonly property string name: root.names[index] || ""
            readonly property int place: Math.max(0, root.entries.findIndex(e => e.id === name))
            readonly property var entry: root.entries.find(e => e.id === name) || ({ name: "", kind: "mouse", on: false })
            readonly property bool held: root.held === name && name !== ""
            readonly property bool over: entry.on && root.entries.slice(0, place).filter(e => e.on).length >= root.limit
            function shift(by) {
                const to = Math.max(0, Math.min(root.entries.length - 1, place + by))
                if (to !== place) backend.moveIcon(name, to)
            }
            width: root.width
            height: root.step - 6
            y: held ? root.at : place * root.step
            z: held ? 2 : 1
            scale: held ? 1.015 : 1
            radius: Theme.round(12)
            color: held ? Theme.popup : grip.containsMouse ? Theme.panelStrong : Theme.field
            border.width: activeFocus ? 2 : 1
            border.color: activeFocus ? Theme.accent2 : held ? Theme.accent : Theme.line
            Behavior on y { enabled: !row.held; NumberAnimation { duration: 170; easing.type: Easing.OutCubic } }
            Behavior on scale { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
            Behavior on color { ColorAnimation { duration: 120 } }
            activeFocusOnTab: true
            Accessible.role: Accessible.ListItem
            Accessible.name: entry.name + ", Platz " + (place + 1)
            Accessible.description: "Mit Pfeil hoch und Pfeil runter verschieben, mit der Leertaste ein- und ausblenden"
            Keys.onUpPressed: shift(-1)
            Keys.onDownPressed: shift(1)
            Keys.onSpacePressed: backend.showIcon(name, !entry.on)

            MouseArea {
                id: grip
                property real from: 0
                anchors.fill: parent
                hoverEnabled: true
                preventStealing: true
                cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                onPressed: mouse => { from = mouse.y; root.at = row.y; root.held = row.name }
                onPositionChanged: mouse => {
                    if (!pressed) return
                    root.at = Math.max(0, Math.min(root.height - row.height, mapToItem(root, 0, mouse.y).y - from))
                    row.shift(Math.round(root.at / root.step) - row.place)
                }
                onReleased: root.held = ""
                onCanceled: root.held = ""
            }
            RowLayout {
                anchors { fill: parent; leftMargin: 14; rightMargin: 72 }
                spacing: 12
                opacity: row.entry.on && !row.over ? 1 : 0.5
                Column {
                    spacing: 4
                    Repeater { model: 3; Rectangle { width: 14; height: 2; radius: 1; color: Theme.faint } }
                }
                Icon { name: row.entry.kind === "keypad" ? "keyboard" : ["mouse", "keyboard", "headset", "touchpad"].indexOf(row.entry.kind) >= 0 ? row.entry.kind : "chip"; size: 20 }
                Txt { Layout.fillWidth: true; text: row.entry.name; font.weight: 600; elide: Text.ElideRight }
                Txt { visible: row.over; text: "über der Anzahl"; color: Theme.dim; font.pixelSize: 12 }
            }
            Switch8 {
                anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
                width: 48
                activeFocusOnTab: false
                Accessible.name: row.entry.name + " anzeigen"
                on: row.entry.on
                onToggled: value => backend.showIcon(row.name, value)
            }
        }
    }
}
