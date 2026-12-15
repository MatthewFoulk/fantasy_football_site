"""Export what the website needs from data/league.duckdb to site/src/data/*.json.

The site never reads the database directly: this script is the only bridge, so
what is public is exactly what is written here. The JSON files are committed, so
the site can be built anywhere (Cloudflare, GitHub Actions) without ESPN access.

Writes:
  league.json        every season: size, schedule, champion and runner-up
  owners.json        owner_key -> display name
  scores.json        every completed game score (compact rows), for records and charts
  season_<year>.json teams, every game, and standings after each week
  playoff_odds.json  ESPN's playoff odds by week (saved since 2026 week 14)
  model.json         FFFF projection model (pipeline/model_projections.py): expected score
                     per team-week since 2018 and playoff bracket odds by round

Usage:  python pipeline/export_site.py   (after build_db.py)
"""

import csv
import json

import duckdb

from config import DB_PATH, ROOT, all_seasons

OUT = ROOT / "site" / "src" / "data"


def rows(con, sql, params=None):
    cur = con.execute(sql, params or [])
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def write(name, data):
    path = OUT / name
    path.write_text(json.dumps(data, separators=(",", ":"), default=str), encoding="utf-8", newline="\n")
    print(f"site/src/data/{name}: {path.stat().st_size / 1024:.0f} KB")


def fix_text(s):
    """Undo mojibake in ESPN text: UTF-8 bytes read as Latin-1 ("Ã\xa0 nouveau" -> "à nouveau")."""
    if not isinstance(s, str) or "Ã" not in s:
        return s
    try:
        return s.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return s


def export_season(con, season):
    teams = rows(con, """
        SELECT team_id, team_name, abbrev, owner_key, is_placeholder, playoff_seed, final_rank
        FROM team_seasons WHERE season = ? ORDER BY team_id""", [season])
    for t in teams:
        t["team_name"] = fix_text(t["team_name"])
    games = rows(con, """
        SELECT week, matchup_id, team_id, opponent_id, points, opponent_points, result,
               game_type, is_complete
        FROM games WHERE season = ? AND is_home AND game_type <> 'consolation'
        ORDER BY week, matchup_id""", [season])
    # Regular-season standings after each completed week (placeholder team left out,
    # but games against it still count, as decided for 2024).
    standings = rows(con, """
        WITH g AS (
            SELECT * FROM games
            WHERE season = ? AND game_type = 'regular' AND is_complete AND NOT is_placeholder_team
        ), weeks AS (SELECT DISTINCT week FROM g)
        SELECT w.week AS through_week, g.team_id,
               count(*) FILTER (WHERE result = 'W') AS wins,
               count(*) FILTER (WHERE result = 'L') AS losses,
               count(*) FILTER (WHERE result = 'T') AS ties,
               round(sum(points), 2) AS points_for,
               round(sum(opponent_points), 2) AS points_against
        FROM weeks w JOIN g ON g.week <= w.week
        GROUP BY ALL ORDER BY through_week, wins DESC, points_for DESC""", [season])
    by_week = {}
    for r in standings:
        by_week.setdefault(r.pop("through_week"), []).append(r)
    return {"season": season, "teams": teams, "games": games, "standings": by_week}


def export_model():
    """The projection model's outputs, read from data/model/ (skipped if the model hasn't run)."""
    model = ROOT / "data" / "model"
    if not (model / "model_params.json").exists():
        return
    params = json.loads((model / "model_params.json").read_text(encoding="utf-8"))
    with (model / "team_expectations.csv").open(encoding="utf-8", newline="") as f:
        exp = [[int(r["season"]), int(r["week"]), int(r["team_id"]), float(r["expected"]),
                float(r["espn_best_lineup"]), float(r["team_form"])] for r in csv.DictReader(f)]
    with (model / "bracket_odds.csv").open(encoding="utf-8", newline="") as f:
        bracket = [[int(r["season"]), int(r["as_of_week"]), int(r["team_id"]), int(r["seed"]),
                    float(r["reach_semis"]), float(r["reach_final"]), float(r["win_title"])] for r in csv.DictReader(f)]
    write("model.json", {
        "params": {k: params[k] for k in ("version", "fitted_on", "expected_score", "weights", "game_spread_sd",
                                          "projection_snapshot", "backtest_leave_one_season_out")},
        "expectations": {"columns": ["season", "week", "team_id", "expected", "espn_best_lineup", "team_form"], "rows": exp},
        "bracket": {"columns": ["season", "as_of_week", "team_id", "seed", "reach_semis", "reach_final", "win_title"], "rows": bracket},
    })


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB_PATH), read_only=True)

    write("league.json", rows(con, """
        SELECT season, team_count, regular_season_weeks, playoff_team_count, final_week,
               is_complete, champion_owner_key, champion_team_id, runner_up_owner_key
        FROM seasons ORDER BY season"""))
    write("owners.json", {r["owner_key"]: r["display_name"] for r in rows(con, "SELECT * FROM owners")})

    # Compact: [season, week, team_id, owner_key, points, game_type]
    # Consolation games are left out of everything the site shows or counts.
    scores = con.execute("""
        SELECT season, week, team_id, owner_key, points, game_type FROM games
        WHERE is_complete AND NOT is_placeholder_team AND game_type <> 'consolation'
        ORDER BY season, week, team_id""").fetchall()
    write("scores.json", {"columns": ["season", "week", "team_id", "owner_key", "points", "game_type"],
                          "rows": [list(r) for r in scores]})

    for season in all_seasons():
        write(f"season_{season}.json", export_season(con, season))

    write("playoff_odds.json", rows(con, "SELECT * FROM playoff_odds ORDER BY season, as_of_week, team_id"))
    export_model()


if __name__ == "__main__":
    main()
