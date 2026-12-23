import QtQuick
import QtQuick.Layouts
import "../components"

// Regler, die das Gerät selbst nennt. Die Seite kennt keine Modelle.
PageArea {
    id: page
    title: "Funktionen"
    hint: page.dev.caps.note || "Alles, was dieses Gerät an Einstellungen anbietet."
    readonly property var set: page.dev.settings
    readonly property var controls: (page.dev.caps.controls || []).filter(c => c.group !== "Equalizer")   // steht auf einer eigenen Seite
    readonly property bool locked: !!page.dev.caps.direct && !page.set.direct
    readonly property var stages: page.set.stages || []
    readonly property var icons: ({
        "Zeiger": "target", "Mausrad": "mouse", "Tasten": "grid", "Tastatur": "keyboard", "Beleuchtung": "light",
        "Display": "display", "Ton": "sound", "Mikrofon": "mic", "Energie": "moon"
    })

    // Die Gruppen ändern sich nur, wenn sich die Regler ändern. Sonst würde jeder Klick alles neu aufbauen.
    property string groupsKey: Array.from(new Set(controls.map(c => c.group))).join("|")
    readonly property bool wide: width > 760
    readonly property var columns: {
        const groups = groupsKey ? groupsKey.split("|") : []
        if (!wide || groups.length < 2) return [groups]
        const result = [[], []], heights = [0, 0]
        groups.forEach(group => {
            const side = heights[0] <= heights[1] ? 0 : 1
            result[side].push(group)
            const own = controls.filter(c => c.group === group)
            heights[side] += 2 + own.length
        })
        return result
    }

    Card {
        visible: !!page.dev.caps.direct
        icon: "sliders"
        title: "Wer steuert?"
        hint: page.set.direct ? "DesktopManager steuert. DPI und Abtastrate gelten sofort. Belegungen aus dem Gerätespeicher, etwa DPI-Tasten, ruhen so lange."
                              : "Zurzeit gilt das Profil aus dem Speicher des Geräts. DPI und Abtastrate kannst du ändern, sobald DesktopManager steuert."
        extra: Segments {
            options: [{ label: "Gerät", value: false }, { label: "DesktopManager", value: true }]
            value: !!page.set.direct
            onPicked: value => app.send("direct", value)
        }
    }

    Card {
        visible: page.stages.length > 0 && !!page.dev.caps.stages && page.dev.vendor !== "logitech"
        icon: "gauge"
        title: "DPI-Stufen"
        hint: "Tippe auf eine Stufe, um sie zu benutzen und einzustellen. Die DPI-Taste schaltet zwischen ihnen um."
        extra: Row {
            spacing: 8
            visible: !page.dev.caps.fixed_stages
            Pill { icon: "minus"; Accessible.name: "Stufe weniger"; enabled: page.stages.length > 1; onClicked: app.send("stages", page.stages.slice(0, -1)) }
            Txt { height: 34; verticalAlignment: Text.AlignVCenter; text: page.stages.length + (page.stages.length === 1 ? " Stufe" : " Stufen"); font.weight: 600 }
            Pill { icon: "plus"; Accessible.name: "Stufe mehr"; enabled: page.stages.length < page.dev.caps.stages; onClicked: app.send("stages", page.stages.concat([Math.min(page.dev.caps.dpi[1], page.stages[page.stages.length - 1] * 2)])) }
        }
        DpiLadder {
            Layout.fillWidth: true
            stages: page.stages
            stage: Math.max(0, Math.min(page.set.stage || 0, page.stages.length - 1))
            range: page.dev.caps.dpi || [100, 1000, 50]
            onPicked: index => app.send("stage", index)
            onCommit: dpi => app.send("stages", page.stages.map((v, i) => i === stage ? dpi : v))
        }
    }

    // Zwei Spalten, damit unter kurzen Karten keine Lücken bleiben
    RowLayout {
        Layout.fillWidth: true
        spacing: 16
        Repeater {
            model: page.columns.length
            ColumnLayout {
                id: side
                required property int index
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                Layout.alignment: Qt.AlignTop
                spacing: 16
                Repeater {
                    model: page.columns[side.index] || []
                    Card {
                        id: group
                        required property string modelData
                        readonly property var entries: page.controls.filter(c => c.group === modelData)
                        readonly property int picks: entries.filter(c => c.type === "choice").length
                        icon: page.icons[modelData] || "sliders"
                        title: modelData
                        Repeater {
                            model: group.entries.length
                            ColumnLayout {
                                id: entry
                                required property int index
                                readonly property var control: group.entries[index] || ({ type: "" })
                                // Lange Auswahllisten stehen neben ihrem Namen, sonst wird die Seite endlos
                                readonly property bool list: control.type === "choice" && !control.hint && (!row.few || group.picks > 2)
                                Layout.fillWidth: true
                                enabled: !control.direct || !page.locked
                                RowLayout {
                                    visible: entry.list
                                    Layout.fillWidth: true
                                    spacing: 12
                                    Txt { Layout.preferredWidth: 130; Layout.fillWidth: true; text: entry.control.label || ""; font.weight: 600; elide: Text.ElideRight }
                                    Pick {
                                        Layout.preferredWidth: 190
                                        Layout.fillWidth: true
                                        options: entry.list ? row.options : []
                                        value: page.set[entry.control.key]
                                        onPicked: value => app.send(entry.control.key, value)
                                    }
                                }
                                ControlRow {
                                    id: row
                                    visible: !entry.list
                                    control: entry.control
                                    value: page.set[control.key]
                                    onPicked: value => app.send(control.key, value)
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    Card {
        visible: page.controls.length === 0
        icon: "info"
        title: "Keine weiteren Einstellungen"
        hint: "Dieses Gerät bietet nach eigener Auskunft nichts an, was sich hier ändern ließe."
    }
}
