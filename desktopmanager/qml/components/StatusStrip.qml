import QtQuick

// Zusammenfassung aller Geräte. Einzelheiten stehen in der Navigation, deshalb reicht der Platz immer.
Rectangle {
    id: root
    readonly property int online: app.devices.filter(d => d.online).length
    readonly property int charging: app.devices.filter(d => d.battery && d.battery.charging && !d.battery.full).length
    readonly property int locked: app.devices.filter(d => !d.access).length
    readonly property var weakest: app.devices.filter(d => d.battery && !d.battery.charging)
        .reduce((low, d) => !low || d.battery.percent < low.battery.percent ? d : low, null)
    implicitHeight: 32
    color: Theme.strip
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.line }

    Row {
        id: row
        anchors { left: parent.left; leftMargin: 22; verticalCenter: parent.verticalCenter }
        spacing: 22
        Row {
            spacing: 8
            Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 8; height: 8; radius: 4; color: root.online ? Theme.green : Theme.faint }
            Txt {
                font.pixelSize: 12
                color: Theme.dim
                text: app.devices.length ? root.online + " von " + app.devices.length + (app.devices.length === 1 ? " Gerät" : " Geräten") + " verbunden" : "Suche Geräte …"
            }
        }
        Row {
            visible: root.locked > 0
            spacing: 6
            Icon { anchors.verticalCenter: parent.verticalCenter; name: "lock"; size: 13; color: Theme.red }
            Txt { font.pixelSize: 12; font.weight: 600; color: Theme.red; text: root.locked + " ohne Zugriff" }
        }
        Row {
            visible: root.charging > 0
            spacing: 5
            Icon { anchors.verticalCenter: parent.verticalCenter; name: "bolt"; size: 13; color: Theme.accentText }
            Txt { font.pixelSize: 12; color: Theme.dim; text: root.charging === 1 ? "1 lädt" : root.charging + " laden" }
        }
        Row {
            visible: !!root.weakest && app.devices.length > 1
            spacing: 6
            Txt { font.pixelSize: 12; color: Theme.faint; text: "Niedrigster Akku" }
            Txt { width: Math.min(implicitWidth, 240); elide: Text.ElideRight; font.pixelSize: 12; color: Theme.dim; text: root.weakest ? root.weakest.name : "" }
            Txt {
                font.pixelSize: 12
                font.weight: 600
                color: root.weakest ? Theme.battery(root.weakest.battery.percent, false) : Theme.dim
                text: root.weakest ? root.weakest.battery.percent + " %" : ""
            }
        }
    }
    Txt {
        anchors { right: parent.right; rightMargin: 22; verticalCenter: parent.verticalCenter }
        text: (Theme.statics.demo ? "Demo · " : "") + "Version " + Theme.statics.version
        font.pixelSize: 12
        color: Theme.faint
    }
}
