import Adw from 'gi://Adw';
import Gdk from 'gi://Gdk';
import Gio from 'gi://Gio';
import Gtk from 'gi://Gtk';

import {ExtensionPreferences, gettext as _, ngettext} from 'resource:///org/gnome/Shell/Extensions/js/extensions/prefs.js';

import {appsDressed, dressApps} from './lib/apps.js';
import {Client} from './lib/client.js';
import {fontsOn, replace, restore, SCHEME, setFonts} from './lib/system.js';
import * as Words from './lib/words.js';

const translate = {gettext: _, ngettext};

function clamp(...groups) {
    const page = new Adw.PreferencesPage();
    groups.forEach(group => page.add(group));
    return page;
}

/** Everything about one device. Rows stay in place and only take on new values. */
class DevicePage {
    constructor(device, client) {
        this.shape = DevicePage.shapeOf(device);
        this._busy = false; // values are coming from the device, don't send them back
        const id = device.id;

        this._status = new Adw.ActionRow({title: _('Battery')});
        this._level = new Gtk.LevelBar({min_value: 0, max_value: 100, width_request: 160, valign: Gtk.Align.CENTER});
        // Below these marks the bar warns by colour, like the power panel in Settings
        this._level.add_offset_value('low', 15);
        this._level.add_offset_value('high', 30);
        this._level.add_offset_value('full', 100);
        this._percent = new Gtk.Label({css_classes: ['numeric'], width_chars: 5, xalign: 1});
        this._status.add_suffix(this._level);
        this._status.add_suffix(this._percent);
        const power = new Adw.PreferencesGroup();
        power.add(this._status);

        const quick = new Adw.PreferencesGroup({title: _('Quick Controls')});
        if (device.stages.length > 1) {
            this._stages = new Adw.ToggleGroup({valign: Gtk.Align.CENTER, homogeneous: true});
            device.stages.forEach((dpi, index) => this._stages.add(new Adw.Toggle({name: `${index}`, label: `${dpi}`})));
            this._stages.connect('notify::active', () => this._busy || client.setStage(id, this._stages.active));
            const row = new Adw.PreferencesRow({title: _('DPI Step'), activatable: false});
            const box = new Gtk.Box({
                orientation: Gtk.Orientation.VERTICAL, spacing: 10,
                margin_top: 12, margin_bottom: 12, margin_start: 12, margin_end: 12,
            });
            box.append(new Gtk.Label({label: _('DPI Step'), xalign: 0}));
            box.append(this._stages);
            row.set_child(box);
            quick.add(row);
        }
        if (device.light !== null) {
            this._light = new Adw.SwitchRow({title: _('Lighting'), subtitle: _('Switches back to the previous effect')});
            this._light.connect('notify::active', () => this._busy || client.setLight(id, this._light.active));
            quick.add(this._light);
        }
        if (device.brightness) {
            const {min, max} = device.brightness;
            this._bright = new Gtk.Scale({
                adjustment: new Gtk.Adjustment({lower: min, upper: max, step_increment: (max - min) / 20}),
                width_request: 220, valign: Gtk.Align.CENTER, draw_value: false,
            });
            this._bright.connect('value-changed', () => this._busy || client.setBrightness(id, this._bright.get_value(), false));
            const row = new Adw.ActionRow({title: _('Brightness')});
            row.add_suffix(this._bright);
            quick.add(row);
        }

        const about = new Adw.PreferencesGroup();
        this._link = new Adw.ActionRow({title: _('Connection'), css_classes: ['property']});
        this._firmware = new Adw.ActionRow({title: _('Firmware'), css_classes: ['property']});
        about.add(this._link);
        about.add(this._firmware);
        const more = new Adw.ButtonRow({title: _('All Settings in DesktopManager'), end_icon_name: 'go-next-symbolic'});
        more.connect('activated', () => client.open(id));
        const open = new Adw.PreferencesGroup();
        open.add(more);

        const groups = [power];
        if (this._stages || this._light || this._bright)
            groups.push(quick);
        this.widget = clamp(...groups, about, open);
        this.update(device);
    }

    static shapeOf(device) {
        return JSON.stringify([device.name, device.stages, device.light === null, device.brightness?.min, device.brightness?.max]);
    }

    update(device) {
        this._busy = true;
        const {battery} = device;
        this._level.visible = this._percent.visible = battery !== null;
        this._level.value = battery?.percent ?? 0;
        this._percent.label = battery?.level ?? `${battery?.percent ?? ''} %`;
        this._status.subtitle = Words.state(device, translate);
        this._link.subtitle = Words.link(device, translate) || _('Unknown');
        this._firmware.visible = Boolean(device.firmware);
        this._firmware.subtitle = device.firmware;
        if (this._stages)
            this._stages.active = device.stage;
        if (this._light)
            this._light.active = device.light;
        this._bright?.set_value(device.brightness.value);
        this._busy = false;
    }
}

/** Window laid out like GNOME Settings: list on the left, page on the right. */
class SettingsWindow {
    constructor(window, extension) {
        this._extension = extension;
        this._settings = extension.getSettings();
        this._pages = new Map();
        this._rows = new Map();
        this._devices = new Map();

        this._list = new Gtk.ListBox({css_classes: ['navigation-sidebar']});
        this._stack = new Gtk.Stack({vhomogeneous: false});
        this._view = new Adw.ToastOverlay({child: this._stack});
        this._content = new Adw.NavigationPage({title: 'DesktopManager', child: this._frame(this._view)});
        const sidebar = new Gtk.ScrolledWindow({child: this._list, hscrollbar_policy: Gtk.PolicyType.NEVER});
        this._split = new Adw.NavigationSplitView({
            sidebar: new Adw.NavigationPage({title: 'DesktopManager', child: this._frame(sidebar)}),
            content: this._content, min_sidebar_width: 240, max_sidebar_width: 300,
        });
        this._list.connect('row-selected', (_list, row) => row && this._show(row));
        this._list.connect('row-activated', () => (this._split.show_content = true));

        const narrow = new Adw.Breakpoint({condition: Adw.BreakpointCondition.parse('max-width: 600sp')});
        narrow.add_setter(this._split, 'collapsed', true);
        window.add_breakpoint(narrow);
        window.add(new Adw.PreferencesPage()); // the dialog treats a window without one as an error
        window.set_content(this._split);
        window.set_default_size(920, 660);

        this._add('look', _('Appearance'), 'preferences-desktop-appearance-symbolic', this._lookPage());
        this._add('panel', _('Top Bar'), 'focus-top-bar-symbolic', this._panelPage());
        this._offline = new Adw.StatusPage({
            icon_name: 'input-mouse-symbolic', title: _('DesktopManager is not running'),
            description: _('Start the app to see and change your devices here.'),
        });
        const start = new Gtk.Button({label: _('Start DesktopManager'), halign: Gtk.Align.CENTER, css_classes: ['pill', 'suggested-action']});
        start.connect('clicked', () => Gio.DesktopAppInfo?.new('desktopmanager.desktop')?.launch([], null));
        this._offline.set_child(start);
        this._list.set_header_func((row, before) => {
            const first = before && !before.name.startsWith('own-') && row.name.startsWith('own-');
            row.set_header(first ? new Gtk.Separator() : null);
        });
        this._select('own-look');

        this._client = new Client(devices => this._take(devices));
        window.connect('close-request', () => {
            this._client.destroy();
            return false;
        });
    }

    _frame(child) {
        const view = new Adw.ToolbarView({content: child});
        view.add_top_bar(new Adw.HeaderBar());
        return view;
    }

    _row(name, title, icon) {
        const box = new Gtk.Box({spacing: 12, margin_top: 10, margin_bottom: 10});
        box.append(new Gtk.Image({icon_name: icon}));
        box.append(new Gtk.Label({label: title, xalign: 0, hexpand: true, ellipsize: 3}));
        const suffix = new Gtk.Label({css_classes: ['dimmed', 'numeric', 'caption']});
        box.append(suffix);
        const row = new Gtk.ListBoxRow({name, child: box});
        row.title = title;
        row.suffix = suffix;
        return row;
    }

    _add(name, title, icon, page) {
        const row = this._row(`own-${name}`, title, icon);
        this._stack.add_named(page, row.name);
        this._rows.set(row.name, row);
        this._list.append(row);
    }

    _select(name) {
        this._list.select_row(this._rows.get(name));
    }

    _show(row) {
        this._stack.set_visible_child_name(row.name);
        this._content.title = row.title;
    }

    _take(devices) {
        const first = !this._pages.size && devices?.length;
        const wanted = new Set((devices ?? []).map(d => d.id));
        for (const [id, page] of this._pages) {
            const device = devices?.find(d => d.id === id);
            if (!wanted.has(id) || DevicePage.shapeOf(device) !== page.shape)
                this._drop(id);
        }
        (devices ?? []).forEach((device, index) => {
            if (!this._pages.has(device.id)) {
                const page = new DevicePage(device, this._client);
                this._pages.set(device.id, page);
                this._stack.add_named(page.widget, device.id);
                const row = this._row(device.id, device.name, Words.iconName(device));
                this._rows.set(device.id, row);
                this._list.insert(row, index);
            }
            this._pages.get(device.id).update(device);
            this._rows.get(device.id).suffix.label = device.battery ? device.battery.level ?? `${device.battery.percent} %` : '';
        });
        if (first && !this._chosen)
            this._select(devices[0].id);
        this._chosen = true;
        this._setOffline(devices === null);
        this._list.invalidate_headers();
    }

    _drop(id) {
        const selected = this._list.get_selected_row() === this._rows.get(id);
        this._stack.remove(this._pages.get(id).widget);
        this._list.remove(this._rows.get(id));
        this._pages.delete(id);
        this._rows.delete(id);
        if (selected)
            this._select('own-look');
    }

    _setOffline(offline) {
        const row = this._rows.get('offline');
        if (offline && !row) {
            this._stack.add_named(this._offline, 'offline');
            const added = this._row('offline', _('Devices'), 'input-mouse-symbolic');
            this._rows.set('offline', added);
            this._list.prepend(added);
            this._select('offline');
        } else if (!offline && row) {
            this._list.remove(row);
            this._stack.remove(this._offline);
            this._rows.delete('offline');
            const [id] = this._pages.keys();
            this._select(id ?? 'own-look');
        }
    }

    _lookPage() {
        const banner = new Gtk.Picture({
            file: Gio.File.new_for_path(`${this._extension.path}/look/banner.jpg`),
            content_fit: Gtk.ContentFit.COVER, height_request: 170, css_classes: ['card'], overflow: Gtk.Overflow.HIDDEN,
            accessible_role: Gtk.AccessibleRole.PRESENTATION,
        });
        const head = new Adw.PreferencesGroup();
        head.add(banner);

        const group = new Adw.PreferencesGroup({
            title: _('Tafkardarso Look'),
            description: _('Deep blue surfaces, cut corners and neon edges. Each part can be switched off again at any time.'),
        });
        const shell = new Adw.SwitchRow({title: _('GNOME Shell'), subtitle: _('Top bar, quick settings, calendar, notifications and overview')});
        this._settings.bind('shell-look', shell, 'active', Gio.SettingsBindFlags.DEFAULT);
        const frames = new Adw.SwitchRow({title: _('Window Frames'), subtitle: _('Neon edge around every window, brightest on the active one')});
        this._settings.bind('window-frames', frames, 'active', Gio.SettingsBindFlags.DEFAULT);
        const apps = new Adw.SwitchRow({
            title: _('Window Colors'), subtitle: _('Title bars and contents of GNOME, GTK and Qt apps, from the next time they are opened'), active: appsDressed(),
        });
        const system = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'});
        const isDark = () => system.get_string('color-scheme') === 'prefer-dark';
        apps.connect('notify::active', () => {
            if (apps.active === appsDressed())
                return;
            try {
                if (apps.active)
                    replace(this._settings, SCHEME, 'prefer-dark');
                dressApps(apps.active, this._extension.path);
                if (!apps.active)
                    restore(this._settings, SCHEME, value => value === 'prefer-dark');
            } catch (error) {
                console.warn(`DesktopManager: gtk.css: ${error.message}`);
                this._view.add_toast(new Adw.Toast({title: _('The style file for apps could not be changed')}));
                apps.active = appsDressed();
            }
        });
        const fonts = new Adw.SwitchRow({title: _('Font'), subtitle: _('IBM Plex Sans in menus, windows and title bars, in the size you have set'), active: fontsOn()});
        fonts.connect('notify::active', () => fonts.active !== fontsOn() && setFonts(this._settings, fonts.active));
        for (const row of [shell, frames, apps, fonts])
            group.add(row);

        const dark = new Adw.SwitchRow({title: _('Dark Style'), subtitle: _('Window colors only take on the look in the dark style'), active: isDark()});
        system.connect('changed::color-scheme', () => (dark.active = isDark()));
        dark.connect('notify::active', () => {
            if (dark.active !== isDark())
                system.set_string('color-scheme', dark.active ? 'prefer-dark' : 'default');
        });
        this._system = system; // its signal ends with the object
        const style = new Adw.PreferencesGroup();
        style.add(dark);
        return clamp(head, group, style);
    }

    _panelPage() {
        const group = new Adw.PreferencesGroup({title: _('Battery Levels')});
        const row = new Adw.ActionRow({
            title: _('Symbols in the Top Bar'), subtitle: _('Which devices, how many and in which order is set in DesktopManager under “Symbole in der Leiste”'),
        });
        const button = new Gtk.Button({label: _('Open Settings'), valign: Gtk.Align.CENTER});
        button.connect('clicked', () => this._client.open('settings'));
        row.add_suffix(button);
        row.activatable_widget = button;
        group.add(row);
        return clamp(group);
    }
}

export default class DesktopManagerPreferences extends ExtensionPreferences {
    fillPreferencesWindow(window) {
        Gtk.IconTheme.get_for_display(Gdk.Display.get_default()).add_search_path(`${this.path}/icons`);
        window.settingsWindow = new SettingsWindow(window, this);
    }
}
