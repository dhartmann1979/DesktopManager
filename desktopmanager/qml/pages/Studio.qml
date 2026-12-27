import QtQuick
import QtQuick.Layouts
import "../components"

// Lichtstudio: Szenen aus Effekt-Ebenen, gemalt über alle Geräte hinweg
PageArea {
    id: page
    title: "Lichtstudio"
    hint: "Lege Effekte übereinander und lass sie über alle Geräte laufen. Die Vorschau zeigt genau das Bild, das deine Geräte bekommen."
    readonly property var catalog: JSON.parse(studio.staticJson)
    readonly property var setup: JSON.parse(studio.json)
    readonly property var devices: app.devices.filter(d => !!d.caps.leds)
    readonly property var scene: setup.scenes[setup.current]
    property int chosen: 0          // gewählte Ebene, 0 ist die unterste
    property string tool: "area"
    property int swatch: 0
    property bool naming: false
    property string brush: "#ff453a"
    readonly property var active: scene.layers[Math.min(chosen, scene.layers.length - 1)] || null
    readonly property int layerIndex: Math.min(chosen, scene.layers.length - 1)
    readonly property var kind: active ? catalog.effects.find(e => e.key === active.effect) : null
    readonly property var effectOptions: catalog.effects.map(e => ({ label: e.label, value: e.key, group: e.group }))
    function uses(control) { return !!kind && kind.controls.indexOf(control) >= 0 }
    // Farbtupfer einer Szene: die leuchtenden Farben zuerst, dunkle Hintergründe nur zur Not
    function tones(layers) {
        const all = layers.reduce((found, l) => found.concat(l.effect === "picture" ? [] : l.colors), [])
        const bright = all.filter(c => Qt.color(c).hsvValue > 0.45)
        return Array.from(new Set(bright.length ? bright : all.length ? all : ["#333333"]))
    }
    readonly property bool painting: !!active && active.effect === "paint"
    onLayerIndexChanged: swatch = 0
    onActiveChanged: if (active && swatch >= active.colors.length) swatch = 0

    function copy(value) { return JSON.parse(JSON.stringify(value)) }
    function set(values) { studio.set(JSON.stringify(values)) }
    function scenesWith(layers) {
        const all = copy(setup.scenes)
        all[setup.current].layers = layers
        return all
    }
    function setLayers(layers, choose) {
        set({ scenes: scenesWith(layers) })
        if (choose !== undefined) chosen = choose
    }
    function edited(values) {
        const layers = copy(scene.layers)
        Object.assign(layers[layerIndex], values)
        return layers
    }
    // Solange ein Regler noch gezogen wird, ändert sich nur das Bild
    function change(values) {
        if (!active) return
        if (Theme.live) studio.tryOut(JSON.stringify({ scenes: scenesWith(edited(values)) }))
        else setLayers(edited(values))
    }
    function usePaint() {
        const at = scene.layers.map(l => l.effect).lastIndexOf("paint")
        at >= 0 ? chosen = at : addLayer("paint")
        tool = "paint"
    }
    function addLayer(effect) {
        const found = catalog.effects.find(e => e.key === effect)
        const next = Object.assign(copy(catalog.layer), { effect: effect, colors: copy(found.colors) })
        setLayers(scene.layers.concat([next]), scene.layers.length)
        tool = effect === "paint" ? "paint" : "area"
    }
    function addScene(made) {
        const names = setup.scenes.map(s => s.name)
        let name = made.name, count = 2
        while (names.indexOf(name) >= 0) name = made.name + " " + count++
        set({ scenes: setup.scenes.concat([{ name: name, layers: copy(made.layers) }]), current: setup.scenes.length })
        chosen = 0
        tool = "area"
    }
    function removeScene() {
        const all = copy(setup.scenes)
        all.splice(setup.current, 1)
        set({ scenes: all, current: Math.max(0, setup.current - 1) })
        chosen = 0
        tool = "area"
    }
    function move(step) {
        const layers = copy(scene.layers), to = layerIndex + step
        if (to < 0 || to >= layers.length) return
        layers.splice(to, 0, layers.splice(layerIndex, 1)[0])
        setLayers(layers, to)
    }
    function paint(strokes, erase) {
        const keys = copy(active.keys)
        for (const device in strokes) {
            keys[device] = keys[device] || {}
            strokes[device].forEach(led => erase ? delete keys[device][led] : keys[device][led] = brush)
        }
        change({ keys: keys })
    }
    function choose(found, more) {
        if (!active) return
        const next = more && active.targets ? copy(active.targets) : {}
        for (const device in found) {
            if (more && next[device] === null) continue
            next[device] = Array.from(new Set((next[device] || []).concat(found[device])))
        }
        change({ targets: next })
    }
    function toggleTarget(device) {
        const next = active.targets ? copy(active.targets) : {}
        if (device in next) delete next[device]
        else next[device] = null
        change({ targets: Object.keys(next).length ? next : null })
    }
    function short(dev) { return dev.name.replace(/^(Logitech|Razer|SteelSeries|Rapoo|ASUS ROG) /, "") }
    function where(targets) {
        if (!targets) return "Überall"
        const parts = devices.filter(d => d.id in targets).map(d => short(d) + (targets[d.id] ? " (" + targets[d.id].length + ")" : ""))
        return parts.length ? parts.join(", ") : "Gerät nicht verbunden"
    }

    // ---- Szenen ----
    Glass {
        Layout.fillWidth: true
        implicitHeight: scenes.implicitHeight + 32
        active: page.setup.on
        ColumnLayout {
            id: scenes
            anchors { fill: parent; margins: 16 }
            spacing: 14
            RowLayout {
                Layout.fillWidth: true
                spacing: 16
                Switch8 {
                    label: page.setup.on ? "Das Lichtstudio steuert deine Geräte" : "Das Lichtstudio ist aus"
                    hint: page.setup.on ? "Ausschalten bringt das Licht zurück, das du je Gerät eingestellt hast."
                                        : "Du kannst alles in Ruhe vorbereiten. Erst mit dem Schalter geht das Bild an die Geräte."
                    on: page.setup.on
                    onToggled: value => page.set({ on: value })
                }
                Pill { text: "Rückgängig"; icon: "undo"; enabled: page.setup.undo; onClicked: studio.undo() }
            }
            Flow {
                Layout.fillWidth: true
                spacing: 8
                Repeater {
                    model: page.setup.scenes
                    Rectangle {
                        id: chip
                        required property var modelData
                        required property int index
                        readonly property bool on: index === page.setup.current
                        readonly property var tones: page.tones(modelData.layers)
                        width: chipRow.implicitWidth + 26
                        height: 40
                        radius: Theme.round(20)
                        color: on ? Theme.tint(Theme.accent, 0.2) : chipArea.containsMouse ? Theme.panelStrong : Theme.panel
                        border.color: activeFocus ? Theme.accent2 : on ? Theme.accent : Theme.line
                        activeFocusOnTab: true
                        Accessible.role: Accessible.RadioButton
                        Accessible.name: "Szene " + modelData.name
                        Accessible.checked: on
                        Keys.onSpacePressed: chipArea.clicked(null)
                        Row {
                            id: chipRow
                            anchors.centerIn: parent
                            spacing: 9
                            Row {
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: -5
                                Repeater {
                                    model: chip.tones.slice(0, 4)
                                    Rectangle { required property string modelData; width: 14; height: 14; radius: 7; color: modelData; border.color: Theme.line }
                                }
                            }
                            Txt { text: chip.modelData.name; font.weight: 600; font.pixelSize: 13; anchors.verticalCenter: parent.verticalCenter; color: chip.on ? Theme.accent : Theme.text }
                        }
                        MouseArea {
                            id: chipArea
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: { page.chosen = 0; page.naming = false; page.tool = page.tool === "move" ? "move" : "area"; page.set({ current: chip.index }) }
                        }
                    }
                }
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Pill { visible: !page.naming; text: "Leere Szene"; icon: "plus"; onClicked: page.addScene({ name: "Szene", layers: [] }) }
                Pill { visible: !page.naming; text: "Duplizieren"; icon: "gallery"; onClicked: page.addScene(page.scene) }
                Pick {
                    visible: !page.naming && page.scene.layers.length > 0
                    Layout.fillWidth: false
                    Layout.preferredWidth: 170
                    implicitHeight: 34
                    fallback: "Umfärben"
                    value: undefined
                    options: page.catalog.palettes.map(p => ({ label: p.name, value: p.name }))
                    onPicked: value => studio.recolor(value)
                }
                Pill { text: page.naming ? "Abbrechen" : "Umbenennen"; onClicked: { page.naming = !page.naming; if (page.naming) naming.forceActiveFocus() } }
                Field {
                    id: naming
                    visible: page.naming
                    Layout.preferredWidth: 180
                    Layout.fillWidth: false
                    implicitHeight: 34
                    maximumLength: 24
                    text: page.scene.name
                    onAccepted: {
                        const all = page.copy(page.setup.scenes)
                        all[page.setup.current].name = text.trim() || all[page.setup.current].name
                        page.naming = false
                        page.set({ scenes: all })
                    }
                }
                Pill { visible: page.naming; text: "Übernehmen"; primary: true; onClicked: naming.accepted() }
                Item { Layout.fillWidth: true }
                Pill { visible: !page.naming; text: "Szene löschen"; icon: "trash"; danger: true; enabled: page.setup.scenes.length > 1; onClicked: page.removeScene() }
            }
        }
    }

    // ---- Bühne ----
    Pinned {
        id: bench
        readonly property bool empty: page.devices.length === 0
        readonly property real head: tools.implicitHeight + 10
        Layout.fillWidth: true
        view: page
        holds: !empty
        begin: y + 20
        end: editor.y + editor.height + 20
        full: empty ? 160 : stage.height + head + 28
        RowLayout {
            id: tools
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14 }
            opacity: 1 - 2 * bench.tight
            visible: opacity > 0
            spacing: 12
            Segments {
                options: [{ label: "Bereich wählen", value: "area" }, { label: "Malen", value: "paint" }, { label: "Anordnen", value: "move" }]
                value: page.tool
                onPicked: value => {
                    page.tool = value
                    if (value === "paint" && !page.painting) page.usePaint()
                }
            }
            Txt {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                font.pixelSize: 12
                color: Theme.dim
                text: page.tool === "paint" ? "Mit der Pinselfarbe über Tasten und LEDs ziehen. Die rechte Maustaste radiert."
                    : page.tool === "move" ? "Schiebe die Geräte so hin, wie sie auf deinem Tisch stehen. Wellen laufen dann richtig von einem zum nächsten. Pfeiltasten schieben fein, R dreht."
                    : "Rahmen aufziehen oder eine Taste anklicken: Nur dort wirkt die gewählte Ebene. Mit gedrückter Umschalttaste erweiterst du die Auswahl."
            }
            Pill { visible: page.tool === "move"; text: "Anordnung zurücksetzen"; onClicked: page.set({ places: ({}), turns: ({}) }) }
        }
        StudioStage {
            id: stage
            x: 14
            y: 14 + bench.head * (1 - bench.tight)
            width: parent.width - 28
            height: Math.max(230, Math.min(Math.max(300, page.height * 0.46), width * bounds.h / bounds.w))
            transformOrigin: Item.Top
            scale: (parent.height - y - 14) / height
            visible: page.devices.length > 0
            devices: page.devices
            places: page.setup.places
            turns: page.setup.turns
            desk: page.setup.desk
            skip: page.setup.skip
            tool: page.tool
            targets: page.active ? page.active.targets : null
            marking: page.tool === "area"
            brushColor: page.brush
            onPainted: (strokes, erase) => { if (!page.painting) page.usePaint(); page.paint(strokes, erase) }
            onChosen: (targets, more) => page.choose(targets, more)
            onMoved: (device, x, y) => {
                const places = page.copy(page.setup.places)
                places[device] = [x, y]
                Theme.live ? studio.tryOut(JSON.stringify({ places: places })) : page.set({ places: places })
            }
            onTurned: (device, turn) => page.set({ places: page.setup.places, turns: { [device]: ((turn % 360) + 360) % 360 } })
        }
        Column {   // sagt in der schmalen Vorschau, woran du gerade arbeitest
            x: 20
            width: (parent.width - stage.width * stage.scale) / 2 - 30
            anchors.verticalCenter: parent.verticalCenter
            visible: opacity > 0 && width > 70
            opacity: bench.empty ? 0 : 2 * bench.tight - 1
            spacing: 2
            Txt { width: parent.width; text: page.scene.name; font.pixelSize: 17; font.family: Theme.display; font.italic: Theme.edgy; font.weight: Theme.bold; elide: Text.ElideRight }
            Txt { width: parent.width; visible: !!page.kind; text: page.kind ? page.kind.label : ""; font.pixelSize: 13; color: Theme.dim; elide: Text.ElideRight }
        }
        Txt {
            visible: bench.empty
            anchors { fill: parent; margins: 40; topMargin: 40 + bench.head }
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
            color: Theme.dim
            text: "Zurzeit ist kein Gerät verbunden, dessen LEDs sich einzeln ansteuern lassen."
        }
    }

    // ---- Schreibtisch ----
    Card {
        id: deskCard
        visible: page.tool === "move" && page.devices.length > 0
        icon: "grid"
        title: "Schreibtisch"
        hint: "Miss deinen Tisch einmal aus, dann stimmen die Abstände. Die Geräte sind etwa maßstäblich gezeichnet."
        readonly property var dev: stage.chosenDevice
        readonly property var box: dev ? stage.box(dev, stage.drag && stage.drag.device === dev.id ? [stage.drag.x, stage.drag.y] : page.setup.places[dev.id]) : [0, 0, 0, 0]
        function resize(values) {
            const next = { desk: Object.assign({}, page.setup.desk, values) }
            Theme.live ? studio.tryOut(JSON.stringify(next)) : page.set(next)
        }
        function place(x, y) { const to = stage.settle(dev, x, y); stage.moved(dev.id, to[0], to[1]) }
        GridLayout {
            Layout.fillWidth: true
            columns: page.width > 760 ? 3 : 1
            columnSpacing: 24
            rowSpacing: 14
            Slide { label: "Breite"; from: 60; to: 300; step: 5; value: page.setup.desk.width; format: v => v + " cm"; onCommit: value => deskCard.resize({ width: value }) }
            Slide { label: "Tiefe"; from: 40; to: 150; step: 5; value: page.setup.desk.depth; format: v => v + " cm"; onCommit: value => deskCard.resize({ depth: value }) }
            ColumnLayout {
                spacing: 6
                Txt { text: "Raster" }
                Segments {
                    options: [{ label: "Frei", value: 0 }, { label: "1", value: 1 }, { label: "2", value: 2 }, { label: "5", value: 5 }, { label: "10 cm", value: 10 }]
                    value: page.setup.desk.snap
                    onPicked: value => deskCard.resize({ snap: value })
                }
            }
        }
        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.line }
        Txt { visible: !deskCard.dev; color: Theme.dim; font.pixelSize: 13; text: "Tippe ein Gerät auf dem Tisch an, um es zu drehen oder genau auszurichten." }
        Flow {
            visible: !!deskCard.dev
            Layout.fillWidth: true
            spacing: 8
            Txt { height: 34; verticalAlignment: Text.AlignVCenter; font.weight: 600; text: deskCard.dev ? page.short(deskCard.dev) : "" }
            Txt {
                height: 34
                verticalAlignment: Text.AlignVCenter
                font.family: Theme.mono
                font.pixelSize: 13
                color: Theme.dim
                text: "links " + Math.round(deskCard.box[0] / stage.cm) + " cm · hinten " + Math.round(deskCard.box[1] / stage.cm) + " cm · " + (deskCard.dev ? stage.turnOf(deskCard.dev.id) : 0) + "°"
            }
            Pill { text: "15° links"; icon: "undo"; onClicked: stage.turned(stage.picked, stage.turnOf(stage.picked) - 15) }
            Pill { text: "15° rechts"; icon: "refresh"; onClicked: stage.turned(stage.picked, stage.turnOf(stage.picked) + 15) }
            Pill { text: "Gerade"; enabled: !!deskCard.dev && stage.turnOf(deskCard.dev.id) !== 0; onClicked: stage.turned(stage.picked, 0) }
            Pill { text: "In die Mitte"; onClicked: { const s = deskCard.dev.caps.leds.size; deskCard.place((page.setup.desk.width * stage.cm - s[0]) / 2, page.setup.places[deskCard.dev.id][1]) } }
        }
    }

    // ---- Ebenen und ihre Einstellungen ----
    GridLayout {
        id: editor
        Layout.fillWidth: true
        columns: page.width > 700 ? 2 : 1
        columnSpacing: 16
        rowSpacing: 16

        Card {
            Layout.preferredWidth: page.width > 700 ? 300 : -1
            Layout.maximumWidth: page.width > 900 ? 340 : page.width > 700 ? 280 : Infinity
            Layout.alignment: Qt.AlignTop
            icon: "grid"
            title: "Ebenen"
            hint: "Obere Ebenen verdecken die unteren."
            Pick {
                fallback: "Neue Ebene hinzufügen"
                value: undefined
                options: page.effectOptions
                onPicked: value => page.addLayer(value)
            }
            ColumnLayout {
                visible: page.scene.layers.length > 0
                Layout.fillWidth: true
                spacing: 6
                Repeater {
                    model: page.scene.layers.length
                    Rectangle {
                        id: row
                        required property int index
                        readonly property int place: page.scene.layers.length - 1 - index
                        readonly property var entry: page.scene.layers[place] || page.catalog.layer
                        readonly property var info: page.catalog.effects.find(e => e.key === entry.effect) || page.catalog.effects[0]
                        readonly property bool on: place === page.layerIndex
                        Layout.fillWidth: true
                        implicitHeight: 52
                        radius: Theme.round(14)
                        color: on ? Theme.tint(Theme.accent, 0.16) : rowArea.containsMouse ? Theme.panelStrong : Theme.field
                        border.color: activeFocus ? Theme.accent2 : on ? Theme.tint(Theme.accent, 0.6) : Theme.line
                        activeFocusOnTab: true
                        Accessible.role: Accessible.ListItem
                        Accessible.name: "Ebene " + info.label
                        Keys.onSpacePressed: page.chosen = place
                        MouseArea {
                            id: rowArea
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: page.chosen = row.place
                        }
                        RowLayout {
                            anchors { fill: parent; leftMargin: 12; rightMargin: 10 }
                            spacing: 10
                            opacity: row.entry.on ? 1 : 0.45
                            Icon { name: row.info.icon; size: 18; color: row.on ? Theme.accent : Theme.dim }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 0
                                Txt { text: row.info.label; font.weight: 600; font.pixelSize: 13 }
                                Txt { Layout.fillWidth: true; text: page.where(row.entry.targets); elide: Text.ElideRight; font.pixelSize: 11; color: Theme.dim }
                            }
                            Rectangle {
                                Layout.preferredWidth: 34
                                Layout.preferredHeight: 20
                                radius: Theme.round(10)
                                color: row.entry.on ? Theme.accent : Theme.track
                                Rectangle { x: row.entry.on ? 17 : 3; y: 3; width: 14; height: 14; radius: 7; color: "#ffffff" }
                                Accessible.role: Accessible.CheckBox
                                Accessible.name: "Ebene zeigen"
                                Accessible.checked: row.entry.on
                                MouseArea {
                                    anchors { fill: parent; margins: -6 }
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        const layers = page.copy(page.scene.layers)
                                        layers[row.place].on = !layers[row.place].on
                                        page.setLayers(layers)
                                    }
                                }
                            }
                        }
                    }
                }
            }
            Txt {
                visible: page.scene.layers.length === 0
                Layout.fillWidth: true
                text: "Diese Szene ist noch leer. Füge oben einen Effekt hinzu."
                wrapMode: Text.Wrap
                color: Theme.dim
                font.pixelSize: 13
            }
            Flow {
                visible: !!page.active
                Layout.fillWidth: true
                spacing: 6
                Pill { text: "Nach vorn"; enabled: page.layerIndex < page.scene.layers.length - 1; onClicked: page.move(1) }
                Pill { text: "Nach hinten"; enabled: page.layerIndex > 0; onClicked: page.move(-1) }
                Pill {
                    icon: "plus"
                    Accessible.name: "Ebene duplizieren"
                    onClicked: {
                        const layers = page.copy(page.scene.layers)
                        layers.splice(page.layerIndex + 1, 0, page.copy(page.active))
                        page.setLayers(layers, page.layerIndex + 1)
                    }
                }
                Pill {
                    icon: "trash"
                    Accessible.name: "Ebene löschen"
                    danger: true
                    onClicked: {
                        const layers = page.copy(page.scene.layers)
                        layers.splice(page.layerIndex, 1)
                        page.setLayers(layers, Math.max(0, page.layerIndex - 1))
                    }
                }
            }
        }

        Card {
            id: details
            visible: !!page.active
            Layout.alignment: Qt.AlignTop
            icon: page.kind ? page.kind.icon : "sliders"
            title: page.kind ? page.kind.label : ""
            hint: page.painting ? "Hier zählt, was du auf die Geräte malst." : "Gilt für die gewählte Ebene."
            Txt { text: "Effekt dieser Ebene"; font.weight: 600 }
            Pick {
                Layout.topMargin: -6
                Layout.maximumWidth: 320
                fallback: "Effekt wählen"
                options: page.effectOptions
                value: page.active ? page.active.effect : ""
                onPicked: value => {
                    if (value === page.active.effect) return
                    page.swatch = 0
                    page.change({ effect: value, colors: page.copy(page.catalog.effects.find(e => e.key === value).colors) })
                    if (value !== "paint" && page.tool === "paint") page.tool = "area"
                    else if (value === "paint") page.tool = "paint"
                }
            }
            Field {
                visible: page.uses("text")
                placeholderText: "Text der Laufschrift"
                maximumLength: 80
                text: page.active && page.active.text || ""
                onTextEdited: page.change({ text: text })
            }
            RowLayout {
                visible: page.uses("picture")
                Layout.fillWidth: true
                spacing: 12
                Pill { text: page.active && page.active.picture ? "Anderes Bild wählen" : "Bild wählen"; icon: "display"; primary: !page.active || !page.active.picture; onClicked: studio.loadPicture(page.layerIndex) }
                Txt {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    color: Theme.dim
                    font.pixelSize: 12
                    text: "Einfache Logos mit kräftigen Farben wirken am besten, denn eine Taste ist ein Bildpunkt. GIFs bewegen sich."
                }
            }
            GridLayout {
                Layout.fillWidth: true
                columns: details.width > 560 ? 2 : 1
                columnSpacing: 24
                rowSpacing: 16
                ColumnLayout {
                    Layout.preferredWidth: 1
                    Layout.fillWidth: true
                    Layout.alignment: Qt.AlignTop
                    spacing: 12
                    Txt { visible: !page.uses("picture"); text: page.painting ? "Pinselfarbe" : page.active && page.active.colors.length > 1 ? "Farben" : "Farbe"; font.weight: 600 }
                    Flow {
                        visible: !page.painting && !page.uses("picture")
                        Layout.fillWidth: true
                        spacing: 8
                        Repeater {
                            model: page.active ? page.active.colors.length : 0
                            Rectangle {
                                id: tone
                                required property int index
                                width: 34; height: 34; radius: Theme.round(11)
                                color: page.active && page.active.colors[index] || "#000000"
                                border.width: page.swatch === index ? 3 : 1
                                border.color: page.swatch === index ? Theme.text : Theme.line
                                activeFocusOnTab: true
                                Accessible.role: Accessible.RadioButton
                                Accessible.name: "Farbe " + (index + 1)
                                Keys.onSpacePressed: page.swatch = index
                                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: page.swatch = tone.index }
                            }
                        }
                        Pill {
                            icon: "plus"
                            visible: !!page.active && page.active.colors.length < 8 && page.active.effect !== "static"
                            onClicked: {
                                const colors = page.active.colors.concat([page.active.colors[page.swatch] || "#ffffff"])
                                page.change({ colors: colors })
                                page.swatch = colors.length - 1
                            }
                        }
                        Pill {
                            icon: "minus"
                            visible: !!page.active && page.active.colors.length > 1
                            onClicked: {
                                const colors = page.copy(page.active.colors)
                                colors.splice(page.swatch, 1)
                                page.swatch = Math.min(page.swatch, colors.length - 1)
                                page.change({ colors: colors })
                            }
                        }
                    }
                    ColorPick {
                        visible: !page.uses("picture")
                        Layout.fillWidth: true
                        value: page.painting ? page.brush : page.active && page.active.colors[page.swatch] || "#ffffff"
                        onPicked: color => {
                            if (page.painting) { page.brush = color; return }
                            const colors = page.copy(page.active.colors)
                            colors[page.swatch] = color
                            page.change({ colors: colors })
                        }
                    }
                    Flow {
                        visible: page.painting
                        Layout.fillWidth: true
                        spacing: 8
                        Pill {
                            text: "Alles füllen"
                            onClicked: {
                                const all = {}
                                page.devices.forEach(d => all[d.id] = d.caps.leds.list.map(led => led[0]))
                                page.paint(all, false)
                            }
                        }
                        Pill { text: "Alles radieren"; onClicked: page.change({ keys: ({}) }) }
                    }
                }
                ColumnLayout {
                    Layout.preferredWidth: 1
                    Layout.fillWidth: true
                    Layout.alignment: Qt.AlignTop
                    spacing: 14
                    Repeater {
                        model: [
                            { key: "speed", label: "Tempo", from: 1, to: 100, unit: " %" }, { key: "size", label: "Größe", from: 1, to: 100, unit: " %" },
                            { key: "density", label: "Dichte", from: 1, to: 100, unit: " %" }, { key: "angle", label: "Richtung", from: 0, to: 345, step: 15, unit: "°" },
                            { key: "opacity", label: "Deckkraft", from: 0, to: 100, unit: " %" }]
                        Slide {
                            id: knob
                            required property var modelData
                            visible: modelData.key === "opacity" || !!page.kind && page.kind.controls.indexOf(modelData.key) >= 0
                            label: modelData.label
                            from: modelData.from; to: modelData.to; step: modelData.step || 1
                            value: page.active ? page.active[modelData.key] : 0
                            format: v => v + modelData.unit
                            onCommit: value => page.change({ [modelData.key]: value })
                        }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Txt { text: "Mischmodus"; font.weight: 600 }
                        Segments {
                            options: page.catalog.blends
                            value: page.active ? page.active.blend : ""
                            onPicked: value => page.change({ blend: value })
                        }
                    }
                    ColumnLayout {
                        visible: !!page.active && page.active.effect === "battery"
                        Layout.fillWidth: true
                        spacing: 8
                        Txt { text: "Akku von"; font.weight: 600 }
                        Pick {
                            fallback: "Dem Gerät, das leuchtet"
                            options: [{ label: "Dem Gerät, das leuchtet", value: "" }].concat(app.devices.filter(d => !!d.battery).map(d => ({ label: d.name, value: d.id })))
                            value: page.active ? page.active.source : ""
                            onPicked: value => page.change({ source: value })
                        }
                        Txt {
                            Layout.fillWidth: true
                            text: "Geräte ohne Akku bleiben in dieser Ebene unverändert."
                            visible: !!page.active && !page.active.source
                            color: Theme.dim
                            font.pixelSize: 12
                            wrapMode: Text.Wrap
                        }
                    }
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 8
                Txt { text: "Wo die Ebene wirkt"; font.weight: 600 }
                Flow {
                    Layout.fillWidth: true
                    spacing: 6
                    Pill { text: "Überall"; selected: !!page.active && !page.active.targets; onClicked: page.change({ targets: null }) }
                    Repeater {
                        model: page.devices
                        Pill {
                            required property var modelData
                            readonly property var part: page.active && page.active.targets ? page.active.targets[modelData.id] : undefined
                            text: page.short(modelData) + (part ? " (" + part.length + (part.length === 1 ? " LED)" : " LEDs)") : "")
                            icon: Theme.kindIcon(modelData.kind)
                            selected: part !== undefined
                            onClicked: page.toggleTarget(modelData.id)
                        }
                    }
                }
            }
        }
    }

    // ---- Geräte ----
    Card {
        visible: page.devices.length > 0
        icon: "cable"
        title: "Geräte im Lichtstudio"
        hint: "Helligkeit und Farbkraft gelten für alle Szenen. Wirken Farben an einem Gerät blass, gib ihm mehr Farbkraft. Ausgeschaltete Geräte behalten ihr eigenes Licht. Bei Funkgeräten kostet bewegtes Licht spürbar Akku."
        GridLayout {
            Layout.fillWidth: true
            columns: page.width > 760 ? 2 : 1
            columnSpacing: 32
            rowSpacing: 18
            Repeater {
                model: page.devices.length  // nur die Zahl: Neue Messwerte dürfen den Regler nicht mitten im Ziehen austauschen
                ColumnLayout {
                    id: member
                    required property int index
                    readonly property var dev: page.devices[index] || { id: "", name: "", online: true, caps: { leds: { list: [] } } }
                    readonly property bool joined: page.setup.skip.indexOf(dev.id) < 0
                    Layout.preferredWidth: 1
                    Layout.fillWidth: true
                    Layout.alignment: Qt.AlignTop
                    spacing: 6
                    Switch8 {
                        label: member.dev.name
                        hint: member.dev.caps.leds.list.length + (member.dev.caps.leds.list.length === 1 ? " LED" : " LEDs") + (member.dev.online ? "" : ", schläft gerade")
                        on: member.joined
                        onToggled: value => page.set({ skip: value ? page.setup.skip.filter(id => id !== member.dev.id) : page.setup.skip.concat([member.dev.id]) })
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 20
                        Repeater {
                            model: [{ key: "levels", label: "Helligkeit", usual: 100 }, { key: "vivid", label: "Farbkraft", usual: member.dev.caps.leds.vivid || 0 }]
                            Slide {
                                required property var modelData
                                Layout.preferredWidth: 1
                                label: modelData.label
                                Accessible.name: modelData.label + " von " + member.dev.name
                                enabled: member.joined
                                value: page.setup[modelData.key][member.dev.id] ?? modelData.usual
                                format: v => v + " %"
                                onCommit: value => {
                                    const next = JSON.stringify({ [modelData.key]: { [member.dev.id]: value } })
                                    Theme.live ? studio.tryOut(next) : studio.set(next)
                                }
                            }
                        }
                    }
                }
            }
        }
        Slide {
            label: "Bilder pro Sekunde"
            hint: "Weniger spart Akku. Langsame Geräte bekommen von selbst weniger."
            from: 5; to: 30
            value: page.setup.fps
            onCommit: value => { if (!Theme.live) page.set({ fps: value }) }
        }
    }
}
