import QtQuick

// Gerendertes Gerät aus tools/geraete3d.py. Leuchten seine Lichter, färbt eine Maske sie in der Farbe des Geräts.
Item {
    id: root
    property string shape: "chip"
    property color glow: Theme.accent
    property bool lit: false
    // Beim Gerätewechsel kommt der neue Name kurz vor der neuen Zeichnung an
    readonly property bool known: ["headset", "headphones", "mousemat", "touchpad", "keypad", "chip"].indexOf(shape) >= 0
    readonly property string file: "../../assets/devices/" + (known ? shape : "chip")

    // Schein hinter dem Gerät, nur bei Farb- oder Größenwechsel gemalt
    Canvas {
        anchors.centerIn: parent
        width: root.width * 1.24
        height: root.height * 1.16
        property color tone: root.glow
        onToneChanged: requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            const c = getContext("2d")
            c.reset()
            c.translate(width / 2, height / 2)
            c.scale(width / 2, height / 2)
            const g = c.createRadialGradient(0, 0, 0.1, 0, 0, 1)
            g.addColorStop(0, Theme.tint(tone, Theme.light ? 0.42 : 0.36))
            g.addColorStop(0.55, Theme.tint(tone, 0.13))
            g.addColorStop(1, Theme.tint(tone, 0))
            c.fillStyle = g
            c.fillRect(-1, -1, 2, 2)
        }
    }
    Image {
        anchors.fill: parent
        source: root.file + ".png"
        sourceSize: Qt.size(600, 600)
        smooth: true
        mipmap: true
    }
    Loader {
        anchors.fill: parent
        active: root.lit && root.known && root.shape !== "headphones"
        sourceComponent: Canvas {
            readonly property url mask: root.file + "-licht.png"
            property color tone: root.glow
            onToneChanged: requestPaint()
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()
            onMaskChanged: if (available) loadImage(mask)
            onAvailableChanged: if (available) loadImage(mask)
            onImageLoaded: requestPaint()
            onPaint: {
                const c = getContext("2d")
                c.reset()
                if (!isImageLoaded(mask)) return
                // Kleine Bilder aus mehreren versetzten Lagen mitteln, sonst franst der schmale Streifen aus
                const n = Math.max(1, Math.min(4, Math.round(600 / width)))
                const part = 601 - n
                const edge = (n - 1) / 2 * width / 600
                c.globalCompositeOperation = "lighter"
                c.globalAlpha = Math.ceil(255 / (n * n)) / 255  // sonst rundet jede Lage ab und das Licht wird matt
                for (let i = 0; i < n * n; i++)
                    c.drawImage(mask, i % n, Math.floor(i / n), part, part, edge, edge, part * width / 600, part * height / 600)
                c.globalAlpha = 1
                c.globalCompositeOperation = "source-in"
                c.fillStyle = tone
                c.fillRect(0, 0, width, height)
            }
        }
    }
}
