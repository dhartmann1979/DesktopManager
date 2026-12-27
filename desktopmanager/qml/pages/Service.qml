import QtQuick
import QtQuick.Layouts
import "../components"

// Alles, was Firmware in Geräte schreibt. Offen nur nach Zustimmung und nur, bis die Seite verlassen wird
PageArea {
    id: page
    title: "Service-Menü"
    readonly property var info: JSON.parse(updates.json)
    readonly property var fw: info.firmware
    readonly property bool open: info.service || !!fw.flashing
    // Was ansteht, zuerst
    readonly property var due: fw.rows.filter(r => r.state === "update")
    readonly property var rest: fw.rows.filter(r => r.state !== "update")
    onOpenChanged: if (open) Qt.callLater(updates.checkFirmware, false)   // gleich gäbe es eine Schleife
    Component.onDestruction: updates.closeService()

    Danger {
        title: page.open ? "Service-Menü ist offen" : "Achtung! Hier können Geräte kaputtgehen"
        points: page.open ? ["Was du hier schreibst, ersetzt die Firmware im Gerät. Geht es schief oder passt die Datei nicht, kann das Gerät dauerhaft unbrauchbar sein."]
            : ["Dieses Menü schreibt Firmware in Mäuse, Tastaturen und Empfänger. Geht etwas schief, kann das Gerät dauerhaft unbrauchbar sein. Auch DesktopManager holt es dann vielleicht nicht zurück.",
               "Selbst eine Datei des Herstellers mit passender Kennung kann die falsche sein. An einer echten RK-M75 ist genau das passiert.",
               "Die meisten Wege sind nur an nachgebauten Geräten geprüft, nicht an echten.",
               "Läuft dein Gerät? Dann brauchst du dieses Menü nicht."]
        Switch8 {
            id: agree
            visible: !page.open
            label: "Ich habe das gelesen und handle auf eigenes Risiko"
            onToggled: value => on = value
        }
        Flow {
            Layout.fillWidth: true
            spacing: 10
            Pill { icon: "home"; text: page.open ? "Service-Menü schließen" : "Zurück, nichts ändern"; primary: !page.open; onClicked: app.open("Updates", "") }
            Pill { visible: !page.open; danger: true; enabled: agree.on; text: "Service-Menü öffnen"; onClicked: updates.openService() }
        }
    }
    Card {
        visible: page.open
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
    RescueCard { id: writer; service: true; visible: page.open && !!info.show }
    DepotCard {
        visible: page.open
        onRescueWanted: {
            writer.point()
            page.contentY = Math.max(0, Math.min(page.contentHeight - page.height, writer.y - 12))
        }
    }
}
