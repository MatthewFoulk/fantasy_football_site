"""Day 1 spike: pull a sample of everything ESPN offers for each season.

Saves raw JSON to data/raw/espn/<season>/ (gitignored). Run one_time/spike_report.py
afterwards to summarize what's available.

Usage:  python pipeline/one_time/spike_fetch.py                         # all seasons 2009-2026
        python pipeline/one_time/spike_fetch.py 2025 2026               # specific seasons
        python pipeline/one_time/spike_fetch.py --probe matchup_scores  # one kind of data
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # find pipeline/config.py from one_time/

from espn_client import EspnClient, EspnError, load_credentials, save_raw

ALL_SEASONS = range(2009, 2027)

# name -> (views, scoring period, filter); one sample per kind of data
PROBES = {
    "league": (["mTeam", "mSettings", "mStatus", "mMatchup", "mStandings"], None, None),
    # full schedule with playoff bracket labels (mMatchup alone omits them)
    "matchup_scores": (["mMatchupScore"], None, None),
    "draft": (["mDraftDetail"], None, None),
    # week 1 lineups, player scores and projections
    "week01_boxscore": (["mMatchupScore", "mScoreboard"], 1,
                        {"schedule": {"filterMatchupPeriodIds": {"value": [1]}}}),
    # week 4 adds/drops/trades
    "week04_transactions": (["mTransactions2"], 4, None),
}


def main(seasons, probes):
    for season in seasons:
        client = EspnClient(*load_credentials(season))  # some seasons need another manager's cookies
        for name in probes:
            views, period, flt = PROBES[name]
            try:
                data = client.get(season, views, scoring_period=period, fantasy_filter=flt)
                save_raw(season, name, data)
                print(f"{season} {name:20s} ok   ({len(str(data)):>9,} chars)")
            except EspnError as e:
                save_raw(season, name, {"_error": str(e)})
                print(f"{season} {name:20s} FAIL {e}")


if __name__ == "__main__":
    args = sys.argv[1:]
    probes = list(PROBES)
    if "--probe" in args:
        i = args.index("--probe")
        probes = [args[i + 1]]
        del args[i:i + 2]
    main([int(a) for a in args] or ALL_SEASONS, probes)
