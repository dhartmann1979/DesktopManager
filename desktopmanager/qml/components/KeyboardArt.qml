import QtQuick

// Tastaturplan mit Vorschau der Beleuchtung. Im Malmodus färbt Ziehen über die Tasten sie ein.
Item {
    id: root
    property string board: "g915"
    property var light: ({ source: "keyboard", effect: "static", color: "#5ac8fa", speed: 50, direction: 1, keys: {}, logo: "#5ac8fa" })
    property string mode: "view" // view, paint, pick
    property var marked: []       // HID-Codes, die hervorgehoben werden (mode pick)
    property bool animate: true
    property var colors: null    // Karte Zone → Farbe aus dem Lichtstudio, geht vor ``light``
    property real pad: 14
    signal painted(var zones)
    signal picked(int usage)

    readonly property var plan: Theme.statics.boards[board] || Theme.statics.boards.full
    readonly property var keys: plan.keys
    readonly property real cols: keys.reduce((m, k) => Math.max(m, k.x + k.w), 0)
    readonly property real unit: (width - 2 * pad) / cols
    property real phase: 0
    property var stroke: ({})
    readonly property real rows: keys.reduce((m, k) => Math.max(m, k.y + k.h), 0)
    implicitHeight: unit * (plan.head + rows) + 2 * pad

    readonly property bool moving: animate && visible && !colors && Theme.awake && light.source === "app"
                                   && ["breathe", "cycle", "wave", "ripple"].indexOf(light.effect) >= 0
    Timer {
        interval: 40
        repeat: true
        running: root.moving
        onTriggered: root.phase += 0.04 * (0.05 + root.light.speed / 100 * 0.95)
    }

    function shade(key) {
        if (colors) return colors[key.zone] || "#000000"
        if (light.source !== "app") return Theme.tint(Theme.accent2, 0.75)
        switch (light.effect) {
        case "off": return "#00000000"
        case "keys": return stroke[key.zone] || light.keys[key.zone] || light.color
        case "breathe": return Theme.tint(Qt.color(light.color), 0.15 + 0.85 * (0.5 + 0.5 * Math.cos(phase * 6.28)))
        case "cycle": return Qt.hsva((phase * 0.5) % 1, 0.85, 1, 1)
        case "wave": {
            const along = { 1: key.x, 6: -key.x, 2: key.y * 3, 7: -key.y * 3 }[light.direction] ?? key.x
            return Qt.hsva((((phase * 0.8 - along / cols) % 1) + 1) % 1, 0.85, 1, 1)
        }
        case "ripple": {
            const d = Math.hypot(key.x - cols / 2.6, (key.y - 3) * 1.2)
            const wave = Math.max(0, 1 - Math.abs(d - (phase * 9) % 14) / 1.8)
            return Theme.tint(Qt.color(light.color), 0.12 + 0.88 * wave)
        }
        }
        return light.color
    }

    Rectangle {
        anchors.fill: parent
        radius: 16
        gradient: Gradient {
            GradientStop { position: 0; color: "#2a3350" }
            GradientStop { position: 0.12; color: "#171e33" }
            GradientStop { position: 1; color: "#0b101e" }
        }
        border.color: Qt.rgba(1, 1, 1, 0.22)
    }
    // Logo, runde Tasten und Lautstärkerolle über den Tasten
    Repeater {
        model: root.plan.extras
        Rectangle {
            id: extra
            required property var modelData
            readonly property color led: modelData.kind === "logo" && root.colors ? root.colors[210] || Theme.faint : modelData.kind === "logo" && root.light.source === "app" && root.light.effect !== "off"
                                         ? root.light.logo || Theme.accent2 : Theme.accent2
            x: root.pad + modelData.x * root.unit
            y: root.pad + modelData.y * root.unit
            width: modelData.w * root.unit
            height: modelData.h * root.unit
            radius: modelData.kind === "roller" ? root.unit * 0.12 : height / 2
            color: modelData.kind === "logo" ? "transparent" : "#1b2338"
            border.width: modelData.kind === "logo" ? 0 : 1
            border.color: Qt.rgba(1, 1, 1, 0.22)
            Row {
                visible: extra.modelData.kind === "roller"
                anchors.centerIn: parent
                spacing: Math.max(1, root.unit * 0.06)
                Repeater {
                    model: extra.modelData.kind === "roller" ? Math.floor(extra.modelData.w * 7) : 0
                    Rectangle { width: Math.max(1, root.unit * 0.05); height: extra.height * 0.72; color: Qt.rgba(1, 1, 1, 0.25) }
                }
            }
            Text {
                anchors.centerIn: parent
                visible: root.unit > 20 || extra.modelData.kind === "logo"
                text: extra.modelData.label
                color: extra.modelData.kind === "logo" ? extra.led : Qt.rgba(1, 1, 1, 0.7)
                font.family: Theme.sans
                font.weight: 700
                font.pixelSize: root.unit * (extra.modelData.kind === "logo" ? 0.62 : 0.24)
            }
        }
    }
    Item {
        id: field
        x: root.pad
        y: root.pad + root.plan.head * root.unit
        width: parent.width - 2 * root.pad
        height: root.rows * root.unit

        Repeater {
            model: root.keys
            Item {
                id: key
                required property var modelData
                readonly property color led: root.shade(modelData)
                readonly property bool marked: root.marked.indexOf(modelData.usage) >= 0 && modelData.usage > 0
                x: modelData.x * root.unit
                y: modelData.y * root.unit
                width: modelData.w * root.unit
                height: modelData.h * root.unit
                // Schein um die Taste
                Rectangle {
                    anchors.fill: parent
                    anchors.margins: -1
                    radius: root.unit * 0.24
                    color: key.led
                    opacity: 0.28
                }
                Rectangle {
                    anchors.fill: parent
                    anchors.margins: Math.max(1, root.unit * 0.05)
                    radius: root.unit * 0.17
                    color: key.marked ? Theme.tint(Theme.red, 0.45) : "#0d1322"
                    border.width: Math.max(1, root.unit * 0.04)
                    border.color: key.marked ? Theme.red : key.led
                    Text {
                        anchors.centerIn: parent
                        visible: root.unit > 20 // darunter unlesbar
                        text: key.modelData.label
                        color: key.marked ? "#ffffff" : key.led
                        font.family: Theme.sans
                        font.weight: 600
                        font.pixelSize: Math.max(5, root.unit * (key.modelData.label.length > 3 ? 0.22 : 0.32))
                    }
                }
            }
        }
        MouseArea {
            anchors.fill: parent
            enabled: root.mode !== "view"
            preventStealing: true
            cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
            function hit(mouse) {
                const x = mouse.x / root.unit, y = mouse.y / root.unit
                return root.keys.find(k => x >= k.x && x < k.x + k.w && y >= k.y && y < k.y + k.h)
            }
            function brush(mouse) {
                const key = hit(mouse)
                if (key && !root.stroke[key.zone]) {
                    const next = Object.assign({}, root.stroke)
                    next[key.zone] = root.brushColor
                    root.stroke = next
                    pace.start()
                }
            }
            Timer {
                id: pace
                interval: 60
                onTriggered: if (parent.pressed) { Theme.live = true; root.painted(Object.keys(root.stroke)); Theme.live = false }
            }
            onPressed: mouse => { if (root.mode === "paint") brush(mouse) }
            onPositionChanged: mouse => { if (root.mode === "paint") brush(mouse) }
            onReleased: {
                if (root.mode !== "paint") return
                const zones = Object.keys(root.stroke)
                if (zones.length) root.painted(zones)
                root.stroke = ({})
            }
            onClicked: mouse => {
                const key = hit(mouse)
                if (root.mode === "pick" && key && key.usage) root.picked(key.usage)
            }
        }
    }
    property string brushColor: "#ff453a"
}
