"""Die Prüfung: Jeder Regler wird in der Shell bedient und mit dem verglichen, was das nachgebaute Gerät meldet."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from probe import HOME, SCHEMA, UUID, Probe

MOUSE, KEYBOARD, RAZER = "rapoo-vt0-pro-4k-b", "logitech-g915", "razer-basilisk-v3-pro"
GTK, GTK3 = HOME / ".config/gtk-4.0", HOME / ".config/gtk-3.0"
SETTINGS = "Main.panel.statusArea.quickSettings"
APPS = f"const m = await import('file://{HOME}/.local/share/gnome-shell/extensions/{UUID}/lib/apps.js');"


def main():
    p = Probe()
    p.start("python3", "/repo/tools/gnome/watcher.py")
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
    def bar():
        return p.toggle("Main.panel.statusArea.quickSettings._indicators.get_children().find(c => c.has_style_class_name?.('dm-indicator'))"
                        ".get_children().map(c => c.text ?? '').filter(t => t)")

    p.check(p.tray_icons() == 0, "keine eigenen Icons im Tray, solange die Erweiterung läuft")
    p.check(len(bar()) == 9, f"alle neun Akkustände in der Leiste {bar()}")
    p.app_call("setApp", "tray", '{"limit": 3}')
    p.wait(lambda: len(bar()) == 3, "höchstens drei Symbole")
    first = bar()
    p.app_call("moveIcon", KEYBOARD, 0)
    p.wait(lambda: bar() == ["84 %", *first[:2]], "G915 steht nach dem Umordnen vorn")
    p.app_call("showIcon", KEYBOARD, False)
    p.wait(lambda: "84 %" not in bar() and len(bar()) == 3, "ausgeblendetes Gerät fehlt, das nächste rückt nach")
    p.app_call("setApp", "tray", '{"per_device": false}')
    p.wait(lambda: bar() == ["54 %"], "nur der niedrigste Akku")
    p.app_call("setApp", "tray", '{"per_device": true, "limit": 0}')
    p.app_call("showIcon", KEYBOARD, True)
    p.wait(lambda: len(bar()) == 9, "wieder alle")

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

    for folder in (GTK, GTK3):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "gtk.css").write_text("window { color: red; }\n")
    (GTK3 / "settings.ini").write_text("[Settings]\ngtk-cursor-blink=false\n")
    p.js(f"{APPS} m.dressApps(true, '{HOME}/.local/share/gnome-shell/extensions/{UUID}'); return 0")
    p.check(all((f / "gtk.css").read_text().startswith("@import") for f in (GTK, GTK3)) and p.js(f"{APPS} return m.appsDressed()"), "Farben für GTK 4 und GTK 3 eingetragen")
    p.check("prefer-dark-theme=1" in (GTK3 / "settings.ini").read_text(), "GTK 3 ist dunkel")
    p.start("python3", "/repo/tools/gnome/fenster.py", "gtk3", log=open("/out/gtk3.log", "w"))
    p.start("python3", "/repo/tools/gnome/fenster.py", "qt", log=open("/out/qt.log", "w"))
    p.wait(lambda: "#" in Path("/out/qt.log").read_text(), "Qt-Programm")
    colors = next(line for line in Path("/out/qt.log").read_text().splitlines() if line.startswith("#"))
    p.check(colors.startswith("#0a0f30 #38c6ff"), f"Qt-Programme übernehmen die Farben {colors}")
    p.check("Gtk-WARNING" not in Path("/out/gtk3.log").read_text(), "GTK 3 versteht den Stil: " + Path("/out/gtk3.log").read_text()[:600])
    p.picture("programme", 2)
    p.set("org.gnome.desktop.interface", "color-scheme", "'default'")
    p.wait(lambda: (GTK3 / "gtk.css").read_text() == "window { color: red; }\n", "im hellen Stil bleibt GTK 3 unberührt")
    p.set("org.gnome.desktop.interface", "color-scheme", "'prefer-dark'")
    p.wait(lambda: (GTK3 / "gtk.css").read_text().startswith("@import"), "im dunklen Stil kommt er wieder")
    p.js(f"{APPS} m.dressApps(false, ''); return 0")
    p.check(all((f / "gtk.css").read_text() == "window { color: red; }\n" for f in (GTK, GTK3)) and len(list(GTK.iterdir())) == 1
            and (GTK3 / "settings.ini").read_text().strip() == "[Settings]\ngtk-cursor-blink=false", "eigene Dateien unverändert zurück")

    p.set("org.gnome.desktop.interface", "font-name", "'Cantarell 12'")
    fonts = f"const m = await import('file://{HOME}/.local/share/gnome-shell/extensions/{UUID}/lib/system.js'); const own = Main.extensionManager.lookup('{UUID}').stateObj._settings;"
    p.js(f"{fonts} m.setFonts(own, true); return 0")
    p.wait(lambda: p.run("gsettings", "get", "org.gnome.desktop.interface", "font-name") == "'IBM Plex Sans 12'", "Schrift in der eingestellten Größe")
    p.js(f"{fonts} m.setFonts(own, false); return 0")
    for font, size in (("Adwaita Sans 11 @wght=400", "11"), ("Cantarell 10.5 @wght=500,opsz=14", "10.5"), ("Cantarell", "11"), ("Cantarell 400", "11")):
        p.set("org.gnome.desktop.interface", "font-name", f"'{font}'")
        p.js(f"{fonts} m.setFonts(own, true); return 0")
        now = p.run("gsettings", "get", "org.gnome.desktop.interface", "font-name")
        p.js(f"{fonts} m.setFonts(own, false); return 0")
        after = p.run("gsettings", "get", "org.gnome.desktop.interface", "font-name")
        p.check(now == f"'IBM Plex Sans {size}'" and after == f"'{font}'", f"Größe aus „{font}“: {now}, danach {after}")
    p.js(f"{fonts} m.setFonts(own, true); return 0")
    p.set("org.gnome.desktop.interface", "font-name", "'Cantarell 12'")  # inzwischen von Hand gewählt
    p.js(f"{fonts} m.setFonts(own, true); m.setFonts(own, false); return 0")
    p.wait(lambda: p.run("gsettings", "get", "org.gnome.desktop.interface", "font-name") == "'Cantarell 12'", "vorige Schrift zurück")

    p.js(f"Main.extensionManager.openExtensionPrefs('{UUID}', '', {{}}); return 0")
    p.wait(lambda: "DesktopManager" in p.js("return global.get_window_actors().map(a => a.meta_window.title)"), "Einstellungsfenster")

    for _ in range(3):  # Ein und aus, wie beim Sperren des Bildschirms
        p.js(f"await Main.extensionManager.disableExtension('{UUID}'); return 0")
        p.js(f"await Main.extensionManager.enableExtension('{UUID}'); return 0")
    p.wait(lambda: p.toggle("this_._items.size") == 11, "nach dreimal Aus und Ein wieder alle Geräte")
    p.js(f"await Main.extensionManager.disableExtension('{UUID}'); return 0")
    p.wait(lambda: p.tray_icons() == 10, "ohne Erweiterung kommen die Icons im Tray zurück")
    left = p.js(f"return [{frame}.length, St.ThemeContext.get_for_stage(global.stage).get_theme().get_custom_stylesheets().filter(f => f.get_path().includes('desktopmanager')).length, Main.uiGroup.get_n_children() - {before}]")
    p.check(left[:2] == [0, 0], f"ausgeschaltet bleibt nichts zurück {left}")
    p.run("python3", "-m", "desktopmanager", "ausbauen")
    p.check(not (HOME / ".local/share/gnome-shell/extensions" / UUID).exists(), "Entfernen räumt den Ordner weg")
    p.end()


main()
