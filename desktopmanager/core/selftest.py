"""``desktopmanager pruefen``: testet die angeschlossene Rapoo-Maus und schreibt einen Bericht ohne Seriennummern."""

from __future__ import annotations

from collections.abc import Callable

from . import rapoo
from .config import History, Journal
from .hid import VID_RAPOO, HidError, HidNode, NoAccess
from .workers import rapoo_id

DPI_BUTTON = "5"


def check_mice(nodes: list[HidNode], say: Callable[[str], None] = print) -> bool:
    """Liest alles und ändert einzelne Werte kurz, um das Schreiben zu prüfen. Danach steht der alte Speicherinhalt da."""
    passed = []
    for node in nodes:
        model = rapoo.find_model(node.pid) if node.vid == VID_RAPOO else None
        if model and model.configurable and (node.has(output=0xBA) or node.has(feature=0x08, page=0xFF00)):
            passed.append(_check(node, model, say))
    if not passed:
        say("Keine einstellbare Rapoo-Maus gefunden. Ist der Empfänger eingesteckt?")
    return bool(passed) and all(passed)


def _check(node: HidNode, model: rapoo.Model, say: Callable[[str], None]) -> bool:
    say(f"Rapoo {model.name}, {node.vid:04x}:{node.pid:04x}, {'Kabel' if model.cable else 'Funk'}")
    if not model.side_wheel:
        return _run(node, model, say)
    # Die Testtasten einer laufenden Seitenrad-Prüfung würden sonst als alter Stand gemerkt und zurückgeschrieben
    journal = Journal(History().folder, f"seitenrad-{rapoo_id(model)}")
    try:
        if not journal.hold() or journal.pending:
            say("  FEHLER: Die Prüfung des Seitenrads ist noch nicht abgeschlossen. Öffne die App und bewege die Maus.")
            return False
        return _run(node, model, say)
    except OSError as error:
        say(f"  FEHLER: {error}")
        return False
    finally:
        journal.release()


def _run(node: HidNode, model: rapoo.Model, say: Callable[[str], None]) -> bool:
    try:
        port = node.open()
    except NoAccess:
        say("  FEHLER: Kein Zugriff. Klicke in der App zuerst auf „Zugriff einrichten“.")
        return False
    except HidError as error:
        say(f"  FEHLER: {error}")
        return False
    try:
        mouse = rapoo.RapooMouse(port, model)
        mouse.detect()
        say(f"  Dialekt {mouse.dialect.name}, Firmware {mouse.firmware() or 'unbekannt'}, Akku {_battery(mouse)}")
        settings = mouse.read_settings()
        image = _image(mouse)
        for name, block in zip(("Leistung", "Sensor", "Tasten"), image.values()):
            say(f"  {name}: {block.hex(' ')}")
        for key, value in settings.items():
            say(f"  {key} = {value}")
        if model.side_wheel:
            say("  Seitenrad-Plätze: " + ", ".join(f"{slot}: {data.hex(' ')}" for slot, data in mouse.side_bytes().items()))
        results = [_probe(mouse, image, key, value, say) for key, value in _changes(mouse.model, settings)]
        return all(results)
    except (rapoo.RapooError, HidError) as error:
        say(f"  FEHLER: {error}")
        return False
    finally:
        port.close()


def _battery(mouse: rapoo.RapooMouse) -> str:
    battery = mouse.battery()
    if not battery:
        return "nur als Meldung"
    return f"{battery.percent} %, lädt" if battery.charging else f"{battery.percent} %"


def _image(mouse: rapoo.RapooMouse) -> dict[int, bytes]:
    blocks = ((rapoo.OFF_RATE, 0x1C), (rapoo.OFF_SENSOR, 0x18), (0, 56))
    return {mouse.base + offset: mouse.read_memory(mouse.base + offset, length) for offset, length in blocks}


def _changes(model: rapoo.Model, now: dict) -> list[tuple[str, object]]:
    """Je Einstellung ein anderer, harmloser Wert."""
    stages, low = list(now["stages"]), model.dpi[0]
    stages[0] = low if stages[0] != low else low + model.dpi[2]
    changes = [
        ("sleep", now["sleep"] + 1 if now["sleep"] < 120 else 119),
        ("lift", now["lift"] + 1 if now["lift"] < 11 else 10),
        ("rate", 1000 if now["rate"] != 1000 else 500),
        ("dpi", {"stages": stages, "stage_count": now["stage_count"], "stage": now["stage"]}),
    ]
    if now["stage_count"] > 1:
        changes.append(("stage", (now["stage"] + 1) % now["stage_count"]))
    if DPI_BUTTON in now["buttons"]:
        action = [7, 0, 0, 0] if now["buttons"][DPI_BUTTON] != [7, 0, 0, 0] else [8, 0, 3, 0]
        changes.append(("buttons", {DPI_BUTTON: action}))
    return changes


def _probe(mouse: rapoo.RapooMouse, image: dict[int, bytes], key: str, value, say: Callable[[str], None]) -> bool:
    try:
        mouse.apply(key, value)
        changed = True
    except (rapoo.RapooError, HidError) as error:
        say(f"  Schreiben {key}: FEHLER: {error}")
        changed = False
    except KeyboardInterrupt:
        _restore(mouse, image)
        raise
    for _ in range(3):
        try:
            _restore(mouse, image)
            break
        except (rapoo.RapooError, HidError) as error:
            problem = error
    else:
        say(f"  ACHTUNG: {key} steht nicht wieder auf dem alten Wert: {problem}")
        return False
    if changed:
        say(f"  Schreiben {key}: OK, zurückgestellt")
    return changed


def _restore(mouse: rapoo.RapooMouse, image: dict[int, bytes]) -> None:
    """Schreibt nur die Stellen zurück, die vom Ausgangszustand abweichen."""
    for (address, before), now in zip(image.items(), _image(mouse).values()):
        for at in range(0, len(before), 4):
            if before[at : at + 4] != now[at : at + 4]:
                mouse.write_memory(address + at, before[at : at + 4])
