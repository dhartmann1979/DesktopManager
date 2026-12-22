import QtQuick

// Auswahl als zusammenhängende Pillen. ``options``: [{label, value}]
Rectangle {
    id: root
    property var options: []
    property var value
    property bool mono: false
    signal picked(var value)

    implicitWidth: row.implicitWidth + 8
    implicitHeight: 38
    radius: 19
    color: Theme.field
    border.color: Theme.line
    opacity: enabled ? 1 : 0.4

    Row {
        id: row
        anchors.centerIn: parent
        spacing: 2
        Repeater {
            model: root.options
            Rectangle {
                id: segment
                required property var modelData
                readonly property bool on: root.value === modelData.value
                width: label.implicitWidth + 26
                height: 30
                radius: 15
                color: on ? Theme.accent : area.containsMouse ? Theme.panelStrong : "transparent"
                border.width: activeFocus ? 1 : 0
                border.color: Theme.accent2
                activeFocusOnTab: true
                Accessible.role: Accessible.RadioButton
                Accessible.name: modelData.label
                Accessible.checked: on
                Keys.onSpacePressed: root.picked(modelData.value)
                Behavior on color { ColorAnimation { duration: 120 } }
                Txt {
                    id: label
                    anchors.centerIn: parent
                    text: segment.modelData.label
                    font.family: root.mono ? Theme.mono : Theme.sans
                    font.pixelSize: 13
                    font.weight: 600
                    color: segment.on ? Theme.accentInk : Theme.text
                }
                MouseArea {
                    id: area
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.picked(segment.modelData.value)
                }
            }
        }
    }
}
