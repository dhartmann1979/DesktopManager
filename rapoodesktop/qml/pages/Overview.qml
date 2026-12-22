import QtQuick
import QtQuick.Layouts
import "../components"

PageArea {
    id: page
    title: "Übersicht"
    hint: app.devices.length ? "" : "Noch kein Gerät gefunden. Schalte Maus oder Tastatur ein oder stecke den Empfänger an."

    readonly property bool locked: app.devices.some(d => !d.access)

    Glass {
        visible: page.locked
        Layout.fillWidth: true
        implicitHeight: lockedRow.implicitHeight + 36
        border.color: Theme.tint(Theme.orange, 0.7)
        RowLayout {
            id: lockedRow
            anchors { fill: parent; margins: 18 }
            spacing: 16
            Icon { name: "lock"; size: 28; color: Theme.orange }
            Column {
                Layout.fillWidth: true
                spacing: 3
                Txt { text: "Linux erlaubt den Zugriff noch nicht"; font.weight: 600; font.pixelSize: 16 }
                Txt { width: parent.width; wrapMode: Text.Wrap; color: Theme.dim; text: "Einmalig wird eine udev-Regel eingerichtet, damit du deine Geräte ohne Administratorrechte einstellen kannst. Das System fragt dabei nach deinem Kennwort." }
            }
            Pill { text: "Zugriff einrichten"; primary: true; onClicked: backend.installRule(false) }
        }
    }

    Repeater {
        model: app.devices.length
        Glass {
            id: hero
            required property int index
            readonly property var dev: app.devices[index]
            readonly property bool isMouse: dev.kind === "mouse"
            readonly property var set: dev.settings
            readonly property bool full: dev.configurable
            Layout.fillWidth: true
            implicitHeight: 316
            clip: true

            RowLayout {
                anchors { fill: parent; margins: 24 }
                spacing: 26

                // Bild des Geräts
                Item {
                    Layout.preferredWidth: hero.isMouse ? 190 : 330
                    Layout.fillHeight: true
                    MouseArt {
                        visible: hero.isMouse
                        anchors.centerIn: parent
                        width: 158
                        height: 264
                        buttons: hero.isMouse && hero.full ? hero.dev.caps.buttons.map(b => b[0]) : [0, 1, 2]
                        glow: hero.dev.battery ? Theme.battery(hero.dev.battery.percent, hero.dev.battery.charging) : Theme.accent
                    }
                    KeyboardArt {
                        visible: !hero.isMouse
                        anchors.centerIn: parent
                        width: parent.width
                        height: implicitHeight
                        tkl: !!hero.dev.caps.tkl
                        light: hero.set.lighting || ({ source: "keyboard" })
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    spacing: 10
                    Txt { Layout.fillWidth: true; text: hero.dev.name; font.pixelSize: 24; font.weight: 700; elide: Text.ElideRight }
                    Flow {
                        Layout.fillWidth: true
                        spacing: 14
                        Row {
                            spacing: 6
                            Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 9; height: 9; radius: 5; color: !hero.dev.access ? Theme.red : hero.dev.online ? Theme.green : Theme.faint }
                            Txt { text: app.status(hero.dev); font.pixelSize: 13; color: Theme.dim }
                        }
                        Row {
                            spacing: 6
                            Icon { name: app.links[hero.dev.link].icon; size: 16; color: Theme.accent }
                            Txt { text: app.links[hero.dev.link].label; font.pixelSize: 13; color: Theme.dim }
                        }
                    }
                    Txt { Layout.fillWidth: true; visible: hero.dev.error !== ""; text: hero.dev.error; color: Theme.orange; font.pixelSize: 13; wrapMode: Text.Wrap }
                    History {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.maximumHeight: 110
                        visible: !!hero.dev.battery
                        deviceId: hero.dev.id
                        percent: hero.dev.battery ? hero.dev.battery.percent : -1
                    }
                    Item { Layout.fillHeight: true }
                    Flow {
                        Layout.fillWidth: true
                        spacing: 8
                        visible: hero.full
                        Segments {
                            visible: hero.isMouse
                            mono: true
                            options: hero.isMouse && hero.full ? hero.set.stages.slice(0, hero.set.stage_count).map((dpi, i) => ({ label: String(dpi), value: i })) : []
                            value: hero.isMouse && hero.full ? hero.set.stage : -1
                            onPicked: value => backend.set(hero.dev.id, "stage", JSON.stringify(value))
                        }
                        Pill {
                            visible: !hero.isMouse && (hero.dev.caps.effects || []).length > 0
                            readonly property bool off: !!hero.set.lighting && hero.set.lighting.source === "app" && hero.set.lighting.effect === "off"
                            icon: "light"
                            text: off ? "Licht einschalten" : "Licht ausschalten"
                            onClicked: backend.toggleLight(hero.dev.id)
                        }
                        Pill {
                            text: "Einstellen"
                            icon: "sliders"
                            primary: true
                            onClicked: app.open(app.pagesOf(hero.dev)[0].page, hero.dev.id)
                        }
                    }
                }

                ColumnLayout {
                    Layout.alignment: Qt.AlignVCenter
                    spacing: 8
                    BatteryRing {
                        Layout.preferredWidth: 156
                        Layout.preferredHeight: 156
                        percent: hero.dev.battery ? hero.dev.battery.percent : -1
                        charging: !!hero.dev.battery && hero.dev.battery.charging
                        online: hero.dev.online
                    }
                    Txt {
                        Layout.alignment: Qt.AlignHCenter
                        text: !hero.dev.battery ? "Akkustand unbekannt"
                            : hero.dev.battery.charging ? "Akku lädt"
                            : hero.dev.battery.full ? "Akku voll"
                            : app.remaining(hero.dev) || "Akku"
                        color: Theme.dim
                        font.pixelSize: 13
                    }
                    Txt {
                        Layout.alignment: Qt.AlignHCenter
                        visible: !!hero.dev.battery && !!hero.dev.battery.millivolt
                        text: hero.dev.battery ? hero.dev.battery.millivolt + " mV" : ""
                        color: Theme.faint
                        font.family: Theme.mono
                        font.pixelSize: 12
                    }
                }
            }
        }
    }
}
