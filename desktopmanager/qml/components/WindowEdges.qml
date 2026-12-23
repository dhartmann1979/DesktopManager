import QtQuick

// Unsichtbare Griffe rund um das Fenster, zum Ändern der Größe
Item {
    id: root
    readonly property int grab: 10
    Repeater {
        model: [
            { edges: Qt.TopEdge | Qt.LeftEdge, shape: Qt.SizeFDiagCursor }, { edges: Qt.TopEdge, shape: Qt.SizeVerCursor }, { edges: Qt.TopEdge | Qt.RightEdge, shape: Qt.SizeBDiagCursor },
            { edges: Qt.LeftEdge, shape: Qt.SizeHorCursor }, { edges: Qt.RightEdge, shape: Qt.SizeHorCursor },
            { edges: Qt.BottomEdge | Qt.LeftEdge, shape: Qt.SizeBDiagCursor }, { edges: Qt.BottomEdge, shape: Qt.SizeVerCursor }, { edges: Qt.BottomEdge | Qt.RightEdge, shape: Qt.SizeFDiagCursor }
        ]
        MouseArea {
            required property var modelData
            readonly property int edges: modelData.edges
            readonly property bool flat: edges === Qt.TopEdge || edges === Qt.BottomEdge
            readonly property bool upright: edges === Qt.LeftEdge || edges === Qt.RightEdge
            readonly property int long: 22 // Ecken greifen weiter
            x: edges & Qt.LeftEdge ? 0 : flat ? long : root.width - width
            y: edges & Qt.TopEdge ? 0 : upright ? long : root.height - height
            width: flat ? root.width - 2 * long : upright ? root.grab : long
            height: upright ? root.height - 2 * long : flat ? root.grab : long
            cursorShape: modelData.shape
            onPressed: mouse => {
                // Ecken: nur der Rand greift, nicht die Fläche darin
                const inside = !flat && !upright && Math.min(edges & Qt.LeftEdge ? mouse.x : width - mouse.x, edges & Qt.TopEdge ? mouse.y : height - mouse.y) > root.grab
                if (inside) mouse.accepted = false
                else app.startSystemResize(edges)
            }
        }
    }
}
