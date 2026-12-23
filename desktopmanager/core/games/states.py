"""Spiele von Valve ohne eigene Beleuchtung: Counter-Strike 2 und Dota 2 schicken ihren Spielstand, das Licht entsteht hier.

Das Spiel liest dafür eine kleine Textdatei in seinem Ordner und schickt danach JSON an DesktopManager. Es wird nichts in
das Spiel eingeschleust, die Schnittstelle (Game State Integration) stammt von Valve selbst.
"""

from __future__ import annotations

import time

from .frame import BLACK, Color, Frame, mix
from .source import Source

SILENCE = 40  # Lebenszeichen kommt alle 10 Sekunden
NUMBERS, FUNCTIONS = tuple(range(0x1E, 0x28)), tuple(range(0x3A, 0x46))
PAD = tuple(range(0x53, 0x64))
RED, GREEN, BLUE, AMBER, WHITE = (255, 0, 0), (0, 255, 60), (0, 70, 255), (255, 120, 0), (255, 255, 255)
TEAMS = {"CT": (0, 60, 255), "T": (255, 95, 0), "radiant": (30, 200, 0), "dire": (220, 0, 0)}

FILES = {
    "cs2": (730, "Counter-Strike 2", "game/csgo/cfg/gamestate_integration_desktopmanager.cfg",
            ("provider", "player_id", "player_state", "player_weapons", "player_match_stats", "round", "map")),
    "dota2": (570, "Dota 2", "game/dota/cfg/gamestate_integration/gamestate_integration_desktopmanager.cfg",
              ("provider", "map", "player", "hero")),
}


def config(name: str, port: int) -> str:
    """Inhalt der Datei, die das Spiel liest"""
    wanted = "\n".join(f'        "{part}" "1"' for part in FILES[name][3])
    return (f'"DesktopManager"\n{{\n    "uri" "http://127.0.0.1:{port}/spielstand/{name}"\n    "timeout" "2.0"\n    "buffer" "0.1"\n'
            f'    "throttle" "0.1"\n    "heartbeat" "10.0"\n    "data"\n    {{\n{wanted}\n    }}\n}}\n')


def _bar(found: Frame, keys, part: float, color: Color, rest: Color = BLACK) -> None:
    lit = part * len(keys)
    for i, usage in enumerate(keys):
        found.keys[usage] = mix(rest, color, lit - i)


def _part(value, most) -> float:
    return max(0.0, min(1.0, float(value) / float(most))) if value is not None and most else 0.0


def _dict(raw, *path) -> dict:
    for step in path:
        raw = raw.get(step) if isinstance(raw, dict) else None
    return raw if isinstance(raw, dict) else {}


class State(Source):
    api = "Spielstand"

    def __init__(self, game: str):
        super().__init__(FILES[game][1], SILENCE)
        self.game, self.data = game, {}
        self.planted_at = 0.0

    def take(self, data: dict) -> None:
        bomb = _dict(data, "round").get("bomb")
        if bomb == "planted" and _dict(self.data, "round").get("bomb") != "planted":
            self.planted_at = time.monotonic()
        self.data = data
        self.touch(changed=True)

    @property
    def moving(self) -> bool:
        data = self.data
        life = _dict(data, "player", "state").get("health") if self.game == "cs2" else _dict(data, "hero").get("health_percent")
        return _dict(data, "round").get("bomb") == "planted" or (isinstance(life, (int, float)) and 0 < life <= 25)

    def frame(self, t: float) -> Frame:
        try:
            return self._strike(t) if self.game == "cs2" else self._dota(t)
        except (TypeError, ValueError, AttributeError):
            return Frame()

    def _strike(self, t: float) -> Frame:
        data, found = self.data, Frame()
        player, turn = _dict(data, "player"), _dict(data, "round")
        if player.get("activity") != "playing" or not _dict(data, "map"):
            return found  # Hauptmenü: Das eigene Licht bleibt
        state = _dict(player, "state")
        team = TEAMS.get(player.get("team"), WHITE)
        found.base = mix(BLACK, team, 0.8)
        life = float(state.get("health") or 0)
        color = mix(RED, GREEN, life / 100)
        if 0 < life <= 25 and t * 2 % 1 > 0.6:
            color = mix(BLACK, color, 0.2)
        _bar(found, NUMBERS, life / 100, color)
        weapon = next((w for w in _dict(player, "weapons").values() if isinstance(w, dict) and w.get("state") in ("active", "reloading")), {})
        if weapon.get("ammo_clip_max"):
            part = _part(weapon.get("ammo_clip"), weapon["ammo_clip_max"])
            _bar(found, FUNCTIONS, part, RED if part <= 0.25 else AMBER if weapon.get("state") == "reloading" else WHITE)
        if turn.get("phase") == "over" and (winner := TEAMS.get(turn.get("win_team"))):
            found.base = winner
        if turn.get("bomb") == "planted":
            # Die Bombe tickt 40 Sekunden, das Blinken wird schneller
            gone = min(40.0, time.monotonic() - self.planted_at)
            on = (gone + gone * gone / 27) % 1 < 0.35
            found.keys.update(dict.fromkeys(PAD, RED if on else BLACK))
            found.base = mix(found.base, RED, 0.75) if on else found.base
        elif turn.get("bomb") == "defused":
            found.keys.update(dict.fromkeys(PAD, BLUE))
        flash, fire = _part(state.get("flashed"), 255), _part(state.get("burning"), 255)
        for strength, tone in ((fire, (255, 70, 0)), (flash, WHITE)):
            if strength > 0:
                found.base = mix(found.base, tone, strength)
                found.keys = {usage: mix(c, tone, strength) for usage, c in found.keys.items()}
        return found

    def _dota(self, t: float) -> Frame:
        data, found = self.data, Frame()
        hero, player = _dict(data, "hero"), _dict(data, "player")
        if "health_percent" not in hero or not _dict(data, "map"):
            return found
        team = TEAMS.get(player.get("team_name"), WHITE)
        found.base = mix(BLACK, team, 0.8)
        if not hero.get("alive", True):
            found.base = (25, 25, 30)
            wait = float(hero.get("respawn_seconds") or 0)
            _bar(found, NUMBERS, min(1.0, wait / 60), (90, 90, 100))
            return found
        life = float(hero["health_percent"])
        strength = 0.25 if 0 < life <= 25 and t * 2 % 1 > 0.6 else 1.0
        _bar(found, NUMBERS, life / 100, mix(BLACK, mix(RED, GREEN, life / 100), strength))
        _bar(found, FUNCTIONS, float(hero.get("mana_percent") or 0) / 100, BLUE)
        if hero.get("smoked"):
            found.base = (90, 0, 160)
        return found


class States:
    def __init__(self, games):
        self.games = games
        self.known: dict[str, State] = {}

    def answer(self, method: str, name: str, body) -> tuple[int, object]:
        if method != "POST" or name not in FILES or not isinstance(body, dict):
            return 404, {}
        state = self.known.get(name)
        if state is None or state.gone:
            self.known[name] = state = State(name)
            self.games.add(state)
        state.take(body)
        return 200, {}
