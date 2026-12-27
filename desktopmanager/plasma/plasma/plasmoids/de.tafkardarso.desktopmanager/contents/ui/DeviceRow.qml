import QtQuick
import QtQuick.Layouts
import org.kde.plasma.components as Components
import org.kde.kirigami as Kirigami

// One device: battery always, its controls after a click
ColumnLayout {
    id: row
    required property int index
    property var device
    property var board
    readonly property bool unfolded: !!device && board.open === device.id
    readonly property var battery: device ? device.battery : null
    spacing: 0
    opacity: device && device.online ? 1 : 0.65

    Components.ItemDelegate {
        Layout.fillWidth: true
        highlighted: row.unfolded
        onClicked: row.board.open = row.unfolded ? "" : row.device.id
        Accessible.name: row.device ? row.device.name + (row.battery ? ", " + (row.battery.level || row.battery.percent + " %") : "") : ""
        contentItem: RowLayout {
            spacing: Kirigami.Units.largeSpacing
            Kirigami.Icon { source: row.board.icon(row.device ? row.device.kind : ""); implicitWidth: Kirigami.Units.iconSizes.smallMedium; implicitHeight: implicitWidth }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 0
                Components.Label { Layout.fillWidth: true; text: row.device ? row.device.name : ""; elide: Text.ElideRight; textFormat: Text.PlainText }
                Components.Label { Layout.fillWidth: true; text: row.device ? row.board.describe(row.device) : ""; visible: text !== ""; elide: Text.ElideRight; opacity: 0.72; font: Kirigami.Theme.smallFont; textFormat: Text.PlainText }
            }
            Rectangle {
                visible: !!row.battery
                implicitWidth: Kirigami.Units.gridUnit * 2.6
                implicitHeight: 6
                radius: 2
                color: Qt.alpha(Kirigami.Theme.textColor, 0.18)
                Rectangle {
                    width: Math.max(4, parent.width * (row.battery ? row.battery.percent : 0) / 100)
                    height: parent.height
                    radius: parent.radius
                    color: row.battery ? row.board.levelColor(row.battery) : "transparent"
                }
            }
            Components.Label {
                visible: !!row.battery
                Layout.minimumWidth: Kirigami.Units.gridUnit * 2.2
                horizontalAlignment: Text.AlignRight
                font.features: ({ "tnum": 1 })
                text: row.battery ? (row.battery.level || row.battery.percent + " %") : ""
            }
        }
    }

    Loader {
        Layout.fillWidth: true
        Layout.leftMargin: Kirigami.Units.gridUnit * 2.4
        Layout.rightMargin: Kirigami.Units.largeSpacing
        Layout.topMargin: active ? Kirigami.Units.smallSpacing : 0
        Layout.bottomMargin: active ? Kirigami.Units.largeSpacing : 0
        active: row.unfolded
        visible: active
        sourceComponent: ColumnLayout {
            spacing: Kirigami.Units.smallSpacing
            RowLayout {
                Layout.fillWidth: true
                visible: stages.count > 1
                spacing: 2
                Repeater {
                    id: stages
                    model: row.device ? row.device.stages.length : 0
                    Components.Button {
                        required property int index
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1
                        text: row.device ? row.device.stages[index] || "" : ""
                        checked: !!row.device && row.device.stage === index
                        Accessible.name: text + " DPI"
                        onClicked: row.board.call("SetStage", [row.device.id, index])
                    }
                }
            }
            Components.Switch {
                visible: !!row.device && row.device.light !== null
                text: row.board.say("Lighting", "Beleuchtung")
                checked: !!row.device && !!row.device.light
                onToggled: {
                    row.board.call("SetLight", [row.device.id, checked])
                    checked = Qt.binding(() => !!row.device && !!row.device.light)
                }
            }
            RowLayout {
                visible: !!row.device && !!row.device.brightness
                Kirigami.Icon { source: "brightness-high"; implicitWidth: Kirigami.Units.iconSizes.small; implicitHeight: implicitWidth }
                Components.Slider {
                    id: slider
                    Layout.fillWidth: true
                    Accessible.name: row.board.say("Brightness", "Helligkeit")
                    from: row.device && row.device.brightness ? row.device.brightness.min : 0
                    to: row.device && row.device.brightness ? row.device.brightness.max : 1
                    onMoved: row.board.call("SetBrightness", [row.device.id, Math.round(value), pressed])
                    onPressedChanged: if (!pressed) row.board.call("SetBrightness", [row.device.id, Math.round(value), false])
                    Binding on value { when: !slider.pressed; value: row.device && row.device.brightness ? row.device.brightness.value : 0; restoreMode: Binding.RestoreNone }
                }
            }
            Components.Button {
                icon.name: "configure"
                text: row.board.say("All settings", "Alle Einstellungen")
                onClicked: row.board.call("Open", [row.device.id])
            }
        }
    }
}
