import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import St from 'gi://St';

import {Extension, gettext, ngettext} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

import {Client} from './lib/client.js';
import {pixelScale, WindowFrames} from './lib/frames.js';
import {Indicator} from './lib/indicator.js';

export default class DesktopManagerExtension extends Extension {
    enable() {
        this._settings = this.getSettings();
        this._sheets = [];
        this._client = new Client(devices => this._indicator?.update(devices));
        this._indicator = new Indicator(this, this._client, this._settings, {gettext, ngettext});
        Main.panel.statusArea.quickSettings.addExternalIndicator(this._indicator);

        this._settings.connectObject(
            'changed::shell-look', () => this._dress(),
            'changed::window-frames', () => this._frameWindows(), this);
        // Switching between light, dark and high contrast loads a new theme without our style sheet
        St.ThemeContext.get_for_stage(global.stage).connectObject('changed', () => this._dress(), this);
        Main.layoutManager.connectObject('monitors-changed', () => this._frameWindows(), this);
        this._frameWindows();
    }

    disable() {
        St.ThemeContext.get_for_stage(global.stage).disconnectObject(this);
        Main.layoutManager.disconnectObject(this);
        this._settings.disconnectObject(this);
        this._undress();
        this._frames?.destroy();
        this._frames = null;
        this._indicator.destroy();
        this._indicator = null;
        this._client.destroy();
        this._client = null;
        this._settings = null;
    }

    /** Lays the Tafkardarso style sheets over the theme of the shell, or takes them away. */
    _dress() {
        if (this._dressing)
            return; // loading a style sheet makes the context emit 'changed' again
        const theme = St.ThemeContext.get_for_stage(global.stage).get_theme();
        const size = `${pixelScale()}x`;
        const wanted = [];
        if (this._settings.get_boolean('shell-look'))
            wanted.push('shell.css', `${size}/shell.css`);
        if (this._settings.get_boolean('window-frames'))
            wanted.push(`${size}/frames.css`);
        if (this._theme === theme && `${this._sheets.map(s => s.name)}` === `${wanted}`)
            return;

        this._dressing = true;
        this._undress();
        this._theme = theme;
        this._sheets = wanted.map(name => ({name, file: this._absolute(name)}));
        for (const {file} of this._sheets)
            theme.load_stylesheet(file);
        this._dressing = false;
    }

    /**
     * Copy of a style sheet with full addresses of its pictures. St resolves relative ones only when it draws, and
     * aborts the whole shell if the style sheet has been unloaded by then.
     */
    _absolute(name) {
        const source = Gio.File.new_for_path(`${this.path}/look/${name}`);
        const text = new TextDecoder().decode(source.load_contents(null)[1])
            .replaceAll('url("', `url("${source.get_parent().get_uri()}/`);
        const folder = GLib.build_filenamev([GLib.get_user_cache_dir(), 'desktopmanager-gnome']);
        GLib.mkdir_with_parents(folder, 0o755);
        const copy = Gio.File.new_for_path(`${folder}/${name.replace('/', '-')}`);
        copy.replace_contents(new TextEncoder().encode(text), null, false, Gio.FileCreateFlags.NONE, null);
        return copy;
    }

    _undress() {
        for (const {file} of this._sheets)
            this._theme.unload_stylesheet(file);
        this._theme = null;
        this._sheets = [];
    }

    _frameWindows() {
        this._dress();
        const wanted = this._settings.get_boolean('window-frames');
        if (wanted && !this._frames) {
            this._frames = new WindowFrames();
        } else if (wanted) {
            this._frames.replaceAll();
        } else {
            this._frames?.destroy();
            this._frames = null;
        }
    }
}
