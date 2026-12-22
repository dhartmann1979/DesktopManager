import QtQuick
import QtQuick.Layouts
import "../components"

PageArea {
    id: page
    title: "Verbindung"
    readonly property var set: page.dev.settings
    readonly property var caps: page.dev.caps
    readonly property bool hosted: (set.lighting && set.lighting.source === "app") || (set.g_keys && set.g_keys.enabled)

    Card {
        icon: app.links[page.dev.link].icon
        title: app.links[page.dev.link].label
        GridLayout {
            columns: 2
            columnSpacing: 28
            rowSpacing: 8
            Txt { text: "Status"; color: Theme.dim }
            Txt { text: app.status(page.dev) }
            Txt { text: "Firmware"; color: Theme.dim }
            Txt { text: page.dev.firmware || "unbekannt"; font.family: Theme.mono }
            Txt { text: "Kennung"; color: Theme.dim }
            Txt { text: page.dev.usb; font.family: Theme.mono }
        }
    }
    Card {
        visible: !!page.caps.rates
        icon: "bolt"
        title: "Abtastrate"
        hint: page.hosted ? "" : "Einstellbar, sobald RapooDesktop das Licht oder die G-Tasten steuert. Sonst gilt das Profil der Tastatur."
        Segments {
            enabled: page.hosted
            mono: true
            options: (page.caps.rates || []).map(hz => ({ label: hz + " Hz", value: hz }))
            value: page.set.rate
            onPicked: value => app.send("rate", value)
        }
    }
    Card {
        visible: (page.caps.onboard || []).length > 1
        icon: "bookmark"
        title: "Profil in der Tastatur"
        hint: page.hosted ? "Gilt wieder, wenn RapooDesktop weder Licht noch G-Tasten steuert." : "Im Speicher der Tastatur abgelegte Profile."
        Segments {
            enabled: !page.hosted
            options: (page.caps.onboard || []).map((sector, i) => ({ label: "Profil " + (i + 1), value: sector }))
            value: page.set.onboard
            onPicked: value => app.send("onboard", value)
        }
    }
    Card {
        visible: (page.caps.hosts || 0) > 1
        icon: "radio"
        title: "Zu anderem Gerät wechseln"
        hint: "Danach ist die Tastatur mit dem anderen Rechner verbunden. Zurück geht es nur über die Tasten an der Tastatur."
        Flow {
            Layout.fillWidth: true
            spacing: 8
            Repeater {
                model: page.caps.hosts || 0
                Pill {
                    id: host
                    required property int index
                    property bool armed: false
                    enabled: index !== page.set.host
                    selected: index === page.set.host
                    danger: armed
                    text: index === page.set.host ? "Verbindung " + (index + 1) + " (aktiv)" : armed ? "Wirklich wechseln?" : "Verbindung " + (index + 1)
                    onClicked: {
                        if (armed) app.send("host", index)
                        armed = !armed
                    }
                    Timer { running: host.armed; interval: 4000; onTriggered: host.armed = false }
                }
            }
        }
    }
}
