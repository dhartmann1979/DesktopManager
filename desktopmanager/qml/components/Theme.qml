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
    readonly property color dim: Qt.rgba(text.r, text.g, text.b, 0.62)
    readonly property color faint: Qt.rgba(text.r, text.g, text.b, 0.38)
    readonly property color accentInk: light ? "#ffffff" : "#06101f"

    readonly property color panel: light ? Qt.rgba(1, 1, 1, 0.62) : Qt.rgba(1, 1, 1, 0.055)
    readonly property color panelStrong: light ? Qt.rgba(1, 1, 1, 0.9) : Qt.rgba(1, 1, 1, 0.10)
    readonly property color line: light ? Qt.rgba(0.08, 0.14, 0.21, 0.13) : Qt.rgba(1, 1, 1, 0.12)
    readonly property color shine: light ? Qt.rgba(1, 1, 1, 0.9) : Qt.rgba(1, 1, 1, 0.18)
    readonly property color track: light ? Qt.rgba(0.08, 0.14, 0.21, 0.12) : Qt.rgba(1, 1, 1, 0.11)
    readonly property color field: light ? Qt.rgba(1, 1, 1, 0.8) : Qt.rgba(0, 0, 0, 0.28)
    readonly property color header: light ? Qt.rgba(1, 1, 1, 0.72) : Qt.rgba(0.078, 0.102, 0.176, 0.62)
    readonly property color strip: light ? Qt.rgba(1, 1, 1, 0.5) : Qt.rgba(0.047, 0.067, 0.133, 0.72)
    readonly property color popup: light ? "#fafcff" : Qt.rgba(0.071, 0.094, 0.173, 0.98)

    readonly property color green: light ? "#1f9d43" : "#30d158"
    readonly property color amber: light ? "#b88a00" : "#ffd60a"
    readonly property color orange: light ? "#c26a00" : "#ff9f0a"
    readonly property color red: "#ff453a"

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
