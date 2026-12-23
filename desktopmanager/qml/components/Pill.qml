import QtQuick

// Knopf in Pillenform
Rectangle {
    id: root
    property string text
    property string icon
    property bool primary: false
    property bool selected: false
    property bool danger: false
    readonly property bool hovered: area.containsMouse
    readonly property color ink: primary ? Theme.accentInk : danger ? Theme.red : selected ? Theme.accentText : Theme.text
    signal clicked

    implicitWidth: row.implicitWidth + (text === "" ? 18 : 28)
    implicitHeight: 34
    radius: Theme.round(height / 2)
    opacity: enabled ? 1 : 0.5
    color: primary ? (hovered ? Theme.accent2 : Theme.accent)
         : danger ? Theme.tint(Theme.red, hovered ? 0.2 : 0.1)
         : selected ? Theme.tint(Theme.accent, hovered ? 0.26 : 0.18)
         : hovered ? Theme.panelStrong : Theme.panel
    border.color: danger ? Theme.tint(Theme.red, 0.5) : selected ? Theme.tint(Theme.accent, 0.6)
                : hovered ? Theme.tint(Theme.accent, 0.45) : Theme.line
    border.width: primary ? 0 : 1
    activeFocusOnTab: true
    scale: area.pressed ? 0.96 : 1
    Behavior on color { ColorAnimation { duration: 120 } }
    Behavior on border.color { ColorAnimation { duration: 120 } }
    Behavior on scale { NumberAnimation { duration: 90; easing.type: Easing.OutCubic } }

    Accessible.role: Accessible.Button
    Accessible.name: text || icon
    Accessible.onPressAction: clicked()
    Keys.onSpacePressed: clicked()
    Keys.onReturnPressed: clicked()

    // Schein unter dem wichtigsten Knopf
    Rectangle {
        z: -1
        visible: root.primary && root.enabled
        anchors { fill: parent; margins: -4 }
        radius: Theme.round(height / 2)
        color: Theme.tint(Theme.accent, root.hovered ? 0.26 : 0.13)
        Behavior on color { ColorAnimation { duration: 160 } }
    }
    // Licht auf der oberen Hälfte, gedrückt ist es weg
    Rectangle {
        visible: !area.pressed
        anchors { fill: parent; margins: 1 }
        radius: Theme.round(height / 2)
        gradient: root.primary && Theme.edgy ? neon : gloss
        Gradient {   // von Eisblau nach Violett wie im Logo
            id: neon
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: Theme.accent }
            GradientStop { position: 1; color: Theme.accent2 }
        }
        Gradient {
            id: gloss
            GradientStop { position: 0; color: root.primary ? Qt.rgba(1, 1, 1, 0.28) : Theme.sheen }
            GradientStop { position: 0.6; color: "#00ffffff" }
        }
    }
    FocusRing { }
    Row {
        id: row
        anchors.centerIn: parent
        spacing: 7
        Icon {
            visible: root.icon !== ""
            anchors.verticalCenter: parent.verticalCenter
            name: root.icon || "info"
            size: 16
            color: root.ink
        }
        Txt {
            visible: root.text !== ""
            anchors.verticalCenter: parent.verticalCenter
            text: root.text
            font.pixelSize: 13
            font.weight: 600
            color: root.ink
        }
    }
    MouseArea {
        id: area
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: root.clicked()
    }
}
