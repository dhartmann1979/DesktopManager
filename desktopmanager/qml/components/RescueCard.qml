import QtQuick
import QtQuick.Layouts

// Firmware von Razer und Royal Kludge schreiben, auch in hängende Geräte: Datei wählen, Gerät bestätigen, zusehen
Card {
    id: root
    readonly property var info: JSON.parse(rescue ? rescue.json : '{"targets":[],"result":{}}')
    property bool service: false   // im Service-Menü auch Geräte, die laufen. Sonst nur, was im Bootloader hängt
    readonly property var targets: info.targets.filter(t => service || t.stuck || info.busy)
    readonly property bool found: targets.length > 0
    visible: !!info.show
    icon: "chip"
    title: service ? "Firmware schreiben" : "Gerät zurückholen"
    readonly property bool rk: !!info.file && info.file.parts[0].kind === "keyboard" && info.file.parts[0].version.startsWith("V")
    hint: !service ? "Ein Gerät hängt im Bootloader und reagiert deshalb nicht. Hier holst du es zurück." : "Für Razer und die Royal Kludge RK-M75 (258A:01AC). Aktualisiert Geräte, spielt ihre Firmware neu ein und rettet sie nach einem abgebrochenen Update. An echten Geräten geprüft sind bisher die Basilisk V3 Pro und die RK-M75 am Kabel."
    // Nach „Einspielen“ in der Sammlung: Bei hohem Fenster steht die Karte schon im Bild und muss auffallen
    property bool lit: false
    function point() { lit = true; fade.restart() }
    Timer { id: fade; interval: 6000; onTriggered: root.lit = false }
    border.color: lit ? Theme.accent : info.waiting ? Theme.tint(Theme.orange, 0.6) : Theme.line
    border.width: lit ? 3 : 1
    extra: [
        Pill { text: "Razer-Seite öffnen"; onClicked: Qt.openUrlExternally("https://mysupport.razer.com/app/answers/detail/a_id/6405") },
        Pill { primary: !root.info.file; icon: "download"; text: root.info.file ? "Andere Datei" : "Updater wählen"; enabled: !root.info.busy; onClicked: rescue.choose() }
    ]

    Txt {
        visible: !root.info.file
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: Theme.dim
        font.pixelSize: 13
        text: (root.service ? "Lade unten in der Firmware-Sammlung die Datei für dein Modell oder wähle selbst einen Updater des Herstellers. " : "Steht beim Gerät „Normal starten“, reicht das. Sonst brauchst du eine Datei: den Updater des Herstellers für genau dieses Modell oder eine eigene Sicherung. ") + "DesktopManager startet ihn nicht, sondern liest nur die Firmware heraus. Windows brauchst du dafür nicht."
    }
    RowLayout {
        visible: !!root.info.file
        Layout.fillWidth: true
        spacing: 14
        Icon { name: root.info.file && root.info.file.checked ? "lock" : "info"; size: 22; color: root.info.file && root.info.file.checked ? Theme.green : Theme.orange }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            Txt { Layout.fillWidth: true; text: root.info.file ? root.info.file.name : ""; font.weight: 600; elide: Text.ElideMiddle }
            Txt {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                font.pixelSize: 12
                color: root.info.file && !root.info.file.checked ? Theme.orange : Theme.dim
                text: !root.info.file ? "" : root.info.file.parts.map(p => (p.kind === "dongle" ? "Empfänger " : p.kind === "mouse" ? "Maus " : p.kind === "keyboard" ? "Tastatur " : "Gerät ") + p.version).join(" · ")
                      + (root.info.file.checked ? (root.info.file.name.endsWith(".bin") ? " · eigene Sicherung" : " · geprüfte Datei des Herstellers") : " · Diese Datei kennt DesktopManager noch nicht. Nimm sie nur, wenn sie direkt vom Hersteller kommt.")
            }
        }
    }
    Repeater {
        model: root.targets.length
        RescueRow {
            required property int index
            row: root.targets[index] || ({})
            info: root.info
        }
    }
    ColumnLayout {
        visible: !!root.info.busy
        Layout.fillWidth: true
        spacing: 8
        RowLayout {
            Layout.fillWidth: true
            Txt { Layout.fillWidth: true; text: root.info.step || ""; font.weight: 600 }
            Txt { text: (root.info.percent || 0) + " %"; font.family: Theme.mono; color: Theme.dim }
        }
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: 8
            radius: Theme.round(4)
            color: Theme.panelStrong
            Rectangle { width: parent.width * (root.info.percent || 0) / 100; height: parent.height; radius: parent.radius; color: Theme.accent }
        }
        Txt { Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.orange; font.pixelSize: 13; text: "Zieh jetzt nichts ab und schalte den Rechner nicht aus. Es dauert etwa eine Minute." }
    }
    Rectangle {
        readonly property color tone: root.info.result.failed ? Theme.orange : Theme.green
        visible: !!root.info.result.text && !root.info.busy
        Layout.fillWidth: true
        implicitHeight: outcome.implicitHeight + 24
        radius: Theme.round(14)
        color: Theme.tint(tone, 0.14)
        border.color: Theme.tint(tone, 0.5)
        Txt { id: outcome; anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 14 } wrapMode: Text.Wrap; text: root.info.result.text || "" }
    }
    Txt {
        visible: !root.info.busy && !root.info.waiting
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: Theme.dim
        font.pixelSize: 13
        text: (root.found ? "" : root.info.file ? "Gerade steckt kein passendes Gerät. " : "")
              + (root.rk ? "Die App liest zuerst die jetzige Firmware aus und speichert sie in " + root.info.folder + ". Erst danach löscht sie etwas."
              : "Maus reagiert nicht? Ausschalten, linke und rechte Taste und das Mausrad etwa 7 Sekunden gedrückt halten und dabei das Kabel anstecken. "
              + "Den Empfänger steckst du direkt an den Rechner. Meldet er sich dort gar nicht mehr, kommt auch diese Rettung nicht an ihn heran.")
    }
}
