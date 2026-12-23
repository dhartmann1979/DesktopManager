import QtQuick

// Nur für den Software-Renderer: Er zeichnet Formen (Shape), die ganz aus der Rollfläche gerollt sind, ohne
// Zuschnitt, also über Kopf und Rand. Deshalb werden sie hier so lange ausgeblendet.
Item {
    id: root
    required property Flickable view
    property var known: []      // [{shape, hide}]
    property real walked: 0

    Component { id: hideComponent; Binding { property: "opacity"; value: 0; when: false } }

    function collect(item) {
        for (const child of item.children) {
            if (child.preferredRendererType !== undefined) {
                if (!known.some(k => k.shape === child)) known.push({ shape: child, hide: hideComponent.createObject(child, { target: child }) })
            } else {
                collect(child)
            }
        }
    }
    function update(fresh) {
        const now = Date.now()
        if (fresh || now - walked > 400) {
            known = known.filter(k => k.hide && k.shape && typeof k.shape.mapToItem === "function")
            collect(view.contentItem)
            walked = now
        }
        for (const k of known) {
            // Inzwischen abgebaute Formen haben keine Methoden mehr
            if (!k.hide || !k.shape || typeof k.shape.mapToItem !== "function") continue
            const own = k.shape.boundingRect
            const box = own ? k.shape.mapToItem(view, own.x, own.y, own.width, own.height)
                            : k.shape.mapToItem(view, 0, 0, k.shape.width, k.shape.height)
            // Kleine Symbole schon am Rand ausblenden, auch angeschnitten ragen sie sonst manchmal hinaus
            const slack = box.height < 48 ? -box.height : 0
            k.hide.when = box.y + box.height + slack < 0 || box.y - slack > view.height
        }
    }
    // Vor jedem Bild, damit eine Form auch beim ersten Mal nicht hinausragt: Was einmal außerhalb gemalt ist, räumt der
    // Software-Renderer nicht wieder weg. Ohne neues Bild läuft hier nichts.
    property bool stale: true
    Connections {
        target: root.view.Window.window
        function onAfterAnimating() {
            const fresh = root.stale
            root.stale = false
            root.update(fresh)
        }
    }
    Connections {
        target: root.view
        function onContentHeightChanged() { root.stale = true }
        function onHeightChanged() { root.stale = true }
        function onRebuilt() { root.stale = true }
    }
}
