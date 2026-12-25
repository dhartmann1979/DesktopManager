import QtQuick
import QtQuick.Layouts

// Fertige und eigene Lichter für ein Gerät
Card {
    id: root
    property var dev
    property var light: ({})       // was gerade eingestellt ist
    property string group: ""
    property bool naming: false
    readonly property string caps: JSON.stringify([dev.id, dev.caps.effects, dev.caps.zones])
    readonly property var looks: JSON.parse((caps, revision, backend.looks(dev.id)))
    readonly property var groups: Array.from(new Set(looks.map(l => l.group)))
    readonly property string shown: groups.indexOf(group) >= 0 ? group : groups[0] || ""
    readonly property var others: app.devices.filter(d => d.id !== dev.id && d.vendor === dev.vendor && (d.caps.effects || []).length > 0)
    property int revision: 0        // zählt gespeicherte und gelöschte Vorlagen
    signal picked(var light)
    Connections { target: backend; function onLooksChanged() { root.revision++ } }
    function same(look) {
        if (light.source !== "app") return false
        const short = part => [part.effect, ["static", "breathe", "reactive", "starlight", "ripple"].indexOf(part.effect) >= 0 ? part.color.toLowerCase() : "", part.mode === "dual" ? part.color2.toLowerCase() : ""].join()
        const mine = light.zones || {}, wanted = look.light.zones
        if (short(Object.assign({ mode: "single", color2: "" }, light)) !== short(look.light)) return false
        return Object.keys(wanted).length === Object.keys(mine).length && Object.keys(wanted).every(k => mine[k] && short(mine[k]) === short(wanted[k]))
    }
    icon: "gallery"
    title: "Lichtvorlagen"
    hint: "Ein Klick stellt " + ((dev.caps.zones || []).length ? "alle Zonen" : "das Licht") + " ein. Das Gerät spielt es selbst ab, auch ohne DesktopManager."
    extra: Pill { visible: !root.naming; icon: "plus"; text: "Jetziges Licht speichern"; enabled: root.light.source === "app" && root.light.effect !== "keys"; onClicked: { root.naming = true; naming.forceActiveFocus() } }

    RowLayout {
        visible: root.naming
        Layout.fillWidth: true
        spacing: 8
        Field { id: naming; Layout.fillWidth: true; maximumLength: 24; placeholderText: "Name deiner Vorlage"; onAccepted: store.clicked() }
        Pill {
            id: store
            primary: true
            text: "Speichern"
            enabled: naming.text.trim() !== ""
            onClicked: {
                if (naming.text.trim() === "") return
                backend.saveLook(root.dev.id, naming.text)
                naming.text = ""
                root.naming = false
                root.group = "Eigene"
            }
        }
        Pill { text: "Abbrechen"; onClicked: root.naming = false }
    }
    Flow {
        Layout.fillWidth: true
        spacing: 6
        Repeater {
            model: root.groups
            Pill { required property string modelData; text: modelData; selected: root.shown === modelData; onClicked: root.group = modelData }
        }
    }
    Flow {
        id: tiles
        Layout.fillWidth: true
        spacing: 10
        readonly property int fit: Math.max(1, Math.floor((width + spacing) / (150 + spacing)))
        Repeater {
            model: root.looks.filter(l => l.group === root.shown)
            Rectangle {
                id: tile
                required property var modelData
                readonly property bool on: root.same(modelData)
                width: Math.min(230, Math.floor((tiles.width - (tiles.fit - 1) * tiles.spacing) / tiles.fit))
                height: 74
                radius: Theme.round(14)
                color: on ? Theme.tint(Theme.accent, 0.18) : area.containsMouse ? Theme.panelStrong : Theme.panel
                border.width: on || activeFocus ? 2 : 1
                border.color: activeFocus ? Theme.accent2 : on ? Theme.accent : Theme.line
                activeFocusOnTab: true
                Accessible.role: Accessible.RadioButton
                Accessible.name: "Lichtvorlage " + modelData.name
                Accessible.checked: on
                Keys.onSpacePressed: root.picked(modelData.light)
                Keys.onReturnPressed: root.picked(modelData.light)
                Row {
                    id: bar
                    anchors { left: parent.left; right: parent.right; top: parent.top; margins: 10 }
                    height: 22
                    spacing: 3
                    Repeater {
                        model: tile.modelData.colors
                        Rectangle {
                            required property string modelData
                            width: (bar.width - (tile.modelData.colors.length - 1) * bar.spacing) / tile.modelData.colors.length
                            height: 22
                            radius: 4
                            color: modelData
                            border.color: Theme.tint(Theme.text, 0.2)
                        }
                    }
                }
                Txt {
                    anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 10 }
                    horizontalAlignment: Text.AlignHCenter
                    text: tile.modelData.name
                    font.pixelSize: 13
                    font.weight: 600
                    elide: Text.ElideRight
                }
                MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.picked(tile.modelData.light) }
                Pill {
                    visible: tile.modelData.own && (area.containsMouse || over.hovered)
                    anchors { right: parent.right; top: parent.top; margins: 4 }
                    icon: "trash"
                    text: ""
                    danger: true
                    Accessible.name: "Lichtvorlage " + tile.modelData.name + " löschen"
                    onClicked: backend.deleteLook(tile.modelData.name)
                    HoverHandler { id: over }
                }
            }
        }
    }
    Pill {
        visible: root.others.length > 0 && root.light.source === "app" && root.light.effect !== "keys"
        icon: "light"
        text: "Dieses Licht auch auf " + (root.others.length === 1 ? root.others[0].name : root.others.length + " weitere Geräte dieser Marke") + " übertragen"
        onClicked: backend.shareLight(root.dev.id)
    }
}
