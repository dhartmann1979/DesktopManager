import QtQuick

// Klangbild als Kachel mit kleiner Kurve. ``points``: [[Frequenz, Dezibel], …]
Glass {
    id: root
    property string name
    property string icon: "levels"
    property var points: []
    property bool current: false
    property bool removable: false
    signal apply
    signal remove
    active: current
    implicitWidth: 170
    implicitHeight: 104
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: "Klangbild " + name + (current ? ", gewählt" : "")
    Accessible.onPressAction: apply()
    Keys.onSpacePressed: apply()
    Keys.onReturnPressed: apply()
    scale: area.pressed ? 0.98 : 1
    Behavior on scale { NumberAnimation { duration: 90 } }
    FocusRing { corner: 16 }

    MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.apply() }
    Canvas {
        id: mini
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 14 }
        height: 40
        readonly property string look: [JSON.stringify(root.points), width, root.current, area.containsMouse, Theme.settings.theme].join("|")
        onLookChanged: requestPaint()
        onPaint: {
            const c = getContext("2d")
            c.reset()
            const y = v => height / 2 - Math.max(-8, Math.min(8, v)) / 8 * (height / 2 - 3)
            c.lineWidth = 1
            c.strokeStyle = Theme.line
            c.beginPath(); c.moveTo(0, height / 2); c.lineTo(width, height / 2); c.stroke()
            const list = root.points.length > 1 ? root.points : [[31, 0], [16000, 0]]
            const low = Math.log(list[0][0]), span = Math.log(list[list.length - 1][0]) - low
            const spots = list.map(([hz, gain], i) => [(span > 0 ? (Math.log(hz) - low) / span : i / (list.length - 1)) * width, y(gain)])
            c.beginPath()
            c.moveTo(spots[0][0], spots[0][1])
            for (let i = 1; i < spots.length; i++) {
                const middle = (spots[i - 1][0] + spots[i][0]) / 2
                c.bezierCurveTo(middle, spots[i - 1][1], middle, spots[i][1], spots[i][0], spots[i][1])
            }
            c.strokeStyle = root.current || area.containsMouse ? Theme.accent : Theme.tint(Theme.accent, 0.6)
            c.lineWidth = 2.5
            c.stroke()
        }
    }
    Icon { id: symbol; x: 14; y: 13; name: root.icon; size: 16; color: root.current ? Theme.accentText : Theme.dim }
    Txt {
        anchors { left: symbol.right; leftMargin: 8; right: parent.right; rightMargin: root.removable ? 48 : 12; verticalCenter: symbol.verticalCenter }
        text: root.name
        font.pixelSize: 14
        font.weight: 600
        elide: Text.ElideRight
    }
    Pill {
        id: trash
        property bool armed: false
        visible: root.removable
        anchors { right: parent.right; top: parent.top; margins: 6 }
        implicitHeight: 28
        icon: "trash"
        text: armed ? "Löschen?" : ""
        danger: true
        Accessible.name: "Klangbild " + root.name + " löschen"
        onClicked: armed ? root.remove() : armed = true
        Timer { running: trash.armed; interval: 4000; onTriggered: trash.armed = false }
    }
}
