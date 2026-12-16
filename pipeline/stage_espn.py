"""Turn raw ESPN responses into clean CSVs (committed, so builds never depend on ESPN history).

Reads data/raw/espn/<season>/{league,matchup_scores}.json and writes data/espn/:
  games.csv         one row per team per game, with ESPN's adjustment kept separate
  team_seasons.csv  one row per team per season (ESPN's own records, for comparison)
  settings.csv      one row per season: league size, schedule, lineup, scoring (JSON)
  playoff_odds.csv  ESPN's playoff odds by week (current season only; a running
                    history, since ESPN only ever shows the latest numbers)

No personal data beyond team names is written: ESPN account names and member IDs stay in raw/.

Usage:  python pipeline/stage_espn.py
"""

import json

import pandas as pd
from espn_api.football.constant import PLAYER_STATS_MAP, POSITION_MAP

from config import ESPN_DIR, RAW_ESPN, current_season, seasons_with_raw, write_staged

# ESPN changed how it stores manual adjustments: in older seasons totalPoints excludes
# the adjustment, in newer seasons it includes it. Verified for 2011 (excluded) and
# 2024 (included); seasons in between have no adjustments, so the cutover is assumed.
ADJUSTMENT_INCLUDED_FROM = 2018


def load(season, name):
    path = RAW_ESPN / str(season) / f"{name}.json"
    if not path.exists():
        raise FileNotFoundError(f"missing {path}; run fetch_espn.py first")
    return json.loads(path.read_text(encoding="utf-8"))


def stage_games(season):
    rows = []
    for g in load(season, "matchup_scores").get("schedule", []):
        for side, other in (("home", "away"), ("away", "home")):
            if side not in g:
                continue
            me, opp = g[side], g.get(other)
            adjustment = me.get("adjustment") or 0.0
            total = me.get("totalPoints") or 0.0
            base = total - adjustment if season >= ADJUSTMENT_INCLUDED_FROM else total
            winner = g.get("winner")
            rows.append({
                "season": season,
                "week": g["matchupPeriodId"],
                "matchup_id": g["id"],
                "team_id": me["teamId"],
                "opponent_id": opp["teamId"] if opp else None,
                "is_home": side == "home",
                "points_base": round(base, 2),       # score from players only
                "adjustment": round(adjustment, 2),  # manual adjustment, if any
                "espn_result": (None if winner in (None, "UNDECIDED") else
                                "T" if winner == "TIE" else
                                "W" if winner.lower() == side else "L"),
                "playoff_tier": g.get("playoffTierType") or "NONE",
                "is_complete": winner not in (None, "UNDECIDED"),
            })
    return rows


def stage_team_seasons(season):
    rows = []
    for t in load(season, "league").get("teams", []):
        rec = t.get("record", {}).get("overall", {})
        rows.append({
            "season": season,
            "team_id": t["id"],
            "team_name": (t.get("name") or "").strip(),
            "abbrev": t.get("abbrev"),
            "playoff_seed": t.get("playoffSeed"),
            "final_rank": t.get("rankCalculatedFinal") or None,
            "draft_day_projected_rank": t.get("draftDayProjectedRank") or None,
            "espn_wins": rec.get("wins"),
            "espn_losses": rec.get("losses"),
            "espn_ties": rec.get("ties"),
            "espn_points_for": round(rec.get("pointsFor", 0), 2),
            "espn_points_against": round(rec.get("pointsAgainst", 0), 2),
            "acquisitions": t.get("transactionCounter", {}).get("acquisitions"),
            "trades": t.get("transactionCounter", {}).get("trades"),
            "logo_type": t.get("logoType"),
        })
    return rows


def stage_settings(season):
    league = load(season, "league")
    s = league.get("settings", {})
    sched = s.get("scheduleSettings", {})
    acq = s.get("acquisitionSettings", {})
    lineup = {POSITION_MAP.get(int(k), k): v
              for k, v in s.get("rosterSettings", {}).get("lineupSlotCounts", {}).items() if v}
    scoring = {}
    for item in s.get("scoringSettings", {}).get("scoringItems", []):
        name = PLAYER_STATS_MAP.get(item["statId"], f"stat_{item['statId']}")
        overrides = {POSITION_MAP.get(int(k), k): v for k, v in item.get("pointsOverrides", {}).items()}
        scoring[name] = {"points": item.get("points"), **({"by_slot": overrides} if overrides else {})}
    return {
        "season": season,
        "team_count": s.get("size"),
        "regular_season_weeks": sched.get("matchupPeriodCount"),
        "playoff_team_count": sched.get("playoffTeamCount"),
        "playoff_seeding_rule": sched.get("playoffSeedingRule"),
        "final_week": league.get("status", {}).get("finalScoringPeriod"),
        "waiver_type": acq.get("acquisitionType"),
        "faab_budget": acq.get("acquisitionBudget") if acq.get("isUsingAcquisitionBudget") else None,
        "lineup_json": json.dumps(lineup, sort_keys=True),
        "scoring_json": json.dumps(scoring, sort_keys=True),
    }


def stage_playoff_odds():
    """Add this week's ESPN playoff odds to playoff_odds.csv, replacing any earlier
    snapshot for the same week. Rows for other weeks and seasons are kept."""
    path = ESPN_DIR / "playoff_odds.csv"
    old = pd.read_csv(path) if path.exists() else pd.DataFrame()
    season = current_season()
    raw = RAW_ESPN / str(season) / "standings.json"
    if not raw.exists():
        return old
    data = json.loads(raw.read_text(encoding="utf-8"))
    # odds are as of the last completed week
    as_of_week = data["status"]["currentMatchupPeriod"] - 1
    rows = [{
        "season": season,
        "as_of_week": as_of_week,
        "team_id": t["id"],
        "playoff_pct": t["currentSimulationResults"]["playoffPct"],
        "division_win_pct": t["currentSimulationResults"]["divisionWinPct"],
        "projected_rank": t["currentSimulationResults"]["rank"],
        "clinch_type": t.get("playoffClinchType"),
    } for t in data["teams"]]
    new = pd.DataFrame(rows)
    if not old.empty:
        old = old[~((old.season == season) & (old.as_of_week == as_of_week))]
    return pd.concat([old, new]).sort_values(["season", "as_of_week", "team_id"])


def main():
    ESPN_DIR.mkdir(parents=True, exist_ok=True)
    games, teams, settings = [], [], []
    staged = seasons_with_raw("league.json")  # other seasons keep their committed rows
    for season in staged:
        games += stage_games(season)
        teams += stage_team_seasons(season)
        settings.append(stage_settings(season))
    print(f"staging seasons {staged[0]}-{staged[-1]}" if len(staged) > 1 else f"staging season {staged[0]}")
    for name, rows in (("games", games), ("team_seasons", teams), ("settings", settings)):
        print(f"data/espn/{name}.csv: {write_staged(name, rows, staged)} rows")
    odds = stage_playoff_odds()
    if not odds.empty:
        odds.to_csv(ESPN_DIR / "playoff_odds.csv", index=False, encoding="utf-8", lineterminator="\n")
        print(f"data/espn/playoff_odds.csv: {len(odds)} rows")


if __name__ == "__main__":
    main()
