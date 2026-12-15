"""Fetch league data from ESPN and save the raw responses to data/raw/espn/ (gitignored).

Usage:  python pipeline/fetch_espn.py            # current season only (weekly runs)
        python pipeline/fetch_espn.py --all      # every season since 2009
        python pipeline/fetch_espn.py 2024 2025  # specific seasons
"""

import sys

from config import all_seasons, current_season
from espn_client import EspnClient, load_credentials, save_raw

VIEWS = {
    "league": ["mTeam", "mSettings", "mStatus"],
    "matchup_scores": ["mMatchupScore"],  # schedule, scores and playoff labels
}
# ESPN only shows the current playoff odds, so they are fetched (and saved by
# stage_espn.py into a running history) for the current season only.
CURRENT_ONLY_VIEWS = {
    "standings": ["mStandings"],
}


def main(seasons):
    for season in seasons:
        client = EspnClient(*load_credentials(season))
        for name, views in VIEWS.items():
            save_raw(season, name, client.get(season, views))
        if season == current_season():
            for name, views in CURRENT_ONLY_VIEWS.items():
                save_raw(season, name, client.get(season, views))
        print(f"fetched {season}")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--all"]:
        seasons = list(all_seasons())
    else:
        seasons = [int(a) for a in args] or [current_season()]
    main(seasons)
