import QtQuick

// Abtastrate als Bild: dieselbe Bewegung über 8 ms, jeder Punkt ist eine Meldung
Item {
    id: root
    property int hz: 1000
    readonly property int count: Math.max(1, Math.round(hz * 0.008))
    implicitHeight: 96
    implicitWidth: 260

    Canvas {
        id: canvas
        anchors { fill: parent; bottomMargin: 24 }
        readonly property string look: root.hz + Theme.settings.theme
        onLookChanged: requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            const c = getContext("2d")
            c.reset()
            const w = width - 12, h = height
            const y = t => h * (0.42 - 0.3 * Math.sin(t * Math.PI * 1.9 - 0.7) * (0.55 + 0.45 * t))
            c.strokeStyle = Theme.line
            c.lineWidth = 1
            c.beginPath(); c.moveTo(0, h - 0.5); c.lineTo(width, h - 0.5); c.stroke()
            // echte Bewegung
            c.strokeStyle = Theme.tint(Theme.accent, 0.3)
            c.lineWidth = 6
            c.lineCap = "round"
            c.beginPath()
            for (let i = 0; i <= 80; i++) c.lineTo(6 + w * i / 80, y(i / 80))
            c.stroke()
            // was der Rechner davon sieht
            const step = 1 / root.count, dot = root.count > 40 ? 2 : root.count > 10 ? 2.8 : 4
            const stem = c.createLinearGradient(0, 0, 0, h)
            stem.addColorStop(0, Theme.tint(Theme.accent, 0.8))
            stem.addColorStop(1, Theme.tint(Theme.accent, 0.1))
            c.strokeStyle = stem
            c.lineWidth = root.count > 40 ? 1.2 : 2
            for (let i = 0; i <= root.count; i++) {
                const x = 6 + w * i * step
                c.beginPath(); c.moveTo(x, y(i * step)); c.lineTo(x, h); c.stroke()
            }
            c.fillStyle = Theme.text
            for (let i = 0; i <= root.count; i++) {
                c.beginPath(); c.arc(6 + w * i * step, y(i * step), dot, 0, Math.PI * 2); c.fill()
            }
        }
    }
    Txt { anchors { left: parent.left; bottom: parent.bottom } text: "In 8 ms: " + (root.count === 1 ? "1 Meldung" : root.count + " Meldungen"); font.pixelSize: 12; color: Theme.dim }
    Txt { anchors { right: parent.right; bottom: parent.bottom } text: "alle " + String(1000 / root.hz).replace(".", ",") + " ms"; font.family: Theme.mono; font.pixelSize: 12; color: Theme.dim }
}
