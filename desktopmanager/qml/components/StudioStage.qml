import QtQuick

// Alle Geräte mit Licht auf einer Fläche, gemessen in Tastenbreiten. Zeigt das laufende Bild und nimmt Malen,
// Auswählen und Verschieben entgegen.
Item {
    id: root
    property var devices: []        // Geräte mit caps.leds
    property var places: ({})       // Gerät → [x, y]
    property var skip: []
    property string tool: "area"    // paint, area, move
    property var targets: null      // Auswahl der gewählten Ebene: null oder {Gerät: null | [LEDs]}
    property bool marking: true
    property string brushColor: "#ff453a"
    signal painted(var strokes, bool erase)  // {Gerät: [LEDs]}
    signal chosen(var targets, bool more)
    signal moved(string device, real x, real y)
    signal turned(string device, real turn)

    // Schreibtisch: Maße und Raster in Zentimetern, gedreht wird um die Mitte des Geräts
    property var turns: ({})
    property var desk: ({ width: 160, depth: 80, snap: 2 })
    property string picked: ""      // angetipptes Gerät beim Anordnen
    readonly property bool table: tool === "move"
    readonly property real cm: 1 / 1.905
    readonly property var chosenDevice: shown.find(d => d.id === picked) || null
    function turnOf(id) { return turns[id] || 0 }
    // Platz, den ein gedrehtes Gerät braucht: [links, oben, Breite, Höhe]
    function box(dev, at) {
        const s = dev.caps.leds.size, a = turnOf(dev.id) * Math.PI / 180, c = Math.abs(Math.cos(a)), n = Math.abs(Math.sin(a))
        const w = s[0] * c + s[1] * n, h = s[0] * n + s[1] * c
        return [at[0] + (s[0] - w) / 2, at[1] + (s[1] - h) / 2, w, h]
    }
    // Der nächste Platz auf dem Raster, der noch auf dem Tisch liegt
    function settle(dev, x, y) {
        const b = box(dev, [x, y]), step = desk.snap * cm
        const fit = (v, size, room) => {
            const on = step ? Math.round(v / step) * step : v
            return Math.max(0, Math.min(Math.max(0, room - size), on))
        }
        return [x + fit(b[0], b[2], desk.width * cm) - b[0], y + fit(b[1], b[3], desk.depth * cm) - b[1]]
    }
    function nudge(dx, dy) {
        if (!chosenDevice) return
        const p = places[picked], step = Math.max(1, desk.snap) * cm, to = settle(chosenDevice, p[0] + dx * step, p[1] + dy * step)
        moved(picked, to[0], to[1])
    }
    activeFocusOnTab: table
    Keys.enabled: table
    Keys.onLeftPressed: nudge(-1, 0)
    Keys.onRightPressed: nudge(1, 0)
    Keys.onUpPressed: nudge(0, -1)
    Keys.onDownPressed: nudge(0, 1)
    Keys.onPressed: event => {
        if (event.key !== Qt.Key_R || !chosenDevice) return
        turned(picked, turnOf(picked) + (event.modifiers & Qt.ShiftModifier ? -15 : 15))
        event.accepted = true
    }

    property var frame: ({})
    property var stroke: ({})
    property int strokeCount: 0
    property var drag: null         // {device, x, y}
    readonly property real slack: 1.6

    readonly property var shown: devices.filter(d => !!places[d.id])
    readonly property var bounds: {
        let left = 1e9, top = 1e9, right = -1e9, bottom = -1e9
        shown.forEach(d => {
            const b = box(d, places[d.id])
            left = Math.min(left, b[0]); top = Math.min(top, b[1])
            right = Math.max(right, b[0] + b[2]); bottom = Math.max(bottom, b[1] + b[3])
        })
        if (table) {
            left = Math.min(left, 0); top = Math.min(top, 0)
            right = Math.max(right, desk.width * cm); bottom = Math.max(bottom, desk.depth * cm)
        }
        return shown.length ? { x: left - slack, y: top - slack, w: right - left + 2 * slack, h: bottom - top + 2 * slack + 1 } : { x: 0, y: 0, w: 20, h: 10 }
    }
    readonly property real unit: Math.min(width / bounds.w, height / bounds.h, 46)
    readonly property real shiftX: (width - bounds.w * unit) / 2 - bounds.x * unit
    readonly property real shiftY: (height - bounds.h * unit) / 2 - bounds.y * unit

    // Rechteck je LED auf der Fläche: Tasten in ihrer echten Größe, alles andere als Kästchen. Gedreht um die eigene Mitte
    readonly property var spots: {
        const found = []
        shown.forEach(d => {
            const place = places[d.id], rects = {}, turn = turnOf(d.id), a = turn * Math.PI / 180
            const sin = Math.sin(a), cos = Math.cos(a), across = d.caps.leds.size[0] / 2, down = d.caps.leds.size[1] / 2
            if (d.caps.leds.kind === "keys") {
                const plan = Theme.statics.boards[d.art] || Theme.statics.boards.full
                plan.keys.concat(plan.lamps).forEach(k => rects[k.zone] = [k.x, plan.head + k.y, k.w, k.h])
            }
            d.caps.leds.list.forEach(led => {
                const r = rects[led[0]] || [led[1] - 0.5, led[2] - 0.5, 1, 1]
                const dx = r[0] + r[2] / 2 - across, dy = r[1] + r[3] / 2 - down
                found.push({ device: d.id, led: led[0], turn: turn, w: r[2], h: r[3], sin: sin, cos: cos,
                             x: place[0] + across + dx * cos - dy * sin - r[2] / 2, y: place[1] + down + dx * sin + dy * cos - r[3] / 2 })
            })
        })
        return found
    }
    function inTargets(spot) {
        if (!targets) return true
        if (!(spot.device in targets)) return false
        return targets[spot.device] === null || targets[spot.device].indexOf(spot.led) >= 0
    }
    readonly property var markers: marking && targets ? spots.filter(inTargets) : []

    // Dunkle Unterlage in jedem Farbschema, sonst wirkt kein Licht
    Rectangle {
        anchors.fill: parent
        radius: 14
        color: "#080c18"
        border.color: Qt.rgba(1, 1, 1, 0.08)
    }
    // Schreibtisch von oben mit Raster, nur beim Anordnen
    Rectangle {
        id: tableTop
        visible: root.table
        x: root.shiftX
        y: root.shiftY
        width: root.desk.width * root.cm * root.unit
        height: root.desk.depth * root.cm * root.unit
        radius: 8
        color: "#111a2e"
        border.color: Qt.rgba(1, 1, 1, 0.28)
        Canvas {
            id: raster
            anchors.fill: parent
            readonly property real step: Math.max(root.desk.snap, 2)
            readonly property string look: [step, root.unit, width, height].join()
            onLookChanged: requestPaint()
            onVisibleChanged: requestPaint()
            onPaint: {
                const c = getContext("2d"), part = root.cm * root.unit
                c.reset()
                c.lineWidth = 1
                // feine Linien im Raster, sobald sie nicht ineinander laufen, kräftige alle 10 cm
                let fine = step
                while (fine * part < 7) fine *= 2
                const draw = (every, tone) => {
                    c.strokeStyle = tone
                    c.beginPath()
                    for (let x = every; x < root.desk.width; x += every) { const at = Math.round(x * part) + 0.5; c.moveTo(at, 0); c.lineTo(at, height) }
                    for (let y = every; y < root.desk.depth; y += every) { const at = Math.round(y * part) + 0.5; c.moveTo(0, at); c.lineTo(width, at) }
                    c.stroke()
                }
                if (10 % fine === 0) draw(fine, "rgba(150,180,255,0.10)")
                draw(10, "rgba(150,180,255,0.24)")
            }
        }
        Txt {
            anchors { bottom: parent.bottom; bottomMargin: 6; horizontalCenter: parent.horizontalCenter }
            text: "Hier sitzt du"
            font.pixelSize: 12
            color: "#8b98b8"
        }
        Txt {
            anchors { bottom: parent.bottom; left: parent.left; margins: 8 }
            text: root.desk.width + " × " + root.desk.depth + " cm"
            font.pixelSize: 12
            font.family: Theme.mono
            color: "#8b98b8"
        }
    }
    Timer {
        interval: 45
        repeat: true
        triggeredOnStart: true
        running: root.visible && root.shown.length > 0 && !!root.Window.window && root.Window.window.visible && root.Window.window.visibility !== Window.Minimized
        onTriggered: root.frame = JSON.parse(studio.frame())
    }

    Repeater {
        model: root.shown.length
        Item {
            id: unitItem
            required property int index
            readonly property var dev: root.shown[index]
            readonly property var place: root.drag && root.drag.device === dev.id ? [root.drag.x, root.drag.y] : root.places[dev.id]
            readonly property var size: dev.caps.leds.size
            readonly property string kind: dev.caps.leds.kind
            readonly property var colors: root.frame[dev.id] || ({})
            readonly property bool resting: root.skip.indexOf(dev.id) >= 0
            x: root.shiftX + place[0] * root.unit
            y: root.shiftY + place[1] * root.unit
            width: size[0] * root.unit
            height: size[1] * root.unit
            rotation: root.turnOf(dev.id)
            opacity: resting ? 0.35 : 1

            Rectangle {   // das angetippte Gerät
                visible: root.table && root.picked === unitItem.dev.id
                anchors { fill: parent; margins: -root.unit * 0.9 }
                radius: root.unit
                color: Theme.tint(Theme.accent, 0.12)
                border { color: Theme.accent; width: 2 }
            }

            // Farbiger Schein auf dem Tisch
            Repeater {
                model: unitItem.kind === "keys" ? 5 : 0
                Rectangle {
                    id: glow
                    required property int index
                    function tone(zone, other) { return Theme.tint(Qt.color(unitItem.colors[zone] || unitItem.colors[other] || "#000000"), 0.045 + 0.02 * index) }
                    anchors { fill: board; margins: -root.unit * (0.95 - 0.18 * index) }
                    radius: root.unit * (1.3 - 0.12 * index)
                    gradient: Gradient {
                        orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: glow.tone(1, 1) }
                        GradientStop { position: 0.3; color: glow.tone(7, 1) }
                        GradientStop { position: 0.55; color: glow.tone(12, 1) }
                        GradientStop { position: 1; color: glow.tone(91, 12) }
                    }
                }
            }
            KeyboardArt {
                id: board
                visible: unitItem.kind === "keys"
                x: -pad
                y: -pad
                width: unitItem.kind === "keys" ? (cols + 0.7) * root.unit : 0
                height: implicitHeight
                board: unitItem.dev.art || "full"
                colors: unitItem.colors
            }
            MouseArt {
                visible: unitItem.kind === "mouse"
                anchors.centerIn: parent
                width: 4.4 * root.unit
                height: width * 400 / 240
                shape: visible ? unitItem.dev.art || "slim" : "slim"
                buttons: [0, 1, 2, 7, 8]
                lettering: Theme.statics.lettering[unitItem.dev.vendor] || ""
                glow: unitItem.kind === "mouse" ? unitItem.colors[unitItem.dev.caps.leds.list[0][0]] || Theme.accent : Theme.accent
            }
            Rectangle {
                visible: unitItem.kind === "mousemat" || unitItem.kind === "matrix"
                anchors { fill: parent; margins: unitItem.kind === "matrix" ? -root.unit * 0.3 : 0 }
                radius: root.unit * 0.6
                color: "#0d1322"
                border.color: Qt.rgba(1, 1, 1, 0.18)
            }
            RenderArt {
                visible: unitItem.kind === "headset"
                anchors.centerIn: parent
                width: visible ? 7.2 * root.unit : 1
                height: width
                shape: visible ? unitItem.dev.art || "headset" : "headset"
                glow: visible ? unitItem.colors[unitItem.dev.caps.leds.list[0][0]] || "#000000" : "#000000"
                lit: visible
            }
            // Einzelne LEDs, wo keine Tasten gezeichnet sind
            Repeater {
                model: unitItem.kind === "keys" ? [] : unitItem.dev.caps.leds.list
                Item {
                    id: dot
                    required property var modelData
                    readonly property color tone: unitItem.colors[modelData[0]] || "#000000"
                    x: modelData[1] * root.unit
                    y: modelData[2] * root.unit
                    Rectangle {
                        anchors.centerIn: parent
                        width: root.unit * 1.5; height: width; radius: width / 2
                        color: Theme.tint(dot.tone, 0.28)
                    }
                    Rectangle {
                        anchors.centerIn: parent
                        width: root.unit * 0.74; height: width; radius: width * 0.32
                        color: dot.tone
                        border.color: Qt.rgba(1, 1, 1, 0.35)
                    }
                }
            }
            Txt {
                visible: !root.table || unitItem.width > 70 || root.picked === unitItem.dev.id
                anchors { top: unitItem.kind === "keys" ? board.bottom : parent.bottom; topMargin: root.unit * 0.28; horizontalCenter: parent.horizontalCenter }
                text: unitItem.dev.name.replace(/^(Logitech|Razer|SteelSeries|Rapoo|ASUS ROG) /, "") + (unitItem.resting ? " · ausgenommen" : unitItem.dev.online ? "" : " · schläft")
                width: parent.width + 2.4 * root.unit
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                font.pixelSize: Math.max(12, Math.min(14, root.unit * 0.5))
                font.weight: 500
                color: "#b9c3da"
            }
        }
    }

    // Womit die gewählte Ebene malt
    Repeater {
        model: root.markers.length
        Rectangle {
            required property int index
            readonly property var spot: root.markers[index] || ({ x: 0, y: 0, w: 0, h: 0 })
            x: root.shiftX + spot.x * root.unit + 1
            y: root.shiftY + spot.y * root.unit + 1
            width: spot.w * root.unit - 2
            height: spot.h * root.unit - 2
            rotation: spot.turn || 0
            radius: root.unit * 0.2
            color: Qt.rgba(1, 1, 1, 0.2)
        }
    }
    // Der laufende Pinselstrich
    Repeater {
        model: root.strokeCount
        Rectangle {
            required property int index
            readonly property var spot: Object.values(root.stroke)[index] || ({ x: 0, y: 0, w: 0, h: 0 })
            x: root.shiftX + spot.x * root.unit + 1
            y: root.shiftY + spot.y * root.unit + 1
            width: spot.w * root.unit - 2
            height: spot.h * root.unit - 2
            rotation: spot.turn || 0
            radius: root.unit * 0.2
            color: Theme.tint(Qt.color(root.brushColor), 0.55)
            border.color: root.brushColor
        }
    }
    Rectangle {
        id: band
        visible: area.pressed && root.tool === "area" && (width > 3 || height > 3)
        color: Theme.tint(Theme.accent, 0.16)
        border.color: Theme.accent
        radius: 4
    }

    // Striche und Verschieben wirken schon beim Ziehen, gespeichert wird beim Loslassen
    Timer {
        id: pace
        interval: 50
        onTriggered: {
            if (!area.pressed) return
            Theme.live = true
            area.report()
            Theme.live = false
        }
    }
    MouseArea {
        id: area
        anchors.fill: parent
        preventStealing: true
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        cursorShape: root.tool === "move" ? (pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor) : root.tool === "paint" ? Qt.PointingHandCursor : Qt.CrossCursor
        property bool erasing: false
        property real startX: 0
        property real startY: 0
        function across(mouse) { return [(mouse.x - root.shiftX) / root.unit, (mouse.y - root.shiftY) / root.unit] }
        function spotAt(at) { return root.spots.find(s => {
            const dx = at[0] - s.x - s.w / 2, dy = at[1] - s.y - s.h / 2
            return Math.abs(dx * s.cos + dy * s.sin) <= s.w / 2 && Math.abs(dy * s.cos - dx * s.sin) <= s.h / 2
        }) }
        function deviceAt(at) {
            return root.shown.find(d => {
                const b = root.box(d, root.places[d.id])
                return at[0] >= b[0] - 0.4 && at[0] < b[0] + b[2] + 0.4 && at[1] >= b[1] - 0.4 && at[1] < b[1] + b[3] + 1
            })
        }
        function report() {
            if (root.tool === "paint") {
                const found = {}
                Object.values(root.stroke).forEach(s => (found[s.device] = found[s.device] || []).push(s.led))
                if (Object.keys(found).length) root.painted(found, erasing)
            } else if (root.tool === "move" && root.drag && (root.drag.x !== root.drag.fromX || root.drag.y !== root.drag.fromY)) {
                root.moved(root.drag.device, root.drag.x, root.drag.y)
            }
        }
        property var last: null  // letzter Punkt des Strichs
        // Zwischen zwei Mausmeldungen liegen bei schnellen Strichen ganze Tasten, deshalb zählt der Weg dazwischen mit
        function brush(mouse) {
            const to = across(mouse), from = last || to
            const steps = Math.max(1, Math.ceil(Math.hypot(to[0] - from[0], to[1] - from[1]) / 0.2))
            const next = Object.assign({}, root.stroke)
            last = to
            for (let i = 0; i <= steps; i++) {
                const spot = spotAt([from[0] + (to[0] - from[0]) * i / steps, from[1] + (to[1] - from[1]) * i / steps])
                if (spot) next[spot.device + "/" + spot.led] = spot
            }
            if (Object.keys(next).length === root.strokeCount) return
            root.stroke = next
            root.strokeCount = Object.keys(next).length
        }
        function stretch(mouse) {
            band.x = Math.min(startX, mouse.x); band.y = Math.min(startY, mouse.y)
            band.width = Math.abs(mouse.x - startX); band.height = Math.abs(mouse.y - startY)
        }
        onPressed: mouse => {
            startX = mouse.x; startY = mouse.y
            last = null
            erasing = mouse.button === Qt.RightButton
            if (root.tool === "paint") brush(mouse)
            else if (root.tool === "area") stretch(mouse)
            else {
                const dev = deviceAt(across(mouse))
                root.picked = dev ? dev.id : ""
                root.forceActiveFocus()
                root.drag = dev ? { device: dev.id, x: root.places[dev.id][0], y: root.places[dev.id][1], fromX: root.places[dev.id][0], fromY: root.places[dev.id][1] } : null
            }
        }
        onPositionChanged: mouse => {
            if (!pressed) return
            if (root.tool !== "area" && !pace.running) pace.start()
            if (root.tool === "paint") brush(mouse)
            else if (root.tool === "area") stretch(mouse)
            else if (root.drag) {
                const dev = root.shown.find(d => d.id === root.drag.device)
                if (!dev || Math.abs(mouse.x - startX) + Math.abs(mouse.y - startY) < 3 && root.drag.x === root.drag.fromX) return
                const to = root.settle(dev, root.drag.fromX + (mouse.x - startX) / root.unit, root.drag.fromY + (mouse.y - startY) / root.unit)
                root.drag = Object.assign({}, root.drag, { x: to[0], y: to[1] })
            }
        }
        onReleased: mouse => {
            const found = {}
            if (root.tool === "paint") {
                report()
                root.stroke = ({})
                root.strokeCount = 0
            } else if (root.tool === "area") {
                const click = band.width < 4 && band.height < 4
                const a = across({ x: band.x, y: band.y }), b = across({ x: band.x + band.width, y: band.y + band.height })
                const hit = click ? [spotAt(a)].filter(s => !!s) : root.spots.filter(s => s.x + s.w / 2 >= a[0] && s.x + s.w / 2 <= b[0] && s.y + s.h / 2 >= a[1] && s.y + s.h / 2 <= b[1])
                hit.forEach(s => (found[s.device] = found[s.device] || []).push(s.led))
                if (hit.length) root.chosen(found, !!(mouse.modifiers & (Qt.ShiftModifier | Qt.ControlModifier)))
            } else if (root.drag) {
                report()
                root.drag = null
            }
        }
        onCanceled: { root.stroke = ({}); root.strokeCount = 0; root.drag = null }
    }
}
