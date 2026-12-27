"""Zu jedem Modell gehört eine Zeichnung, die es auch gibt."""

import re
from pathlib import Path

import pytest

import desktopmanager
from desktopmanager.core import art
from desktopmanager.core.keys import boards

SHAPES = set(re.findall(r"^    (\w+): \{", (Path(desktopmanager.__file__).parent / "qml/components/shapes.js").read_text(), re.MULTILINE))


def test_every_rule_leads_to_a_drawing():
    source = Path(art.__file__).read_text()
    named = set(re.findall(r'"([a-z0-9-]+)"\)', source))
    assert {"slim", "long", "ergo", "mmo", "ball", "vertical"} <= SHAPES
    assert named <= SHAPES | set(boards())


@pytest.mark.parametrize(("vendor", "kind", "name", "form"), [
    ("logitech", "keyboard", "G915 LIGHTSPEED", "g915"), ("logitech", "keyboard", "G915 TKL", "g915-tkl"),
    ("razer", "mouse", "Razer Naga V2 Pro", "mmo"), ("logitech", "mouse", "MX Vertical", "vertical"),
    ("logitech", "mouse", "MX Master 3S", "master"),
    ("rapoo", "mouse", "Rapoo VT0 Pro 4K", "vt0pro"), ("rapoo", "mouse", "Rapoo VT0", "slim"),
    ("razer", "mouse", "Razer Basilisk V3 Pro", "basilisk"), ("razer", "mouse", "Razer Cobra", "cobra"), ("razer", "mouse", "Razer Viper Mini", "slim"),
    ("rapoo", "mouse", "Rapoo VT0 Mini 4K", "slim"), ("rapoo", "mouse", "Rapoo VT0 MAX", "slim"),
])
def test_known_models(vendor, kind, name, form):
    assert art.of(vendor, kind, name) == form


def test_unknown_names_still_get_a_drawing():
    assert art.of("rapoo", "mouse", "") in SHAPES
    assert art.of("razer", "keyboard", "Neu") in boards()


@pytest.mark.parametrize("form", ["60", "65", "75", "m75", "tkl", "full", "laptop", "g915", "g915-tkl"])
def test_keys_do_not_overlap(form):
    keys = boards()[form]["keys"]
    assert len({k["zone"] for k in keys}) == len(keys)
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            apart = (a["x"] + a["w"] <= b["x"] + 1e-6 or b["x"] + b["w"] <= a["x"] + 1e-6
                     or a["y"] + a["h"] <= b["y"] + 1e-6 or b["y"] + b["h"] <= a["y"] + 1e-6)
            assert apart, (form, a["label"], b["label"])


def test_brand_set_is_complete():
    root = Path(desktopmanager.__file__).parent.parent
    icons = root / "packaging/icons/hicolor"
    assert {p.parent.parent.name for p in icons.glob("*/apps/*")} >= {"16x16", "48x48", "256x256", "scalable", "symbolic"}
    assert (root / "desktopmanager/assets/desktopmanager.svg").read_text() == (icons / "scalable/apps/desktopmanager.svg").read_text()


def test_release_notes_exist_for_this_version():
    changes = (Path(desktopmanager.__file__).parent.parent / "CHANGELOG.md").read_text()
    assert f"\n## {desktopmanager.__version__}\n" in changes
