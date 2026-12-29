"""Newsletter issues: front matter, art files, stat callouts and house naming rules."""

import re

import pytest

from conftest import ART, ISSUES, field, split_issue

ISSUE_FILES = sorted(ISSUES.glob("*.md"))
IDS = [p.stem for p in ISSUE_FILES]
BARE_JOHN = re.compile(r"\bJohn\b(?! [KG]\b)(?! (Kuehler|Gagliano)\b)")


@pytest.mark.parametrize("path", ISSUE_FILES, ids=IDS)
def test_file_name_matches_season_and_week(path):
    front, _ = split_issue(path)
    assert path.stem == f"{field(front, 'season')}-week-{int(field(front, 'week')):02d}"


@pytest.mark.parametrize("path", ISSUE_FILES, ids=IDS)
def test_has_headline_deck_and_hero(path):
    front, body = split_issue(path)
    for key in ("headline", "deck", "lead"):
        assert field(front, key), f"missing {key}"
    assert re.search(r"^hero:\n  brief: \".+\"\n  alt: \".+\"", front, re.M), "hero needs a brief and alt text"
    lead = field(front, "lead")
    assert re.search(rf"^## {re.escape(lead)}\s*$", body, re.M), f"lead {lead!r} isn't a ## heading in the issue"


@pytest.mark.parametrize("path", ISSUE_FILES, ids=IDS)
def test_art_files_exist(path):
    front, _ = split_issue(path)
    for name in re.findall(r"^\s+file: (\S+)\s*$", front, re.M):
        assert (ART / path.stem / name).is_file(), f"{name} is listed but not in {ART.name}/{path.stem}/"


@pytest.mark.parametrize("path", ISSUE_FILES, ids=IDS)
def test_stat_callouts_point_at_spots(path):
    front, body = split_issue(path)
    spots = set(re.findall(r"^  ([a-z]+):\n    brief:", front, re.M))
    for key in re.findall(r"\{\{stat [^}|]+\|[^}|]+\|\s*([a-z-]+)\s*(?:\|[^}]*)?\}\}", body):
        assert key in spots, f"stat callout uses spot {key!r}, which isn't in the front matter"


@pytest.mark.parametrize("path", ISSUE_FILES, ids=IDS)
def test_headline_deck_name_the_johns(path):
    """Text written for the site never says a bare "John" (the email text stays as sent)."""
    front, _ = split_issue(path)
    for key in ("headline", "deck", "lead", "subject_hook"):
        value = field(front, key) or ""
        assert not BARE_JOHN.search(value), f"{key} has a bare 'John': {value!r}"


def test_placeholder_art_exists():
    for name in ("hero.webp", "spot.webp"):
        assert (ART / "_placeholder" / name).is_file()
