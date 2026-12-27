import QtQuick
import QtQuick.Layouts
import "facts.js" as Facts

// Das Gerät auf der Bühne: groß links, daneben Akku, DPI und die schnellen Griffe
Glass {
    id: root
    property var dev
    readonly property var set: dev.settings
    readonly property var stages: Facts.stages(dev)
    readonly property int dpi: Facts.dpi(dev)
    readonly property bool plate: dev.kind === "keyboard"
    readonly property bool awake: dev.access && dev.online
    readonly property bool lightOff: dev.caps.switch ? !!set.dark : !!set.lighting && set.lighting.source === "app" && set.lighting.effect === "off"
    readonly property real stageWidth: width * (plate ? 0.44 : 0.34)
    signal open
    Layout.fillWidth: true
    implicitHeight: Math.max(plate || !dev.battery ? 300 : 360, info.implicitHeight + 48)

    LightStage {
        anchors.fill: parent
        radius: root.radius
        tone: root.plate ? Theme.accent : art.glow
        lit: root.awake
        focusX: root.stageWidth / 2 + 8
        reach: Math.min(root.stageWidth * 0.57, root.height * 0.62)
        floor: root.height / 2 + (root.plate ? art.width * 0.24 : Math.min(158, art.height * 0.6) * 0.86)
    }
    DeviceArt {
        id: art
        x: 24
        y: 20
        width: root.stageWidth - 32
        height: root.height - 40
        dev: root.dev
        opacity: root.awake ? 1 : 0.5
    }
    Rectangle {
        visible: !root.awake
        anchors.centerIn: art
        width: 56
        height: 56
        radius: Theme.round(28)
        color: Theme.popup
        border.color: root.dev.access ? Theme.line : Theme.tint(Theme.orange, 0.7)
        Icon { anchors.centerIn: parent; name: root.dev.access ? "moon" : "lock"; size: 26; color: root.dev.access ? Theme.accent : Theme.orange }
    }

    ColumnLayout {
        id: info
        anchors { left: art.right; leftMargin: 20; right: parent.right; rightMargin: 24; verticalCenter: parent.verticalCenter }
        spacing: 16

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 10
            Txt { Layout.fillWidth: true; text: root.dev.name; font.pixelSize: 28; font.family: Theme.display; font.italic: Theme.edgy; font.weight: Theme.bold; elide: Text.ElideRight }
            DeviceFacts { Layout.fillWidth: true; dev: root.dev }
            Txt { Layout.fillWidth: true; visible: root.dev.error !== ""; text: root.dev.error; color: Theme.dim; font.pixelSize: 13; wrapMode: Text.Wrap }
        }

        RowLayout {
            visible: !!root.dev.battery
            Layout.fillWidth: true
            spacing: 20
            BatteryRing {
                Layout.preferredWidth: 124
                Layout.preferredHeight: 124
                percent: root.dev.battery ? root.dev.battery.percent : -1
                level: root.dev.battery && root.dev.battery.level || ""
                charging: !!root.dev.battery && root.dev.battery.charging
                online: root.dev.online
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 6
                Txt {
                    Layout.fillWidth: true
                    text: !root.dev.battery ? "" : root.dev.battery.charging ? app.cable(root.dev.battery) || (root.dev.battery.full ? "Voll, am Ladekabel" : "Akku lädt") : root.dev.battery.full ? "Akku voll"
                        : !root.dev.online ? "Zuletzt gemeldeter Stand"
                        : [app.remaining(root.dev), app.cable(root.dev.battery)].filter(t => t).join(" · ") || "Akku"
                    font.weight: 600
                    elide: Text.ElideRight
                }
                History {
                    visible: !(root.dev.battery && root.dev.battery.level)
                    Layout.fillWidth: true
                    Layout.preferredHeight: 92
                    deviceId: root.dev.id
                    percent: root.dev.battery ? root.dev.battery.percent : -1
                }
            }
        }

        RowLayout {
            visible: root.dpi > 0
            Layout.fillWidth: true
            spacing: 20
            Column {
                Layout.preferredWidth: 124
                Row {
                    spacing: 5
                    Txt { id: number; text: root.dpi; font.family: Theme.mono; font.pixelSize: 30; font.weight: 700; color: Theme.accent }
                    Txt { anchors.baseline: number.baseline; text: "DPI"; font.pixelSize: 13; color: Theme.dim }
                }
                Txt { visible: root.stages.length > 0; text: "Stufe " + (root.set.stage + 1) + " von " + root.stages.length; font.pixelSize: 12; color: Theme.dim }
            }
            DpiSteps {
                visible: root.stages.length > 1
                Layout.fillWidth: true
                Layout.maximumWidth: 520
                stages: root.stages
                stage: root.set.stage ?? -1
                onPicked: index => backend.set(root.dev.id, "stage", JSON.stringify(index))
            }
            Item { Layout.fillWidth: true; visible: root.stages.length < 2 }
        }

        Flow {
            visible: root.dev.configurable
            Layout.fillWidth: true
            spacing: 8
            Pill { text: "Einstellen"; icon: "sliders"; primary: true; onClicked: root.open() }
            Pill {
                visible: !!root.dev.caps.switch || (root.dev.caps.effects || []).indexOf("off") >= 0
                icon: "light"
                text: root.lightOff ? "Licht einschalten" : "Licht ausschalten"
                onClicked: backend.toggleLight(root.dev.id)
            }
        }
    }
}
