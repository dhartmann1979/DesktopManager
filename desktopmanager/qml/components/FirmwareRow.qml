import QtQuick
import QtQuick.Layouts

// Firmware eines Geräts: Name, Stand und was sich tun lässt
Item {
    id: root
    property var row: ({})
    property var fw: ({})
    readonly property bool due: row.state === "update"
    readonly property color tone: ({ update: Theme.accent, current: Theme.green, blocked: Theme.orange, offer: Theme.accent })[row.state] || Theme.dim
    Layout.fillWidth: true
    implicitHeight: body.implicitHeight + (due ? 32 : 24)

    Rectangle {
        visible: root.due
        anchors.fill: parent
        radius: Theme.round(16)
        color: Theme.tint(Theme.accent, 0.12)
        border.color: Theme.tint(Theme.accent, 0.6)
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
            Txt { Layout.fillWidth: true; text: root.row.text || ""; color: Theme.dim; font.pixelSize: 12; wrapMode: Text.Wrap }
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
            danger: true
            enabled: !root.fw.flashing && !root.fw.searching
            text: root.fw.flashing && root.fw.flashing === root.row.fwupd ? "Läuft …" : "Neu installieren"
            onClicked: app.askFlash(root.row.name, "Version " + root.row.version + " wird noch einmal eingespielt.", "reinstall", root.row.fwupd)
        }
        Pill {
            visible: root.due
            danger: true
            enabled: !root.fw.flashing && !root.fw.searching
            text: root.fw.flashing && root.fw.flashing === root.row.fwupd ? "Läuft …" : "Aktualisieren"
            onClicked: app.askFlash(root.row.name, "Die neue Firmware ersetzt Version " + root.row.version + ".", "install", root.row.fwupd)
        }
    }
}
