#!/bin/sh
# Startet im Container eine echte GNOME-Shell ohne Bildschirm mit App (nachgebaute Geräte) und Erweiterung.
# Aufruf: docker run --rm -v "$PWD:/repo:ro" -v /tmp/bilder:/out gnome51 sh /repo/tools/gnome/probe.sh [Python-Datei]
export XDG_RUNTIME_DIR=/tmp/run HOME=/tmp/home LANG=de_DE.UTF-8 XDG_CURRENT_DESKTOP=GNOME XDG_SESSION_TYPE=wayland NO_AT_BRIDGE=1
export GSETTINGS_BACKEND=keyfile LIBGL_ALWAYS_SOFTWARE=1 ADW_DISABLE_PORTAL=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/repo
mkdir -p -m 700 "$XDG_RUNTIME_DIR" "$HOME"
rm -rf /run/systemd/seats /run/systemd/system  # ohne logind nimmt die Shell ihren Ersatz
mkdir -p /run/dbus && dbus-daemon --system --fork
exec dbus-run-session -- python3 "${1:-/repo/tools/gnome/probe.py}"
