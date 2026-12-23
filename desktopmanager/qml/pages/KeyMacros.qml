import QtQuick
import QtQuick.Layouts
import "../components"

PageArea {
    id: page
    title: "G-Tasten"
    hint: "Kürzel, Medientasten und Programme auf G1 bis G" + count + ". M1 bis M3 wechseln zwischen drei Ebenen."
    readonly property int count: page.dev.caps.g_keys
    readonly property var conf: page.dev.settings.g_keys
    readonly property int mLayer: conf.layer
    readonly property var actions: conf.map[mLayer] || ({})
    property int chosen: 1
    readonly property var action: actions[chosen] || ({ type: "none" })
    readonly property string command: action.command || "" // meldet sich nur, wenn sich der Text wirklich ändert
    property bool canSend: backend.canSendKeys()
    Connections { target: backend; function onAppChanged() { page.canSend = backend.canSendKeys() } }

    function change(values) {
        app.send("g_keys", Object.assign({}, conf, values))
    }
    function assign(action) {
        const map = Object.assign({}, conf.map)
        map[mLayer] = Object.assign({}, actions, { [chosen]: action })
        if (action.type === "none") delete map[mLayer][chosen]
        change({ map: map })
    }
    function describe(a) {
        if (!a) return "frei"
        switch (a.type) {
        case "keys": {
            const names = Object.keys(Theme.statics.modifiers).filter(m => a.mods & m).map(m => Theme.statics.modifiers[m])
            if (a.usage) names.push(Theme.statics.keys[a.usage])
            return names.join(" + ") || "Kürzel fehlt"
        }
        case "media": return Theme.statics.media[a.name]
        case "command": return a.command || "Befehl fehlt"
        case "dpi": return "Nächste DPI-Stufe"
        case "light": return "Licht an/aus"
        }
        return "frei"
    }

    Card {
        icon: "grid"
        title: "G-Tasten über DesktopManager"
        Switch8 {
            label: page.conf.enabled ? "Eingeschaltet" : "Ausgeschaltet"
            hint: page.conf.enabled ? "Die Belegung unten gilt, solange DesktopManager läuft." : "Die G-Tasten tun das, was im Profil der Tastatur gespeichert ist."
            on: page.conf.enabled
            onToggled: value => page.change({ enabled: value })
        }
        RowLayout {
            visible: page.conf.enabled && !page.canSend
            Layout.fillWidth: true
            spacing: 14
            Icon { name: "lock"; color: Theme.orange }
            Txt { Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.dim; text: "Für Kürzel und Medientasten muss Linux erlauben, dass DesktopManager Tastendrücke sendet. Diese Freigabe gilt danach für alle Programme deines Benutzers." }
            Pill { text: "Freigeben"; onClicked: backend.installRule(true) }
        }
    }
    RowLayout {
        Layout.fillWidth: true
        spacing: 16
        enabled: page.conf.enabled
        opacity: enabled ? 1 : 0.45
        Card {
            Layout.preferredWidth: 1
            Layout.alignment: Qt.AlignTop
            icon: "keyboard"
            title: "Ebene M" + (page.mLayer + 1)
            extra: Segments {
                visible: page.dev.caps.m_keys
                options: [{ label: "M1", value: 0 }, { label: "M2", value: 1 }, { label: "M3", value: 2 }]
                value: page.mLayer
                onPicked: value => page.change({ layer: value })
            }
            Repeater {
                model: page.count
                Rectangle {
                    id: line
                    required property int index
                    readonly property int number: index + 1
                    readonly property bool on: page.chosen === number
                    Layout.fillWidth: true
                    implicitHeight: 50
                    radius: 14
                    color: on ? Theme.tint(Theme.accent, 0.18) : Theme.panel
                    border.color: activeFocus ? Theme.accent2 : on ? Theme.tint(Theme.accent, 0.6) : Theme.line
                    activeFocusOnTab: true
                    Accessible.role: Accessible.RadioButton
                    Accessible.name: "G" + number
                    Accessible.checked: on
                    Keys.onSpacePressed: page.chosen = number
                    Rectangle {
                        id: cap
                        x: 9
                        anchors.verticalCenter: parent.verticalCenter
                        width: 38; height: 32; radius: 8
                        color: "#0d1322"
                        border.color: line.on ? Theme.accent : Qt.rgba(1, 1, 1, 0.3)
                        Txt { anchors.centerIn: parent; text: "G" + line.number; font.weight: 700; font.pixelSize: 13; color: line.on ? Theme.accent : "#ffffff" }
                    }
                    Txt {
                        anchors { left: cap.right; leftMargin: 14; right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
                        text: page.describe(page.actions[line.number])
                        color: page.actions[line.number] ? Theme.text : Theme.faint
                        elide: Text.ElideRight
                    }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: page.chosen = line.number }
                }
            }
        }
        Card {
            Layout.preferredWidth: 1
            Layout.alignment: Qt.AlignTop
            icon: "bolt"
            title: "G" + page.chosen + " belegen"
            Pick {
                options: [
                    { label: "Frei", value: "none" }, { label: "Tastenkürzel", value: "keys" }, { label: "Medientaste", value: "media" },
                    { label: "Programm starten", value: "command" }, { label: "Nächste DPI-Stufe der Maus", value: "dpi" }, { label: "Licht an/aus", value: "light" }
                ]
                value: page.action.type
                onPicked: value => page.assign({ none: { type: "none" }, keys: { type: "keys", mods: 0, usage: 0 }, media: { type: "media", name: "play" },
                                                 command: { type: "command", command: "" }, dpi: { type: "dpi" }, light: { type: "light" } }[value])
            }
            Shortcut8 {
                visible: page.action.type === "keys"
                Layout.fillWidth: true
                mods: page.action.mods || 0
                usage: page.action.usage || 0
                onChanged: (mods, usage) => page.assign({ type: "keys", mods: mods, usage: usage })
            }
            Pick {
                visible: page.action.type === "media"
                options: Object.keys(Theme.statics.media).map(n => ({ label: Theme.statics.media[n], value: n }))
                value: page.action.name
                onPicked: value => page.assign({ type: "media", name: value })
            }
            Field {
                visible: page.action.type === "command"
                placeholderText: "zum Beispiel firefox --private-window"
                text: page.command
                font.family: Theme.mono
                font.pixelSize: 13
                onEditingFinished: if (text !== page.command) page.assign({ type: "command", command: text })
            }
        }
    }
}
