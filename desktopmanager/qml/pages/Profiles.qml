import QtQuick
import QtQuick.Layouts
import "../components"

// Profile im Speicher des Geräts. Änderungen erscheinen sofort und werden gleich darauf geschrieben.
PageArea {
    id: page
    title: "Profile"
    hint: "Diese Profile liegen im Gerät selbst. Sie gelten auch ohne DesktopManager und an jedem anderen Rechner."
    readonly property var caps: page.dev.caps.profiles || ({ count: 0, buttons: [], lights: [], rates: [] })
    readonly property var set: page.dev.settings
    readonly property var slots: set.profiles || []
    readonly property var files: set.profile_files || []
    readonly property bool busy: set.profile !== undefined
    readonly property bool hosted: !!set.direct
    readonly property bool keyboard: page.dev.kind === "keyboard"
    property int chosen: 0
    property int button: 0
    property bool shifted: false
    property int zone: 0
    property var draft: ({})   // schon gewählt, aber noch nicht vom Gerät bestätigt

    readonly property var slot: slots[chosen] || ({ state: "empty", keys: [], shift: [], lights: [], name: "" })
    readonly property bool readable: slot.state === "own" || slot.state === "factory"
    readonly property bool last: !!slot.enabled && !slots.some((s, i) => i !== chosen && s.enabled)
    readonly property bool held: hosted && active(slot)   // solange die App steuert, kann das Gerät nicht wechseln
    readonly property string part: shifted ? "shift" : "keys"
    readonly property var keys: slotKeys(slot[part] || [], draft[part] || ({}))
    readonly property var action: keys[button] || ({ type: "none" })
    readonly property var light: Object.assign({ effect: "off", color: "#5ac8fa", speed: 80, direction: 1, level: 100 }, (slot.lights || [])[zone], (draft.lights || ({}))[zone])
    readonly property var dpi: draft.dpi || slot.dpi || ({ stages: [], stage: 0, shift: 0 })

    Component.onCompleted: job({ do: "read" })
    onBusyChanged: if (!busy) draft = {}
    onSlotsChanged: if (!started && slots.length) { started = true; chosen = Math.max(0, slots.findIndex(s => active(s))) }
    property bool started: false

    function slotKeys(list, changed) { return list.map((entry, i) => changed[i] || entry) }
    function active(s) { return s.sector === set.onboard || s.state === "factory" && s.slot + 1 === set.onboard }
    function title_(s) { return s.name || "Profil " + (s.slot + 1) }
    function job(values) { app.send("profile", Object.assign({ slot: chosen }, values)) }
    function choose(index) {
        app.settle()   // ein halb getippter Name gehört noch zum vorigen Profil
        draft = {}
        chosen = index
    }
    function edit(changes) {
        const next = Object.assign({}, draft)
        for (const name in changes)
            next[name] = ["keys", "shift", "lights"].indexOf(name) >= 0 ? Object.assign({}, next[name], changes[name]) : changes[name]
        draft = next
        if (!Theme.live) job({ do: "edit", changes: changes })   // beim Ziehen nur zeigen: Der Speicher soll nicht 25-mal je Sekunde beschrieben werden
    }
    function assign(value) { edit({ [part]: { [button]: value } }) }
    function paint(values) { edit({ lights: { [zone]: Object.assign({}, light, values) } }) }
    function setDpi(values) { edit({ dpi: Object.assign({}, dpi, values) }) }

    readonly property var functions: (keyboard ? [] : [[3, "DPI höher"], [4, "DPI niedriger"], [5, "DPI reihum"], [6, "Standard-DPI"], [7, "Zweite DPI, solange gedrückt"],
            [8, "Nächstes Profil"], [9, "Voriges Profil"], [10, "Profile reihum"], [12, "Akkustand zeigen"], [1, "Rad nach links"], [2, "Rad nach rechts"]].map(f => ({ label: f[1], value: f[0] * 256 })))
        .concat(caps.shift ? [{ label: "Zweite Belegung, solange gedrückt (G-Shift)", value: 11 * 256 }] : [])
        .concat(slots.map((s, i) => ({ label: "Profil " + (i + 1) + " wählen", value: 13 * 256 + i + 1 })))
    readonly property var clicks: [["Linksklick", 1], ["Rechtsklick", 2], ["Mittelklick", 4], ["Zurück", 8], ["Vorwärts", 16]].map(c => ({ label: c[0], value: c[1] }))
    readonly property var kinds: [
        { value: "keys", icon: "keyboard", label: "Tastenkürzel" }, { value: "media", icon: "sound", label: "Medientaste" },
        { value: "mouse", icon: "mouse", label: "Mausklick" }, { value: "function", icon: "gear", label: "Funktion des Geräts" },
        { value: "none", icon: "close", label: "Frei" }
    ]
    function capsOf(a) {
        if (a.type !== "keys") return []
        const names = Object.keys(Theme.statics.modifiers).filter(m => a.mods & m).map(m => Theme.statics.modifiers[m])
        if (a.usage) names.push(Theme.statics.keys[a.usage] || "Taste " + a.usage)
        return names
    }
    function labelIn(options, value, other) { const found = options.find(o => o.value === value); return found ? found.label : other }
    function describe(a) {
        switch (a.type) {
        case "keys": return capsOf(a).join(" + ")
        case "media": return labelIn(Theme.statics.consumers, a.usage, "Medientaste " + a.usage)
        case "mouse": return labelIn(clicks, a.button, "Maustaste " + (Math.log2(a.button) + 1))
        case "function": return labelIn(functions, a.code * 256 + (a.data || 0), "Funktion " + a.code)
        case "macro": return "Makro aus einem anderen Programm"
        case "other": return "Unbekannte Belegung"
        }
        return "frei"
    }

    // Solange die App steuert, ruht der Speicher
    Glass {
        visible: page.hosted
        Layout.fillWidth: true
        implicitHeight: note.implicitHeight + 28
        border.color: Theme.tint(Theme.orange, 0.5)
        RowLayout {
            id: note
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 18 }
            spacing: 14
            Icon { name: "info"; color: Theme.orange }
            Txt {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                font.pixelSize: 13
                text: "Zurzeit steuert DesktopManager Licht oder Tasten, deshalb ruhen die Profile. Bearbeiten geht trotzdem. Sie gelten, sobald das Gerät wieder selbst steuert."
            }
            Pill {
                text: "Gerät selbst steuern lassen"
                onClicked: {
                    const state = JSON.parse(studio.json)
                    if (state.on && page.dev.caps.leds && state.skip.indexOf(page.dev.id) < 0) studio.set(JSON.stringify({ skip: state.skip.concat([page.dev.id]) }))
                    if (page.set.g_keys && page.set.g_keys.enabled) app.send("g_keys", Object.assign({}, page.set.g_keys, { enabled: false }))
                    if (page.set.lighting && page.set.lighting.source === "app") app.send("lighting", Object.assign({}, page.set.lighting, { source: "keyboard" }))
                    app.send("direct", false)
                }
            }
        }
    }

    // Die Plätze
    GridLayout {
        Layout.fillWidth: true
        columns: Math.max(1, Math.min(page.slots.length || 1, Math.floor(page.width / 250)))
        columnSpacing: 14
        rowSpacing: 14
        Repeater {
            model: page.slots.length
            Glass {
                id: tile
                required property int index
                readonly property var entry: page.slots[index] || ({ state: "empty", name: "", slot: index })
                readonly property bool on: page.chosen === index
                readonly property bool running: page.active(entry)
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                implicitHeight: 104
                active: on
                opacity: entry.enabled || on ? 1 : 0.65
                activeFocusOnTab: true
                Accessible.role: Accessible.RadioButton
                Accessible.name: page.title_(entry)
                Accessible.checked: on
                Accessible.onPressAction: page.choose(index)
                Keys.onSpacePressed: page.choose(index)
                Column {
                    anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 18 }
                    spacing: 5
                    Txt { text: "Platz " + (tile.index + 1); font.pixelSize: 12; color: Theme.dim }
                    Txt { width: parent.width; text: tile.entry.state === "empty" ? "Leer" : page.title_(tile.entry); font.pixelSize: 18; font.family: Theme.display; font.italic: Theme.edgy; font.weight: Theme.bold; elide: Text.ElideRight }
                    Row {
                        spacing: 7
                        Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 8; height: 8; radius: 4; color: tile.entry.state === "damaged" ? Theme.red : tile.running ? Theme.green : Theme.faint }
                        Txt {
                            font.pixelSize: 13
                            color: Theme.dim
                            text: tile.entry.state === "damaged" ? "Nicht lesbar" : tile.entry.state === "empty" ? "Kein Profil"
                                : tile.running ? page.hosted ? "Gewählt, ruht" : "Aktiv" : tile.entry.enabled ? "Bereit" : "Ausgeschaltet"
                        }
                    }
                }
                MouseArea { anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: page.choose(tile.index) }
            }
        }
    }
    Txt { visible: page.slots.length === 0; Layout.leftMargin: 4; text: page.busy ? "Der Speicher wird gelesen …" : "Der Speicher ließ sich nicht lesen. Benutze das Gerät kurz und öffne die Seite noch einmal."; color: Theme.dim }

    // Das gewählte Profil verwalten
    Card {
        visible: page.slots.length > 0
        icon: "bookmark"
        title: page.slot.state === "empty" ? "Platz " + (page.chosen + 1) + " ist leer" : "Profil verwalten"
        hint: page.slot.state === "empty" ? "Das Gerät überspringt ihn. Kopiere ein anderes Profil hierher, lade eine Sicherung oder lege das Werksprofil an." : page.slot.state === "damaged" ? "Der Inhalt ist beschädigt. Setze das Profil auf Werk zurück oder lade eine Sicherung."
            : page.busy ? "Wird im Gerät gespeichert …" : "Jede Änderung speichert das Gerät sofort."
        extra: Pill {
            readonly property bool running: page.active(page.slot)
            visible: page.readable
            enabled: !running && !page.hosted && !!page.slot.enabled
            primary: !running
            icon: "check"
            text: running ? "Ist aktiv" : "Aktivieren"
            onClicked: app.send("onboard", page.slot.sector)
        }
        RowLayout {
            visible: page.readable
            Layout.fillWidth: true
            spacing: 24
            ColumnLayout {
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                spacing: 6
                Txt { text: "Name"; font.weight: 600 }
                Field {
                    id: name
                    readonly property string stored: page.slot.name || ""
                    maximumLength: 24
                    placeholderText: "Profil " + (page.chosen + 1)
                    text: stored
                    onStoredChanged: text = stored
                    onEditingFinished: if (text.trim() !== stored) page.edit({ name: text.trim() })
                    Connections { target: page; function onChosenChanged() { name.text = Qt.binding(() => name.stored) } }
                }
            }
            Switch8 {
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                label: "Profil eingeschaltet"
                hint: page.active(page.slot) ? "Das aktive Profil bleibt immer an." : "Ausgeschaltete überspringt das Gerät."
                enabled: !page.active(page.slot)
                on: !!page.slot.enabled
                onToggled: value => page.job({ do: "enable", on: value })
            }
        }
        Flow {
            Layout.fillWidth: true
            spacing: 8
            Repeater {
                model: page.readable ? page.slots.length : 0
                Pill {
                    id: copy
                    required property int index
                    property bool armed: false
                    visible: index !== page.chosen
                    danger: armed
                    text: armed ? "Platz " + (index + 1) + " wirklich ersetzen?" : "Auf Platz " + (index + 1) + " kopieren"
                    onClicked: {
                        if (armed || page.slots[index].state === "empty") { page.job({ do: "copy", to: index }); armed = false }
                        else armed = true
                    }
                    Timer { running: copy.armed; interval: 4000; onTriggered: copy.armed = false }
                    Connections { target: page; function onChosenChanged() { copy.armed = false } }
                }
            }
            Pill {
                id: reset
                property bool armed: false
                icon: "undo"
                danger: armed
                text: armed ? "Wirklich zurücksetzen?" : page.slot.state === "empty" ? "Werksprofil anlegen" : "Auf Werk zurücksetzen"
                onClicked: {
                    if (armed || page.slot.state === "empty") { page.job({ do: "reset" }); armed = false }
                    else armed = true
                }
                Timer { running: reset.armed; interval: 4000; onTriggered: reset.armed = false }
                Connections { target: page; function onChosenChanged() { reset.armed = false } }
            }
            Pill {
                id: clear
                property bool armed: false
                visible: page.slot.state !== "empty"
                enabled: !page.last && !page.held
                icon: "trash"
                danger: armed
                text: armed ? "Wirklich löschen?" : "Profil löschen"
                onClicked: {
                    if (armed) page.job({ do: "clear" })
                    armed = !armed
                }
                Timer { running: clear.armed; interval: 4000; onTriggered: clear.armed = false }
                Connections { target: page; function onChosenChanged() { clear.armed = false } }
            }
        }
        Txt {
            visible: page.slot.state !== "empty" && (page.last || page.held)
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            font.pixelSize: 13
            color: Theme.dim
            text: page.last ? "Das letzte eingeschaltete Profil lässt sich nicht löschen." : "Löschen geht hier erst, wenn das Gerät wieder selbst steuert, weil es dabei zu einem anderen Profil wechselt."
        }
    }

    // Tasten
    RowLayout {
        visible: page.readable && page.caps.buttons.length > 0
        Layout.fillWidth: true
        spacing: 16
        Card {
            Layout.preferredWidth: 5
            Layout.alignment: Qt.AlignTop
            icon: "grid"
            title: "Tasten"
            hint: page.shifted ? "Gilt, solange eine Taste mit G-Shift gedrückt ist." : ""
            extra: Segments {
                visible: !!page.caps.shift
                options: [{ label: "Normal", value: false }, { label: "Mit G-Shift", value: true }]
                value: page.shifted
                onPicked: value => page.shifted = value
            }
            Repeater {
                model: page.keys.length
                Rectangle {
                    id: line
                    required property int index
                    readonly property var entry: page.keys[index] || ({ type: "none" })
                    readonly property bool on: page.button === index
                    readonly property var names: page.capsOf(entry)
                    readonly property string label: page.caps.buttons[index] || ""
                    Layout.fillWidth: true
                    implicitHeight: 48
                    radius: Theme.round(14)
                    color: on ? Theme.tint(Theme.accent, 0.18) : over.containsMouse ? Theme.panelStrong : Theme.panel
                    border.width: activeFocus ? 2 : 1
                    border.color: activeFocus ? Theme.accent2 : on ? Theme.tint(Theme.accent, 0.6) : Theme.line
                    activeFocusOnTab: true
                    Accessible.role: Accessible.RadioButton
                    Accessible.checked: on
                    Accessible.name: label + ", " + page.describe(entry)
                    Accessible.onPressAction: page.button = index
                    Keys.onSpacePressed: page.button = index
                    MouseArea { id: over; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: page.button = line.index }
                    RowLayout {
                        anchors { fill: parent; leftMargin: 14; rightMargin: 14 }
                        spacing: 14
                        Txt { Layout.preferredWidth: page.keyboard ? 34 : 110; text: line.label; font.weight: 700; elide: Text.ElideRight }
                        KeyCaps { visible: line.names.length > 0; keys: line.names; strong: line.on }
                        Txt { visible: line.names.length === 0; Layout.fillWidth: true; text: page.describe(line.entry); color: line.entry.type === "none" ? Theme.dim : Theme.text; elide: Text.ElideRight }
                        Item { visible: line.names.length > 0; Layout.fillWidth: true }
                    }
                }
            }
        }
        Card {
            Layout.preferredWidth: 4
            Layout.alignment: Qt.AlignTop
            icon: "bolt"
            title: (page.caps.buttons[page.button] || "Taste") + " belegen"
            hint: "Diese Belegung führt das Gerät selbst aus."
            Flow {
                Layout.fillWidth: true
                spacing: 8
                Repeater {
                    model: page.kinds
                    Pill {
                        required property var modelData
                        text: modelData.label
                        icon: modelData.icon
                        selected: page.action.type === modelData.value
                        onClicked: if (!selected) page.assign({ none: { type: "none" }, keys: { type: "keys", mods: 0, usage: 0x3A + page.button % 12 }, media: { type: "media", usage: 0xCD },
                                                                mouse: { type: "mouse", button: 1 }, function: { type: "function", code: 13, data: 1 } }[modelData.value])
                    }
                }
            }
            Shortcut8 {
                visible: page.action.type === "keys"
                Layout.fillWidth: true
                mods: page.action.mods || 0
                usage: page.action.usage || 0
                onChanged: (mods, usage) => { if (mods || usage) page.assign({ type: "keys", mods: mods, usage: usage }) }
            }
            Pick {
                visible: page.action.type === "media"
                options: Theme.statics.consumers
                value: page.action.usage
                fallback: page.describe(page.action)
                onPicked: value => page.assign({ type: "media", usage: value })
            }
            Pick {
                visible: page.action.type === "mouse"
                options: page.clicks
                value: page.action.button
                fallback: page.describe(page.action)
                onPicked: value => page.assign({ type: "mouse", button: value })
            }
            Pick {
                visible: page.action.type === "function"
                options: page.functions
                value: (page.action.code || 0) * 256 + (page.action.data || 0)
                fallback: page.describe(page.action)
                onPicked: value => page.assign({ type: "function", code: value >> 8, data: value & 255 })
            }
            Txt {
                visible: page.action.type === "macro" || page.action.type === "other"
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.dim
                font.pixelSize: 13
                text: page.describe(page.action) + ". Sie bleibt erhalten, bis du hier etwas anderes wählst."
            }
        }
    }

    // Licht
    Card {
        visible: page.readable && page.caps.lights.length > 0
        icon: "light"
        title: "Licht im Profil"
        hint: "Bei einer Pause dunkelt das Gerät dasselbe Licht auf die Hälfte ab."
        extra: Segments {
            visible: page.caps.lights.length > 1
            options: page.caps.lights.map((l, i) => ({ label: l.label, value: i }))
            value: page.zone
            onPicked: value => page.zone = value
        }
        Flow {
            id: tiles
            Layout.fillWidth: true
            spacing: 10
            readonly property var list: (page.caps.lights[page.zone] || { effects: [] }).effects
            readonly property int fit: Math.max(1, Math.min(list.length, Math.floor((width + spacing) / (112 + spacing))))
            Repeater {
                model: ["static", "breathe", "cycle", "wave", "ripple", "off"].filter(e => tiles.list.indexOf(e) >= 0)
                EffectTile {
                    required property string modelData
                    width: Math.min(190, Math.floor((tiles.width - (tiles.fit - 1) * tiles.spacing) / tiles.fit))
                    effect: modelData
                    tone: page.light.color
                    selected: page.light.effect === modelData
                    onClicked: page.paint({ effect: modelData })
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: 24
            ColorPick {
                visible: ["static", "breathe", "ripple"].indexOf(page.light.effect) >= 0
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                value: page.light.color
                onPicked: color => page.paint({ color: color })
            }
            ColumnLayout {
                visible: ["breathe", "cycle", "wave", "ripple"].indexOf(page.light.effect) >= 0
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                Layout.alignment: Qt.AlignTop
                spacing: 14
                Slide { label: "Tempo"; from: 1; to: 100; value: page.light.speed; format: v => v + " %"; onCommit: value => page.paint({ speed: value }) }
                Slide { visible: page.light.effect !== "ripple"; label: "Helligkeit"; from: 1; to: 100; value: page.light.level; format: v => v + " %"; onCommit: value => page.paint({ level: value }) }
                Segments {
                    visible: page.light.effect === "wave"
                    options: [{ label: "Rechts", value: 1 }, { label: "Links", value: 6 }, { label: "Runter", value: 2 }, { label: "Hoch", value: 7 }]
                    value: page.light.direction
                    onPicked: value => page.paint({ direction: value })
                }
            }
        }
    }

    GridLayout {
        visible: page.readable
        Layout.fillWidth: true
        columns: page.width > 860 && !!page.caps.dpi ? 2 : 1
        columnSpacing: 16
        rowSpacing: 16
        Card {
            visible: !!page.caps.dpi
            Layout.preferredWidth: 1
            Layout.alignment: Qt.AlignTop
            icon: "target"
            title: "DPI-Stufen im Profil"
            hint: "Mit der ersten Auswahl startet das Profil, die zweite gilt, solange die Taste für die zweite DPI gedrückt ist."
            extra: Pill { visible: page.dpi.stages.length < 5; icon: "plus"; text: "Stufe"; onClicked: page.setDpi({ stages: page.dpi.stages.concat([page.dpi.stages[page.dpi.stages.length - 1] || 800]) }) }
            Repeater {
                model: page.dpi.stages.length
                RowLayout {
                    id: stage
                    required property int index
                    Layout.fillWidth: true
                    spacing: 12
                    Slide {
                        label: "Stufe " + (stage.index + 1)
                        logarithmic: true
                        from: page.caps.dpi ? page.caps.dpi.min : 50
                        to: page.caps.dpi ? page.caps.dpi.max : 25600
                        step: page.caps.dpi ? page.caps.dpi.step : 50
                        value: page.dpi.stages[stage.index] || from
                        format: v => v + " DPI"
                        onCommit: value => page.setDpi({ stages: page.dpi.stages.map((old, i) => i === stage.index ? value : old) })
                    }
                    Pill { visible: page.dpi.stages.length > 1; icon: "trash"; Accessible.name: "Stufe " + (stage.index + 1) + " entfernen"; onClicked: page.setDpi({ stages: page.dpi.stages.filter((_, i) => i !== stage.index) }) }
                }
            }
            Segments { options: page.dpi.stages.map((_, i) => ({ label: "Start " + (i + 1), value: i })); value: page.dpi.stage; onPicked: value => page.setDpi({ stage: value }) }
            Segments { options: page.dpi.stages.map((_, i) => ({ label: "Gehalten " + (i + 1), value: i })); value: page.dpi.shift; onPicked: value => page.setDpi({ shift: value }) }
        }
        Card {
            Layout.preferredWidth: 1
            Layout.alignment: Qt.AlignTop
            icon: "bolt"
            title: "Abtastrate im Profil"
            Segments {
                mono: true
                options: page.caps.rates.map(hz => ({ label: hz + " Hz", value: hz }))
                value: page.draft.rate || page.slot.rate
                onPicked: value => page.edit({ rate: value })
            }
        }
    }

    // Sicherungen auf dem Rechner
    Card {
        visible: page.slots.length > 0
        icon: "download"
        title: "Sicherungen auf diesem Rechner"
        hint: "Vor deiner ersten Änderung sichert DesktopManager alle Profile von selbst."
        RowLayout {
            visible: page.readable
            Layout.fillWidth: true
            spacing: 10
            function store() {
                if (!file.text.trim()) return
                page.job({ do: "save", name: file.text.trim() })
                file.clear()
            }
            Field { id: file; placeholderText: "Name der Sicherung"; maximumLength: 40; onAccepted: parent.store() }
            Pill { text: page.files.some(f => f.name === file.text.trim()) ? "Ersetzen" : "Dieses Profil sichern"; icon: "plus"; enabled: file.text.trim() !== ""; onClicked: parent.store() }
        }
        Repeater {
            model: page.files.length
            RowLayout {
                id: saved
                required property int index
                readonly property var entry: page.files[index] || ({ name: "", at: 0 })
                property bool armed: false
                Layout.fillWidth: true
                spacing: 10
                Timer { running: saved.armed; interval: 4000; onTriggered: saved.armed = false }
                Connections { target: page; function onChosenChanged() { saved.armed = false } }
                Icon { name: "bookmark"; size: 16; color: Theme.dim }
                Txt { Layout.fillWidth: true; text: saved.entry.name; elide: Text.ElideRight; font.weight: 600 }
                Txt { text: Qt.formatDateTime(new Date(saved.entry.at * 1000), "dd.MM.yyyy HH:mm"); color: Theme.dim; font.pixelSize: 13 }
                Pill {
                    danger: saved.armed
                    text: saved.armed ? "Platz " + (page.chosen + 1) + " wirklich ersetzen?" : "Auf Platz " + (page.chosen + 1) + " laden"
                    onClicked: {
                        if (saved.armed || page.slot.state === "empty") { page.job({ do: "load", name: saved.entry.name }); saved.armed = false }
                        else saved.armed = true
                    }
                }
                Pill { visible: !saved.entry.original; icon: "trash"; Accessible.name: "Sicherung löschen"; onClicked: page.job({ do: "forget", name: saved.entry.name }) }
            }
        }
    }
}
