import QtQuick

// Alles Unbewegliche der Tastatur: Platte, Kappen, runde Tasten und Rolle, einmal je Größe gemalt.
// Rund um die Kappen ist die Platte durchsichtig. Was darunter liegt, scheint dort als Licht hindurch.
Canvas {
    id: root
    property var plan
    property real unit: 40
    property real pad: 14
    property bool metal: true      // gebürstetes Aluminium statt mattem Gehäuse
    readonly property real rim: Math.ceil(Math.max(2, unit * 0.25)) // Platz für den Schatten
    readonly property real inner: unit < 20 ? 0.09 : 0.055 // halber Spalt zwischen den Kappen, klein gezeichnet weiter
    readonly property real corner: Math.max(3, unit * (metal ? 0.17 : 0.26))
    readonly property real dots: Screen.devicePixelRatio
    readonly property url grain: Qt.resolvedUrl("../../assets/keyboard/grain.png")

    onPlanChanged: requestPaint()
    onUnitChanged: requestPaint()
    onPadChanged: requestPaint()
    onDotsChanged: requestPaint()
    onImageLoaded: requestPaint()
    Component.onCompleted: loadImage(grain)

    function snap(v) { return Math.round(v * dots) / dots }

    function round(ctx, x, y, w, h, r) {
        r = Math.max(0, Math.min(r, w / 2, h / 2))
        ctx.beginPath()
        ctx.moveTo(x + r, y)
        ctx.arcTo(x + w, y, x + w, y + h, r)
        ctx.arcTo(x + w, y + h, x, y + h, r)
        ctx.arcTo(x, y + h, x, y, r)
        ctx.arcTo(x, y, x + w, y, r)
        ctx.closePath()
    }

    // Umriss einer Kappe, nach innen (inset > 0) oder außen versetzt
    function cap(ctx, key, inset, r) {
        const gap = unit * inner + inset
        const snap = inset < 0 ? v => v : root.snap // Kappen scharf auf den Bildpunkten, Licht weich
        const x = snap(pad + key.x * unit + gap), y = snap(pad + (plan.head + key.y) * unit + gap)
        const right = snap(pad + (key.x + key.w) * unit - gap), bottom = snap(pad + (plan.head + key.y + key.h) * unit - gap)
        if (!key.iso || key.h < 2) return round(ctx, x, y, right - x, bottom - y, r)
        const left = snap(x - unit * 0.25), step = snap(y + unit * 0.89 - inset * 2)
        ctx.beginPath()
        ctx.moveTo(left + r, y)
        ctx.arcTo(right, y, right, bottom, r)
        ctx.arcTo(right, bottom, x, bottom, r)
        ctx.arcTo(x, bottom, x, step, r)
        ctx.arcTo(x, step, left, step, r * 0.5)
        ctx.arcTo(left, step, left, y, r)
        ctx.arcTo(left, y, right, y, r)
        ctx.closePath()
    }

    function fade(ctx, y0, y1, stops) {
        const g = ctx.createLinearGradient(0, y0, 0, y1)
        stops.forEach(s => g.addColorStop(s[0], s[1]))
        return g
    }

    function paintPlate(ctx, w, h) {
        // weicher Schatten auf dem Untergrund
        for (let i = 8; i > 0; --i) {
            const g = rim * i / 8
            ctx.fillStyle = "rgba(0,0,0,0.045)"
            round(ctx, -g * 0.6, g * 0.2, w + g * 1.2, h + g * 0.75, corner + g)
            ctx.fill()
        }
        ctx.save()
        round(ctx, 0, 0, w, h, corner)
        ctx.fillStyle = fade(ctx, 0, h, metal ? [[0, "#444850"], [0.25, "#383b42"], [1, "#292b31"]] : [[0, "#2f3239"], [0.3, "#282b31"], [1, "#1f2126"]])
        ctx.fill()
        ctx.clip()
        // Quer zum Schliff steht der Glanz als senkrechte Bahn
        const sheen = ctx.createLinearGradient(0, 0, w, h * 0.35)
        const force = metal ? 0.17 : 0.05
        ;[[0, 0.1], [0.14, 0.45], [0.27, 1], [0.42, 0.2], [0.6, 0], [0.76, 0.75], [0.88, 0.25], [1, 0]]
            .forEach(s => sheen.addColorStop(s[0], "rgba(214,224,240," + s[1] * force + ")"))
        ctx.fillStyle = sheen
        ctx.fillRect(0, 0, w, h)
        ctx.globalAlpha = 0.8
        if (metal && isImageLoaded(grain))
            for (let y = 0; y < h; y += 192)
                for (let x = 0; x < w; x += 512) ctx.drawImage(grain, x, y, 512, 192)
        ctx.restore()
        // gefräste, blanke Kante
        ctx.lineWidth = 1
        ctx.strokeStyle = fade(ctx, 0, h, [[0, "rgba(236,242,252,0.85)"], [0.06, "rgba(214,222,236,0.42)"], [0.9, "rgba(190,200,216,0.26)"], [1, "rgba(214,222,236,0.5)"]])
        round(ctx, 0.5, 0.5, w - 1, h - 1, corner)
        ctx.stroke()
        ctx.strokeStyle = "rgba(0,0,0,0.32)"
        round(ctx, 1.5, 1.5, w - 3, h - 3, corner - 1)
        ctx.stroke()
    }

    function paintGlow(ctx, w, h) {
        ctx.save()
        round(ctx, 2, 2, w - 4, h - 4, corner - 2)
        ctx.clip()
        ctx.globalCompositeOperation = "destination-out"
        const steps = unit < 14 ? 4 : 9
        for (let i = 0; i < steps; ++i) {
            const reach = unit * 0.26 * Math.pow(1 - i / steps, 1.9)
            ctx.fillStyle = "rgba(0,0,0," + (0.03 + (unit < 20 ? 0.35 : 0.17) * i / steps) + ")"
            plan.keys.forEach(key => { cap(ctx, key, -reach, unit * 0.11 + reach); ctx.fill() })
        }
        ctx.restore()
    }

    function paintCap(ctx, key) {
        const y = pad + (plan.head + key.y) * unit, h = key.h * unit, fine = unit >= 14
        // Flanke, dann die flache Mulde mit Licht von oben
        cap(ctx, key, 0, unit * 0.12)
        ctx.fillStyle = fade(ctx, y, y + h, [[0, "#34363c"], [0.12, "#1b1c20"], [1, "#0c0d0f"]])
        ctx.fill()
        cap(ctx, key, Math.max(fine ? 1 : 0.5, unit * 0.04), unit * 0.1)
        ctx.fillStyle = fade(ctx, y, y + h, [[0, "#1c1d21"], [0.5, "#202125"], [1, "#2e3036"]])
        ctx.fill()
        if (!fine) return
        ctx.lineWidth = Math.max(1 / dots, unit * 0.018)
        ctx.strokeStyle = fade(ctx, y, y + h, [[0, "rgba(255,255,255,0.2)"], [0.3 / key.h, "rgba(255,255,255,0.05)"], [1, "rgba(255,255,255,0.07)"]])
        ctx.stroke()
    }

    function paintRound(ctx, part) {
        const r = part.w * unit / 2, x = pad + part.x * unit + r, y = pad + part.y * unit + r
        ctx.beginPath() // Fräsung in der Platte
        ctx.arc(x, y, r, 0, 2 * Math.PI)
        ctx.fillStyle = fade(ctx, y - r, y + r, [[0, "#08090b"], [0.7, "#17191d"], [1, "#7d838f"]])
        ctx.fill()
        ctx.beginPath()
        ctx.arc(x, y, r - Math.max(0.7, unit * 0.035), 0, 2 * Math.PI)
        ctx.fillStyle = fade(ctx, y - r, y + r, [[0, "#303238"], [0.25, "#222428"], [1, "#191a1e"]])
        ctx.fill()
        if (part.icon && unit > 20) paintIcon(ctx, part.icon, x, y, r * 0.052, part.zone > 0)
    }

    // Zeichen auf den runden Tasten, gezeichnet in einem Feld von -10 bis 10
    function paintIcon(ctx, name, x, y, scale, lit) {
        ctx.save()
        if (lit) ctx.globalCompositeOperation = "destination-out" // Aussparung, darunter liegt das Licht
        ctx.translate(x, y)
        ctx.scale(scale, scale)
        ctx.strokeStyle = ctx.fillStyle = "#d3d8e2"
        ctx.lineWidth = 1.9
        ctx.lineCap = ctx.lineJoin = "round"
        const line = points => {
            ctx.beginPath()
            points.forEach((p, i) => i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1]))
        }
        const arc = (cx, cy, r, from, to) => { ctx.beginPath(); ctx.arc(cx, cy, r, from * Math.PI, to * Math.PI); ctx.stroke() }
        const bar = left => ctx.fillRect(left, -6, 2.4, 12)
        const tip = (from, to) => { line([[from, -6], [to, 0], [from, 6]]); ctx.closePath(); ctx.fill() }
        switch (name) {
        case "lightspeed": line([[2.5, -8], [-5, 1.5], [0, 1.5], [-2.5, 8], [5, -1.5], [0, -1.5]]); ctx.closePath(); ctx.stroke(); break
        case "bluetooth": line([[-4.5, -4], [4.5, 4], [0, 8], [0, -8], [4.5, -4], [-4.5, 4]]); ctx.stroke(); break
        case "game":
            round(ctx, -9, -5, 18, 10.5, 5); ctx.stroke()
            line([[-6, 0.2], [-2, 0.2]]); ctx.stroke()
            line([[-4, -1.8], [-4, 2.2]]); ctx.stroke()
            ctx.beginPath(); ctx.arc(4.4, 0.2, 1.7, 0, 2 * Math.PI); ctx.fill()
            break
        case "light":
            arc(0, 0, 3.4, 0, 2)
            for (let i = 0; i < 8; ++i) {
                const c = Math.cos(i * Math.PI / 4), s = Math.sin(i * Math.PI / 4)
                line([[c * 6.3, s * 6.3], [c * 8.4, s * 8.4]]); ctx.stroke()
            }
            break
        case "prev": bar(-7); tip(6, -4); break
        case "next": bar(4.6); tip(-6, 4); break
        case "play": tip(-8, 0.5); bar(2.2); bar(6); break
        case "mute":
            line([[-8, -2.6], [-5, -2.6], [-1, -6.5], [-1, 6.5], [-5, 2.6], [-8, 2.6]]); ctx.closePath(); ctx.fill()
            line([[3, -3], [8, 3]]); ctx.stroke()
            line([[8, -3], [3, 3]]); ctx.stroke()
        }
        ctx.restore()
    }

    // Die Rolle liegt quer in einem Ausschnitt an der Hinterkante
    function paintRoller(ctx, part) {
        const x = snap(pad + part.x * unit), w = snap(part.w * unit), y = 1, h = snap(pad + (part.y + part.h) * unit) - y
        ctx.fillStyle = "#08090b"
        round(ctx, x - unit * 0.07, y - 1, w + unit * 0.14, h + unit * 0.07 + 1, unit * 0.08)
        ctx.fill()
        ctx.fillStyle = "rgba(220,228,242,0.3)"
        ctx.fillRect(x, y + h + unit * 0.07, w, 1 / dots)
        ctx.save()
        round(ctx, x, y, w, h, unit * 0.06)
        ctx.clip()
        ctx.fillStyle = fade(ctx, y, y + h, [[0, "#23252a"], [0.2, "#767c87"], [0.36, "#c3c9d3"], [0.5, "#8b919c"], [0.8, "#3c3f46"], [1, "#141518"]])
        ctx.fillRect(x, y, w, h)
        // Rändelung: Rillen längs der Achse, zum Rand hin perspektivisch dichter, dazu feine Querrillen
        if (unit >= 14) {
            const rows = Math.max(6, Math.round(h / 2.6))
            ctx.fillStyle = "rgba(0,0,0,0.34)"
            for (let i = 1; i < rows; ++i) ctx.fillRect(x, y + h * (0.5 - 0.5 * Math.cos(Math.PI * i / rows)), w, Math.max(1 / dots, unit * 0.018))
            const step = Math.max(3, unit * 0.075)
            ctx.fillStyle = "rgba(0,0,0,0.17)"
            for (let at = x + step; at < x + w - 1; at += step) ctx.fillRect(snap(at), y, Math.max(1 / dots, unit * 0.018), h)
        }
        ctx.fillStyle = "rgba(0,0,0,0.45)" // glatte Endkappen
        ctx.fillRect(x, y, unit * 0.05, h)
        ctx.fillRect(x + w - unit * 0.05, y, unit * 0.05, h)
        ctx.restore()
    }

    onPaint: {
        const ctx = getContext("2d")
        ctx.reset()
        if (!plan || unit <= 0) return
        ctx.translate(rim, rim)
        const w = width - 2 * rim, h = height - 2 * rim
        paintPlate(ctx, w, h)
        paintGlow(ctx, w, h)
        plan.keys.forEach(key => paintCap(ctx, key))
        plan.extras.forEach(part => {
            if (part.kind === "round") paintRound(ctx, part)
            else if (part.kind === "roller") paintRoller(ctx, part)
        })
    }
}
