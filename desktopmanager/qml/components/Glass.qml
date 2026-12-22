import QtQuick

// Glasfläche mit heller Oberkante
Rectangle {
    id: root
    property bool active: false
    radius: 18
    color: active ? Theme.panelStrong : Theme.panel
    border.width: 1
    border.color: active ? Theme.tint(Theme.accent, 0.6) : Theme.line

    Rectangle {
        x: root.radius
        y: 1
        width: root.width - 2 * root.radius
        height: 1
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "transparent" }
            GradientStop { position: 0.5; color: Theme.shine }
            GradientStop { position: 1; color: "transparent" }
        }
    }
}
