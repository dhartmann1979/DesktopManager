import QtQuick
import QtQuick.Layouts

// Ein Regler aus der Beschreibung des Geräts: Schalter, Schieberegler oder Auswahl
ColumnLayout {
    id: root
    property var control: ({ type: "" })
    property var value
    signal picked(var value)
    readonly property var options: (control.options || []).map(o => ({ value: o[0], label: o[1] }))
    readonly property bool few: options.length <= 4 && options.reduce((sum, o) => sum + o.label.length, 0) <= 34
    Layout.fillWidth: true
    spacing: 6

    Switch8 {
        visible: root.control.type === "switch"
        label: root.control.label || ""
        hint: root.control.hint || ""
        on: !!root.value
        onToggled: value => root.picked(value)
    }
    Slide {
        visible: root.control.type === "range"
        label: root.control.label || ""
        hint: root.control.hint || ""
        from: root.control.type === "range" ? root.control.min : 0
        to: root.control.type === "range" ? root.control.max : 1
        step: root.control.step || 1
        logarithmic: !!root.control.log
        bar: from >= 0
        value: typeof root.value === "number" ? root.value : from
        format: v => (root.control.names || {})[String(v)] || v + (root.control.unit ? " " + root.control.unit : "")
        onCommit: value => root.picked(value)
    }
    Txt { visible: root.control.type === "choice"; text: root.control.label || ""; font.weight: 600 }
    Txt { visible: root.control.type === "choice" && !!root.control.hint; Layout.fillWidth: true; text: root.control.hint || ""; color: Theme.dim; font.pixelSize: 12; wrapMode: Text.Wrap }
    Segments {
        visible: root.control.type === "choice" && root.few
        options: visible ? root.options : []
        value: root.value
        onPicked: value => root.picked(value)
    }
    Pick {
        visible: root.control.type === "choice" && !root.few
        options: visible ? root.options : []
        value: root.value
        onPicked: value => root.picked(value)
    }
}
