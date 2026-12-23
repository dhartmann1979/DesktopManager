"""Macht aus dem Icon-Set der App SVG-Dateien und eine Übersicht: python tools/iconset.py

Die Zeichnungen stehen in desktopmanager/qml/components/icons.js. Hier wird nur daraus gelesen.
"""

import json
import re
import subprocess
import sys
import tempfile
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "desktopmanager/qml/components/icons.js"
OUT = ROOT / "docs/marke/iconset"
LABELS = {
    "home": "Übersicht", "light": "Licht", "gamepad": "Spiele", "gear": "Einstellungen", "download": "Updates", "info": "Info", "mouse": "Maus",
    "keyboard": "Tastatur", "headset": "Headset", "gauge": "Leistung", "target": "Sensor", "sliders": "Funktionen", "bookmark": "Profile",
    "grid": "Tasten", "lock": "Gesperrt", "radio": "Funk", "cable": "Kabel", "levels": "Equalizer", "display": "Display", "bolt": "Laden",
    "drop": "Farbe", "bell": "Warnung", "chip": "Gerät", "refresh": "Neu laden", "gallery": "Vorlagen", "sound": "Ton", "mic": "Mikrofon",
    "dongle": "Empfänger", "moon": "Ruhe", "trash": "Löschen", "clock": "Uhr", "pen": "Malen", "key": "Taste", "touchpad": "Touchpad", "mat": "Mauspad",
}


def icons() -> dict[str, list[str]]:
    text = SOURCE.read_text()
    return json.loads(re.search(r"EDGY = (\{.*\})", text, re.DOTALL)[1])


def drawing(lines: str, area: str, defs: str = "", line: str = "currentColor") -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24" fill="none">{defs}'
            f'<path d="{area}" fill="{line}" fill-opacity=".3"/><path d="{lines}" stroke="{line}" stroke-width="1.8" stroke-miterlimit="10"/></svg>')


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    found = icons()
    if missing := set(found) ^ set(LABELS):
        raise SystemExit(f"LABELS in tools/iconset.py anpassen: {', '.join(sorted(missing))}")
    for old in OUT.glob("*.svg"):
        old.unlink()
    for name, (lines, area) in found.items():
        (OUT / f"{name}.svg").write_text(drawing(lines, area) + "\n")
    neon = ('<defs><linearGradient id="n" gradientUnits="userSpaceOnUse" x1="2" y1="3" x2="22" y2="21"><stop stop-color="#4fd6ff"/><stop offset=".55" stop-color="#5b7cff"/>'
            '<stop offset="1" stop-color="#d04bff"/></linearGradient></defs>')
    tiles = "".join(f"<div>{drawing(*found[name], neon, 'url(#n)')}<span>{escape(label)}</span></div>" for name, label in LABELS.items())
    font = (ROOT / "desktopmanager/assets/fonts/Exo2-700-italic.ttf").as_uri()
    page = f"""<!doctype html><meta charset="utf-8"><style>
@font-face {{ font-family: Exo; src: url("{font}") }}
body {{ margin: 0; width: 1200px; background: radial-gradient(700px 500px at 90% 110%, #14469c 0, transparent 70%), radial-gradient(600px 400px at 0 0, #2a1160 0, transparent 70%), #04051a; font: 15px Exo; color: #c9d6f5 }}
main {{ display: grid; grid-template-columns: repeat(7, 1fr); gap: 14px; padding: 36px }}
div {{ display: grid; justify-items: center; gap: 12px; padding: 22px 0 14px; background: #0a1030cc; border: 1px solid #38c6ff40;
  clip-path: polygon(14px 0, 100% 0, 100% calc(100% - 14px), calc(100% - 14px) 100%, 0 100%, 0 14px) }}
svg {{ width: 56px; height: 56px; filter: drop-shadow(0 0 7px #3f7dff99) }}
</style><main>{tiles}</main>"""
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "seite.html"
        source.write_text(page)
        script = ("const { chromium } = require('playwright');(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1200,height:800},deviceScaleFactor:2});"
                  "await p.goto(process.argv[1]);await p.waitForTimeout(300);await p.locator('body').screenshot({path:process.argv[2]});await b.close()})()")
        subprocess.run(["node", "-e", script, source.as_uri(), str(OUT / "iconset.png")], check=True)
    print(f"{len(found)} Icons in {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    sys.exit(main())
