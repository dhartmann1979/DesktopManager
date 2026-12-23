"""Erzeugt die gebürstete Oberfläche der gezeichneten Tastaturen: feine waagerechte Schleifspuren, nahtlos kachelbar.

Aufruf: python tools/tastatur.py
"""

from __future__ import annotations

import random
from pathlib import Path

from PIL import Image

OUT = Path(__file__).resolve().parent.parent / "desktopmanager/assets/keyboard/grain.png"
WIDTH, HEIGHT, STEP = 1024, 384, 5  # doppelte Auflösung; grobe Stufen halten die Datei klein


def main() -> None:
    dice = random.Random(915)
    image = Image.new("LA", (WIDTH, HEIGHT))
    pixels = image.load()
    for y in range(HEIGHT):
        row = [dice.gauss(0, 9)] * WIDTH
        for _ in range(26):
            start, length, force = dice.randrange(WIDTH), dice.randrange(60, 620), dice.gauss(0, 11)
            for i in range(length):  # Spuren laufen an beiden Enden weich aus
                row[(start + i) % WIDTH] += force * min(1, i / 40, (length - i) / 40)
        for x, value in enumerate(row):
            level = round(value / STEP) * STEP
            pixels[x, y] = (255 if level > 0 else 0, min(48, abs(level) * 2 // 5))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    image.save(OUT, optimize=True)


if __name__ == "__main__":
    main()
