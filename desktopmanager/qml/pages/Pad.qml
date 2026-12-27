import QtQuick
import QtQuick.Layouts
import "../components"

// Spielgerät: Bild, Eingaben live, Vibration und alles, was der Rechner darüber weiß
PageArea {
    id: page
    title: "Eingaben"
    hint: "Beweg Sticks, Achsen und Tasten und sieh hier sofort, was ankommt. Gelesen wird nur, solange diese Seite offen ist."
    readonly property var pad: dev.caps.pad || ({ kind: "gamepad", title: "", facts: [], axes: [], buttons: [], shake: [] })
    readonly property var axes: padlive.axes
    readonly property bool wide: width > 860
    readonly property var steer: pad.axes.find(a => a.role === "steer") || null
    // Zwei Achsen, die zusammen einen Stick oder das Steuerkreuz bilden
    function pair(role) { return pad.axes.filter(a => a.role === role) }
    function at(axis) { const now = axis ? axes[String(axis.code)] : undefined; return now ? now.at : 0.5 }
    function raw(axis) { const now = axis ? axes[String(axis.code)] : undefined; return now ? now.raw : 0 }
    readonly property var sticks: [["left", pad.kind === "gamepad" || pad.kind === "arcade" ? "Linker Stick" : "Stick"], ["right", "Rechter Stick"], ["hat", "Steuerkreuz"]].filter(s => pair(s[0]).length === 2)
    readonly property var bars: pad.axes.filter(a => ["l2", "r2", "bar", "way"].indexOf(a.role) >= 0 || (["left", "right", "hat"].indexOf(a.role) >= 0 && pair(a.role).length < 2))
    // Pedale ruhen bei vielen Lenkrädern am oberen Ende. Dann zählt der Weg von dort
    property var rests: ({})
    onAxesChanged: {
        if (Object.keys(rests).length || !Object.keys(axes).length || ["wheel", "pedals"].indexOf(pad.kind) < 0) return
        const found = {}
        pad.axes.forEach(a => found[a.code] = a.role === "bar" && page.at(a) > 0.9)
        rests = found
    }
    readonly property string wanted: dev && Window.visibility !== Window.Hidden && dev.online ? dev.id : ""
    onWantedChanged: wanted ? padlive.start(wanted) : padlive.stop()
    Component.onDestruction: padlive.stop()

    Glass {
        id: stage
        Layout.fillWidth: true
        implicitHeight: Math.max(290, about.implicitHeight + 40)
        LightStage {
            anchors.fill: parent
            radius: stage.radius
            tone: art.glow
            lit: page.dev.online
            focusX: art.x + art.width / 2
            reach: Math.min(art.width * 0.57, stage.height * 0.62)
            floor: stage.height / 2 + art.height * 0.42
        }
        DeviceArt { id: art; x: 20; anchors.verticalCenter: parent.verticalCenter; width: Math.min(300, stage.width * 0.36); height: 270; dev: page.dev }
        ColumnLayout {
            id: about
            anchors { left: art.right; leftMargin: 26; right: parent.right; rightMargin: 24; verticalCenter: parent.verticalCenter }
            spacing: 12
            Txt { Layout.fillWidth: true; text: page.dev.name; font.pixelSize: 24; font.family: Theme.display; font.italic: Theme.edgy; font.weight: Theme.bold; wrapMode: Text.Wrap }
            DeviceFacts { Layout.fillWidth: true; dev: page.dev }
            RowLayout {
                visible: !!page.dev.battery
                spacing: 14
                BatteryRing {
                    Layout.preferredWidth: 96; Layout.preferredHeight: 96
                    percent: page.dev.battery ? page.dev.battery.percent : -1
                    level: page.dev.battery && page.dev.battery.level || ""
                    charging: !!page.dev.battery && page.dev.battery.charging
                }
                Txt { Layout.fillWidth: true; text: !page.dev.battery ? "" : page.dev.battery.charging ? "Akku lädt" : page.dev.battery.full ? "Akku voll" : app.remaining(page.dev) || "Akku"; font.weight: 600; wrapMode: Text.Wrap }
            }
        }
    }

    Card {
        visible: padlive.error !== ""
        icon: padlive.error === "rights" ? "lock" : "info"
        title: "Keine Live-Anzeige"
        hint: padlive.error === "rights" ? "Dein Benutzer darf diesen Eingang noch nicht lesen. Mit der Freigabe geht es. Das System fragt nach deinem Kennwort." : padlive.error
        extra: Pill { visible: padlive.error === "rights"; text: "Freigeben"; primary: true; onClicked: backend.unlockPads() }
    }

    Card {
        visible: padlive.error === ""
        icon: "gamepad"
        title: "Live"
        hint: padlive.rate > 0 ? "Gemessen: " + padlive.rate + " Meldungen je Sekunde, während du etwas bewegst." : "Die Abtastrate erscheint, sobald du eine Weile etwas bewegst."
        Flow {
            Layout.fillWidth: true
            spacing: 28
            Column {
                visible: !!page.steer
                spacing: 8
                Item {
                    width: 168; height: 168
                    rotation: (page.at(page.steer) - 0.5) * (page.dev.settings.pad_range || 270)
                    Rectangle { anchors.fill: parent; radius: width / 2; color: "transparent"; border.width: 15; border.color: Theme.panelStrong }
                    Rectangle { anchors { fill: parent; margins: 7 }  radius: width / 2; color: "transparent"; border.width: 1.5; border.color: Theme.tint(Theme.accent, 0.7) }
                    Rectangle { anchors.centerIn: parent; width: 140; height: 20; radius: 6; color: Theme.panelStrong }
                    Rectangle { x: 74; y: 84; width: 20; height: 72; radius: 6; color: Theme.panelStrong }
                    Rectangle { anchors.centerIn: parent; width: 50; height: 50; radius: 25; color: Theme.popup; border.color: Theme.line }
                    Rectangle { anchors.horizontalCenter: parent.horizontalCenter; y: 0; width: 12; height: 15; color: Theme.accent }
                }
                Txt { width: 168; horizontalAlignment: Text.AlignHCenter; font.pixelSize: 12; color: Theme.dim
                      text: page.dev.settings.pad_range ? Math.round((page.at(page.steer) - 0.5) * page.dev.settings.pad_range) + "°" : page.raw(page.steer) }
            }
            Repeater {
                model: page.sticks.length
                Column {
                    id: stick
                    required property int index
                    readonly property var role: page.sticks[index] || ["", ""]
                    readonly property var both: page.pair(role[0])
                    readonly property real sideways: page.at(both[0]) * 2 - 1
                    readonly property real along: page.at(both[1]) * 2 - 1
                    spacing: 8
                    Rectangle {
                        width: 140; height: 140; radius: stick.role[0] === "hat" ? 26 : 70
                        color: Theme.panel; border.color: Theme.line
                        Rectangle { anchors.centerIn: parent; width: parent.width - 24; height: 1; color: Theme.line }
                        Rectangle { anchors.centerIn: parent; height: parent.height - 24; width: 1; color: Theme.line }
                        Rectangle {
                            width: 26; height: 26; radius: 13
                            x: 57 + stick.sideways * 54; y: 57 + stick.along * 54
                            color: Theme.accent; border.color: Theme.tint("#ffffff", 0.5); border.width: 2
                        }
                    }
                    Txt { width: 140; horizontalAlignment: Text.AlignHCenter; text: stick.role[1]; font.pixelSize: 13; font.weight: 600 }
                    Txt { width: 140; horizontalAlignment: Text.AlignHCenter; font.family: Theme.mono; font.pixelSize: 11; color: Theme.dim
                          text: Math.round(stick.sideways * 100) + " %  " + Math.round(stick.along * 100) + " %" }
                }
            }
            Column {
                width: 330
                spacing: 12
                Repeater {
                    model: page.bars.length
                    Column {
                        id: bar
                        required property int index
                        readonly property var axis: page.bars[index] || ({ code: -1, label: "", role: "bar" })
                        readonly property bool middle: axis.role === "way"
                        readonly property real part: page.rests[axis.code] ? 1 - page.at(axis) : page.at(axis)
                        width: 330
                        spacing: 5
                        Item {
                            width: parent.width; height: 17
                            Txt { text: bar.axis.label; font.pixelSize: 13; font.weight: 600 }
                            Txt { anchors.right: parent.right; text: bar.middle ? page.raw(bar.axis) : Math.round(bar.part * 100) + " %"; font.family: Theme.mono; font.pixelSize: 12; color: Theme.dim }
                        }
                        Rectangle {
                            width: parent.width; height: 10; radius: 5; color: Theme.track
                            Rectangle {
                                x: bar.middle ? Math.min(0.5, bar.part) * parent.width : 0
                                width: Math.max(bar.middle ? 3 : 0, (bar.middle ? Math.abs(bar.part - 0.5) : bar.part) * parent.width)
                                height: 10; radius: 5; color: Theme.accent
                            }
                        }
                    }
                }
            }
        }
        Flow {
            visible: page.pad.buttons.length > 0
            Layout.fillWidth: true
            spacing: 8
            Repeater {
                model: page.pad.buttons.length
                Rectangle {
                    id: key
                    required property int index
                    readonly property var button: page.pad.buttons[index] || [0, ""]
                    readonly property bool down: padlive.keys.indexOf(button[0]) >= 0
                    width: Math.max(38, word.implicitWidth + 22); height: 34; radius: Theme.round(10)
                    color: down ? Theme.accent : Theme.panel
                    border.color: down ? Theme.accent2 : Theme.line
                    Txt { id: word; anchors.centerIn: parent; text: key.button[1]; font.pixelSize: 13; font.weight: 600; color: key.down ? Theme.accentInk : Theme.text }
                }
            }
        }
    }

    Card {
        visible: page.pad.shake.length > 0
        icon: "bolt"
        title: page.pad.kind === "wheel" ? "Kraft testen" : "Vibration testen"
        hint: page.pad.kind === "wheel" ? "Ein kurzer, schwacher Zug. Lass das Lenkrad dafür locker." : "Eine halbe Sekunde je Motor."
        extra: Row {
            spacing: 8
            Repeater {
                model: page.pad.shake
                Pill { required property var modelData; text: modelData[1]; onClicked: app.send("pad_shake", modelData[0]) }
            }
        }
    }

    Card {
        icon: "info"
        title: "Alles über dieses Gerät"
        hint: "Was der Rechner darüber weiß. Was es nicht verrät, fehlt hier."
        GridLayout {
            Layout.fillWidth: true
            columns: page.wide ? 4 : 2
            columnSpacing: 18
            rowSpacing: 9
            Repeater {
                model: page.pad.facts.length * 2
                Txt {
                    required property int index
                    readonly property var row: page.pad.facts[Math.floor(index / 2)] || ["", ""]
                    readonly property bool value: index % 2 === 1
                    Layout.fillWidth: value
                    Layout.preferredWidth: value ? 200 : 150
                    Layout.alignment: Qt.AlignTop
                    text: row[index % 2]
                    color: value ? Theme.text : Theme.dim
                    font.weight: value ? 600 : 400
                    font.pixelSize: 13
                    wrapMode: Text.Wrap
                }
            }
        }
    }
}
