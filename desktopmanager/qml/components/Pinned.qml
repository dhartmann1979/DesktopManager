import QtQuick

// Karte mit einer Vorschau, die beim Rollen oben stehen bleibt, damit man beim Einstellen sieht, was sich ändert. Dabei
// schrumpft sie auf eine schmale Fassung. Ihr Platz im Seitenlauf bleibt gleich groß, sonst würde die Seite springen.
Item {
    id: root
    property Flickable view
    property real begin: 0        // wo der Platz im Seitenlauf beginnt
    property real end: 0     // wo das endet, was man damit einstellt
    property real full: 300
    property bool holds: true
    readonly property real small: holds ? Math.min(full, 28 + Math.max(110, Math.min(190, view.height * 0.23))) : full
    readonly property real shift: holds ? Math.max(0, Math.min(view.contentY - begin, end - small - begin)) : 0
    // 0: volle Größe, 1: schmale Fassung
    readonly property real tight: full > small ? Math.min(1, Math.max(0, (full - card.height) / (full - small))) : 0
    default property alias content: card.data
    implicitHeight: full
    z: shift > 0 ? 2 : 0

    Glass {
        id: card
        width: parent.width
        y: root.shift
        height: root.holds ? Math.max(root.small, root.full - root.shift) : root.height
        fill: root.shift > 0 ? Theme.popup : Theme.panel
    }
}
