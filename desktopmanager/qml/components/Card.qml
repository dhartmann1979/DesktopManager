import QtQuick
import QtQuick.Layouts

// Karte mit Symbol, Titel und Inhalt darunter; ``extra`` steht rechts im Kopf
Glass {
    id: root
    property string icon: "sliders"
    property string title
    property string hint
    property alias extra: extraRow.data
    default property alias content: body.data
    Layout.fillWidth: true
    implicitHeight: column.implicitHeight + 40
    implicitWidth: 300

    ColumnLayout {
        id: column
        anchors.fill: parent
        anchors.margins: 20
        spacing: 16

        RowLayout {
            Layout.fillWidth: true
            spacing: 14
            Rectangle {
                Layout.preferredWidth: 40
                Layout.preferredHeight: 40
                radius: 12
                color: Theme.tint(Theme.accent, 0.16)
                border.color: Theme.tint(Theme.accent, 0.35)
                Icon { anchors.centerIn: parent; name: root.icon; color: Theme.accent }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 1
                Txt { text: root.title; font.pixelSize: 16; font.weight: 600 }
                Txt {
                    Layout.fillWidth: true
                    visible: root.hint !== ""
                    text: root.hint
                    color: Theme.dim
                    font.pixelSize: 13
                    wrapMode: Text.Wrap
                }
            }
            Row { id: extraRow; spacing: 8 }
        }
        ColumnLayout {
            id: body
            visible: children.length > 0
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 14
        }
    }
}
