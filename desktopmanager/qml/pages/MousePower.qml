import QtQuick
import QtQuick.Layouts
import "../components"

PageArea {
    id: page
    title: "Leistung"
    hint: "DPI-Stufen und Abtastrate deiner " + page.dev.name + ". Alles wird in der Maus gespeichert."
    readonly property var set: page.dev.settings
    readonly property var caps: page.dev.caps

    function sendDpi(change) {
        app.send("dpi", Object.assign({ stages: set.stages, stage_count: set.stage_count, stage: set.stage }, change))
    }
    function setStage(index, dpi) {
        const stages = set.stages.slice()
        stages[index] = dpi
        sendDpi({ stages: stages })
    }

    Card {
        icon: "gauge"
        title: "DPI-Stufen"
        hint: "Tippe auf eine Stufe, um sie zu benutzen und einzustellen."
        extra: [
            Pill { icon: "minus"; Accessible.name: "Stufe weniger"; enabled: page.set.stage_count > 1; onClicked: page.sendDpi({ stage_count: page.set.stage_count - 1, stage: Math.min(page.set.stage, page.set.stage_count - 2) }) },
            Txt { height: 34; verticalAlignment: Text.AlignVCenter; text: page.set.stage_count + (page.set.stage_count === 1 ? " Stufe" : " Stufen"); font.weight: 600 },
            Pill { icon: "plus"; Accessible.name: "Stufe mehr"; enabled: page.set.stage_count < 7; onClicked: page.sendDpi({ stage_count: page.set.stage_count + 1 }) }
        ]
        DpiLadder {
            Layout.fillWidth: true
            stages: page.set.stages.slice(0, page.set.stage_count)
            stage: page.set.stage
            range: page.caps.dpi
            onPicked: index => app.send("stage", index)
            onCommit: dpi => page.setStage(page.set.stage, dpi)
        }
    }

    Card {
        icon: "bolt"
        title: "Abtastrate"
        hint: page.dev.link === "cable" ? "Gilt für den Betrieb am Kabel. Für Funk gibt es bei der 4K-Serie einen eigenen Wert."
                                           : "So oft meldet die Maus ihre Position pro Sekunde. Hohe Werte kosten Akku."
        GridLayout {
            Layout.fillWidth: true
            columns: page.width > 900 ? 2 : 1
            columnSpacing: 28
            rowSpacing: 16
            ColumnLayout {
                spacing: 12
                Segments {
                    mono: true
                    options: page.caps.rates.map(hz => ({ label: hz + " Hz", value: hz }))
                    value: page.set.rate
                    onPicked: value => app.send("rate", value)
                }
                Txt { visible: page.set.key_scan !== undefined; text: "Tastenabfrage"; font.weight: 600 }
                Segments {
                    visible: page.set.key_scan !== undefined
                    mono: true
                    options: [1000, 2000, 4000, 8000].map(hz => ({ label: hz + " Hz", value: hz }))
                    value: page.set.key_scan ?? 0
                    onPicked: value => app.send("key_scan", value)
                }
            }
            RateArt { Layout.fillWidth: true; hz: page.set.rate }
        }
    }

    Card {
        visible: page.caps.profiles > 0
        icon: "bookmark"
        title: "Profil in der Maus"
        hint: "Jedes Profil hat eigene DPI-Stufen, Tasten und Sensorwerte."
        Segments {
            options: Array.from({ length: page.caps.profiles }, (_, i) => ({ label: String(i + 1), value: i }))
            value: page.set.profile
            onPicked: value => app.send("profile", value)
        }
    }
}
