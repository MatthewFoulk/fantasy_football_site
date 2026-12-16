"""Download team logos and keep a history of logo changes.

ESPN stores each team's logo as a link: ESPN-hosted images, or links owners pasted
in over the years (Photobucket, Imgur, MySpace...), many of which no longer load.

  - Every logo link (all seasons) is downloaded once into data/raw/logos/ (gitignored),
    named by the image's content hash. Links that fail are recorded, not retried
    (unless --retry).
  - Current-season logos are re-downloaded on every run, so a changed image at the
    same link is noticed too.
  - data/espn/team_logos.csv     : one row per team-season: host, link fingerprint, status, file
  - data/espn/logo_history.csv   : append-only log of current-season logo changes

Links themselves stay private (data/raw/logos/index.json): old links can contain
people's usernames on other sites. Committed files keep only the website and a
fingerprint of the link, which is enough to notice a change.

Downloads are untrusted files: only real images are kept (checked by their first
bytes, not just the server's word), capped in size, and never opened or executed.

Usage:  python pipeline/fetch_logos.py           # after stage_espn.py
        python pipeline/fetch_logos.py --retry   # also retry links that failed before
"""

import hashlib
import json
import sys
from datetime import date

from urllib.parse import urlparse

import pandas as pd
import requests

from config import ESPN_DIR, RAW_ESPN, ROOT, current_season
from espn_client import load_credentials

LOGO_DIR = ROOT / "data" / "raw" / "logos"
INDEX = LOGO_DIR / "index.json"          # link -> download result (private cache)
HISTORY = ESPN_DIR / "logo_history.csv"
MAX_BYTES = 5_000_000
SIGNATURES = {  # file type by its first bytes
    b"\x89PNG\r\n\x1a\n": "png", b"\xff\xd8\xff": "jpg", b"GIF87a": "gif", b"GIF89a": "gif",
    b"RIFF": "webp", b"<svg": "svg", b"<?xml": "svg",
}


def image_type(data: bytes) -> str | None:
    head = data[:16].lstrip()
    for sig, ext in SIGNATURES.items():
        if head.startswith(sig):
            if ext == "webp" and data[8:12] != b"WEBP":
                return None
            if ext == "svg" and b"<svg" not in data[:1000]:
                return None
            return ext
    return None


def espn_cookies_for(url: str) -> dict | None:
    """Logos uploaded to ESPN need a login. Send the cookies only to ESPN's own servers."""
    parts = urlparse(url)
    if parts.scheme == "https" and (parts.hostname or "").endswith(".espn.com"):
        return load_credentials(current_season())[1]
    return None


def get_following_redirects(url: str, hops: int = 5):
    """Follow redirects by hand so cookies are decided per host at every hop."""
    for _ in range(hops):
        r = requests.get(url, timeout=20, stream=True, headers={"User-Agent": "fantasy-league-hub"},
                         cookies=espn_cookies_for(url), allow_redirects=False)
        if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("Location"):
            url = requests.compat.urljoin(url, r.headers["Location"])
            continue
        return r
    return r


def download(url: str) -> dict:
    try:
        r = get_following_redirects(url)
        if r.status_code != 200:
            return {"status": f"http {r.status_code}"}
        data = r.raw.read(MAX_BYTES + 1, decode_content=True)
        if len(data) > MAX_BYTES:
            return {"status": "too large"}
        ext = image_type(data)
        if not ext:
            return {"status": "not an image"}  # e.g. a dead host's placeholder page
        sha = hashlib.sha256(data).hexdigest()
        LOGO_DIR.mkdir(parents=True, exist_ok=True)
        (LOGO_DIR / f"{sha[:16]}.{ext}").write_bytes(data)
        return {"status": "ok", "file": f"{sha[:16]}.{ext}", "sha256": sha, "bytes": len(data)}
    except requests.RequestException as e:
        return {"status": f"error: {type(e).__name__}"}


def link_id(url: str | None) -> str | None:
    """A short fingerprint of a link: shows when it changes without revealing it."""
    return hashlib.sha256(url.encode()).hexdigest()[:16] if url else None


def logo_links() -> pd.DataFrame:
    """Each team's logo link and type, from the raw ESPN league files on this machine."""
    rows = []
    for path in sorted(RAW_ESPN.glob("*/league.json")):
        league = json.loads(path.read_text(encoding="utf-8"))
        for t in league.get("teams", []):
            rows.append({"season": int(path.parent.name), "team_id": t["id"],
                         "logo_url": t.get("logo"), "logo_type": t.get("logoType")})
    return pd.DataFrame(rows)


def same(a, b) -> bool:
    """Equal, treating two missing values (a team with no logo) as the same."""
    return (pd.isna(a) and pd.isna(b)) or a == b


def main():
    retry = "--retry" in sys.argv
    index = json.loads(INDEX.read_text()) if INDEX.exists() else {}
    season_now = current_season()
    teams = logo_links()  # seasons whose raw ESPN data is on this machine
    current_urls = set(teams[(teams.season == season_now) & teams.logo_url.notna()].logo_url)

    for url in sorted(set(teams.logo_url.dropna())):
        cached = index.get(url)
        if cached is None or url in current_urls or (retry and cached["status"] != "ok"):
            index[url] = download(url)
    LOGO_DIR.mkdir(parents=True, exist_ok=True)
    INDEX.write_text(json.dumps(index, indent=1))

    rows = []
    for t in teams.itertuples():
        url = t.logo_url if isinstance(t.logo_url, str) else None
        info = index.get(url, {}) if url else {}
        rows.append({"season": t.season, "team_id": t.team_id, "logo_type": t.logo_type,
                     "logo_host": urlparse(url).hostname if url else None,
                     "logo_link_id": link_id(url),
                     "status": info.get("status", "no logo"), "file": info.get("file"),
                     "sha256": info.get("sha256")})
    logos = pd.DataFrame(rows)
    out = ESPN_DIR / "team_logos.csv"
    if out.exists():
        kept = pd.read_csv(out)
        # a failed download of a link that downloaded fine before (some hosts refuse
        # GitHub's servers) keeps its last good result instead of flipping to an error
        good = kept[kept.status == "ok"].set_index(["season", "team_id", "logo_link_id"])
        for i, r in logos[logos.status != "ok"].iterrows():
            key = (r.season, r.team_id, r.logo_link_id)
            if r.logo_link_id is not None and key in good.index:
                prev = good.loc[key]
                logos.loc[i, ["status", "file", "sha256"]] = [prev.status, prev.file, prev.sha256]
        # seasons without raw data here (e.g. on GitHub's servers) keep their committed rows
        logos = pd.concat([kept[~kept.season.isin(logos.season)], logos]).sort_values(["season", "team_id"])
    logos.to_csv(out, index=False, encoding="utf-8", lineterminator="\n")

    # change log: a current-season team whose logo (link or image) differs from its last entry
    history = pd.read_csv(HISTORY) if HISTORY.exists() else pd.DataFrame(
        columns=["checked_on", "season", "team_id", "logo_host", "logo_link_id", "sha256", "change"])
    added = []
    for r in logos[logos.season == season_now].itertuples():
        past = history[(history.season == r.season) & (history.team_id == r.team_id)]
        last = past.iloc[-1] if len(past) else None
        if last is None or not same(last.logo_link_id, r.logo_link_id) or not same(last.sha256, r.sha256):
            added.append({"checked_on": date.today().isoformat(), "season": r.season, "team_id": r.team_id,
                          "logo_host": r.logo_host, "logo_link_id": r.logo_link_id, "sha256": r.sha256,
                          "change": "first seen" if last is None else "changed"})
    if added:
        history = pd.concat([history, pd.DataFrame(added)])
        history.to_csv(HISTORY, index=False, encoding="utf-8", lineterminator="\n")

    ok = logos[logos.status == "ok"]
    print(f"logos: {len(index)} links, {sum(v['status'] == 'ok' for v in index.values())} downloaded; "
          f"{len(ok)} of {logos.logo_link_id.notna().sum()} team-seasons with a logo have an image; "
          f"{len(added)} history row(s) added")
    print(logos[logos.logo_link_id.notna()].status.value_counts().to_string())


if __name__ == "__main__":
    main()
