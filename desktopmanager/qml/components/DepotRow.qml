import QtQuick
import QtQuick.Layouts

// Eine Datei der Firmware-Sammlung
Item {
    id: root
    property var row: ({})
    property var info: ({})
    property bool line: false
    property string amount: ""
    property bool armed: false
    readonly property string who: row.id || ""
    readonly property color tone: ({ newer: Theme.accent, same: Theme.green, older: Theme.dim })[row.standing] || Theme.dim
    onWhoChanged: { armed = false; if (row.stored) depot.look(who) }
    Component.onCompleted: if (row.stored) depot.look(who)
    Layout.fillWidth: true
    implicitHeight: body.implicitHeight + 22

    Rectangle { visible: root.line; width: parent.width; height: 1; color: Theme.line }
    RowLayout {
        id: body
        anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 4 }
        spacing: 14
        Icon { name: root.row.kind === "dongle" ? "dongle" : Theme.kindIcon(root.row.kind || "other"); size: 22; color: root.row.stored ? Theme.accent : Theme.dim }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            Txt { Layout.fillWidth: true; text: root.row.name || ""; font.weight: 600; elide: Text.ElideRight }
            Txt {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                font.pixelSize: 12
                color: root.armed ? Theme.orange : Theme.dim
                text: root.armed ? "Akku geladen? Während des Einspielens darf nichts abgezogen werden."
                    : [root.row.device ? "Passt zu " + root.row.device + (root.row.running ? ", dort läuft " + root.row.running : "") + (({ newer: ". Die Datei ist neuer.", same: ". Dieselbe Fassung.", older: ". Die Datei ist älter." })[root.row.standing] || ".") : "",
                       ({ razer: "Einspielen mit DesktopManager.", rk: "Einspielen mit DesktopManager.", fwupd: "Einspielen über fwupd.", windows: "Zum Einspielen braucht diese Datei Windows." })[root.row.way] || ""].filter(t => !!t).join(" ")
            }
            Txt { Layout.fillWidth: true; visible: text !== ""; text: root.row.contents || ""; color: Theme.faint; font.family: Theme.mono; font.pixelSize: 11; wrapMode: Text.Wrap }
        }
        ColumnLayout {
            spacing: 3
            Txt { Layout.alignment: Qt.AlignRight; text: root.row.version || "ohne Nummer"; font.family: root.row.version ? Theme.mono : Theme.sans; font.pixelSize: 12; font.weight: 600; color: root.row.standing ? root.tone : Theme.text }
            Txt { Layout.alignment: Qt.AlignRight; visible: text !== ""; text: root.amount; font.pixelSize: 12; color: Theme.dim }
        }
        Pill { text: "Seite"; Accessible.name: "Seite des Herstellers zu " + root.row.name + " öffnen"; onClicked: Qt.openUrlExternally(root.row.page) }
        Pill { visible: !root.row.stored; icon: "download"; enabled: !root.row.waiting; text: root.row.waiting ? "Wartet" : "Laden"; onClicked: depot.load(root.row.id) }
        Pill {
            visible: !!root.row.usable
            enabled: !root.info.blocked
            primary: !root.armed
            danger: root.armed
            text: root.armed ? "Jetzt einspielen" : root.row.standing === "same" ? "Neu installieren" : "Einspielen"
            onClicked: {
                if (root.row.way === "razer" || root.row.way === "rk") { depot.use(root.row.id); return }   // dort folgt die Bestätigung
                if (root.armed) depot.use(root.row.id)
                root.armed = !root.armed
            }
            Timer { running: root.armed; interval: 8000; onTriggered: root.armed = false }
        }
        Pill { visible: !!root.row.stored; icon: "trash"; text: ""; Accessible.name: "Datei für " + root.row.name + " löschen"; onClicked: depot.remove(root.row.id) }
    }
}
