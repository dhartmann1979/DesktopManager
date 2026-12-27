"""Die aufwendigeren Effekte des Lichtstudios.

Jeder Eintrag in ``MAKERS`` bekommt eine Ebene (``Painter``) und liefert ``at(t)``. Das rechnet einmal je Bild aus, wo
gerade etwas ist, und gibt eine Funktion zurück, die für eine LED Farbe und Deckkraft nennt.
"""

from __future__ import annotations

import base64
import math
from collections.abc import Callable

Color = tuple[float, float, float]
Shade = Callable[[object], tuple[Color, float]]
WHITE = (255.0, 255.0, 255.0)
LETTERS = frozenset(range(1, 27))  # Zonen von A bis Z
CLICKS = {2001: -0.9, 2002: 0.9, 2003: 0.0, 2004: -1.5, 2005: -1.5}  # Maustasten als Zonen und wie weit neben der Mitte sie liegen
KEEP = 2.5  # so lange leuchtet ein Tastendruck höchstens nach, in Sekunden


def mix(stops: list[Color], at: float, *, closed: bool = False) -> Color:
    count = len(stops)
    if count == 1:
        return stops[0]
    if closed:
        place = (at % 1.0) * count
    else:
        place = max(0.0, min(1.0, at)) * (count - 1)
    index = int(place)
    part = place - index
    first, second = stops[index % count], stops[(index + 1) % count if closed else min(index + 1, count - 1)]
    return (first[0] + (second[0] - first[0]) * part, first[1] + (second[1] - first[1]) * part,
            first[2] + (second[2] - first[2]) * part)


def noise(*parts: int) -> float:
    """Zufall von 0 bis 1, der bei gleichen Zahlen gleich ausfällt"""
    value = 2166136261
    for part in parts:
        value = ((value ^ (part & 0xFFFFFFFF)) * 16777619) & 0xFFFFFFFF
        value ^= value >> 13
    value = (value * 0x5BD1E995) & 0xFFFFFFFF
    return ((value ^ (value >> 15)) & 0xFFFFFF) / 0xFFFFFF


def smooth(a: float, b: float, part: float) -> float:
    part = part * part * (3 - 2 * part)
    return a + (b - a) * part


def _pick(stops: list[Color], *seed: int) -> Color:
    return stops[int(noise(*seed) * len(stops)) % len(stops)]


def _to_white(color: Color, part: float) -> Color:
    return mix([color, WHITE], part)


def _wide(p) -> float:
    """Wie viele Tastaturen breit die Fläche ist, damit es auf mehreren Geräten genauso dicht aussieht"""
    return max(1.0, p.box[2] / 23)


def _slots(count: int, t: float, period: float):
    """Zeitversetzte Wiederholungen: (Nummer, Durchgang, Fortschritt von 0 bis 1)"""
    for number in range(count):
        life = t / period + number / count + noise(number, 5) * 0.5
        yield number, int(life), life % 1


# ---- Effekte ----


def fireworks(p) -> Callable[[float], Shade]:
    left, top, width, height = p.box
    count, reach = 1 + round(p.density * 6 * _wide(p)), 2.5 + p.size * 3.2

    def at(t: float) -> Shade:
        rockets, bursts = [], []
        for number, turn, part in _slots(count, t, 1.4 + 1.2 / (0.3 + p.speed)):
            x, y = left + width * (0.06 + 0.88 * noise(number, turn, 1)), top + height * (0.12 + 0.4 * noise(number, turn, 2))
            if part < 0.3:
                rise = 1 - (1 - part / 0.3) ** 2
                rockets.append((x, top + height + 1 - (top + height + 1 - y) * rise))
            else:
                q = (part - 0.3) / 0.7
                bursts.append((x, y + 1.6 * q * q, reach * (1 - (1 - q) ** 3), (1 - q) ** 1.4, q, _pick(p.stops, number, turn, 3)))
        blink = int(t * 11)

        def shade(spot):
            best, found = 0.0, p.stops[0]
            for x, y in rockets:
                if abs(spot.x - x) < 0.7 and -0.4 <= spot.y - y < 2.6 and (power := 1 - max(0.0, spot.y - y) / 2.6) > best:
                    best, found = power, (255.0, 214.0, 150.0)
            for x, y, radius, fade, q, color in bursts:
                away = math.hypot(spot.x - x, spot.y - y)
                if away > radius + 1.4:
                    continue
                power = max(0.0, 1 - abs(away - radius) / 1.4)
                if away < radius:
                    power = max(power, 0.55 if noise(int(spot.x * 7), int(spot.y * 7), blink) > 0.62 else 0.16)
                power *= fade
                if power > best:
                    best, found = power, _to_white(color, max(0.0, 1 - q * 5))
            return found, min(1.0, best * 1.15)
        return shade
    return at


def plasma(p):
    grid = 0.28 / p.size

    def at(t):
        a, b, c = t * (0.4 + p.speed * 1.5), t * (0.3 + p.speed), t * (0.2 + p.speed * 1.2)
        cx, cy = p.cx + math.sin(b * 0.7) * 6, p.cy + math.cos(a * 0.6) * 4

        def shade(spot):
            value = (math.sin(spot.x * grid + a) + math.sin(spot.y * grid * 1.7 - b) + math.sin((spot.x + spot.y) * grid * 0.8 + c)
                     + math.sin(math.hypot(spot.x - cx, spot.y - cy) * grid * 1.4 - a))
            return mix(p.stops, value / 8 + 0.5 + t * p.speed * 0.05, closed=True), 1.0
        return shade
    return at


def lightning(p):
    left, top, width, height = p.box
    period = 0.9 + 3.6 * (1 - p.density)

    def at(t):
        life = t * (0.5 + p.speed) / period
        turn, part = int(life), life % 1
        since = part * period
        power = math.exp(-since * 5) if since < 0.16 else 0.75 * math.exp(-(since - 0.16) * 6)
        color, start = _pick(p.stops, turn, 1), left + width * noise(turn, 2)
        # Der Blitz knickt je Tastenreihe zur Seite
        path = [start]
        for step in range(int(height) + 3):
            path.append(path[-1] + (noise(turn, step, 4) - 0.5) * 3.4)

        def shade(spot):
            if power < 0.02:
                return color, 0.0
            place = spot.y - top
            low = path[int(place)] + (path[int(place) + 1] - path[int(place)]) * (place % 1)
            near = max(0.0, 1 - abs(spot.x - low) / 1.1)
            glow = 0.32 * max(0.0, 1 - abs(spot.x - low) / 14)
            return _to_white(color, near), min(1.0, power * (near * 1.6 + glow + 0.06))
        return shade
    return at


def scanner(p):
    ahead = [(s.x * p.dx + s.y * p.dy) for s in p.inside] or [0.0]
    low, span = min(ahead), max(ahead) - min(ahead) or 1
    tail = 1.5 + p.size * 5

    def at(t):
        way = t * (0.15 + p.speed * 0.9) % 2
        forth = way < 1
        head = low + span * (way if forth else 2 - way)
        color = p.stops[int(t * (0.15 + p.speed * 0.9)) % len(p.stops)]

        def shade(spot):
            behind = (head - spot.x * p.dx - spot.y * p.dy) * (1 if forth else -1)
            if behind < 0:
                power = max(0.0, 1 + behind / 0.9)
            else:
                power = max(0.0, 1 - behind / tail) ** 1.6
            return _to_white(color, max(0.0, power - 0.85) * 3), power
        return shade
    return at


def snake(p):
    """Läuft in Schlangenlinien von Taste zu Taste, erst durch das eine Gerät, dann durch das nächste."""
    rows: dict[tuple[str, int], list] = {}
    for spot in p.inside:
        rows.setdefault((spot.device, int(spot.y)), []).append(spot)
    way = [spot for number, key in enumerate(sorted(rows)) for spot in sorted(rows[key], key=lambda s: s.x, reverse=number % 2 == 1)]
    order = {(s.device, s.led): i for i, s in enumerate(way)}
    count, length = max(1, len(way)), 3 + round(p.size * 14)
    total = count + length

    def at(t):
        run = t * (6 + p.speed * 45)
        head, food = run % total, int(noise(int(run // total), 9) * count)

        def shade(spot):
            place = order[spot.device, spot.led]
            behind = head - place
            if 0 <= behind < length:
                return mix(p.stops, behind / length), 1 - 0.75 * behind / length
            if place == food and head < food:
                return p.stops[-1], 0.55 + 0.45 * math.sin(t * 6)
            return p.stops[0], 0.0
        return shade
    return at


def heartbeat(p):
    def at(t):
        beat = t * (0.5 + p.speed * 0.8)
        part = beat % 1
        color = p.stops[int(beat) % len(p.stops)]
        waves = [(part - start) for start in (0.0, 0.22) if part >= start]

        def shade(spot):
            away = math.hypot(spot.x - p.cx, (spot.y - p.cy) * 1.4) / (p.span + 1)
            power = 0.06
            for i, gone in enumerate(waves):
                late = gone - away * 0.16
                if late >= 0:
                    power = max(power, (1 - 0.3 * i) * math.exp(-late * 8) * (1 - away * 0.45))
            return color, min(1.0, power)
        return shade
    return at


def levels(p):
    """Tanzende Balken wie bei einem Pegelmesser. Sie folgen dem Zufall, nicht dem Ton."""
    boxes: dict[str, tuple[float, float]] = {}
    for spot in p.inside:
        low, high = boxes.get(spot.device, (spot.y, spot.y))
        boxes[spot.device] = min(low, spot.y), max(high, spot.y)
    wide = 1 + round(p.size)

    def at(t):
        step = t * (2 + p.speed * 7)
        turn, part = int(step), step % 1
        cache: dict[int, float] = {}

        def bar(column: int) -> float:
            if column not in cache:
                swing = 0.55 + 0.45 * math.sin(t * 1.3 + column * 0.5)
                cache[column] = smooth(noise(column, turn), noise(column, turn + 1), part) * swing * 1.25 + 0.08
            return cache[column]

        def shade(spot):
            low, high = boxes[spot.device]
            tall = (high - spot.y) / (high - low) if high > low else 0.2
            over = bar(int(spot.x) // wide) - tall
            return mix(p.stops, tall), max(0.0, min(1.0, over * 5 + 0.5))
        return shade
    return at


def meteor(p):
    left, top, width, height = p.box
    count, tail, reach = 1 + round(p.density * 9 * _wide(p)), 3 + p.size * 6, width + height + 12

    def at(t):
        flying = []
        for number, turn, part in _slots(count, t, 0.8 + 1.6 / (0.25 + p.speed)):
            side = (noise(number, turn, 1) - 0.5) * (abs(p.dy) * width + abs(p.dx) * height + 2)
            along = (part - 0.5) * reach
            flying.append((left + width / 2 + p.dx * along - p.dy * side, top + height / 2 + p.dy * along + p.dx * side, _pick(p.stops, number, turn, 2)))

        def shade(spot):
            best, found = 0.0, p.stops[0]
            for x, y, color in flying:
                dx, dy = x - spot.x, y - spot.y
                behind = dx * p.dx + dy * p.dy
                if -0.7 < behind < tail and (off := abs(dy * p.dx - dx * p.dy)) < 0.75:
                    power = (1 - max(0.0, behind) / tail) ** 1.5 * (1 - off * 0.6)
                    if power > best:
                        best, found = power, _to_white(color, max(0.0, 1 - max(0.0, behind)) * 0.8)
            return found, best
        return shade
    return at


def bubbles(p):
    left, top, width, height = p.box
    count, reach = 2 + round(p.density * 9 * _wide(p)), 1 + p.size * 2

    def at(t):
        rising = []
        for number, turn, part in _slots(count, t, 2 + 3 / (0.25 + p.speed)):
            radius = reach * (0.5 + 0.7 * noise(number, turn, 1))
            x = left + width * noise(number, turn, 2) + math.sin(t * 1.5 + number) * 0.8
            rising.append((x, top + height + radius - (height + 2 * radius) * part, radius, _pick(p.stops, number, turn, 3)))

        def shade(spot):
            best, found = 0.0, p.stops[0]
            for x, y, radius, color in rising:
                away = math.hypot(spot.x - x, spot.y - y)
                if away < radius + 0.7 and (power := max(0.25 if away < radius else 0.0, 1 - abs(away - radius) / 0.9)) > best:
                    best, found = power, color
            return found, best
        return shade
    return at


def spiral(p):
    def at(t):
        turn = t * (0.1 + p.speed * 0.7)

        def shade(spot):
            dx, dy = spot.x - p.cx, (spot.y - p.cy) * 1.5
            arm = math.atan2(dy, dx) / math.tau * 2 + math.hypot(dx, dy) / (9 * p.size)
            return mix(p.stops, (arm - turn) / 2, closed=True), 0.35 + 0.65 * (0.5 + 0.5 * math.cos(math.tau * (arm - turn))) ** 1.5
        return shade
    return at


def stripes(p):
    wide = 0.8 + p.size * 3

    def at(t):
        shift = t * p.speed * 5

        def shade(spot):
            return p.stops[int(((spot.x * p.dx + spot.y * p.dy) - shift) // wide) % len(p.stops)], 1.0
        return shade
    return at


def police(p):
    """Zwei Seiten blitzen im Wechsel. Höchstens drei Blitze je Sekunde und Seite, mehr kann Anfälle auslösen."""
    left, _, width, _ = p.box

    def at(t):
        beat = t * (0.35 + min(0.4, p.speed * 0.25))
        side, part = int(beat * 2) % 2, beat * 2 % 1
        flash = max(math.exp(-(part * 7) ** 2), math.exp(-((part - 0.45) * 7) ** 2))

        def shade(spot):
            half = int(spot.x > left + width / 2)
            color = p.stops[half % len(p.stops)]
            return color, 0.08 + 0.92 * flash if half == side else 0.08
        return shade
    return at


def radar(p):
    def at(t):
        beam = t * (0.12 + p.speed * 0.5)

        def shade(spot):
            dx, dy = spot.x - p.cx, (spot.y - p.cy) * 1.4
            behind = (beam - math.atan2(dy, dx) / math.tau) % 1
            power = max(0.0, 1 - behind / (0.15 + p.size * 0.35)) ** 1.7
            ring = 0.14 if math.hypot(dx, dy) % 5 < 1 else 0.03
            # Ab und zu leuchtet ein Ziel auf, wenn der Strahl darüberstreicht
            hit = noise(spot.led, int(spot.x), int(beam - behind)) > 0.975 and behind < 0.7
            return (p.stops[-1], 1 - behind) if hit else (p.stops[0], max(ring, power))
        return shade
    return at


def snow(p):
    left, top, width, height = p.box
    count = 6 + round(p.density * width * 0.9)

    def at(t):
        flakes = []
        for number, turn, part in _slots(count, t, 2.5 + 3.5 / (0.2 + p.speed)):
            x = left + width * noise(number, turn, 1) + math.sin(t * 0.9 + number * 1.7) * 0.9
            flakes.append((x, top - 1 + (height + 2) * part, 0.55 + 0.45 * noise(number, turn, 2), _pick(p.stops, number, 3)))

        def shade(spot):
            best, found = 0.0, p.stops[0]
            for x, y, bright, color in flakes:
                dy = spot.y - y
                if -0.9 < dy < 0.9 and -0.9 < (dx := spot.x - x) < 0.9 and (power := bright * (1 - math.hypot(dx, dy) / 1.28)) > best:
                    best, found = power, color
            return found, min(1.0, best * 1.4)
        return shade
    return at


def warp(p):
    """Sterne schießen aus der Mitte nach außen."""
    def at(t):
        rush = t * (0.5 + p.speed * 1.6)

        def shade(spot):
            dx, dy = spot.x - p.cx, (spot.y - p.cy) * 1.6
            away = math.hypot(dx, dy)
            lane = int((math.atan2(dy, dx) / math.tau + 0.5) * (12 + 40 * p.density))
            life = rush * (0.7 + 0.6 * noise(lane, 1)) + noise(lane, 2) * 9
            behind = (life % 1) ** 2 * (p.span + 6) - away
            power = max(0.0, 1 - behind / (1.5 + away * 0.45)) if behind >= -0.4 else 0.0
            return _to_white(_pick(p.stops, lane, int(life)), max(0.0, power - 0.7) * 2), power * min(1.0, 0.25 + away / 6)
        return shade
    return at


# ---- Laufschrift ----

_FONT = {
    "A": ".##.|#..#|####|#..#|#..#", "B": "###.|#..#|###.|#..#|###.", "C": ".###|#...|#...|#...|.###", "D": "###.|#..#|#..#|#..#|###.",
    "E": "####|#...|###.|#...|####", "F": "####|#...|###.|#...|#...", "G": ".###|#...|#.##|#..#|.###", "H": "#..#|#..#|####|#..#|#..#",
    "I": "###|.#.|.#.|.#.|###", "J": "..##|...#|...#|#..#|.##.", "K": "#..#|#.#.|##..|#.#.|#..#", "L": "#...|#...|#...|#...|####",
    "M": "#...#|##.##|#.#.#|#...#|#...#", "N": "#...#|##..#|#.#.#|#..##|#...#", "O": ".##.|#..#|#..#|#..#|.##.", "P": "###.|#..#|###.|#...|#...",
    "Q": ".##.|#..#|#..#|#.##|.###", "R": "###.|#..#|###.|#.#.|#..#", "S": ".###|#...|.##.|...#|###.", "T": "#####|..#..|..#..|..#..|..#..",
    "U": "#..#|#..#|#..#|#..#|.##.", "V": "#...#|#...#|#...#|.#.#.|..#..", "W": "#...#|#...#|#.#.#|##.##|#...#", "X": "#...#|.#.#.|..#..|.#.#.|#...#",
    "Y": "#...#|.#.#.|..#..|..#..|..#..", "Z": "####|...#|.##.|#...|####", "Ä": "#..#|.##.|#..#|####|#..#", "Ö": "#..#|.##.|#..#|#..#|.##.",
    "Ü": "#..#|....|#..#|#..#|.##.", "ß": ".##.|#..#|#.#.|#..#|#.#.", "0": ".##.|#..#|#..#|#..#|.##.", "1": ".#.|##.|.#.|.#.|###",
    "2": "###.|...#|.##.|#...|####", "3": "###.|...#|.##.|...#|###.", "4": "#..#|#..#|####|...#|...#", "5": "####|#...|###.|...#|###.",
    "6": ".##.|#...|###.|#..#|.##.", "7": "####|...#|..#.|.#..|.#..", "8": ".##.|#..#|.##.|#..#|.##.", "9": ".##.|#..#|.###|...#|.##.",
    " ": "..|..|..|..|..", "!": "#|#|#|.|#", "?": "###.|...#|.##.|....|.#..", ".": ".|.|.|.|#", ",": "..|..|..|.#|#.", ":": ".|#|.|#|.",
    "-": "...|...|###|...|...", "+": "...|.#.|###|.#.|...", "'": "#|#|.|.|.", "/": "...#|..#.|.#..|#...|....", "#": ".#.#.|#####|.#.#.|#####|.#.#.",
    "&": ".#..|#.#.|.#..|#.#.|.#.#", "<": ".#.|#..|#..|#..|.#.", "♥": ".#.#.|#####|#####|.###.|..#..", "★": "..#..|#####|.###.|.#.#.|#...#",
}


def columns(text: str) -> list[tuple[str, int]]:
    """Spalten der Laufschrift: fünf Zeichen von oben nach unten und die Nummer des Buchstabens"""
    found = []
    for number, letter in enumerate(text):
        rows = _FONT.get(letter if letter in _FONT else letter.upper(), _FONT["?"]).split("|")
        found += [("".join(row[i] for row in rows), number) for i in range(len(rows[0]))]
        found.append((".....", number))
    return found


def ticker(p):
    letters = columns(p.text or "HALLO")
    # Fünf Reihen über der Leertaste. Geräte ohne genug Reihen zeigen keine Schrift.
    tops: dict[str, float] = {}
    for device in {s.device for s in p.inside}:
        own = [s for s in p.inside if s.device == device]
        low, high = min(s.y for s in own), max(s.y for s in own)
        if high - low >= 3.9 and max(s.x for s in own) - min(s.x for s in own) >= 9:
            tops[device] = max(low, high - 5.27)
    left = min((s.x for s in p.inside if s.device in tops), default=0)
    width = max((s.x for s in p.inside if s.device in tops), default=1) - left
    total = len(letters) + int(width) + 2

    def at(t):
        gone = int(t * (2 + p.speed * 14)) % total - int(width) - 1

        def shade(spot):
            top = tops.get(spot.device)
            if top is None:
                return p.stops[0], 0.0
            row, place = int(spot.y - top + 0.02), int(spot.x - left) + gone
            if 0 <= row < 5 and 0 <= place < len(letters) and letters[place][0][row] == "#":
                return p.stops[letters[place][1] % len(p.stops)], 1.0
            return p.stops[0], 0.0
        return shade
    return at


# ---- Eigenes Bild ----


def read_picture(raw) -> dict | None:
    """Prüft ein gespeichertes Bild: Breite, Höhe und je Einzelbild vier Byte je Punkt (Rot, Grün, Blau, Deckkraft) in Base64"""
    if not isinstance(raw, dict):
        return None
    width, height, frames = raw.get("w"), raw.get("h"), raw.get("frames")
    if not (isinstance(width, int) and isinstance(height, int) and 0 < width <= 64 and 0 < height <= 64 and isinstance(frames, list)):
        return None
    try:
        good = [f for f in frames[:40] if isinstance(f, str) and len(base64.b64decode(f, validate=True)) == width * height * 4]
    except ValueError:
        return None
    pace = raw.get("pace")
    return {"w": width, "h": height, "frames": good, "pace": pace if isinstance(pace, (int, float)) and 0.03 <= pace <= 5 else 0.1} if good else None


def picture(p):
    found = p.picture
    if not found:
        return lambda t: lambda spot: (p.stops[0], 0.0)
    width, height, frames = found["w"], found["h"], [base64.b64decode(f) for f in found["frames"]]
    zoom = 0.4 + p.size * 0.63  # in der Mitte des Reglers passt das Bild genau
    places = {}
    for device in {s.device for s in p.inside}:
        own = [s for s in p.inside if s.device == device]
        left, right = min(s.x for s in own) - 0.5, max(s.x for s in own) + 0.5
        top, low = min(s.y for s in own) - 0.5, max(s.y for s in own) + 0.5
        tall = min((right - left) / width, (low - top) / height) * zoom
        # Tasten sind grobe Bildpunkte: Etwas in die Breite gezogen sind Schriftzüge besser zu lesen
        wide = min((right - left) / width * zoom, tall * 1.5) if right - left > 9 else tall
        for spot in own:
            x = math.floor((spot.x - (left + right) / 2) / wide + width / 2)
            y = math.floor((spot.y - (top + low) / 2) / tall + height / 2)
            if 0 <= x < width and 0 <= y < height:
                places[device, spot.led] = (y * width + x) * 4

    def at(t):
        data = frames[int(t * (0.25 + p.speed * 2.5) / found["pace"]) % len(frames)] if len(frames) > 1 else frames[0]

        def shade(spot):
            start = places.get((spot.device, spot.led))
            if start is None:
                return p.stops[0], 0.0
            r, g, b, a = data[start : start + 4]
            return (float(r), float(g), float(b)), a / 255
        return shade
    return at


def shield(p) -> Callable[[float], Shade]:
    """Rundschild mit Stern, auf jedem Gerät eines. Auf Tastaturen liegt der Stern über den Buchstaben und füllt die ganze Höhe."""
    stops = [*p.stops, *((p.stops * 3)[len(p.stops):3]), p.stops[1 % len(p.stops)]][:4]  # außen, zweiter Ring, Mitte, Stern
    looks: dict[tuple[str, int], tuple[Color, float]] = {}
    for device in {s.device for s in p.inside}:
        own = [s for s in p.inside if s.device == device]
        core = [s for s in own if device in p.boards and s.led in LETTERS] or own
        x = (min(s.x for s in core) + max(s.x for s in core)) / 2
        rows = [s.y for s in own if s.led < 120] or [s.y for s in own]  # ohne Logo und Medientasten darüber
        y, tall = (min(rows) + max(rows)) / 2, (max(rows) - min(rows)) / 2 + 0.5
        reach = max(math.hypot(s.x - x, s.y - y) for s in own) or 1
        star = (tall * 1.05 if device in p.boards else reach * 0.36) * (0.55 + p.size * 0.47)
        for s in own:
            away = math.hypot(s.x - x, s.y - y) / star
            if _in_star((s.x - x) / star, (s.y - y) / star):
                color = stops[3]
            else:
                color = stops[2] if away < 1.3 else stops[(0, 1)[int((away - 1.3) / 0.62) % 2]]
            looks[device, s.led] = color, 1.0
    return lambda t: lambda spot: looks[spot.device, spot.led]


def _in_star(x: float, y: float) -> bool:
    """Liegt der Punkt in einem fünfzackigen Stern mit Radius 1, Spitze nach oben?"""
    turn = math.tau / 5
    angle = abs((math.atan2(x, -y) + turn / 2) % turn - turn / 2)  # Winkel zur nächsten Spitze
    away, inner = math.hypot(x, y), 0.45  # etwas dicker als üblich, damit genug Tasten darin liegen
    # Kante von der Spitze (1, 0) zur Kerbe (inner, turn / 2)
    ex, ey = inner * math.cos(turn / 2) - 1, inner * math.sin(turn / 2)
    return ex * (away * math.sin(angle)) - ey * (away * math.cos(angle) - 1) >= 0


# ---- Reagieren ----


def touch(p) -> Callable[[float], Shade]:
    """Gedrückte Tasten blitzen auf und klingen ab. Ab mittlerer Größe leuchten die Nachbarn schwächer mit.
    Bei Mausklicks leuchten Geräte ohne Tasten auf, zuerst dort, wo die Maustaste liegt."""
    life = min(KEEP, 0.25 / p.speed ** 0.6)
    reach = max(0.0, (p.size - 0.35) * 2.6)
    places, others = _pressed(p)

    def at(t: float) -> Shade:
        lit: dict[tuple[str, int], tuple[Color, float]] = {}

        def light(s, color: Color, level: float) -> None:
            if level > lit.get((s.device, s.led), (color, 0.0))[1]:
                lit[s.device, s.led] = color, level

        for zone, age, number in p.taps(t):
            if age >= life:
                continue
            power, color = min(1.0, 1.4 * (1 - max(0.0, age) / life)) ** 1.2, p.stops[number % len(p.stops)]
            for middle in places.get(zone, ()):
                for s in p.inside if reach else (middle,):
                    if s.device != middle.device:
                        continue
                    away = math.hypot(s.x - middle.x, s.y - middle.y)
                    light(s, color, power if s is middle else power * 0.6 * (1 - away / (reach + 1)) if away < reach + 1 else 0.0)
            if zone in CLICKS:
                for (x, y), own in others.values():
                    for s in own:
                        light(s, color, power * max(0.25, 1 - math.hypot(s.x - x - CLICKS[zone], s.y - y) / 14))
        return lambda spot: lit.get((spot.device, spot.led), (p.stops[0], 0.0))
    at.life = life
    return at


def _pressed(p) -> tuple[dict[int, list], dict[str, tuple[tuple[float, float], list]]]:
    """Tasten nach Zone, dazu je Gerät ohne Tasten der Ort der Maustasten und seine LEDs"""
    places: dict[int, list] = {}
    others: dict[str, list] = {}
    for s in p.inside:
        if s.device in p.boards:
            places.setdefault(s.led, []).append(s)
        else:
            others.setdefault(s.device, []).append(s)
    return places, {device: (((min(s.x for s in own) + max(s.x for s in own)) / 2, min(s.y for s in own)), own) for device, own in others.items()}


def splash(p) -> Callable[[float], Shade]:
    """Von jeder gedrückten Taste und jedem Mausklick läuft ein Ring über alle Geräte."""
    life = min(KEEP, 0.5 / p.speed ** 0.45)
    reach, wide = 5 + p.size * 14, 0.8 + p.size
    places, others = _pressed(p)

    def at(t: float) -> Shade:
        rings = []
        for zone, age, number in p.taps(t)[-12:]:
            if age >= life:
                continue
            part = max(0.0, age) / life
            starts = [(s.x, s.y) for s in places.get(zone, ())]
            if zone in CLICKS:
                starts = [(x + CLICKS[zone], y) for (x, y), _ in others.values()]
            rings += [(x, y, part * reach, (1 - part) ** 1.2, p.stops[number % len(p.stops)]) for x, y in starts]

        def shade(spot):
            best, found = 0.0, p.stops[0]
            for x, y, radius, fade, color in rings:
                off = abs(math.hypot(spot.x - x, spot.y - y) - radius)
                if off < wide and (power := (1 - off / wide) * fade) > best:
                    best, found = power, color
            return found, min(1.0, best * 1.3)
        return shade
    at.life = life
    return at


# ---- Musik ----


def spectrum(p):
    """Zwölf Tonbereiche von links nach rechts, auf jedem Gerät für sich. Einzelne Streifen zeigen die Pegel als Helligkeit."""
    boxes: dict[str, tuple[float, float, float, float]] = {}
    for device in {s.device for s in p.inside}:
        own = [s for s in p.inside if s.device == device]
        boxes[device] = min(s.x for s in own), max(s.x for s in own), min(s.y for s in own), max(s.y for s in own)
    gain = 0.5 + p.size * 0.55

    def at(t):
        levels, _ = p.sound(t)
        last = len(levels) - 1

        def shade(spot):
            left, right, low, high = boxes[spot.device]
            place = (spot.x - left) / (right - left) * last if right > left else 0.0
            index = min(last - 1, int(place))
            level = min(1.0, (levels[index] + (levels[index + 1] - levels[index]) * (place - index)) * gain)
            if spot.device not in p.boards:
                return mix(p.stops, place / last), level ** 1.4
            tall = (high - spot.y) / (high - low) if high > low else 0.0
            return mix(p.stops, tall), max(0.0, min(1.0, (level * 1.15 - tall) * 5 + 0.2))
        return shade
    return at


def pulse(p):
    """Der Bass schiebt eine Welle aus der Mitte nach außen, die Farbe folgt den Tönen."""
    def at(t):
        levels, bass = p.sound(t)
        total = sum(levels) or 1.0
        tone = sum(i * v for i, v in enumerate(levels)) / total / (len(levels) - 1)
        color, reach = mix(p.stops, tone * 1.6), (0.25 + bass * p.size * 1.2) * (p.span + 2)
        rest = 0.1 + 0.25 * total / len(levels)

        def shade(spot):
            away = math.hypot(spot.x - p.cx, (spot.y - p.cy) * 1.4)
            return color, min(1.0, rest + (0.3 + 0.7 * bass) * max(0.0, 1 - away / reach) if total > 0.05 else 0.04)
        return shade
    return at


# ---- Weitere ----


def aurora(p):
    """Vorhänge aus Licht, die langsam wandern und oben ausfransen"""
    _, top, _, height = p.box
    wide = 2.5 + p.size * 6

    def at(t):
        drift = t * (0.15 + p.speed * 0.9)

        def shade(spot):
            sway = spot.x / wide + 0.5 * math.sin(spot.x * 0.21 + drift * 0.7) + 0.25 * math.sin(spot.y * 0.5 - drift)
            fold = 0.5 + 0.5 * math.sin(sway * math.tau * 0.5 + drift)
            shine = smooth(noise(int(spot.x * 2), int(drift * 3)), noise(int(spot.x * 2), int(drift * 3) + 1), drift * 3 % 1)
            deep = (spot.y - top) / height if height else 0.5
            return mix(p.stops, deep * 0.6 + 0.4 * (0.5 + 0.5 * math.sin(sway + drift * 0.4))), min(1.0, 0.12 + fold ** 1.8 * (0.7 + 0.3 * shine))
        return shade
    return at


def _middles(p) -> dict[str, tuple[float, float, float]]:
    """Mitte je Gerät und wie stark es in die Breite geht"""
    found = {}
    for device in {s.device for s in p.inside}:
        own = [s for s in p.inside if s.device == device]
        left, right, top, low = min(s.x for s in own), max(s.x for s in own), min(s.y for s in own), max(s.y for s in own)
        found[device] = (left + right) / 2, (top + low) / 2, max(0.3, min(4.0, (right - left + 1) / (low - top + 1)))
    return found


def orbit(p):
    """Lichtpunkte kreisen um jedes Gerät, jede Farbe ist einer. Am schönsten auf Mäusen mit Licht rundum."""
    middles, count = _middles(p), len(p.stops)
    tail = min(0.95, 0.15 + p.size * 0.5) / count

    def at(t):
        turn = t * (0.12 + p.speed * 0.8)

        def shade(spot):
            x, y, flat = middles[spot.device]
            behind = (turn - math.atan2((spot.y - y) * flat, spot.x - x) / math.tau) % 1 * count
            index = int(behind)
            power = max(0.0, 1 - (behind - index) / count / tail)
            return p.stops[index % count], power ** 1.4
        return shade
    return at


def kaleido(p):
    """Gespiegelte Muster, die sich drehen und öffnen"""
    middles = _middles(p)

    def at(t):
        turn, open_ = t * (0.1 + p.speed * 0.6), t * (0.15 + p.speed * 0.8)

        def shade(spot):
            x, y, _ = middles[spot.device]
            dx, dy = abs(spot.x - x), abs(spot.y - y) * 1.6
            away = math.hypot(dx, dy) / (2.5 + p.size * 4)
            leaf = abs((math.atan2(dy, dx) / math.tau * 6 + turn) % 1 - 0.5) * 2
            return mix(p.stops, away * 0.6 + leaf * 0.35 - open_ * 0.4, closed=True), 0.35 + 0.65 * (0.5 + 0.5 * math.sin(away * 5 + leaf * 3 - open_ * 4))
        return shade
    return at


def blobs(p):
    """Zähe Tropfen wie in einer Lavalampe"""
    left, top, width, height = p.box
    count, reach = 2 + round(p.density * 6 * _wide(p)), 1.4 + p.size * 2.4

    def at(t):
        pace = t * (0.12 + p.speed * 0.6)
        drops = [(left + width * (0.5 + 0.5 * math.sin(pace * (0.5 + 0.5 * noise(i, 1)) + noise(i, 2) * 9)),
                  top + height * (0.5 + 0.62 * math.sin(pace * (0.7 + noise(i, 3)) + noise(i, 4) * 9)), reach * (0.7 + 0.6 * noise(i, 5))) for i in range(count)]

        def shade(spot):
            heat = sum(r * r / ((spot.x - x) ** 2 + (spot.y - y) ** 2 + 0.6) for x, y, r in drops)
            return mix(p.stops, (heat - 0.5) / 2.2), max(0.0, min(1.0, (heat - 0.35) * 2.2))
        return shade
    return at


def glitch(p):
    """Störungen wie bei einem schlechten Funkbild: kurze Balken springen in anderen Farben auf"""
    wide = 1.5 + p.size * 4

    def at(t):
        beat = t * (1 + min(1.0, p.speed) * 2)  # höchstens drei Wechsel je Sekunde und Taste
        turn, part = int(beat), beat % 1

        def shade(spot):
            row = int(spot.y)
            block = int((spot.x + noise(row, turn, 1) * 9) / wide)
            if noise(block, row, turn, len(spot.device)) > 0.12 + p.density * 0.6:
                return p.stops[0], 0.0
            return _pick(p.stops, block, row, turn), min(1.0, 1.5 * math.sin(math.pi * part))
        return shade
    return at


def candle(p):
    """Warmes Licht, das je Gerät ruhig flackert"""
    middles = _middles(p)

    def at(t):
        flames = {}
        for number, device in enumerate(sorted(middles)):
            pace = t * (1.2 + p.speed * 5)
            level = 0.0
            for octave, share in ((1, 0.6), (2.3, 0.4)):
                step = pace * octave
                level += share * smooth(noise(number, int(step), int(octave * 10)), noise(number, int(step) + 1, int(octave * 10)), step % 1)
            flames[device] = level

        def shade(spot):
            x, y, _ = middles[spot.device]
            level = flames[spot.device]
            away = math.hypot(spot.x - x, spot.y - y) / (4 + p.size * 9)
            glow = max(0.0, 1 - away * (1.25 - level * 0.6))
            return mix(p.stops, glow * (0.55 + 0.6 * level)), min(1.0, 0.18 + glow * (0.45 + 0.55 * level))
        return shade
    return at


def surf(p):
    """Wellen laufen auf den Strand, oben mit Schaum"""
    ahead = [(s.x * p.dx + s.y * p.dy) for s in p.inside] or [0.0]
    low, span = min(ahead), max(ahead) - min(ahead) or 1

    def at(t):
        beat = t * (0.12 + p.speed * 0.5)

        def shade(spot):
            place = (spot.x * p.dx + spot.y * p.dy - low) / span
            swell = 0.0
            for number in range(3):
                life = beat + number / 3
                part = life % 1
                edge = 1.15 * math.sin(math.pi * min(1.0, part * 1.15)) ** 0.8 * (0.75 + 0.25 * noise(int(life), number))
                edge += 0.05 * math.sin(spot.y * 1.3 + spot.x * 0.6 + number * 2 + t)
                if place < edge:
                    foam = max(0.0, 1 - (edge - place) / (0.05 + p.size * 0.08))
                    swell = max(swell, 0.35 + 0.65 * foam)
            return mix(p.stops, swell), 1.0
        return shade
    return at


def dancefloor(p):
    """Bunte Kacheln, die weich die Farbe wechseln"""
    side = 1 + p.size * 1.8

    def at(t):
        def shade(spot):
            tile = int(spot.x / side), int(spot.y / side)
            step = t * (0.3 + min(1.0, p.speed) * 1.2) + noise(*tile, 1)
            turn, part = int(step), step % 1
            before, after = _pick(p.stops, *tile, turn), _pick(p.stops, *tile, turn + 1)
            return mix([before, after], smooth(0, 1, min(1.0, part * 2.5))), 1.0 if noise(*tile, turn, 4) < 0.45 + p.density * 0.6 else 0.35
        return shade
    return at


def circuit(p):
    """Funken laufen über Leiterbahnen, mal waagerecht, mal senkrecht"""
    left, top, width, height = p.box
    count, tail = 3 + round(p.density * 10 * _wide(p)), 2 + p.size * 4

    def at(t):
        sparks = []
        for number, turn, part in _slots(count, t, 0.8 + 1.4 / (0.25 + p.speed)):
            flat = noise(number, turn, 1) < 0.7
            forth = 1 if noise(number, turn, 2) < 0.5 else -1
            lane = (top + round(height * noise(number, turn, 3))) if flat else (left + round(width * noise(number, turn, 3)))
            begin, long = (left, width) if flat else (top, height)
            run = part * (long + 2 * tail) - tail
            sparks.append((flat, forth, lane, begin + run if forth > 0 else begin + long - run, _pick(p.stops, number, turn, 4)))

        def shade(spot):
            best, found = 0.0, p.stops[0]
            for flat, forth, lane, head, color in sparks:
                along, across = (spot.x, spot.y) if flat else (spot.y, spot.x)
                behind = (head - along) * forth
                if abs(across - lane) < 0.6 and -0.6 < behind < tail and (power := 1 - max(0.0, behind) / tail) > best:
                    best, found = power, _to_white(color, max(0.0, power - 0.75) * 2.4)
            return found, best
        return shade
    return at


def wipe(p):
    """Eine Farbe schiebt die andere weg"""
    ahead = [(s.x * p.dx + s.y * p.dy) for s in p.inside] or [0.0]
    low, span = min(ahead), max(ahead) - min(ahead) or 1
    soft = 0.3 + p.size * 3

    def at(t):
        step = t * (0.15 + p.speed * 0.7)
        turn, part = int(step), min(1.0, step % 1 * 1.35)
        old, new = p.stops[turn % len(p.stops)], p.stops[(turn + 1) % len(p.stops)]
        head = low - soft + (span + 2 * soft) * part

        def shade(spot):
            return mix([old, new], (head - spot.x * p.dx - spot.y * p.dy) / soft / 2 + 0.5), 1.0
        return shade
    return at


def chase(p):
    """Perlen laufen hintereinander her. Auf Geräten ohne Tasten folgen sie den LEDs, also rund um die Maus."""
    order: dict[tuple[str, int], float] = {}
    middles = _middles(p)
    for s in p.inside:
        if s.device in p.boards:
            order[s.device, s.led] = s.x + int(s.y) * 0.5
        else:
            x, y, flat = middles[s.device]
            order[s.device, s.led] = (math.atan2((s.y - y) * flat, s.x - x) / math.tau + 0.5) * 12
    gap = 2 + round((1 - p.density) * 4)

    def at(t):
        run = t * (0.6 + p.speed * 9)

        def shade(spot):
            place = (order[spot.device, spot.led] - run) / gap
            index, part = math.floor(place), place % 1
            return p.stops[index % len(p.stops)], max(0.0, 1 - abs(part - 0.5) * (4.5 - p.size * 1.6))
        return shade
    return at


def clouds(p):
    """Weiche Schwaden, die ineinander ziehen"""
    grid = 0.32 / p.size

    def at(t):
        drift = t * (0.2 + p.speed * 1.6)

        def layer(x, y, seed):
            column, side = divmod(x, 1)
            row, part = divmod(y, 1)
            column, row = int(column), int(row)
            return smooth(smooth(noise(column, row, seed), noise(column + 1, row, seed), side),
                          smooth(noise(column, row + 1, seed), noise(column + 1, row + 1, seed), side), part)

        def shade(spot):
            x, y = spot.x * grid, spot.y * grid * 1.4
            value = layer(x + drift, y, 1) * 0.65 + layer(x * 2 - drift * 0.6 + 50, y * 2 + drift * 0.3, 2) * 0.35
            return mix(p.stops, (value - 0.2) * 1.6), 1.0
        return shade
    return at


# ---- Rechner ----


def _boxes(p) -> dict[str, tuple[float, float, float, float]]:
    found = {}
    for device in {s.device for s in p.inside}:
        own = [s for s in p.inside if s.device == device]
        found[device] = min(s.x for s in own), max(s.x for s in own), min(s.y for s in own), max(s.y for s in own)
    return found


def cores(p):
    """Ein Balken je Prozessorkern, ganz rechts der Arbeitsspeicher in der letzten Farbe. Mehr Kerne als Tastenspalten teilen sich
    einen Balken, dann zählt der am stärksten belastete. Geräte ohne Tasten zeigen die gesamte Auslastung."""
    boxes = _boxes(p)
    heat, own = p.stops[:-1] or p.stops, p.stops[-1]

    def at(t):
        load = p.load(t)
        total = sum(load.cores) / len(load.cores)

        def shade(spot):
            left, right, low, high = boxes[spot.device]
            if spot.device not in p.boards or right <= left or high <= low:
                return mix(heat, total), 0.25 + 0.75 * total
            tall = (high - spot.y) / (high - low)
            place, wide = spot.x - left, right - left
            if place > wide - 1.3:  # Spalte ganz rechts
                level, color = load.memory, own
            elif place > wide - 1.8:
                return own, 0.0
            else:
                columns = min(len(load.cores), int(wide - 1.8))
                index = min(columns - 1, int(place / (wide - 1.8) * columns))
                level = max(load.cores[index * len(load.cores) // columns : (index + 1) * len(load.cores) // columns])
                color = mix(heat, tall)
            return color, max(0.05, min(1.0, (level * 1.1 - tall) * 5 + 0.6)) if tall > 0.05 else 1.0
        return shade
    return at


def volume(p):
    """Balken über das ganze Gerät, solange jemand an der Lautstärke dreht. Sonst ist die Ebene unsichtbar."""
    boxes = _boxes(p)

    def at(t):
        load = p.load(t)
        seen = max(0.0, min(1.0, (VOLUME_SHOWN - load.turned) / 0.5))

        def shade(spot):
            if not seen:
                return p.stops[0], 0.0
            left, right, _, _ = boxes[spot.device]
            place = (spot.x - left) / (right - left) if right > left else 0.0
            lit = max(0.0, min(1.0, (load.volume - place) * 12 + 0.5)) if load.volume else 0.0
            return tuple(c * lit for c in mix(p.stops, place)), seen
        return shade
    return at


VOLUME_SHOWN = 2.5  # Sekunden nach dem letzten Drehen


MAKERS: dict[str, Callable] = {
    "fireworks": fireworks, "meteor": meteor, "snow": snow, "bubbles": bubbles, "lightning": lightning, "warp": warp, "plasma": plasma,
    "spiral": spiral, "radar": radar, "scanner": scanner, "snake": snake, "levels": levels, "heartbeat": heartbeat, "police": police,
    "stripes": stripes, "text": ticker, "picture": picture,
    "shield": shield, "touch": touch, "splash": splash, "spectrum": spectrum, "pulse": pulse, "aurora": aurora, "orbit": orbit,
    "kaleido": kaleido, "blobs": blobs, "glitch": glitch, "candle": candle, "surf": surf, "dancefloor": dancefloor, "circuit": circuit,
    "wipe": wipe, "chase": chase, "clouds": clouds,
    "cores": cores, "volume": volume,
}
