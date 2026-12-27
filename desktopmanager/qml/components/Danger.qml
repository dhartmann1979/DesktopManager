import QtQuick
import QtQuick.Layouts

// Große Warnung. Eigener Inhalt steht unter den Punkten
Rectangle {
    id: root
    property string title
    property var points: []
    default property alias content: body.data
    Layout.fillWidth: true
    implicitWidth: 560
    implicitHeight: body.implicitHeight + 52
    radius: Theme.round(20)
    color: Theme.tint(Theme.red, 0.14)
    border.color: Theme.red
    border.width: 3
    Accessible.role: Accessible.AlertMessage
    Accessible.name: title

    ColumnLayout {
        id: body
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 26 }
        spacing: 16
        RowLayout {
            Layout.fillWidth: true
            spacing: 20
            Rectangle {
                Layout.preferredWidth: 64
                Layout.preferredHeight: 64
                radius: Theme.round(16)
                color: Theme.red
                Txt { anchors.centerIn: parent; text: "!"; color: Theme.light ? "#ffffff" : "#2a0605"; font.pixelSize: 46; font.weight: 800 }
            }
            Txt { Layout.fillWidth: true; wrapMode: Text.Wrap; text: root.title; color: Theme.red; font.pixelSize: 26; font.family: Theme.display; font.italic: Theme.edgy; font.weight: Theme.bold }
        }
        Repeater {
            model: root.points
            RowLayout {
                required property string modelData
                Layout.fillWidth: true
                spacing: 12
                Rectangle { Layout.alignment: Qt.AlignTop; Layout.topMargin: 7; Layout.preferredWidth: 8; Layout.preferredHeight: 8; radius: Theme.round(4); color: Theme.red }
                Txt { Layout.fillWidth: true; wrapMode: Text.Wrap; text: parent.modelData; font.pixelSize: 15 }
            }
        }
    }
}
