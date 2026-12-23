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
                radius: Theme.round(12)
                border.color: Theme.tint(Theme.accent, 0.35)
                gradient: Gradient {
                    GradientStop { position: 0; color: Theme.tint(Theme.accent, 0.28) }
                    GradientStop { position: 1; color: Theme.tint(Theme.accent, 0.08) }
                }
                Icon { anchors.centerIn: parent; name: root.icon; color: Theme.accentText }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 1
                Txt { Layout.fillWidth: true; text: root.title; font.pixelSize: 17; font.family: Theme.display; font.italic: Theme.edgy; font.weight: Theme.bold; wrapMode: Text.Wrap }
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
