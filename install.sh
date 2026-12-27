#!/bin/sh
# Installiert DesktopManager für den angemeldeten Benutzer. Entfernen: ./install.sh --uninstall
set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
data=${XDG_DATA_HOME:-$HOME/.local/share}
app=$data/desktopmanager
launcher=$HOME/.local/bin/desktopmanager
desktop=$data/applications/desktopmanager.desktop
icons=$data/icons/hicolor
config=${XDG_CONFIG_HOME:-$HOME/.config}

# Bis Dezember 2026 hieß die App RapooDesktop
remove_old() {
    rm -rf "$data/rapoodesktop/rapoodesktop"
    rmdir "$data/rapoodesktop" 2>/dev/null || true
    rm -f "$HOME/.local/bin/rapoodesktop" "$data/applications/rapoodesktop.desktop" \
        "$data/icons/hicolor/scalable/apps/rapoodesktop.svg"
}

if [ "${1:-}" = "--uninstall" ]; then
    remove_old
    # Widget, Erweiterung und Design. Ein noch gewähltes Design bleibt liegen, die Meldung dazu kommt von der App
    [ ! -d "$app/desktopmanager" ] || (cd "$app" && python3 -m desktopmanager ausbauen) || true
    rm -f "$config/autostart/rapoodesktop.desktop"
    rm -f "$launcher" "$desktop" "$icons"/*/apps/desktopmanager.png "$icons/scalable/apps/desktopmanager.svg" \
        "$icons/symbolic/apps/desktopmanager-symbolic.svg" "$config/autostart/desktopmanager.desktop"
    if ! rm -rf "$app/desktopmanager" "$app/update" "$app/vorher" "$app/frisch" "$app/gesperrt" "$app"/neu* 2>/dev/null; then
        echo "Einige Dateien gehören root. Entferne sie mit: sudo rm -rf \"$app\"" >&2
        exit 1
    fi
    rmdir "$app" 2>/dev/null || true
    rm -rf "${XDG_CACHE_HOME:-$HOME/.cache}/DesktopManager"  # übersetzte Oberfläche von Qt
    echo "DesktopManager ist entfernt. Deine Einstellungen liegen noch in $config/desktopmanager, der Akkuverlauf in ${XDG_STATE_HOME:-$HOME/.local/state}/desktopmanager."
    echo "Die udev-Regeln entfernst du mit: sudo rm -f /etc/udev/rules.d/70-desktopmanager*.rules"
    exit 0
fi

if [ "$(id -u)" = 0 ]; then
    echo "Bitte ohne sudo ausführen. Die App gehört in dein Benutzerkonto." >&2
    exit 1
fi

if ! (cd "$here" && python3 -c 'import desktopmanager.qt') 2>/dev/null; then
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

mkdir -p "$app" "$(dirname "$launcher")" "$(dirname "$desktop")" "$icons"
rm -rf "$app"/neu* "$app/frisch" "$app/gesperrt" 2>/dev/null || true
# Erst vollständig kopieren, dann tauschen. Bricht etwas ab, kommt die alte App zurück.
new=$(mktemp -d "$app/neu.XXXXXX")
restore() {
    [ -e "$app/desktopmanager" ] || [ ! -e "$new/alt" ] || mv "$new/alt" "$app/desktopmanager"
    rm -rf "$new" 2>/dev/null || true
}
trap restore EXIT
trap 'exit 1' HUP INT TERM
cp -r "$here/desktopmanager" "$new/"
find "$new" -name __pycache__ -type d -prune -exec rm -rf {} +
[ ! -e "$app/desktopmanager" ] || mv "$app/desktopmanager" "$new/alt"
mv "$new/desktopmanager" "$app/"
cat >"$launcher" <<EOF
#!/bin/sh
# Python sucht zuerst im aktuellen Ordner. Dort darf keine andere Kopie der App dazwischenkommen.
cd "$app" && exec python3 -m desktopmanager "\$@"
EOF
chmod 755 "$launcher"
sed "s|^Exec=.*|Exec=\"$launcher\"|" "$here/packaging/desktopmanager.desktop" >"$desktop"
cp -r "$here/packaging/icons/hicolor/." "$icons/"
touch "$icons"  # sonst zeigt der Desktop noch das alte Icon aus seinem Zwischenspeicher
command -v update-desktop-database >/dev/null && update-desktop-database "$data/applications" 2>/dev/null || true

remove_old

echo "Fertig. DesktopManager steht im Anwendungsmenü."
echo "Fehlt der Zugriff auf ein Gerät, richtet ihn die App per Knopfdruck ein."
echo "Läuft die App gerade noch, beende sie im Tray und starte sie neu."
case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) echo "Im Terminal startest du sie mit: $launcher" ;;
esac
