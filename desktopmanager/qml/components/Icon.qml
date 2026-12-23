import QtQuick
import QtQuick.Shapes
import "icons.js" as Icons

// Strichsymbole auf einem 24er-Raster. Das kantige Design hat für die wichtigsten eigene, mit gefüllter Fläche.
Item {
    id: root
    property string name: "info"
    property color color: Theme.text
    property real size: 20
    property real stroke: 1.8
    implicitWidth: size
    implicitHeight: size

    readonly property var own: Theme.edgy ? Icons.EDGY[name] : undefined   // [Striche, Fläche]
    readonly property var paths: ({
        "gamepad": "M7 7h10a5 5 0 0 1 4.8 3.8l1 4.6a2.6 2.6 0 0 1-4.5 2.2L16.5 16h-9l-1.8 1.6a2.6 2.6 0 0 1-4.5-2.2l1-4.6A5 5 0 0 1 7 7z M8 9.5v4 M6 11.5h4 M15.5 13h.1 M17.5 10.5h.1",
        "home": "M4 11l8-7 8 7v8a1 1 0 0 1-1 1h-4v-6h-6v6H5a1 1 0 0 1-1-1z",
        "mouse": "M12 3a6 6 0 0 1 6 6v6a6 6 0 0 1-12 0V9a6 6 0 0 1 6-6z M12 7v4",
        "keyboard": "M4 6h16a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2z M6 10h.1 M10 10h.1 M14 10h.1 M18 10h.1 M7 14h10",
        "gauge": "M4 18a9 9 0 1 1 16 0 M12 15l4-6",
        "sliders": "M4 7h9 M19 7h1 M4 17h1 M11 17h9 M16 4.5v5 M8 14.5v5",
        "bolt": "M13 3L5 14h6l-1 7 8-11h-6z",
        "light": "M12 7.5a4.5 4.5 0 1 0 0 9a4.5 4.5 0 0 0 0-9z M12 2v2 M12 20v2 M2 12h2 M20 12h2 M5 5l1.4 1.4 M17.6 17.6L19 19 M5 19l1.4-1.4 M17.6 6.4L19 5",
        "grid": "M4 4h6v6H4z M14 4h6v6h-6z M4 14h6v6H4z M14 14h6v6h-6z",
        "lock": "M6 11h12v9H6z M8 11V8a4 4 0 0 1 8 0v3",
        "radio": "M5 11.5a10 10 0 0 1 14 0 M8 15a5.5 5.5 0 0 1 8 0 M12 18.6h.1",
        "cable": "M12 4v14 M9 7l3-3 3 3 M12 14l-5-3V8.5 M12 16.5l5-3V11 M10 19.5a2 2 0 1 0 4 0a2 2 0 0 0-4 0z",
        "bluetooth": "M7 8l10 8-5 5V3l5 5L7 16",
        "gear": "M12 9a3 3 0 1 0 0 6a3 3 0 0 0 0-6z M12 5a7 7 0 1 0 0 14a7 7 0 0 0 0-14z M12 2v3 M12 19v3 M2 12h3 M19 12h3 M5 5l2 2 M17 17l2 2 M5 19l2-2 M17 7l2-2",
        "info": "M12 3a9 9 0 1 0 0 18a9 9 0 0 0 0-18z M12 11v5 M12 8h.1",
        "bookmark": "M7 4h10v16l-5-4-5 4z",
        "drop": "M12 3c4 5 6 8 6 11a6 6 0 0 1-12 0c0-3 2-6 6-11z",
        "check": "M5 12l5 5 9-10",
        "close": "M6 6l12 12 M18 6L6 18",
        "plus": "M12 5v14 M5 12h14",
        "minus": "M5 12h14",
        "right": "M9 6l6 6-6 6",
        "down": "M6 9l6 6 6-6",
        "trash": "M5 7h14 M9 7V4h6v3 M7 7l1 13h8l1-13",
        "target": "M12 5a7 7 0 1 0 0 14a7 7 0 0 0 0-14z M12 2v5 M12 17v5 M2 12h5 M17 12h5",
        "moon": "M20 14A8.5 8.5 0 1 1 10 4a7 7 0 0 0 10 10z",
        "bell": "M6 17V11a6 6 0 0 1 12 0v6l1.5 2h-15z M10 21.5h4",
        "refresh": "M19 12a7 7 0 1 1-2-5 M19 4v4h-4",
        "headset": "M4 14v-2a8 8 0 0 1 16 0v2 M4 13h3v7H6a2 2 0 0 1-2-2z M20 13h-3v7h1a2 2 0 0 0 2-2z",
        "touchpad": "M4 5h16v14H4z M4 15h16 M12 15v4",
        "mat": "M3 7h18v10H3z M14.5 9.5a2 2 0 0 1 2 2v1a2 2 0 0 1-4 0v-1a2 2 0 0 1 2-2z",
        "chip": "M7 7h10v10H7z M10 4v3 M14 4v3 M10 17v3 M14 17v3 M4 10h3 M4 14h3 M17 10h3 M17 14h3",
        "sound": "M5 9v6h4l5 4V5L9 9z M17 9a4 4 0 0 1 0 6",
        "mic": "M12 3a3 3 0 0 0-3 3v5a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3z M6 11a6 6 0 0 0 12 0 M12 17v4",
        "display": "M4 5h16v11H4z M9 20h6 M12 16v4",
        "download": "M12 4v11 M7 11l5 5 5-5 M5 20h14",
        "dongle": "M8 9h8v10a2 2 0 0 1-2 2h-4a2 2 0 0 1-2-2z M9.5 9V4h5v5 M11.5 6.2h1",
        "undo": "M4 9h10a5 5 0 0 1 0 10H9 M8 5L4 9l4 4",
        "wheel": "M12 3a9 9 0 1 0 0 18a9 9 0 0 0 0-18z M12 3v18 M4.2 7.5l15.6 9 M4.2 16.5l15.6-9",
        "cycle": "M19 12a7 7 0 0 1-12.5 4.3 M5 12a7 7 0 0 1 12.5-4.3 M17.5 3.5v4.2h-4.2 M6.5 20.5v-4.2h4.2",
        "wave": "M2 9c3-4 5-4 8 0s5 4 8 0l3-3 M2 17c3-4 5-4 8 0s5 4 8 0l3-3",
        "ripple": "M12 11a1 1 0 1 0 0 2a1 1 0 0 0 0-2z M12 7.5a4.5 4.5 0 1 0 0 9a4.5 4.5 0 0 0 0-9z M12 3a9 9 0 1 0 0 18a9 9 0 0 0 0-18z",
        "rain": "M7 3v5 M12 5v6 M17 3v5 M7 12v5 M12 15v6 M17 12v5",
        "flame": "M12 3c1 4 6 6 6 11a6 6 0 0 1-12 0c0-2 1-4 2.5-5c0 2 1 3 2 3c1.500-2 .5-6 1.500-9z",
        "fireworks": "M12 9V3 M12 15v6 M9 12H3 M15 12h6 M9.800 9.800L5.500 5.500 M14.200 14.200l4.300 4.300 M9.800 14.200l-4.300 4.300 M14.200 9.800l4.300-4.300",
        "meteor": "M15 13a3.500 3.500 0 1 0 0 7a3.500 3.500 0 0 0 0-7z M11.500 13L4 4 M15 11L10 4 M10 16L4 11",
        "snow": "M12 3v18 M4.200 7.500l15.600 9 M4.200 16.5l15.600-9 M9.500 4.5L12 7l2.500-2.500 M9.500 19.500L12 17l2.500 2.500",
        "bubbles": "M8 11a4.5 4.500 0 1 0 0 9a4.500 4.500 0 0 0 0-9z M16.5 4a3 3 0 1 0 0 6a3 3 0 0 0 0-6z M17.5 15a1.500 1.500 0 1 0 0 3a1.500 1.500 0 0 0 0-3z",
        "spiral": "M12 12a1.500 1.500 0 0 1 3 0a3.500 3.500 0 0 1-7 0a5.500 5.500 0 0 1 11 0a7.500 7.500 0 0 1-15 0",
        "radar": "M12 3a9 9 0 1 0 0 18a9 9 0 0 0 0-18z M12 12l6-6 M12 8a4 4 0 1 0 4 4",
        "scanner": "M3 12h18 M6 7v10 M10 9v6 M14 10.500v3",
        "snake": "M4 6h12a3 3 0 0 1 0 6H8a3 3 0 0 0 0 6h12",
        "levels": "M5 20V12 M10 20V5 M15 20v-6 M20 20V8",
        "heart": "M12 20C5 15 3 11.500 3 8.500a4.5 4.500 0 0 1 9-1a4.500 4.500 0 0 1 9 1c0 3-2 6.500-9 11.500z",
        "stripes": "M4 14L14 4 M4 20L20 4 M10 20L20 10",
        "gallery": "M3 5h8v6H3z M13 5h8v6h-8z M3 13h8v6H3z M13 13h8v6h-8z",
        "shield": "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18zM12 7.6l1.2 2.9 3.1.2-2.4 2 .8 3-2.7-1.6-2.7 1.6.8-3-2.4-2 3.1-.2z",
        "star": "M12 3l2 7 7 2-7 2-2 7-2-7-7-2 7-2z",
        "clock": "M12 3a9 9 0 1 0 0 18a9 9 0 0 0 0-18z M12 7v5l3.5 2",
        "pen": "M4 20l1-5L16 4l4 4L9 19z M13.5 6.5l4 4",
        "text": "M5 6h14 M12 6v13 M9 19h6",
        "key": "M5 5h14v14H5z M9 15l3-6 3 6 M10 13h4"
    })

    Shape {
        width: 24
        height: 24
        scale: root.size / 24
        transformOrigin: Item.TopLeft
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: "transparent"
            strokeWidth: -1
            fillColor: Theme.tint(root.color, 0.3 * root.color.a)
            PathSvg { path: root.own ? root.own[1] : "" }
        }
        ShapePath {
            strokeColor: root.color
            strokeWidth: root.stroke
            fillColor: "transparent"
            capStyle: root.own ? ShapePath.FlatCap : ShapePath.RoundCap
            joinStyle: root.own ? ShapePath.MiterJoin : ShapePath.RoundJoin
            PathSvg { path: root.own ? root.own[0] : root.paths[root.name] || "" }
        }
    }
}
