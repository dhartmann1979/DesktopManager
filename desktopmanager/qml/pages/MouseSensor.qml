import QtQuick
import QtQuick.Layouts
import "../components"

PageArea {
    id: page
    title: "Sensor & Energie"
    hint: "Feinheiten für Bewegung, Klicks und Akkulaufzeit."
    readonly property var set: page.dev.settings
    readonly property var caps: page.dev.caps

    // Bild links, Regler rechts
    component Shown: Glass {
        property alias art: picture
        default property alias content: controls.data
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.preferredWidth: 1
        implicitHeight: Math.max(136, controls.implicitHeight + 36)
        Rectangle {
            id: frame
            anchors { left: parent.left; top: parent.top; bottom: parent.bottom; margins: 14 }
            width: Math.min(176, parent.width * 0.36)
            radius: Theme.round(12)
            color: Theme.field
            SensorArt { id: picture; anchors { left: parent.left; right: parent.right; margins: 6; verticalCenter: parent.verticalCenter } }
        }
        ColumnLayout {
            id: controls
            anchors { left: frame.right; right: parent.right; leftMargin: 18; rightMargin: 20; verticalCenter: parent.verticalCenter }
            spacing: 12
        }
    }

    GridLayout {
        Layout.fillWidth: true
        columns: page.width > 660 ? 2 : 1
        columnSpacing: 16
        rowSpacing: 16

        Shown {
            art.kind: "lift"
            art.value: page.caps.lift_base + (lift.live - 1) * 0.1
            Slide {
                id: lift
                label: "Abhebehöhe"
                hint: "Ab dieser Höhe reagiert die Maus beim Anheben nicht mehr."
                from: 1; to: 11
                value: page.set.lift
                format: v => (page.caps.lift_base + (v - 1) * 0.1).toFixed(1).replace(".", ",") + " mm"
                onCommit: value => app.send("lift", value)
            }
        }
        Shown {
            art.kind: "angle"
            art.value: angle.live
            Slide {
                id: angle
                label: "Sensorwinkel"
                hint: "Gleicht aus, wenn du die Maus schräg hältst."
                from: -30; to: 30
                bar: false
                value: page.set.angle
                format: v => (v > 0 ? "+" : "") + v + "°"
                onCommit: value => app.send("angle", value)
            }
        }
    }

    Card {
        icon: "target"
        title: "Bewegung"
        hint: "Das Bild zeigt, was gerade gilt."
        GridLayout {
            Layout.fillWidth: true
            columns: page.width > 1000 ? 4 : 2
            columnSpacing: 12
            rowSpacing: 12
            Repeater {
                model: [
                    ["motion_sync", "sync", "Motion Sync", "Gleichmäßigere Bewegung, minimal mehr Verzögerung."],
                    ["angle_snap", "snap", "Linien begradigen", "Hilft beim Zeichnen gerader Linien, beim Spielen besser aus."],
                    ["ripple", "ripple", "Zittern glätten", "Beruhigt den Zeiger bei sehr hoher DPI."],
                    ["glass", "glass", "Glasmodus", "Für Glas und spiegelnde Flächen."]
                ]
                Rectangle {
                    id: tile
                    required property var modelData
                    readonly property bool on: !!page.set[modelData[0]]
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.preferredWidth: 1
                    implicitHeight: toggle.implicitHeight + 118
                    radius: Theme.round(14)
                    color: on ? Theme.tint(Theme.accent, 0.1) : Theme.field
                    border.color: on ? Theme.tint(Theme.accent, 0.5) : Theme.line
                    SensorArt {
                        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 10 }
                        height: 82
                        kind: tile.modelData[1]
                        on: tile.on
                    }
                    Switch8 {
                        id: toggle
                        anchors { left: parent.left; right: parent.right; top: parent.top; topMargin: 104; leftMargin: 14; rightMargin: 14 }
                        label: tile.modelData[2]
                        hint: tile.modelData[3]
                        on: tile.on
                        onToggled: value => app.send(tile.modelData[0], value)
                    }
                }
            }
        }
    }

    GridLayout {
        Layout.fillWidth: true
        columns: page.width > 660 ? 2 : 1
        columnSpacing: 16
        rowSpacing: 16

        Card {
            Layout.fillHeight: true
            Layout.preferredWidth: 1
            icon: "mouse"
            title: "Entprellen"
            hint: "Kleine Werte reagieren schneller. Höhere verhindern ungewollte Doppelklicks."
            SensorArt {
                Layout.fillWidth: true
                kind: "debounce"
                value: page.set.debounce_down
                second: page.set.debounce_up
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 24
                Repeater {
                    model: [["debounce_down", "Beim Drücken"], ["debounce_up", "Beim Loslassen"]]
                    Slide {
                        required property var modelData
                        readonly property var steps: page.caps.debounce
                        Layout.preferredWidth: 1
                        implicitWidth: 100
                        label: modelData[1]
                        from: 0
                        to: steps.length - 1
                        value: {
                            const now = page.set[modelData[0]]
                            return steps.reduce((best, s, i) => Math.abs(s - now) < Math.abs(steps[best] - now) ? i : best, 0)
                        }
                        format: v => (dragging ? steps[v] : page.set[modelData[0]]).toString().replace(".", ",") + " ms"
                        onCommit: value => app.send(modelData[0], steps[value])
                    }
                }
            }
        }
        Card {
            Layout.fillHeight: true
            Layout.preferredWidth: 1
            icon: "moon"
            title: "Energie"
            Slide {
                label: "Schlafen nach"
                hint: "So lange wartet die Maus ohne Bewegung."
                from: 2; to: 120
                value: page.set.sleep
                format: v => v + " Min."
                onCommit: value => app.send("sleep", value)
            }
            Switch8 { label: "Licht bei schwachem Akku"; hint: "Die Maus oder der Empfänger zeigt an, wenn der Akku leer wird."; on: page.set.battery_light; onToggled: value => app.send("battery_light", value) }
            Switch8 { visible: page.set.radio_boost !== undefined; label: "Volle Sendeleistung"; hint: "Stabilere Funkverbindung, kostet Akku."; on: !!page.set.radio_boost; onToggled: value => app.send("radio_boost", value) }
            Item { Layout.fillHeight: true }
        }
    }
}
