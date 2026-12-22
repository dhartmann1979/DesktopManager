import QtQuick
import QtQuick.Layouts
import "../components"

PageArea {
    id: page
    title: "Leistung"
    hint: "DPI-Stufen und Abtastrate deiner " + page.dev.name + ". Alles wird in der Maus gespeichert."
    readonly property var set: page.dev.settings
    readonly property var caps: page.dev.caps
    readonly property var tones: ["#ff453a", "#0a84ff", "#30d158", "#ffd60a", "#bf5af2", "#5ac8fa", "#ff9f0a"]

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
            Pill { icon: "minus"; enabled: page.set.stage_count > 1; onClicked: page.sendDpi({ stage_count: page.set.stage_count - 1, stage: Math.min(page.set.stage, page.set.stage_count - 2) }) },
            Txt { height: 34; verticalAlignment: Text.AlignVCenter; text: page.set.stage_count + (page.set.stage_count === 1 ? " Stufe" : " Stufen"); font.weight: 600 },
            Pill { icon: "plus"; enabled: page.set.stage_count < 7; onClicked: page.sendDpi({ stage_count: page.set.stage_count + 1 }) }
        ]
        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            Repeater {
                model: 7
                Glass {
                    id: tile
                    required property int index
                    readonly property bool used: index < page.set.stage_count
                    readonly property bool on: index === page.set.stage
                    readonly property color tone: page.tones[index]
                    readonly property real share: Math.log(page.set.stages[index] / page.caps.dpi[0]) / Math.log(page.caps.dpi[1] / page.caps.dpi[0])
                    Layout.fillWidth: true
                    Layout.preferredWidth: 60
                    implicitHeight: 150
                    radius: 14
                    opacity: used ? 1 : 0.32
                    active: on
                    border.color: activeFocus ? Theme.accent2 : on ? Theme.tint(Theme.accent, 0.6) : Theme.line
                    activeFocusOnTab: used
                    Accessible.role: Accessible.RadioButton
                    Accessible.name: "Stufe " + (index + 1)
                    Accessible.checked: on
                    Keys.onSpacePressed: app.send("stage", index)
                    Rectangle {
                        anchors { bottom: parent.bottom; left: parent.left; right: parent.right; margins: 1 }
                        height: Math.max(14, (parent.height - 50) * tile.share)
                        radius: 13
                        gradient: Gradient {
                            GradientStop { position: 0; color: Theme.tint(tile.tone, tile.on ? 0.75 : 0.35) }
                            GradientStop { position: 1; color: Theme.tint(tile.tone, 0.04) }
                        }
                        Behavior on height { NumberAnimation { duration: 250; easing.type: Easing.OutCubic } }
                    }
                    Txt { x: 12; y: 10; text: tile.index + 1; font.pixelSize: 12; font.weight: 600; color: tile.on ? Theme.text : Theme.dim }
                    Rectangle { visible: tile.on; anchors { right: parent.right; top: parent.top; margins: 12 } width: 9; height: 9; radius: 5; color: tile.tone }
                    Txt { anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 14 } text: page.set.stages[tile.index]; font.family: Theme.mono; font.pixelSize: 17; font.weight: 600 }
                    MouseArea {
                        anchors.fill: parent
                        enabled: tile.used
                        cursorShape: Qt.PointingHandCursor
                        onClicked: app.send("stage", tile.index)
                    }
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: 18
            Slide {
                id: dpiSlide
                label: "Stufe " + (page.set.stage + 1)
                logarithmic: true
                from: page.caps.dpi[0]
                to: page.caps.dpi[1]
                step: page.caps.dpi[2]
                value: page.set.stages[page.set.stage]
                format: v => v + " DPI"
                onCommit: value => page.setStage(page.set.stage, value)
            }
            Field {
                Layout.fillWidth: false
                Layout.preferredWidth: 96
                horizontalAlignment: Text.AlignRight
                font.family: Theme.mono
                text: dpiSlide.live
                validator: IntValidator { bottom: 1; top: 99999 }
                function finish() {
                    const dpi = acceptableInput ? dpiSlide.snap(Number(text)) : dpiSlide.live
                    if (dpi !== page.set.stages[page.set.stage]) page.setStage(page.set.stage, dpi)
                    text = Qt.binding(() => dpiSlide.live)
                }
                onEditingFinished: finish()
                onActiveFocusChanged: if (!activeFocus) finish()
            }
        }
    }

    Card {
        icon: "bolt"
        title: "Abtastrate"
        hint: page.dev.link === "cable" ? "Gilt für den Betrieb am Kabel. Für Funk gibt es bei der 4K-Serie einen eigenen Wert."
                                           : "So oft meldet die Maus ihre Position pro Sekunde. Hohe Werte kosten Akku."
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
