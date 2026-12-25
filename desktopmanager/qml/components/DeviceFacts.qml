import QtQuick
import "facts.js" as Facts

// Merkmale eines Geräts in einer Reihe. Es erscheint nur, was das Gerät liefert.
Flow {
    id: root
    property var dev
    property bool details: true
    readonly property string rate: Facts.rate(dev)
    readonly property string light: Facts.light(dev)
    readonly property bool plain: String((dev.settings.lighting || ({})).color).startsWith("#") && ["static", "breathe", "ripple", "reactive", "starlight"].indexOf(dev.settings.lighting.effect) >= 0
    spacing: 8
    Fact { dot: !root.dev.access ? Theme.red : root.dev.online ? Theme.green : Theme.faint; text: app.status(root.dev) }
    Fact { visible: root.dev.link !== "builtin"; icon: app.links[root.dev.link].icon; text: app.links[root.dev.link].label }
    Fact { visible: root.rate !== ""; icon: "bolt"; text: root.rate; mono: true }
    Fact { visible: root.light !== ""; icon: "light"; dot: root.plain ? root.dev.settings.lighting.color : "transparent"; text: root.light }
    Fact { visible: root.details && !!root.dev.firmware; label: "Firmware"; text: root.dev.firmware || ""; mono: true }
    Fact { visible: root.details && !!root.dev.receiver_firmware; label: "Empfänger"; text: root.dev.receiver_firmware || ""; mono: true }
    Fact { visible: root.details && !!root.dev.battery && !!root.dev.battery.millivolt; label: "Akku"; text: root.dev.battery ? root.dev.battery.millivolt + " mV" : ""; mono: true }
}
