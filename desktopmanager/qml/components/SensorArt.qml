import QtQuick

// Kleine Erklärbilder zu den Sensorwerten. ``kind`` wählt das Motiv, ``value`` und ``on`` den Zustand.
Canvas {
    id: root
    property string kind: "lift"
    property real value: 0      // lift: mm, angle: Grad, debounce: ms beim Drücken
    property real second: 0     // debounce: ms beim Loslassen
    property bool on: false
    implicitWidth: 170
    implicitHeight: 104
    readonly property string look: [kind, value, second, on, Theme.settings.theme].join()
    onLookChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()

    onPaint: {
        const c = getContext("2d")
        c.reset()
        c.lineCap = "round"
        c.lineJoin = "round"
        const w = width, h = height, mark = Theme.accent, soft = Theme.tint(Theme.text, 0.55), quiet = Theme.tint(Theme.text, 0.22)
        const line = (points, color, size, dash) => {
            c.strokeStyle = color
            c.lineWidth = size
            c.beginPath()
            if (dash) {   // Strichelung von Hand, setLineDash fehlt in älteren Qt-Versionen
                for (let i = 0; i + 1 < points.length; i++) {
                    const [x1, y1] = points[i], [x2, y2] = points[i + 1], n = Math.max(1, Math.round(Math.hypot(x2 - x1, y2 - y1) / dash))
                    for (let k = 0; k < n; k += 2) {
                        c.moveTo(x1 + (x2 - x1) * k / n, y1 + (y2 - y1) * k / n)
                        c.lineTo(x1 + (x2 - x1) * Math.min(n, k + 1) / n, y1 + (y2 - y1) * Math.min(n, k + 1) / n)
                    }
                }
            } else {
                c.moveTo(points[0][0], points[0][1])
                for (const p of points) c.lineTo(p[0], p[1])
            }
            c.stroke()
        }
        const dot = (x, y, r, color) => { c.fillStyle = color; c.beginPath(); c.arc(x, y, r, 0, Math.PI * 2); c.fill() }
        const wave = (from, to, step, f) => { const p = []; for (let x = from; x <= to; x += step) p.push([x, f(x)]); return p }

        if (kind === "lift") {
            // Maus von der Seite über der Unterlage, der Abstand folgt dem Wert
            const ground = h - 14, gap = 6 + value * 12, y = ground - gap, x = w * 0.42, half = Math.min(56, w * 0.33)
            c.fillStyle = Theme.tint(mark, 0.16)
            c.fillRect(8, y, w - 16, gap)
            line([[8, y], [w - 8, y]], Theme.tint(mark, 0.8), 1.5, 5)
            line([[8, ground], [w - 8, ground]], soft, 4)
            c.fillStyle = mark
            c.beginPath(); c.moveTo(x - 4, y); c.lineTo(x + 4, y); c.lineTo(x + 9, ground - 2); c.lineTo(x - 9, ground - 2); c.fill()
            c.beginPath()
            c.moveTo(x - half, y - 1)
            c.bezierCurveTo(x - half, y - 34, x - half * 0.1, y - 50, x + half * 0.5, y - 26)
            c.bezierCurveTo(x + half * 0.9, y - 18, x + half, y - 12, x + half, y - 1)
            c.closePath()
            c.fillStyle = Theme.light ? "#26314d" : "#2b3754"
            c.fill()
            c.strokeStyle = soft
            c.lineWidth = 1.5
            c.stroke()
            const ax = w - 20
            line([[ax, y + 1], [ax, ground - 3]], Theme.text, 1.6)
            line([[ax - 4, y + 5], [ax, y + 1], [ax + 4, y + 5]], Theme.text, 1.6)
            if (gap > 14) line([[ax - 4, ground - 7], [ax, ground - 3], [ax + 4, ground - 7]], Theme.text, 1.6)
        } else if (kind === "angle") {
            // Maus von oben gedreht, der Zeiger läuft trotzdem gerade
            const x = w / 2, y = h * 0.56
            line([[14, y], [w - 14, y]], quiet, 1.2, 5)
            line([[x, 6], [x, h - 4]], quiet, 1.2, 5)
            c.save()
            c.translate(x, y)
            c.rotate(value * Math.PI / 180)
            c.beginPath()
            c.roundedRect(-19, -34, 38, 68, 18, 20)
            c.fillStyle = Theme.light ? "#26314d" : "#2b3754"
            c.fill()
            c.strokeStyle = value ? mark : soft
            c.lineWidth = 2
            c.stroke()
            line([[0, -33], [0, -8]], "rgba(255,255,255,0.45)", 1.4)
            line([[-18, -8], [18, -8]], "rgba(255,255,255,0.45)", 1.4)
            c.restore()
            if (value) {
                const start = -Math.PI / 2, end = start + value * Math.PI / 180
                c.strokeStyle = mark
                c.lineWidth = 3
                c.beginPath()
                c.arc(x, y, 46, start, end, value < 0)
                c.stroke()
                dot(x + 46 * Math.cos(end), y + 46 * Math.sin(end), 4, mark)
            }
        } else if (kind === "sync") {
            // oben fragt der Rechner, unten liest der Sensor
            const step = (w - 24) / 6, top = h * 0.3, low = h * 0.72, shift = [0.55, 0.2, 0.7, 0.35, 0.6, 0.25, 0.5]
            line([[8, top], [w - 8, top]], quiet, 1.5)
            line([[8, low], [w - 8, low]], quiet, 1.5)
            for (let i = 0; i < 7; i++) {
                const x = 12 + i * step, s = on ? x : Math.max(8, x - shift[i] * step * 0.8)
                line([[s, low], [x, top]], Theme.tint(mark, on ? 0.7 : 0.35), 1.5)
                dot(x, top, 3.5, soft)
                dot(s, low, 4, mark)
            }
        } else if (kind === "snap") {
            const f = x => h * 0.72 - (x - 10) / (w - 20) * h * 0.4 + Math.sin(x * 0.11) * 6 + Math.sin(x * 0.05 + 1) * 4
            line(wave(10, w - 10, 3, f), on ? quiet : mark, on ? 2 : 3)
            if (on) line([[10, h * 0.72], [w - 10, h * 0.32]], mark, 3)
        } else if (kind === "ripple") {
            const f = x => h * 0.5 - Math.sin((x - 10) / (w - 20) * Math.PI * 1.6) * h * 0.24
            line(wave(10, w - 10, 3, x => f(x) + (Math.round(x / 3) % 2 ? 4 : -4) * (0.5 + 0.5 * Math.sin(x))), on ? quiet : mark, on ? 1.4 : 2)
            if (on) line(wave(10, w - 10, 3, f), mark, 3)
        } else if (kind === "glass") {
            // Strahl auf Glas: ohne den Modus geht er hindurch, mit ihm kommt er zurück
            const y = h * 0.6, x = w / 2
            c.fillStyle = Theme.tint(mark, 0.14)
            c.fillRect(12, y, w - 24, 16)
            line([[12, y], [w - 12, y]], soft, 1.6)
            line([[12, y + 16], [w - 12, y + 16]], quiet, 1.6)
            line([[x - 34, 12], [x, y]], mark, 3)
            if (on) {
                line([[x, y], [x + 34, 12]], mark, 3)
                line([[x + 25, 15], [x + 34, 12], [x + 36, 22]], mark, 3)
            } else {
                line([[x, y], [x + 20, h - 6]], Theme.tint(mark, 0.5), 2, 5)
            }
            dot(x, y, 4, mark)
        } else if (kind === "debounce") {
            // Kontakt prellt nach dem Drücken und nach dem Loslassen, das Fenster deckt es ab
            const low = h - 24, high = 16, scale = (w * 0.42 - 12) / 32, a = w * 0.08, b = w * 0.54
            const cover = (x, ms) => {
                const size = Math.max(3, ms * scale)
                c.fillStyle = Theme.tint(mark, 0.24)
                c.fillRect(x, high - 8, size, low - high + 8)
                line([[x + size, high - 8], [x + size, low]], mark, 1.5, 4)
            }
            cover(a, value)
            cover(b, second)
            const k = Math.max(1.5, scale * 0.8)
            line([[2, low], [a, low], [a, high], [a + k, high], [a + k, low], [a + 2 * k, low], [a + 2 * k, high], [b, high], [b, low], [b + k, low],
                  [b + k, high], [b + 2 * k, high], [b + 2 * k, low], [w - 2, low]], Theme.text, 2)
            c.fillStyle = Theme.tint(Theme.text, 0.75)
            c.font = "12px '" + Theme.sans + "'"
            c.fillText("Drücken", a, h - 6)
            c.fillText("Loslassen", b, h - 6)
        }
    }
}
