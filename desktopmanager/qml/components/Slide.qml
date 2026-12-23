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
    opacity: enabled ? 1 : 0.5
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
        Txt { text: root.format(root.live); font.family: Theme.mono; font.weight: 600; color: Theme.accentText }
    }
    Item {
        id: track
        anchors.bottom: parent.bottom
        width: parent.width
        height: 24
        readonly property real at: Math.max(0, Math.min(1, root.position(root.live))) * (width - 20)
        // Regler mit Nullpunkt in der Mitte füllen von dort aus, alle anderen von links
        readonly property bool centered: !root.logarithmic && root.from < 0 && root.to > 0
        readonly property real zero: centered ? root.position(0) * (width - 20) + 10 : 0
        Rectangle {
            anchors.verticalCenter: parent.verticalCenter
            width: parent.width
            height: 8
            radius: 4
            color: Theme.track
            border.color: Theme.line
            Rectangle {
                visible: root.bar || track.centered
                x: Math.min(track.zero, track.at + 10)
                width: Math.abs(track.at + 10 - track.zero)
                height: 8
                radius: 4
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: track.centered ? Theme.accent : Theme.tint(Theme.accent, 0.4) }
                    GradientStop { position: 1; color: Theme.accent }
                }
            }
            Rectangle {
                visible: track.centered
                x: track.zero - 1
                y: -4
                width: 2
                height: 16
                radius: 1
                color: Theme.faint
            }
        }
        // Hof um den Griff: Maus, Ziehen und Tastatur
        Rectangle {
            x: track.at + 10 - width / 2
            anchors.verticalCenter: parent.verticalCenter
            width: root.dragging || root.activeFocus ? 34 : area.containsMouse ? 28 : 20
            height: width
            radius: width / 2
            color: Theme.tint(Theme.accent, 0.24)
            border.width: root.activeFocus ? 2 : 0
            border.color: Theme.accent2
            Behavior on width { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
        }
        Rectangle {
            x: track.at - 1
            anchors.verticalCenter: parent.verticalCenter
            anchors.verticalCenterOffset: 1.5
            width: 22
            height: 22
            radius: Theme.round(11)
            color: Qt.rgba(0, 0, 0, Theme.light ? 0.12 : 0.35)
        }
        Rectangle {
            x: track.at
            anchors.verticalCenter: parent.verticalCenter
            width: 20
            height: 20
            radius: Theme.round(10)
            border.color: Qt.rgba(0, 0, 0, 0.12)
            color: "#ffffff"
            Rectangle { anchors.centerIn: parent; width: root.dragging ? 10 : 8; height: width; radius: width / 2; color: Theme.accent }
        }
        MouseArea {
            id: area
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            preventStealing: true
            onPressed: mouse => root.live = root.valueAt((mouse.x - 10) / (width - 20))
            onPositionChanged: mouse => { if (pressed) root.live = root.valueAt((mouse.x - 10) / (width - 20)) }
            onReleased: root.commit(root.live)
            onCanceled: root.live = root.value
        }
    }
}
