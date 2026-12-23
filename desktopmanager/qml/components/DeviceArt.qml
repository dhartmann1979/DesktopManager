import QtQuick

// Bild zum Gerät: Maus, Tastatur oder ein gerendertes Bild
Item {
    id: root
    property var dev: ({ kind: "other", caps: ({}), settings: ({}) })
    readonly property bool mouse: dev.kind === "mouse"
    readonly property bool keyboard: dev.kind === "keyboard"
    readonly property var light: dev.settings.lighting || ({ source: "keyboard" })
    readonly property string zoneColor: ["logo_color", "color", "z1_color", "wheel_color", "z2_color"].map(k => String(dev.settings[k] || "")).find(v => v.startsWith("#")) || ""
    readonly property bool lit: light.source === "app" && light.effect !== "off" && !!light.color
    readonly property bool shining: dev.online !== false && (lit || zoneColor !== "" && zoneColor !== "#000000")
    readonly property color glow: lit && !keyboard ? light.color : zoneColor ? zoneColor : dev.battery ? Theme.battery(dev.battery.percent, dev.battery.charging) : Theme.accent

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
