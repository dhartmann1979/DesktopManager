"""Die Prüfung: Jeder Regler wird in der Shell bedient und mit dem verglichen, was das nachgebaute Gerät meldet."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from probe import HOME, SCHEMA, UUID, Probe

MOUSE, KEYBOARD, RAZER = "rapoo-vt0-pro-4k-b", "logitech-g915", "razer-basilisk-v3-pro"
GTK = HOME / ".config/gtk-4.0"
SETTINGS = "Main.panel.statusArea.quickSettings"
APPS = f"const m = await import('file://{HOME}/.local/share/gnome-shell/extensions/{UUID}/lib/apps.js');"


def main():
    p = Probe()
    state = p.js(f"const e = Main.extensionManager.lookup('{UUID}'); return [e.state, e.error]")
    p.check(state == [1, ""], f"Erweiterung läuft {state}")
    p.check("läuft nicht" in p.toggle("this_._empty.label.text"), "Hinweis, solange die App fehlt")
    before = p.js("return Main.uiGroup.get_n_children()")
    p.app()
    p.check(p.toggle("this_._items.size") == 11, "alle elf Geräte mit Akku oder Reglern")
    p.js(f"{SETTINGS}.menu.open(); return 0")
    p.toggle("this_.menu.open()")

    def item(device, expression):
        return p.toggle(f"((item) => {expression})(this_._items.get('{device}'))")

    item(MOUSE, "item._stages[3].emit('clicked', 1)")
    p.wait(lambda: item(MOUSE, "item._stages.map(b => b.has_style_pseudo_class('checked')).indexOf(true)") == 3, "DPI-Stufe 4 an der Maus")
    item(KEYBOARD, "item._light.toggle()")
    p.wait(lambda: item(KEYBOARD, "item._light.state") is False, "Licht der Tastatur aus")
    item(KEYBOARD, "item._light.toggle()")
    p.wait(lambda: item(KEYBOARD, "item._light.state") is True, "Licht der Tastatur wieder an")
    item(RAZER, "(item._slider.value = 0.2)")
    p.wait(lambda: item(RAZER, "item._limits.value") == 51, "Helligkeit der Basilisk auf 20 %")
    for style, count in (("all", 9 * 2), ("lowest", 2), ("icon", 1)):
        p.set(SCHEMA, "panel", f"'{style}'")
        p.wait(lambda c=count: p.toggle("Main.panel.statusArea.quickSettings._indicators.get_children()"
                                        ".find(c => c.has_style_class_name?.('dm-indicator')).get_n_children()") == c, f"Leiste „{style}“")

    p.set(SCHEMA, "shell-look", "true")
    p.wait(lambda: p.js("return St.ThemeContext.get_for_stage(global.stage).get_theme().get_custom_stylesheets().some(f => f.get_path().includes('desktopmanager-gnome'))"), "Design geladen")
    p.set("org.gnome.desktop.interface", "color-scheme", "'default'")
    p.set("org.gnome.desktop.a11y.interface", "high-contrast", "true")
    p.set("org.gnome.desktop.a11y.interface", "high-contrast", "false")
    p.set("org.gnome.desktop.interface", "color-scheme", "'prefer-dark'")
    p.wait(lambda: p.js("return St.ThemeContext.get_for_stage(global.stage).get_theme().get_custom_stylesheets().filter(f => f.get_path().includes('desktopmanager-gnome')).length") == 2,
           "Design überlebt den Wechsel von Kontrast und Stil")
    p.js("Main.panel.closeQuickSettings(); return 0")

    p.set(SCHEMA, "window-frames", "true")
    p.start("gnome-text-editor")
    frame = "global.get_window_actors().flatMap(a => a.get_children()).filter(c => c.has_style_class_name?.('dm-frame'))"
    p.wait(lambda: p.js(f"return {frame}.length") == 1, "Rahmen am Fenster")
    p.js("global.get_window_actors()[0].meta_window.maximize(); return 0")
    p.wait(lambda: p.js(f"return {frame}[0].visible") is False, "kein Rahmen am maximierten Fenster")
    p.js("global.get_window_actors()[0].meta_window.unmaximize(); return 0")
    p.wait(lambda: p.js(f"return {frame}[0].visible") is True, "Rahmen kommt zurück")

    GTK.mkdir(parents=True, exist_ok=True)
    (GTK / "gtk.css").write_text("window { color: red; }\n")
    p.js(f"{APPS} m.dressApps(true, '{HOME}/.local/share/gnome-shell/extensions/{UUID}'); return 0")
    p.check((GTK / "gtk.css").read_text().startswith("@import") and p.js(f"{APPS} return m.appsDressed()"), "Design für Apps eingetragen")
    p.js(f"{APPS} m.dressApps(false, ''); return 0")
    p.check((GTK / "gtk.css").read_text() == "window { color: red; }\n" and len(list(GTK.iterdir())) == 1, "eigene gtk.css unverändert zurück")

    p.js(f"Main.extensionManager.openExtensionPrefs('{UUID}', '', {{}}); return 0")
    p.wait(lambda: "DesktopManager" in p.js("return global.get_window_actors().map(a => a.meta_window.title)"), "Einstellungsfenster")

    for _ in range(3):  # Ein und aus, wie beim Sperren des Bildschirms
        p.js(f"await Main.extensionManager.disableExtension('{UUID}'); return 0")
        p.js(f"await Main.extensionManager.enableExtension('{UUID}'); return 0")
    p.wait(lambda: p.toggle("this_._items.size") == 11, "nach dreimal Aus und Ein wieder alle Geräte")
    p.js(f"await Main.extensionManager.disableExtension('{UUID}'); return 0")
    left = p.js(f"return [{frame}.length, St.ThemeContext.get_for_stage(global.stage).get_theme().get_custom_stylesheets().filter(f => f.get_path().includes('desktopmanager')).length, Main.uiGroup.get_n_children() - {before}]")
    p.check(left[:2] == [0, 0], f"ausgeschaltet bleibt nichts zurück {left}")
    p.run("python3", "-m", "desktopmanager", "ausbauen")
    p.check(not (HOME / ".local/share/gnome-shell/extensions" / UUID).exists(), "Entfernen räumt den Ordner weg")
    p.end()


main()
