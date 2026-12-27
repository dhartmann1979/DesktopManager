import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "components"

ApplicationWindow {
    id: app
    width: 1280
    height: 840
    minimumWidth: own ? 1032 : 980
    minimumHeight: own ? 692 : 640
    title: "DesktopManager"
    // Eigener Rahmen: durchsichtiges Fenster, darin die runde Fläche mit weichem Schatten
    readonly property bool own: Theme.settings.own_frame
    // Vergrößert oder am Bildschirmrand eingerastet: ohne Schatten und Rundung. Das Einrasten meldet Wayland nicht, dort zählt die Höhe.
    readonly property bool filled: visibility === Window.Maximized || visibility === Window.FullScreen || height >= Screen.height - 56
    readonly property int gap: own && !filled ? 26 : 0
    readonly property int corner: own && !filled ? 18 : 0
    readonly property rect grip: Qt.rect(gap - 8, gap - 8, width - 2 * gap + 16, height - 2 * gap + 16)
    flags: own ? Qt.Window | Qt.FramelessWindowHint : Qt.Window
    color: own ? "transparent" : Theme.bg

    readonly property var devices: JSON.parse(backend.devicesJson)
    property string page: "Overview"
    property string deviceId
    property var current: null   // gewähltes Gerät, bleibt beim Verschwinden als letzter Stand stehen
    property string wantedDevice // vom Tray gesetzt
    property string wantedPage   // „Seite|Gerät“ vom letzten Mal
    readonly property string watching: !visible || visibility === Window.Minimized ? "" : deviceId || "*"
    // Neue Version oder ein hängendes Gerät: Punkt am Reiter
    readonly property bool news: {
        const info = JSON.parse(updates ? updates.json : '{"app":{}}')
        return !!info.app.new || !!info.app.ready
            || JSON.parse(rescue ? rescue.json : "{}").waiting === true
    }
    onWatchingChanged: { Theme.awake = watching !== ""; backend.watch(watching) }
    onActiveChanged: if (active) backend.watch(watching)

    readonly property var mousePages: [
        { page: "MousePower", icon: "gauge", label: "Leistung" },
        { page: "MouseButtons", icon: "mouse", label: "Tasten" },
        { page: "MouseSensor", icon: "target", label: "Sensor & Energie" },
        { page: "MousePresets", icon: "bookmark", label: "Vorlagen" }
    ]
    readonly property var devicePages: [
        { page: "Pad", icon: "gamepad", label: "Eingaben" },
        { page: "KeyLight", icon: "light", label: "Beleuchtung" },
        { page: "KeyMacros", icon: "grid", label: "G-Tasten" },
        { page: "KeyGame", icon: "lock", label: "Spielmodus" },
        { page: "Screen", icon: "display", label: "Display" },
        { page: "Tone", icon: "levels", label: "Equalizer" },
        { page: "Controls", icon: "sliders", label: "Funktionen" },
        { page: "Profiles", icon: "bookmark", label: "Profile" },
        { page: "KeyLink", icon: "radio", label: "Verbindung" }
    ]
    // Seiten, die zusammengehören: Das Menü nennt nur die erste, gewechselt wird oben auf der Seite
    readonly property var areas: [
        [{ page: "Settings", label: "Einstellungen" }, { page: "Updates", label: "Updates", dot: news }, { page: "About", label: "Über" }],
        [{ page: "Studio", label: "Meine Szenen" }, { page: "Templates", label: "Vorlagen" }],
        [{ page: "KeyMacros", label: "G-Tasten" }, { page: "KeyGame", label: "Spielmodus" }]
    ]
    readonly property var links: ({
        cable: { icon: "cable", label: "USB-Kabel" },
        radio: { icon: "radio", label: "Funk-Empfänger" },
        bluetooth: { icon: "bluetooth", label: "Bluetooth" },
        builtin: { icon: "chip", label: "Eingebaut" }
    })

    function pagesOf(device) {
        if (!device.configurable) return []
        if (device.vendor === "rapoo") return mousePages
        const caps = device.caps
        return devicePages.filter(p =>
            p.page === "Pad" ? !!caps.pad
            : p.page === "KeyLight" ? (caps.effects || []).length > 0 || !!caps.brightness
            : p.page === "Screen" ? !!caps.screen
            : p.page === "KeyLink" ? !device.id.startsWith("notebook-") && !device.id.startsWith("pad-") && (device.vendor !== "steelseries" || !caps.leds || device.kind !== "keyboard")
            : p.page === "KeyMacros" ? caps.g_keys > 0
            : p.page === "KeyGame" ? !!caps.disable_keys
            : p.page === "Profiles" ? device.vendor === "logitech" && !!caps.profiles
            : p.page === "Tone" ? device.kind === "headset" && ((caps.controls || []).some(c => c.group === "Equalizer") || !!caps.eq_note)
            : p.page === "Controls" ? (caps.controls || []).some(c => c.group !== "Equalizer") || !!caps.stages || (caps.locked || []).length > 0 : true)
    }
    function areaOf(name, device) {
        if (name === "Service") name = "Updates"   // steht nicht im Umschalter
        const area = areas.find(a => a.some(p => p.page === name)) || []
        const shown = device ? area.filter(p => pagesOf(device).some(q => q.page === p.page)) : area
        return shown.length > 1 ? shown : []
    }
    // Einträge im Menü des Geräts
    function menuOf(device) {
        return pagesOf(device).filter(p => (areaOf(p.page, device)[0] || p).page === p.page)
            .map(p => areaOf(p.page, device).length ? Object.assign({}, p, { label: "Tasten" }) : p)
    }
    function askFlash(name, text, way, id) { settle(); gate.ask(name, text, way, id) }
    function toggleSize() { visibility === Window.Maximized ? showNormal() : showMaximized() }
    // Schließt eine angefangene Eingabe ab: Textfelder übernehmen ihren Inhalt, Kürzelfelder hören auf zu warten
    function settle() {
        const item = activeFocusItem
        if (item && (item.cursorPosition !== undefined || item.capturing)) item.focus = false
    }
    function open(pageName, id) {
        settle()
        // Dieselbe Seite für ein anderes Gerät: neu aufbauen, sonst zeigt sie noch das vorige
        const rebuild = !!id && id !== deviceId && pageName === page
        if (id) {
            current = devices.find(d => d.id === id)
            deviceId = id
        } else {
            deviceId = ""
        }
        page = pageName
        if (rebuild) {
            loader.active = false
            loader.active = true
        }
    }
    function send(key, value) {
        backend.set(deviceId, key, JSON.stringify(value), Theme.live)
    }
    function status(device, brief) {
        if (!device.access) return "Zugriff fehlt"
        if (device.link === "builtin") return "Eingebaut"
        if (!device.online) return "Schläft oder ist aus"
        if (device.battery && cable(device.battery)) return cable(device.battery, brief)
        if (device.error) return "Nur Anzeige"
        return device.battery && device.battery.charging ? device.battery.full ? "Voll geladen" : "Lädt" : "Verbunden"
    }
    // Zum Beispiel „Ohne Kabel seit 13:03“. Leer, wenn das Gerät sein Kabel nicht meldet.
    function cable(battery, brief) {
        if (battery.cable === undefined || battery.cable === null) return ""
        const text = !battery.cable ? "Ohne Kabel" : battery.full ? "Voll, am Ladekabel" : "Am Kabel, lädt"
        if (brief || !battery.cable_since) return text
        const at = new Date(battery.cable_since * 1000)
        return text + " seit " + Qt.formatDateTime(at, Date.now() - at.getTime() < 86400000 ? "HH:mm" : "dd.MM. HH:mm")
    }
    function remaining(device) {
        const hours = device.hours_left
        if (!hours) return ""
        return hours >= 48 ? "noch ca. " + Math.round(hours / 24) + " Tage" : "noch ca. " + Math.max(1, Math.round(hours)) + " Std."
    }

    onDevicesChanged: {
        if (!deviceId) return
        const found = devices.find(d => d.id === deviceId)
        if (found && found.configurable) current = found
        else open("Overview", "")
    }
    onWantedPageChanged: {
        const [name, id] = wantedPage.split("|")
        if (!id || devices.some(d => d.id === id && d.configurable)) open(name, id)
    }
    onWantedDeviceChanged: {
        if (wantedDevice === "settings") open("Settings", "")   // aus der Erweiterung im Desktop
        const device = devices.find(d => d.id === wantedDevice)
        if (device) {
            const first = pagesOf(device)[0]
            if (!first) current = device   // die Übersicht zeigt es dann groß
            first ? open(first.page, device.id) : open("Overview", "")
        }
        wantedDevice = ""
    }

    background: Item {
        Shadow { visible: app.gap > 0; anchors.fill: sky; opacity: app.active ? 0.8 : 0.45 }
        Canvas {
            id: sky
            anchors { fill: parent; margins: app.gap }
            property var preset: Theme.preset
            onPresetChanged: requestPaint()
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()
            // Der leuchtende Planet und die Sterne aus dem Logo, ganz zurückhaltend
            function planet(c) {
                const x = width * 0.86, y = height * 0.98, r = Math.min(width, height) * 0.46
                const halo = c.createRadialGradient(x, y, r * 0.92, x, y, r * 1.3)
                halo.addColorStop(0, "rgba(40,130,255,0.34)")
                halo.addColorStop(1, "rgba(40,130,255,0)")
                c.fillStyle = halo
                c.fillRect(0, 0, width, height)
                const ball = c.createRadialGradient(x - r * 0.4, y - r * 0.5, 0, x, y, r)
                ball.addColorStop(0, "rgba(34,96,190,0.75)")
                ball.addColorStop(0.7, "rgba(10,34,92,0.85)")
                ball.addColorStop(1, "rgba(5,14,48,0.95)")
                c.fillStyle = ball
                c.beginPath()
                c.arc(x, y, r, 0, Math.PI * 2)
                c.fill()
                c.lineWidth = 1.5
                c.strokeStyle = "rgba(120,205,255,0.32)"
                c.stroke()
                for (let i = 0; i < 90; i++) {   // immer dieselben Sterne, kein Zufall
                    const sx = (i * 0.6180339 % 1) * width, sy = (i * 0.7548777 % 1) * height
                    if (Math.hypot(sx - x, sy - y) < r * 1.05) continue
                    c.fillStyle = i % 7 === 0 ? "rgba(214,120,255,0.7)" : "rgba(170,215,255," + (0.15 + i % 5 * 0.09) + ")"
                    const d = i % 9 === 0 ? 2 : 1.2
                    c.fillRect(sx, sy, d, d)
                }
            }
            onPaint: {
                const c = getContext("2d")
                c.reset()
                if (app.corner) {
                    c.beginPath()
                    c.roundedRect(0, 0, width, height, app.corner, app.corner)
                    c.clip()
                }
                c.fillStyle = Theme.bg
                c.fillRect(0, 0, width, height)
                const blob = (x, y, r, color, alpha) => {
                    const g = c.createRadialGradient(x, y, 0, x, y, r)
                    const base = Qt.color(color)
                    g.addColorStop(0, Theme.tint(base, alpha))
                    g.addColorStop(0.5, Theme.tint(base, alpha * 0.36))
                    g.addColorStop(1, Theme.tint(base, 0))
                    c.fillStyle = g
                    c.fillRect(0, 0, width, height)
                }
                const strength = Theme.light ? 0.62 : 0.36
                blob(width * 0.12, height * 0.2, width * 0.42, preset.glow1, strength)
                blob(width * 0.95, height * 0.12, width * 0.40, preset.glow2, strength * 0.85)
                blob(width * 0.72, height * 1.04, width * 0.42, preset.glow3, strength * 0.5)
                if (Theme.edgy) planet(c)
            }
        }
        Rectangle { // feine Lichtkante rundum
            visible: app.corner > 0
            z: 1
            anchors.fill: sky
            radius: app.corner
            color: "transparent"
            border.color: Theme.light ? Qt.rgba(0, 0, 0, 0.14) : Qt.rgba(1, 1, 1, 0.14)
        }
    }

    ColumnLayout {
        anchors { fill: parent; margins: app.gap }
        spacing: 0

        // Kopfzeile
        Item {
            Layout.fillWidth: true
            Layout.preferredHeight: 60
            Item { // schneidet die unteren Rundungen ab
                anchors.fill: parent
                clip: true
                Rectangle {
                    width: parent.width
                    height: parent.height + app.corner
                    radius: app.corner
                    gradient: Gradient {
                        GradientStop { position: 0; color: Theme.header }
                        GradientStop { position: 1; color: Theme.tint(Theme.header, Theme.header.a * 0.7) }
                    }
                }
            }
            DragHandler { enabled: app.own; target: null; onActiveChanged: if (active) app.startSystemMove() }
            TapHandler { enabled: app.own; onDoubleTapped: app.toggleSize() }
            RowLayout {
                anchors { fill: parent; leftMargin: 20; rightMargin: 18 }
                spacing: 14
                Image {
                    source: Theme.brand + "desktopmanager.svg"
                    sourceSize: Qt.size(88, 88)
                    Layout.preferredWidth: 44
                    Layout.preferredHeight: 44
                }
                Column {
                    Layout.fillWidth: true
                    Row {
                        Txt { text: Theme.edgy ? "DESKTOP" : "Desktop"; font.pixelSize: 21; font.family: Theme.display; font.italic: Theme.edgy; font.weight: Theme.bold }
                        Txt { text: Theme.edgy ? "MANAGER" : "Manager"; font.pixelSize: 21; font.family: Theme.display; font.italic: Theme.edgy; font.weight: Theme.bold; color: Theme.accentText }
                    }
                    Txt { text: "von Tafkardarso" + (Theme.statics.demo ? " · Demo" : ""); font.pixelSize: 12; color: Theme.dim }
                }
                NavTabs {
                    tabs: [
                        { page: "Overview", icon: "home", label: "Übersicht" },
                        { page: "Studio", icon: "light", label: "Lichtstudio" },
                        { page: "Games", icon: "gamepad", label: "Spiele", dot: !!games && JSON.parse(games.json).playing !== null },
                        { page: "Settings", icon: "gear", label: "Einstellungen", dot: app.news }
                    ]
                }
                WindowButtons { visible: app.own }
            }
            // Lichtkante zur Seite
            Rectangle {
                anchors.bottom: parent.bottom
                width: parent.width
                height: 1
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: Theme.tint(Theme.accent, 0.7) }
                    GradientStop { position: 0.35; color: Theme.line }
                    GradientStop { position: 0.8; color: Theme.line }
                    GradientStop { position: 1; color: Theme.tint(Theme.accent2, 0.5) }
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            Item {
                id: side
                Layout.preferredWidth: app.width >= 1500 ? 304 : app.width >= 1150 ? 272 : 246
                Layout.fillHeight: true
                DeviceNav { x: 16; y: 20; width: side.width - 16; maxHeight: side.height - 40 }
            }

            Loader {
                id: loader
                Layout.fillWidth: true
                Layout.fillHeight: true
                source: "pages/" + app.page + ".qml"
                enabled: !gate.visible
                onLoaded: appear.restart()
                transform: Translate { id: shift }
                ParallelAnimation {
                    id: appear
                    NumberAnimation { target: loader; property: "opacity"; from: 0; to: 1; duration: 200 }
                    NumberAnimation { target: shift; property: "y"; from: 14; to: 0; duration: 260; easing.type: Easing.OutCubic }
                }
            }
        }
    }

    // Ein Klick neben das Eingabefeld beendet die Eingabe, bevor er selbst etwas auslöst
    Item {
        anchors.fill: parent
        PointHandler {
            onActiveChanged: {
                const item = app.activeFocusItem
                if (active && item && !item.contains(item.mapFromItem(null, point.scenePosition.x, point.scenePosition.y))) app.settle()
            }
        }
    }

    WindowEdges { anchors { fill: parent; margins: app.gap - 8 } visible: app.gap > 0 }

    FlashGate { id: gate; anchors { fill: parent; margins: app.gap } radius: app.corner }

    // Kurzmeldung unten
    Rectangle {
        id: note
        property bool failed: false
        anchors { bottom: parent.bottom; bottomMargin: app.gap + (noteTimer.running ? 26 : 12); horizontalCenter: parent.horizontalCenter }
        width: Math.min(noteRow.implicitWidth + 40, app.width - 80)
        height: noteText.implicitHeight + 24
        radius: 16
        color: Theme.popup
        border.color: failed ? Theme.red : Theme.green
        Shadow { }
        Behavior on anchors.bottomMargin { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
        opacity: noteTimer.running ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 200 } }
        Row {
            id: noteRow
            anchors.centerIn: parent
            spacing: 10
            Icon { anchors.verticalCenter: parent.verticalCenter; name: note.failed ? "info" : "check"; size: 18; color: note.failed ? Theme.red : Theme.green }
            Txt { id: noteText; width: Math.min(implicitWidth, app.width - 160); wrapMode: Text.Wrap }
        }
        Timer { id: noteTimer; interval: note.failed ? 7000 : 2600 }
        TapHandler { onTapped: noteTimer.stop() }
        function announce(text, failed) {
            noteText.text = text
            note.failed = failed
            noteTimer.restart()
        }
        Connections { target: backend; function onToast(text, failed) { note.announce(text, failed) } }
        Connections { target: updates; function onToast(text, failed) { note.announce(text, failed) } }
    }
}
