import QtQuick
import QtQuick.Layouts
import "../components"

PageArea {
    id: page
    title: "Einstellungen"
    readonly property var conf: Theme.settings
    readonly property var themes: Theme.statics.themes
    function store(key, value) { backend.setApp(key, JSON.stringify(value)) }

    Card {
        icon: "drop"
        title: "Farbprofil"
        hint: "Die Farbwelten des N8 Designs."
        Flow {
            Layout.fillWidth: true
            spacing: 12
            Repeater {
                model: Object.keys(page.themes)
                Rectangle {
                    id: tile
                    required property string modelData
                    readonly property var look: page.themes[modelData]
                    readonly property bool on: page.conf.theme === modelData
                    width: 134
                    height: 92
                    radius: 16
                    color: look.bg
                    border.width: on ? 2 : 1
                    border.color: on ? look.accent : Theme.line
                    activeFocusOnTab: true
                    Accessible.role: Accessible.RadioButton
                    Accessible.name: look.name
                    Accessible.checked: on
                    Keys.onSpacePressed: page.store("theme", modelData)
                    Row {
                        anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 18 }
                        spacing: -8
                        Repeater {
                            model: [tile.look.accent, tile.look.glow1, tile.look.glow2, tile.look.glow3]
                            Rectangle { required property string modelData; width: 30; height: 30; radius: 15; color: modelData; border.width: 2; border.color: tile.look.bg }
                        }
                    }
                    Txt { anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 12 } text: tile.look.name; color: tile.look.text; font.pixelSize: 13; font.weight: 600 }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: page.store("theme", tile.modelData) }
                }
            }
        }
    }
    Card {
        icon: "bolt"
        title: "Tray"
        RowLayout {
            Layout.fillWidth: true
            Txt { Layout.fillWidth: true; text: "Akku im Tray zeigen als"; font.weight: 600 }
            Segments {
                options: Object.keys(Theme.statics.tray_styles).map(k => ({ label: Theme.statics.tray_styles[k], value: k }))
                value: page.conf.tray.style
                onPicked: value => page.store("tray", { style: value })
            }
        }
        Switch8 { label: "Ein Icon je Gerät"; hint: "Ausgeschaltet zeigt ein einzelnes Icon das Gerät mit dem niedrigsten Akkustand."; on: page.conf.tray.per_device; onToggled: value => page.store("tray", { per_device: value }) }
        Switch8 { label: "Beim Anmelden starten"; hint: "Startet still im Tray."; on: page.conf.autostart; onToggled: value => page.store("autostart", value) }
    }
    Card {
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
    }
    Card {
        icon: "keyboard"
        title: "Tastatur"
        Switch8 { label: "Beim Beenden freigeben"; hint: "Die Tastatur kehrt zu ihrem eigenen Profil zurück, wenn du DesktopManager beendest."; on: page.conf.release_on_quit; onToggled: value => page.store("release_on_quit", value) }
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
    Card {
        icon: "lock"
        title: "Gerätezugriff"
        hint: "Richtet die udev-Regel ein oder erneuert sie. Das System fragt nach deinem Kennwort."
        extra: Pill { text: "Einrichten"; onClicked: backend.installRule(false) }
    }
}
