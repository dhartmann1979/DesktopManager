# Testumgebung für KDE Plasma: docker build -t plasma tools/plasma
FROM ubuntu:26.10
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    plasma-desktop plasma-workspace kwin-wayland systemsettings breeze breeze-icon-theme xvfb kscreen libkscreen-bin libxcb-cursor0 dolphin kate kcalc \
    dbus libgl1-mesa-dri python3-gi python3-dbus gir1.2-glib-2.0 pipewire wireplumber qml6-module-org-kde-kirigami \
    python3-pyqt6 python3-pyqt6.qtquick python3-pyqt6.qtqml python3-pyqt6.qtsvg qt6-wayland \
    qml6-module-qtquick qml6-module-qtquick-controls qml6-module-qtquick-shapes qml6-module-qtquick-effects \
    qml6-module-qtquick-layouts qml6-module-qtquick-window fonts-noto-core kwin-style-aurorae kwin-style-breeze qml6-module-org-kde-desktop qml6-module-org-kde-kirigami \
    locales language-pack-de language-pack-kde-de && locale-gen de_DE.UTF-8
