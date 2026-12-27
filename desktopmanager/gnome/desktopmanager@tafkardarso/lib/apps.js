// Tafkardarso look for GTK apps: one own file plus one import line in the user's gtk.css, for GTK 4 and GTK 3 each.
// Qt apps on GNOME take their colours from GTK 3.
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

const STYLE = 'desktopmanager-tafkardarso.css'; // same names as in desktopmanager/gnome.py
const IMPORT = `@import url("${STYLE}");`;
const DARK = ['Settings', 'gtk-application-prefer-dark-theme'];
const BEFORE = /^\/\* before: (.*) \*\//;

const folder = version => Gio.File.new_for_path(GLib.build_filenamev([GLib.get_user_config_dir(), `gtk-${version}.0`]));

function read(file) {
    try {
        return new TextDecoder().decode(file.load_contents(null)[1]);
    } catch (error) {
        if (error.matches(Gio.IOErrorEnum, Gio.IOErrorEnum.NOT_FOUND))
            return '';
        throw error;
    }
}

function write(file, text) {
    file.replace_contents(new TextEncoder().encode(text), null, false, Gio.FileCreateFlags.NONE, null);
}

const imports = text => text.split('\n').some(line => line.trim() === IMPORT);
const dressed = version => imports(read(folder(version).get_child('gtk.css'))) && folder(version).get_child(STYLE).query_exists(null);

export const appsDressed = () => dressed(4);

function dress(version, on, css) {
    const main = folder(version).get_child('gtk.css');
    const style = folder(version).get_child(STYLE);
    const text = read(main);
    if (on) {
        GLib.mkdir_with_parents(folder(version).get_path(), 0o755);
        write(style, css);
        if (!imports(text))
            write(main, `${IMPORT}\n${text}`); // imports only count at the top
        return;
    }
    if (imports(text)) {
        const kept = text.split('\n').filter(line => line.trim() !== IMPORT).join('\n');
        if (kept.trim())
            write(main, kept);
        else
            main.delete(null);
    }
    if (style.query_exists(null))
        style.delete(null);
}

/** GTK 3 doesn't know the dark style of GNOME, it has its own switch. Returns the value before, '-' if there was none. */
function darken(value) {
    const file = folder(3).get_child('settings.ini');
    const ini = new GLib.KeyFile();
    const text = read(file);
    if (text)
        ini.load_from_bytes(new TextEncoder().encode(text), GLib.KeyFileFlags.KEEP_COMMENTS);
    let before = '-';
    try {
        before = ini.get_value(...DARK);
    } catch { // not set
    }
    if (value !== '-')
        ini.set_value(...DARK, value);
    else if (before !== '-')
        ini.remove_key(...DARK);
    const [left] = ini.to_data();
    if (left.trim() && left.trim() !== '[Settings]')
        write(file, left);
    else if (file.query_exists(null))
        file.delete(null);
    return before;
}

/** GTK 3 has no light and dark variant of a user's style, so it only gets one while the dark style is on. */
export function dressClassic(path) {
    const system = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'});
    const on = appsDressed() && system.get_string('color-scheme') === 'prefer-dark';
    const style = read(folder(3).get_child(STYLE));
    if (!on && !style)
        return;
    let [, before] = BEFORE.exec(style) ?? [];
    const css = read(Gio.File.new_for_path(`${path}/look/classic.css`));
    if (on && before !== undefined && style === `/* before: ${before} */\n${css}`)
        return;
    if (on)
        GLib.mkdir_with_parents(folder(3).get_path(), 0o755);
    if (on)
        before ??= darken('1');
    else if (before !== undefined)
        darken(before);
    dress(3, on, `/* before: ${before} */\n${css}`);
}

/** Throws a Gio.IOErrorEnum if a file can't be changed. */
export function dressApps(on, path) {
    dress(4, on, on ? read(Gio.File.new_for_path(`${path}/look/apps.css`)) : '');
    dressClassic(path);
}
