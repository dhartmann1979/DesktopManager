import QtQuick

// Glasfläche: Licht von oben, helle Innenkante und bei großen Flächen ein weicher Schatten
Rectangle {
    id: root
    property bool active: false
    property bool raised: radius >= 16
    radius: 18
    color: active ? Theme.panelStrong : Theme.panel
    border.width: 1
    border.color: active ? Theme.tint(Theme.accent, 0.6) : Theme.line

    Shadow { visible: root.raised }
    Rectangle {
        anchors { fill: parent; margins: 1 }
        radius: root.radius - 1
        border.color: Theme.rim
        gradient: Gradient {
            GradientStop { position: 0; color: Theme.sheen }
            GradientStop { position: 0.55; color: Theme.tint(Theme.sheen, Theme.sheen.a * 0.15) }
            GradientStop { position: 1; color: Theme.tint(Theme.sheen, 0) }
        }
    }
    Rectangle {
        x: root.radius
        width: root.width - 2 * root.radius
        height: 1
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: Theme.tint(Theme.shine, 0) }
            GradientStop { position: 0.3; color: Theme.tint(Theme.shine, Theme.light ? 1 : 0.34) }
            GradientStop { position: 1; color: Theme.tint(Theme.shine, 0) }
        }
    }
}
