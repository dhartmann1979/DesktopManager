import QtQuick

// Akku-Verlauf der letzten Tage
Item {
    id: root
    property string deviceId
    property int percent: -1
    property var points: []
    property real days: 3
    implicitHeight: 92

    function reload() {
        points = deviceId ? JSON.parse(backend.history(deviceId)) : []
        canvas.requestPaint()
    }
    onDeviceIdChanged: reload()
    onPercentChanged: reload()
    Connections { target: Theme; function onPresetChanged() { canvas.requestPaint() } }

    Canvas {
        id: canvas
        anchors { fill: parent; rightMargin: 34; bottomMargin: 18 }
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            const c = getContext("2d")
            c.reset()
            const now = Date.now() / 1000, start = now - root.days * 86400
            const x = t => Math.max(0, (t - start) / (now - start)) * width
            const y = p => 2 + (height - 4) * (1 - p / 100)
            c.strokeStyle = Theme.line
            c.lineWidth = 1
            for (const p of [0, 50, 100]) {
                c.beginPath(); c.moveTo(0, y(p)); c.lineTo(width, y(p)); c.stroke()
            }
            const inside = root.points.filter(p => p[0] >= start)
            const before = root.points.filter(p => p[0] < start).pop()
            if (before) inside.unshift([start, before[1], before[2]])
            if (!inside.length) return
            inside.push([now, inside[inside.length - 1][1], false])
            c.beginPath()
            c.moveTo(x(inside[0][0]), y(inside[0][1]))
            for (const p of inside) c.lineTo(x(p[0]), y(p[1]))
            c.strokeStyle = Theme.accent
            c.lineWidth = 2
            c.lineJoin = "round"
            c.stroke()
            c.lineTo(width, height); c.lineTo(x(inside[0][0]), height); c.closePath()
            const fill = c.createLinearGradient(0, 0, 0, height)
            fill.addColorStop(0, Theme.tint(Theme.accent, 0.32))
            fill.addColorStop(1, Theme.tint(Theme.accent, 0))
            c.fillStyle = fill
            c.fill()
        }
    }
    Repeater {
        model: [100, 50, 0]
        Txt {
            required property int modelData
            required property int index
            x: root.width - 28
            y: index * (canvas.height - 4) / 2 + 2 - height / 2
            text: modelData
            font.family: Theme.mono
            font.pixelSize: 10
            color: Theme.faint
        }
    }
    Txt { anchors.bottom: parent.bottom; text: "vor " + root.days + " Tagen"; font.pixelSize: 11; color: Theme.faint }
    Txt { anchors { bottom: parent.bottom; right: canvas.right }
          text: "jetzt"; font.pixelSize: 11; color: Theme.faint }
}
