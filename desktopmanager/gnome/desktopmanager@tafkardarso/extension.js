import Gio from 'gi://Gio';
import St from 'gi://St';

import {Extension, gettext, ngettext} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

import {Client} from './lib/client.js';
import {WindowFrames} from './lib/frames.js';
import {Indicator} from './lib/indicator.js';

export default class DesktopManagerExtension extends Extension {
    enable() {
        this._settings = this.getSettings();
        this._client = new Client(devices => this._indicator?.update(devices));
        this._indicator = new Indicator(this, this._client, this._settings, {gettext, ngettext});
        Main.panel.statusArea.quickSettings.addExternalIndicator(this._indicator);

        this._settings.connectObject(
            'changed::shell-look', () => this._dress(),
            'changed::window-frames', () => this._frameWindows(), this);
        // Switching between light, dark and high contrast loads a new theme without our style sheet
        St.ThemeContext.get_for_stage(global.stage).connectObject('changed', () => this._dress(), this);
        this._dress();
        this._frameWindows();
    }

    disable() {
        St.ThemeContext.get_for_stage(global.stage).disconnectObject(this);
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

    /** Lays the Tafkardarso style sheet over the theme of the shell, or takes it away. */
    _dress() {
        const theme = St.ThemeContext.get_for_stage(global.stage).get_theme();
        const wanted = this._settings.get_boolean('shell-look');
        if (wanted && this._dressed !== theme) {
            this._undress();
            this._dressed = theme;
            this._sheet = Gio.File.new_for_path(`${this.path}/look/shell.css`);
            theme.load_stylesheet(this._sheet);
        } else if (!wanted) {
            this._undress();
        }
    }

    _undress() {
        const theme = this._dressed;
        this._dressed = null;
        theme?.unload_stylesheet(this._sheet);
        this._sheet = null;
    }

    _frameWindows() {
        const wanted = this._settings.get_boolean('window-frames');
        if (wanted && !this._frames) {
            this._frames = new WindowFrames();
        } else if (!wanted) {
            this._frames?.destroy();
            this._frames = null;
        }
    }
}
