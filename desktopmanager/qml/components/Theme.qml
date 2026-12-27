pragma Singleton
import QtQuick

// Farben, Formen und Schriften, abgeleitet vom gewählten Design. „edgy“ ist die kantige Neon-Welt von Tafkardarso, sonst gilt das runde N8 Design.
QtObject {
    property bool live: false // Der gemeldete Wert stammt aus einer Bewegung, die noch läuft

    readonly property var statics: JSON.parse(backend.staticJson)
    readonly property var settings: JSON.parse(backend.appJson)
    readonly property var preset: statics.themes[settings.theme] || statics.themes.tafkardarso
    readonly property bool edgy: preset.family === "tafkardarso"
    readonly property string brand: Qt.resolvedUrl("../../assets/" + (edgy ? "" : "n8/"))   // Ordner mit Icon und Logo
    readonly property bool light: preset.light

    readonly property color accent: preset.accent
    readonly property color accent2: preset.accent2
    readonly property color bg: preset.bg
    readonly property color text: preset.text
    readonly property color dim: Qt.rgba(text.r, text.g, text.b, light ? 0.78 : 0.72)
    readonly property color faint: Qt.rgba(text.r, text.g, text.b, light ? 0.67 : 0.64)
    // Akzent als Schrift und Symbol, auch auf getöntem Grund lesbar
    readonly property color accentText: light ? Qt.darker(accent, 1.25) : Qt.tint(accent, Qt.rgba(1, 1, 1, 0.3))
    readonly property color accentInk: light ? "#ffffff" : "#06101f"

    readonly property color panel: edgy ? Qt.rgba(0.035, 0.055, 0.17, 0.74) : light ? Qt.rgba(1, 1, 1, 0.62) : Qt.rgba(1, 1, 1, 0.055)
    readonly property color panelStrong: edgy ? Qt.rgba(0.09, 0.16, 0.38, 0.72) : light ? Qt.rgba(1, 1, 1, 0.9) : Qt.rgba(1, 1, 1, 0.10)
    readonly property color line: edgy ? Qt.rgba(0.45, 0.68, 1, 0.2) : light ? Qt.rgba(0.08, 0.14, 0.21, 0.13) : Qt.rgba(1, 1, 1, 0.12)
    readonly property color shine: light ? Qt.rgba(1, 1, 1, 0.9) : Qt.rgba(1, 1, 1, 0.18)
    readonly property color sheen: light ? Qt.rgba(1, 1, 1, 0.55) : Qt.rgba(1, 1, 1, 0.065)   // Licht von oben auf dem Glas
    readonly property color rim: light ? Qt.rgba(1, 1, 1, 0.7) : Qt.rgba(1, 1, 1, 0.045)      // helle Innenkante
    readonly property color track: light ? Qt.rgba(0.08, 0.14, 0.21, 0.12) : Qt.rgba(1, 1, 1, 0.11)
    readonly property color field: light ? Qt.rgba(1, 1, 1, 0.8) : Qt.rgba(0, 0, 0, 0.28)
    readonly property color header: light ? Qt.rgba(1, 1, 1, 0.72) : tint(Qt.tint(bg, tint(text, 0.07)), 0.62)
    readonly property color strip: light ? Qt.rgba(1, 1, 1, 0.5) : tint(Qt.tint(bg, tint(text, 0.025)), 0.7)
    readonly property color popup: edgy ? "#fa0a1030" : light ? "#fafcff" : tint(Qt.tint(bg, tint(text, 0.08)), 0.985)

    readonly property color green: light ? "#177a34" : "#30d158"
    readonly property color amber: light ? "#826000" : "#ffd60a"
    readonly property color orange: light ? "#a35200" : "#ff9f0a"
    readonly property color red: light ? "#c3241a" : "#ff6a60"

    readonly property string sans: "IBM Plex Sans"
    readonly property string mono: "JetBrains Mono"
    readonly property string display: edgy ? "Exo 2" : sans   // Überschriften
    readonly property int bold: edgy ? 800 : 700
    readonly property int cut: 16   // abgeschrägte Ecken der Karten
    property bool awake: false // Fenster zu sehen; sonst ruhen die Animationen

    // Rundung: das kantige Design behält davon nur wenig
    function round(radius) {
        return edgy ? Math.min(radius, 3 + radius * 0.12) : radius
    }
    function tint(color, alpha) {
        return Qt.rgba(color.r, color.g, color.b, alpha)
    }
    function battery(percent, charging) {
        return charging ? accent : percent <= 15 ? red : percent <= 30 ? orange : percent <= 45 ? amber : green
    }
    function kindIcon(kind) {
        return ({ mouse: "mouse", keyboard: "keyboard", keypad: "keyboard", headset: "headset", touchpad: "touchpad", mousemat: "mat", trackpoint: "target", tablet: "pen",
                  gamepad: "gamepad", arcade: "gamepad", joystick: "gamepad", throttle: "levels", wheel: "gauge", pedals: "gauge", yoke: "gamepad", handbrake: "gauge", spacemouse: "target" })[kind] || "chip"
    }
}
