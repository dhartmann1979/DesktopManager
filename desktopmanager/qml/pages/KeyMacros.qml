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
    readonly property string command: action.command || ""   // eigener Wert, sonst löschen neue Gerätedaten halb Getipptes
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
    readonly property var kinds: [
        { value: "keys", icon: "keyboard", label: "Tastenkürzel" }, { value: "media", icon: "sound", label: "Medientaste" },
        { value: "command", icon: "right", label: "Programm starten" }, { value: "dpi", icon: "gauge", label: "Nächste DPI-Stufe der Maus" },
        { value: "light", icon: "light", label: "Licht an/aus" }, { value: "none", icon: "close", label: "Frei" }
    ]
    function kindOf(a) { return kinds.find(k => k.value === (a ? a.type : "none")) }
    function caps(a) {
        if (!a || a.type !== "keys") return []
        const names = Object.keys(Theme.statics.modifiers).filter(m => a.mods & m).map(m => Theme.statics.modifiers[m])
        if (a.usage) names.push(Theme.statics.keys[a.usage])
        return names
    }
    function describe(a) {
        if (!a) return "frei"
        switch (a.type) {
        case "keys": return caps(a).join(" + ") || "Kürzel fehlt"
        case "media": return Theme.statics.media[a.name]
        case "command": return a.command || "Befehl fehlt"
        case "dpi": return "Nächste DPI-Stufe"
        case "light": return "Licht an/aus"
        }
        return "frei"
    }

    Glass {
        Layout.fillWidth: true
        implicitHeight: master.implicitHeight + 32
        border.color: page.conf.enabled ? Theme.tint(Theme.accent, 0.5) : Theme.line
        ColumnLayout {
            id: master
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 20 }
            spacing: 14
            Switch8 {
                label: "G-Tasten über DesktopManager"
                hint: page.conf.enabled ? "Die Belegung unten gilt, solange DesktopManager läuft." : "Die G-Tasten tun das, was im Profil der Tastatur gespeichert ist."
                on: page.conf.enabled
                onToggled: value => page.change({ enabled: value })
            }
            Rectangle {
                visible: page.conf.enabled && !page.canSend
                Layout.fillWidth: true
                implicitHeight: allow.implicitHeight + 24
                radius: Theme.round(14)
                color: Theme.tint(Theme.orange, 0.12)
                border.color: Theme.tint(Theme.orange, 0.5)
                RowLayout {
                    id: allow
                    anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 14 }
                    spacing: 14
                    Icon { name: "lock"; color: Theme.orange }
                    Txt { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; text: "Für Kürzel und Medientasten muss Linux erlauben, dass DesktopManager Tastendrücke sendet. Diese Freigabe gilt danach für alle Programme deines Benutzers." }
                    Pill { text: "Freigeben"; onClicked: backend.installRule(true) }
                }
            }
        }
    }
    RowLayout {
        Layout.fillWidth: true
        spacing: 16
        enabled: page.conf.enabled
        opacity: enabled ? 1 : 0.45
        Card {
            Layout.preferredWidth: 5
            Layout.alignment: Qt.AlignTop
            icon: "grid"
            title: page.dev.caps.m_keys ? "Ebene M" + (page.mLayer + 1) : "Belegung"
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
                    readonly property var action: page.actions[number]
                    readonly property var keys: page.caps(action)
                    Layout.fillWidth: true
                    implicitHeight: 56
                    radius: Theme.round(14)
                    color: on ? Theme.tint(Theme.accent, 0.18) : hover.containsMouse ? Theme.panelStrong : action ? Theme.panel : "transparent"
                    border.width: activeFocus ? 2 : 1
                    border.color: activeFocus ? Theme.accent2 : on ? Theme.tint(Theme.accent, 0.6) : Theme.line
                    activeFocusOnTab: true
                    Accessible.role: Accessible.RadioButton
                    Accessible.checked: on
                    Accessible.name: "G" + number + ", " + page.describe(action)
                    Accessible.onPressAction: page.chosen = number
                    Keys.onSpacePressed: page.chosen = number
                    MouseArea { id: hover; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: page.chosen = line.number }
                    RowLayout {
                        anchors { fill: parent; leftMargin: 10; rightMargin: 14 }
                        spacing: 14
                        Rectangle {
                            Layout.preferredWidth: 42
                            Layout.preferredHeight: 38
                            radius: Theme.round(9)
                            color: "#0d1322"
                            border.color: line.on ? Theme.accent2 : line.action ? Qt.rgba(1, 1, 1, 0.4) : Qt.rgba(1, 1, 1, 0.2)
                            Txt { anchors.centerIn: parent; text: "G" + line.number; font.weight: 700; font.pixelSize: 14; color: "#ffffff"; opacity: line.action ? 1 : 0.7 }
                        }
                        KeyCaps { visible: line.keys.length > 0; keys: line.keys; strong: line.on }
                        Txt {
                            visible: line.keys.length === 0
                            Layout.fillWidth: true
                            text: page.describe(line.action)
                            font.family: line.action && line.action.type === "command" ? Theme.mono : Theme.sans
                            font.weight: line.action ? 600 : 400
                            color: line.action ? Theme.text : Theme.dim
                            elide: Text.ElideRight
                        }
                        Item { visible: line.keys.length > 0; Layout.fillWidth: true }
                        Icon { visible: !!line.action; name: page.kindOf(line.action).icon; size: 18; color: line.on ? Theme.accent : Theme.dim }
                    }
                }
            }
        }
        Card {
            Layout.preferredWidth: 4
            Layout.alignment: Qt.AlignTop
            icon: "bolt"
            title: "G" + page.chosen + " belegen"
            hint: "Was soll die Taste tun?"
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 6
                Repeater {
                    model: page.kinds
                    Rectangle {
                        id: kind
                        required property var modelData
                        readonly property bool on: page.action.type === modelData.value
                        Layout.fillWidth: true
                        implicitHeight: 40
                        radius: Theme.round(12)
                        color: on ? Theme.tint(Theme.accent, 0.18) : over.containsMouse ? Theme.panelStrong : "transparent"
                        border.width: on || activeFocus ? 1 : 0
                        border.color: activeFocus ? Theme.accent2 : Theme.tint(Theme.accent, 0.6)
                        activeFocusOnTab: true
                        Accessible.role: Accessible.RadioButton
                        Accessible.name: modelData.label
                        Accessible.checked: on
                        Accessible.onPressAction: choose()
                        Keys.onSpacePressed: choose()
                        function choose() {
                            if (on) return   // sonst wäre das eingestellte Kürzel weg
                            page.assign({ none: { type: "none" }, keys: { type: "keys", mods: 0, usage: 0 }, media: { type: "media", name: "play" },
                                          command: { type: "command", command: "" }, dpi: { type: "dpi" }, light: { type: "light" } }[modelData.value])
                        }
                        Icon { id: sign; x: 12; anchors.verticalCenter: parent.verticalCenter; name: kind.modelData.icon; size: 18; color: kind.on ? Theme.accent : Theme.dim }
                        Txt { anchors { left: sign.right; leftMargin: 12; right: parent.right; rightMargin: 34; verticalCenter: parent.verticalCenter } text: kind.modelData.label; font.weight: kind.on ? 600 : 400; elide: Text.ElideRight }
                        Icon { visible: kind.on; anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter } name: "check"; size: 16; color: Theme.accent }
                        MouseArea { id: over; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: kind.choose() }
                    }
                }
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
