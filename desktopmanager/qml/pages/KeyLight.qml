import QtQuick
import QtQuick.Layouts
import "../components"

PageArea {
    id: page
    title: "Beleuchtung"
    hint: effects.indexOf("keys") >= 0 ? "Wähle einen Effekt oder male jede Taste einzeln an." : "Wähle Effekt, Farbe und Tempo."
    readonly property var base: page.dev.settings.lighting
    // Geräte mit mehreren Zonen: "" heißt alle, sonst die gewählte. Was sie nicht selbst festlegt, gilt vom ganzen Gerät
    readonly property var zones: page.dev.caps.zones || []
    property string zone: ""
    readonly property var part: zones.find(z => z.key === zone) || null
    readonly property var own: base.zones && base.zones[zone] || ({})
    readonly property var light: part ? Object.assign({}, base, zone === "logo" ? { color: base.logo } : {}, own) : base
    readonly property var effects: part ? part.effects : page.dev.caps.effects || []
    readonly property bool blends: !!page.dev.caps.blends && ["breathe", "starlight"].indexOf(light.effect) >= 0
    readonly property string mode: blends && light.mode || "single"
    readonly property var levels: page.dev.settings.zone_brightness || ({})
    onDevChanged: if (zone !== "" && !part) zone = ""
    function toneOf(key) {
        const own = base.zones && base.zones[key], shown = Object.assign({}, base, key === "logo" ? { color: base.logo } : {}, own || {})
        return shown.effect === "off" ? "#000000" : ["wave", "cycle"].indexOf(shown.effect) >= 0 ? "#5ac8fa" : shown.color || "#ffffff"
    }
    readonly property bool keyboard: page.dev.kind === "keyboard"
    readonly property bool logitech: page.dev.vendor === "logitech"
    readonly property bool mine: light.source === "app"
    property string brush: "#ff453a"
    readonly property var studioState: JSON.parse(studio.json)
    readonly property bool painted: studioState.on && !!page.dev.caps.leds && studioState.skip.indexOf(page.dev.id) < 0

    property var frame: ({})
    Timer {
        interval: 60
        repeat: true
        running: page.painted && page.visible && !!page.Window.window && page.Window.window.visible
        onTriggered: page.frame = JSON.parse(studio.frame())
    }

    function change(values) {
        if (part) {
            const next = Object.assign({}, base.zones)
            next[zone] = Object.assign({ effect: light.effect, color: light.color, color2: light.color2, mode: light.mode, speed: light.speed, direction: light.direction }, values)
            app.send("lighting", Object.assign({}, base, { source: "app", zones: next }))
        } else {
            const all = zones.length ? { zones: ({}), logo: values.color || base.color } : {}
            app.send("lighting", Object.assign({}, base, { source: "app" }, all, values))
        }
    }

    // Tastatur über die ganze Breite, alles andere steht neben der Effektwahl auf der Bühne
    GridLayout {
        id: first
        z: 2   // die Vorschau liegt beim Rollen über den Karten darunter
        Layout.fillWidth: true
        columns: !page.keyboard && page.width > 760 ? 2 : 1
        columnSpacing: 16
        rowSpacing: 16

        Pinned {
            id: bench
            view: page
            holds: page.keyboard
            begin: first.y + 20
            end: page.contentHeight - 30
            full: page.keyboard ? art.implicitHeight + 56 : 316
            Layout.fillWidth: true
            Layout.fillHeight: !page.keyboard
            Layout.preferredWidth: 2
            LightStage {
                width: parent.width
                height: page.keyboard ? bench.full : parent.height
                visible: opacity > 0
                opacity: 1 - 2 * bench.tight
                tone: !page.keyboard ? device.glow : page.mine && ["static", "breathe", "ripple", "reactive", "starlight"].indexOf(page.light.effect) >= 0 ? page.light.color : Theme.accent
                lit: page.dev.online && !(page.mine && page.light.effect === "off")
                floor: page.keyboard ? height - 40 : height / 2 + 128
                reach: page.keyboard ? width * 0.55 : Math.min(width * 0.5, 210)
            }
            DeviceArt {
                id: device
                visible: !page.keyboard
                anchors { fill: parent; margins: 16 }
                dev: page.dev
            }
            KeyboardArt {
                id: art
                visible: page.keyboard
                x: 24
                y: 28 - 14 * bench.tight
                width: parent.width - 48
                height: implicitHeight
                transformOrigin: Item.Top
                scale: page.keyboard && height > 0 ? (parent.height - 2 * y) / height : 1
                board: page.dev.art
                light: page.light
                colors: page.painted ? page.frame[page.dev.id] || null : null
                mode: page.mine && !page.painted && page.light.effect === "keys" ? "paint" : "view"
                brushColor: page.brush
                onPainted: zones => {
                    const keys = Object.assign({}, page.light.keys)
                    zones.forEach(zone => keys[zone] = page.brush)
                    page.change({ keys: keys })
                }
            }
        }

        Card {
            visible: page.effects.length > 0
            Layout.fillHeight: true
            Layout.preferredWidth: 3
            icon: "light"
            title: "Effekt"
            hint: page.painted ? "Gilt erst wieder, wenn das Lichtstudio aus ist." : page.mine ? (page.light.effect === "keys" ? "Pinselfarbe wählen und über die Tasten ziehen." : "DesktopManager steuert das Licht.")
                            : page.logitech ? "Zurzeit läuft das Profil aus dem Speicher des Geräts. Mit einem Effekt übernimmt DesktopManager." : "Welcher Effekt gerade läuft, verrät das Gerät nicht. Deine Wahl speichert es selbst."
            extra: Pill { visible: page.mine && page.logitech; text: "Geräteprofil nutzen"; onClicked: app.send("lighting", Object.assign({}, page.light, { source: "keyboard" })) }
            Flow {
                visible: page.zones.length > 0
                Layout.fillWidth: true
                spacing: 6
                Pill { text: "Alle Zonen"; selected: page.zone === ""; onClicked: page.zone = "" }
                Repeater {
                    model: page.zones
                    Pill {
                        required property var modelData
                        text: modelData.label
                        selected: page.zone === modelData.key
                        onClicked: page.zone = modelData.key
                        Accessible.description: "zeigt " + page.toneOf(modelData.key)
                        Rectangle {   // die Farbe, die diese Zone gerade hat
                            visible: page.mine
                            anchors { right: parent.right; top: parent.top; margins: -2 }
                            width: 12; height: 12; radius: 6
                            color: page.toneOf(parent.modelData.key)
                            border { width: 2; color: Theme.popup }
                        }
                    }
                }
            }
            Txt {
                visible: page.zones.length > 0
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                font.pixelSize: 12
                color: Theme.dim
                text: page.part ? "Effekt, Farbe und Helligkeit gelten nur für diese Zone." : "Gilt für das ganze Gerät und ersetzt, was du für einzelne Zonen gewählt hast."
            }
            Flow {
                id: tiles
                Layout.fillWidth: true
                spacing: 10
                readonly property var list: ["keys", "static", "breathe", "cycle", "wave", "ripple", "reactive", "starlight", "off"].filter(e => page.effects.indexOf(e) >= 0)
                readonly property int fit: Math.max(1, Math.min(list.length, Math.floor((width + spacing) / (112 + spacing))))
                Repeater {
                    model: tiles.list
                    EffectTile {
                        required property string modelData
                        width: Math.min(190, Math.floor((tiles.width - (tiles.fit - 1) * tiles.spacing) / tiles.fit))
                        effect: modelData
                        tone: page.light.color || Theme.accent
                        selected: page.mine && page.light.effect === modelData
                        onClicked: page.change({ effect: modelData })
                    }
                }
            }
            Slide {
                visible: !!page.dev.caps.brightness
                from: page.dev.caps.brightness ? page.dev.caps.brightness[0] : 0
                to: page.dev.caps.brightness ? page.dev.caps.brightness[1] : 100
                label: page.part && page.zone in page.levels ? "Helligkeit dieser Zone" : "Helligkeit"
                value: page.part && page.zone in page.levels ? page.levels[page.zone] : page.dev.settings.brightness || 0
                format: v => Math.round(v / to * 100) + " %"
                onCommit: value => page.part && page.zone in page.levels ? app.send("zone_brightness", { [page.zone]: value }) : app.send("brightness", value)
            }
            Item { visible: !page.keyboard; Layout.fillHeight: true }
        }
    }

    LooksCard {
        visible: page.effects.filter(e => e !== "keys").length > 1
        dev: page.dev
        light: page.base
        onPicked: light => { page.zone = ""; app.send("lighting", Object.assign({}, page.base, light, { source: "app" })) }
    }

    Card {
        visible: !!page.dev.caps.leds
        icon: "light"
        title: page.painted ? "Das Lichtstudio malt gerade" : "Lichtstudio"
        hint: page.painted ? "Was du hier einstellst, gilt wieder, sobald das Lichtstudio aus ist oder dieses Gerät nicht mehr mitmacht."
                           : "Mehrere Effekte übereinander, einzelne LEDs malen und alle Geräte zusammen beleuchten."
        extra: Pill { text: "Lichtstudio öffnen"; icon: "light"; primary: !page.painted; onClicked: app.open("Studio", "") }
    }

    GridLayout {
        Layout.fillWidth: true
        columns: page.width > 760 ? 2 : 1
        columnSpacing: 16
        rowSpacing: 16
        visible: page.mine && page.light.effect !== "off"

        Card {
            Layout.preferredWidth: 1
            Layout.alignment: Qt.AlignTop
            visible: ["keys", "static", "breathe", "ripple", "reactive", "starlight"].indexOf(page.light.effect) >= 0
            icon: "drop"
            title: page.light.effect === "keys" ? "Pinselfarbe" : "Farbe"
            Segments {
                visible: page.blends
                options: [{ label: "Eine", value: "single" }, { label: "Zwei", value: "dual" }, { label: "Zufällig", value: "random" }]
                value: page.mode
                onPicked: value => page.change({ mode: value })
            }
            Txt { visible: page.mode === "random"; text: "Das Gerät wählt die Farben selbst."; color: Theme.dim; font.pixelSize: 13 }
            ColorPick {
                visible: page.mode !== "random"
                Layout.fillWidth: true
                value: page.light.effect === "keys" ? page.brush : page.light.color
                onPicked: color => page.light.effect === "keys" ? page.brush = color : page.change({ color: color })
            }
            Txt { visible: page.mode === "dual"; text: "Zweite Farbe"; font.weight: 600 }
            ColorPick {
                visible: page.mode === "dual"
                Layout.fillWidth: true
                value: page.light.color2 || "#bf5af2"
                onPicked: color => page.change({ color2: color })
            }
            Pill { visible: page.mode === "dual"; icon: "refresh"; text: "Farben tauschen"; onClicked: page.change({ color: page.light.color2 || "#bf5af2", color2: page.light.color }) }
            Flow {
                visible: page.light.effect === "keys"
                Layout.fillWidth: true
                spacing: 8
                Pill { text: "Alle Tasten füllen"; onClicked: page.change({ color: page.brush, keys: ({}) }) }
                Pill { text: "WASD"; onClicked: art.painted([23, 1, 19, 4]) }
                Pill { text: "F-Tasten"; onClicked: art.painted([55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66]) }
                Pill { text: "Pfeiltasten"; onClicked: art.painted([76, 77, 78, 79]) }
                Pill { visible: ["g915", "full"].indexOf(page.dev.art) >= 0; text: "Ziffernblock"; onClicked: art.painted(Array.from({ length: 17 }, (_, i) => 80 + i)) }
                Pill { visible: page.dev.art === "g915"; text: "G-Tasten"; onClicked: art.painted([180, 181, 182, 183, 184]) }
                Pill { visible: art.lamps.length > 0; text: "Medientasten"; onClicked: art.painted([155, 156, 157, 158]) }
            }
        }
        Card {
            Layout.preferredWidth: 1
            Layout.alignment: Qt.AlignTop
            visible: (page.logitech ? ["breathe", "cycle", "wave", "ripple"] : ["reactive", "starlight", "wave"]).indexOf(page.light.effect) >= 0
            icon: "gauge"
            title: "Bewegung"
            Slide {
                visible: page.logitech || page.light.effect !== "wave"
                label: "Tempo"
                from: 1; to: 100
                value: page.light.speed
                format: v => v + " %"
                onCommit: value => page.change({ speed: value })
            }
            Segments {
                visible: page.light.effect === "wave"
                options: [{ label: "Rechts", value: 1 }, { label: "Links", value: 6 }].concat(page.logitech ? [{ label: "Runter", value: 2 }, { label: "Hoch", value: 7 }] : [])
                value: page.light.direction
                onPicked: value => page.change({ direction: value })
            }
        }
        Card {
            Layout.preferredWidth: 1
            Layout.alignment: Qt.AlignTop
            visible: page.dev.caps.dims || (!!page.dev.caps.logo && page.zones.length === 0 && (page.logitech || ["cycle", "wave"].indexOf(page.light.effect) < 0))
            icon: Theme.kindIcon(page.dev.kind)
            title: page.dev.caps.logo ? page.dev.caps.dims ? "Logo und Pause" : "Logo" : "Pause"
            ColorPick {
                visible: !!page.dev.caps.logo
                Layout.fillWidth: true
                value: page.light.logo
                onPicked: color => page.change({ logo: color })
            }
            Slide {
                visible: !!page.dev.caps.dims
                label: "Licht aus bei Pause"
                hint: "Spart Akku. Die nächste Eingabe schaltet es wieder ein."
                from: 0; to: 60
                value: page.light.idle_minutes
                format: v => v ? "nach " + v + " Min." : "nie"
                onCommit: value => page.change({ idle_minutes: value })
            }
        }
    }
    // Nur Helligkeit, keine Effekte
    Card {
        visible: !!page.dev.caps.brightness && page.effects.length === 0
        icon: "light"
        title: "Helligkeit"
        Slide {
            from: page.dev.caps.brightness ? page.dev.caps.brightness[0] : 0
            to: page.dev.caps.brightness ? page.dev.caps.brightness[1] : 100
            label: "Gesamtes Gerät"
            value: page.dev.settings.brightness || 0
            format: v => Math.round(v / to * 100) + " %"
            onCommit: value => app.send("brightness", value)
        }
    }
}
