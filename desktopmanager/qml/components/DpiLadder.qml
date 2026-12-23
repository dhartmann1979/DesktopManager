import QtQuick
import QtQuick.Layouts
import "facts.js" as Facts

// DPI-Leiter: jede Stufe zeigt mit einer Linie auf ihren Platz auf der Skala, darunter der Regler der gewählten
ColumnLayout {
    id: root
    property var stages: []
    property int stage: 0
    property var range: [100, 26000, 50]
    signal picked(int index)
    signal commit(int dpi)
    readonly property int shown: slide.live
    spacing: 0

    function place(dpi) {   // Mitte des Reglerknopfs bei diesem Wert
        return 10 + Facts.share(dpi, range[0], range[1]) * (width - 20)
    }

    RowLayout {
        Layout.fillWidth: true
        Layout.bottomMargin: 18
        spacing: 12
        Row {
            spacing: 8
            Txt { id: number; text: root.shown; font.family: Theme.mono; font.pixelSize: 44; font.weight: 700; color: Theme.accent }
            Column {
                anchors.baseline: number.baseline
                anchors.baselineOffset: -17
                Txt { text: "DPI"; font.pixelSize: 15; font.weight: 600 }
                Txt { text: "Stufe " + (root.stage + 1) + " von " + root.stages.length; font.pixelSize: 12; color: Theme.dim }
            }
        }
        Item { Layout.fillWidth: true }
        Txt {
            visible: root.width > 620
            text: "1920 Pixel weit = " + (1920 / Math.max(1, root.shown) * 2.54).toLocaleString(Qt.locale("de_DE"), "f", 1) + " cm Handweg"
            color: Theme.dim
            font.pixelSize: 13
        }
        Field {
            Layout.fillWidth: false
            Layout.preferredWidth: 100
            horizontalAlignment: Text.AlignRight
            font.family: Theme.mono
            Accessible.name: "DPI genau eingeben"
            text: slide.live
            validator: IntValidator { bottom: 1; top: 99999 }
            function finish() {
                const dpi = acceptableInput ? slide.snap(Number(text)) : slide.live
                if (dpi !== root.stages[root.stage]) root.commit(dpi)
                text = Qt.binding(() => slide.live)
            }
            onEditingFinished: finish()
            onActiveFocusChanged: if (!activeFocus) finish()
        }
    }

    Item {
        id: steps
        Layout.fillWidth: true
        implicitHeight: 52
        readonly property int gap: 8
        readonly property real cell: (width - (root.stages.length - 1) * gap) / Math.max(1, root.stages.length)
        Repeater {
            model: root.stages.length
            Rectangle {
                id: tile
                required property int index
                readonly property bool on: index === root.stage
                readonly property color tone: Facts.tones[index % 7]
                x: index * (steps.cell + steps.gap)
                width: steps.cell
                height: 52
                radius: Theme.round(14)
                color: Theme.tint(tone, on ? 0.3 : area.containsMouse ? 0.2 : 0.1)
                border.width: on || activeFocus ? 2 : 1
                border.color: activeFocus ? Theme.accent2 : Theme.tint(tone, on ? 1 : 0.4)
                activeFocusOnTab: true
                Accessible.role: Accessible.RadioButton
                Accessible.name: "Stufe " + (index + 1) + ", " + root.stages[index] + " DPI"
                Accessible.checked: on
                Accessible.onPressAction: root.picked(index)
                Keys.onSpacePressed: root.picked(index)
                Behavior on color { ColorAnimation { duration: 140 } }
                Column {
                    anchors.centerIn: parent
                    Txt { anchors.horizontalCenter: parent.horizontalCenter; text: tile.on ? root.shown : root.stages[tile.index] || ""; font.family: Theme.mono; font.pixelSize: 16; font.weight: 700 }
                    Txt { anchors.horizontalCenter: parent.horizontalCenter; text: "Stufe " + (tile.index + 1); font.pixelSize: 11; color: Theme.dim }
                }
                MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.picked(tile.index) }
            }
        }
    }
    Canvas {
        id: wires
        Layout.fillWidth: true
        implicitHeight: 62
        readonly property string look: [root.stages.join(), root.stage, root.shown, root.range.join(), Theme.settings.theme].join("|")
        onLookChanged: requestPaint()
        onWidthChanged: requestPaint()
        onPaint: {
            const c = getContext("2d")
            c.reset()
            const count = root.stages.length
            const order = root.stages.map((_, i) => i).filter(i => i !== root.stage).concat([root.stage])   // die gewählte liegt obenauf
            for (const i of order) {
                if (i >= count) continue
                const on = i === root.stage, tone = Qt.color(Facts.tones[i % 7])
                const from = i * (steps.cell + steps.gap) + steps.cell / 2
                const to = root.place(on ? root.shown : root.stages[i])
                const line = (width, alpha) => {
                    c.strokeStyle = Theme.tint(tone, alpha)
                    c.lineWidth = width
                    c.beginPath()
                    c.moveTo(from, 0)
                    c.bezierCurveTo(from, 34, to, 18, to, 50)
                    c.stroke()
                }
                if (on) line(9, 0.2)
                line(on ? 2.5 : 1.5, on ? 1 : 0.55)
                c.fillStyle = Theme.tint(tone, on ? 1 : 0.75)
                c.beginPath()
                c.arc(to, 53, on ? 6 : 4, 0, Math.PI * 2)
                c.fill()
            }
        }
    }
    Slide {
        id: slide
        logarithmic: true
        Accessible.name: "DPI der Stufe " + (root.stage + 1)
        from: root.range[0]
        to: root.range[1]
        step: root.range[2]
        value: root.stages[root.stage] || root.range[0]
        onCommit: value => root.commit(value)
    }
    Item {
        Layout.fillWidth: true
        implicitHeight: 20
        Repeater {
            model: [50, 100, 200, 400, 800, 1600, 3200, 6400, 12800, 25600].filter(v => v >= root.range[0] && v <= root.range[1])
            Txt {
                required property int modelData
                x: Math.max(0, Math.min(root.width - width, root.place(modelData) - width / 2))
                y: 4
                text: modelData
                font.family: Theme.mono
                font.pixelSize: 11
                color: Theme.dim
            }
        }
    }
}
