// Battery levels in the top bar and the device menu in the quick settings.
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GObject from 'gi://GObject';
import Pango from 'gi://Pango';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import {QuickMenuToggle, SystemIndicator} from 'resource:///org/gnome/shell/ui/quickSettings.js';
import {Slider} from 'resource:///org/gnome/shell/ui/slider.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

import * as Words from './words.js';

const LEVELS = ['ok', 'low', 'critical', 'charging'];
const BAR_WIDTH = 46;

function paintLevel(actor, level) {
    for (const name of LEVELS)
        actor.remove_style_class_name(`dm-${name}`);
    if (level)
        actor.add_style_class_name(`dm-${level}`);
}

/** One device: battery in the header, its quick controls in the submenu. */
const DeviceItem = GObject.registerClass(
class DeviceItem extends PopupMenu.PopupSubMenuMenuItem {
    _init(device, client, translate) {
        super._init(device.name, true);
        this._client = client;
        this._translate = translate;
        this.shape = DeviceItem.shapeOf(device);
        this._id = device.id;
        const _ = translate.gettext;

        this.icon.icon_name = Words.iconName(device);
        this.label.clutter_text.ellipsize = Pango.EllipsizeMode.END;

        this._percent = new St.Label({style_class: 'dm-percent', y_align: Clutter.ActorAlign.CENTER});
        this._fill = new St.Widget({style_class: 'dm-bar-fill'});
        this._bar = new St.Widget({style_class: 'dm-bar', y_align: Clutter.ActorAlign.CENTER, width: BAR_WIDTH});
        this._bar.add_child(this._fill);
        const place = this.get_children().indexOf(this._triangleBin);
        this.insert_child_at_index(this._bar, place);
        this.insert_child_at_index(this._percent, place + 1);

        this._state = new PopupMenu.PopupMenuItem('', {reactive: false, can_focus: false, style_class: 'dm-state'});
        this.menu.addMenuItem(this._state);
        if (device.stages.length > 1)
            this._addStages(device);
        if (device.light !== null) {
            this._light = new PopupMenu.PopupSwitchMenuItem(_('Lighting'), device.light);
            this._light.connect('toggled', (_item, on) => this._client.setLight(this._id, on));
            this.menu.addMenuItem(this._light);
        }
        if (device.brightness)
            this._addBrightness(device);
        this.menu.addAction(_('Open in DesktopManager'), () => this._client.open(this._id));
        this.update(device);
    }

    /** As long as this stays the same, update() is enough and nothing moves under the pointer. */
    static shapeOf(device) {
        return JSON.stringify([device.name, device.kind, device.stages, device.light === null, device.brightness?.max]);
    }

    _addStages(device) {
        const item = new PopupMenu.PopupBaseMenuItem({activate: false, reactive: false, can_focus: false});
        const box = new St.BoxLayout({style_class: 'dm-stages', x_expand: true});
        this._stages = device.stages.map((dpi, index) => {
            const button = new St.Button({
                style_class: 'dm-stage', label: `${dpi}`, x_expand: true, can_focus: true, toggle_mode: false,
                accessible_name: `${dpi} DPI`,
            });
            button.connect('clicked', () => this._client.setStage(this._id, index));
            box.add_child(button);
            return button;
        });
        item.add_child(box);
        this.menu.addMenuItem(item);
    }

    _addBrightness(device) {
        const item = new PopupMenu.PopupBaseMenuItem({activate: false});
        item.add_child(new St.Icon({icon_name: 'display-brightness-symbolic', style_class: 'popup-menu-icon'}));
        this._slider = new Slider(0);
        this._slider.accessible_name = this._translate.gettext('Brightness');
        this._sliderChanged = this._slider.connect('notify::value', () => this._sendBrightness(true));
        this._slider.connect('drag-begin', () => (this._dragging = true));
        this._slider.connect('drag-end', () => {
            this._dragging = false;
            this._sendBrightness(false);
        });
        this._limits = device.brightness;
        item.add_child(this._slider);
        item.connect('key-press-event', (_item, event) => this._slider.emit('key-press-event', event));
        this.menu.addMenuItem(item);
    }

    _sendBrightness(live) {
        const {min, max} = this._limits;
        this._client.setBrightness(this._id, min + this._slider.value * (max - min), live);
    }

    update(device) {
        const level = Words.level(device);
        const known = device.battery !== null;
        const text = Words.state(device, this._translate);
        this._bar.visible = this._percent.visible = known;
        if (known) {
            this._percent.text = device.battery.level ?? `${device.battery.percent} %`;
            this._fill.width = Math.max(4, Math.round(BAR_WIDTH * device.battery.percent / 100));
            paintLevel(this._fill, level);
            paintLevel(this._percent, level);
        }
        this.icon.opacity = this.label.opacity = device.online ? 255 : 150;
        this._state.label.text = [text, Words.link(device, this._translate)].filter(t => t).join(' · ');
        this.label_actor = this.label;
        this.accessible_name = [device.name, known ? this._percent.text : '', text].filter(t => t).join(', ');
        this._stages?.forEach((button, index) => {
            if (index === device.stage)
                button.add_style_pseudo_class('checked');
            else
                button.remove_style_pseudo_class('checked');
        });
        this._light?.setToggleState(device.light);
        if (this._slider && !this._dragging) {
            this._limits = device.brightness;
            const {value, min, max} = device.brightness;
            this._slider.block_signal_handler(this._sliderChanged);
            this._slider.value = (value - min) / (max - min);
            this._slider.unblock_signal_handler(this._sliderChanged);
        }
    }
});

const DevicesToggle = GObject.registerClass(
class DevicesToggle extends QuickMenuToggle {
    _init(extension, client, translate) {
        const _ = translate.gettext;
        super._init({title: _('Devices'), menuButtonAccessibleName: _('Open device menu')});
        this.gicon = Gio.icon_new_for_string(`${extension.path}/icons/desktopmanager-symbolic.svg`);
        this._client = client;
        this._translate = translate;
        this._items = new Map();

        this.menu.setHeader(this.gicon, 'DesktopManager');
        this._section = new PopupMenu.PopupMenuSection();
        this.menu.addMenuItem(this._section);
        // Many devices would push the menu off the screen
        const {box} = this.menu;
        const place = box.get_children().indexOf(this._section.actor);
        box.remove_child(this._section.actor);
        this._scroll = new St.ScrollView({
            child: this._section.actor, hscrollbar_policy: St.PolicyType.NEVER, vscrollbar_policy: St.PolicyType.AUTOMATIC,
            overlay_scrollbars: true, style_class: 'dm-list',
        });
        this._scroll._delegate = this._section;
        box.insert_child_at_index(this._scroll, place);
        this.menu.connect('open-state-changed', (_menu, open) => {
            if (open)
                this._limitHeight();
        });
        this._empty = new PopupMenu.PopupMenuItem('', {reactive: false, can_focus: false});
        this.menu.addMenuItem(this._empty);
        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        this._start = this.menu.addAction('', () => this._open());
        this.menu.addAction(_('Extension Settings'), () => {
            Main.panel.closeQuickSettings();
            extension.openPreferences();
        });
        this._quit = this.menu.addAction(_('Quit DesktopManager'), () => this._client.quit());
        this.connect('clicked', () => this.menu.open());
        this.update(null);
    }

    _open() {
        Main.panel.closeQuickSettings();
        if (this._running)
            this._client.open();
        else
            Shell.AppSystem.get_default().lookup_app('desktopmanager.desktop')?.activate();
    }

    _limitHeight() {
        const {scaleFactor} = St.ThemeContext.get_for_stage(global.stage);
        const room = Main.layoutManager.getWorkAreaForMonitor(Main.layoutManager.primaryIndex).height / scaleFactor;
        this._scroll.style = `max-height: ${Math.round(room * 0.42)}px;`;
    }

    update(devices) {
        const _ = this._translate.gettext;
        this._running = devices !== null;
        this.checked = this._running;
        devices ??= [];
        const present = new Set(devices.map(d => d.id));
        for (const [id, item] of this._items) {
            if (!present.has(id)) {
                item.destroy();
                this._items.delete(id);
            }
        }
        devices.forEach((device, index) => {
            let item = this._items.get(device.id);
            if (item && item.shape !== DeviceItem.shapeOf(device)) {
                item.destroy();
                item = null;
            }
            if (item) {
                item.update(device);
            } else {
                item = new DeviceItem(device, this._client, this._translate);
                this._items.set(device.id, item);
                this._section.addMenuItem(item, index);
            }
        });
        const low = Words.lowest(devices);
        this.subtitle = low ? `${low.battery.level ?? `${low.battery.percent} %`} · ${low.name}` : null;
        this._quit.visible = this._running;
        this._empty.visible = devices.length === 0;
        this._empty.label.text = this._running ? _('No device found') : _('DesktopManager is not running');
        this._start.label.text = this._running ? _('Open DesktopManager') : _('Start DesktopManager');
    }
});

export const Indicator = GObject.registerClass(
class Indicator extends SystemIndicator {
    _init(extension, client, translate) {
        super._init();
        this._gicon = Gio.icon_new_for_string(`${extension.path}/icons/desktopmanager-symbolic.svg`);
        this._devices = null;
        this._panel = [];
        this._shown = '';
        this.add_style_class_name('dm-indicator');
        this.toggle = new DevicesToggle(extension, client, translate);
        this.quickSettingsItems.push(this.toggle);
        this.connect('destroy', () => this.quickSettingsItems.forEach(item => item.destroy()));
        this._draw();
    }

    /** @param {string[]} panel ids of the devices to show, from left to right; chosen in the settings of the app */
    update(devices, panel = []) {
        this._devices = devices;
        this._panel = panel;
        this.toggle.update(devices);
        this._draw();
    }

    _draw() {
        const devices = this._panel.map(id => this._devices?.find(d => d.id === id)).filter(d => d?.battery);
        const wanted = JSON.stringify([this._devices !== null, devices.map(d => [d.kind, d.battery, d.online])]);
        if (wanted === this._shown)
            return;
        this._shown = wanted;
        this.destroy_all_children();
        if (!devices.length && this._devices !== null)
            this.add_child(new St.Icon({gicon: this._gicon, style_class: 'system-status-icon'}));
        for (const device of devices) {
            const icon = new St.Icon({icon_name: Words.iconName(device), style_class: 'system-status-icon'});
            const label = new St.Label({text: device.battery.level ?? `${device.battery.percent} %`, y_align: Clutter.ActorAlign.CENTER, style_class: 'dm-panel-percent'});
            paintLevel(label, Words.level(device));
            icon.opacity = label.opacity = device.online ? 255 : 150;
            this.add_child(icon);
            this.add_child(label);
        }
        this.visible = this.get_n_children() > 0;
    }
});
