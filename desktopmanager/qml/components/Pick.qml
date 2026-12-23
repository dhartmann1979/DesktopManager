import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Auswahlliste mit Gruppen. ``options``: [{label, value, group}]
Rectangle {
    id: root
    property var options: []
    property var value
    property string fallback: "Bitte wählen"
    readonly property var current: options.find(o => o.value === value)
    signal picked(var value)

    Layout.fillWidth: true
    implicitWidth: 220
    implicitHeight: 38
    radius: 12
    color: Theme.field
    border.color: popup.visible || activeFocus ? Theme.accent : Theme.line
    opacity: enabled ? 1 : 0.4
    activeFocusOnTab: true
    Accessible.role: Accessible.ComboBox
    Accessible.name: current ? current.label : fallback
    Keys.onSpacePressed: popup.open()
    Keys.onReturnPressed: popup.open()

    Txt {
        anchors { left: parent.left; right: arrow.left; margins: 14; verticalCenter: parent.verticalCenter }
        text: root.current ? root.current.label : root.fallback
        elide: Text.ElideRight
    }
    Icon {
        id: arrow
        anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
        name: "down"
        size: 16
        color: Theme.dim
    }
    MouseArea {
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
        onClicked: popup.opened ? popup.close() : popup.open()
    }
    Popup {
        id: popup
        focus: true
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent // sonst öffnet der Klick, der schließt, gleich wieder
        onOpened: {
            list.currentIndex = root.options.findIndex(o => o.value === root.value)
            list.positionViewAtIndex(list.currentIndex, ListView.Contain)
            list.forceActiveFocus()
        }
        function choose(value) {
            close()
            root.picked(value)
        }
        y: root.height + 6
        width: root.width
        height: Math.min(list.contentHeight + 12, 320)
        margins: 8
        padding: 6
        background: Rectangle { color: Theme.popup; radius: 14; border.color: Theme.line }
        contentItem: ListView {
            id: list
            clip: true
            model: root.options
            highlightMoveDuration: 0
            Keys.onSpacePressed: if (currentIndex >= 0) popup.choose(root.options[currentIndex].value)
            Keys.onReturnPressed: if (currentIndex >= 0) popup.choose(root.options[currentIndex].value)
            Keys.onEnterPressed: if (currentIndex >= 0) popup.choose(root.options[currentIndex].value)
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { }
            delegate: Column {
                id: entry
                required property var modelData
                required property int index
                readonly property bool heads: !!modelData.group && (index === 0 || root.options[index - 1].group !== modelData.group)
                width: list.width
                Txt {
                    visible: entry.heads
                    text: entry.modelData.group || ""
                    leftPadding: 10
                    topPadding: 8
                    bottomPadding: 4
                    font.pixelSize: 11
                    font.weight: 600
                    color: Theme.faint
                }
                Rectangle {
                    width: parent.width
                    height: 34
                    radius: 9
                    color: root.value === entry.modelData.value ? Theme.tint(Theme.accent, 0.2) : hover.containsMouse || entry.ListView.isCurrentItem ? Theme.panelStrong : "transparent"
                    Txt {
                        anchors { left: parent.left; right: parent.right; margins: 10; verticalCenter: parent.verticalCenter }
                        text: entry.modelData.label
                        elide: Text.ElideRight
                    }
                    MouseArea {
                        id: hover
                        anchors.fill: parent
                        hoverEnabled: true
                        onClicked: popup.choose(entry.modelData.value)
                    }
                }
            }
        }
    }
}
