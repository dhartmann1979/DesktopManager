import QtQuick
import QtQuick.Layouts

// Geführte Prüfung: Eine Taste leuchtet, der Mensch drückt sie
Card {
    id: root
    property var dev: ({})
    readonly property var plan: (dev.caps && dev.caps.key_check) || ({ board: "m75", checked: 0, moved: 0 })
    readonly property var info: JSON.parse(keycheck.json)
    readonly property bool running: info.device !== "" && info.device === dev.id
    readonly property var result: info.result

    icon: "grid"
    title: "Tasten prüfen"
    hint: running ? "Drück auf der Tastatur die Taste, die weiß leuchtet. Danach geht die nächste an."
        : "Leuchtet im Lichtstudio eine andere Taste als gewählt? Hier gehst du sie einmal durch, das dauert etwa zwei Minuten."
    extra: Pill {
        visible: !root.running
        enabled: !!root.dev.online
        text: root.plan.checked ? "Neu prüfen" : "Prüfung starten"
        onClicked: { keycheck.start(root.dev.id); swallow.forceActiveFocus() }
    }
    onVisibleChanged: if (!visible && running) keycheck.stop()
    Component.onDestruction: if (running) keycheck.stop()

    // Was hier gedrückt wird, soll in der App nichts auslösen
    Item {
        id: swallow
        implicitHeight: 0
        Layout.preferredHeight: 0
        visible: root.running
        Keys.onShortcutOverride: event => { event.accepted = root.running }
        Keys.onPressed: event => { event.accepted = true }
        Keys.onReleased: event => { event.accepted = true }
        onActiveFocusChanged: if (!activeFocus && root.running) Qt.callLater(() => { if (root.running) swallow.forceActiveFocus() })
    }
    RowLayout {
        visible: root.running
        Layout.fillWidth: true
        spacing: 12
        Txt { text: root.info.at + " von " + root.info.of; font.family: Theme.mono; font.pixelSize: 15; font.weight: 600; color: Theme.accentText }
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: 6
            radius: 3
            color: Theme.tint(Theme.accent, 0.15)
            Rectangle { height: parent.height; radius: 3; color: Theme.accent; width: root.info.of ? parent.width * (root.info.at - 1) / root.info.of : 0 }
        }
    }
    KeyboardArt {
        id: art
        visible: root.running
        Layout.fillWidth: true
        Layout.maximumWidth: 760
        Layout.alignment: Qt.AlignHCenter
        board: root.plan.board
        mode: "pick"
        animate: false
        colors: {
            const shown = {}
            root.info.done.forEach(zone => shown[zone] = "#1f7a4a")
            return shown
        }
        onPicked: usage => {
            const key = art.keys.find(k => k.usage === usage)
            if (key) keycheck.press(key.zone)
        }
    }
    Txt {
        visible: root.running
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        font.pixelSize: 13
        color: root.info.silent ? Theme.accentText : Theme.dim
        text: root.info.silent ? "Jetzt leuchtet vermutlich Fn. Fn meldet sich nicht am Rechner, klick sie deshalb hier im Bild an."
            : (root.info.note ? root.info.note + ". " : "") + "Bei Fn, oder wenn ein Druck nicht ankommt, klick die leuchtende Taste hier im Bild an."
    }
    Flow {
        visible: root.running
        Layout.fillWidth: true
        spacing: 8
        Pill { text: "Nichts leuchtet"; onClicked: keycheck.press(0) }
        Pill { text: "Zurück"; enabled: root.info.at > 1; onClicked: keycheck.back() }
        Pill { text: "Bis hier speichern"; enabled: root.info.at > 1; onClicked: keycheck.finish() }
        Pill { text: "Abbrechen"; onClicked: keycheck.stop() }
    }
    Txt {
        visible: !root.running && text !== ""
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        text: root.result ? root.result.count + " Leuchten geprüft, " + (root.result.moved ? root.result.moved + " davon saßen woanders. Das Lichtstudio trifft jetzt die richtigen Tasten." : "alle an ihrem Platz.")
                            + (root.result.missing.length ? " Ohne Leuchte blieben: " + root.result.missing.join(", ") + "." : "")
            : root.plan.checked ? root.plan.checked + " Leuchten sind geprüft, " + (root.plan.moved ? root.plan.moved + " davon saßen woanders." : "alle an ihrem Platz.") : root.info.note
        color: Theme.dim
    }
    Flow {
        visible: !root.running && root.plan.checked > 0
        Layout.fillWidth: true
        spacing: 8
        Pill { visible: !!root.result; text: "Ergebnis kopieren"; onClicked: keycheck.copy() }
        Pill { text: "Prüfung vergessen"; onClicked: keycheck.reset(root.dev.id) }
    }
}
