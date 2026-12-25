import QtQuick

// Farbwelt zum Anklicken: Farbtupfer und Name
Rectangle {
    id: root
    property string name
    property var colors: []
    property bool selected: false
    signal clicked
    implicitWidth: row.implicitWidth + 24
    implicitHeight: 34
    radius: Theme.round(17)
    color: selected ? Theme.tint(Theme.accent, 0.2) : area.containsMouse ? Theme.panelStrong : Theme.panel
    border.color: activeFocus ? Theme.accent2 : selected ? Theme.accent : Theme.line
    activeFocusOnTab: true
    Accessible.role: Accessible.RadioButton
    Accessible.name: "Farbwelt " + name
    Accessible.checked: selected
    Accessible.onPressAction: clicked()
    Keys.onSpacePressed: clicked()
    Keys.onReturnPressed: clicked()
    Row {
        id: row
        anchors.centerIn: parent
        spacing: 8
        Row {
            anchors.verticalCenter: parent.verticalCenter
            spacing: -4
            Repeater {
                model: root.colors.slice(0, 5)
                Rectangle { required property string modelData; width: 13; height: 13; radius: 6.5; color: modelData; border.color: Theme.line }
            }
        }
        Txt { anchors.verticalCenter: parent.verticalCenter; text: root.name; font.pixelSize: 13; font.weight: 600; color: root.selected ? Theme.accent : Theme.text }
    }
    MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.clicked() }
}
