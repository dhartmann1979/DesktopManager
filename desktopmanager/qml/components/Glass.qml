import QtQuick
import QtQuick.Shapes

// Glasfläche: Licht von oben, helle Innenkante und bei großen Flächen ein weicher Schatten.
// Im kantigen Design sind zwei Ecken abgeschrägt und die Kante leuchtet dort wie eine Neonröhre.
Rectangle {
    id: root
    property bool active: false
    property bool raised: true
    property color fill: active ? Theme.panelStrong : Theme.panel
    property color edge: active ? Theme.tint(Theme.accent, 0.6) : Theme.line
    radius: 18
    color: Theme.edgy ? "transparent" : fill
    border.width: Theme.edgy ? 0 : 1
    border.color: edge

    Shadow { visible: root.raised && !Theme.edgy }
    Rectangle {
        visible: !Theme.edgy
        anchors { fill: parent; margins: 1 }
        radius: root.radius - 1
        border.color: Theme.rim
        gradient: Gradient {
            GradientStop { position: 0; color: Theme.sheen }
            GradientStop { position: 0.55; color: Theme.tint(Theme.sheen, Theme.sheen.a * 0.15) }
            GradientStop { position: 1; color: Theme.tint(Theme.sheen, 0) }
        }
    }
    Rectangle {
        visible: !Theme.edgy
        x: root.radius
        width: root.width - 2 * root.radius
        height: 1
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: Theme.tint(Theme.shine, 0) }
            GradientStop { position: 0.3; color: Theme.tint(Theme.shine, Theme.light ? 1 : 0.34) }
            GradientStop { position: 1; color: Theme.tint(Theme.shine, 0) }
        }
    }
    Loader {
        active: Theme.edgy
        anchors.fill: parent
        sourceComponent: Shape {
            id: plate
            readonly property real c: Theme.cut
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                strokeColor: root.edge
                strokeWidth: 1
                joinStyle: ShapePath.MiterJoin
                fillGradient: LinearGradient {
                    x1: 0; y1: 0; x2: 0; y2: plate.height
                    GradientStop { position: 0; color: Qt.tint(root.fill, Theme.sheen) }
                    GradientStop { position: 0.6; color: root.fill }
                }
                startX: plate.c; startY: 0.5
                PathLine { x: plate.width - 4; y: 0.5 }
                PathLine { x: plate.width - 0.5; y: 4 }
                PathLine { x: plate.width - 0.5; y: plate.height - plate.c }
                PathLine { x: plate.width - plate.c; y: plate.height - 0.5 }
                PathLine { x: 4; y: plate.height - 0.5 }
                PathLine { x: 0.5; y: plate.height - 4 }
                PathLine { x: 0.5; y: plate.c }
                PathLine { x: plate.c; y: 0.5 }
            }
            ShapePath { // Neonecke oben links
                strokeColor: Theme.accent
                strokeWidth: 2
                fillColor: "transparent"
                capStyle: ShapePath.RoundCap
                startX: 0.5; startY: plate.c + 22
                PathLine { x: 0.5; y: plate.c }
                PathLine { x: plate.c; y: 0.5 }
                PathLine { x: plate.c + 58; y: 0.5 }
            }
            ShapePath { // und unten rechts
                strokeColor: Theme.accent2
                strokeWidth: 2
                fillColor: "transparent"
                capStyle: ShapePath.RoundCap
                startX: plate.width - 0.5; startY: plate.height - plate.c - 22
                PathLine { x: plate.width - 0.5; y: plate.height - plate.c }
                PathLine { x: plate.width - plate.c; y: plate.height - 0.5 }
                PathLine { x: plate.width - plate.c - 58; y: plate.height - 0.5 }
            }
        }
    }
}
