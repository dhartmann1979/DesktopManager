import QtQuick
import QtQuick.Layouts

// Rollbare Seite mit Überschrift. Geräteseiten nennen darüber das Gerät.
Scroller {
    id: root
    property string title
    property string hint
    property real maxWidth: 1600   // breiter lesen sich Regler und Texte schlecht
    // Bleibt bei dem Gerät, mit dem die Seite geöffnet wurde, auch während der Wechsel zur nächsten läuft
    property var dev: app.current
    property bool ofDevice: false
    Component.onCompleted: {
        dev = app.current
        ofDevice = app.deviceId !== ""
    }
    Connections {
        target: app
        function onCurrentChanged() {
            if (root.dev && app.current && app.current.id === root.dev.id) root.dev = app.current
        }
    }
    default property alias content: column.data
    contentHeight: column.implicitHeight + 50

    ColumnLayout {
        id: column
        x: Math.max(16, (root.width - width) / 2)
        y: 20
        width: Math.min(root.maxWidth, root.width - 36)
        spacing: 18
        Column {
            Layout.fillWidth: true
            Layout.leftMargin: 4
            spacing: 3
            Row {
                visible: root.ofDevice && !!root.dev
                width: parent.width
                spacing: 7
                Icon { anchors.verticalCenter: parent.verticalCenter; name: root.dev ? Theme.kindIcon(root.dev.kind) : "chip"; size: 15; color: Theme.accentText }
                Txt { width: parent.width - 22; text: root.dev ? root.dev.name : ""; font.pixelSize: 13; font.weight: 600; color: Theme.accentText; elide: Text.ElideRight }
            }
            Txt { text: root.title; font.pixelSize: 27; font.weight: 700; font.letterSpacing: -0.4 }
            Txt { visible: root.hint !== ""; width: Math.min(parent.width, 820); text: root.hint; color: Theme.dim; wrapMode: Text.Wrap }
        }
    }
}
