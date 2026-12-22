import QtQuick
import QtQuick.Layouts
import "../components"

PageArea {
    id: page
    title: "Sensor & Energie"
    hint: "Feinheiten für Bewegung, Klicks und Akkulaufzeit."
    readonly property var set: page.dev.settings
    readonly property var caps: page.dev.caps

    GridLayout {
        Layout.fillWidth: true
        columns: page.width > 760 ? 2 : 1
        columnSpacing: 16
        rowSpacing: 16

        Card {
            Layout.fillHeight: true
            Layout.preferredWidth: 1
            icon: "target"
            title: "Sensor"
            Slide {
                label: "Abhebehöhe"
                hint: "Ab dieser Höhe reagiert die Maus beim Anheben nicht mehr."
                from: 1; to: 11
                value: page.set.lift
                format: v => (page.caps.lift_base + (v - 1) * 0.1).toFixed(1).replace(".", ",") + " mm"
                onCommit: value => app.send("lift", value)
            }
            Slide {
                label: "Sensorwinkel"
                hint: "Gleicht aus, wenn du die Maus schräg hältst."
                from: -30; to: 30
                bar: false
                value: page.set.angle
                format: v => (v > 0 ? "+" : "") + v + "°"
                onCommit: value => app.send("angle", value)
            }
            Switch8 { label: "Motion Sync"; hint: "Gleichmäßigere Bewegung, minimal mehr Verzögerung."; on: page.set.motion_sync; onToggled: value => app.send("motion_sync", value) }
            Switch8 { label: "Linien begradigen"; hint: "Hilft beim Zeichnen gerader Linien, beim Spielen besser aus."; on: page.set.angle_snap; onToggled: value => app.send("angle_snap", value) }
            Switch8 { label: "Zittern glätten"; hint: "Beruhigt den Zeiger bei sehr hoher DPI."; on: page.set.ripple; onToggled: value => app.send("ripple", value) }
            Switch8 { label: "Glasmodus"; hint: "Für Glas und spiegelnde Flächen."; on: page.set.glass; onToggled: value => app.send("glass", value) }
        }
        ColumnLayout {
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            Layout.alignment: Qt.AlignTop
            spacing: 16
            Card {
                icon: "mouse"
                title: "Entprellen"
                hint: "Kleine Werte reagieren schneller. Höhere verhindern ungewollte Doppelklicks."
                Repeater {
                    model: [["debounce_down", "Beim Drücken"], ["debounce_up", "Beim Loslassen"]]
                    Slide {
                        required property var modelData
                        readonly property var steps: page.caps.debounce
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
            Card {
                icon: "moon"
                title: "Energie"
                Slide {
                    label: "Schlafen nach"
                    from: 2; to: 120
                    value: page.set.sleep
                    format: v => v + " Min."
                    onCommit: value => app.send("sleep", value)
                }
                Switch8 { label: "Licht bei schwachem Akku"; hint: "Die Maus oder der Empfänger zeigt an, wenn der Akku leer wird."; on: page.set.battery_light; onToggled: value => app.send("battery_light", value) }
                Switch8 { visible: page.set.radio_boost !== undefined; label: "Volle Sendeleistung"; hint: "Stabilere Funkverbindung, kostet Akku."; on: !!page.set.radio_boost; onToggled: value => app.send("radio_boost", value) }
            }
        }
    }
}
