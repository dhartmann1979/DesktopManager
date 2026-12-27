// Icons and wording for devices, shared by the shell and the settings window.

const ICONS = {
    mouse: 'input-mouse-symbolic',
    keyboard: 'input-keyboard-symbolic',
    keypad: 'input-dialpad-symbolic',
    headset: 'audio-headset-symbolic',
    touchpad: 'input-touchpad-symbolic',
    tablet: 'input-tablet-symbolic',
};

export function iconName(device) {
    return ICONS[device.kind] ?? 'preferences-desktop-peripherals-symbolic';
}

/** ok, low, critical or charging; empty without a battery */
export function level(device) {
    const {battery} = device;
    if (!battery)
        return '';
    if (battery.charging)
        return 'charging';
    return battery.percent <= 15 ? 'critical' : battery.percent <= 30 ? 'low' : 'ok';
}

export function lowest(devices) {
    return devices.filter(d => d.battery).sort((a, b) => a.battery.percent - b.battery.percent)[0] ?? null;
}

/** @param {object} _ translation functions {gettext, ngettext} */
export function state(device, {gettext: _, ngettext}) {
    const {battery} = device;
    if (!device.access && !battery)
        return _('No access');
    if (!battery) {
        if (device.link === 'cable')
            return device.online ? _('On cable') : _('Disconnected');
        return device.online ? _('Battery level unknown') : _('Asleep or off');
    }
    if (battery.full && battery.charging)
        return _('Fully charged');
    if (battery.charging)
        return _('Charging');
    if (!device.online)
        return _('Asleep');
    if (!device.hours_left)
        return '';
    const days = Math.round(device.hours_left / 24);
    const hours = Math.max(1, Math.round(device.hours_left));
    return device.hours_left >= 48
        ? ngettext('About %d day left', 'About %d days left', days).format(days)
        : ngettext('About %d hour left', 'About %d hours left', hours).format(hours);
}

export function link(device, {gettext: _}) {
    return {cable: _('USB cable'), radio: _('Wireless'), bluetooth: _('Bluetooth')}[device.link] ?? '';
}
