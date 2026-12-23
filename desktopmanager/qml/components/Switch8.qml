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
    opacity: enabled ? 1 : 0.5
    activeFocusOnTab: true
    Accessible.role: Accessible.CheckBox
    Accessible.name: label
    Accessible.checked: on
    Accessible.onToggleAction: toggled(!on)
    Keys.onSpacePressed: toggled(!on)
    Keys.onReturnPressed: toggled(!on)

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
        width: 48
        height: 28
        radius: Theme.round(14)
        color: root.on ? (area.containsMouse ? Theme.accent2 : Theme.accent) : area.containsMouse ? Theme.panelStrong : Theme.track
        border.color: root.on ? Theme.tint(Theme.accent2, 0.5) : area.containsMouse ? Theme.faint : Theme.line
        Behavior on color { ColorAnimation { duration: 140 } }
        FocusRing { on: root.activeFocus }
        Rectangle {
            x: thumb.x
            y: 5
            width: thumb.width
            height: 22
            radius: Theme.round(11)
            color: Qt.rgba(0, 0, 0, 0.22)
        }
        Rectangle {
            id: thumb
            x: root.on ? parent.width - width - 3 : 3
            y: 3
            width: area.pressed ? 27 : 22   // gibt unter dem Finger nach
            height: 22
            radius: Theme.round(11)
            color: "#ffffff"
            Behavior on x { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
            Behavior on width { NumberAnimation { duration: 110; easing.type: Easing.OutCubic } }
            Icon { visible: root.on; anchors.centerIn: parent; name: "check"; size: 13; stroke: 3; color: Theme.light ? Theme.accent : "#17325c" }
        }
    }
    MouseArea {
        id: area
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: root.toggled(!root.on)
    }
}
