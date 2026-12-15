"""Minimal client for ESPN's fantasy football API (private leagues).

Reads credentials from .env (see .env.example). ESPN serves seasons before
2018 from a "leagueHistory" endpoint and later seasons from a "seasons"
endpoint; like the espn_api package, we try the expected one first and fall
back to the other if ESPN refuses.
"""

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


def load_credentials() -> tuple[int, dict]:
    """Return (league_id, cookies) from .env, normalizing the SWID braces."""
    load_dotenv()
    league_id = os.environ.get("ESPN_LEAGUE_ID", "").strip().strip("\"'")
    espn_s2 = os.environ.get("ESPN_S2", "").strip().strip("\"'")
    swid = os.environ.get("ESPN_SWID", "").strip().strip("\"'")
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
