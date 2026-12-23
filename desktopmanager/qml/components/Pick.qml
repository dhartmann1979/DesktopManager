import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Auswahlliste mit Gruppen. ``options``: [{label, value, group}]
Rectangle {
    id: root
    property var options: []
    property var value
    property string fallback: "Bitte wählen"
    readonly property int at: options.findIndex(o => o.value === value)
    readonly property var current: options[at]
    signal picked(var value)

    Layout.fillWidth: true
    implicitWidth: 220
    implicitHeight: 38
    radius: Theme.round(12)
    color: area.containsMouse ? Theme.tint(Theme.field, Theme.light ? 1 : 0.18) : Theme.field
    border.color: popup.visible ? Theme.accent : area.containsMouse ? Theme.tint(Theme.accent, 0.45) : Theme.line
    opacity: enabled ? 1 : 0.5
    activeFocusOnTab: true
    Accessible.role: Accessible.ComboBox
    Accessible.name: current ? current.label : fallback
    Accessible.onPressAction: popup.open()
    Keys.onSpacePressed: popup.open()
    Keys.onReturnPressed: popup.open()
    Keys.onDownPressed: popup.open()
    Behavior on border.color { ColorAnimation { duration: 120 } }

    FocusRing { on: root.activeFocus && !popup.visible }
    Txt {
        anchors { left: parent.left; right: arrow.left; margins: 14; verticalCenter: parent.verticalCenter }
        text: root.current ? root.current.label : root.fallback
        color: root.current ? Theme.text : Theme.dim
        elide: Text.ElideRight
    }
    Icon {
        id: arrow
        anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
        name: "down"
        size: 16
        color: popup.visible ? Theme.accentText : Theme.dim
        rotation: popup.visible ? 180 : 0
        Behavior on rotation { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
    }
    MouseArea {
        id: area
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: popup.visible ? popup.close() : popup.open()
    }
    Popup {
        id: popup
        y: root.height + 6
        width: root.width
        height: Math.min(list.contentHeight + 12, 420)
        margins: 8
        padding: 6
        focus: true
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent // sonst öffnet der Klick, der schließt, gleich wieder
        transformOrigin: Popup.Top
        onAboutToShow: list.currentIndex = root.at
        onOpened: {
            list.positionViewAtIndex(Math.max(0, root.at), ListView.Contain)
            list.forceActiveFocus()
        }
        enter: Transition {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 120 }
            NumberAnimation { property: "scale"; from: 0.97; to: 1; duration: 140; easing.type: Easing.OutCubic }
        }
        exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: 90 } }
        background: Rectangle {
            color: Theme.popup
            radius: Theme.round(16)
            border.color: Theme.line
            Shadow { }
        }
        contentItem: ListView {
            id: list
            focus: true
            clip: true
            model: root.options.length   // die Anzahl: neue Gerätedaten lassen die offene Liste stehen
            boundsBehavior: Flickable.StopAtBounds
            highlightMoveDuration: 0
            ScrollBar.vertical: ScrollThumb { }
            function choose(index) {
                const option = root.options[index]
                popup.close()
                if (option) root.picked(option.value)
            }
            Keys.onReturnPressed: choose(currentIndex)
            Keys.onEnterPressed: choose(currentIndex)
            Keys.onSpacePressed: choose(currentIndex)
            delegate: Column {
                id: entry
                required property int index
                readonly property var option: root.options[index] || ({ label: "" })
                readonly property bool on: root.at === index
                readonly property bool heads: !!option.group && (index === 0 || (root.options[index - 1] || {}).group !== option.group)
                width: list.width
                Txt {
                    visible: entry.heads
                    text: entry.option.group || ""
                    leftPadding: 10
                    topPadding: 10
                    bottomPadding: 4
                    font.pixelSize: 12
                    font.weight: 600
                    color: Theme.faint
                }
                Rectangle {
                    width: parent.width
                    height: 34
                    radius: Theme.round(10)
                    color: entry.on ? Theme.tint(Theme.accent, 0.18) : hover.containsMouse || entry.ListView.isCurrentItem ? Theme.tint(Theme.text, 0.09) : "transparent"
                    border.width: entry.ListView.isCurrentItem ? 1 : 0
                    border.color: Theme.tint(Theme.accent, 0.5)
                    Txt {
                        anchors { left: parent.left; right: tick.left; margins: 10; verticalCenter: parent.verticalCenter }
                        text: entry.option.label
                        font.weight: entry.on ? 600 : 400
                        elide: Text.ElideRight
                    }
                    Icon { id: tick; visible: entry.on; anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter } name: "check"; size: 15; color: Theme.accentText }
                    MouseArea {
                        id: hover
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: list.choose(entry.index)
                    }
                }
            }
        }
    }
}
