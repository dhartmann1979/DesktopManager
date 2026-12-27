"""Handbuch und README passen zu den Bildern und ihren Nummern."""

import importlib.util
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
MANUAL = (ROOT / "docs/HANDBUCH.md").read_text()
README = (ROOT / "README.md").read_text()


@pytest.fixture(scope="module")
def tool():
    spec = importlib.util.spec_from_file_location("bilder", ROOT / "tools/bilder.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_jedes_bild_ist_da_und_kommt_aus_dem_skript(tool):
    made = {*tool.PAGES, "tray", *tool.DESKTOPS, *(f"start-{name}" for name in tool.PLAIN)}
    for folder, text in (("docs", MANUAL), (".", README)):
        for path in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", text):
            assert (ROOT / folder / path).is_file(), path
            assert Path(path).stem in made, path


def test_jede_nummer_im_bild_ist_erklaert(tool):
    shown = dict(re.findall(r"!\[[^\]]*\]\(bilder/([a-z-]+)\.webp\)\n(.*?)(?=\n!\[|\n#|\Z)", MANUAL, re.DOTALL))
    for name, marks in tool.MARKS.items():
        numbers = [int(n) for n in re.findall(r"^(\d+)\. ", shown[name], re.MULTILINE)]
        assert numbers == list(range(1, len(marks) + 1)), name


def test_verweise_im_handbuch_fuehren_zu_ueberschriften():
    titles = {re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-") for title in re.findall(r"^#+ (.+)$", MANUAL, re.MULTILINE)}
    links = re.findall(r"\]\(#([^)]+)\)", MANUAL) + re.findall(r"HANDBUCH\.md#([^)]+)\)", README)
    assert not [link for link in links if link not in titles]
