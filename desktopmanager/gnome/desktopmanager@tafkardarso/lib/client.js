// Connection to the running DesktopManager app. Used by the shell and by the settings window.
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

const NAME = 'de.tafkardarso.DesktopManager';
const PATH = '/de/tafkardarso/DesktopManager';
const INTERFACE = `${NAME}1`;

export class Client {
    /**
     * @param {Function} changed called with the list of devices and the ids to show in the panel, or null while the app is not running
     * @param {boolean} panel levels are visible in the panel, so the app takes away its own tray icons
     */
    constructor(changed, panel = false) {
        this._changed = changed;
        this._panel = panel;
        this._cancellable = new Gio.Cancellable();
        this._subscription = Gio.DBus.session.signal_subscribe(
            NAME, INTERFACE, 'StateChanged', PATH, null, Gio.DBusSignalFlags.NONE,
            (_bus, _sender, _path, _interface, _signal, parameters) => this._take(parameters));
        this._watch = Gio.bus_watch_name(Gio.BusType.SESSION, NAME, Gio.BusNameWatcherFlags.NONE,
            () => {
                if (this._panel)
                    this._call('SetPanel', new GLib.Variant('(sb)', ['gnome', true]));
                this._call('GetState', null, reply => this._take(reply));
            },
            () => this._changed(null));
    }

    destroy() {
        this._cancellable.cancel();
        if (this._panel) { // the last word, so not with the cancelled one
            Gio.DBus.session.call(NAME, PATH, INTERFACE, 'SetPanel', new GLib.Variant('(sb)', ['gnome', false]), null,
                Gio.DBusCallFlags.NO_AUTO_START, -1, null, null);
        }
        Gio.bus_unwatch_name(this._watch);
        Gio.DBus.session.signal_unsubscribe(this._subscription);
        this._changed = () => {};
    }

    setStage(id, stage) {
        this._call('SetStage', new GLib.Variant('(si)', [id, stage]));
    }

    setBrightness(id, value, live) {
        this._call('SetBrightness', new GLib.Variant('(sib)', [id, Math.round(value), live]));
    }

    setLight(id, on) {
        this._call('SetLight', new GLib.Variant('(sb)', [id, on]));
    }

    open(id = '') {
        this._call('Open', new GLib.Variant('(s)', [id]));
    }

    quit() {
        this._call('Quit', null);
    }

    _take(parameters) {
        const [text] = parameters.deepUnpack();
        const {devices, panel} = JSON.parse(text);
        this._changed(devices, panel);
    }

    _call(method, parameters, done = null) {
        Gio.DBus.session.call(NAME, PATH, INTERFACE, method, parameters, null,
            Gio.DBusCallFlags.NO_AUTO_START, 5000, this._cancellable, (bus, result) => {
                try {
                    const reply = bus.call_finish(result);
                    done?.(reply);
                } catch (error) {
                    if (!error.matches?.(Gio.IOErrorEnum, Gio.IOErrorEnum.CANCELLED))
                        console.warn(`DesktopManager: ${method}: ${error.message}`);
                }
            });
    }
}
