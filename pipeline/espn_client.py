"""Minimal client for ESPN's fantasy football API (private leagues).

Reads credentials from .env (see .env.example). ESPN serves seasons before
2018 from a "leagueHistory" endpoint and later seasons from a "seasons"
endpoint; like the espn_api package, we try the expected one first and fall
back to the other if ESPN refuses.
"""

import gzip
import json
import os
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

BASE = "https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl"
RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw" / "espn"


class EspnError(Exception):
    pass


# Seasons that need another manager's cookies (a year the default account wasn't in
# the league). The value names a suffix in .env: ESPN_S2_<suffix> / ESPN_SWID_<suffix>.
COOKIE_PROFILE_BY_SEASON = {2019: "DAD"}


def load_credentials(season: int | None = None) -> tuple[int, dict]:
    """Return (league_id, cookies) from .env, normalizing the SWID braces.

    A season can use another manager's cookies via ESPN_S2_<season> and
    ESPN_SWID_<season>, or via a profile in COOKIE_PROFILE_BY_SEASON; otherwise
    the defaults apply.
    """
    load_dotenv()
    suffixes = [s for s in (season, COOKIE_PROFILE_BY_SEASON.get(season)) if s]

    def env(name):
        for suffix in suffixes:
            value = os.environ.get(f"{name}_{suffix}")
            if value:
                return value.strip().strip("\"'")
        return os.environ.get(name, "").strip().strip("\"'")

    league_id = env("ESPN_LEAGUE_ID")
    espn_s2 = env("ESPN_S2")
    swid = env("ESPN_SWID")
    if not (league_id and espn_s2 and swid):
        raise EspnError("ESPN_LEAGUE_ID, ESPN_S2 and ESPN_SWID must all be set in .env")
    if not swid.startswith("{"):
        swid = "{" + swid + "}"
    return int(league_id), {"espn_s2": espn_s2, "SWID": swid}


class EspnClient:
    def __init__(self, league_id: int, cookies: dict, pause: float = 0.5):
        self.league_id = league_id
        self.cookies = cookies
        self.pause = pause  # be polite: small delay between requests

    def _urls(self, season: int) -> list[str]:
        history = f"{BASE}/leagueHistory/{self.league_id}?seasonId={season}"
        current = f"{BASE}/seasons/{season}/segments/0/leagues/{self.league_id}"
        return [history, current] if season < 2018 else [current, history]

    def get(self, season: int, views: list[str], scoring_period: int | None = None,
            fantasy_filter: dict | None = None) -> dict:
        """Fetch league data for one season. Returns the JSON object."""
        params = [("view", v) for v in views]
        if scoring_period is not None:
            params.append(("scoringPeriodId", scoring_period))
        headers = {"x-fantasy-filter": json.dumps(fantasy_filter)} if fantasy_filter else {}

        last_status = None
        for url in self._urls(season):
            time.sleep(self.pause)
            r = requests.get(url, params=params, headers=headers, cookies=self.cookies, timeout=30)
            last_status = r.status_code
            if r.status_code == 200:
                data = r.json()
                # leagueHistory returns a one-item list
                return data[0] if isinstance(data, list) and data else data
            if r.status_code not in (401, 404):
                break
        raise EspnError(f"season {season}: ESPN returned HTTP {last_status} for views {views}")


def save_raw(season: int, name: str, data: dict) -> Path:
    """Save a raw response under data/raw/espn/<season>/<name>.json (gitignored)."""
    path = RAW_DIR / str(season) / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")
    return path


def save_raw_gz(season: int, name: str, data) -> Path:
    """Compressed variant for bulky data: data/raw/espn/<season>/<name>.json.gz."""
    path = RAW_DIR / str(season) / f"{name}.json.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(data, f)
    return path


def load_raw_gz(season: int, name: str):
    path = RAW_DIR / str(season) / f"{name}.json.gz"
    if not path.exists():
        return None
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)
