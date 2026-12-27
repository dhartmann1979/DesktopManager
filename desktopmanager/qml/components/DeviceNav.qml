import QtQuick
import "facts.js" as Facts

// Geräte mit Akku und Zustand, beim gewählten darunter seine Seiten
Glass {
    id: root
    property real maxHeight: 600
    height: Math.min(maxHeight, column.implicitHeight + 16)
    visible: app.devices.length > 0

    Scroller {
        id: view
        anchors { fill: parent; margins: 1 }
        contentHeight: column.implicitHeight + 14
        Connections { target: app; function onDeviceIdChanged() { view.rebuilt(); Qt.callLater(column.follow) } }
        Column {
            id: column
            x: 7
            y: 7
            width: view.width - 14
            spacing: 2
            // Das gewählte Gerät mit seinen Seiten bleibt in einer langen Liste zu sehen
            function follow() {
                const group = children.find(c => c.chosen)
                if (group) view.reveal(group)
            }
            Repeater {
                model: app.devices.length
                Rectangle {
                    id: group
                    required property int index
                    readonly property var dev: app.devices[index]
                    readonly property bool chosen: app.deviceId === dev.id
                    // Nur das gewählte Gerät ist aufgeklappt, das hält die Liste kurz
                    readonly property bool open: app.devices.length === 1 || chosen
                    readonly property var pages: app.menuOf(dev)
                    readonly property bool usable: !open && pages.length > 0
                    readonly property var battery: dev.battery
                    width: column.width
                    onHeightChanged: if (chosen) Qt.callLater(column.follow)
                    height: head.height + (open && pages.length ? pages.length * 36 + 6 : 0)
                    radius: Theme.round(13)
                    color: chosen ? Theme.tint(Theme.accent, Theme.light ? 0.08 : 0.07) : "transparent"

                    Rectangle {
                        id: head
                        width: parent.width
                        height: 52
                        radius: Theme.round(13)
                        color: group.usable && headArea.containsMouse ? Theme.panelStrong : "transparent"
                        activeFocusOnTab: group.usable || activeFocus
                        Accessible.role: Accessible.Button
                        Accessible.name: group.dev.name + ", " + app.status(group.dev) + (group.battery ? ", Akku " + Facts.charge(group.battery) : "")
                        Keys.onSpacePressed: if (group.usable) app.open(group.pages[0].page, group.dev.id)
                        Keys.onReturnPressed: if (group.usable) app.open(group.pages[0].page, group.dev.id)
                        Behavior on color { ColorAnimation { duration: 120 } }
                        FocusRing { anchors.margins: 0; corner: 10 }
                        MouseArea {
                            id: headArea
                            anchors.fill: parent
                            enabled: group.usable
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: app.open(group.pages[0].page, group.dev.id)
                        }
                        BatteryBadge {
                            id: badge
                            x: 9
                            anchors.verticalCenter: parent.verticalCenter
                            icon: Theme.kindIcon(group.dev.kind)
                            percent: group.battery ? group.battery.percent : -1
                            charging: !!group.battery && group.battery.charging
                            online: group.dev.online && group.dev.access
                        }
                        Txt {
                            id: name
                            anchors { left: badge.right; leftMargin: 11; right: parent.right; rightMargin: 10 }
                            y: 8
                            text: group.dev.name
                            font.pixelSize: 13
                            font.weight: 600
                            elide: Text.ElideRight
                        }
                        Txt {
                            anchors { left: name.left; top: name.bottom; topMargin: 1; right: level.left; rightMargin: 8 }
                            text: app.status(group.dev, true)
                            font.pixelSize: 12
                            elide: Text.ElideRight
                            color: !group.dev.access ? Theme.red : group.dev.error ? Theme.orange : Theme.dim
                        }
                        Txt {
                            id: level
                            anchors { right: name.right; top: name.bottom; topMargin: 1 }
                            text: Facts.charge(group.battery)
                            font.pixelSize: 12
                            font.weight: 600
                            color: group.battery && group.dev.online ? Theme.battery(group.battery.percent, group.battery.charging) : Theme.dim
                        }
                    }
                    // Führungslinie vom Gerät zu seinen Seiten
                    Rectangle {
                        visible: group.open && group.pages.length > 0
                        x: 26
                        y: head.height
                        width: 2
                        height: group.pages.length * 36 - 2
                        radius: 1
                        color: Theme.track
                    }
                    Repeater {
                        model: group.open ? group.pages.length : 0
                        Rectangle {
                            id: item
                            required property int index
                            readonly property var info: group.pages[index] || ({ page: "", icon: "info", label: "" })
                            readonly property bool on: group.chosen && (app.page === info.page || app.areaOf(app.page, group.dev).some(p => p.page === info.page))
                            x: 38
                            y: head.height + index * 36
                            width: group.width - 44
                            height: 34
                            radius: Theme.round(10)
                            color: on ? Theme.tint(Theme.accent, 0.2) : area.containsMouse ? Theme.panelStrong : "transparent"
                            NumberAnimation on opacity { from: 0; to: 1; duration: 200; easing.type: Easing.OutCubic }
                            activeFocusOnTab: true
                            Accessible.role: Accessible.PageTab
                            Accessible.name: info.label
                            Accessible.onPressAction: app.open(info.page, group.dev.id)
                            Keys.onSpacePressed: app.open(info.page, group.dev.id)
                            Keys.onReturnPressed: app.open(info.page, group.dev.id)
                            Behavior on color { ColorAnimation { duration: 120 } }
                            FocusRing { anchors.margins: 0; corner: 7 }
                            Rectangle { visible: item.on; x: -12; y: 6; width: 2; height: parent.height - 12; radius: 1; color: Theme.accent }
                            Icon { id: itemIcon; x: 10; anchors.verticalCenter: parent.verticalCenter; size: 16; name: item.info.icon; color: item.on ? Theme.accentText : Theme.dim }
                            Txt {
                                anchors { left: itemIcon.right; leftMargin: 10; right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter }
                                text: item.info.label
                                elide: Text.ElideRight
                                font.pixelSize: 13
                                font.weight: item.on ? 600 : 400
                                color: item.on || area.containsMouse ? Theme.text : Theme.dim
                            }
                            MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: app.open(item.info.page, group.dev.id) }
                        }
                    }
                }
            }
        }
    }
}
