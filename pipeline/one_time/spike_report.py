"""Day 1 spike report: what ESPN has per season, and how it compares with the spreadsheet.

Reads the raw JSON saved by spike_fetch.py and the original workbook, then writes
  reports/espn_data_availability.md   (summary for review)
  reports/spike_game_mismatches.csv   (every game-level difference)
  reports/spike_season_mismatches.csv (every season-level difference)
"""

import json
from pathlib import Path

import pandas as pd
from espn_api.football.constant import PLAYER_STATS_MAP, POSITION_MAP

ROOT = Path(__file__).resolve().parents[2]  # repo root (this file is in pipeline/one_time/)
RAW = ROOT / "data" / "raw" / "espn"
WORKBOOK = ROOT / "data" / "raw" / "foulk_fantasy_analysis_v2.xlsx"
OUT = ROOT / "reports"
SEASONS = range(2009, 2027)
BYE_TEAM_ID = 26  # spreadsheet-only placeholder in 2024


def load(season, name):
    path = RAW / str(season) / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


# ---------- ESPN parsing ----------

def espn_games(season):
    """One row per team per game, from the schedule with playoff labels."""
    rows = []
    for g in load(season, "matchup_scores").get("schedule", []):
        sides = [s for s in ("home", "away") if s in g]
        for side in sides:
            other = "away" if side == "home" else "home"
            me, opp = g[side], g.get(other)
            winner = g.get("winner")
            if winner in ("UNDECIDED", None):
                result = None
            elif winner == "TIE":
                result = "T"
            else:
                result = "W" if winner.lower() == side else "L"
            rows.append({
                "season": season, "week": g["matchupPeriodId"], "teamId": me["teamId"],
                "opponentTeamId": opp["teamId"] if opp else None,
                "pointsFor": me.get("totalPoints"),
                "pointsAgainst": opp.get("totalPoints") if opp else None,
                "result": result, "tier": g.get("playoffTierType"),
                "adjustment": me.get("adjustment") or 0,
            })
    return pd.DataFrame(rows)


def owner_names(league):
    # real names only; ESPN usernames (displayName) are login handles, never published
    members = {m["id"]: (f"{m.get('firstName', '')} {m.get('lastName', '')}".strip()
                         or "(no name on ESPN account)")
               for m in league.get("members", [])}
    return {t["id"]: members.get(t.get("primaryOwner"), "?") for t in league.get("teams", [])}


def champion(games):
    wb = games[(games.tier == "WINNERS_BRACKET") & (games.result == "W")]
    if wb.empty:
        return None
    final_week = games[games.tier == "WINNERS_BRACKET"].week.max()
    final = wb[wb.week == final_week]
    return int(final.teamId.iloc[0]) if len(final) == 1 else None


def lineup_info(season):
    """Week 1 lineup sample: (entries per team, has player points, has projections)."""
    sched = load(season, "week01_boxscore").get("schedule", [])
    if not sched:
        return 0, False, False
    home = sched[0].get("home", {})
    roster = home.get("rosterForCurrentScoringPeriod") or home.get("rosterForMatchupPeriod") or {}
    entries = roster.get("entries", [])
    stats = [s for e in entries for s in e.get("playerPoolEntry", {}).get("player", {}).get("stats", [])]
    has_points = any(e.get("playerPoolEntry", {}).get("appliedStatTotal") is not None for e in entries)
    has_proj = any(s.get("statSourceId") == 1 for s in stats) or "totalProjectedPoints" in home
    return len(entries), has_points, has_proj


def settings_summary(league):
    s = league.get("settings", {})
    sched = s.get("scheduleSettings", {})
    acq = s.get("acquisitionSettings", {})
    slots = {POSITION_MAP.get(int(k), k): v
             for k, v in s.get("rosterSettings", {}).get("lineupSlotCounts", {}).items() if v}
    scoring = {}
    for item in s.get("scoringSettings", {}).get("scoringItems", []):
        name = PLAYER_STATS_MAP.get(item["statId"], f"stat {item['statId']}")
        overrides = {POSITION_MAP.get(int(k), k): v for k, v in item.get("pointsOverrides", {}).items()}
        scoring[name] = item.get("points") if not overrides else f"{item.get('points')} {overrides}"
    return {
        "teams": s.get("size"),
        "regular season weeks": sched.get("matchupPeriodCount"),
        "playoff teams": sched.get("playoffTeamCount"),
        "playoff seeding tiebreak": sched.get("playoffSeedingRule"),
        "waivers": acq.get("acquisitionType"),
        "FAAB": acq.get("acquisitionBudget") if acq.get("isUsingAcquisitionBudget") else "off",
        "lineup": slots,
        "scoring": scoring,
    }


def diff_settings(prev, cur):
    changes = []
    for key in ("teams", "regular season weeks", "playoff teams", "playoff seeding tiebreak", "waivers", "FAAB"):
        if prev[key] != cur[key]:
            changes.append(f"{key}: {prev[key]} → {cur[key]}")
    for pos in sorted(set(prev["lineup"]) | set(cur["lineup"])):
        a, b = prev["lineup"].get(pos, 0), cur["lineup"].get(pos, 0)
        if a != b:
            changes.append(f"{pos} slots: {a} → {b}")
    for stat in sorted(set(prev["scoring"]) | set(cur["scoring"])):
        a, b = prev["scoring"].get(stat, "none"), cur["scoring"].get(stat, "none")
        if a != b:
            changes.append(f"scoring '{stat}': {a} → {b}")
    return changes


# ---------- spreadsheet ----------

def sheet_data():
    weekly = pd.read_excel(WORKBOOK, sheet_name="WEEKLY_DATA").iloc[:, :12].dropna(subset=["season"])
    season = pd.read_excel(WORKBOOK, sheet_name="SEASON_DATA").dropna(subset=["season"])
    for df in (weekly, season):
        df["season"] = df["season"].astype(int)
    return weekly, season


# ---------- main ----------

def main():
    OUT.mkdir(exist_ok=True)
    weekly, sheet_seasons = sheet_data()
    summary, game_diffs, season_diffs, rule_rows, adjustments = [], [], [], [], []
    prev_settings = None

    for season in SEASONS:
        league = load(season, "league")
        games = espn_games(season)
        played = games[games.result.notna()]
        names = owner_names(league)
        teams = {t["id"]: t for t in league.get("teams", [])}
        champ = champion(games)
        n_lineup, has_pts, has_proj = lineup_info(season)
        tx = load(season, "week04_transactions").get("transactions")
        picks = load(season, "draft").get("draftDetail", {}).get("picks", [])
        tiers = sorted(t for t in games.tier.dropna().unique() if t != "NONE")
        for _, r in games[games.adjustment != 0].iterrows():
            adjustments.append((season, int(r.week), int(r.teamId), names.get(r.teamId, "?"), r.adjustment))

        # game-level comparison with the spreadsheet
        sw = weekly[(weekly.season == season) & (weekly.teamId != BYE_TEAM_ID)]
        merged = played.merge(sw, on=["season", "week", "teamId"], how="outer",
                              suffixes=("_espn", "_sheet"), indicator=True)
        matched = merged[merged._merge == "both"]
        n_score = n_result = 0
        for _, r in merged.iterrows():
            base = {"season": season, "week": r.week, "teamId": r.teamId}
            if r._merge == "left_only":
                game_diffs.append({**base, "issue": "in ESPN, not in spreadsheet",
                                   "espn": r.pointsFor_espn, "sheet": None})
            elif r._merge == "right_only":
                game_diffs.append({**base, "issue": "in spreadsheet, not in ESPN",
                                   "espn": None, "sheet": r.pointsFor_sheet})
            else:
                if abs(r.pointsFor_espn - r.pointsFor_sheet) > 0.01:
                    n_score += 1
                    game_diffs.append({**base, "issue": "score differs",
                                       "espn": r.pointsFor_espn, "sheet": r.pointsFor_sheet})
                if r.opponentTeamId_espn != r.opponentTeamId_sheet:
                    game_diffs.append({**base, "issue": "opponent differs",
                                       "espn": r.opponentTeamId_espn, "sheet": r.opponentTeamId_sheet})
                if r.result_espn != r.result_sheet and r.opponentTeamId_sheet != BYE_TEAM_ID:
                    n_result += 1
                    game_diffs.append({**base, "issue": "result differs",
                                       "espn": r.result_espn, "sheet": r.result_sheet})

        # season-level comparison
        ss = sheet_seasons[sheet_seasons.season == season].set_index("id")
        sheet_champ = None
        for tid, t in teams.items():
            rec = t.get("record", {}).get("overall", {})
            espn_vals = {
                "team name": t.get("name"), "owner": names.get(tid),
                "wins": rec.get("wins"), "losses": rec.get("losses"), "ties": rec.get("ties"),
                "points for": round(rec.get("pointsFor", 0), 2),
                "playoff seed": t.get("playoffSeed"), "final rank": t.get("rankCalculatedFinal"),
            }
            if tid not in ss.index:
                season_diffs.append({"season": season, "teamId": tid, "field": "team",
                                     "espn": "present", "sheet": "missing"})
                continue
            row = ss.loc[tid]
            sheet_vals = {
                "team name": row["name"], "owner": row["primaryOwner"],
                "wins": row["record.overall.wins"], "losses": row["record.overall.losses"],
                "ties": row["record.overall.ties"], "points for": round(row["record.overall.pointsFor"], 2),
                "playoff seed": row["playoffSeed"], "final rank": row["rankCalculatedFinal"],
            }
            for field, ev in espn_vals.items():
                sv = sheet_vals[field]
                same = (str(ev).strip().lower() == str(sv).strip().lower()) if isinstance(ev, str) \
                    else abs(float(ev) - float(sv)) < 0.01
                if not same:
                    season_diffs.append({"season": season, "teamId": tid, "field": field,
                                         "espn": ev, "sheet": sv})
        if len(ss):
            firsts = ss.index[ss.rankCalculatedFinal == 1].tolist()
            sheet_champ = firsts[0] if len(firsts) == 1 else None

        # rule changes from settings
        cur = settings_summary(league)
        if prev_settings:
            for change in diff_settings(prev_settings, cur):
                rule_rows.append((season, change))
        prev_settings = cur

        summary.append({
            "season": season,
            "teams": len(teams),
            "reg weeks": cur["regular season weeks"],
            "games scored": len(played) // 2,
            "games pending": int(games.result.isna().sum()) // 2,
            "playoff labels": "yes" if tiers else "no",
            # bracket winner from ESPN, owner name from the spreadsheet where available
            "champion": (ss.loc[champ, "primaryOwner"] if champ in ss.index
                         else names.get(champ, "—")) if champ else "—",
            "draft picks": len(picks),
            "lineup sample": f"{n_lineup} players" if n_lineup else "none",
            "player pts": "yes" if has_pts else "no",
            "projections": "yes" if has_proj else "no",
            "transactions": "yes" if tx else "no",
            "sheet games matched": f"{len(matched)}/{len(sw)}" if len(sw) else "no sheet data",
            "score diffs": n_score,
            "result diffs": n_result,
            "sheet champion agrees": ("—" if not len(ss) or champ is None
                                      else "yes" if sheet_champ == champ else "NO"),
        })

    pd.DataFrame(game_diffs).to_csv(OUT / "spike_game_mismatches.csv", index=False, lineterminator="\n")
    sdf = pd.DataFrame(season_diffs)
    sdf.to_csv(OUT / "spike_season_mismatches.csv", index=False, lineterminator="\n")
    write_markdown(pd.DataFrame(summary), sdf, rule_rows, len(game_diffs), adjustments)
    print(pd.DataFrame(summary).to_string(index=False))


def write_markdown(summary, sdf, rule_rows, n_game_diffs, adjustments):
    lines = ["# ESPN data availability (Day 1 spike)", "",
             "Generated by `pipeline/spike_report.py` from raw ESPN pulls and the original workbook.", "",
             "## By season", "", summary.to_markdown(index=False), ""]
    lines += ["## Season-level differences vs. spreadsheet (count by field)", ""]
    if len(sdf):
        counts = sdf.pivot_table(index="season", columns="field", values="teamId",
                                 aggfunc="count", fill_value=0)
        lines += [counts.to_markdown(), ""]
    lines += [f"Game-level differences: {n_game_diffs} rows in `spike_game_mismatches.csv`.", "",
              "## Manual score adjustments in ESPN", "",
              "ESPN adds these on top of the real game score; they can flip results and records.", ""]
    lines += [f"- {s} week {w}: team {t} ({n}) {a:+g}" for s, w, t, n, a in adjustments] or ["- none"]
    lines += ["",
              "## Rule changes detected from ESPN settings", ""]
    lines += [f"- **{s}**: {c}" for s, c in rule_rows] or ["- none detected"]
    (OUT / "espn_data_availability.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
