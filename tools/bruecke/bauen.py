"""Übersetzt die Windows-Brücken nach desktopmanager/assets/bruecke. Braucht gcc-mingw-w64-x86-64 und gcc-mingw-w64-i686.

Aufruf: python tools/bruecke/bauen.py
"""

import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT))

from desktopmanager.core.games.frame import spots
from desktopmanager.core.keys import boards

LETTERS = {chr(65 + i): 4 + i for i in range(26)}
NUM_ROW, TOP = [0x35, *range(0x1E, 0x28), 0x2D, 0x2E, 0x2A], list(range(0x3A, 0x46))
Q, A, Z = ([LETTERS[c] for c in row] for row in ("QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM"))
CTRL, SHIFT, ALT, GUI, R_CTRL, R_SHIFT, R_ALT, R_GUI = range(0xE0, 0xE8)

# Scancodes, wie LogitechLEDLib.h sie nennt
SCANS = {0x01: 0x29, **dict(zip(range(0x3B, 0x45), TOP)), 0x57: 0x44, 0x58: 0x45, 0x137: 0x46, 0x46: 0x47, 0x145: 0x48, 0x29: 0x35,
         **dict(zip(range(0x02, 0x0F), NUM_ROW[1:])), 0x152: 0x49, 0x147: 0x4A, 0x149: 0x4B, 0x45: 0x53, 0x135: 0x54, 0x37: 0x55, 0x4A: 0x56,
         0x0F: 0x2B, **dict(zip(range(0x10, 0x1C), [*Q, 0x2F, 0x30])), 0x2B: 0x32, 0x153: 0x4C, 0x14F: 0x4D, 0x151: 0x4E,
         0x47: 0x5F, 0x48: 0x60, 0x49: 0x61, 0x4E: 0x57, 0x3A: 0x39, **dict(zip(range(0x1E, 0x29), [*A, 0x33, 0x34])), 0x1C: 0x28,
         0x4B: 0x5C, 0x4C: 0x5D, 0x4D: 0x5E, 0x2A: SHIFT, 0x56: 0x64, **dict(zip(range(0x2C, 0x36), [*Z, 0x36, 0x37, 0x38])), 0x36: R_SHIFT,
         0x148: 0x52, 0x4F: 0x59, 0x50: 0x5A, 0x51: 0x5B, 0x11C: 0x58, 0x1D: CTRL, 0x15B: GUI, 0x38: ALT, 0x39: 0x2C, 0x138: R_ALT,
         0x15C: R_GUI, 0x15D: 0x65, 0x11D: R_CTRL, 0x14B: 0x50, 0x150: 0x51, 0x14D: 0x4F, 0x52: 0x62, 0x53: 0x63}
# Stelle im Bild 21 × 6 mit vier Byte je Taste
BITS = {i * 4: usage for i, usage in {
    0: 0x29, **{1 + i: u for i, u in enumerate([*TOP, 0x46, 0x47, 0x48])},
    **{21 + i: u for i, u in enumerate([*NUM_ROW, 0x49, 0x4A, 0x4B, 0x53, 0x54, 0x55, 0x56])},
    **{42 + i: u for i, u in enumerate([0x2B, *Q, 0x2F, 0x30, 0x31, 0x4C, 0x4D, 0x4E, 0x5F, 0x60, 0x61, 0x57])},
    **{63 + i: u for i, u in enumerate([0x39, *A, 0x33, 0x34, 0x32, 0x28])}, 80: 0x5C, 81: 0x5D, 82: 0x5E,
    **{84 + i: u for i, u in enumerate([SHIFT, 0x64, *Z, 0x36, 0x37, 0x38])}, 97: R_SHIFT, 99: 0x52, 101: 0x59, 102: 0x5A, 103: 0x5B, 104: 0x58,
    105: CTRL, 106: GUI, 107: ALT, 110: 0x2C, 116: R_ALT, 117: R_GUI, 118: 0x65, 119: R_CTRL, 120: 0x50, 121: 0x51, 122: 0x4F, 123: 0x62, 124: 0x63,
}.items()}
# LED-Nummern von Corsair, alte und neue Zählung
OLD = {**{1 + i: u for i, u in enumerate([0x29, *TOP[:11], *NUM_ROW[:12], 0x2B, *Q, 0x2F, 0x39, *A, 0x33, 0x34, SHIFT, 0x64, *Z, 0x36, 0x37, 0x38,
                                          CTRL, GUI, ALT])}, 65: 0x2C, 68: R_ALT, 69: R_GUI, 70: 0x65,
       **{73 + i: u for i, u in enumerate([0x45, 0x46, 0x47, 0x48, 0x49, 0x4A, 0x4B, 0x30, 0x31, 0x32, 0x28])}, 85: 0x2E, 87: 0x2A,
       **{88 + i: u for i, u in enumerate([0x4C, 0x4D, 0x4E, R_SHIFT, R_CTRL, 0x52, 0x50, 0x51, 0x4F])},
       **{103 + i: u for i, u in enumerate([0x53, 0x54, 0x55, 0x56, 0x57, 0x58, 0x5F, 0x60, 0x61])}, 113: 0x5C, 114: 0x5D, 115: 0x5E,
       116: 0x59, 117: 0x5A, 118: 0x5B, 119: 0x62, 120: 0x63}
NEW = {**{1 + i: u for i, u in enumerate([0x29, *TOP, *NUM_ROW, 0x2B, *Q, 0x2F, 0x30, 0x39, *A, 0x33, 0x34, 0x31, 0x28, SHIFT, 0x64, *Z,
                                          0x36, 0x37, 0x38, R_SHIFT, CTRL, GUI, ALT, 0x2C, R_ALT, R_GUI, 0x65, R_CTRL])},
       **{84 + i: u for i, u in enumerate([0x46, 0x47, 0x48, 0x49, 0x4A, 0x4B, 0x4C, 0x4D, 0x4E, 0x52, 0x50, 0x51, 0x4F, 0x32])},
       **{105 + i: u for i, u in enumerate([0x53, 0x54, 0x55, 0x56, 0x5F, 0x60, 0x61, 0x57, 0x5C, 0x5D, 0x5E, 0x59, 0x5A, 0x5B])},
       120: 0x58, 121: 0x62, 122: 0x63}

FLAGS = ["-O2", "-s", "-shared", "-std=c17", "-Wall", "-Wextra", "-Wno-cast-function-type", "-Wno-unused-variable", "-static-libgcc",
         "-Wl,--kill-at,--no-insert-timestamp"]
DLLS = {"RzChromaSDK": "chroma", "LogitechLed": "logitech", "LightFX": "lightfx", "CUESDK": "cue3", "iCUESDK": "cue4"}
COMPILERS = {"x64": "x86_64-w64-mingw32-gcc", "x86": "i686-w64-mingw32-gcc"}


def tables() -> str:
    keys = boards()["full"]["keys"]
    wide, high = max(k["x"] + k["w"] for k in keys), max(k["y"] + k["h"] for k in keys)
    places = {u: (x * wide, y * high) for u, (x, y) in spots().items()}
    places[0x31] = places[0x28]  # hat nur die amerikanische Tastatur
    lines = ["/* Erzeugt von bauen.py */", "#pragma once", "typedef struct { int code, usage; float x, y; } Key;"]
    for name, table in {"scans": SCANS, "bits": BITS, "cue_old": OLD, "cue_new": NEW}.items():
        rows = ", ".join(f"{{{code}, {usage}, {places[usage][0]:.2f}f, {places[usage][1]:.2f}f}}" for code, usage in table.items())
        lines.append(f"static const Key {name}[] = {{{rows}}};")
    return "\n".join([*lines, "static unsigned char excluded[256];", ""])


def main() -> None:
    with tempfile.TemporaryDirectory() as folder:
        Path(folder, "tabellen.h").write_text(tables())
        for kind, compiler in COMPILERS.items():
            target = ROOT / "desktopmanager/assets/bruecke" / kind
            target.mkdir(parents=True, exist_ok=True)
            for name, source in DLLS.items():
                file = target / f"{name}{'64' if source == 'chroma' and kind == 'x64' else ''}.dll"
                subprocess.run([compiler, *FLAGS, f"-I{folder}", f"-I{HERE}", "-o", file, HERE / f"{source}.c", HERE / "bruecke.c",
                                "-lws2_32", "-lole32"], check=True)
                print(file.relative_to(ROOT), file.stat().st_size)


if __name__ == "__main__":
    main()
