import QtQuick

// Bild zum Gerät: Maus, Tastatur oder ein gerendertes Bild
Item {
    id: root
    property var dev: ({ kind: "other", caps: ({}), settings: ({}) })
    readonly property bool mouse: dev.kind === "mouse"
    readonly property bool keyboard: dev.kind === "keyboard"
    readonly property var light: dev.settings.lighting || (dev.settings.dark ? { source: "app", effect: "off", speed: 0, keys: ({}) } : dev.settings.light !== undefined ? backlight() : ({ source: "keyboard" }))
    readonly property string zoneColor: ["logo_color", "pad_color", "color", "z1_color", "wheel_color", "z2_color"].map(k => String(dev.settings[k] || "")).find(v => v.startsWith("#")) || ""
    readonly property bool lit: light.source === "app" && light.effect !== "off" && !!light.color
    readonly property bool shining: dev.online !== false && (lit || zoneColor !== "" && zoneColor !== "#000000")
    readonly property color glow: lit && !keyboard ? light.color : zoneColor ? zoneColor : dev.battery ? Theme.battery(dev.battery.percent, dev.battery.charging) : Theme.accent

    // Tastaturlicht eines Notebooks: nur eine Farbe, je nach Stufe verschieden hell
    function backlight() {
        const top = ((dev.caps.controls || []).find(c => c.key === "light") || ({ options: [], max: 1 }))
        const full = top.options.length ? top.options.length - 1 : top.max
        const part = dev.settings.light / Math.max(1, full)
        return { source: "app", effect: part ? "static" : "off", speed: 0, keys: ({}),
                 color: String(Theme.tint(Qt.color(dev.settings.light_color || "#eef2ff"), 0.25 + 0.65 * part)) }
    }

    Loader {
        anchors.centerIn: parent
        width: root.mouse ? Math.min(158, root.height * 0.6) : root.keyboard ? root.width : Math.min(root.width, root.height)
        height: root.mouse ? width * 264 / 158 : root.keyboard ? implicitHeight : width
        sourceComponent: root.mouse ? mouseArt : root.keyboard ? keyboardArt : renderArt
    }
    Component {
        id: mouseArt
        MouseArt {
            shape: root.dev.art || "slim"
            buttons: root.dev.caps.buttons ? root.dev.caps.buttons.map(b => b[0]) : [0, 1, 2, 7, 8]
            lettering: Theme.statics.lettering[root.dev.vendor] || ""
            glow: root.glow
        }
    }
    Component {
        id: keyboardArt
        KeyboardArt { board: root.dev.art || "full"; light: root.light }
    }
    Component {
        id: renderArt
        RenderArt { shape: root.dev.art || "chip"; glow: root.glow; lit: root.shining }
    }
}
