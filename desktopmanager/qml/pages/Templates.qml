import QtQuick
import QtQuick.Layouts
import "../components"

// Galerie der Vorlagen für das Lichtstudio, jede mit bewegter Vorschau
PageArea {
    id: page
    title: "Vorlagen"
    hint: "Ein Klick legt die Vorlage als neue Szene an. Danach kannst du Farben, Tempo, Texte und Ebenen ändern."
    readonly property var catalog: JSON.parse(studio.staticJson)
    readonly property var groups: Array.from(new Set(catalog.templates.map(t => t.group)))
    readonly property var screens: app.devices.filter(d => !!d.caps.screen)
    property string group: ""
    property bool alsoScreens: false
    property string dyed: ""
    property string wanted: ""
    readonly property var shown: catalog.templates.filter(t => (group === "" || t.group === group) && (t.name + " " + t.group).toLowerCase().indexOf(wanted.trim().toLowerCase()) >= 0)
    Component.onCompleted: studio.usePalette("")
    function dye(name) { dyed = name; studio.usePalette(name) }
    property var frames: ({ names: [], source: "" })  // das gezeigte Bild und welche Vorlagen darin untereinander stehen
    property var coming: ({ names: [], source: "" })
    readonly property int columns: Math.max(2, Math.floor((width - 32 + 14) / 254))

    // Nur was gerade zu sehen ist, wird gerechnet
    function refresh() {
        // Die Bilder laden nebenher. Auf langsamen Rechnern erst das nächste holen, wenn das vorige zu sehen ist
        if (next.status === Image.Loading) return
        const top = contentY - grid.y, high = grid.cellHeight
        const first = Math.max(0, Math.floor(top / high)) * columns
        const last = Math.ceil((top + height) / high) * columns
        const names = shown.slice(first, Math.max(first, last)).map(t => t.name)
        if (!names.length) return
        coming = JSON.parse(studio.samples(JSON.stringify(names)))
    }
    Image {
        id: next
        visible: false
        source: page.coming.source
        onStatusChanged: if (status === Image.Ready) page.frames = page.coming
    }
    Timer {
        interval: 90
        repeat: true
        triggeredOnStart: true
        running: page.visible && !!page.Window.window && page.Window.window.visible && page.Window.window.visibility !== Window.Minimized
        onTriggered: page.refresh()
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 12
        Field {
            Layout.maximumWidth: 320
            placeholderText: "Vorlage suchen"
            text: page.wanted
            onTextEdited: { page.wanted = text; page.contentY = 0 }
        }
        Pill { text: "Überrasch mich"; icon: "refresh"; primary: true; onClicked: { page.dyed = studio.surprise(); app.open("Studio", "") } }
        Item { Layout.fillWidth: true }
    }
    Flow {
        Layout.fillWidth: true
        spacing: 8
        Pill { text: "Alle " + page.catalog.templates.length; selected: page.group === ""; onClicked: { page.group = ""; page.contentY = 0 } }
        Repeater {
            model: page.groups
            Pill {
                required property string modelData
                text: modelData
                selected: page.group === modelData
                onClicked: { page.group = modelData; page.contentY = 0 }
            }
        }
    }

    Card {
        icon: "drop"
        title: "Farbwelt"
        hint: "Färbt alle Vorlagen auf einmal um. Ohne Farbwelt behalten sie ihre eigenen Farben."
        Flow {
            Layout.fillWidth: true
            spacing: 8
            Pill { text: "Eigene Farben"; selected: page.dyed === ""; onClicked: page.dye("") }
            Repeater {
                model: page.catalog.palettes
                PaletteChip {
                    required property var modelData
                    name: modelData.name
                    colors: modelData.colors
                    selected: page.dyed === modelData.name
                    onClicked: page.dye(selected ? "" : modelData.name)
                }
            }
        }
    }
    Card {
        icon: "display"
        title: "Eigenes Bild oder Logo"
        hint: "Lade ein Bild oder GIF von deinem Rechner. Es bleibt auf deinem Rechner und wird auf die Tasten gerastert, eine Taste ist ein Bildpunkt."
        extra: Pill { text: "Bild wählen"; icon: "plus"; primary: true; onClicked: if (studio.pictureTemplate(page.alsoScreens && page.screens.length > 0)) app.open("Studio", "") }
        Switch8 {
            visible: page.screens.length > 0
            label: "Auch auf dem Display zeigen"
            hint: "Kommt als neue Seite dazu, in Schwarz und Weiß."
            on: page.alsoScreens
            onToggled: value => page.alsoScreens = value
        }
    }

    Txt {
        visible: page.shown.length === 0
        text: "Keine Vorlage passt zu deiner Suche."
        color: Theme.dim
    }
    Item {
        id: grid
        readonly property real cellWidth: (width + 14) / page.columns
        readonly property real cellHeight: (cellWidth - 14 - 20) * share + 62 + 14
        readonly property real share: page.catalog.share
        Layout.fillWidth: true
        implicitHeight: Math.ceil(page.shown.length / page.columns) * cellHeight
        Repeater {
            model: page.shown
            Glass {
                id: tile
                required property var modelData
                required property int index
                x: (index % page.columns) * grid.cellWidth
                y: Math.floor(index / page.columns) * grid.cellHeight
                width: grid.cellWidth - 14
                height: grid.cellHeight - 14
                active: area.containsMouse || activeFocus
                activeFocusOnTab: true
                Accessible.role: Accessible.Button
                Accessible.name: "Vorlage " + modelData.name
                Keys.onSpacePressed: use()
                Keys.onReturnPressed: use()
                function use() { studio.applyTemplate(modelData.name); app.open("Studio", "") }
                scale: area.pressed ? 0.98 : 1
                Behavior on scale { NumberAnimation { duration: 80 } }

                Rectangle {
                    id: screen
                    anchors { left: parent.left; right: parent.right; top: parent.top; margins: 10 }
                    height: width * page.catalog.share + 6
                    radius: Theme.round(10)
                    color: "#0a0f1c"
                    border.color: Qt.rgba(1, 1, 1, 0.14)
                    Item {
                        id: light
                        readonly property int row: page.frames.names.indexOf(tile.modelData.name)
                        anchors { fill: parent; margins: 6 }
                        clip: true
                        Image {
                            visible: light.row >= 0
                            y: -light.row * light.height
                            width: light.width
                            height: light.height * page.frames.names.length
                            source: page.frames.source
                            smooth: false
                        }
                    }
                    Image {
                        anchors.fill: light
                        source: page.catalog.mask
                        smooth: true
                        mipmap: true
                    }
                }
                Txt {
                    anchors { left: parent.left; right: hintIcon.left; bottom: parent.bottom; leftMargin: 14; rightMargin: 8; bottomMargin: 12 }
                    text: tile.modelData.name
                    font.weight: 600
                    elide: Text.ElideRight
                }
                Icon {
                    id: hintIcon
                    anchors { right: parent.right; bottom: parent.bottom; rightMargin: 14; bottomMargin: 12 }
                    name: "plus"
                    size: 16
                    color: area.containsMouse ? Theme.accent : Theme.faint
                }
                MouseArea {
                    id: area
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: tile.use()
                }
            }
        }
    }
}
