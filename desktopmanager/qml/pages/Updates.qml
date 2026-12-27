import QtQuick
import QtQuick.Layouts
import "../components"

PageArea {
    id: page
    title: "Updates"
    readonly property var info: JSON.parse(updates.json)
    readonly property var own: info.app
    readonly property var fw: info.firmware
    // Was ansteht, zuerst
    readonly property var due: fw.rows.filter(r => r.state === "update")
    readonly property var rest: fw.rows.filter(r => r.state !== "update")
    Component.onCompleted: updates.checkFirmware(false)

    Glass {
        id: self
        readonly property bool news: !!page.own.ready || !!page.own.new
        Layout.fillWidth: true
        implicitHeight: appBody.implicitHeight + 44
        border.color: news ? Theme.tint(Theme.accent, 0.6) : Theme.line
        LightStage { anchors.fill: parent; focusX: 70; reach: 190; beamed: false; based: false; lit: self.news || !page.own.state }
        ColumnLayout {
            id: appBody
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 22 }
            spacing: 18
            RowLayout {
                Layout.fillWidth: true
                spacing: 20
                Image { source: Theme.brand + "desktopmanager.svg"; sourceSize: Qt.size(192, 192); Layout.preferredWidth: 96; Layout.preferredHeight: 96 }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    Txt { text: "DesktopManager"; color: Theme.dim }
                    Row {
                        spacing: 12
                        Txt { id: version; text: page.own.version; font.family: Theme.mono; font.pixelSize: 32; font.weight: 700 }
                        Icon { visible: self.news; anchors.verticalCenter: version.verticalCenter; name: "right"; size: 22; color: Theme.accent }
                        Txt { visible: self.news; text: page.own.ready || page.own.new; font.family: Theme.mono; font.pixelSize: 32; font.weight: 700; color: Theme.accent }
                    }
                    Txt {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        color: Theme.dim
                        font.pixelSize: 13
                        text: page.own.state === "checking" ? "Suche nach einer neuen Version …"
                        : page.own.state === "loading" ? "Version " + page.own.new + " wird geladen und geprüft …"
                        : page.own.ready ? "Version " + page.own.ready + " ist bereit. Sie gilt nach einem Neustart der App."
                        : page.own.new && page.own.kind === "source" ? "Version " + page.own.new + " ist da. Die App läuft aus dem Quellordner: Hol sie dort mit git pull und starte neu."
                        : page.own.new && page.own.kind === "system" ? "Version " + page.own.new + " ist da. Sie kommt über die Paketverwaltung deines Systems."
                        : page.own.new ? "Version " + page.own.new + " ist da."
                        : page.own.checked ? "Du hast die neueste Version." : "Neue Versionen kommen von GitHub."
                    }
                }
                Pill { visible: !!page.own.ready; primary: true; icon: "refresh"; text: "Jetzt neu starten"; enabled: !page.fw.flashing; onClicked: updates.restart() }
                Pill { visible: !page.own.ready && !!page.own.new && page.own.kind === "installed"; primary: true; icon: "download"; text: "Laden"; enabled: !page.own.state; onClicked: updates.loadApp() }
                Pill { visible: !page.own.ready; icon: "refresh"; text: "Suchen"; enabled: !page.own.state; onClicked: updates.checkApp() }
            }
            Txt { visible: !!page.own.notes; Layout.fillWidth: true; wrapMode: Text.Wrap; textFormat: Text.MarkdownText; color: Theme.dim; font.pixelSize: 13; text: page.own.notes }
            Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.line }
            RowLayout {
                Layout.fillWidth: true
                Txt { Layout.fillWidth: true; text: "Neue Versionen"; font.weight: 600 }
                Segments {
                    options: [{ label: "Selbst einspielen", value: "auto" }, { label: "Nur melden", value: "notify" }, { label: "Aus", value: "off" }]
                    value: Theme.settings.updates
                    onPicked: value => backend.setApp("updates", JSON.stringify(value))
                }
            }
        }
    }
    RescueCard { id: first; visible: !!info.show && !!info.waiting }   // ein hängendes Gerät zuerst
    Card {
        icon: "chip"
        title: "Firmware"
        hint: page.fw.available ? "Updates kommen vom Linux Vendor Firmware Service und sind vom Hersteller signiert."
                                : Theme.statics.windows ? "Firmware spielst du unter Windows mit dem Programm des Herstellers ein. DesktopManager zeigt dir hier, was dein Gerät meldet."
                                : "Für Updates fehlt der Dienst fwupd. Installiere das Paket „fwupd“ und starte die App neu."
        extra: Pill {
            visible: page.fw.available
            icon: "refresh"
            text: page.fw.searching ? "Suche …" : "Nach Updates suchen"
            enabled: !page.fw.searching && !page.fw.flashing
            onClicked: updates.checkFirmware(true)
        }
        Rectangle {
            visible: !!page.fw.flashing || page.fw.result.failed
            Layout.fillWidth: true
            implicitHeight: warning.implicitHeight + 24
            radius: Theme.round(14)
            color: Theme.tint(Theme.orange, 0.14)
            border.color: Theme.tint(Theme.orange, 0.5)
            Txt {
                id: warning
                anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 14 }
                wrapMode: Text.Wrap
                text: page.fw.flashing ? "Das Update läuft. Zieh keinen Empfänger ab, lass das Gerät an und schalte den Rechner nicht aus. Die Geräte dieses Herstellers sind so lange nicht erreichbar."
                                       : page.fw.result.text
            }
        }
        Txt { visible: page.fw.rows.length === 0; color: Theme.dim; text: "Kein Gerät gefunden" }
        Repeater {
            model: page.due.length
            FirmwareRow {
                required property int index
                row: page.due[index] || ({})
                fw: page.fw
            }
        }
        ColumnLayout {
            visible: page.rest.length > 0
            Layout.fillWidth: true
            spacing: 0
            Repeater {
                model: page.rest.length
                FirmwareRow {
                    required property int index
                    row: page.rest[index] || ({})
                    fw: page.fw
                    Rectangle { visible: parent.index > 0 || page.due.length === 0; width: parent.width; height: 1; color: Theme.line }
                }
            }
        }
    }
    RescueCard { id: writer; visible: !!info.show && !info.waiting }
    DepotCard {
        onRescueWanted: {
            const card = first.visible ? first : writer
            card.point()
            page.contentY = Math.max(0, Math.min(page.contentHeight - page.height, card.y - 12))
        }
    }
}
