#!/bin/sh
# Startet im Container ein echtes Plasma ohne Bildschirm mit App (nachgebaute Geräte), Widget und Design.
# Aufruf: docker run --rm -v "$PWD:/repo:ro" -v /tmp/bilder:/out plasma sh /repo/tools/plasma/probe.sh
export XDG_RUNTIME_DIR=/tmp/run HOME=/tmp/home LANG=de_DE.UTF-8 LANGUAGE=de XDG_CURRENT_DESKTOP=KDE XDG_SESSION_TYPE=wayland KDE_FULL_SESSION=true KDE_SESSION_VERSION=6
export XDG_MENU_PREFIX=plasma- LIBGL_ALWAYS_SOFTWARE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/repo KWIN_WAYLAND_NO_PERMISSION_CHECKS=1 KWIN_SCREENSHOT_NO_PERMISSION_CHECKS=1
export XDG_CONFIG_DIRS="$HOME/.config/kdedefaults:/etc/xdg"  # so setzt es startplasma, dort landet das globale Design
mkdir -p -m 700 "$XDG_RUNTIME_DIR" "$HOME"
mkdir -p /run/dbus && dbus-daemon --system --fork
cp /usr/bin/kwin_wayland /tmp/kwin && mv /tmp/kwin /usr/bin/kwin_wayland  # ohne Sonderrecht, das der Container nicht vergibt
exec dbus-run-session -- python3 "${1:-/repo/tools/plasma/probe.py}"
