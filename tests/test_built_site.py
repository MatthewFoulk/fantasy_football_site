"""The finished site in site/dist/ (run after `npm run build`; skipped if it isn't built).

Checks links, link previews, the 404 page and that nothing private was published.
"""

import re
from functools import cache
from pathlib import Path

import pytest

from conftest import DIST

pytestmark = pytest.mark.skipif(not (DIST / "index.html").is_file(), reason="site/dist isn't built")

BARE_JOHN = re.compile(r"\bJohn\b(?! [KG]\b)(?! (Kuehler|Gagliano)\b)")


@cache
def pages() -> list[Path]:
    return sorted(DIST.rglob("*.html"))


def text_of(html: str) -> str:
    html = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def test_internal_links_resolve():
    files = {"/" + p.relative_to(DIST).as_posix() for p in DIST.rglob("*") if p.is_file()}
    targets = files | {f[: -len("index.html")] for f in files if f.endswith("index.html")}
    broken = {}
    for page in pages():
        for url in re.findall(r'(?:href|src)="(/[^"#?]*)', page.read_text(encoding="utf-8")):
            if not url.startswith("//") and url not in targets:
                broken.setdefault(url, page.relative_to(DIST).as_posix())
    assert not broken, f"{len(broken)} broken links, e.g. {list(broken.items())[:5]}"


def test_every_page_has_a_link_preview():
    for page in pages():
        html = page.read_text(encoding="utf-8")
        if 'name="robots" content="noindex"' in html:
            continue  # the email copies aren't meant to be shared
        m = re.search(r'<meta property="og:image" content="([^"]+)"', html)
        assert m and m.group(1).startswith("https://"), f"{page.relative_to(DIST)} has no absolute og:image"


def test_404_page_exists():
    html = (DIST / "404.html").read_text(encoding="utf-8")
    assert "Page not found" in html


def test_nothing_private_is_published():
    """No ESPN cookies, league ID or member IDs in any page."""
    private = re.compile(r"espn_s2|SWID|leagueId=\d|\{[0-9A-F]{8}-[0-9A-F]{4}-", re.I)
    for page in pages():
        found = private.search(page.read_text(encoding="utf-8"))
        assert not found, f"{page.relative_to(DIST)} contains {found.group(0)!r}"


def test_scorebook_and_fieldhouse_name_the_johns():
    """Pages built from the data always tell the two Johns apart."""
    for page in pages():
        rel = page.relative_to(DIST).as_posix()
        if not rel.startswith(("season/", "history")):
            continue
        found = BARE_JOHN.search(text_of(page.read_text(encoding="utf-8")))
        assert not found, f"{rel}: bare 'John' in {found.string[max(0, found.start() - 40):found.end() + 20]!r}"
