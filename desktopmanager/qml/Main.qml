import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "components"

ApplicationWindow {
    id: app
    width: 1280
    height: 840
    minimumWidth: 980
    minimumHeight: 640
    title: "DesktopManager"
    color: Theme.bg

    readonly property var devices: JSON.parse(backend.devicesJson)
    property string page: "Overview"
    property string deviceId
    property var current: null   // gewähltes Gerät, bleibt beim Verschwinden als letzter Stand stehen
    property string wantedDevice // vom Tray gesetzt
    property string wantedPage   // „Seite|Gerät“ vom letzten Mal
    readonly property string watching: !visible || visibility === Window.Minimized ? "" : deviceId || "*"
    // Neue Version oder Firmware: Punkt am Reiter
    readonly property bool news: {
        const info = JSON.parse(updates ? updates.json : '{"app":{},"firmware":{"rows":[]}}')
        return !!info.app.new || !!info.app.ready || info.firmware.rows.some(row => row.state === "update")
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
        { page: "KeyLight", icon: "light", label: "Beleuchtung" },
        { page: "Screen", icon: "display", label: "Display" },
        { page: "KeyMacros", icon: "grid", label: "G-Tasten" },
        { page: "KeyGame", icon: "lock", label: "Spielmodus" },
        { page: "Profiles", icon: "bookmark", label: "Profile" },
        { page: "Tone", icon: "levels", label: "Equalizer" },
        { page: "Controls", icon: "sliders", label: "Funktionen" },
        { page: "KeyLink", icon: "radio", label: "Verbindung" }
    ]
    readonly property var links: ({
        cable: { icon: "cable", label: "USB-Kabel" },
        radio: { icon: "radio", label: "Funk-Empfänger" },
        bluetooth: { icon: "bluetooth", label: "Bluetooth" }
    })

    function pagesOf(device) {
        if (!device.configurable) return []
        if (device.vendor === "rapoo") return mousePages
        const caps = device.caps
        return devicePages.filter(p =>
            p.page === "KeyLight" ? (caps.effects || []).length > 0 || !!caps.brightness
            : p.page === "Screen" ? !!caps.screen
            : p.page === "KeyLink" ? device.vendor !== "steelseries" || !caps.leds || device.kind !== "keyboard"
            : p.page === "KeyMacros" ? caps.g_keys > 0
            : p.page === "KeyGame" ? !!caps.disable_keys
            : p.page === "Profiles" ? device.vendor === "logitech" && !!caps.profiles
            : p.page === "Tone" ? device.kind === "headset" && ((caps.controls || []).some(c => c.group === "Equalizer") || !!caps.eq_note)
            : p.page === "Controls" ? (caps.controls || []).some(c => c.group !== "Equalizer") || !!caps.stages : true)
    }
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
        const device = devices.find(d => d.id === wantedDevice)
        if (device) {
            const first = pagesOf(device)[0]
            if (!first) current = device   // die Übersicht zeigt es dann groß
            first ? open(first.page, device.id) : open("Overview", "")
        }
        wantedDevice = ""
    }

    background: Canvas {
        id: sky
        property var preset: Theme.preset
        onPresetChanged: requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            const c = getContext("2d")
            c.reset()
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
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // Kopfzeile
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 66
            color: Theme.header
            gradient: Gradient {
                GradientStop { position: 0; color: Theme.header }
                GradientStop { position: 1; color: Theme.tint(Theme.header, Theme.header.a * 0.7) }
            }
            RowLayout {
                anchors { fill: parent; leftMargin: 20; rightMargin: 18 }
                spacing: 14
                Image {
                    source: "../assets/desktopmanager.svg"
                    sourceSize: Qt.size(88, 88)
                    Layout.preferredWidth: 44
                    Layout.preferredHeight: 44
                }
                Column {
                    Layout.fillWidth: true
                    Row {
                        Txt { text: "Desktop"; font.pixelSize: 21; font.weight: 700; font.letterSpacing: -0.3 }
                        Txt { text: "Manager"; font.pixelSize: 21; font.weight: 700; font.letterSpacing: -0.3; color: Theme.accentText }
                    }
                    Txt { text: "Alles für Maus, Tastatur und Headset"; font.pixelSize: 12; color: Theme.dim }
                }
                NavTabs {
                    tabs: [
                        { page: "Overview", icon: "home", label: "Übersicht" },
                        { page: "Studio", icon: "light", label: "Lichtstudio" },
                        { page: "Updates", icon: "download", label: "Updates", dot: app.news },
                        { page: "Settings", icon: "gear", label: "Einstellungen" },
                        { page: "About", icon: "info", label: "Info" }
                    ]
                }
            }
            // Lichtkante zur Statusleiste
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
        StatusStrip { Layout.fillWidth: true }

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

    // Kurzmeldung unten
    Rectangle {
        id: note
        property bool failed: false
        anchors { bottom: parent.bottom; bottomMargin: noteTimer.running ? 26 : 12; horizontalCenter: parent.horizontalCenter }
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
