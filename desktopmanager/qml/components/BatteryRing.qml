import QtQuick
import QtQuick.Shapes

Item {
    id: root
    property int percent: -1
    property bool charging: false
    property bool online: true
    property real thickness: 10
    readonly property color tone: percent < 0 ? Theme.faint : Theme.battery(percent, charging)
    property real shown: Math.max(0, percent)
    Behavior on shown { NumberAnimation { duration: 900; easing.type: Easing.OutCubic } }
    implicitWidth: 132
    implicitHeight: 132
    opacity: online ? 1 : 0.55

    Shape {
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: Theme.track
            strokeWidth: root.thickness
            fillColor: "transparent"
            PathAngleArc { centerX: root.width / 2; centerY: root.height / 2; radiusX: (root.width - 16) / 2; radiusY: radiusX; startAngle: 0; sweepAngle: 360 }
        }
        ShapePath {
            strokeColor: Theme.tint(root.tone, 0.22)
            strokeWidth: root.thickness + 8
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            PathAngleArc { centerX: root.width / 2; centerY: root.height / 2; radiusX: (root.width - 16) / 2; radiusY: radiusX; startAngle: -90; sweepAngle: root.shown * 3.6 }
        }
        ShapePath {
            strokeColor: root.tone
            strokeWidth: root.thickness
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            PathAngleArc { centerX: root.width / 2; centerY: root.height / 2; radiusX: (root.width - 16) / 2; radiusY: radiusX; startAngle: -90; sweepAngle: root.shown * 3.6 }
        }
    }
    Column {
        anchors.centerIn: parent
        spacing: -2
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            Txt { id: number; text: root.percent < 0 ? "–" : Math.round(root.shown); font.family: Theme.mono; font.pixelSize: root.width * 0.27; font.weight: 600 }
            Txt { visible: root.percent >= 0; anchors.baseline: number.baseline; text: "%"; font.pixelSize: root.width * 0.12; color: Theme.dim }
        }
        Icon {
            visible: root.charging
            anchors.horizontalCenter: parent.horizontalCenter
            name: "bolt"
            size: root.width * 0.15
            color: root.tone
            SequentialAnimation on opacity {
                running: root.charging && Theme.awake
                loops: Animation.Infinite
                NumberAnimation { to: 0.35; duration: 900 }
                NumberAnimation { to: 1; duration: 900 }
            }
        }
    }
}
