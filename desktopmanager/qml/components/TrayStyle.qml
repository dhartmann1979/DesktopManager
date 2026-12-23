import QtQuick
import QtQuick.Shapes

// Art der Akkuanzeige im Tray als Muster
Rectangle {
    id: root
    property string style: "number"
    property string label
    property bool on: false
    signal clicked
    implicitWidth: 100
    implicitHeight: 84
    radius: 14
    color: on ? Theme.tint(Theme.accent, 0.16) : area.containsMouse ? Theme.panelStrong : Theme.field
    border.width: on || activeFocus ? 2 : 1
    border.color: activeFocus ? Theme.accent2 : on ? Theme.accent : Theme.line
    activeFocusOnTab: true
    Accessible.role: Accessible.RadioButton
    Accessible.name: label
    Accessible.checked: on
    Accessible.onPressAction: clicked()
    Keys.onSpacePressed: clicked()

    Item {
        anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 13 }
        width: 34
        height: 34
        Txt { visible: root.style === "number"; anchors.centerIn: parent; text: "73"; font.pixelSize: 24; font.weight: 700; color: Theme.green }
        Rectangle {
            visible: root.style === "fill"
            anchors.centerIn: parent
            width: 22
            height: 32
            radius: 10
            color: "transparent"
            border.width: 2
            border.color: Theme.dim
            Rectangle { anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 4 } height: 17; radius: 6; color: Theme.green }
        }
        Shape {
            visible: root.style === "ring"
            anchors.fill: parent
            preferredRendererType: Shape.CurveRenderer
            ShapePath { strokeColor: Theme.track; strokeWidth: 4; fillColor: "transparent"; PathAngleArc { centerX: 17; centerY: 17; radiusX: 14; radiusY: 14; startAngle: 0; sweepAngle: 360 } }
            ShapePath { strokeColor: Theme.green; strokeWidth: 4; fillColor: "transparent"; capStyle: ShapePath.RoundCap; PathAngleArc { centerX: 17; centerY: 17; radiusX: 14; radiusY: 14; startAngle: -90; sweepAngle: 263 } }
        }
        Icon { visible: root.style === "ring"; anchors.centerIn: parent; name: "mouse"; size: 15 }
    }
    Txt { anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 10 } text: root.label; font.pixelSize: 13; font.weight: 600 }
    MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.clicked() }
}
