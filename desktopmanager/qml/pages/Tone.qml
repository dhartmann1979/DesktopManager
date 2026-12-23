import QtQuick
import QtQuick.Layouts
import "../components"

// Equalizer: im Headset, wenn es einen eigenen verrät, sonst auf dem Rechner. Klangbilder passen auf beide.
PageArea {
    id: page
    title: "Equalizer"
    hint: "Zieh an der Kurve, du hörst jede Änderung sofort. Ein Doppelklick stellt ein Band auf null."
    readonly property var set: page.dev.settings
    readonly property var controls: (page.dev.caps.controls || []).filter(c => c.group === "Equalizer")
    readonly property var inside: controls.find(c => c.type === "curve" && c.key !== "audio_eq_curve") || null
    readonly property var outside: controls.find(c => c.key === "audio_eq_curve") || null
    readonly property var others: controls.filter(c => c.type !== "curve" && c.key !== "audio_eq")   // Klangbilder, die das Headset mitbringt
    readonly property bool running: !!page.set.audio_eq
    readonly property var tone: running || !inside ? outside : inside
    readonly property var values: tone ? page.set[tone.key] || [] : []
    readonly property bool quiet: tone === outside && !running
    readonly property string trouble: page.dev.caps.eq_note || ""

    readonly property var curves: (Theme.settings.equalizer || {}).curves || ({})
    readonly property var names: Object.keys(curves).filter(n => Array.isArray(curves[n]))

    // Manche Headsets nennen ihre Frequenzen nicht. Dann verteilen sich die Bänder gleichmäßig über den Hörbereich.
    function hertz(index) {
        const known = tone.options[index][0]
        return known || 32 * Math.pow(500, index / Math.max(1, tone.options.length - 1))
    }
    function sample(points, hz) {
        const list = Array.from(points || []).filter(p => p && p[0] > 0 && typeof p[1] === "number")
        if (!list.length) return 0
        if (hz <= list[0][0]) return list[0][1]
        for (let i = 1; i < list.length; i++) {
            if (hz > list[i][0]) continue
            const share = Math.log(hz / list[i - 1][0]) / Math.log(list[i][0] / list[i - 1][0])
            return list[i - 1][1] + share * (list[i][1] - list[i - 1][1])
        }
        return list[list.length - 1][1]
    }
    // Ein Klangbild auf den Bändern dieses Headsets
    function fit(points) {
        return tone.options.map((o, i) => Math.max(tone.min, Math.min(tone.max, Math.round(sample(points, hertz(i)) / tone.step) * tone.step)))
    }
    function matches(points) { return !!tone && fit(points).every((v, i) => Math.abs(v - (values[i] || 0)) < 0.01) }
    function pick(points) { app.send(tone.key, fit(points)) }

    property bool replacing: false
    Timer { running: page.replacing; interval: 4000; onTriggered: page.replacing = false }
    function keep(changes) { backend.setApp("equalizer", JSON.stringify({ curves: changes })) }
    function store() {
        const wanted = name.text.trim()
        if (!wanted) return
        if (curves[wanted] && !replacing) {
            replacing = true
            return
        }
        keep(Object.assign({}, curves, { [wanted]: values.map((v, i) => [Math.round(hertz(i)), v]) }))
        replacing = false
        name.clear()
    }

    Card {
        visible: page.trouble !== ""
        icon: "info"
        title: page.outside ? "Der Equalizer läuft gerade nicht" : "Equalizer auf dem Rechner nicht möglich"
        hint: page.trouble
    }

    Card {
        visible: !!page.tone
        icon: "levels"
        title: page.tone === page.inside ? "Klang im Headset" : "Klang auf dem Rechner"
        hint: page.tone === page.inside
            ? "Das Headset rechnet selbst. Die Kurve gilt, solange es sie behält, auch an anderen Geräten."
            : "Dein Rechner rechnet, bevor der Ton zum Headset geht. Das gilt für alle Programme, solange DesktopManager läuft, auch nur im Tray. "
              + "Damit nichts verzerrt, wird der Ton bei angehobenen Bändern insgesamt etwas leiser."
        extra: Segments {
            visible: !!page.outside
            options: page.inside ? [{ label: "Im Headset", value: false }, { label: "Auf dem Rechner", value: true }]
                                 : [{ label: "Aus", value: false }, { label: "An", value: true }]
            value: page.running
            onPicked: value => app.send("audio_eq", value)
        }
        Equalizer {
            objectName: "curve"
            Layout.fillWidth: true
            bands: page.tone ? page.tone.options : []
            values: page.values
            from: page.tone ? page.tone.min : -12
            to: page.tone ? page.tone.max : 12
            step: page.tone ? page.tone.step : 1
            quiet: page.quiet
            onPicked: values => app.send(page.tone.key, values)
        }
        Txt {
            visible: page.tone === page.inside && page.running === false && !!page.outside
            Layout.fillWidth: true
            text: "„Auf dem Rechner“ kommt zur Kurve im Headset dazu. Stell sie vorher auf „Neutral“, wenn nur eine gelten soll."
            color: Theme.dim
            font.pixelSize: 12
            wrapMode: Text.Wrap
        }
    }

    Card {
        visible: page.others.length > 0
        icon: "headset"
        title: "Klangbilder des Headsets"
        hint: "Diese bringt das Headset selbst mit."
        Repeater {
            model: page.others.length
            ControlRow {
                required property int index
                control: page.others[index] || ({ type: "" })
                value: page.set[control.key]
                onPicked: value => app.send(control.key, value)
            }
        }
    }

    Card {
        visible: !!page.tone
        icon: "gallery"
        title: "Klangbilder"
        hint: "Ein Klick stellt die Kurve ein. Danach kannst du sie weiter anpassen."
        GridLayout {
            Layout.fillWidth: true
            columns: Math.max(2, Math.floor(page.width / 235))
            columnSpacing: 12
            rowSpacing: 12
            Repeater {
                model: Theme.statics.sounds
                SoundCard {
                    required property var modelData
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    name: modelData[0]
                    icon: modelData[1]
                    points: modelData[2]
                    current: !page.quiet && page.matches(points)
                    onApply: page.pick(points)
                }
            }
            Repeater {
                model: page.names
                SoundCard {
                    required property string modelData
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    name: modelData
                    icon: "bookmark"
                    points: page.curves[modelData] || []
                    removable: true
                    current: !page.quiet && page.matches(points)
                    onApply: page.pick(points)
                    onRemove: {
                        const rest = Object.assign({}, page.curves)
                        delete rest[modelData]
                        page.keep(rest)
                    }
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            Field { id: name; placeholderText: "Aktuelle Kurve speichern, zum Beispiel als Shooter"; maximumLength: 30; onTextChanged: page.replacing = false; onAccepted: page.store() }
            Pill { text: page.replacing ? "Wirklich ersetzen?" : "Speichern"; icon: "plus"; primary: true; enabled: name.text.trim() !== ""; onClicked: page.store() }
        }
    }
}
