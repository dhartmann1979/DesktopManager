import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Rollbare Seite mit Überschrift
Flickable {
    id: root
    property string title
    property string hint
    // Bleibt bei dem Gerät, mit dem die Seite geöffnet wurde, auch während der Wechsel zur nächsten läuft
    property var dev: app.current
    Component.onCompleted: dev = app.current
    Connections {
        target: app
        // Mit Tab erreichte Elemente ins Bild rollen
        function onActiveFocusItemChanged() { app.reveal(root) }
        function onCurrentChanged() {
            if (root.dev && app.current && app.current.id === root.dev.id) root.dev = app.current
        }
    }
    default property alias content: column.data
    contentHeight: column.implicitHeight + 44
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    ScrollBar.vertical: ScrollBar { }

    ColumnLayout {
        id: column
        x: 12
        y: 18
        width: root.width - 32
        spacing: 16
        Column {
            Layout.fillWidth: true
            Layout.leftMargin: 4
            spacing: 2
            Txt { text: root.title; font.pixelSize: 24; font.weight: 700 }
            Txt { visible: root.hint !== ""; width: parent.width; text: root.hint; color: Theme.dim; wrapMode: Text.Wrap }
        }
    }
}
