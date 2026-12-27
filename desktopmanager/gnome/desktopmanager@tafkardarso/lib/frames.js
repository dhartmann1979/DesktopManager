// Neon frame around every normal window. It is a child of the window's actor, so it moves, minimises and closes with it.
import Meta from 'gi://Meta';
import St from 'gi://St';

const GLOW = 18; // room around the window, same as in look/*/frame.svg
const TYPES = [Meta.WindowType.NORMAL, Meta.WindowType.DIALOG, Meta.WindowType.MODAL_DIALOG];

/** Pixels per point St draws pictures with, 1 to 3. The folders in look/ are made for this. */
export function pixelScale() {
    const scale = global.display.get_monitor_scale(global.display.get_primary_monitor());
    return Math.max(1, Math.min(3, Math.ceil(scale)));
}

export class WindowFrames {
    constructor() {
        this._frames = new Map();
        global.display.connectObject(
            'window-created', (_display, window) => this._add(window),
            'notify::focus-window', () => this._focus(), this);
        for (const actor of global.get_window_actors())
            this._add(actor.meta_window);
    }

    destroy() {
        global.display.disconnectObject(this);
        for (const window of [...this._frames.keys()])
            this._remove(window);
    }

    /** After a change of monitors or scaling */
    replaceAll() {
        for (const window of this._frames.keys())
            this._place(window);
    }

    _add(window) {
        const actor = window.get_compositor_private();
        if (!actor || this._frames.has(window) || !TYPES.includes(window.window_type))
            return;
        const frame = new St.Widget({style_class: 'dm-frame', reactive: false});
        actor.add_child(frame);
        this._frames.set(window, frame);
        window.connectObject(
            'size-changed', () => this._place(window),
            'position-changed', () => this._place(window),
            'notify::maximized-horizontally', () => this._place(window),
            'notify::maximized-vertically', () => this._place(window),
            'notify::wm-class', () => this._place(window),
            'notify::fullscreen', () => this._place(window),
            'unmanaging', () => this._remove(window), this);
        actor.connectObject('notify::size', () => this._place(window), 'destroy', () => this._remove(window), this);
        this._place(window);
        this._focus();
    }

    _remove(window) {
        const frame = this._frames.get(window);
        if (!frame)
            return;
        this._frames.delete(window);
        window.disconnectObject(this);
        window.get_compositor_private()?.disconnectObject(this);
        frame.destroy();
    }

    _place(window) {
        const frame = this._frames.get(window);
        if (!frame)
            return;
        // At a screen edge the glow would lie on the neighbouring window. The app draws the same edge itself, with its
        // shadow inside the window.
        frame.visible = window.get_wm_class() !== 'desktopmanager' && !window.fullscreen && !window.maximized_horizontally && !window.maximized_vertically;
        const outer = window.get_buffer_rect();
        const inner = window.get_frame_rect();
        frame.set_position(inner.x - outer.x - GLOW, inner.y - outer.y - GLOW);
        const scale = pixelScale(); // drawn larger and shrunk again, so that the edge stays sharp
        frame.set_size((inner.width + 2 * GLOW) * scale, (inner.height + 2 * GLOW) * scale);
        frame.set_scale(1 / scale, 1 / scale);
    }

    _focus() {
        const focus = global.display.focus_window;
        for (const [window, frame] of this._frames) {
            if (window === focus || window === focus?.get_transient_for())
                frame.add_style_pseudo_class('focus');
            else
                frame.remove_style_pseudo_class('focus');
        }
    }
}
