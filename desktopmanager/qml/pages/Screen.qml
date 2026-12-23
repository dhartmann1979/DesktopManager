import QtQuick
import QtQuick.Layouts
import "../components"

// Display eines Geräts: Seiten auswählen, beschriften, bemalen
PageArea {
    id: page
    title: "Display"
    hint: "Lege fest, was das Display deiner Tastatur zeigt."
    readonly property var screen: page.dev.caps.screen
    readonly property var kinds: JSON.parse(displays.pagesJson)
    readonly property var config: JSON.parse(displays.json)[page.dev.id] || { on: false, every: 8, invert: false, pages: [] }
    property int chosen: -1        // Seite, die bearbeitet wird. -1: alle reihum
    property bool white: true
    readonly property var current: chosen >= 0 ? config.pages[chosen] || null : null
    readonly property var icons: ({ clock: "clock", battery: "bolt", system: "chip", text: "text", image: "display", draw: "pen" })
    readonly property bool drawing: !!current && (current.type === "draw" || current.type === "image")

    function set(values) { displays.set(page.dev.id, JSON.stringify(values)) }
    function choose(index) { chosen = index; displays.edit(page.dev.id, index) }
    function pagesWith(work) { const pages = JSON.parse(JSON.stringify(config.pages)); work(pages); return pages }
    function change(values) { set({ pages: pagesWith(p => Object.assign(p[chosen], values)) }) }
    function move(step) {
        const to = chosen + step
        if (to < 0 || to >= config.pages.length) return
        const from = chosen
        set({ pages: pagesWith(p => p.splice(to, 0, p.splice(from, 1)[0])) })
        choose(to)
    }
    Component.onDestruction: displays.edit(page.dev.id, -1)

    Glass {
        Layout.fillWidth: true
        implicitHeight: body.implicitHeight + 40
        active: page.config.on
        ColumnLayout {
            id: body
            anchors { fill: parent; margins: 20 }
            spacing: 16
            Switch8 {
                label: page.config.on ? "DesktopManager zeigt das Bild auf dem Gerät" : "Das Gerät zeigt sein eigenes Bild"
                hint: page.config.on ? "Beim Ausschalten zeigt das Gerät wieder sein eigenes Bild. Gespeichert wird darin nichts." : "Unten siehst du die Vorschau. Erst mit dem Schalter erscheint sie auf dem Gerät."
                on: page.config.on
                onToggled: value => page.set({ on: value })
            }
            // Das Display selbst, jedes Pixel gleich groß
            Rectangle {
                Layout.alignment: Qt.AlignHCenter
                readonly property int dot: Math.max(2, Math.floor(Math.min((body.width - 40) / page.screen.width, Math.max(130, page.height * 0.3) / page.screen.height)))
                Layout.preferredWidth: page.screen.width * dot + 28
                Layout.preferredHeight: page.screen.height * dot + 28
                radius: Theme.round(18)
                opacity: page.config.on ? 1 : 0.6
                color: "#05070d"
                border.color: Qt.rgba(1, 1, 1, 0.22)
                Image {
                    id: shown
                    anchors.centerIn: parent
                    width: page.screen.width * parent.dot
                    height: page.screen.height * parent.dot
                    smooth: false
                    cache: false
                    source: displays.picture(page.dev.id)
                    Connections {
                        target: displays
                        function onDrawn() { shown.source = displays.picture(page.dev.id) }
                    }
                    MouseArea {
                        anchors.fill: parent
                        enabled: page.drawing
                        preventStealing: true
                        acceptedButtons: Qt.LeftButton | Qt.RightButton
                        cursorShape: page.drawing ? Qt.CrossCursor : Qt.ArrowCursor
                        property point last
                        function at(mouse) {
                            return Qt.point(Math.max(0, Math.min(page.screen.width - 1, Math.floor(mouse.x / parent.parent.dot))),
                                            Math.max(0, Math.min(page.screen.height - 1, Math.floor(mouse.y / parent.parent.dot))))
                        }
                        function draw(mouse) {
                            const next = at(mouse)
                            displays.line(page.dev.id, page.chosen, last.x, last.y, next.x, next.y, page.white && !(pressedButtons & Qt.RightButton))
                            last = next
                        }
                        onPressed: mouse => { last = at(mouse); draw(mouse) }
                        onPositionChanged: mouse => { if (pressed) draw(mouse) }
                        onReleased: displays.keep()
                        onCanceled: displays.keep()
                    }
                }
            }
            Txt {
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignHCenter
                font.pixelSize: 12
                color: Theme.dim
                text: page.screen.width + " × " + page.screen.height + " Pixel" + (page.drawing ? ". Links zeichnen, rechts radieren." : page.current ? ". Diese Seite bleibt stehen, solange du sie bearbeitest." : ". Die Seiten wechseln sich ab.")
            }
        }
    }

    GridLayout {
        Layout.fillWidth: true
        columns: page.width > 660 ? 2 : 1
        columnSpacing: 16
        rowSpacing: 16
        Card {
            Layout.preferredWidth: 1
            Layout.alignment: Qt.AlignTop
            icon: "grid"
            title: "Seiten"
            hint: "Eine Seite anklicken, um sie zu bearbeiten."
            Flow {
                Layout.fillWidth: true
                spacing: 8
                Pill { text: "Alle im Wechsel"; icon: "refresh"; selected: !page.current; onClicked: page.choose(-1) }
                Repeater {
                    model: page.config.pages.length
                    Pill {
                        required property int index
                        readonly property var entry: page.config.pages[index] || { type: "clock" }
                        text: (index + 1) + ". " + page.kinds.find(k => k.value === entry.type).label
                        icon: page.icons[entry.type]
                        selected: page.chosen === index
                        onClicked: page.choose(index)
                    }
                }
            }
            Pick {
                fallback: "Seite hinzufügen"
                value: undefined
                options: page.kinds
                onPicked: value => {
                    const last = page.config.pages.length
                    page.set({ pages: page.config.pages.concat([{ type: value }]) })
                    page.choose(last)
                }
            }
            Slide {
                label: "Seite wechseln nach"
                from: 2; to: 60
                value: page.config.every
                format: v => v + " s"
                onCommit: value => { if (!Theme.live) page.set({ every: value }) }
            }
            Switch8 {
                label: "Farben umkehren"
                hint: "Dunkle Schrift auf hellem Grund. Auf OLED-Displays altern leuchtende Flächen schneller."
                on: page.config.invert
                onToggled: value => page.set({ invert: value })
            }
        }
        Card {
            Layout.preferredWidth: 1
            Layout.alignment: Qt.AlignTop
            visible: !!page.current
            icon: page.current ? page.icons[page.current.type] : "info"
            title: page.current ? "Seite " + (page.chosen + 1) + ": " + page.kinds.find(k => k.value === page.current.type).label : ""
            hint: !page.current ? "" : page.drawing ? "Zeichne oben direkt ins Bild." : ({
                clock: "Uhrzeit und Datum.", battery: "Die Akkus aller verbundenen Geräte. Bei vielen wechselt die Liste.",
                system: "Auslastung von Prozessor und Speicher.", text: "Die Schrift wird so groß, wie es passt." })[page.current.type] || ""
            Field {
                visible: !!page.current && page.current.type === "text"
                placeholderText: "Dein Text"
                maximumLength: 80
                text: page.current && page.current.text || ""
                onTextEdited: if (page.current) page.change({ text: text })
            }
            Flow {
                visible: page.drawing
                Layout.fillWidth: true
                spacing: 8
                Segments {
                    options: [{ label: "Stift", value: true }, { label: "Radierer", value: false }]
                    value: page.white
                    onPicked: value => page.white = value
                }
                Pill { text: "Bild laden"; icon: "download"; height: 38; onClicked: displays.loadImage(page.dev.id, page.chosen) }
                Pill { text: "Leeren"; height: 38; onClicked: page.change({ rows: "" }) }
            }
            Flow {
                Layout.fillWidth: true
                spacing: 8
                Pill { text: "Weiter vorn"; enabled: page.chosen > 0; onClicked: page.move(-1) }
                Pill { text: "Weiter hinten"; enabled: page.chosen < page.config.pages.length - 1; onClicked: page.move(1) }
                Pill {
                    text: "Seite löschen"
                    icon: "trash"
                    danger: true
                    enabled: page.config.pages.length > 1
                    onClicked: {
                        const gone = page.chosen
                        page.choose(-1)
                        page.set({ pages: page.pagesWith(p => p.splice(gone, 1)) })
                    }
                }
            }
        }
    }
}
