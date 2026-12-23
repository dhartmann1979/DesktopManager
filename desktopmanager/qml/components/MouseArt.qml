import QtQuick
import QtQuick.Shapes
import "shapes.js" as Shapes

// Maus von oben. Tasten lassen sich anklicken; ``selected`` ist die Katalog-Nummer der Taste.
Item {
    id: root
    property int selected: -1
    property var buttons: []
    property bool interactive: false
    property color glow: Theme.accent
    property string lettering: "rapoo"
    property color wheelColor: Theme.accent
    signal picked(int button)
    implicitWidth: 240
    implicitHeight: 400
    readonly property real unit: width / 240

    property string shape: "slim"
    readonly property var drawing: Shapes.shapes[shape] || Shapes.shapes.slim
    readonly property var areas: Shapes.areas(shape)

    function has(button) { return buttons.indexOf(button) >= 0 }

    // Licht unter der Maus
    Canvas {
        id: halo
        anchors.centerIn: parent
        width: root.width * 1.9
        height: root.height * 1.25
        property color tone: root.glow
        onToneChanged: requestPaint()
        onWidthChanged: requestPaint()
        onPaint: {
            const c = getContext("2d")
            c.reset()
            c.save()
            c.translate(width / 2, height / 2)
            c.scale(width / 2, height / 2)
            const g = c.createRadialGradient(0, 0, 0.2, 0, 0, 1)
            g.addColorStop(0, Theme.tint(tone, Theme.light ? 0.5 : 0.42))
            g.addColorStop(0.55, Theme.tint(tone, 0.13))
            g.addColorStop(1, Theme.tint(tone, 0))
            c.fillStyle = g
            c.fillRect(-1, -1, 2, 2)
            c.restore()
        }
        SequentialAnimation on opacity {
            running: root.visible && Theme.awake
            loops: Animation.Infinite
            NumberAnimation { to: 0.65; duration: 2600; easing.type: Easing.InOutSine }
            NumberAnimation { to: 1; duration: 2600; easing.type: Easing.InOutSine }
        }
    }

    Shape {
        width: 240
        height: 400
        scale: root.unit
        transformOrigin: Item.TopLeft
        preferredRendererType: Shape.CurveRenderer
        // Gehäuse
        ShapePath {
            strokeColor: Qt.rgba(1, 1, 1, 0.28)
            strokeWidth: 1.5
            fillGradient: LinearGradient {
                x1: 40; y1: 10; x2: 200; y2: 390
                GradientStop { position: 0; color: "#33405f" }
                GradientStop { position: 0.45; color: "#161e33" }
                GradientStop { position: 1; color: "#0a0f1d" }
            }
            PathSvg { path: root.drawing.body }
        }
        // Kante, an der sich das Licht fängt
        ShapePath {
            strokeColor: Theme.tint(root.glow, 0.85)
            strokeWidth: 2.4
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            PathSvg { path: root.drawing.light }
        }
        ShapePath {
            strokeColor: Theme.tint(root.glow, 0.2)
            strokeWidth: 9
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            PathSvg { path: root.drawing.light }
        }
        ShapePath {
            strokeColor: Qt.rgba(1, 1, 1, 0.1)
            strokeWidth: 1.2
            fillColor: "transparent"
            PathSvg { path: root.drawing.lines + (root.drawing.extra || "") }
        }
    }

    Repeater {
        model: [0, 1, 5, 6, 7, 8, 2, 11, 12]
        Shape {
            id: area
            required property int modelData
            readonly property bool on: root.selected === modelData
            readonly property bool wheel: modelData === 2
            visible: (root.has(modelData) || modelData < 3) && !!root.areas[modelData]
            width: 240
            height: 400
            scale: root.unit
            transformOrigin: Item.TopLeft
            containsMode: Shape.FillContains
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                strokeColor: area.on ? Theme.accent2 : Qt.rgba(1, 1, 1, area.modelData < 2 ? 0.13 : 0.32)
                strokeWidth: area.on ? 2.2 : 1.2
                fillColor: area.on ? Theme.tint(Theme.accent, 0.55)
                         : hover.hovered && root.interactive ? Theme.tint(Theme.accent, 0.28)
                         : area.wheel ? Theme.tint(root.wheelColor, 0.8)
                         : area.modelData < 2 ? Qt.rgba(1, 1, 1, 0.035) : Qt.rgba(1, 1, 1, 0.16)
                PathSvg { path: root.areas[area.modelData] || "" }
            }
            HoverHandler { id: hover; enabled: root.interactive; cursorShape: Qt.PointingHandCursor }
            TapHandler { enabled: root.interactive; onTapped: root.picked(area.modelData) }
        }
    }
    // Daumentasten der MMO-Mäuse
    Repeater {
        model: root.drawing.grid ? 12 : 0
        Rectangle {
            required property int index
            readonly property var grid: root.drawing.grid
            x: (grid.x + (index % 3) * grid.dx + Math.floor(index / 3) * grid.skew) * root.unit
            y: (grid.y + Math.floor(index / 3) * grid.dy) * root.unit
            width: 12.5 * root.unit
            height: 23 * root.unit
            radius: 3 * root.unit
            rotation: 7
            color: Theme.tint(root.wheelColor, 0.35)
            border.color: Qt.rgba(1, 1, 1, 0.35)
        }
    }
    Txt {
        x: (parent.width - width) / 2 + (root.drawing.textX || 0) * root.unit
        y: root.drawing.text * root.unit
        text: root.lettering
        color: Qt.rgba(1, 1, 1, 0.4)
        font.weight: 700
        font.pixelSize: 17 * root.unit
        font.letterSpacing: 2 * root.unit
    }
}
