import QtQuick
import QtQuick.Layouts

// Firmware eines Geräts: Name, Stand und was sich tun lässt
Item {
    id: root
    property var row: ({})
    property var fw: ({})
    property bool armed: false
    readonly property string who: (row.fwupd || "") + (row.name || "")
    readonly property bool due: row.state === "update"
    readonly property color tone: ({ update: Theme.accent, current: Theme.green, blocked: Theme.orange, offer: Theme.accent })[row.state] || Theme.dim
    onWhoChanged: armed = false   // die Zeile zeigt jetzt ein anderes Gerät
    Layout.fillWidth: true
    implicitHeight: body.implicitHeight + (due ? 32 : 24)

    Rectangle {
        visible: root.due
        anchors.fill: parent
        radius: Theme.round(16)
        color: Theme.tint(root.armed ? Theme.orange : Theme.accent, 0.12)
        border.color: Theme.tint(root.armed ? Theme.orange : Theme.accent, 0.6)
    }
    RowLayout {
        id: body
        anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: root.due ? 16 : 4 }
        spacing: 14
        Icon { name: root.row.receiver ? "dongle" : Theme.kindIcon(root.row.kind); size: 24; color: Theme.accent }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            Txt { Layout.fillWidth: true; text: root.row.name || ""; font.weight: 600; elide: Text.ElideRight }
            Txt { Layout.fillWidth: true; text: root.armed ? "Akku geladen? Während des Updates darf nichts abgezogen werden." : root.row.text || ""; color: root.armed ? Theme.orange : Theme.dim; font.pixelSize: 12; wrapMode: Text.Wrap }
            Txt { Layout.fillWidth: true; visible: text !== ""; text: root.row.details || ""; color: Theme.faint; font.family: Theme.mono; font.pixelSize: 11; wrapMode: Text.Wrap }
        }
        ColumnLayout {
            spacing: 3
            Row {
                Layout.alignment: Qt.AlignRight
                spacing: 6
                Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 8; height: 8; radius: 4; color: root.tone }
                Txt { text: ({ update: "Update da", current: "Aktuell", blocked: "Gesperrt", unknown: "Noch nicht geprüft", elsewhere: "Beim Hersteller", offer: "Datei vorhanden" })[root.row.state] || ""; font.pixelSize: 12; font.weight: 600 }
            }
            Txt { Layout.alignment: Qt.AlignRight; text: root.row.version || "nicht auslesbar"; font.family: root.row.version ? Theme.mono : Theme.sans; font.pixelSize: 12; color: Theme.dim }
        }
        Pill { visible: !!root.row.link; text: "Öffnen"; onClicked: Qt.openUrlExternally(root.row.link) }
        Pill {   // dieselbe Fassung noch einmal, zum Beispiel wenn ein Gerät spinnt
            visible: root.row.state === "current" && !!root.row.fwupd
            danger: root.armed
            enabled: !root.fw.flashing && !root.fw.searching
            text: root.fw.flashing && root.fw.flashing === root.row.fwupd ? "Läuft …" : root.armed ? "Jetzt einspielen" : "Neu installieren"
            onClicked: {
                if (root.armed) updates.reinstallFirmware(root.row.fwupd)
                root.armed = !root.armed
            }
        }
        Pill {
            visible: root.due
            primary: !root.armed
            danger: root.armed
            enabled: !root.fw.flashing && !root.fw.searching
            text: root.fw.flashing && root.fw.flashing === root.row.fwupd ? "Läuft …" : root.armed ? "Jetzt einspielen" : "Aktualisieren"
            onClicked: {
                if (root.armed) updates.installFirmware(root.row.fwupd)
                root.armed = !root.armed
            }
            Timer { running: root.armed; interval: 8000; onTriggered: root.armed = false }
        }
    }
}
