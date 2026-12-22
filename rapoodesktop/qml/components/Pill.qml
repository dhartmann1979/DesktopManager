import QtQuick

// Knopf in Pillenform
Rectangle {
    id: root
    property string text
    property string icon
    property bool primary: false
    property bool selected: false
    property bool danger: false
    readonly property color ink: primary ? Theme.accentInk : danger ? Theme.red : selected ? Theme.accent : Theme.text
    signal clicked

    implicitWidth: row.implicitWidth + (text === "" ? 18 : 28)
    implicitHeight: 34
    radius: height / 2
    opacity: enabled ? 1 : 0.4
    color: primary ? (area.containsMouse ? Theme.accent2 : Theme.accent)
         : selected ? Theme.tint(Theme.accent, 0.18)
         : area.containsMouse ? Theme.panelStrong : Theme.panel
    border.color: activeFocus ? Theme.accent2 : selected ? Theme.tint(Theme.accent, 0.6) : Theme.line
    border.width: primary && !activeFocus ? 0 : 1
    activeFocusOnTab: true
    scale: area.pressed ? 0.97 : 1
    Behavior on color { ColorAnimation { duration: 120 } }
    Behavior on scale { NumberAnimation { duration: 80 } }

    Accessible.role: Accessible.Button
    Accessible.name: text || icon
    Accessible.onPressAction: clicked()
    Keys.onSpacePressed: clicked()
    Keys.onReturnPressed: clicked()

    Row {
        id: row
        anchors.centerIn: parent
        spacing: 7
        Icon {
            visible: root.icon !== ""
            anchors.verticalCenter: parent.verticalCenter
            name: root.icon || "info"
            size: 16
            color: root.ink
        }
        Txt {
            visible: root.text !== ""
            anchors.verticalCenter: parent.verticalCenter
            text: root.text
            font.pixelSize: 13
            font.weight: 600
            color: root.ink
        }
    }
    MouseArea {
        id: area
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: root.clicked()
    }
}
