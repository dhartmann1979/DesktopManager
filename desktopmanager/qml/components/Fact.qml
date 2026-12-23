import QtQuick

// Kleines Merkmal mit Symbol oder Farbpunkt
Rectangle {
    id: root
    property string icon
    property string text
    property string label
    property color dot: "transparent"
    property bool mono: false
    property color ink: Theme.text
    implicitWidth: row.implicitWidth + 20
    implicitHeight: 28
    radius: Theme.round(14)
    color: Theme.panel
    border.color: Theme.line
    Row {
        id: row
        anchors.centerIn: parent
        spacing: 6
        Rectangle { visible: root.dot.a > 0; anchors.verticalCenter: parent.verticalCenter; width: 9; height: 9; radius: 5; color: root.dot }
        Icon { visible: root.icon !== ""; anchors.verticalCenter: parent.verticalCenter; name: root.icon || "info"; size: 15; color: Theme.accent }
        Txt { visible: root.label !== ""; anchors.verticalCenter: parent.verticalCenter; text: root.label; font.pixelSize: 12; color: Theme.dim }
        Txt { anchors.verticalCenter: parent.verticalCenter; text: root.text; font.pixelSize: 12; font.weight: 600; font.family: root.mono ? Theme.mono : Theme.sans; color: root.ink }
    }
}
