import QtQuick
import QtQuick.Layouts
import "../components"

PageArea {
    id: page
    title: "Über"

    // Wer dahinter steckt. Bild und Schrift sind für dunklen Grund gemacht, deshalb bleibt die Fläche in jedem Design dunkel.
    Rectangle {
        Layout.fillWidth: true
        implicitHeight: 340
        radius: Theme.round(18)
        color: "#04051a"
        border.color: Theme.line
        clip: true
        Image {
            id: portrait
            x: 1; y: 1
            width: height
            height: parent.height - 2
            source: "../../assets/tafkardarso.webp"
            sourceSize: Qt.size(720, 720)
            fillMode: Image.PreserveAspectFit
            smooth: true
            Accessible.role: Accessible.Graphic
            Accessible.name: "Logo von Tafkardarso"
        }
        Rectangle {   // das Bild läuft in die Fläche aus
            anchors { right: portrait.right; top: portrait.top; bottom: portrait.bottom }
            width: 90
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "#0004051a" }
                GradientStop { position: 1; color: "#04051a" }
            }
        }
        Column {
            anchors { left: portrait.right; leftMargin: 26; right: parent.right; rightMargin: 26; verticalCenter: parent.verticalCenter }
            spacing: 10
            Image {
                width: Math.min(parent.width, 520)
                height: width * 0.3
                source: Theme.brand + "logo-breit.svg"
                sourceSize: Qt.size(1200, 360)
                fillMode: Image.PreserveAspectFit
                Accessible.name: "DesktopManager"
            }
            Txt { text: "Eine Software von Tafkardarso"; font.pixelSize: 20; font.family: "Exo 2"; font.italic: true; font.weight: 700; color: "#ffffff" }
            Txt { width: parent.width; text: "Version " + Theme.statics.version + " für " + (Theme.statics.windows ? "Windows" : "Linux") + ". Ein Programm für alle Mäuse, Tastaturen und Headsets, egal von welcher Marke."; color: "#c6d2ec"; wrapMode: Text.Wrap }
            Txt { width: parent.width; text: Theme.statics.system; font.pixelSize: 12; color: "#95a3c6"; elide: Text.ElideRight }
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
