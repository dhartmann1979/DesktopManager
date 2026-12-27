// Settings of GNOME itself that belong to the look. What was there before is kept in the key 'before' and comes back.
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

const INTERFACE = 'org.gnome.desktop.interface';
const FONT = 'IBM Plex Sans';
export const FONTS = [[INTERFACE, 'font-name'], [INTERFACE, 'document-font-name'], ['org.gnome.desktop.wm.preferences', 'titlebar-font']];
export const SCHEME = [INTERFACE, 'color-scheme'];

/** @param {Gio.Settings} own settings of the extension */
export function replace(own, [schema, key], value) {
    const system = new Gio.Settings({schema_id: schema});
    if (system.get_string(key) === value)
        return;
    const before = own.get_value('before').deepUnpack();
    before[`${schema} ${key}`] ??= system.get_user_value(key)?.print(false) ?? ''; // empty: the default of the system
    own.set_value('before', new GLib.Variant('a{ss}', before));
    system.set_string(key, value);
}

/** Takes back what replace() has set, unless it has been changed by hand since: ``ours`` tells by the value now. */
export function restore(own, [schema, key], ours) {
    const before = own.get_value('before').deepUnpack();
    const name = `${schema} ${key}`;
    if (!(name in before))
        return;
    const system = new Gio.Settings({schema_id: schema});
    if (ours(system.get_string(key))) {
        if (before[name])
            system.set_value(key, GLib.Variant.parse(null, before[name], null, null));
        else
            system.reset(key);
    }
    delete before[name];
    own.set_value('before', new GLib.Variant('a{ss}', before));
}

const isOurs = value => value.startsWith(FONT);
export const fontsOn = () => FONTS.every(([schema, key]) => isOurs(new Gio.Settings({schema_id: schema}).get_string(key)));

/** The font of the app for the whole desktop, in the size that is set now. */
export function setFonts(own, on) {
    for (const place of FONTS) {
        const [schema, key] = place;
        const size = /[\d.]+$/.exec(new Gio.Settings({schema_id: schema}).get_string(key))?.[0] ?? '11';
        if (on)
            replace(own, place, `${FONT} ${key === 'titlebar-font' ? 'Bold ' : ''}${size}`);
        else
            restore(own, place, isOurs);
    }
}
