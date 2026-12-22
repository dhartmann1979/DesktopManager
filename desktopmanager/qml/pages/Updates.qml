import QtQuick
import QtQuick.Layouts
import "../components"

PageArea {
    id: page
    title: "Updates"
    readonly property var info: JSON.parse(updates.json)
    readonly property var own: info.app
    readonly property var fw: info.firmware
    readonly property var colors: ({ update: Theme.accent, current: Theme.green, blocked: Theme.orange, unknown: Theme.dim, elsewhere: Theme.dim })
    readonly property var marks: ({ update: "Update da", current: "Aktuell", blocked: "Gesperrt", unknown: "Noch nicht geprüft", elsewhere: "Beim Hersteller" })
    property string armed: "" // fwupd-Kennung, damit die Rückfrage nicht auf ein nachrückendes Gerät übergeht
    Component.onCompleted: updates.checkFirmware(false)

    Card {
        icon: "download"
        title: "DesktopManager " + page.own.version
        hint: page.own.state === "checking" ? "Suche nach einer neuen Version …"
            : page.own.state === "loading" ? "Version " + page.own.new + " wird geladen und geprüft …"
            : page.own.ready ? "Version " + page.own.ready + " ist bereit. Sie gilt nach einem Neustart der App."
            : page.own.new && page.own.kind === "source" ? "Version " + page.own.new + " ist da. Die App läuft aus dem Quellordner: Hol sie dort mit git pull und starte neu."
            : page.own.new && page.own.kind === "system" ? "Version " + page.own.new + " ist da. Sie kommt über die Paketverwaltung deines Systems."
            : page.own.new ? "Version " + page.own.new + " ist da."
            : page.own.checked ? "Du hast die neueste Version." : "Neue Versionen kommen von GitHub."
        extra: [
            Pill { visible: !!page.own.ready; primary: true; icon: "refresh"; text: "Jetzt neu starten"; enabled: !page.fw.flashing; onClicked: updates.restart() },
            Pill { visible: !page.own.ready && !!page.own.new && page.own.kind === "installed"; primary: true; icon: "download"; text: "Laden"; enabled: !page.own.state; onClicked: updates.loadApp() },
            Pill { visible: !page.own.ready; icon: "refresh"; text: "Suchen"; enabled: !page.own.state; onClicked: updates.checkApp() }
        ]
        Txt { visible: !!page.own.notes; Layout.fillWidth: true; wrapMode: Text.Wrap; textFormat: Text.MarkdownText; color: Theme.dim; font.pixelSize: 13; text: page.own.notes }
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
    Card {
        icon: "chip"
        title: "Firmware"
        hint: page.fw.available ? "Updates kommen vom Linux Vendor Firmware Service und sind vom Hersteller signiert."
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
            radius: 14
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
            model: page.fw.rows.length
            Rectangle {
                id: entry
                required property int index
                readonly property var row: page.fw.rows[index] || ({})
                readonly property bool armed: page.armed !== "" && page.armed === row.fwupd
                Layout.fillWidth: true
                implicitHeight: body.implicitHeight + 28
                radius: 16
                color: Theme.panel
                border.color: row.state === "update" ? Theme.tint(Theme.accent, 0.6) : Theme.line
                RowLayout {
                    id: body
                    anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 16 }
                    spacing: 14
                    Icon { name: entry.row.receiver ? "dongle" : Theme.kindIcon(entry.row.kind); size: 24; color: Theme.accent }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 10
                            Txt { Layout.fillWidth: true; text: entry.row.name || ""; font.weight: 600; elide: Text.ElideRight }
                        }
                        Txt { Layout.fillWidth: true; text: entry.armed ? "Akku geladen? Während des Updates darf nichts abgezogen werden." : entry.row.text || ""; color: entry.armed ? Theme.orange : Theme.dim; font.pixelSize: 13; wrapMode: Text.Wrap }
                    }
                    Txt { text: entry.row.version || "nicht auslesbar"; font.family: entry.row.version ? Theme.mono : Theme.sans; font.pixelSize: 13; color: Theme.dim }
                    Rectangle {
                        implicitWidth: mark.implicitWidth + 22
                        implicitHeight: 26
                        radius: 13
                        color: Theme.tint(mark.color, 0.14)
                        Txt { id: mark; anchors.centerIn: parent; text: page.marks[entry.row.state] || ""; font.pixelSize: 12; font.weight: 600; color: page.colors[entry.row.state] || Theme.dim }
                    }
                    Pill {
                        visible: !!entry.row.link
                        text: "Öffnen"
                        onClicked: Qt.openUrlExternally(entry.row.link)
                    }
                    Pill {
                        visible: entry.row.state === "update"
                        primary: !entry.armed
                        danger: entry.armed
                        enabled: !page.fw.flashing && !page.fw.searching
                        text: page.fw.flashing && page.fw.flashing === entry.row.fwupd ? "Läuft …" : entry.armed ? "Jetzt einspielen" : "Aktualisieren"
                        onClicked: {
                            if (entry.armed) updates.installFirmware(entry.row.fwupd)
                            page.armed = entry.armed ? "" : entry.row.fwupd
                        }
                        Timer { running: entry.armed; interval: 8000; onTriggered: page.armed = "" }
                    }
                }
            }
        }
    }
}
