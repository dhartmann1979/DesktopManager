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

    // Seitenrad: 9 und 10 gibt es erst als Tasten, wenn die Prüfung ihre Speicherplätze gefunden hat
    readonly property bool sideWheel: !!page.dev.caps.side_wheel
    readonly property bool sideKnown: buttons.some(b => b[0] === 9)
    readonly property bool side: chosen === 9 || chosen === 10
    readonly property var check: page.dev.side_wheel || ({ phase: "", text: "", seconds: 0 })
    readonly property bool running: ["prepare", "up", "down", "restore", "waiting"].indexOf(check.phase) >= 0
    readonly property bool guided: sideWheel && (running || side && !sideKnown)
    readonly property int shown: running ? (check.phase === "down" ? 10 : 9) : chosen
    readonly property string deviceId: page.dev.id
    readonly property var rows: {
        if (!sideWheel || sideKnown) return buttons
        const at = buttons.findIndex(b => b[0] === 13)
        const list = buttons.slice()
        list.splice(at < 0 ? list.length : at, 0, [9, "Seitenrad"])
        return list
    }
    onRunningChanged: if (running) chosen = 9
    Component.onDestruction: if (running && backend) backend.checkSideWheel(deviceId, false)

    readonly property var choices: {
        const statics = Theme.statics
        const fixed = wheel && page.dev.caps.wheel_fixed
        const list = side ? statics.side_actions.concat(statics.mouse_actions)
                   : !wheel ? statics.mouse_actions
                   : fixed ? statics.wheel_actions : statics.wheel_actions.concat(statics.mouse_actions)
        const result = list.map(a => ({ label: a.label, group: a.group, value: a.bytes.join() }))
        if (!fixed) result.push({ label: "Tastenkürzel …", group: "Tastatur", value: "shortcut" })
        return result
    }
    onChosenChanged: wantsShortcut = false

    function describe(button) {
        const bytes = set.buttons[button]
        if (!bytes) return ""
        const key = bytes.join()
        const own = button === 9 || button === 10 ? Theme.statics.side_actions : []
        const known = own.concat(Theme.statics.mouse_actions, Theme.statics.wheel_actions).find(a => a.bytes.join() === key)
        if (known) return known.label
        if (bytes[0] === 2 && bytes[1] === 0) {
            const names = Object.keys(Theme.statics.modifiers).filter(m => bytes[2] & m).map(m => Theme.statics.modifiers[m])
            if (bytes[3]) names.push(Theme.statics.keys[bytes[3]] || "Taste " + bytes[3])
            return names.join(" + ") || "Kürzel fehlt"
        }
        return "Eigene Funktion der Maus (" + bytes.map(b => b.toString(16).padStart(2, "0")).join(" ") + ")"
    }
    function assign(bytes) {
        const next = Object.assign({}, set.buttons)
        next[chosen] = bytes
        app.send("buttons", next)
    }
    function pick(button) {
        if (!running && page.rows.some(b => b[0] === button || button === 10 && b[0] === 9)) page.chosen = button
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
                // Fest oben, damit das Bild beim Wechsel der Karten daneben nicht springt
                anchors { top: parent.top; topMargin: 48; horizontalCenter: parent.horizontalCenter }
                width: 264
                height: 440
                interactive: true
                enabled: !page.running
                buttons: page.buttons.map(b => b[0]).concat(page.sideWheel && !page.sideKnown ? [9, 10] : [])
                selected: page.shown
                onPicked: button => page.pick(button)
            }
            Txt {
                visible: page.shown === 13
                anchors { top: parent.top; topMargin: 16; horizontalCenter: parent.horizontalCenter }
                text: "Diese Taste sitzt auf der Unterseite."
                color: Theme.dim
                font.pixelSize: 13
            }
        }
        ColumnLayout {
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignTop
            spacing: 16

            Card {
                visible: page.guided
                icon: "refresh"
                title: page.running ? "Seitenrad wird geprüft" : "Seitenrad"
                hint: page.running ? "" : "Scrollt seitlich. Zum Umbelegen fehlt noch eine kurze Prüfung."
                ColumnLayout {
                    id: guide
                    readonly property int stage: ({ prepare: 0, up: 1, down: 2, restore: 3, waiting: 3 })[page.check.phase] || 0
                    readonly property bool turning: page.check.phase === "up" || page.check.phase === "down"
                    Layout.fillWidth: true
                    spacing: 14

                    // Vor der Prüfung: Ergebnis des letzten Versuchs und was gleich geschieht
                    Rectangle {
                        visible: !page.running && page.troubled
                        Layout.fillWidth: true
                        implicitHeight: last.implicitHeight + 24
                        radius: Theme.round(14)
                        color: Theme.tint(Theme.orange, 0.12)
                        border.color: Theme.tint(Theme.orange, 0.45)
                        RowLayout {
                            id: last
                            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 14 }
                            spacing: 12
                            Icon { Layout.alignment: Qt.AlignTop; name: "info"; color: Theme.orange }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 2
                                Txt { Layout.fillWidth: true; text: (page.results[page.check.phase] || [""])[0]; font.weight: 600; wrapMode: Text.Wrap }
                                Txt { Layout.fillWidth: true; text: (page.results[page.check.phase] || ["", ""])[1]; color: Theme.dim; font.pixelSize: 13; wrapMode: Text.Wrap }
                            }
                        }
                    }
                    Txt {
                        visible: !page.running
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        color: Theme.dim
                        font.pixelSize: 13
                        text: "Rapoo verrät nicht, wo die Maus das Seitenrad speichert. Bei der Prüfung liegen kurz die Tasten F13 bis F16 auf vier möglichen Plätzen. "
                            + "Du drehst einmal hoch und einmal runter, danach stellt die App alles zurück."
                    }
                    Pill {
                        visible: !page.running
                        primary: true
                        icon: "refresh"
                        text: page.troubled ? "Noch einmal prüfen" : "Seitenrad prüfen"
                        enabled: page.dev.online
                        onClicked: backend.checkSideWheel(page.deviceId, true)
                    }

                    // Während der Prüfung
                    RowLayout {
                        visible: page.running
                        Layout.fillWidth: true
                        spacing: 16
                        Rectangle {
                            Layout.preferredWidth: 64
                            Layout.preferredHeight: 64
                            radius: Theme.round(18)
                            color: Theme.tint(Theme.accent, guide.turning ? 0.2 : 0.1)
                            border.color: Theme.tint(Theme.accent, guide.turning ? 0.7 : 0.3)
                            clip: true
                            Icon {
                                id: arrow
                                property real shift: 0
                                x: 16
                                y: 16 + (page.check.phase === "up" ? -shift : shift)
                                size: 32
                                stroke: 2
                                name: guide.turning ? "down" : page.check.phase === "waiting" ? "mouse" : "refresh"
                                rotation: page.check.phase === "up" ? 180 : 0
                                color: Theme.accent
                                SequentialAnimation on shift {
                                    running: guide.turning && guide.visible
                                    loops: Animation.Infinite
                                    NumberAnimation { from: -5; to: 7; duration: 650; easing.type: Easing.OutCubic }
                                    NumberAnimation { to: -5; duration: 350; easing.type: Easing.InOutSine }
                                    onRunningChanged: if (!running) arrow.shift = 0
                                }
                            }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 3
                            Txt { Layout.fillWidth: true; text: (page.steps[page.check.phase] || [""])[0]; font.pixelSize: 18; font.family: Theme.display; font.italic: Theme.edgy; font.weight: Theme.bold; wrapMode: Text.Wrap }
                            Txt { Layout.fillWidth: true; text: (page.steps[page.check.phase] || ["", ""])[1]; color: Theme.dim; font.pixelSize: 13; wrapMode: Text.Wrap }
                        }
                    }
                    Rectangle {
                        visible: page.running
                        Layout.fillWidth: true
                        implicitHeight: 4
                        radius: 2
                        color: Theme.track
                        Rectangle {
                            id: rest
                            property real part: 1
                            height: parent.height
                            radius: 2
                            width: parent.width * part
                            color: Theme.accent
                            visible: guide.turning
                        }
                        NumberAnimation { id: countdown; target: rest; property: "part"; from: 1; to: 0; duration: 1000 * page.check.seconds }
                        Connections {
                            target: page
                            function onCheckChanged() {
                                if (page.check.phase === guide.counted) return
                                guide.counted = page.check.phase
                                guide.turning ? countdown.restart() : countdown.stop()
                            }
                        }
                    }
                    property string counted
                    RowLayout {
                        visible: page.running
                        Layout.fillWidth: true
                        spacing: 8
                        Repeater {
                            model: ["Bereit", "Hoch", "Runter", "Fertig"]
                            RowLayout {
                                id: step
                                required property int index
                                required property string modelData
                                readonly property bool passed: index < guide.stage
                                readonly property bool now: index === guide.stage
                                spacing: 6
                                Rectangle {
                                    implicitWidth: 20
                                    implicitHeight: 20
                                    radius: Theme.round(10)
                                    color: step.passed ? Theme.accent : "transparent"
                                    border.color: step.passed || step.now ? Theme.accent : Theme.line
                                    border.width: step.now ? 2 : 1
                                    Icon { visible: step.passed; anchors.centerIn: parent; name: "check"; size: 12; stroke: 3; color: Theme.accentInk }
                                }
                                Txt { visible: step.now || guide.width > 420; text: step.modelData; font.pixelSize: 13; font.weight: step.now ? 600 : 400; color: step.now ? Theme.text : Theme.dim; rightPadding: 4 }
                            }
                        }
                        Item { Layout.fillWidth: true }
                        Pill { text: "Abbrechen"; visible: guide.stage < 3; onClicked: backend.checkSideWheel(page.deviceId, false) }
                    }
                }
            }
            Card {
                visible: !page.guided
                icon: "mouse"
                title: (page.buttons.find(b => b[0] === page.chosen) || ["", ""])[1]
                hint: "Aktuell: " + page.describe(page.chosen)
                Pick {
                    options: page.choices
                    value: page.shortcut ? "shortcut" : page.action.join()
                    fallback: page.describe(page.chosen)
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
                RowLayout {
                    visible: page.side
                    Layout.fillWidth: true
                    spacing: 10
                    Icon { name: page.troubled ? "info" : "check"; size: 18; color: page.troubled ? Theme.orange : Theme.green }
                    Txt {
                        Layout.fillWidth: true
                        text: page.troubled ? page.results[page.check.phase][0] + ". Das frühere Ergebnis gilt weiter."
                            : page.check.phase === "done" ? "Fertig. Beide Richtungen sind erkannt." : "Beide Richtungen sind geprüft."
                        color: Theme.dim
                        font.pixelSize: 13
                        wrapMode: Text.Wrap
                    }
                    Pill { icon: "refresh"; text: "Neu prüfen"; enabled: page.dev.online; onClicked: backend.checkSideWheel(page.deviceId, true) }
                }
            }
            Card {
                icon: "grid"
                title: "Alle Tasten"
                enabled: !page.running
                opacity: enabled ? 1 : 0.55
                Column {
                    Layout.fillWidth: true
                    spacing: 2
                    Repeater {
                        model: page.rows.length
                        Rectangle {
                            id: line
                            required property int index
                            readonly property var button: page.rows[index] || [0, ""]
                            readonly property bool unchecked: button[0] === 9 && !page.sideKnown
                            readonly property bool on: page.shown === button[0] || unchecked && page.shown === 10
                            width: parent.width
                            height: 34
                            radius: Theme.round(10)
                            color: on ? Theme.tint(Theme.accent, 0.18) : area.containsMouse ? Theme.panelStrong : "transparent"
                            border.width: activeFocus ? 1 : 0
                            border.color: Theme.accent2
                            activeFocusOnTab: true
                            Accessible.role: Accessible.RadioButton
                            Accessible.checked: on
                            Accessible.name: button[1]
                            Accessible.onPressAction: page.pick(button[0])
                            // Die Karte darüber wechselt mit, die Zeile soll im Bild bleiben
                            function byKey() { page.pick(button[0]); follow.start() }
                            Timer { id: follow; interval: 40; onTriggered: page.reveal(line) }
                            Keys.onSpacePressed: byKey()
                            Keys.onReturnPressed: byKey()
                            MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: page.pick(line.button[0]) }
                            RowLayout {
                                anchors { fill: parent; leftMargin: 12; rightMargin: line.unchecked ? 4 : 12 }
                                spacing: 8
                                Txt { text: line.button[1]; font.weight: 600; font.pixelSize: 13 }
                                Txt { visible: line.button[0] === 13 && line.width > 400; text: "auf der Unterseite"; color: Theme.dim; font.pixelSize: 12 }
                                Txt {
                                    Layout.fillWidth: true
                                    horizontalAlignment: Text.AlignRight
                                    elide: Text.ElideRight
                                    text: line.unchecked ? (line.width > 400 ? "Seitlich scrollen, noch nicht umbelegbar" : "") : page.describe(line.button[0])
                                    color: Theme.dim
                                    font.pixelSize: 13
                                }
                                Pill { visible: line.unchecked; implicitHeight: 26; text: "Prüfen"; onClicked: page.pick(9) }
                            }
                        }
                    }
                }
            }
        }
    }

    // Überschrift und Erklärung zu jedem Stand der Prüfung
    readonly property var steps: ({
        prepare: ["Einen Moment, noch nicht drehen", "Die Maus wird vorbereitet."],
        up: ["Dreh das Seitenrad jetzt nach oben", "Vom Handgelenk weg. Ein paar Rasten genügen."],
        down: ["Und jetzt nach unten", "Oben ist erkannt. Dreh zum Handgelenk hin."],
        restore: ["Die Maus wird zurückgestellt", "Gleich steht alles wieder wie vorher."],
        waiting: ["Beweg die Maus kurz", "Sie schläft oder antwortet nicht. Sobald sie wach ist, wird sie zurückgestellt."]
    })
    readonly property var results: ({
        nothing: ["Keine Taste kam an", "Wenn du gedreht hast, lässt sich das Seitenrad an diesen Speicherplätzen nicht umbelegen. Alles steht wieder wie vorher."],
        half: ["Nur eine Richtung kam an", "Damit ist nicht sicher, welcher Platz wofür da ist. Alles steht wieder wie vorher."],
        cancelled: ["Abgebrochen", "Alles steht wieder wie vorher."],
        error: ["Die Prüfung hat nicht geklappt", check.text + " Alles steht wieder wie vorher."],
        repaired: ["Eine unterbrochene Prüfung wurde aufgeräumt", "Alles steht wieder wie vorher."],
        lost: ["Eine unterbrochene Prüfung ließ sich nicht ganz aufräumen", "Die Sicherung ist beschädigt. Auf dem Seitenrad liegen vielleicht noch Testtasten. Prüfe es noch einmal und belege es danach neu."]
    })
    readonly property bool troubled: check.phase in results
}
