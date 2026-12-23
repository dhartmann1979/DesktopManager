import QtQuick

// Hauptnavigation im Kopf. ``tabs``: [{page, icon, label, dot}], ``dot`` meldet Neues
Rectangle {
    id: root
    property var tabs: []
    readonly property int at: tabs.findIndex(t => t.page === (app.page === "Templates" ? "Studio" : app.page))
    readonly property Item chosen: at >= 0 && at < repeater.count ? repeater.itemAt(at) : null
    property bool settled: false
    readonly property bool tight: app.width < (app.own ? 1240 : 1100)  // dann nennt nur der gewählte Reiter seinen Namen
    implicitWidth: row.implicitWidth + 8
    implicitHeight: 42
    radius: 21
    color: Theme.field
    border.color: Theme.line
    Timer { running: true; interval: 120; onTriggered: root.settled = true }

    Rectangle {
        x: row.x + (root.chosen ? root.chosen.x : 0)
        y: 4
        width: root.chosen ? root.chosen.width : 0
        height: 34
        radius: 17
        opacity: root.chosen ? 1 : 0
        color: Theme.tint(Theme.accent, 0.2)
        border.color: Theme.tint(Theme.accent, 0.6)
        Behavior on x { enabled: root.settled; NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
        Behavior on width { enabled: root.settled; NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
        Behavior on opacity { NumberAnimation { duration: 120 } }
    }
    Row {
        id: row
        anchors.centerIn: parent
        spacing: 2
        Repeater {
            id: repeater
            model: root.tabs.length
            Rectangle {
                id: tab
                required property int index
                readonly property var info: root.tabs[index] || ({ page: "", icon: "info", label: "", dot: false })
                readonly property bool on: root.at === index
                readonly property color ink: on ? Theme.accentText : area.containsMouse ? Theme.text : Theme.dim
                width: inner.implicitWidth + 28
                height: 34
                radius: 17
                color: !on && area.containsMouse ? Theme.panelStrong : "transparent"
                scale: area.pressed ? 0.97 : 1
                activeFocusOnTab: true
                Accessible.role: Accessible.PageTab
                Accessible.name: info.label + (info.dot ? ", Neues da" : "")
                Accessible.onPressAction: app.open(info.page, "")
                Keys.onSpacePressed: app.open(info.page, "")
                Keys.onReturnPressed: app.open(info.page, "")
                Behavior on color { ColorAnimation { duration: 120 } }
                Behavior on scale { NumberAnimation { duration: 90 } }
                FocusRing { }
                Row {
                    id: inner
                    anchors.centerIn: parent
                    spacing: 7
                    Icon { anchors.verticalCenter: parent.verticalCenter; name: tab.info.icon; size: 16; color: tab.ink }
                    Txt { anchors.verticalCenter: parent.verticalCenter; text: tab.info.label; visible: tab.on || !root.tight; font.pixelSize: 13; font.weight: 600; color: tab.ink }
                    Rectangle { visible: !!tab.info.dot; anchors.verticalCenter: parent.verticalCenter; width: 7; height: 7; radius: 4; color: Theme.orange }
                }
                MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: app.open(tab.info.page, "") }
            }
        }
    }
}
