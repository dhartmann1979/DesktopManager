import QtQuick
import QtQuick.Shapes

// Verkleinern, Vergrößern, Schließen
Row {
    id: root
    spacing: 8
    Repeater {
        model: [
            { label: "Verkleinern", path: "M7 12.5h10", run: () => app.showMinimized() },
            { label: app.visibility === Window.Maximized ? "Wiederherstellen" : "Vergrößern", path: app.visibility === Window.Maximized ? "M9 7h8v8 M7 9h8v8H7z" : "M8 8h8v8H8z", run: () => app.toggleSize() },
            { label: "Schließen", path: "M8 8l8 8 M16 8l-8 8", run: () => app.close() }
        ]
        Rectangle {
            id: button
            required property var modelData
            required property int index
            width: 32
            height: 32
            radius: 16
            color: !area.containsMouse ? Theme.panel : index === 2 ? Theme.tint(Theme.red, 0.85) : Theme.panelStrong
            border.color: Theme.line
            scale: area.pressed ? 0.92 : 1
            Accessible.role: Accessible.Button
            Accessible.name: modelData.label
            Accessible.onPressAction: modelData.run()
            Behavior on color { ColorAnimation { duration: 120 } }
            Behavior on scale { NumberAnimation { duration: 90 } }
            Shape {
                anchors.centerIn: parent
                width: 24
                height: 24
                preferredRendererType: Shape.CurveRenderer
                ShapePath {
                    strokeColor: area.containsMouse ? button.index === 2 ? "#ffffff" : Theme.text : Theme.dim
                    strokeWidth: 1.6
                    fillColor: "transparent"
                    capStyle: ShapePath.RoundCap
                    joinStyle: ShapePath.RoundJoin
                    PathSvg { path: button.modelData.path }
                }
            }
            MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; onClicked: button.modelData.run() }
        }
    }
}
