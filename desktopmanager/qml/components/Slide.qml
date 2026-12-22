import QtQuick
import QtQuick.Layouts

// Schieberegler. Meldet seinen Wert schon beim Ziehen, dann ist ``Theme.live`` gesetzt. Beim Loslassen kommt er endgültig.
Item {
    id: root
    property string label
    property string hint
    property real from: 0
    property real to: 100
    property real step: 1
    property real value: 0
    property var format: v => v
    property bool logarithmic: false
    property bool bar: true
    property real live: value
    readonly property bool dragging: area.pressed
    signal commit(real value)

    onValueChanged: if (!dragging) live = value
    onLiveChanged: if (dragging) pace.start()
    Timer {
        id: pace
        interval: 40
        onTriggered: if (root.dragging) { Theme.live = true; root.commit(root.live); Theme.live = false }
    }
    Layout.fillWidth: true
    implicitWidth: 260
    implicitHeight: (label === "" ? 0 : head.implicitHeight + 6) + 24
    opacity: enabled ? 1 : 0.4
    activeFocusOnTab: true
    Accessible.role: Accessible.Slider
    Accessible.name: label

    function snap(v) {
        return Math.max(from, Math.min(to, Math.round((v - from) / step) * step + from))
    }
    function position(v) {
        return logarithmic ? Math.log(v / from) / Math.log(to / from) : (v - from) / (to - from)
    }
    function valueAt(p) {
        p = Math.max(0, Math.min(1, p))
        return snap(logarithmic ? from * Math.pow(to / from, p) : from + p * (to - from))
    }
    function nudge(direction) {
        live = snap(live + direction * step)
        commit(live)
    }
    Keys.onLeftPressed: nudge(-1)
    Keys.onRightPressed: nudge(1)

    RowLayout {
        id: head
        visible: root.label !== ""
        width: parent.width
        Column {
            Layout.fillWidth: true
            Txt { text: root.label; font.weight: 600 }
            Txt { visible: root.hint !== ""; text: root.hint; color: Theme.dim; font.pixelSize: 12; width: parent.width; wrapMode: Text.Wrap }
        }
        Txt { text: root.format(root.live); font.family: Theme.mono; font.weight: 600; color: Theme.accent }
    }
    Item {
        id: track
        anchors.bottom: parent.bottom
        width: parent.width
        height: 24
        readonly property real at: Math.max(0, Math.min(1, root.position(root.live))) * (width - 20)
        Rectangle {
            anchors.verticalCenter: parent.verticalCenter
            width: parent.width
            height: 6
            radius: 3
            color: Theme.track
            Rectangle {
                visible: root.bar
                width: track.at + 10
                height: 6
                radius: 3
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: Theme.tint(Theme.accent, 0.45) }
                    GradientStop { position: 1; color: Theme.accent }
                }
            }
        }
        Rectangle {
            x: track.at
            anchors.verticalCenter: parent.verticalCenter
            width: 20
            height: 20
            radius: 10
            color: "#ffffff"
            border.width: root.activeFocus || area.pressed ? 5 : 4
            border.color: root.activeFocus ? Theme.accent2 : Theme.accent
        }
        MouseArea {
            id: area
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            preventStealing: true
            onPressed: mouse => root.live = root.valueAt((mouse.x - 10) / (width - 20))
            onPositionChanged: mouse => root.live = root.valueAt((mouse.x - 10) / (width - 20))
            onReleased: root.commit(root.live)
            onCanceled: root.live = root.value
        }
    }
}
