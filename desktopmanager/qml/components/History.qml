import QtQuick

// Akku-Verlauf der letzten Tage. Die Zeitachse beginnt beim ersten Messwert, frühestens vor ``days`` Tagen.
Item {
    id: root
    property string deviceId
    property int percent: -1
    property var points: []
    property real days: 3
    property var line: []     // [Zeit, Prozent, lädt] im gezeigten Bereich
    property real start: 0
    property real end: 1
    property var ticks: []    // [{at, label}]
    implicitHeight: 92

    function across(t) { return (t - start) / (end - start) * canvas.width }
    function down(p) { return 4 + (canvas.height - 8) * (1 - p / 100) }
    function clock(t) { return Qt.formatTime(new Date(t * 1000), "HH:mm") }
    function weekday(t) { return ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"][new Date(t * 1000).getDay()] }

    function reload() {
        points = deviceId ? JSON.parse(backend.history(deviceId)) : []
        const now = Date.now() / 1000, first = now - days * 86400
        const inside = points.filter(p => p[0] >= first)
        const before = points.filter(p => p[0] < first).pop()
        if (before) inside.unshift([first, before[1], before[2]])
        end = now
        start = inside.length ? Math.min(inside[0][0], now - 600) : first
        if (inside.length) inside.push([now, inside[inside.length - 1][1], inside[inside.length - 1][2]])
        line = inside
        // Marken zu runden Uhrzeiten, bei langen Zeiträumen je Mitternacht der Wochentag
        const hours = (end - start) / 3600
        const step = hours > 30 ? 24 : hours > 12 ? 6 : hours > 5 ? 2 : hours > 1.5 ? 1 : 0.25
        const list = []
        const day = new Date(start * 1000)
        day.setHours(0, 0, 0, 0)
        for (let i = 1; i < 200; i++) {
            const t = step === 24 ? new Date(day.getFullYear(), day.getMonth(), day.getDate() + i).getTime() / 1000 : day.getTime() / 1000 + i * step * 3600
            if (t >= end) break
            if (t > start) list.push({ at: t, label: step === 24 ? weekday(t) : clock(t) })
        }
        ticks = list
        canvas.requestPaint()
    }
    onDeviceIdChanged: reload()
    onPercentChanged: reload()
    onVisibleChanged: if (visible) reload()
    Connections { target: Theme; function onPresetChanged() { canvas.requestPaint() } }

    Canvas {
        id: canvas
        anchors { fill: parent; rightMargin: 42; bottomMargin: 20 }
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            const c = getContext("2d")
            c.reset()
            c.lineWidth = 1
            for (const p of [0, 50, 100]) {
                const y = Math.round(root.down(p)) + 0.5
                c.strokeStyle = p ? Theme.track : Theme.tint(Theme.text, 0.3)
                c.beginPath(); c.moveTo(0, y); c.lineTo(width, y); c.stroke()
            }
            const line = root.line
            if (line.length < 2) return
            const x = root.across, y = root.down
            // Ladezeiten als Band
            c.fillStyle = Theme.tint(Theme.accent, 0.13)
            for (let i = 0; i < line.length - 1; i++)
                if (line[i][2]) c.fillRect(x(line[i][0]), y(100), x(line[i + 1][0]) - x(line[i][0]), y(0) - y(100))
            const trace = () => {
                c.beginPath()
                c.moveTo(x(line[0][0]), y(line[0][1]))
                for (const p of line) c.lineTo(x(p[0]), y(p[1]))
            }
            trace()
            c.lineTo(width, y(0)); c.lineTo(x(line[0][0]), y(0)); c.closePath()
            const fill = c.createLinearGradient(0, y(100), 0, y(0))
            fill.addColorStop(0, Theme.tint(Theme.accent, 0.34))
            fill.addColorStop(1, Theme.tint(Theme.accent, 0.02))
            c.fillStyle = fill
            c.fill()
            c.lineJoin = "round"
            c.lineCap = "round"
            trace()
            c.strokeStyle = Theme.tint(Theme.accent, 0.2)
            c.lineWidth = 6
            c.stroke()
            trace()
            c.strokeStyle = Theme.accent
            c.lineWidth = 2.25
            c.stroke()
        }
    }
    // Wertachse
    Repeater {
        model: [100, 50, 0]
        Txt {
            required property int modelData
            x: canvas.width + 9
            y: root.down(modelData) - height / 2
            text: modelData + (modelData === 100 ? " %" : "")
            font.pixelSize: 11
            color: Theme.faint
        }
    }
    // Zeitachse
    Repeater {
        model: root.ticks.length
        Item {
            id: tick
            required property int index
            readonly property var info: root.ticks[index] || ({ at: 0, label: "" })
            x: root.across(info.at)
            y: canvas.height - 4
            visible: x > 12 && x < canvas.width - 62
            Rectangle { width: 1; height: 5; color: Theme.faint }
            Txt { x: -width / 2; y: 6; text: tick.info.label; font.pixelSize: 11; color: Theme.faint }
        }
    }
    Txt { x: canvas.width - width; y: canvas.height + 2; visible: root.line.length > 0; text: "jetzt"; font.pixelSize: 11; color: Theme.faint }
    Txt { anchors.centerIn: canvas; visible: root.line.length === 0; text: "Der Verlauf entsteht mit den ersten Messwerten"; font.pixelSize: 12; color: Theme.dim }

    // Jetziger Stand
    Rectangle {
        visible: root.line.length > 0 && !area.containsMouse
        x: canvas.width - 5
        y: root.line.length ? root.down(root.line[root.line.length - 1][1]) - 5 : 0
        width: 10
        height: 10
        radius: 5
        color: Theme.accent
        border.width: 2
        border.color: Theme.light ? "#ffffff" : Theme.bg
    }
    // Ablesen mit der Maus
    MouseArea {
        id: area
        anchors.fill: canvas
        hoverEnabled: true
        acceptedButtons: Qt.NoButton
        readonly property var hit: {
            if (!containsMouse || !root.line.length) return null
            const t = root.start + mouseX / width * (root.end - root.start)
            return root.line.reduce((best, p) => Math.abs(p[0] - t) < Math.abs(best[0] - t) ? p : best)
        }
        Rectangle { visible: !!area.hit; x: area.hit ? root.across(area.hit[0]) : 0; y: 4; width: 1; height: parent.height - 8; color: Theme.dim }
        Rectangle {
            visible: !!area.hit
            x: area.hit ? root.across(area.hit[0]) - 5 : 0
            y: area.hit ? root.down(area.hit[1]) - 5 : 0
            width: 10; height: 10; radius: 5
            color: Theme.accent
            border.width: 2
            border.color: "#ffffff"
        }
        Rectangle {
            visible: !!area.hit
            x: area.hit ? Math.max(0, Math.min(parent.width - width, root.across(area.hit[0]) - width / 2)) : 0
            y: area.hit && area.hit[1] > 55 ? parent.height - height - 8 : 6
            width: reading.implicitWidth + 20
            height: 26
            radius: 9
            color: Theme.popup
            border.color: Theme.line
            Txt {
                id: reading
                anchors.centerIn: parent
                font.pixelSize: 12
                font.weight: 600
                text: area.hit ? root.weekday(area.hit[0]) + " " + root.clock(area.hit[0]) + "  ·  " + area.hit[1] + " %" + (area.hit[2] ? ", lädt" : "") : ""
            }
        }
    }
}
