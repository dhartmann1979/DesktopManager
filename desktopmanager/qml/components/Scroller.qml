import QtQuick
import QtQuick.Controls.Basic

// Rollfläche, die dem Element mit der Tastatur folgt
Flickable {
    id: root
    signal rebuilt   // Inhalt ausgetauscht, auch wenn die Höhe gleich blieb
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    ScrollBar.vertical: ScrollThumb { }
    Loader {
        active: GraphicsInfo.api === GraphicsInfo.Software
        sourceComponent: ShapeCull { view: root }
    }

    function reveal(item) {
        let up = item
        while (up && up !== contentItem) up = up.parent
        if (!up || item.height > height - 40) return
        const top = item.mapToItem(contentItem, 0, 0).y
        const limit = Math.max(0, contentHeight - height)
        if (top - 20 < contentY) contentY = Math.max(0, top - 20)
        else if (top + item.height + 20 > contentY + height) contentY = Math.min(limit, top + item.height + 20 - height)
    }
    Connections {
        target: root.Window.window
        function onActiveFocusItemChanged() {
            const item = root.Window.window ? root.Window.window.activeFocusItem : null
            if (item) root.reveal(item)
        }
    }
}
