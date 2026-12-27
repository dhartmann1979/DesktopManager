// Tafkardarso look for GTK 4 apps: one own file plus one import line in the user's gtk.css.
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

const STYLE = 'desktopmanager-tafkardarso.css'; // same names as in desktopmanager/gnome.py
const IMPORT = `@import url("${STYLE}");`;

const folder = () => Gio.File.new_for_path(GLib.build_filenamev([GLib.get_user_config_dir(), 'gtk-4.0']));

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

export function appsDressed() {
    return imports(read(folder().get_child('gtk.css'))) && folder().get_child(STYLE).query_exists(null);
}

/** Throws a Gio.IOErrorEnum if a file can't be changed. */
export function dressApps(on, path) {
    const main = folder().get_child('gtk.css');
    const style = folder().get_child(STYLE);
    const text = read(main);
    if (on) {
        GLib.mkdir_with_parents(folder().get_path(), 0o755);
        write(style, read(Gio.File.new_for_path(`${path}/look/apps.css`)));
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
