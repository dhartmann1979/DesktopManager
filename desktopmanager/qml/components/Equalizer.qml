import QtQuick

// Klangregler nebeneinander, die Kurve verbindet sie. ``bands``: Regler des Geräts mit min, max, step und label
Item {
    id: root
    property var bands: []
    property var values: ({})
    signal picked(string key, real value)
    implicitWidth: 280
    implicitHeight: 230
    opacity: enabled ? 1 : 0.4
    readonly property int head: 30
    readonly property int foot: height - 30
    readonly property real cell: width / Math.max(1, bands.length)
    property var live: ({})   // Stand während des Ziehens

    function valueOf(band) {
        const v = live[band.key] !== undefined ? live[band.key] : values[band.key]
        return typeof v === "number" ? v : 0
    }
    function place(band, value) { return foot - (value - band.min) / (band.max - band.min) * (foot - head) }
    readonly property string look: [bands.map(b => valueOf(b)).join(), width, height, Theme.settings.theme].join("|")
    onLookChanged: curve.requestPaint()

    Canvas {
        id: curve
        anchors.fill: parent
        onPaint: {
            const c = getContext("2d")
            c.reset()
            const list = root.bands
            if (list.length < 2) return
            c.lineWidth = 1
            c.strokeStyle = Theme.line
            for (const share of [0, 0.5, 1]) {
                const y = root.head + (root.foot - root.head) * share
                c.beginPath(); c.moveTo(0, y); c.lineTo(width, y); c.stroke()
            }
            const points = list.map((b, i) => [root.cell * (i + 0.5), root.place(b, root.valueOf(b))])
            points.unshift([0, points[0][1]])
            points.push([width, points[points.length - 1][1]])
            const trace = () => {
                c.beginPath()
                c.moveTo(points[0][0], points[0][1])
                for (let i = 1; i < points.length; i++) {
                    const middle = (points[i - 1][0] + points[i][0]) / 2
                    c.bezierCurveTo(middle, points[i - 1][1], middle, points[i][1], points[i][0], points[i][1])
                }
            }
            trace()
            c.lineTo(width, root.foot); c.lineTo(0, root.foot); c.closePath()
            const fill = c.createLinearGradient(0, root.head, 0, root.foot)
            fill.addColorStop(0, Theme.tint(Theme.accent, 0.4))
            fill.addColorStop(1, Theme.tint(Theme.accent, 0.02))
            c.fillStyle = fill
            c.fill()
            trace()
            c.strokeStyle = Theme.accent
            c.lineWidth = 2.5
            c.stroke()
        }
    }
    Repeater {
        model: root.bands.length
        Item {
            id: band
            required property int index
            readonly property var info: root.bands[index] || ({ key: "", label: "", min: 0, max: 1, step: 1 })
            readonly property real value: root.valueOf(info)
            x: index * root.cell
            width: root.cell
            height: root.height
            activeFocusOnTab: true
            Accessible.role: Accessible.Slider
            Accessible.name: info.label + ", " + value + " " + (info.unit || "")
            function snap(v) { return Math.max(info.min, Math.min(info.max, Math.round((v - info.min) / info.step) * info.step + info.min)) }
            Keys.onUpPressed: root.picked(info.key, snap(value + info.step))
            Keys.onDownPressed: root.picked(info.key, snap(value - info.step))
            Rectangle { x: (parent.width - 4) / 2; y: root.head; width: 4; height: root.foot - root.head; radius: 2; color: Theme.track }
            Rectangle {
                x: (parent.width - width) / 2
                y: root.place(band.info, band.value) - height / 2
                width: 22
                height: 22
                radius: 11
                color: "#ffffff"
                border.width: band.activeFocus || drag.pressed ? 6 : 5
                border.color: band.activeFocus ? Theme.accent2 : Theme.accent
            }
            Txt { anchors.horizontalCenter: parent.horizontalCenter; text: (band.value > 0 ? "+" : "") + band.value; font.family: Theme.mono; font.pixelSize: 13; font.weight: 600; color: Theme.accent }
            Txt { anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom } text: band.info.label; font.pixelSize: 12; color: Theme.dim }
            MouseArea {
                id: drag
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                preventStealing: true
                function move(mouse) {
                    const share = (root.foot - mouse.y) / (root.foot - root.head)
                    root.live = Object.assign({}, root.live, { [band.info.key]: band.snap(band.info.min + share * (band.info.max - band.info.min)) })
                }
                function drop() {
                    const rest = Object.assign({}, root.live)
                    delete rest[band.info.key]
                    root.live = rest
                }
                onPressed: mouse => move(mouse)
                onPositionChanged: mouse => move(mouse)
                onReleased: {
                    root.picked(band.info.key, root.live[band.info.key])
                    drop()
                }
                onCanceled: drop()
            }
        }
    }
}
