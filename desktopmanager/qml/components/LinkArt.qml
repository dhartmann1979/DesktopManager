import QtQuick

// Gerät und Rechner, dazwischen der Weg: Kabel als Linie, Funk und Bluetooth als Wellen
Item {
    id: root
    property string kind: "mouse"
    property string link: "radio"
    property bool online: true
    implicitWidth: 340
    implicitHeight: 124
    readonly property color tone: online ? Theme.accent : Theme.faint

    component Badge: Rectangle {
        property alias symbol: sign.name
        width: 84
        height: 84
        radius: 26
        color: Theme.tint(root.tone, 0.14)
        border.color: Theme.tint(root.tone, 0.55)
        border.width: 1.5
        Icon { id: sign; anchors.centerIn: parent; size: 40; stroke: 1.5; color: root.online ? Theme.text : Theme.dim }
    }
    Badge { id: left; anchors.verticalCenter: parent.verticalCenter; symbol: Theme.kindIcon(root.kind) }
    Badge { id: right; anchors { right: parent.right; verticalCenter: parent.verticalCenter } symbol: "display" }

    Canvas {
        anchors { left: left.right; right: right.left; top: parent.top; bottom: parent.bottom; margins: 6 }
        readonly property string look: [root.link, root.online, Theme.settings.theme].join()
        onLookChanged: requestPaint()
        onWidthChanged: requestPaint()
        onPaint: {
            const c = getContext("2d")
            c.reset()
            c.lineCap = "round"
            const y = height / 2, w = width
            if (root.link === "cable") {
                c.strokeStyle = Theme.tint(root.tone, 0.25)
                c.lineWidth = 9
                for (let k = 0; k < 2; k++) {
                    c.beginPath()
                    c.moveTo(4, y)
                    c.bezierCurveTo(w * 0.35, y + 34, w * 0.65, y - 34, w - 4, y)
                    c.stroke()
                    c.strokeStyle = root.tone
                    c.lineWidth = 3
                }
                return
            }
            // Bögen laufen vom Gerät zum Rechner und werden schwächer
            const count = Math.max(3, Math.floor((w - 20) / 17))
            for (let i = 0; i < count; i++) {
                c.strokeStyle = Theme.tint(root.tone, 0.95 - 0.7 * i / count)
                c.lineWidth = 3
                c.beginPath()
                c.arc(-6, y, 20 + i * (w - 26) / count, -0.42, 0.42)
                c.stroke()
            }
        }
    }
    Rectangle {
        anchors.centerIn: parent
        width: 36
        height: 36
        radius: 18
        color: Theme.popup
        border.color: Theme.tint(root.tone, 0.6)
        Icon { anchors.centerIn: parent; name: root.online ? app.links[root.link].icon : "moon"; size: 19; color: root.online ? Theme.accent : Theme.dim }
    }
}
