import QtQuick
import QtQuick.Layouts
import "../components"

PageArea {
    id: page
    title: "Verbindung"
    readonly property var set: page.dev.settings
    readonly property var caps: page.dev.caps
    readonly property bool hosted: !!set.direct
    readonly property bool many: (caps.onboard || []).length > 1

    Glass {
        Layout.fillWidth: true
        implicitHeight: 190
        LightStage { anchors.fill: parent; lit: page.dev.online; tone: Theme.accent; focusX: way.x + way.width / 2; reach: 230; beamed: false; based: false }
        RowLayout {
            anchors { fill: parent; leftMargin: 28; rightMargin: 28 }
            spacing: 32
            LinkArt {
                id: way
                Layout.preferredWidth: page.width > 760 ? 360 : 290
                kind: page.dev.kind
                link: page.dev.link
                online: page.dev.online
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 12
                Txt { Layout.fillWidth: true; text: app.links[page.dev.link].label; font.pixelSize: 24; font.family: Theme.display; font.italic: Theme.edgy; font.weight: Theme.bold; elide: Text.ElideRight }
                Flow {
                    Layout.fillWidth: true
                    spacing: 8
                    Fact { dot: page.dev.online ? Theme.green : Theme.faint; text: app.status(page.dev) }
                    Fact { label: "Firmware"; text: page.dev.firmware || "unbekannt"; mono: !!page.dev.firmware }
                    Fact { visible: !!page.dev.receiver_firmware; label: "Empfänger-Firmware"; text: page.dev.receiver_firmware || ""; mono: true }
                    Fact { label: "Kennung"; text: page.dev.usb; mono: true }
                }
            }
        }
    }
    GridLayout {
        Layout.fillWidth: true
        columns: page.width > 860 && rates.visible && side.visible ? 2 : 1
        columnSpacing: 16
        rowSpacing: 16
        Card {
            id: rates
            visible: !!page.caps.rates
            Layout.fillHeight: true
            Layout.preferredWidth: 1
            icon: "bolt"
            title: "Abtastrate"
            hint: page.hosted ? "So oft meldet sich das Gerät pro Sekunde." : "Einstellbar, sobald DesktopManager das Licht oder die G-Tasten steuert. Sonst gilt das Profil des Geräts."
            Segments {
                enabled: page.hosted
                mono: true
                options: (page.caps.rates || []).map(hz => ({ label: hz + " Hz", value: hz }))
                value: page.set.rate
                onPicked: value => app.send("rate", value)
            }
            RateArt { visible: !!page.set.rate; Layout.fillWidth: true; hz: page.set.rate || 1000 }
        }
        ColumnLayout {
            id: side
            visible: page.many || (page.caps.hosts || 0) > 1
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.preferredWidth: 1
            spacing: 16
            Card {
                visible: page.many
                icon: "bookmark"
                title: "Profil im Gerät"
                hint: page.hosted ? "Gilt wieder, sobald DesktopManager nicht mehr steuert." : "Im Speicher des Geräts abgelegte Profile."
                extra: Pill { visible: !!page.caps.profiles; text: "Verwalten"; onClicked: app.open("Profiles", page.dev.id) }
                Segments {
                    enabled: !page.hosted
                    options: (page.caps.onboard || []).map((sector, i) => ({ label: "Profil " + (i + 1), value: sector }))
                    value: page.set.onboard
                    onPicked: value => app.send("onboard", value)
                }
            }
            Card {
                Layout.fillHeight: true
                visible: (page.caps.hosts || 0) > 1
                icon: "refresh"
                title: "Zu anderem Gerät wechseln"
                hint: "Danach ist das Gerät mit dem anderen Rechner verbunden. Zurück geht es nur über die Tasten am Gerät."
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
    }
}
