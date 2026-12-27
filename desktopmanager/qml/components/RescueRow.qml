import QtQuick
import QtQuick.Layouts

// Ein Gerät, in das sich Firmware schreiben lässt
Rectangle {
    id: root
    property var row: ({})
    property var info: ({})
    property bool armed: false
    readonly property string who: row.key || ""
    readonly property color tone: armed || row.stuck ? Theme.orange : Theme.accent
    onWhoChanged: armed = false
    Layout.fillWidth: true
    implicitHeight: body.implicitHeight + 28
    radius: Theme.round(16)
    color: Theme.tint(tone, 0.1)
    border.color: Theme.tint(tone, 0.5)

    RowLayout {
        id: body
        anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 16 }
        spacing: 14
        Icon { name: root.row.kind === "dongle" ? "dongle" : root.row.kind === "mouse" ? "mouse" : root.row.kind === "keyboard" ? "keyboard" : "chip"; size: 24; color: root.tone }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            Txt { Layout.fillWidth: true; text: root.row.name || ""; font.weight: 600; elide: Text.ElideRight }
            Txt {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                font.pixelSize: 12
                color: root.armed ? Theme.orange : Theme.dim
                text: root.armed ? "Die Firmware wird gelöscht und neu geschrieben. Lass das Gerät stecken, bis alles fertig ist."
                    : (root.row.stuck ? "Hängt im Bootloader. " : root.row.version ? "Läuft mit Firmware " + root.row.version + ". " : "Läuft. ")
                      + (root.row.problem ? root.row.problem : root.row.image ? "In der Datei steht " + root.row.image + "." : root.row.stuck ? root.row.restart ? "Gelöscht ist nichts. „Normal starten“ holt sie zurück und schreibt nichts." : root.row.kind === "keyboard" ? "Wähle den Updater aus der Firmware-Sammlung." : "Wähle oben den Updater von Razer." : "")
            }
        }
        Pill {
            visible: !!root.row.rule
            primary: true
            text: "Zugriff einrichten"
            onClicked: backend.installRule(false)
        }
        Pill {
            visible: !!root.row.restart
            enabled: !root.info.blocked
            primary: true
            text: root.info.busy ? "Läuft …" : "Normal starten"
            onClicked: rescue.restart(root.row.key)
        }
        Pill {
            visible: !!root.row.backup && root.row.backup !== root.row.image
            enabled: !root.info.blocked
            text: "Sicherung " + (root.row.backup || "") + " wählen"
            onClicked: rescue.pick_backup(root.row.backup)
        }
        Pill {
            visible: !!root.row.image
            enabled: !root.info.blocked
            primary: !root.armed && !!root.row.stuck
            danger: root.armed
            text: root.info.busy ? "Läuft …" : root.armed ? "Jetzt schreiben" : root.row.stuck ? "Retten" : "Neu schreiben"
            onClicked: {
                if (root.armed) rescue.write(root.row.key)
                root.armed = !root.armed
            }
            Timer { running: root.armed; interval: 8000; onTriggered: root.armed = false }
        }
    }
}
