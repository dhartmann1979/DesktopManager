import QtQuick
import QtQuick.Controls.Basic

// Schmaler Rollbalken, wird unter der Maus breiter
ScrollBar {
    id: root
    padding: 2
    implicitWidth: 10
    minimumSize: 0.08
    contentItem: Item {
        Rectangle {
            anchors { right: parent.right; top: parent.top; bottom: parent.bottom }
            width: root.hovered || root.pressed ? 6 : 3
            radius: width / 2
            color: root.pressed ? Theme.accent : Theme.tint(Theme.text, root.hovered ? 0.45 : 0.22)
            visible: root.size < 1
            Behavior on width { NumberAnimation { duration: 120 } }
        }
    }
}
