# Baut das Programm für Windows: pyinstaller packaging/windows/desktopmanager.spec
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

root = Path(SPECPATH).parents[1]
package = root / "desktopmanager"
keep = [(str(p), str(p.parent.relative_to(root))) for folder in ("data", "assets", "qml", "vendor") for p in (package / folder).rglob("*")
        if p.is_file() and p.suffix not in (".py", ".pyc")]
qt = ["PyQt6.QtQml", "PyQt6.QtQuick", "PyQt6.QtSvg", "PyQt6.QtNetwork", "PyQt6.QtWidgets"]
build = Analysis([str(Path(SPECPATH) / "start.py")], pathex=[str(root)], datas=keep, hiddenimports=qt + collect_submodules("desktopmanager"),
                 excludes=["tkinter", "PySide6", "PyQt6.QtWebEngineCore", "PyQt6.QtMultimedia", "PyQt6.Qt3DCore", "PyQt6.QtPdf", "PyQt6.QtDesigner"])
# Teile von Qt, die mit QML mitkommen und die App nie lädt
heavy = ("qt6webengine", "qt6quick3d", "qt6multimedia", "qt6pdf", "qt6charts", "qt6datavis", "qt6graphs", "qt6location", "qt6virtualkeyboard", "avcodec",
         "avformat", "avutil", "swscale", "swresample", "qt6designer", "qtquick3d/", "qtmultimedia/", "qtwebengine/", "qtcharts/", "qtlocation/", "translations/qtwebengine")
slim = lambda entries: [e for e in entries if not any(part in e[0].replace("\\", "/").lower() for part in heavy)]
build.binaries, build.datas = slim(build.binaries), slim(build.datas)
archive = PYZ(build.pure)
options = [("X utf8", None, "OPTION")]
icon = str(root / "docs/marke/favicon.ico")
window = EXE(archive, build.scripts, options, exclude_binaries=True, name="DesktopManager", icon=icon, console=False)
console = EXE(archive, build.scripts, options, exclude_binaries=True, name="desktopmanager-konsole", icon=icon, console=True)
COLLECT(window, console, build.binaries, build.datas, name="DesktopManager")
