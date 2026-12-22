import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

TextField {
    id: root
    Layout.fillWidth: true
    implicitHeight: 38
    leftPadding: 14
    rightPadding: 14
    color: Theme.text
    placeholderTextColor: Theme.faint
    selectionColor: Theme.accent
    selectedTextColor: Theme.accentInk
    font.family: Theme.sans
    font.pixelSize: 14
    selectByMouse: true
    background: Rectangle {
        radius: 12
        color: Theme.field
        border.color: root.activeFocus ? Theme.accent : Theme.line
    }
}
