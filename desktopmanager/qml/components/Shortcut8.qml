import QtQuick
import QtQuick.Layouts

// Tastenkürzel aufnehmen oder zusammenklicken. ``mods`` ist die HID-Maske.
ColumnLayout {
    id: root
    property int mods: 0
    property int usage: 0
    signal changed(int mods, int usage)
    spacing: 10

    readonly property var caps: {
        const names = [[1, "Strg"], [2, "Umschalt"], [4, "Alt"], [8, "Super"], [64, "AltGr"]].filter(m => root.mods & m[0]).map(m => m[1])
        if (usage) names.push(Theme.statics.keys[usage] || "Taste " + usage)
        return names
    }
    readonly property string label: caps.join(" + ")

    Rectangle {
        id: box
        Layout.fillWidth: true
        implicitHeight: 52
        radius: 14
        color: activeFocus ? Theme.tint(Theme.accent, 0.14) : Theme.field
        border.width: activeFocus ? 2 : 1
        border.color: activeFocus ? Theme.accent : boxArea.containsMouse ? Theme.tint(Theme.accent, 0.45) : Theme.line
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: root.label || "Kürzel aufnehmen"
        Txt {
            anchors.centerIn: parent
            visible: box.activeFocus || !root.label
            text: box.activeFocus ? "Kürzel jetzt drücken" : "Hier klicken und Kürzel drücken"
            font.weight: 600
            color: box.activeFocus ? Theme.accentText : Theme.dim
        }
        // Das Kürzel als Tastenkappen
        Row {
            anchors.centerIn: parent
            visible: !box.activeFocus && root.label !== ""
            spacing: 7
            Repeater {
                model: root.caps
                Row {
                    id: cap
                    required property string modelData
                    required property int index
                    spacing: 7
                    Txt { visible: cap.index > 0; anchors.verticalCenter: parent.verticalCenter; text: "+"; color: Theme.faint }
                    Rectangle {
                        width: Math.max(32, capText.implicitWidth + 20)
                        height: 32
                        radius: 8
                        color: Theme.tint(Theme.text, 0.28)
                        Rectangle {
                            width: parent.width
                            height: 29
                            radius: 8
                            color: Theme.light ? "#ffffff" : Qt.tint(Theme.bg, Theme.tint(Theme.text, 0.14))
                            border.color: Theme.line
                            Txt { id: capText; anchors.centerIn: parent; text: cap.modelData; font.pixelSize: 13; font.weight: 600 }
                        }
                    }
                }
            }
        }
        MouseArea { id: boxArea; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: box.forceActiveFocus() }
        Keys.onPressed: event => {
            event.accepted = true
            const usage = backend.usageOf(event.nativeScanCode)
            if (!usage) return
            const m = event.modifiers
            const mods = (m & Qt.ControlModifier ? 1 : 0) | (m & Qt.ShiftModifier ? 2 : 0) | (m & Qt.AltModifier ? 4 : 0)
                       | (m & Qt.MetaModifier ? 8 : 0) | (m & Qt.GroupSwitchModifier ? 64 : 0)
            box.focus = false
            root.changed(mods, usage)
        }
    }
    Flow {
        Layout.fillWidth: true
        spacing: 6
        Repeater {
            model: [[1, "Strg"], [2, "Umschalt"], [4, "Alt"], [8, "Super"], [64, "AltGr"]]
            Pill {
                required property var modelData
                height: 28
                text: modelData[1]
                selected: root.mods & modelData[0]
                onClicked: root.changed(root.mods ^ modelData[0], root.usage)
            }
        }
    }
    Pick {
        options: Object.keys(Theme.statics.keys).map(u => ({ label: Theme.statics.keys[u], value: Number(u) }))
        value: root.usage
        fallback: "Taste aus der Liste wählen"
        onPicked: value => root.changed(root.mods, value)
    }
}
