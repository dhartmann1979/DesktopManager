import QtQuick
import QtQuick.Layouts
import "facts.js" as Facts

// Kleine Kachel für die übrigen Geräte. Ein Klick holt das Gerät auf die Bühne.
Glass {
    id: root
    property var dev
    readonly property int dpi: Facts.dpi(dev)
    readonly property string rate: Facts.rate(dev)
    readonly property bool awake: dev.access && dev.online
    readonly property bool lightOff: dev.caps.switch ? !!dev.settings.dark : !!dev.settings.lighting && dev.settings.lighting.source === "app" && dev.settings.lighting.effect === "off"
    signal chosen
    signal open
    Layout.fillWidth: true
    implicitHeight: 142
    active: area.containsMouse
    activeFocusOnTab: true
    border.color: activeFocus ? Theme.accent2 : active ? Theme.tint(Theme.accent, 0.6) : Theme.line
    Accessible.role: Accessible.Button
    Accessible.name: dev.name + " groß zeigen"
    Accessible.onPressAction: chosen()
    Keys.onSpacePressed: chosen()

    MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.chosen() }
    LightStage {
        anchors.fill: parent
        tone: root.dev.kind === "keyboard" ? Theme.accent : art.glow
        lit: root.awake
        focusX: 62
        reach: 66
        floor: root.dev.kind === "mouse" ? 122 : 112
    }
    DeviceArt {
        id: art
        x: 12
        anchors.verticalCenter: parent.verticalCenter
        width: 100
        height: root.dev.kind === "mouse" ? 120 : 100
        dev: root.dev
        opacity: root.awake ? 1 : 0.5
    }
    ColumnLayout {
        anchors { left: art.right; leftMargin: 14; right: parent.right; rightMargin: 14; top: parent.top; topMargin: 14; bottom: parent.bottom; bottomMargin: 12 }
        spacing: 3
        Txt { Layout.fillWidth: true; text: root.dev.name; font.pixelSize: 15; font.weight: 600; elide: Text.ElideRight }
        Row {
            spacing: 6
            Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 8; height: 8; radius: 4; color: !root.dev.access ? Theme.red : root.dev.online ? Theme.green : Theme.faint }
            Txt { text: app.status(root.dev); font.pixelSize: 12; color: Theme.dim }
        }
        Item { Layout.fillHeight: true }
        Txt {
            Layout.fillWidth: true
            text: root.dpi ? root.dpi + " DPI" + (root.rate ? " · " + root.rate : "") : root.rate || Facts.light(root.dev) || app.links[root.dev.link].label
            font.family: root.dpi || root.rate ? Theme.mono : Theme.sans
            font.pixelSize: 12
            color: Theme.dim
            elide: Text.ElideRight
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: 6
            Icon { visible: !!root.dev.battery && root.dev.battery.charging; name: "bolt"; size: 16; color: Theme.accent }
            Txt {
                visible: !!root.dev.battery
                text: root.dev.battery ? root.dev.battery.percent + " %" : ""
                font.pixelSize: 17
                font.weight: 600
            }
            Rectangle {
                visible: !!root.dev.battery
                Layout.fillWidth: true
                Layout.minimumWidth: 20
                implicitHeight: 6
                radius: 3
                color: Theme.track
                Rectangle {
                    width: root.dev.battery ? Math.max(6, parent.width * root.dev.battery.percent / 100) : 0
                    height: 6
                    radius: 3
                    color: root.dev.battery ? Theme.battery(root.dev.battery.percent, root.dev.battery.charging) : "transparent"
                }
            }
            Txt { visible: !root.dev.battery; Layout.fillWidth: true; text: "Kein Akkustand"; font.pixelSize: 12; color: Theme.dim; elide: Text.ElideRight }
            Pill {
                visible: !!root.dev.caps.switch || (root.dev.caps.effects || []).indexOf("off") >= 0
                icon: "light"
                selected: !root.lightOff
                Accessible.name: root.lightOff ? "Licht einschalten" : "Licht ausschalten"
                onClicked: backend.toggleLight(root.dev.id)
            }
            Pill { visible: root.dev.configurable; icon: "sliders"; Accessible.name: root.dev.name + " einstellen"; onClicked: root.open() }
        }
    }
}
