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
    }

    // Gehäuse, gerendert von tools/maeuse3d.py
    Image {
        anchors.fill: parent
        source: "../../assets/devices/" + (Shapes.shapes[root.shape] ? root.shape : "slim") + ".png"
        sourceSize: Qt.size(720, 1200)
        smooth: true
        mipmap: true
    }
    Shape {
        width: 240
        height: 400
        visible: !!root.drawing.light
        scale: root.unit
        transformOrigin: Item.TopLeft
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: Theme.tint(root.glow, 0.22)
            strokeWidth: 8
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            PathSvg { path: root.drawing.light || "" }
        }
        ShapePath {
            strokeColor: Theme.tint(root.glow, 0.95)
            strokeWidth: 2
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            PathSvg { path: root.drawing.light || "" }
        }
    }

    // Anklickbare Teile. Sichtbar ist nur, was gewählt ist oder unter dem Zeiger liegt.
    Repeater {
        model: root.interactive ? [0, 1, 5, 6, 7, 8, 9, 10, 2, 11, 12] : []
        Shape {
            id: area
            required property int modelData
            readonly property bool on: root.selected === modelData
            readonly property bool arrow: modelData > 10
            visible: root.has(modelData) && !!root.areas[modelData]
            width: 240
            height: 400
            scale: root.unit
            transformOrigin: Item.TopLeft
            containsMode: Shape.FillContains
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                strokeColor: area.on ? Theme.accent2 : hover.hovered ? Theme.tint(Theme.accent2, 0.7) : "transparent"
                strokeWidth: area.on ? 2 : 1.2
                joinStyle: ShapePath.RoundJoin
                fillColor: area.on ? Theme.tint(Theme.accent, area.modelData < 2 ? 0.38 : 0.6)
                         : hover.hovered ? Theme.tint(Theme.accent, 0.25)
                         : area.arrow ? Qt.rgba(1, 1, 1, 0.3) : "transparent"
                PathSvg { path: root.areas[area.modelData] || "" }
            }
            HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
            TapHandler { onTapped: root.picked(area.modelData) }
        }
    }
    Txt {
        x: (parent.width - width) / 2 + (root.drawing.textX || 0) * root.unit
        visible: root.drawing.text !== undefined
        y: (root.drawing.text || 0) * root.unit
        text: root.lettering
        color: Qt.rgba(1, 1, 1, 0.34)
        font.weight: 700
        font.pixelSize: 17 * root.unit
        font.letterSpacing: 2 * root.unit
    }
}
