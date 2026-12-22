import QtQuick
import QtQuick.Layouts
import "../components"

PageArea {
    id: page
    title: "Tasten"
    hint: "Wähle eine Taste im Bild oder in der Liste und gib ihr eine neue Aufgabe."
    readonly property var set: page.dev.settings
    readonly property var buttons: page.dev.caps.buttons
    property int chosen: buttons[0][0]
    property bool wantsShortcut: false
    readonly property var action: set.buttons[chosen] || [7, 0, 0, 0]
    readonly property bool wheel: chosen === 11 || chosen === 12
    readonly property bool shortcut: wantsShortcut || action[0] === 2 && action[1] === 0
    readonly property var choices: {
        const wheelChoices = Theme.statics.wheel_actions
        const list = !wheel ? Theme.statics.mouse_actions
                   : page.dev.caps.wheel_fixed ? wheelChoices : wheelChoices.concat(Theme.statics.mouse_actions)
        const result = list.map(a => ({ label: a.label, group: a.group, value: a.bytes.join() }))
        if (!wheel || !page.dev.caps.wheel_fixed) result.push({ label: "Tastenkürzel …", group: "Tastatur", value: "shortcut" })
        return result
    }
    onChosenChanged: wantsShortcut = false

    function describe(bytes) {
        const key = bytes.join()
        const known = Theme.statics.mouse_actions.concat(Theme.statics.wheel_actions).find(a => a.bytes.join() === key)
        if (known) return known.label
        if (bytes[0] === 2 && bytes[1] === 0) {
            const names = Object.keys(Theme.statics.modifiers).filter(m => bytes[2] & m).map(m => Theme.statics.modifiers[m])
            if (bytes[3]) names.push(Theme.statics.keys[bytes[3]] || "Taste " + bytes[3])
            return names.join(" + ") || "Kürzel fehlt"
        }
        if (key === "255,255,255,255") return "Werkseinstellung"
        return "Eigene Funktion der Maus (" + bytes.map(b => b.toString(16).padStart(2, "0")).join(" ") + ")"
    }
    function assign(bytes) {
        const next = Object.assign({}, set.buttons)
        next[chosen] = bytes
        app.send("buttons", next)
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 16
        Glass {
            Layout.preferredWidth: 330
            Layout.fillHeight: true
            implicitHeight: 520
            clip: true
            MouseArt {
                shape: page.dev.art
                anchors.centerIn: parent
                width: 264
                height: 440
                interactive: true
                buttons: page.buttons.map(b => b[0])
                selected: page.chosen
                onPicked: button => { if (page.buttons.some(b => b[0] === button)) page.chosen = button }
            }
        }
        ColumnLayout {
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignTop
            spacing: 16
            Card {
                icon: "mouse"
                title: page.buttons.find(b => b[0] === page.chosen)[1]
                hint: "Aktuell: " + page.describe(page.action)
                Pick {
                    options: page.choices
                    value: page.shortcut ? "shortcut" : page.action.join()
                    fallback: page.describe(page.action)
                    onPicked: value => {
                        page.wantsShortcut = value === "shortcut"
                        if (value !== "shortcut") page.assign(value.split(",").map(Number))
                    }
                }
                Shortcut8 {
                    visible: page.shortcut
                    Layout.fillWidth: true
                    mods: page.action[0] === 2 ? page.action[2] : 0
                    usage: page.action[0] === 2 ? page.action[3] : 0
                    onChanged: (mods, usage) => page.assign([2, 0, mods, usage])
                }
            }
            Card {
                icon: "grid"
                title: "Alle Tasten"
                Column {
                    Layout.fillWidth: true
                    spacing: 2
                    Repeater {
                        model: page.buttons.length
                        Rectangle {
                            id: line
                            required property int index
                            readonly property var button: page.buttons[index]
                            readonly property bool on: page.chosen === button[0]
                            width: parent.width
                            height: 34
                            radius: 10
                            border.width: activeFocus ? 1 : 0
                            border.color: Theme.accent2
                            activeFocusOnTab: true
                            Accessible.role: Accessible.RadioButton
                            Accessible.name: button[1]
                            Accessible.checked: on
                            Keys.onSpacePressed: page.chosen = button[0]
                            color: on ? Theme.tint(Theme.accent, 0.18) : area.containsMouse ? Theme.panelStrong : "transparent"
                            Txt { x: 12; anchors.verticalCenter: parent.verticalCenter; text: line.button[1]; font.weight: 600; font.pixelSize: 13 }
                            Txt {
                                anchors { right: parent.right; rightMargin: 12; left: parent.left; leftMargin: 140; verticalCenter: parent.verticalCenter }
                                horizontalAlignment: Text.AlignRight
                                elide: Text.ElideRight
                                text: page.describe(page.set.buttons[line.button[0]])
                                color: Theme.dim
                                font.pixelSize: 13
                            }
                            MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: page.chosen = line.button[0] }
                        }
                    }
                }
            }
        }
    }
}
