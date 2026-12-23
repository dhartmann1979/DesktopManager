import QtQuick

// Bühne für ein Gerät: Lichtkegel von oben, Schein dahinter und ein Podest. Wird nur bei Änderungen gemalt.
Canvas {
    id: root
    property color tone: Theme.accent
    property bool lit: true
    property bool beamed: true
    property bool based: true
    property real focusX: width / 2
    property real reach: Math.min(width * 0.5, height * 0.8)
    property real floor: height * 0.86
    property real radius: 18
    readonly property string look: [tone, lit, beamed, based, focusX, reach, floor, Theme.settings.theme].join()
    onLookChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()

    onPaint: {
        const c = getContext("2d")
        c.reset()
        if (width < 20 || height < 20) return
        c.beginPath()
        if (Theme.edgy) {
            const cut = Theme.cut, w = width - 1, h = height - 1
            for (const [x, y] of [[cut, 1], [w, 1], [w, h - cut], [w - cut, h], [1, h], [1, cut]]) c.lineTo(x, y)
            c.closePath()
        } else {
            c.roundedRect(1, 1, width - 2, height - 2, radius, radius)
        }
        c.clip()
        const power = lit ? 1 : 0.3
        const fade = (g, color, alpha) => {
            g.addColorStop(0, Theme.tint(color, alpha * power))
            g.addColorStop(0.45, Theme.tint(color, alpha * 0.4 * power))
            g.addColorStop(1, Theme.tint(color, 0))
            return g
        }
        // Schein hinter dem Gerät
        const middle = height * 0.46
        c.fillStyle = fade(c.createRadialGradient(focusX, middle, 0, focusX, middle, reach), tone, Theme.light ? 0.34 : 0.4)
        c.fillRect(0, 0, width, height)
        // Lichtkegel
        const spot = Theme.light ? tone : Qt.color("#ffffff")
        const cone = c.createLinearGradient(0, 0, 0, floor)
        cone.addColorStop(0, Theme.tint(spot, 0.024 * power))
        cone.addColorStop(1, Theme.tint(spot, 0.001))
        c.fillStyle = cone
        for (let soft = 0; beamed && soft < 6; soft++) {   // mehrere Lagen statt harter Kanten
            const part = 1 - soft * 0.13
            c.beginPath()
            c.moveTo(focusX - reach * 0.22 * part, 0)
            c.lineTo(focusX + reach * 0.22 * part, 0)
            c.lineTo(focusX + reach * 0.78 * part, floor)
            c.lineTo(focusX - reach * 0.78 * part, floor)
            c.fill()
        }
        // Podest
        if (!based) return
        c.save()
        c.translate(focusX, floor)
        c.scale(1, 0.16)
        c.fillStyle = fade(c.createRadialGradient(0, 0, 0, 0, 0, reach * 0.86), tone, 0.75)
        c.beginPath()
        c.arc(0, 0, reach * 0.86, 0, Math.PI * 2)
        c.fill()
        c.restore()
        for (const [size, alpha] of [[0.74, 0.55], [0.86, 0.22]]) {
            c.strokeStyle = Theme.tint(tone, alpha * power)
            c.lineWidth = 1.2
            c.beginPath()
            c.ellipse(focusX - reach * size, floor - reach * size * 0.16, reach * size * 2, reach * size * 0.32)
            c.stroke()
        }
    }
}
