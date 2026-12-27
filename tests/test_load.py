"""Auslastung und Lautstärke als Licht"""

import math

from test_devices import wait

from desktopmanager.core import load, studio, templates

STAT = "cpu  10 0 10 80 0 0 0 0 0 0\ncpu0 {0} 0 0 {1} 0 0 0 0 0 0\ncpu1 5 0 0 {2} 5 0 0 0 0 0\nintr 5\n"


def test_werte_aus_proc(tmp_path):
    (tmp_path / "meminfo").write_text("MemTotal: 1000 kB\nMemFree: 1 kB\nMemAvailable: 250 kB\n")
    loud, told = [30], []
    watcher = load.Watcher(lambda: told.append(1), lambda: loud[0], str(tmp_path))
    (tmp_path / "stat").write_text(STAT.format(100, 100, 100))
    watcher.measure()
    (tmp_path / "stat").write_text(STAT.format(175, 125, 200))
    watcher.measure()
    assert watcher.now.cores == (0.75, 0.0) and watcher.now.memory == 0.75 and watcher.now.volume == 0.3
    assert watcher.now.turned == math.inf and not told
    loud[0] = 40
    watcher.measure()
    assert watcher.now.turned < 1 and told == [1]
    loud[0] = None  # Soundserver weg
    watcher.measure()
    (tmp_path / "stat").unlink()
    watcher.measure()
    assert watcher.now.volume == 0 and told == [1]


def test_misst_nur_solange_es_gebraucht_wird(monkeypatch):
    watcher = load.Watcher(loudness=lambda: 50)
    monkeypatch.setattr(watcher, "IDLE", 0.1)
    monkeypatch.setattr(watcher, "PACE", 0.02)
    watcher.use()
    wait(lambda: watcher.now.memory > 0)
    wait(lambda: not watcher.active)
    watcher.use()
    watcher.stop()
    assert not watcher.active


def test_lautstaerke_ohne_soundserver(monkeypatch):
    def missing(*_, **__):
        raise FileNotFoundError

    monkeypatch.setattr(load.subprocess, "run", missing)
    assert load.volume() is None
    said = {"get-sink-volume": "Volume: front-left: 1 / 61% / -1 dB", "get-sink-mute": "Mute: no"}
    monkeypatch.setattr(load.subprocess, "run", lambda command, **_: type("Run", (), {"stdout": said[command[1]]}))
    assert load.volume() == 61
    said["get-sink-mute"] = "Mute: yes"
    assert load.volume() == 0


def scene(now, *effects, board="m75"):
    leds = studio.key_leds(board)
    return studio.Scene([studio.layer(e) for e in effects], {"k": leds}, {"k": [0, 0]}, {}, load=lambda t: now), {led: (x, y) for led, x, y in leds}


def test_balken_je_kern_und_speicher():
    found, where = scene(load.Load((1.0, 0.0), 0.5), "cores")
    colors = found.frame(0)["k"]
    right, low = max(x for x, _ in where.values()), max(y for _, y in where.values())
    top_left = next(z for z, (x, y) in where.items() if x < 2 and y < 1)
    top_middle = next(z for z, (x, y) in where.items() if 10 < x < 12 and y < 1)
    assert sum(colors[top_left]) > 200 and sum(colors[top_middle]) < 40
    memory = [z for z, (x, y) in where.items() if x == right]
    assert all(colors[z][2] >= colors[z][0] for z in memory)  # blau
    assert not found.moving and found.measured and low > 4
    many, _ = scene(load.Load(tuple([0.0] * 31 + [1.0]), 0.1), "cores")
    assert many.frame(0)


def test_lautstaerke_nur_beim_drehen():
    quiet, _ = scene(load.Load(volume=0.5), "static", "volume")
    assert len(set(quiet.frame(0)["k"].values())) == 1 and not quiet.moving
    shown, where = scene(load.Load(volume=0.5, turned=0.1), "static", "volume")
    colors = shown.frame(0)["k"]
    left, right = min(where, key=lambda z: where[z][0]), max(where, key=lambda z: where[z][0])
    assert sum(colors[left]) > 150 and colors[right] == (0, 0, 0) and shown.moving


def test_vorlagen_zeigen_etwas():
    for entry in templates.catalog():
        if entry["group"] == "Rechner":
            made = studio.Scene(templates.fit(entry["layers"], ["k"]), {"k": studio.key_leds("full")}, {}, {})
            assert any(sum(c) > 60 for c in made.frame(3)["k"].values()) and made.moving
