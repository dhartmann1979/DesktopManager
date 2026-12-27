import QtQuick
import QtQuick.Layouts

// Letzte Rückfrage vor dem Schreiben, über der ganzen Seite
Rectangle {
    id: root
    property string device
    property string what
    property string way     // install, reinstall, file, rescue
    property string target
    visible: false
    color: Qt.rgba(0, 0, 0, 0.72)

    function ask(name, text, how, id) {
        device = name
        what = text
        way = how
        target = id
        ready.on = false
        visible = true
        forceActiveFocus()
    }
    function close() { visible = false }
    // Hier statt in der fragenden Zeile: Die kann inzwischen weg sein oder ein anderes Gerät zeigen
    function write() {
        close()
        if (way === "install") updates.installFirmware(target)
        else if (way === "reinstall") updates.reinstallFirmware(target)
        else if (way === "file") depot.use(target)
        else if (way === "rescue") rescue.write(target)
    }
    Keys.onEscapePressed: close()
    MouseArea { anchors.fill: parent; hoverEnabled: true; onWheel: wheel => wheel.accepted = true }

    Rectangle { anchors.fill: panel; radius: panel.radius; color: Theme.popup }
    Danger {
        id: panel
        anchors.centerIn: parent
        width: Math.min(680, root.width - 60)
        title: "Firmware von " + root.device + " wirklich überschreiben?"
        points: [root.what, "Reißt die Verbindung ab oder passt die Firmware nicht, kann das Gerät dauerhaft unbrauchbar sein.",
                 "Zieh nichts ab und schalte den Rechner nicht aus, bis die App fertig ist."]
        Switch8 { id: ready; label: "Das Kabel sitzt fest, der Akku ist geladen, und ich will das jetzt"; onToggled: value => on = value }
        Flow {
            Layout.fillWidth: true
            spacing: 10
            Pill { primary: true; text: "Nichts schreiben"; onClicked: root.close() }
            Pill {
                danger: true
                enabled: ready.on
                text: "Jetzt schreiben"
                onClicked: root.write()
            }
        }
    }
}
