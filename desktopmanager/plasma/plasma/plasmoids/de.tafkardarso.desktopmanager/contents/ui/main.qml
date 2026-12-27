import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as Components
import org.kde.plasma.extras as Extras
import org.kde.plasma.workspace.dbus as DBus
import org.kde.kirigami as Kirigami

// Reads the running DesktopManager app over D-Bus and passes the quick controls on to it.
PlasmoidItem {
    id: root

    readonly property string service: "de.tafkardarso.DesktopManager"
    readonly property bool running: watcher.registered
    property var devices: []
    property var panel: []     // ids of the devices to show in the panel, from left to right; chosen in the app
    readonly property var shown: panel.map(id => devices.find(d => d.id === id)).filter(d => d && d.battery)
    property string open: ""   // device whose controls are unfolded
    readonly property var lowest: devices.filter(d => d.battery).sort((a, b) => a.battery.percent - b.battery.percent)[0] || null
    readonly property bool german: Qt.locale().name.startsWith("de")

    function say(english, german) { return root.german ? german : english }

    function call(member, args, done) {
        const reply = DBus.SessionBus.asyncCall({ service: service, path: "/de/tafkardarso/DesktopManager", iface: service + "1", member: member, arguments: args || [] })
        if (done)
            reply.finished.connect(() => { if (!reply.isError) done(reply.value) })
    }
    function take(text) {
        const state = JSON.parse(text)
        devices = state.devices
        panel = state.panel || []
    }
    function refresh() {
        if (running) {
            call("SetPanel", ["plasma", true])   // the app takes away its own tray icons
            call("GetState", [], take)
        } else {
            devices = []
        }
    }
    function icon(kind) {
        return ({ mouse: "input-mouse", keyboard: "input-keyboard", keypad: "input-keyboard", headset: "audio-headset", touchpad: "input-touchpad", tablet: "input-tablet" })[kind] || "input-gaming"
    }
    function levelColor(battery) {
        return battery.charging ? Kirigami.Theme.positiveTextColor : battery.percent <= 15 ? Kirigami.Theme.negativeTextColor
             : battery.percent <= 30 ? Kirigami.Theme.neutralTextColor : Kirigami.Theme.highlightColor
    }
    function describe(d) {
        const link = ({ cable: say("USB cable", "USB-Kabel"), radio: say("Wireless", "Funk"), bluetooth: "Bluetooth" })[d.link] || ""
        let state = ""
        if (!d.access && !d.battery)
            state = say("No access", "Kein Zugriff")
        else if (!d.battery)
            state = d.link === "cable" ? "" : d.online ? say("Battery level unknown", "Akkustand unbekannt") : say("Asleep or off", "Schläft oder ist aus")
        else if (d.battery.charging)
            state = d.battery.full ? say("Fully charged", "Voll geladen") : say("Charging", "Lädt")
        else if (!d.online)
            state = say("Asleep", "Schläft")
        else if (d.hours_left >= 48)
            state = say("About %1 days left", "Noch etwa %1 Tage").replace("%1", Math.round(d.hours_left / 24))
        else if (d.hours_left)
            state = say("About %1 h left", "Noch etwa %1 Std.").replace("%1", Math.max(1, Math.round(d.hours_left)))
        return [state, link].filter(t => t).join(" · ")
    }

    Plasmoid.icon: "desktopmanager-symbolic"
    Plasmoid.status: lowest && lowest.battery.percent <= 15 && !lowest.battery.charging ? PlasmaCore.Types.NeedsAttentionStatus : running ? PlasmaCore.Types.ActiveStatus : PlasmaCore.Types.PassiveStatus
    toolTipMainText: "DesktopManager"
    toolTipSubText: devices.filter(d => d.battery).map(d => d.name + ": " + (d.battery.level || d.battery.percent + " %")).join("\n") || (running ? say("No device found", "Kein Gerät gefunden") : say("Not running", "Läuft nicht"))
    switchWidth: Kirigami.Units.gridUnit * 14
    switchHeight: Kirigami.Units.gridUnit * 10

    Plasmoid.contextualActions: [
        PlasmaCore.Action {
            text: root.say("Open DesktopManager", "DesktopManager öffnen")
            icon.name: "desktopmanager"
            enabled: root.running
            onTriggered: root.call("Open", [""])
        },
        PlasmaCore.Action {
            text: root.say("Quit DesktopManager", "DesktopManager beenden")
            icon.name: "application-exit"
            enabled: root.running
            onTriggered: root.call("Quit")
        }
    ]

    DBus.DBusServiceWatcher {
        id: watcher
        busType: DBus.BusType.Session
        watchedService: root.service
        onRegisteredChanged: root.refresh()
    }
    DBus.SignalWatcher {
        busType: DBus.BusType.Session
        service: root.service
        path: "/de/tafkardarso/DesktopManager"
        iface: root.service + "1"
        function dbusStateChanged(text) { root.take(text) }
    }
    Component.onCompleted: refresh()
    Component.onDestruction: call("SetPanel", ["plasma", false])

    // On the panel itself there is room for one icon and level per device. The system tray gives every widget a single square:
    // there one bar per device stands under the icon, in the same order.
    compactRepresentation: MouseArea {
        id: compact
        readonly property bool tray: !!(Plasmoid.containmentDisplayHints & PlasmaCore.Types.ContainmentDrawsPlasmoidHeading)
        readonly property bool wide: !tray && Plasmoid.formFactor === PlasmaCore.Types.Horizontal && root.shown.length > 0
        Layout.minimumWidth: wide ? row.implicitWidth : -1
        Layout.maximumWidth: wide ? row.implicitWidth : -1
        hoverEnabled: true
        activeFocusOnTab: true
        Accessible.name: root.toolTipMainText + ", " + root.toolTipSubText
        Accessible.role: Accessible.Button
        Keys.onReturnPressed: root.expanded = !root.expanded
        Keys.onSpacePressed: root.expanded = !root.expanded
        onClicked: root.expanded = !root.expanded
        RowLayout {
            id: row
            visible: compact.wide
            anchors.centerIn: parent
            height: parent.height
            spacing: Kirigami.Units.smallSpacing
            Repeater {
                model: compact.wide ? root.shown.length : 0
                RowLayout {
                    id: entry
                    required property int index
                    readonly property var device: root.shown[index]
                    spacing: 2
                    opacity: device && device.online ? 1 : 0.6
                    Kirigami.Icon {
                        Layout.preferredWidth: Math.min(Kirigami.Units.iconSizes.smallMedium, compact.height)
                        Layout.preferredHeight: Layout.preferredWidth
                        source: root.icon(entry.device ? entry.device.kind : "")
                        active: compact.containsMouse
                    }
                    Components.Label {
                        text: entry.device ? (entry.device.battery.level || entry.device.battery.percent + " %") : ""
                        color: entry.device && (entry.device.battery.charging || entry.device.battery.percent <= 30) ? root.levelColor(entry.device.battery) : Kirigami.Theme.textColor
                    }
                }
            }
        }
        Kirigami.Icon {
            id: symbol
            visible: !compact.wide
            anchors.centerIn: parent
            anchors.verticalCenterOffset: bars.visible ? -2 : 0
            width: Math.min(parent.width, parent.height) - (bars.visible ? 4 : 0)
            height: width
            source: Plasmoid.icon
            isMask: true
            color: Kirigami.Theme.textColor
            active: compact.containsMouse
            opacity: root.running ? 1 : 0.5
        }
        Row {
            id: bars
            visible: symbol.visible && root.shown.length > 0
            anchors { left: symbol.left; right: symbol.right; top: symbol.bottom; topMargin: 1 }
            spacing: 1
            Repeater {
                model: root.shown.length
                Rectangle {
                    id: bar
                    required property int index
                    readonly property var battery: root.shown[index] ? root.shown[index].battery : null
                    width: (bars.width - bars.spacing * (root.shown.length - 1)) / root.shown.length
                    height: 3
                    radius: 1
                    color: Qt.alpha(Kirigami.Theme.textColor, 0.25)
                    Rectangle {
                        width: bar.battery ? Math.max(1, parent.width * bar.battery.percent / 100) : 0
                        height: parent.height
                        radius: parent.radius
                        color: bar.battery ? root.levelColor(bar.battery) : "transparent"
                    }
                }
            }
        }
    }

    fullRepresentation: Extras.Representation {
        Layout.minimumWidth: Kirigami.Units.gridUnit * 18
        Layout.preferredWidth: Kirigami.Units.gridUnit * 21
        Layout.minimumHeight: Kirigami.Units.gridUnit * 14
        Layout.preferredHeight: Kirigami.Units.gridUnit * 25
        collapseMarginsHint: true

        header: Extras.PlasmoidHeading {
            // The system tray draws its own heading
            visible: !(Plasmoid.containmentDisplayHints & PlasmaCore.Types.ContainmentDrawsPlasmoidHeading)
            height: visible ? implicitHeight : 0
            RowLayout {
                anchors.fill: parent
                Kirigami.Heading {
                    Layout.fillWidth: true
                    Layout.leftMargin: Kirigami.Units.smallSpacing
                    level: 1
                    text: "DesktopManager"
                }
                Components.ToolButton {
                    visible: root.running
                    icon.name: "configure"
                    text: root.say("Open app", "App öffnen")
                    onClicked: root.call("Open", [""])
                }
            }
        }

        Components.ScrollView {
            anchors.fill: parent
            Components.ScrollBar.horizontal.policy: Components.ScrollBar.AlwaysOff
            contentWidth: availableWidth
            ListView {
                id: list
                // Only the number of rows, so that a new value doesn't rebuild the row under the pointer
                model: root.devices.length
                clip: true
                delegate: DeviceRow { device: root.devices[index] || null; board: root; width: ListView.view.width }
                Extras.PlaceholderMessage {
                    anchors.centerIn: parent
                    width: parent.width - Kirigami.Units.gridUnit * 4
                    visible: list.count === 0
                    iconName: "input-mouse"
                    text: root.running ? root.say("No device found", "Kein Gerät gefunden") : root.say("DesktopManager is not running", "DesktopManager läuft nicht")
                }
            }
        }
    }
}
