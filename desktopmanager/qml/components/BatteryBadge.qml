import QtQuick
import QtQuick.Shapes

// Symbol der Geräteart, der Ring darum zeigt den Akku
Item {
    id: root
    property string icon: "chip"
    property int percent: -1
    property bool charging: false
    property bool online: true
    property real size: 36
    readonly property color tone: percent < 0 ? Theme.faint : Theme.battery(percent, charging)
    implicitWidth: size
    implicitHeight: size

    Rectangle {
        anchors { fill: parent; margins: 3 }
        radius: width / 2
        color: Theme.tint(root.online ? Theme.accent : Theme.text, root.online ? 0.12 : 0.05)
    }
    Shape {
        anchors.fill: parent
        opacity: root.online ? 1 : 0.5
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: Theme.track
            strokeWidth: 2.5
            fillColor: "transparent"
            PathAngleArc { centerX: root.size / 2; centerY: centerX; radiusX: root.size / 2 - 1.5; radiusY: radiusX; startAngle: 0; sweepAngle: 360 }
        }
        ShapePath {
            strokeColor: root.percent < 0 ? "transparent" : root.tone
            strokeWidth: 2.5
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            PathAngleArc { centerX: root.size / 2; centerY: centerX; radiusX: root.size / 2 - 1.5; radiusY: radiusX; startAngle: -90; sweepAngle: Math.max(0, root.percent) * 3.6 }
        }
    }
    Icon { anchors.centerIn: parent; name: root.icon; size: root.size * 0.5; color: root.online ? Theme.accentText : Theme.dim }
}
