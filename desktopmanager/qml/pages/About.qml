import QtQuick
import QtQuick.Layouts
import "../components"

PageArea {
    title: "Info"
    Image {
        Layout.fillWidth: true
        Layout.maximumWidth: 640
        Layout.preferredHeight: Math.min(width, 640) * 0.3
        source: "../../assets/logo-breit.svg"
        sourceSize: Qt.size(1280, 384)
        fillMode: Image.PreserveAspectFit
        horizontalAlignment: Image.AlignLeft
        Accessible.name: "DesktopManager"
    }
    Card {
        icon: "info"
        title: "DesktopManager " + Theme.statics.version
        hint: Theme.statics.system
        Txt { Layout.fillWidth: true; wrapMode: Text.Wrap; text: "Freie Software unter der GPL 3. Unabhängiges Projekt, nicht von den Herstellern der Geräte." }
        Txt { Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.dim; text: "Das Wissen über die Protokolle stammt aus freien Projekten, vor allem rapoo-software-linux, rvt, rapoo-control, Solaar, OpenRazer, rivalcfg und TM-025 Control Center. Alle Quellen stehen in docs/PROTOKOLLE.md." }
        Pill { icon: "refresh"; text: "Geräte neu suchen"; onClicked: backend.rescan() }
    }
    Card {
        icon: "sliders"
        title: "Gefundene Geräte"
        Repeater {
            model: app.devices.length
            RowLayout {
                id: line
                required property int index
                readonly property var dev: app.devices[index]
                Layout.fillWidth: true
                spacing: 14
                Icon { name: Theme.kindIcon(line.dev.kind); color: Theme.accent }
                Txt { Layout.fillWidth: true; text: line.dev.name; font.weight: 600; elide: Text.ElideRight }
                Txt { text: app.links[line.dev.link].label; color: Theme.dim }
                Txt { text: line.dev.usb; font.family: Theme.mono; font.pixelSize: 13; color: Theme.dim }
                Txt { text: line.dev.firmware ? "Firmware " + line.dev.firmware : ""; font.pixelSize: 13; color: Theme.dim }
            }
        }
    }
}
