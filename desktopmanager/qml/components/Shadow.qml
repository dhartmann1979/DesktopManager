import QtQuick

// Weicher Schatten rund um die Fläche darüber. Unter dem Glas selbst bleibt er ausgespart.
BorderImage {
    z: -1
    anchors { fill: parent; margins: -28 }
    border { left: 48; top: 48; right: 48; bottom: 48 }
    source: Qt.resolvedUrl("../../assets/schatten.png")
    opacity: Theme.light ? 0.26 : 0.8
}
