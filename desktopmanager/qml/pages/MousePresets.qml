import QtQuick
import QtQuick.Layouts
import "../components"

PageArea {
    id: page
    title: "Vorlagen"
    hint: "Speichere die komplette Einstellung deiner Maus und hole sie mit einem Klick zurück."
    readonly property var presets: JSON.parse(backend.presetsJson)[app.deviceId] || ({})
    readonly property var names: Object.keys(presets)
    readonly property string original: "Vor DesktopManager"
    readonly property var set: page.dev.settings

    property bool replacing: false
    Timer { running: page.replacing; interval: 4000; onTriggered: page.replacing = false }

    function store() {
        const wanted = name.text.trim()
        if (!wanted) return
        if (presets[wanted] && !replacing) {
            replacing = true
            return
        }
        backend.savePreset(app.deviceId, wanted)
        name.clear()
    }
    function equal(a, b) {
        if (a === null || b === null || typeof a !== "object" || typeof b !== "object") return a === b
        const keys = Object.keys(a)
        return keys.length === Object.keys(b).length && keys.every(k => equal(a[k], b[k]))
    }
    // Stimmt jeder Wert der Vorlage mit dem überein, was die Maus gerade meldet?
    function matches(preset) {
        // Funk und Kabel haben je eine eigene Abtastrate. Die der anderen Verbindung zählt hier nicht.
        const foreign = !!preset.rate_link && preset.rate_link !== set.rate_link
        return Object.keys(preset).every(k => k === "rate_link" || (k === "rate" && foreign) ? true : k === "dpi" ? Object.keys(preset.dpi).every(d => equal(preset.dpi[d], set[d]))
            // Ältere Vorlagen nennen Tasten, die es an dieser Maus nicht gibt, oder kennen das Seitenrad noch nicht
            : k === "buttons" ? Object.keys(preset.buttons).every(b => !set.buttons[b] || equal(preset.buttons[b], set.buttons[b]))
            : equal(preset[k], set[k]))
    }

    Glass {
        Layout.fillWidth: true
        implicitHeight: saving.implicitHeight + 36
        RowLayout {
            id: saving
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 20 }
            spacing: 24
            ColumnLayout {
                Layout.fillWidth: true
                Layout.preferredWidth: 3
                spacing: 12
                Txt { text: "Aktuellen Stand speichern"; font.pixelSize: 16; font.weight: 600 }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    Field { id: name; placeholderText: "Name, zum Beispiel Shooter oder Büro"; maximumLength: 40; onTextChanged: page.replacing = false; onAccepted: page.store() }
                    Pill { text: page.replacing ? "Wirklich ersetzen?" : "Speichern"; icon: "plus"; primary: true; enabled: name.text.trim() !== ""; onClicked: page.store() }
                }
            }
            DpiSteps {
                visible: page.width > 760
                Layout.fillWidth: true
                Layout.preferredWidth: 2
                interactive: false
                toned: true
                stages: page.set.stages.slice(0, page.set.stage_count)
                stage: page.set.stage
            }
        }
    }

    GridLayout {
        visible: page.names.length > 0
        Layout.fillWidth: true
        columns: page.width > 1150 ? 3 : 2
        columnSpacing: 16
        rowSpacing: 16
        Repeater {
            model: page.names
            PresetCard {
                required property string modelData
                Layout.preferredWidth: 1
                name: modelData
                preset: page.presets[modelData] || preset
                liftBase: page.dev.caps.lift_base
                original: modelData === page.original
                current: page.matches(preset)
                onApply: backend.applyPreset(app.deviceId, modelData)
                onRemove: backend.deletePreset(app.deviceId, modelData)
            }
        }
        Item { visible: page.names.length === 1; Layout.fillWidth: true; Layout.preferredWidth: 1 }
    }
    Txt {
        visible: page.names.indexOf(page.original) >= 0
        Layout.fillWidth: true
        Layout.leftMargin: 4
        text: "„" + page.original + "“ ist der Zustand vor deiner ersten Änderung."
        color: Theme.dim
        font.pixelSize: 13
        wrapMode: Text.Wrap
    }

    Glass {
        visible: page.names.length === 0
        Layout.fillWidth: true
        implicitHeight: 250
        LightStage { anchors.fill: parent; floor: 104; reach: 130 }
        Column {
            anchors.centerIn: parent
            width: Math.min(460, parent.width - 48)
            spacing: 8
            Icon { anchors.horizontalCenter: parent.horizontalCenter; name: "bookmark"; size: 60; stroke: 1.2; color: Theme.accent }
            Txt { anchors.horizontalCenter: parent.horizontalCenter; topPadding: 34; text: "Noch keine Vorlage"; font.pixelSize: 18; font.family: Theme.display; font.italic: Theme.edgy; font.weight: Theme.bold }
            Txt { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; color: Theme.dim; text: "Vor deiner ersten Änderung wird der Ausgangszustand automatisch gesichert." }
        }
    }
}
