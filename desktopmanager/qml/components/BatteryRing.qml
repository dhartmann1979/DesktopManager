import QtQuick
import QtQuick.Shapes

// Akkustand als Ring mit Viertelmarken außen und hellem Punkt an der Spitze
Item {
    id: root
    property int percent: -1
    property string level   // Wort statt Zahl, wenn das Gerät nur Stufen kennt
    property bool charging: false
    property bool online: true
    property real thickness: 10
    readonly property color tone: percent < 0 ? Theme.faint : Theme.battery(percent, charging)
    property real shown: Math.max(0, percent)
    readonly property real middle: width / 2
    readonly property real reach: width / 2 - thickness / 2 - 9   // Radius der Mittellinie
    readonly property real tip: (shown * 3.6 - 90) * Math.PI / 180
    Behavior on shown { NumberAnimation { duration: 900; easing.type: Easing.OutCubic } }
    implicitWidth: 132
    implicitHeight: 132
    opacity: online ? 1 : 0.6

    // Mulde, in der die Zahl liegt
    Rectangle {
        anchors.centerIn: parent
        width: 2 * (root.reach - root.thickness / 2) - 8
        height: width
        radius: width / 2
        border.color: Theme.line
        gradient: Gradient {
            GradientStop { position: 0; color: Theme.light ? Qt.rgba(1, 1, 1, 0.35) : Qt.rgba(0, 0, 0, 0.24) }
            GradientStop { position: 1; color: Theme.light ? Qt.rgba(1, 1, 1, 0.85) : Qt.rgba(1, 1, 1, 0.07) }
        }
    }
    Repeater {
        model: 20
        Rectangle {
            required property int index
            readonly property bool quarter: index % 5 === 0
            x: root.middle - width / 2
            y: quarter ? 0 : 2
            width: quarter ? 2 : 1
            height: quarter ? 5 : 3
            radius: 1
            color: root.percent >= 0 && index * 5 <= root.percent ? Theme.tint(root.tone, 0.85) : Theme.track
            transform: Rotation { origin.x: width / 2; origin.y: root.height / 2 - y; angle: index * 18 }
        }
    }
    Shape {
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: Theme.track
            strokeWidth: root.thickness
            fillColor: "transparent"
            PathAngleArc { centerX: root.middle; centerY: root.height / 2; radiusX: root.reach; radiusY: radiusX; startAngle: 0; sweepAngle: 360 }
        }
        ShapePath {
            strokeColor: root.percent < 0 ? "transparent" : Theme.tint(root.tone, 0.18)
            strokeWidth: root.thickness + 7
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            PathAngleArc { centerX: root.middle; centerY: root.height / 2; radiusX: root.reach; radiusY: radiusX; startAngle: -90; sweepAngle: root.shown * 3.6 }
        }
        ShapePath {
            strokeColor: root.percent < 0 ? "transparent" : root.tone
            strokeWidth: root.thickness
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            PathAngleArc { centerX: root.middle; centerY: root.height / 2; radiusX: root.reach; radiusY: radiusX; startAngle: -90; sweepAngle: root.shown * 3.6 }
        }
        // Glanz auf der Außenkante
        ShapePath {
            strokeColor: root.percent < 0 ? "transparent" : Qt.rgba(1, 1, 1, 0.3)
            strokeWidth: 1.5
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            PathAngleArc { centerX: root.middle; centerY: root.height / 2; radiusX: root.reach + root.thickness / 4; radiusY: radiusX; startAngle: -90; sweepAngle: root.shown * 3.6 }
        }
    }
    Rectangle {
        visible: root.percent >= 0
        width: root.thickness * 0.5
        height: width
        radius: width / 2
        x: root.middle + Math.cos(root.tip) * root.reach - width / 2
        y: root.height / 2 + Math.sin(root.tip) * root.reach - height / 2
        color: "#ffffff"
    }
    Column {
        anchors.centerIn: parent
        spacing: -2
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 2
            Txt { id: number; text: root.percent < 0 ? "–" : root.level || Math.round(root.shown); font.pixelSize: root.width * (root.level ? 0.15 : 0.28); font.weight: 700; font.letterSpacing: root.level ? 0 : -1 }
            Txt { visible: root.percent >= 0 && !root.level; anchors.baseline: number.baseline; text: "%"; font.pixelSize: root.width * 0.12; font.weight: 600; color: Theme.dim }
        }
        Icon {
            visible: root.charging
            anchors.horizontalCenter: parent.horizontalCenter
            name: "bolt"
            size: root.width * 0.15
            color: root.tone
            // Blinkt nur kurz beim Anstecken, danach steht das Bild still
            SequentialAnimation on opacity {
                running: root.charging && Theme.awake
                loops: 3
                NumberAnimation { to: 0.3; duration: 500 }
                NumberAnimation { to: 1; duration: 500 }
            }
        }
    }
}
