import QtQuick
import QtQuick.Shapes

// Tastaturplan mit Vorschau der Beleuchtung. Im Malmodus färbt Ziehen über die Tasten sie ein.
Item {
    id: root
    property string board: "g915"
    property var light: ({ source: "keyboard", effect: "static", color: "#5ac8fa", speed: 50, direction: 1, keys: {}, logo: "#5ac8fa" })
    property string mode: "view" // view, paint, pick
    property var marked: []       // HID-Codes, die hervorgehoben werden (mode pick)
    property bool animate: true
    property var colors: null     // Karte Zone → Farbe aus dem Lichtstudio, geht vor ``light``
    signal painted(var zones)
    signal picked(int usage)

    readonly property var plan: Theme.statics.boards[board] || Theme.statics.boards.full
    readonly property var keys: plan.keys
    readonly property var lamps: plan.lamps // runde Tasten mit Licht
    readonly property real cols: keys.reduce((m, k) => Math.max(m, k.x + k.w), 0)
    readonly property real unit: Math.max(0, width) / (cols + 0.7)
    readonly property real pad: 0.35 * unit // Rand der Platte, dieselbe Zahl steht in tools/tastaturen3d.py
    property real phase: 0
    property var stroke: ({})
    readonly property real rows: keys.reduce((m, k) => Math.max(m, k.y + k.h), 0)
    implicitHeight: unit * (plan.head + rows) + 2 * pad

    readonly property bool shown: visible && Window.visibility !== Window.Hidden && Window.visibility !== Window.Minimized
    readonly property bool moving: animate && shown && Theme.awake && !colors && light.source === "app"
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

    // Leuchtfarbe je Taste, einmal je Bild berechnet
    readonly property var leds: keys.map(key => Qt.color(shade(key)))
    readonly property color logo: Qt.color(colors ? colors[210] || "#000000" : (light.source !== "app" ? Theme.accent2 : light.effect === "off" ? "#00000000" : light.logo || Theme.accent2))
    // Lichtfelder {index, x, y, w, h}: jedes reicht bis zur Mitte der Lücke zum Nachbarn, höchstens 0,22 Breiten.
    // Hat eine Seite nur teilweise Nachbarn, liegt darunter noch ein volles Feld, das neben ihnen hervorschaut.
    readonly property var fields: {
        const wide = [], exact = []
        keys.forEach((key, index) => {
            const start = k => k.x - (k.iso ? 0.25 : 0), left = start(key), w = key.x + key.w - left
            const far = 0.22, all = [far, far, far, far], covered = [0, 0, 0, 0] // links, oben, rechts, unten
            const near = (side, gap, shared) => {
                if (gap < -0.01 || gap >= 2 * far) return
                all[side] = Math.min(all[side], Math.max(0, gap / 2))
                covered[side] += shared
            }
            for (const k of keys) {
                if (k === key) continue
                const high = Math.min(k.y + k.h, key.y + key.h) - Math.max(k.y, key.y), broad = Math.min(k.x + k.w, key.x + key.w) - Math.max(start(k), left)
                if (high > 0) { near(0, left - k.x - k.w, high); near(2, start(k) - key.x - key.w, high) }
                if (broad > 0) { near(1, key.y - k.y - k.h, broad); near(3, k.y - key.y - key.h, broad) }
            }
            const box = d => ({ index: index, x: left - d[0], y: key.y - d[1], w: w + d[0] + d[2], h: key.h + d[1] + d[3] })
            if (covered.some((c, side) => c > 0 && c < (side % 2 ? w : key.h) - 0.01)) wide.push(box([far, far, far, far]))
            exact.push(box(all))
        })
        return wide.concat(exact)
    }

    // Beschriftung in der Leuchtfarbe, so weit aufgehellt, dass sie auf der dunklen Kappe lesbar bleibt
    function ink(led) {
        const a = led.a, mix = (c, idle) => Math.pow(c * a + idle * (1 - a), 2.2)
        const r = mix(led.r, 0.6), g = mix(led.g, 0.63), b = mix(led.b, 0.68)
        const lift = Math.max(0.06, (0.3 - 0.2126 * r - 0.7152 * g - 0.0722 * b))
        const out = c => Math.pow(c + (1 - c) * lift, 1 / 2.2)
        return Qt.rgba(out(r), out(g), out(b), 1)
    }

    // Aufdruck farbiger Kappen, durch die kein Licht kommt
    readonly property var prints: ({ black: "#d9c5b8", grey: "#eceef2", beige: "#26282e" })

    // Unter der Platte: dunkler Grund und die Lichtfelder der Tasten
    Rectangle {
        anchors { fill: parent; margins: 2 }
        radius: root.unit * 0.12
        color: "#07080a"
    }
    Repeater {
        model: root.fields
        Rectangle {
            required property var modelData
            x: root.pad + modelData.x * root.unit
            y: root.pad + (root.plan.head + modelData.y) * root.unit
            width: modelData.w * root.unit
            height: modelData.h * root.unit
            color: root.leds[modelData.index] || "transparent"
        }
    }
    Repeater { // scheint durch die ausgesparten Zeichen der runden Tasten
        model: root.lamps
        Rectangle {
            required property var modelData
            x: root.pad + modelData.x * root.unit
            y: root.pad + (root.plan.head + modelData.y) * root.unit
            width: modelData.w * root.unit
            height: modelData.h * root.unit
            radius: width / 2
            color: root.ink(Qt.color(root.shade(modelData)))
        }
    }
    // Platte, Kappen und runde Tasten als ein Bild aus tools/tastaturen3d.py. Rund um die Kappen ist es durchscheinend.
    Image {
        id: plate
        readonly property real inner: 0.05 // halber Spalt zwischen den Kappen
        readonly property real rim: 0.25 * root.unit // Platz für den Schatten
        anchors { fill: parent; margins: -rim }
        source: "../../assets/keyboard/" + (Theme.statics.boards[root.board] ? root.board : "full") + ".png"
        smooth: true
        mipmap: true
        asynchronous: false
    }
    Repeater {
        model: root.plan.extras.filter(part => part.label && part.kind !== "logo" && root.unit > 20)
        Text {
            required property var modelData
            x: root.pad + modelData.x * root.unit
            y: root.pad + modelData.y * root.unit
            width: modelData.w * root.unit
            height: modelData.h * root.unit
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            text: modelData.label
            color: "#d3d8e2"
            font.family: Theme.sans
            font.weight: 700
            font.pixelSize: Math.max(1, root.unit * 0.21)
        }
    }
    Repeater { // Zeichen oben links, leuchtet in der Farbe des Logos
        model: root.plan.extras.filter(part => part.kind === "logo")
        Shape {
            required property var modelData
            x: root.pad + (modelData.x + 0.06) * root.unit
            y: root.pad + (modelData.y - 0.10) * root.unit
            width: 100
            height: 100
            scale: root.unit * 0.80 / 100
            transformOrigin: Item.TopLeft
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                strokeColor: "transparent"
                fillColor: root.ink(root.logo)
                PathSvg { path: "M50 2A48 48 0 0 0 50 98L50 76A26 26 0 0 1 50 24ZM52 42L98 42L98 86L76 86L76 64L52 64Z" }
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
                required property int index
                readonly property bool marked: modelData.usage > 0 && root.marked.indexOf(modelData.usage) >= 0
                readonly property bool twin: modelData.upper !== "" && root.unit > 20
                readonly property color ink: marked ? "#ffffff" : modelData.cap ? root.prints[modelData.cap] : root.ink(root.leds[index] || Qt.color("#00000000"))
                x: modelData.x * root.unit
                y: modelData.y * root.unit
                width: modelData.w * root.unit
                height: modelData.h * root.unit
                Rectangle {
                    visible: key.marked
                    anchors { fill: parent; margins: root.unit * plate.inner }
                    radius: root.unit * 0.12
                    color: "#b82a22"
                }
                Rectangle { // Nase der Enter-Taste
                    visible: key.marked && key.modelData.iso
                    x: root.unit * (plate.inner - 0.25)
                    y: root.unit * plate.inner
                    width: root.unit * 0.6
                    height: root.unit * (1 - 2 * plate.inner)
                    radius: root.unit * 0.12
                    color: "#b82a22"
                }
                Text { // wie auf der echten Kappe: oben leuchtet das Hauptzeichen
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: root.unit * 0.30 - height / 2
                    visible: root.unit > 20 // darunter unlesbar
                    text: key.modelData.label
                    color: key.ink
                    font.family: Theme.sans
                    font.weight: 600
                    font.pixelSize: Math.max(5, root.unit * (key.modelData.label.length > 3 ? 0.19 : key.modelData.label.length > 1 ? 0.22 : 0.29))
                }
                Text { // das zweite Zeichen ist nur aufgedruckt
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: root.unit * 0.63 - height / 2
                    visible: key.twin
                    text: key.modelData.upper
                    color: key.marked || key.modelData.cap ? key.ink : "#8b919c"
                    font.family: Theme.sans
                    font.weight: 600
                    font.pixelSize: Math.max(5, root.unit * 0.21)
                }
            }
        }
        MouseArea {
            anchors.fill: parent
            anchors.topMargin: -root.plan.head * root.unit // die runden Tasten liegen über dem Feld
            enabled: root.mode !== "view"
            preventStealing: true
            cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
            property var last: null  // letzter Punkt des Strichs
            function hit(mouse) { return keyAt(mouse.x / root.unit, mouse.y / root.unit - root.plan.head) }
            function keyAt(x, y) {
                return root.keys.find(k => x >= k.x && x < k.x + k.w && y >= k.y && y < k.y + k.h)
                    || root.lamps.find(k => x >= k.x && x < k.x + k.w && y >= k.y && y < k.y + k.h)
                    || root.keys.find(k => k.iso && x >= k.x - 0.25 && x < k.x && y >= k.y && y < k.y + 1)
            }
            // Zwischen zwei Mausmeldungen liegen bei schnellen Strichen ganze Tasten, deshalb zählt der Weg dazwischen mit
            function brush(mouse) {
                const to = [mouse.x / root.unit, mouse.y / root.unit - root.plan.head], from = last || to
                const steps = Math.max(1, Math.ceil(Math.hypot(to[0] - from[0], to[1] - from[1]) / 0.2))
                const next = Object.assign({}, root.stroke), before = Object.keys(next).length
                last = to
                for (let i = 0; i <= steps; i++) {
                    const key = keyAt(from[0] + (to[0] - from[0]) * i / steps, from[1] + (to[1] - from[1]) * i / steps)
                    if (key) next[key.zone] = root.brushColor
                }
                if (Object.keys(next).length > before) {
                    root.stroke = next
                    pace.start()
                }
            }
            Timer {
                id: pace
                interval: 60
                onTriggered: if (parent.pressed) { Theme.live = true; root.painted(Object.keys(root.stroke)); Theme.live = false }
            }
            onPressed: mouse => { last = null; if (root.mode === "paint") brush(mouse) }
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
