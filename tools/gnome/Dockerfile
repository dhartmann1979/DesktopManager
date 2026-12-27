# Testumgebung für die GNOME-Erweiterung: docker build -t gnome51 tools/gnome
FROM ubuntu:26.10
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    gnome-shell mutter-dev-bin gnome-shell-extension-prefs gnome-backgrounds nautilus gnome-text-editor gnome-calculator adwaita-icon-theme qt6-gtk-platformtheme gir1.2-gtk-3.0 xdg-desktop-portal xdg-desktop-portal-gnome xdg-desktop-portal-gtk \
    dbus gjs libglib2.0-bin libgl1-mesa-dri python3-gi pipewire wireplumber \
    python3-pyqt6 python3-pyqt6.qtquick python3-pyqt6.qtqml python3-pyqt6.qtsvg qt6-wayland \
    qml6-module-qtquick qml6-module-qtquick-controls qml6-module-qtquick-shapes qml6-module-qtquick-effects \
    qml6-module-qtquick-layouts qml6-module-qtquick-window \
    locales language-pack-de language-pack-gnome-de && locale-gen de_DE.UTF-8
