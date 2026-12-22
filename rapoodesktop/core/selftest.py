"""``rapoodesktop pruefen``: testet die angeschlossene Rapoo-Maus und schreibt einen Bericht ohne Seriennummern."""

from __future__ import annotations

from collections.abc import Callable

from . import rapoo
from .hid import VID_RAPOO, HidError, HidNode, NoAccess

# Unauffällige Werte, die sich gefahrlos um eins ändern und zurückstellen lassen
PROBES = (("sleep", 2, 120), ("lift", 1, 11))


def check_mice(nodes: list[HidNode], say: Callable[[str], None] = print) -> bool:
    """Liest alles und ändert zwei Werte kurz, um das Schreiben zu prüfen. Danach steht der alte Wert wieder da."""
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
        say(f"  Dialekt {mouse.dialect.name}, Firmware {mouse.firmware() or 'unbekannt'}, Akku {mouse.battery()}")
        for name, offset, length in (("Leistung", rapoo.OFF_RATE, 0x1C), ("Sensor", rapoo.OFF_SENSOR, 0x18), ("Tasten", 0, 56)):
            say(f"  {name}: {mouse.read_memory(mouse.base + offset, length).hex(' ')}")
        settings = mouse.read_settings()
        for key, value in settings.items():
            say(f"  {key} = {value}")
        results = [_probe(mouse, settings, *probe, say) for probe in PROBES]
        return all(results)
    except (rapoo.RapooError, HidError) as error:
        say(f"  FEHLER: {error}")
        return False
    finally:
        port.close()


def _probe(mouse: rapoo.RapooMouse, settings: dict, key: str, low: int, high: int, say: Callable[[str], None]) -> bool:
    before = settings[key]
    if not low <= before <= high:
        say(f"  Schreiben {key}: übersprungen, Ausgangswert {before} ist ungewöhnlich")
        return False
    try:
        mouse.apply(key, before + 1 if before < high else before - 1)
        changed = True
    except rapoo.RapooError as error:
        say(f"  Schreiben {key}: FEHLER: {error}")
        changed = False
    for _ in range(3):
        try:
            mouse.apply(key, before)
            break
        except rapoo.RapooError as error:
            problem = error
    else:
        say(f"  ACHTUNG: {key} steht nicht wieder auf {before}: {problem}")
        return False
    if changed:
        say(f"  Schreiben {key}: OK, wieder auf {before}")
    return changed
