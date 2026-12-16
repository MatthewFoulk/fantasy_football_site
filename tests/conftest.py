"""Shared helpers for the tests. Run from the repo root:  python -m pytest

The tests read what's committed (site data, newsletter issues, art) and, when it has
been built, the finished site in site/dist/. They never call ESPN.
"""

import json
import re
import sys
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "src" / "data"
ISSUES = ROOT / "site" / "src" / "content" / "newsletters"
ART = ROOT / "site" / "src" / "assets" / "newsletters"
DIST = ROOT / "site" / "dist"

sys.path.insert(0, str(ROOT / "pipeline"))  # so tests can import pipeline modules


def load(name: str):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


@cache
def league() -> list[dict]:
    return load("league.json")


@cache
def season(year: int) -> dict:
    return load(f"season_{year}.json")


def seasons() -> list[int]:
    return [s["season"] for s in league()]


def split_issue(path: Path) -> tuple[str, str]:
    """(front matter, body) of a newsletter issue."""
    text = path.read_text(encoding="utf-8")
    _, front, body = text.split("---\n", 2)
    return front, body


def field(front: str, key: str) -> str | None:
    """A top-level front-matter value, unquoted (enough for these simple files)."""
    m = re.search(rf'^{key}:\s*"?(.*?)"?\s*$', front, re.M)
    return m.group(1) if m else None
