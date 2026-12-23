import QtQuick
import "facts.js" as Facts

// Lichteffekt zum Anklicken, der Streifen oben deutet ihn an
Rectangle {
    id: root
    property string effect: "static"
    property color tone: Theme.accent
    property bool selected: false
    readonly property var info: Facts.effects[effect] || ["", "light"]
    signal clicked
    implicitWidth: 116
    implicitHeight: 74
    radius: Theme.round(14)
    color: selected ? Theme.tint(Theme.accent, 0.18) : area.containsMouse ? Theme.panelStrong : Theme.panel
    border.width: selected || activeFocus ? 2 : 1
    border.color: activeFocus ? Theme.accent2 : selected ? Theme.accent : Theme.line
    activeFocusOnTab: true
    Accessible.role: Accessible.RadioButton
    Accessible.name: info[0]
    Accessible.checked: selected
    Accessible.onPressAction: clicked()
    Keys.onSpacePressed: clicked()
    Keys.onReturnPressed: clicked()

    Canvas {
        id: strip
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 10 }
        height: 22
        readonly property string look: [root.effect, root.tone, Theme.settings.theme].join()
        onLookChanged: requestPaint()
        onWidthChanged: requestPaint()
        onPaint: {
            const c = getContext("2d")
            c.reset()
            const cells = 9, gap = 3, w = (width - (cells - 1) * gap) / cells, middle = 4
            for (let i = 0; i < cells; i++) {
                let color = root.tone, alpha = 1
                switch (root.effect) {
                case "keys": color = Qt.hsva((i * 0.37) % 1, 0.7, 1, 1); break
                case "wave": color = Qt.hsva(i / cells, 0.75, 1, 1); break
                case "cycle": color = Qt.hsva(i / cells * 0.25 + 0.5, 0.75, 1, 1); break
                case "breathe": alpha = 0.15 + 0.85 * Math.sin(Math.PI * (i + 0.5) / cells); break
                case "ripple": alpha = [1, 0.15, 0.7, 0.15, 0.35][Math.abs(i - middle)]; break
                case "reactive": alpha = i === 2 || i === 6 ? 1 : 0.15; break
                case "starlight": alpha = [0.15, 0.9, 0.15, 0.4, 0.15, 0.15, 1, 0.15, 0.5][i]; break
                case "off": color = Theme.text; alpha = 0.14; break
                }
                c.fillStyle = Theme.tint(color, alpha)
                c.beginPath()
                c.roundedRect(i * (w + gap), 0, w, height, 3, 3)
                c.fill()
                c.strokeStyle = Theme.tint(Theme.text, 0.2)   // dunkle Farben bleiben erkennbar
                c.lineWidth = 1
                c.stroke()
            }
        }
    }
    Row {
        anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 10 }
        spacing: 6
        Icon { anchors.verticalCenter: parent.verticalCenter; name: root.info[1]; size: 15; color: root.selected ? Theme.accent : Theme.dim }
        Txt { anchors.verticalCenter: parent.verticalCenter; text: root.info[0]; font.pixelSize: 13; font.weight: 600 }
    }
    MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.clicked() }
}
