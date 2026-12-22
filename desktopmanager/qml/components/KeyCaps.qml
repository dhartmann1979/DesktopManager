import QtQuick

// Kürzel als Tastenkappen: „Strg“ + „Alt“ + „T“
Row {
    id: root
    property var keys: []
    property bool strong: false
    spacing: 5
    Repeater {
        model: root.keys
        Row {
            id: part
            required property string modelData
            required property int index
            spacing: 5
            Txt { visible: part.index > 0; anchors.verticalCenter: parent.verticalCenter; text: "+"; font.pixelSize: 12; color: Theme.dim }
            Rectangle {
                width: Math.max(28, cap.implicitWidth + 16)
                height: 28
                radius: 7
                color: "#0d1322"
                border.color: root.strong ? Theme.accent : Qt.rgba(1, 1, 1, 0.3)
                Rectangle { anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 1 } height: 3; radius: 2; color: Qt.rgba(1, 1, 1, 0.14) }
                Txt { id: cap; anchors.centerIn: parent; anchors.verticalCenterOffset: -1; text: part.modelData; font.pixelSize: 12; font.weight: 600; color: "#ffffff" }
            }
        }
    }
}
