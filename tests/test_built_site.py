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


# ---- newsletter sidebar: the cards change with the stage of the season ----

def rail_of(issue_id: str) -> str:
    html = (DIST / "times" / issue_id / "index.html").read_text(encoding="utf-8")
    m = re.search(r'<aside class="rail[^"]*"[^>]*>(.*?)</aside>', html, re.S)
    assert m, f"{issue_id}: no sidebar"
    return m.group(1)


def card_titles(rail: str) -> list[str]:
    """The sidebar's card titles, with each week's accolades and scores named by kind
    (an issue covering two weeks has one of each per week; repeats are folded)."""
    out = []
    for h in re.findall(r"<h2\b[^>]*>(.*?)</h2>", rail, re.S):
        t = text_of(h).strip()
        t = ("accolades" if re.fullmatch(r"Week \d+ accolades", t)
             else "matchups" if re.fullmatch(r"Week \d+ matchup scores", t)
             else "awards" if t.endswith("season awards")
             else "highlights" if t.endswith("highlights") else t)
        if not out or out[-1] != t:
            out.append(t)
    return out


def expected_cards(week: int, reg: int, final: int, quoted_odds: bool) -> list[str]:
    if week <= 3:
        return ["accolades", "matchups", "Season so far"]
    if week < reg - 3:
        return (["accolades", "matchups", "The playoff race"] if quoted_odds
                else ["accolades", "matchups", "Standings", "Streaks and records"])
    if week < reg:
        return ["accolades", "matchups", "The playoff race"]
    if week == reg:
        return ["accolades", "matchups", "Final standings", "The bracket is set"]
    if week >= final:
        return ["awards", "The bracket"]
    return ["The bracket", "highlights", "Title odds"]


def test_sidebar_cards_follow_the_stage_of_the_season():
    from conftest import ISSUES, league, split_issue, field
    meta = {s["season"]: s for s in league()}
    for path in sorted(ISSUES.glob("*.md")):
        front, _ = split_issue(path)
        if re.search(r"^sidebar:", front, re.M):
            continue  # set by hand in the issue
        yr, wk = int(field(front, "season")), int(field(front, "week"))
        reg, final = meta[yr]["regular_season_weeks"], meta[yr]["final_week"]
        want = expected_cards(wk, reg, final, bool(re.search(r"^playoff_odds:", front, re.M)))
        rail = rail_of(path.stem)
        got = card_titles(rail)
        if wk >= final:
            assert f'href="/history/{yr}/"' in rail, f"{path.stem}: no Fieldhouse link"
        if want[-1] == "Streaks and records" and len(got) == len(want) - 1:
            got.append("Streaks and records")  # renders nothing when nobody has a streak of three or more
        assert got == want, (path.stem, got)


def test_playoff_bracket_card_shows_only_the_eight_team_bracket():
    from conftest import ISSUES, league, split_issue, field
    meta = {s["season"]: s for s in league()}
    for path in sorted(ISSUES.glob("*.md")):
        front, _ = split_issue(path)
        yr, wk = int(field(front, "season")), int(field(front, "week"))
        if wk <= meta[yr]["regular_season_weeks"]:
            continue
        rail = rail_of(path.stem)
        card = re.search(r'<section class="card pbr[^"]*"[^>]*>(.*?)</section>', rail, re.S)
        assert card, f"{path.stem}: no bracket card"
        assert len(re.findall(r'<li class="game', card.group(1))) == 7, f"{path.stem}: bracket should have 4 + 2 + 1 games"
        seeds = [int(s) for s in re.findall(r'<span class="seed"[^>]*>(\d+)</span>', card.group(1))]
        assert seeds and all(1 <= s <= 8 for s in seeds), f"{path.stem}: a team outside the top 8 is in the bracket"
