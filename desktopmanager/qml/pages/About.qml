import QtQuick
import QtQuick.Layouts
import "../components"

PageArea {
    id: page
    title: "Info"

    // Das Logo auf der Bühne. Seine Schrift ist hell, deshalb bleibt die Fläche in jedem Farbprofil dunkel.
    Rectangle {
        Layout.fillWidth: true
        implicitHeight: 336
        radius: 18
        color: Theme.light ? "#0b1226" : Qt.rgba(0, 0, 0, 0.28)
        border.color: Theme.line
        LightStage { anchors.fill: parent; tone: Theme.light ? "#5ac8fa" : Theme.accent; floor: 236; reach: Math.min(width * 0.4, 340) }
        Image {
            id: logo
            anchors.horizontalCenter: parent.horizontalCenter
            y: 26
            width: Math.min(parent.width - 60, 600)
            height: width * 0.3
            source: "../../assets/logo-breit.svg"
            sourceSize: Qt.size(1200, 360)
            fillMode: Image.PreserveAspectFit
            Accessible.name: "DesktopManager"
        }
        Column {
            anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 20 }
            spacing: 3
            Txt { anchors.horizontalCenter: parent.horizontalCenter; text: "Version " + Theme.statics.version; font.pixelSize: 16; font.weight: 600; color: "#ffffff" }
            Txt { anchors.horizontalCenter: parent.horizontalCenter; text: Theme.statics.system; font.pixelSize: 12; color: "#b8c4dc" }
        }
    }

    Card {
        icon: "chip"
        title: app.devices.length === 0 ? "Kein Gerät gefunden" : app.devices.length === 1 ? "Ein Gerät gefunden" : app.devices.length + " Geräte gefunden"
        extra: Pill { icon: "refresh"; text: "Neu suchen"; onClicked: backend.rescan() }
        ColumnLayout {
            visible: app.devices.length > 0
            Layout.fillWidth: true
            spacing: 0
            Repeater {
                model: app.devices.length
                Item {
                    id: line
                    required property int index
                    readonly property var dev: app.devices[index]
                    Layout.fillWidth: true
                    implicitHeight: 44
                    Rectangle { visible: line.index > 0; width: parent.width; height: 1; color: Theme.line }
                    RowLayout {
                        anchors.fill: parent
                        spacing: 14
                        Icon { name: Theme.kindIcon(line.dev.kind); color: Theme.accent }
                        Txt { Layout.fillWidth: true; text: line.dev.name; font.weight: 600; elide: Text.ElideRight }
                        Icon { name: app.links[line.dev.link].icon; size: 16; color: Theme.dim }
                        Txt { Layout.preferredWidth: 110; text: app.links[line.dev.link].label; font.pixelSize: 13; color: Theme.dim }
                        Txt { Layout.preferredWidth: 80; text: line.dev.usb; font.family: Theme.mono; font.pixelSize: 13; color: Theme.dim }
                        Txt { Layout.preferredWidth: 130; text: line.dev.firmware ? "Firmware " + line.dev.firmware : ""; font.pixelSize: 13; color: Theme.dim; elide: Text.ElideRight }
                    }
                }
            }
        }
    }
    Card {
        icon: "info"
        title: "Freie Software"
        hint: "GPL 3. Unabhängiges Projekt, nicht von den Herstellern der Geräte."
        Txt { Layout.fillWidth: true; text: "Das Wissen über die Protokolle stammt aus freien Projekten, vor allem:"; wrapMode: Text.Wrap }
        Flow {
            Layout.fillWidth: true
            spacing: 8
            Repeater {
                model: ["rapoo-software-linux", "rvt", "rapoo-control", "Solaar", "OpenRazer", "rivalcfg", "TM-025 Control Center"]
                Fact { required property string modelData; text: modelData }
            }
        }
        Txt { Layout.fillWidth: true; text: "Alle Quellen stehen in docs/PROTOKOLLE.md."; color: Theme.dim; font.pixelSize: 13; wrapMode: Text.Wrap }
    }
}
