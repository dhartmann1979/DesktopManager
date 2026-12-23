pragma Singleton
import QtQuick

// Farben und Schriften des N8 Designs, abgeleitet vom gewählten Farbprofil
QtObject {
    property bool live: false // Der gemeldete Wert stammt aus einer Bewegung, die noch läuft

    readonly property var statics: JSON.parse(backend.staticJson)
    readonly property var settings: JSON.parse(backend.appJson)
    readonly property var preset: statics.themes[settings.theme] || statics.themes.n8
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

    readonly property color panel: light ? Qt.rgba(1, 1, 1, 0.62) : Qt.rgba(1, 1, 1, 0.055)
    readonly property color panelStrong: light ? Qt.rgba(1, 1, 1, 0.9) : Qt.rgba(1, 1, 1, 0.10)
    readonly property color line: light ? Qt.rgba(0.08, 0.14, 0.21, 0.13) : Qt.rgba(1, 1, 1, 0.12)
    readonly property color shine: light ? Qt.rgba(1, 1, 1, 0.9) : Qt.rgba(1, 1, 1, 0.18)
    readonly property color sheen: light ? Qt.rgba(1, 1, 1, 0.55) : Qt.rgba(1, 1, 1, 0.065)   // Licht von oben auf dem Glas
    readonly property color rim: light ? Qt.rgba(1, 1, 1, 0.7) : Qt.rgba(1, 1, 1, 0.045)      // helle Innenkante
    readonly property color track: light ? Qt.rgba(0.08, 0.14, 0.21, 0.12) : Qt.rgba(1, 1, 1, 0.11)
    readonly property color field: light ? Qt.rgba(1, 1, 1, 0.8) : Qt.rgba(0, 0, 0, 0.28)
    readonly property color header: light ? Qt.rgba(1, 1, 1, 0.72) : tint(Qt.tint(bg, tint(text, 0.07)), 0.62)
    readonly property color strip: light ? Qt.rgba(1, 1, 1, 0.5) : tint(Qt.tint(bg, tint(text, 0.025)), 0.7)
    readonly property color popup: light ? "#fafcff" : tint(Qt.tint(bg, tint(text, 0.08)), 0.985)

    readonly property color green: light ? "#177a34" : "#30d158"
    readonly property color amber: light ? "#826000" : "#ffd60a"
    readonly property color orange: light ? "#a35200" : "#ff9f0a"
    readonly property color red: light ? "#c3241a" : "#ff6a60"

    readonly property string sans: "IBM Plex Sans"
    readonly property string mono: "JetBrains Mono"
    property bool awake: false // Fenster zu sehen; sonst ruhen die Animationen

    function tint(color, alpha) {
        return Qt.rgba(color.r, color.g, color.b, alpha)
    }
    function battery(percent, charging) {
        return charging ? accent : percent <= 15 ? red : percent <= 30 ? orange : percent <= 45 ? amber : green
    }
    function kindIcon(kind) {
        return ({ mouse: "mouse", keyboard: "keyboard", keypad: "keyboard", headset: "headset", touchpad: "touchpad", mousemat: "mat" })[kind] || "chip"
    }
}
