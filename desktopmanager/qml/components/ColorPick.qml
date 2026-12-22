import QtQuick
import QtQuick.Layouts

// Farbwahl: Farbfeld, Farbton und fertige Töne
ColumnLayout {
    id: root
    property string value: "#5ac8fa"
    property real hue: 0
    property real sat: 1
    property real val: 1
    readonly property string live: Qt.hsva(hue, sat, val, 1).toString()
    signal picked(string color)
    spacing: 12

    function load() {
        const c = Qt.color(value)
        if (c.hsvHue >= 0) hue = c.hsvHue
        sat = c.hsvSaturation
        val = c.hsvValue
    }
    onLiveChanged: if (plane.pressed || rail.pressed) pace.start()
    Timer {
        id: pace
        interval: 40
        onTriggered: if (plane.pressed || rail.pressed) { Theme.live = true; root.picked(root.live); Theme.live = false }
    }
    onValueChanged: if (!plane.pressed && !rail.pressed) load()
    Component.onCompleted: load()

    Rectangle {
        Layout.fillWidth: true
        Layout.preferredHeight: 130
        radius: 12
        color: Qt.hsva(root.hue, 1, 1, 1)
        border.color: Theme.line
        Rectangle {
            anchors.fill: parent
            radius: 12
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "#ffffff" }
                GradientStop { position: 1; color: "#00ffffff" }
            }
        }
        Rectangle {
            anchors.fill: parent
            radius: 12
            gradient: Gradient {
                GradientStop { position: 0; color: "#00000000" }
                GradientStop { position: 1; color: "#000000" }
            }
        }
        Rectangle {
            x: root.sat * parent.width - 9
            y: (1 - root.val) * parent.height - 9
            width: 18
            height: 18
            radius: 9
            color: root.live
            border.width: 3
            border.color: "#ffffff"
        }
        MouseArea {
            id: plane
            anchors.fill: parent
            preventStealing: true
            function move(mouse) {
                root.sat = Math.max(0, Math.min(1, mouse.x / width))
                root.val = Math.max(0, Math.min(1, 1 - mouse.y / height))
            }
            onPressed: mouse => move(mouse)
            onPositionChanged: mouse => move(mouse)
            onReleased: root.picked(root.live)
        }
    }
    Rectangle {
        Layout.fillWidth: true
        Layout.preferredHeight: 18
        radius: 9
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "#ff0000" }
            GradientStop { position: 0.17; color: "#ffff00" }
            GradientStop { position: 0.33; color: "#00ff00" }
            GradientStop { position: 0.5; color: "#00ffff" }
            GradientStop { position: 0.67; color: "#0000ff" }
            GradientStop { position: 0.83; color: "#ff00ff" }
            GradientStop { position: 1; color: "#ff0000" }
        }
        Rectangle {
            x: root.hue * (parent.width - 18)
            width: 18
            height: 18
            radius: 9
            color: Qt.hsva(root.hue, 1, 1, 1)
            border.width: 3
            border.color: "#ffffff"
        }
        MouseArea {
            id: rail
            anchors.fill: parent
            preventStealing: true
            function move(mouse) { root.hue = Math.max(0, Math.min(0.999, mouse.x / width)) }
            onPressed: mouse => move(mouse)
            onPositionChanged: mouse => move(mouse)
            onReleased: root.picked(root.live)
        }
    }
    Flow {
        Layout.fillWidth: true
        spacing: 8
        Repeater {
            model: ["#ffffff", "#ff453a", "#ff9f0a", "#ffd60a", "#30d158", "#5ac8fa", "#0a84ff", "#5e5ce6", "#bf5af2", "#ff2d78"]
            Rectangle {
                id: swatch
                required property string modelData
                width: 26
                height: 26
                radius: 13
                color: modelData
                border.width: activeFocus || Qt.colorEqual(root.value, modelData) ? 3 : 1
                border.color: activeFocus ? Theme.accent2 : Qt.colorEqual(root.value, modelData) ? Theme.text : Theme.line
                activeFocusOnTab: true
                Keys.onSpacePressed: root.picked(modelData)
                Accessible.role: Accessible.Button
                Accessible.name: "Farbe " + modelData
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.picked(swatch.modelData)
                }
            }
        }
        Field {
            width: 104
            height: 28
            implicitHeight: 28
            text: root.live
            font.family: Theme.mono
            font.pixelSize: 12
            maximumLength: 7
            function finish() {
                const color = (text[0] === "#" ? "" : "#") + text.toLowerCase()
                if (/^#[0-9a-f]{6}$/.test(color) && !Qt.colorEqual(color, root.live)) root.picked(color)
                text = Qt.binding(() => root.live)
            }
            onEditingFinished: finish()
            onActiveFocusChanged: if (!activeFocus) finish()
        }
    }
}
