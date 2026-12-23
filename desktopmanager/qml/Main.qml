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
            : p.page === "Controls" ? (caps.controls || []).length > 0 || !!caps.stages : true)
    }
    // Schließt eine angefangene Eingabe ab: Textfelder übernehmen ihren Inhalt, Kürzelfelder hören auf zu warten
    function settle() {
        const item = activeFocusItem
        if (item && (item.cursorPosition !== undefined || item.capturing)) item.focus = false
    }
    function reveal(area) {
        const item = activeFocusItem
        let above = item
        while (above && above !== area.contentItem) above = above.parent
        if (!above) return
        const y = item.mapToItem(area.contentItem, 0, 0).y
        const highest = Math.max(0, area.contentHeight - area.height)
        if (y - 12 < area.contentY) area.contentY = Math.max(0, y - 12)
        else if (y + item.height + 12 > area.contentY + area.height) area.contentY = Math.min(highest, y + item.height + 12 - area.height)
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
    function status(device) {
        if (!device.access) return "Zugriff fehlt"
        if (!device.online) return "Schläft oder ist aus"
        if (device.error) return "Nur Anzeige"
        return device.battery && device.battery.charging ? "Lädt" : "Verbunden"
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
            Layout.preferredHeight: 68
            color: Theme.header
            RowLayout {
                anchors { fill: parent; leftMargin: 20; rightMargin: 20 }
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
                        Txt { text: "Desktop"; font.pixelSize: 21; font.weight: 700 }
                        Txt { text: "Manager"; font.pixelSize: 21; font.weight: 700; color: Theme.accent }
                    }
                    Txt { text: "Alles für Maus, Tastatur und Headset"; font.pixelSize: 12; color: Theme.dim }
                }
                Pill { text: "Übersicht"; icon: "home"; selected: app.page === "Overview"; onClicked: app.open("Overview", "") }
                Pill { text: "Lichtstudio"; icon: "light"; selected: app.page === "Studio"; onClicked: app.open("Studio", "") }
                Pill { text: "Updates"; icon: "download"; selected: app.page === "Updates"; primary: false; onClicked: app.open("Updates", "") }
                Pill { text: "Einstellungen"; icon: "gear"; selected: app.page === "Settings"; onClicked: app.open("Settings", "") }
                Pill { text: "Info"; icon: "info"; selected: app.page === "About"; onClicked: app.open("About", "") }
            }
        }
        // Statusleiste
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 30
            color: Theme.strip
            Rectangle { width: parent.width; height: 1; color: Theme.line }
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.line }
            Row {
                anchors { left: parent.left; leftMargin: 20; right: versionLabel.left; rightMargin: 20; verticalCenter: parent.verticalCenter }
                clip: true
                spacing: 24
                Repeater {
                    model: app.devices.length
                    Row {
                        id: chip
                        required property int index
                        readonly property var dev: app.devices[index]
                        spacing: 7
                        Rectangle {
                            anchors.verticalCenter: parent.verticalCenter
                            width: 8; height: 8; radius: 4
                            color: !chip.dev.access ? Theme.red : chip.dev.online ? Theme.green : Theme.faint
                        }
                        Txt { text: chip.dev.name; font.pixelSize: 12; color: Theme.dim }
                        Txt {
                            text: chip.dev.battery ? chip.dev.battery.percent + " %" : app.status(chip.dev)
                            font.family: Theme.mono; font.pixelSize: 12; font.weight: 600
                            color: chip.dev.battery ? Theme.battery(chip.dev.battery.percent, chip.dev.battery.charging) : Theme.dim
                        }
                    }
                }
                Txt { visible: app.devices.length === 0; text: "Suche Geräte …"; font.pixelSize: 12; color: Theme.dim }
            }
            Txt {
                id: versionLabel
                anchors { right: parent.right; rightMargin: 20; verticalCenter: parent.verticalCenter }
                text: (Theme.statics.demo ? "Demo · " : "") + "Version " + Theme.statics.version
                font.pixelSize: 12
                color: Theme.faint
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            // Navigation
            Flickable {
                Layout.preferredWidth: 252
                Layout.fillHeight: true
                id: navArea
                contentHeight: nav.implicitHeight + 32
                Connections { target: app; function onActiveFocusItemChanged() { app.reveal(navArea) } }
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                Column {
                    id: nav
                    x: 16
                    y: 18
                    width: parent.width - 20
                    spacing: 16
                    Repeater {
                        model: app.devices.length
                        Glass {
                            id: group
                            required property int index
                            readonly property var dev: app.devices[index]
                            // Bei vielen Geräten ist nur das gewählte aufgeklappt
                            readonly property bool open: app.devices.length <= 2 || app.deviceId === dev.id
                            readonly property var pages: app.pagesOf(dev)
                            width: nav.width
                            height: groupColumn.implicitHeight + 16
                            Column {
                                id: groupColumn
                                x: 8
                                y: 8
                                width: parent.width - 16
                                spacing: 2
                                Rectangle {
                                    id: groupHead
                                    readonly property bool usable: !group.open && group.pages.length > 0
                                    width: parent.width
                                    height: 44
                                    radius: 12
                                    color: usable && headArea.containsMouse ? Theme.panelStrong : "transparent"
                                    border.width: activeFocus ? 1 : 0
                                    border.color: Theme.tint(Theme.accent, 0.55)
                                    activeFocusOnTab: usable
                                    Accessible.role: Accessible.Button
                                    Accessible.name: group.dev.name
                                    Keys.onSpacePressed: app.open(group.pages[0].page, group.dev.id)
                                    MouseArea {
                                        id: headArea
                                        anchors.fill: parent
                                        enabled: groupHead.usable
                                        hoverEnabled: true
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: app.open(group.pages[0].page, group.dev.id)
                                    }
                                    Icon {
                                        id: chevron
                                        visible: groupHead.usable
                                        anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter }
                                        name: "down"; size: 15; color: Theme.dim
                                    }
                                    Icon { id: kindIcon; x: 8; anchors.verticalCenter: parent.verticalCenter; name: Theme.kindIcon(group.dev.kind); color: Theme.accent }
                                    Column {
                                        anchors { left: kindIcon.right; leftMargin: 10; right: chevron.visible ? chevron.left : parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter }
                                        Txt { width: parent.width; text: group.dev.name; font.weight: 600; font.pixelSize: 13; elide: Text.ElideRight }
                                        Txt { text: app.status(group.dev); font.pixelSize: 11; color: Theme.dim }
                                    }
                                }
                                Repeater {
                                    model: group.open ? group.pages.length : 0
                                    Rectangle {
                                        id: item
                                        required property int index
                                        readonly property var info: group.pages[index] || ({ page: "", icon: "info", label: "" })
                                        readonly property bool on: app.page === info.page && app.deviceId === group.dev.id
                                        width: groupColumn.width
                                        height: 38
                                        radius: 12
                                        color: on ? Theme.tint(Theme.accent, 0.2) : area.containsMouse ? Theme.panelStrong : "transparent"
                                        border.width: on || activeFocus ? 1 : 0
                                        border.color: Theme.tint(Theme.accent, 0.55)
                                        activeFocusOnTab: true
                                        Accessible.role: Accessible.PageTab
                                        Accessible.name: info.label
                                        Keys.onSpacePressed: app.open(info.page, group.dev.id)
                                        Icon { id: itemIcon; x: 12; anchors.verticalCenter: parent.verticalCenter; size: 17; name: item.info.icon; color: item.on ? Theme.accent : Theme.dim }
                                        Txt { anchors { left: itemIcon.right; leftMargin: 11; verticalCenter: parent.verticalCenter } text: item.info.label; font.weight: item.on ? 600 : 400; color: item.on ? Theme.text : Theme.dim }
                                        MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: app.open(item.info.page, group.dev.id) }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            Loader {
                id: loader
                Layout.fillWidth: true
                Layout.fillHeight: true
                source: "pages/" + app.page + ".qml"
                onLoaded: appear.restart()
                NumberAnimation { id: appear; target: loader; property: "opacity"; from: 0; to: 1; duration: 180 }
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
        anchors { bottom: parent.bottom; bottomMargin: 26; horizontalCenter: parent.horizontalCenter }
        width: Math.min(noteRow.implicitWidth + 40, app.width - 80)
        height: noteText.implicitHeight + 24
        radius: 16
        color: Theme.popup
        border.color: failed ? Theme.red : Theme.green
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
