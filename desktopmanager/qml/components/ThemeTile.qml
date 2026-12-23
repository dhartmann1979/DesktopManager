import QtQuick

// Farbprofil als kleines Fenster in seinen eigenen Farben
Item {
    id: root
    property var look
    property bool on: false
    signal clicked
    implicitWidth: 130
    implicitHeight: 118
    activeFocusOnTab: true
    Accessible.role: Accessible.RadioButton
    Accessible.name: look.name
    Accessible.checked: on
    Accessible.onPressAction: clicked()
    Keys.onSpacePressed: clicked()

    Canvas {
        id: sky
        anchors { left: parent.left; right: parent.right; top: parent.top }
        height: 88
        readonly property string look: root.look.bg + root.look.accent
        onLookChanged: requestPaint()
        onWidthChanged: requestPaint()
        onPaint: {
            const c = getContext("2d"), view = root.look
            c.reset()
            c.beginPath()
            c.roundedRect(1, 1, width - 2, height - 2, 13, 13)
            c.clip()
            c.fillStyle = view.bg
            c.fillRect(0, 0, width, height)
            for (const [x, y, color] of [[0.05, 0.2, view.glow1], [0.98, 0.1, view.glow2], [0.75, 1.05, view.glow3]]) {
                const g = c.createRadialGradient(width * x, height * y, 0, width * x, height * y, width * 0.55)
                g.addColorStop(0, Theme.tint(Qt.color(color), 0.75))
                g.addColorStop(1, Theme.tint(Qt.color(color), 0))
                c.fillStyle = g
                c.fillRect(0, 0, width, height)
            }
            const text = Qt.color(view.text)
            const block = (x, y, w, h, r, color) => { c.fillStyle = color; c.beginPath(); c.roundedRect(x, y, w, h, r, r); c.fill() }
            block(10, 12, width * 0.24, height - 24, 6, view.light ? "rgba(255,255,255,0.75)" : Theme.tint(text, 0.13))
            block(16 + width * 0.24, 12, width * 0.76 - 26, height - 24, 6, view.light ? "rgba(255,255,255,0.75)" : Theme.tint(text, 0.13))
            block(15, 19, width * 0.24 - 10, 7, 3.5, view.accent)
            block(15, 31, width * 0.24 - 14, 4, 2, Theme.tint(text, 0.45))
            block(15, 40, width * 0.24 - 14, 4, 2, Theme.tint(text, 0.45))
            const x = 26 + width * 0.24, w = width * 0.76 - 46
            block(x, 22, w * 0.62, 6, 3, Theme.tint(text, 0.9))
            block(x, 40, w, 5, 2.5, Theme.tint(text, 0.2))
            block(x, 40, w * 0.6, 5, 2.5, view.accent)
            block(x, 54, w * 0.42, 12, 6, view.accent)
        }
    }
    Rectangle {
        anchors.fill: sky
        radius: 14
        color: "transparent"
        border.width: root.on || root.activeFocus ? 3 : area.containsMouse ? 2 : 1
        border.color: root.activeFocus ? Theme.accent2 : root.on ? Theme.accent : Theme.line
    }
    Row {
        anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom }
        spacing: 5
        Icon { visible: root.on; anchors.verticalCenter: parent.verticalCenter; name: "check"; size: 15; stroke: 2.4; color: Theme.accent }
        Txt { text: root.look.name; font.pixelSize: 13; font.weight: root.on ? 600 : 400; color: root.on ? Theme.text : Theme.dim }
    }
    MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.clicked() }
}
