import QtQuick
import QtQuick.Layouts

// Firmware-Sammlung: Updater der Hersteller laden, aufheben und einspielen
Card {
    id: root
    readonly property var info: JSON.parse(depot ? depot.json : '{"rows":[],"vendors":[]}')
    readonly property var state_: JSON.parse(depot ? depot.progress : '{}')
    readonly property var mine: info.rows.filter(r => !!r.device)
    property string filter: ""       // "": passend gewählt, mine, stored oder ein Hersteller
    readonly property string shown: filter || (mine.length ? "mine" : "razer")
    readonly property var rows: shown === "mine" ? mine : shown === "stored" ? info.rows.filter(r => r.stored) : info.rows.filter(r => r.vendor === shown)
    readonly property var missing: rows.filter(r => !r.stored)
    property bool all: false
    readonly property int few: 8
    signal rescueWanted
    onShownChanged: all = false
    function size(bytes) { return bytes >= 1e9 ? (bytes / 1e9).toFixed(1).replace(".", ",") + " GB" : bytes >= 1e6 ? Math.round(bytes / 1e6) + " MB" : Math.max(1, Math.round(bytes / 1e3)) + " KB" }
    function sum(list) { return list.reduce((total, r) => total + r.size, 0) }
    Connections { target: depot; function onChosen() { root.rescueWanted() } }

    icon: "download"
    title: "Firmware-Sammlung"
    hint: "Die Updater der Hersteller zum Aufheben, Aktualisieren und Neuinstallieren. Geladen wird direkt beim Hersteller, behalten wird eine Datei nur, wenn ihre Prüfsumme stimmt."
    extra: Pill { text: "Ordner öffnen"; onClicked: depot.openFolder() }

    Flow {
        Layout.fillWidth: true
        spacing: 6
        Pill { text: "Meine Geräte"; selected: root.shown === "mine"; onClicked: root.filter = "mine" }
        Repeater {
            model: root.info.vendors
            Pill {
                required property var modelData
                text: modelData.label
                selected: root.shown === modelData.key
                onClicked: root.filter = modelData.key
            }
        }
        Pill { text: "Geladen" + (root.info.stored ? " (" + root.info.stored + ")" : ""); selected: root.shown === "stored"; onClicked: root.filter = "stored" }
    }
    RowLayout {
        Layout.fillWidth: true
        spacing: 12
        Txt {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            font.pixelSize: 13
            color: Theme.dim
            text: root.rows.length === 0 ? (root.shown === "mine" ? "Für deine angeschlossenen Geräte bietet kein Hersteller eine Datei öffentlich an." : "Noch nichts geladen.")
                : root.rows.length + (root.rows.length === 1 ? " Datei" : " Dateien") + (root.info.used ? " · " + root.size(root.info.used) + " auf diesem Rechner" : "")
        }
        Pill {
            visible: root.missing.length > 1 && !root.info.busy
            icon: "download"
            text: "Alle " + root.missing.length + " laden (" + root.size(root.sum(root.missing)) + ")"
            onClicked: depot.loadAll(JSON.stringify(root.missing.map(r => r.id)))
        }
        Pill { visible: !!root.info.busy; text: "Abbrechen"; onClicked: depot.stop() }
    }
    ColumnLayout {
        visible: !!root.info.busy
        Layout.fillWidth: true
        spacing: 8
        RowLayout {
            Layout.fillWidth: true
            Txt { Layout.fillWidth: true; text: (root.state_.name || "") + " wird geladen …"; font.weight: 600; elide: Text.ElideRight }
            Txt { visible: root.state_.of > 1; text: root.state_.at + " von " + root.state_.of; font.family: Theme.mono; color: Theme.dim }
        }
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: 8
            radius: Theme.round(4)
            color: Theme.panelStrong
            Rectangle { width: parent.width * Math.min(1, root.state_.part || 0); height: parent.height; radius: parent.radius; color: Theme.accent }
        }
    }
    ColumnLayout {
        Layout.fillWidth: true
        spacing: 0
        Repeater {
            model: root.all ? root.rows.length : Math.min(root.few, root.rows.length)
            DepotRow {
                required property int index
                row: root.rows[index] || ({})
                info: root.info
                line: index > 0
                amount: row.size ? root.size(row.size) : ""
            }
        }
    }
    Pill { visible: !root.all && root.rows.length > root.few; text: "Weitere " + (root.rows.length - root.few) + " zeigen"; onClicked: root.all = true }
}
