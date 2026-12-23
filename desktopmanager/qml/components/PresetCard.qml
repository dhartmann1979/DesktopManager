import QtQuick
import QtQuick.Layouts
import "facts.js" as Facts

// Vorlage als Karte: DPI-Treppe und die wichtigsten Werte auf einen Blick
Glass {
    id: root
    property string name
    property var preset: ({ dpi: { stages: [], stage_count: 0, stage: 0 } })
    property real liftBase: 1
    property bool current: false
    property bool original: false
    signal apply
    signal remove
    active: current
    Layout.fillWidth: true
    implicitHeight: column.implicitHeight + 36

    function comma(value) { return String(value).replace(".", ",") }

    ColumnLayout {
        id: column
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 18 }
        spacing: 14
        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            Icon { name: root.original ? "home" : "bookmark"; color: Theme.accent }
            Txt { Layout.fillWidth: true; text: root.name; font.pixelSize: 16; font.weight: 600; elide: Text.ElideRight }
            Fact { visible: root.current; dot: Theme.green; text: "Aktiv" }
        }
        DpiSteps {
            Layout.fillWidth: true
            interactive: false
            toned: true
            stages: root.preset.dpi.stages.slice(0, root.preset.dpi.stage_count)
            stage: root.preset.dpi.stage
        }
        Flow {
            Layout.fillWidth: true
            spacing: 6
            Fact { visible: !!root.preset.rate; icon: "bolt"; mono: true; text: root.preset.rate + " Hz" }
            Fact { visible: root.preset.lift !== undefined; label: "Abheben"; mono: true; text: root.comma((root.liftBase + (root.preset.lift - 1) * 0.1).toFixed(1)) + " mm" }
            Fact { visible: root.preset.debounce_down !== undefined; label: "Entprellen"; mono: true; text: root.comma(root.preset.debounce_down) + "/" + root.comma(root.preset.debounce_up) + " ms" }
            Fact { visible: root.preset.sleep !== undefined; icon: "moon"; mono: true; text: root.preset.sleep + " Min." }
        }
        RowLayout {
            Layout.fillWidth: true
            Pill { text: "Übernehmen"; icon: "check"; enabled: !root.current; onClicked: root.apply() }
            Item { Layout.fillWidth: true }
            Pill {
                id: trash
                property bool armed: false
                icon: "trash"
                text: armed ? "Wirklich löschen?" : ""
                danger: true
                Accessible.name: "Vorlage " + root.name + " löschen"
                onClicked: armed ? root.remove() : armed = true
                Timer { running: trash.armed; interval: 4000; onTriggered: trash.armed = false }
            }
        }
    }
}
