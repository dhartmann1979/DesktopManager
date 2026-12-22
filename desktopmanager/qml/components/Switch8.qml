import QtQuick
import QtQuick.Layouts

// Zeile mit Beschriftung und Schalter
Item {
    id: root
    property string label
    property string hint
    property bool on: false
    signal toggled(bool value)
    Layout.fillWidth: true
    implicitHeight: Math.max(36, texts.implicitHeight)
    implicitWidth: 260
    opacity: enabled ? 1 : 0.4
    activeFocusOnTab: true
    Accessible.role: Accessible.CheckBox
    Accessible.name: label
    Accessible.checked: on
    Accessible.onToggleAction: toggled(!on)
    Keys.onSpacePressed: toggled(!on)

    Column {
        id: texts
        anchors.left: parent.left
        anchors.right: knob.left
        anchors.rightMargin: 16
        anchors.verticalCenter: parent.verticalCenter
        Txt { width: parent.width; text: root.label; font.weight: 600; wrapMode: Text.Wrap }
        Txt { width: parent.width; visible: root.hint !== ""; text: root.hint; color: Theme.dim; font.pixelSize: 12; wrapMode: Text.Wrap }
    }
    Rectangle {
        id: knob
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        width: 46
        height: 26
        radius: 13
        color: root.on ? Theme.accent : Theme.track
        border.color: root.activeFocus ? Theme.accent2 : Theme.line
        Behavior on color { ColorAnimation { duration: 140 } }
        Rectangle {
            x: root.on ? parent.width - width - 3 : 3
            anchors.verticalCenter: parent.verticalCenter
            width: 20
            height: 20
            radius: 10
            color: "#ffffff"
            Behavior on x { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
        }
    }
    MouseArea {
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
        onClicked: root.toggled(!root.on)
    }
}
