.pragma library

// Was ein Gerät von sich verrät, einheitlich für alle Hersteller. Fehlt ein Wert, kommt 0 oder "" zurück.
var tones = ["#ff453a", "#0a84ff", "#30d158", "#ffd60a", "#bf5af2", "#5ac8fa", "#ff9f0a"]
var effects = {
    keys: ["Je Taste", "key"], static: ["Eine Farbe", "drop"], breathe: ["Atmen", "moon"], cycle: ["Farbkreis", "refresh"],
    wave: ["Welle", "radio"], ripple: ["Echo", "target"], reactive: ["Tastendruck", "bolt"], starlight: ["Sterne", "light"], off: ["Aus", "close"]
}

// Akkustand als Text. Manche Geräte nennen nur eine Stufe, dann steht hier das Wort und nie eine erfundene Zahl
function charge(battery) {
    return !battery ? "" : battery.level || battery.percent + " %"
}
function stages(dev) {
    const set = dev.settings || {}
    return dev.configurable && set.stages ? set.stages.slice(0, set.stage_count || set.stages.length) : []
}
function dpi(dev) {
    const set = dev.settings || {}, steps = stages(dev)
    if (steps.length) return steps[set.stage] || 0
    // Solange das Profil im Gerät gilt, ist der Wert nicht der wirkliche
    return typeof set.dpi === "number" && !(dev.caps.direct && !set.direct) ? set.dpi : 0
}
function rate(dev) {
    const set = dev.settings || {}
    if (typeof set.rate === "number" && set.rate) return set.rate + " Hz"
    const control = ((dev.caps || {}).controls || []).find(c => c.label === "Abtastrate" && c.type === "choice")
    const option = control && control.options.find(o => o[0] === set[control.key])
    return option ? option[1] : ""
}
function light(dev) {
    const conf = (dev.settings || {}).lighting
    return conf && conf.source === "app" && ((dev.caps || {}).effects || []).length ? effects[conf.effect][0] : ""
}
// Lage zwischen kleinstem und größtem Wert, logarithmisch wie auf dem Regler
function share(value, low, high) {
    return Math.max(0, Math.min(1, Math.log(value / low) / Math.log(high / low)))
}
