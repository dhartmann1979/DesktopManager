import QtQuick

// Auswahl als zusammenhängende Pillen. ``options``: [{label, value, dot}], ``dot`` meldet Neues
Rectangle {
    id: root
    property var options: []
    property var value
    property bool mono: false
    readonly property int at: options.findIndex(o => o.value === value)
    readonly property Item chosen: at >= 0 && at < repeater.count ? repeater.itemAt(at) : null
    property bool settled: false   // erst danach gleitet die Markierung, sonst käme sie beim Öffnen angeflogen
    signal picked(var value)

    implicitWidth: row.implicitWidth + 8
    implicitHeight: 38
    radius: Theme.round(19)
    color: Theme.field
    border.color: Theme.line
    opacity: enabled ? 1 : 0.5
    Timer { running: true; interval: 80; onTriggered: root.settled = true }

    Rectangle {
        id: mark
        visible: !!root.chosen
        x: row.x + (root.chosen ? root.chosen.x : 0)
        y: 4
        width: root.chosen ? root.chosen.width : 0
        height: root.height - 8
        radius: Theme.round(height / 2)
        color: Theme.accent
        Behavior on x { enabled: root.settled; NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
        Behavior on width { enabled: root.settled; NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
        Rectangle {
            z: -1
            anchors { fill: parent; margins: -2 }
            radius: Theme.round(height / 2)
            color: Theme.tint(Theme.accent, 0.22)
        }
        Rectangle {
            anchors.fill: parent
            radius: Theme.round(height / 2)
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0.26) }
                GradientStop { position: 0.6; color: "#00ffffff" }
            }
        }
    }
    Row {
        id: row
        anchors.centerIn: parent
        spacing: 2
        Repeater {
            id: repeater
            // Nach der Anzahl, damit Tastaturfokus und Markierung neue Gerätedaten überstehen
            model: root.options.length
            Rectangle {
                id: segment
                required property int index
                readonly property var entry: root.options[index] || ({ label: "" })
                readonly property bool on: root.at === index
                width: label.implicitWidth + 26
                height: 30
                radius: Theme.round(15)
                color: !on && area.containsMouse ? Theme.panelStrong : "transparent"
                scale: area.pressed ? 0.96 : 1
                activeFocusOnTab: true
                Accessible.role: Accessible.RadioButton
                Accessible.name: entry.label
                Accessible.checked: on
                Accessible.onPressAction: root.picked(entry.value)
                Keys.onSpacePressed: root.picked(entry.value)
                Keys.onReturnPressed: root.picked(entry.value)
                Keys.onLeftPressed: if (index > 0) repeater.itemAt(index - 1).forceActiveFocus()
                Keys.onRightPressed: if (index < repeater.count - 1) repeater.itemAt(index + 1).forceActiveFocus()
                Behavior on color { ColorAnimation { duration: 120 } }
                Behavior on scale { NumberAnimation { duration: 90 } }
                FocusRing { }
                Txt {
                    id: label
                    anchors.centerIn: parent
                    text: segment.entry.label
                    font.family: root.mono ? Theme.mono : Theme.sans
                    font.pixelSize: 13
                    font.weight: 600
                    color: segment.on ? Theme.accentInk : area.containsMouse ? Theme.text : Theme.dim
                }
                Rectangle { visible: !!segment.entry.dot; x: parent.width - 11; y: 6; width: 7; height: 7; radius: 4; color: Theme.orange }
                MouseArea {
                    id: area
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.picked(segment.entry.value)
                }
            }
        }
    }
}
