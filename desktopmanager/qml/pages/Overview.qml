import QtQuick
import QtQuick.Layouts
import "../components"

// Ein Gerät groß auf der Bühne, die übrigen als Kacheln darunter
PageArea {
    id: page
    title: "Übersicht"
    hint: app.devices.length > 1 ? "Klicke auf ein Gerät, um es groß zu sehen." : ""

    readonly property bool locked: app.devices.some(d => !d.access)
    property string chosen: app.current ? app.current.id : ""
    Connections { target: app; function onCurrentChanged() { if (app.current) page.chosen = app.current.id } }
    readonly property var hero: app.devices.find(d => d.id === chosen) || app.devices.find(d => d.configurable) || app.devices[0] || null
    readonly property var others: app.devices.filter(d => !hero || d.id !== hero.id)
    readonly property int columns: Math.min(width > 1250 ? 4 : width > 900 ? 3 : 2, Math.max(1, others.length))

    Glass {
        visible: page.locked
        Layout.fillWidth: true
        implicitHeight: lockedRow.implicitHeight + 32
        border.color: Theme.tint(Theme.orange, 0.7)
        RowLayout {
            id: lockedRow
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 18 }
            spacing: 16
            Icon { name: "lock"; size: 28; color: Theme.orange }
            Column {
                Layout.fillWidth: true
                spacing: 3
                Txt { text: Theme.statics.windows ? "Ein anderes Programm hält ein Gerät fest" : "Linux erlaubt den Zugriff noch nicht"; font.weight: 600; font.pixelSize: 16 }
                Txt { width: parent.width; wrapMode: Text.Wrap; color: Theme.dim; text: Theme.statics.windows ? "Beende die Software des Herstellers, zum Beispiel G HUB oder Synapse. DesktopManager versucht es dann von selbst noch einmal." : "Einmalig wird eine udev-Regel eingerichtet, damit du deine Geräte ohne Administratorrechte einstellen kannst. Das System fragt dabei nach deinem Kennwort." }
            }
            Pill { visible: !Theme.statics.windows; text: "Zugriff einrichten"; primary: true; onClicked: backend.installRule(false) }
        }
    }

    // Noch nichts angeschlossen: leere Bühne
    Glass {
        visible: !page.hero
        Layout.fillWidth: true
        implicitHeight: 340
        LightStage { anchors.fill: parent; floor: 152; reach: 180 }
        Column {
            anchors.centerIn: parent
            width: Math.min(parent.width - 60, 420)
            spacing: 14
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 26
                Repeater { model: ["keyboard", "mouse", "headset"]; Icon { required property string modelData; name: modelData; size: 54; stroke: 1.3; color: Theme.dim } }
            }
            Txt { anchors.horizontalCenter: parent.horizontalCenter; text: "Noch kein Gerät gefunden"; font.pixelSize: 20; font.family: Theme.display; font.italic: Theme.edgy; font.weight: Theme.bold; topPadding: 46 }
            Txt { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; color: Theme.dim; text: "Schalte es ein oder stecke den Empfänger an." }
            Pill { anchors.horizontalCenter: parent.horizontalCenter; icon: "refresh"; text: "Neu suchen"; onClicked: backend.rescan() }
        }
    }

    Loader {
        Layout.fillWidth: true
        active: !!page.hero
        visible: active
        sourceComponent: HeroCard {
            dev: page.hero
            onOpen: app.open(app.pagesOf(dev)[0].page, dev.id)
        }
    }

    GridLayout {
        visible: page.others.length > 0
        Layout.fillWidth: true
        columns: page.columns
        columnSpacing: 14
        rowSpacing: 14
        Repeater {
            model: page.others.length
            DeviceTile {
                required property int index
                Layout.preferredWidth: 1
                dev: page.others[index]
                onChosen: { page.chosen = dev.id; page.contentY = 0 }
                onOpen: app.open(app.pagesOf(dev)[0].page, dev.id)
            }
        }
    }
}
