import QtQuick

// Klangkurve zum Anfassen. ``bands``: [[Frequenz, Text], …], ``values``: ein Wert je Band.
// Meldet immer die ganze Kurve, schon beim Ziehen, dann ist ``Theme.live`` gesetzt.
Item {
    id: root
    property var bands: []
    property var values: []
    property real from: -12
    property real to: 12
    property real step: 1
    property bool quiet: false   // Kurve gilt gerade nicht
    signal picked(var values)
    implicitWidth: 280
    implicitHeight: 320
    opacity: enabled ? 1 : 0.4
    readonly property int head: 40
    readonly property int foot: height - 44
    readonly property int margin: 40
    readonly property real cell: (width - margin) / Math.max(1, bands.length)
    property var moving: null   // Kurve, solange gezogen wird
    property int held: -1
    readonly property var shown: moving || values || []
    readonly property color ink: quiet ? Theme.dim : Theme.accent

    function valueOf(index) { return typeof shown[index] === "number" ? shown[index] : 0 }
    function place(value) { return foot - (value - from) / (to - from) * (foot - head) }
    function snap(v) { return Math.max(from, Math.min(to, Math.round((v - from) / step) * step + from)) }
    function text(value) { return (value > 0 ? "+" : value < 0 ? "−" : "") + String(Math.abs(value)).replace(".", ",") }
    function changed(index, value) { return bands.map((b, i) => i === index ? snap(value) : valueOf(i)) }

    readonly property string look: [shown.join(), bands.length, width, height, quiet, held, Theme.settings.theme].join("|")
    onLookChanged: curve.requestPaint()
    Timer {
        id: pace
        interval: 40
        onTriggered: if (root.moving) { Theme.live = true; root.picked(root.moving); Theme.live = false }
    }

    Canvas {
        id: curve
        anchors.fill: parent
        onPaint: {
            const c = getContext("2d")
            c.reset()
            if (root.bands.length < 2) return
            // Raster mit Beschriftung in Dezibel
            c.font = "11px '" + Theme.mono + "'"
            c.textAlign = "right"
            c.textBaseline = "middle"
            for (const share of [0, 0.25, 0.5, 0.75, 1]) {
                const value = root.from + (root.to - root.from) * share
                const y = Math.round(root.place(value)) + 0.5
                c.strokeStyle = share === 0.5 ? Theme.tint(Theme.text, 0.3) : Theme.line
                c.lineWidth = 1
                c.beginPath(); c.moveTo(root.margin, y); c.lineTo(width, y); c.stroke()
                c.fillStyle = Theme.dim
                c.fillText(root.text(Math.round(value * 10) / 10), root.margin - 8, y)
            }
            if (root.held >= 0) {
                c.fillStyle = Theme.tint(Theme.accent, 0.08)
                c.fillRect(root.margin + root.held * root.cell, root.head, root.cell, root.foot - root.head)
            }
            const points = root.bands.map((b, i) => [root.margin + root.cell * (i + 0.5), root.place(root.valueOf(i))])
            points.unshift([root.margin, points[0][1]])
            points.push([width, points[points.length - 1][1]])
            const trace = () => {
                c.beginPath()
                c.moveTo(points[0][0], points[0][1])
                for (let i = 1; i < points.length; i++) {
                    const middle = (points[i - 1][0] + points[i][0]) / 2
                    c.bezierCurveTo(middle, points[i - 1][1], middle, points[i][1], points[i][0], points[i][1])
                }
            }
            const zero = root.place(Math.max(root.from, Math.min(root.to, 0)))
            trace()
            c.lineTo(width, zero); c.lineTo(root.margin, zero); c.closePath()
            const fill = c.createLinearGradient(0, root.head, 0, root.foot)
            fill.addColorStop(0, Theme.tint(root.ink, 0.42))
            fill.addColorStop(0.5, Theme.tint(root.ink, 0.06))
            fill.addColorStop(1, Theme.tint(root.quiet ? Theme.dim : Theme.accent2, 0.42))
            c.fillStyle = fill
            c.fill()
            for (const [size, alpha] of root.quiet ? [[2.5, 1]] : [[10, 0.12], [6, 0.2], [2.5, 1]]) {
                trace()
                c.strokeStyle = Theme.tint(root.ink, alpha)
                c.lineWidth = size
                c.stroke()
            }
        }
    }
    Repeater {
        model: root.bands.length
        Item {
            id: band
            required property int index
            readonly property string name: (root.bands[index] || [0, ""])[1]
            readonly property real value: root.valueOf(index)
            x: root.margin + index * root.cell
            width: root.cell
            height: root.height
            activeFocusOnTab: true
            Accessible.role: Accessible.Slider
            Accessible.name: name + ", " + root.text(value) + " dB"
            Keys.onUpPressed: root.picked(root.changed(index, value + root.step))
            Keys.onDownPressed: root.picked(root.changed(index, value - root.step))
            Keys.onDeletePressed: root.picked(root.changed(index, 0))
            Rectangle { x: (parent.width - 2) / 2; y: root.head; width: 2; height: root.foot - root.head; color: Theme.track }
            Rectangle {
                x: (parent.width - width) / 2
                y: root.place(band.value) - height / 2
                width: band.activeFocus || root.held === band.index || drag.containsMouse ? 26 : 22
                height: width
                radius: width / 2
                color: "#ffffff"
                border.width: 5
                border.color: band.activeFocus ? Theme.accent2 : root.ink
                Behavior on width { NumberAnimation { duration: 90 } }
            }
            Txt {
                anchors.horizontalCenter: parent.horizontalCenter
                y: 8
                text: root.text(band.value)
                font.family: Theme.mono
                font.pixelSize: 13
                font.weight: 600
                color: band.value === 0 || root.quiet ? Theme.dim : Theme.accentText
            }
            Txt { anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 8 } text: band.name; font.pixelSize: 12; color: Theme.dim }
            MouseArea {
                id: drag
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                preventStealing: true
                function move(mouse) {
                    const share = (root.foot - mouse.y) / (root.foot - root.head)
                    root.moving = root.changed(band.index, root.from + share * (root.to - root.from))
                    pace.start()
                }
                function drop() { root.moving = null; root.held = -1 }
                onPressed: mouse => { root.held = band.index; move(mouse) }
                onPositionChanged: mouse => { if (pressed) move(mouse) }
                onReleased: {
                    const last = root.moving
                    root.picked(last)
                    drop()
                }
                onCanceled: drop()
                onDoubleClicked: { drop(); root.picked(root.changed(band.index, 0)) }
            }
        }
    }
}
