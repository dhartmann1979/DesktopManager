import QtQuick

// Ring um das Element, das gerade die Tastatur hat
Rectangle {
    property bool on: !!parent && parent.activeFocus
    property real corner: parent && parent.radius !== undefined ? parent.radius : 10
    visible: on
    anchors { fill: parent; margins: -3 }
    radius: corner + 3
    color: "transparent"
    border.width: 2
    border.color: Theme.accent2
}
