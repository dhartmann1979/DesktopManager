import QtQuick
import QtQuick.Layouts
import "../components"

PageArea {
    id: page
    title: "Einstellungen"
    readonly property var conf: Theme.settings
    readonly property var icons: JSON.parse(backend.iconsJson)   // Geräte, die ein Symbol in der Leiste haben können
    readonly property var themes: Theme.statics.themes
    function store(key, value) { backend.setApp(key, JSON.stringify(value)) }

    Card {
        icon: "drop"
        title: "Design"
        hint: "Tafkardarso ist kantig und leuchtet in Neon. Das N8 Design ist rund und hat sieben Farbwelten."
        GridLayout {
            Layout.fillWidth: true
            columns: page.width > 900 ? 8 : 4
            columnSpacing: 12
            rowSpacing: 14
            Repeater {
                model: Object.keys(page.themes)
                ThemeTile {
                    required property string modelData
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    look: page.themes[modelData]
                    on: page.conf.theme === modelData
                    onClicked: page.store("theme", modelData)
                }
            }
        }
    }

    Card {
        icon: "levels"
        title: "Symbole in der Leiste"
        hint: "Ziehe die Geräte in die Reihenfolge, in der sie in der Leiste stehen sollen. Das gilt für den Tray und für den Einbau in GNOME und KDE Plasma."
        IconOrder { entries: page.icons }
        Txt { visible: page.icons.length === 0; text: "Noch kein Gerät mit Akku gefunden."; color: Theme.dim }
        Switch8 { label: "Ein Symbol je Gerät"; hint: "Ausgeschaltet steht dort nur das Gerät mit dem niedrigsten Akkustand."; on: page.conf.tray.per_device; onToggled: value => page.store("tray", { per_device: value }) }
        Slide {
            readonly property int all: page.icons.length
            visible: all > 1
            enabled: page.conf.tray.per_device
            label: "Höchstens anzeigen"
            from: 1; to: Math.max(2, all)
            value: page.conf.tray.limit > 0 ? Math.min(page.conf.tray.limit, all) : all
            format: v => v >= all ? "alle" : v
            onCommit: value => page.store("tray", { limit: value >= all ? 0 : value })
        }
    }
    GridLayout {
        Layout.fillWidth: true
        columns: page.width > 700 ? 2 : 1
        columnSpacing: 16
        rowSpacing: 16
        Card {
            Layout.fillHeight: true
            Layout.preferredWidth: 1
            icon: "display"
            title: "Akku im Tray"
            hint: page.conf.desk && page.conf.desk.live ? "Gerade ausgeblendet, denn " + page.conf.desk.name + " zeigt die Akkustände selbst." : ""
            RowLayout {
                Layout.fillWidth: true
                spacing: 10
                Repeater {
                    model: Object.keys(Theme.statics.tray_styles)
                    TrayStyle {
                        required property string modelData
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1
                        style: modelData
                        label: Theme.statics.tray_styles[modelData]
                        on: page.conf.tray.style === modelData
                        onClicked: page.store("tray", { style: modelData })
                    }
                }
            }
            Item { Layout.fillHeight: true }
        }
        Card {
            Layout.fillHeight: true
            Layout.preferredWidth: 1
            icon: "bell"
            title: "Warnung bei schwachem Akku"
            Switch8 { label: "Benachrichtigen"; on: page.conf.warn.enabled; onToggled: value => page.store("warn", { enabled: value }) }
            Slide {
                enabled: page.conf.warn.enabled
                label: "Warnen ab"
                from: 5; to: 50; step: 5
                value: page.conf.warn.percent
                format: v => v + " %"
                onCommit: value => page.store("warn", { percent: value })
            }
            Item { Layout.fillHeight: true }
        }
    }
    Card {
        visible: !!page.conf.desk
        icon: "grid"
        title: "Einbau in " + (page.conf.desk ? page.conf.desk.name : "")
        Switch8 {
            label: Theme.statics.windows ? "Design für Windows" : "Im Desktop einbauen"
            hint: page.conf.desk ? page.conf.desk.hint : ""
            on: !!page.conf.desk && page.conf.desk.on
            onToggled: value => page.store("desk", value)
        }
        Txt {
            Layout.fillWidth: true
            visible: !Theme.statics.windows && !!page.conf.desk && page.conf.desk.on && !page.conf.desk.live
            text: "Die Anzeige in der Leiste läuft noch nicht. Melde dich einmal ab und wieder an. So lange bleiben die Icons im Tray."
            color: Theme.orange
            wrapMode: Text.Wrap
        }
        Rectangle { visible: look.visible; Layout.fillWidth: true; implicitHeight: 1; color: Theme.line }
        RowLayout {
            id: look
            visible: !!page.conf.desk && page.conf.desk.on
            Layout.fillWidth: true
            spacing: 16
            Column {
                Layout.fillWidth: true
                Txt { text: "Tafkardarso für den ganzen Desktop"; font.weight: 600 }
                Txt { width: parent.width; text: page.conf.desk ? page.conf.desk.look : ""; color: Theme.dim; font.pixelSize: 12; wrapMode: Text.Wrap }
            }
            Pill { icon: "drop"; text: "Auswählen"; onClicked: backend.openLook() }
        }
    }
    Card {
        icon: "gear"
        title: "Start und Zugriff"
        Switch8 { label: "Beim Anmelden starten"; hint: "Startet still im Tray."; on: page.conf.autostart; onToggled: value => page.store("autostart", value) }
        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.line }
        Switch8 { label: "Runde Fenster"; hint: "DesktopManager zeichnet seinen Rahmen selbst, mit runden Ecken und weichem Schatten. Ausgeschaltet kommt der Rahmen vom System."; on: page.conf.own_frame; onToggled: value => page.store("frame", value ? "own" : "system") }
        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.line }
        Switch8 { label: "Tastatur beim Beenden freigeben"; hint: "Die Tastatur kehrt zu ihrem eigenen Profil zurück, wenn du DesktopManager beendest."; on: page.conf.release_on_quit; onToggled: value => page.store("release_on_quit", value) }
        Rectangle { visible: !Theme.statics.windows; Layout.fillWidth: true; implicitHeight: 1; color: Theme.line }
        RowLayout {
            visible: !Theme.statics.windows
            Layout.fillWidth: true
            spacing: 16
            Column {
                Layout.fillWidth: true
                Txt { text: "Gerätezugriff"; font.weight: 600 }
                Txt { width: parent.width; text: "Richtet die udev-Regel ein oder erneuert sie. Das System fragt nach deinem Kennwort."; color: Theme.dim; font.pixelSize: 12; wrapMode: Text.Wrap }
            }
            Pill { icon: "lock"; text: "Einrichten"; onClicked: backend.installRule(false) }
        }
    }
    Card {
        icon: "headset"
        title: "Headset mit Klinkenstecker"
        hint: "Ein Headset am Klinkenanschluss kann der Rechner nicht erkennen. Wähle es hier aus, dann erscheinen Lautstärke und Mikrofon in der App."
        Pick {
            options: [{ label: "Keines", value: "" }].concat(Theme.statics.analog_headsets.map(n => ({ label: n, value: n })))
            value: page.conf.analog_headset
            onPicked: value => page.store("analog_headset", value)
        }
    }
}
