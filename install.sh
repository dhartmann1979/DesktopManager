#!/bin/sh
# Installiert RapooDesktop für den angemeldeten Benutzer. Entfernen: ./install.sh --uninstall
set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
data=${XDG_DATA_HOME:-$HOME/.local/share}
app=$data/rapoodesktop
launcher=$HOME/.local/bin/rapoodesktop
desktop=$data/applications/rapoodesktop.desktop
icon=$data/icons/hicolor/scalable/apps/rapoodesktop.svg

if [ "${1:-}" = "--uninstall" ]; then
    rm -rf "$app/rapoodesktop"
    rmdir "$app" 2>/dev/null || true
    rm -f "$launcher" "$desktop" "$icon" "${XDG_CONFIG_HOME:-$HOME/.config}/autostart/rapoodesktop.desktop"
    echo "RapooDesktop ist entfernt. Deine Einstellungen liegen noch in ~/.config/rapoodesktop."
    echo "Die udev-Regeln entfernst du mit: sudo rm -f /etc/udev/rules.d/70-rapoodesktop*.rules"
    exit 0
fi

if [ "$(id -u)" = 0 ]; then
    echo "Bitte ohne sudo ausführen. Die App gehört in dein Benutzerkonto." >&2
    exit 1
fi

if ! (cd "$here" && python3 -c 'import rapoodesktop.qt') 2>/dev/null; then
    echo "Es fehlt PyQt6 (oder PySide6) mit Qt Quick. Installiere zuerst:" >&2
    if command -v pacman >/dev/null; then
        echo "  sudo pacman -S --needed python-pyqt6 qt6-declarative qt6-svg" >&2
    elif command -v dnf >/dev/null; then
        echo "  sudo dnf install python3-pyqt6 qt6-qtdeclarative qt6-qtsvg" >&2
    else
        echo "  die Pakete für PyQt6, Qt Quick, Qt Quick Controls und Qt SVG deiner Distribution" >&2
    fi
    exit 1
fi

rm -rf "$app/rapoodesktop"
mkdir -p "$app" "$(dirname "$launcher")" "$(dirname "$desktop")" "$(dirname "$icon")"
cp -r "$here/rapoodesktop" "$app/"
find "$app" -name __pycache__ -type d -prune -exec rm -rf {} +
cat >"$launcher" <<EOF
#!/bin/sh
PYTHONPATH="$app\${PYTHONPATH:+:\$PYTHONPATH}" exec python3 -m rapoodesktop "\$@"
EOF
chmod 755 "$launcher"
sed "s|^Exec=.*|Exec=\"$launcher\"|" "$here/packaging/rapoodesktop.desktop" >"$desktop"
cp "$here/rapoodesktop/assets/rapoodesktop.svg" "$icon"
command -v update-desktop-database >/dev/null && update-desktop-database "$data/applications" 2>/dev/null || true

echo "Fertig. RapooDesktop steht im Anwendungsmenü."
echo "Fehlt der Zugriff auf ein Gerät, richtet ihn die App per Knopfdruck ein."
