import QtQuick
import "facts.js" as Facts

// DPI-Stufen als Treppe, die benutzte leuchtet
Item {
    id: root
    property var stages: []
    property int stage: -1
    property bool interactive: true
    property bool toned: false
    signal picked(int index)
    readonly property real low: Math.min.apply(null, stages) || 1
    readonly property real high: Math.max.apply(null, stages) || 1
    readonly property int gap: 4
    implicitHeight: 58
    implicitWidth: 200

    Repeater {
        model: root.stages.length
        Item {
            id: step
            required property int index
            readonly property int dpi: root.stages[index] || 0
            readonly property bool on: index === root.stage
            readonly property color tone: root.toned ? Facts.tones[index % 7] : Theme.accent
            width: (root.width - (root.stages.length - 1) * root.gap) / root.stages.length
            height: root.height
            x: index * (width + root.gap)
            activeFocusOnTab: root.interactive
            Accessible.role: Accessible.RadioButton
            Accessible.name: dpi + " DPI"
            Accessible.checked: on
            Accessible.onPressAction: root.picked(index)
            Keys.onSpacePressed: root.picked(index)
            Rectangle {
                id: bar
                anchors { left: parent.left; right: parent.right; bottom: number.top; bottomMargin: 4 }
                height: 10 + (root.height - number.height - 15) * (root.high > root.low ? Facts.share(step.dpi, root.low, root.high) : 1)
                radius: Math.min(5, height / 2)
                color: Theme.tint(step.tone, step.on ? 0.95 : area.containsMouse ? 0.5 : 0.26)
                border.width: step.activeFocus ? 2 : 0
                border.color: Theme.accent2
                Behavior on color { ColorAnimation { duration: 140 } }
            }
            Txt {
                id: number
                anchors { bottom: parent.bottom; horizontalCenter: parent.horizontalCenter }
                text: step.dpi
                font.family: Theme.mono
                font.pixelSize: 12
                font.weight: step.on ? 700 : 400
                color: step.on ? Theme.text : Theme.dim
            }
            MouseArea {
                id: area
                anchors.fill: parent
                enabled: root.interactive
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: root.picked(step.index)
            }
        }
    }
}
