import QtQuick
import QtQuick.Layouts
import "../components"

PageArea {
    id: page
    title: "Vorlagen"
    hint: "Speichere die komplette Einstellung deiner Maus und hole sie mit einem Klick zurück."
    readonly property var presets: JSON.parse(backend.presetsJson)[app.deviceId] || ({})
    readonly property var names: Object.keys(presets)

    function store() {
        if (!name.text.trim()) return
        backend.savePreset(app.deviceId, name.text)
        name.clear()
    }

    Card {
        icon: "plus"
        title: "Aktuellen Stand speichern"
        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            Field { id: name; placeholderText: "Name, zum Beispiel Shooter oder Büro"; maximumLength: 40; onAccepted: page.store() }
            Pill { text: "Speichern"; primary: true; enabled: name.text.trim() !== ""; onClicked: page.store() }
        }
    }
    Card {
        icon: "bookmark"
        title: "Deine Vorlagen"
        hint: page.names.length ? "„Vor DesktopManager“ ist der Zustand vor deiner ersten Änderung." : "Noch keine Vorlage. Vor deiner ersten Änderung wird der Ausgangszustand automatisch gesichert."
        Repeater {
            model: page.names
            Glass {
                id: entry
                required property string modelData
                readonly property var preset: page.presets[modelData]
                Layout.fillWidth: true
                implicitHeight: 62
                radius: 14
                RowLayout {
                    anchors { fill: parent; leftMargin: 16; rightMargin: 12 }
                    spacing: 10
                    Column {
                        Layout.fillWidth: true
                        Txt { text: entry.modelData; font.weight: 600 }
                        Txt {
                            text: entry.preset ? entry.preset.dpi.stages.slice(0, entry.preset.dpi.stage_count).join(" / ") + " DPI · " + entry.preset.rate + " Hz" : ""
                            color: Theme.dim
                            font.family: Theme.mono
                            font.pixelSize: 12
                        }
                    }
                    Pill { text: "Übernehmen"; onClicked: backend.applyPreset(app.deviceId, entry.modelData) }
                    Pill { icon: "trash"; danger: true; onClicked: backend.deletePreset(app.deviceId, entry.modelData) }
                }
            }
        }
    }
}
