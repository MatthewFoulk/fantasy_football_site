"""Save ESPN's per-player projections for every remaining week of the current season.

Each run takes a dated snapshot: for the current week through the final week, every
rostered player's projected points for that week, whatever slot he sits in (the model
picks each team's best lineup itself). Projections move during the week with injury
news, so snapshots are kept rather than overwritten.

Raw pull:  data/raw/espn/<season>/projections_<date>.json.gz (gitignored)
Staged:    data/espn/projections.csv (one snapshot per season and date; reruns replace it)

Usage:  python pipeline/fetch_projections.py
"""

import csv
from datetime import date
from pathlib import Path

from config import current_season
from espn_client import EspnClient, load_credentials, save_raw_gz

OUT = Path(__file__).resolve().parent.parent / "data" / "espn" / "projections.csv"
PLAYER_POSITION = {1: "QB", 2: "RB", 3: "WR", 4: "TE", 5: "K", 16: "D/ST"}
FIELDS = ["season", "fetched_on", "from_week", "week", "team_id", "player_id", "player_name",
          "position", "injury_status", "projected_points"]


def projected(player: dict, week: int):
    for s in player.get("stats", []):
        if s.get("scoringPeriodId") == week and s.get("statSourceId") == 1 and s.get("statSplitTypeId") == 1:
            return round(s.get("appliedTotal", 0), 2)
    return None


def main():
    season = current_season()
    client = EspnClient(*load_credentials(season))
    status = client.get(season, ["mStatus", "mSettings"])
    from_week = status["status"]["currentMatchupPeriod"]
    final_week = status["status"].get("finalScoringPeriod") or status["settings"]["scheduleSettings"]["matchupPeriodCount"]
    today = date.today().isoformat()

    raw, rows = {}, []
    for week in range(from_week, final_week + 1):
        data = client.get(season, ["mRoster"], scoring_period=week)
        raw[week] = data
        for team in data.get("teams", []):
            for entry in team.get("roster", {}).get("entries", []):
                p = entry.get("playerPoolEntry", {}).get("player", {})
                rows.append({
                    "season": season, "fetched_on": today, "from_week": from_week, "week": week,
                    "team_id": team["id"], "player_id": p.get("id"), "player_name": p.get("fullName"),
                    "position": PLAYER_POSITION.get(p.get("defaultPositionId")),
                    "injury_status": p.get("injuryStatus"), "projected_points": projected(p, week),
                })
    save_raw_gz(season, f"projections_{today}", raw)

    keep = []
    if OUT.exists():
        with OUT.open(encoding="utf-8", newline="") as f:
            keep = [r for r in csv.DictReader(f) if not (r["season"] == str(season) and r["fetched_on"] == today)]
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(keep + rows)
    print(f"projections: {len(rows)} player-weeks for weeks {from_week}-{final_week} ({today})")


if __name__ == "__main__":
    main()
