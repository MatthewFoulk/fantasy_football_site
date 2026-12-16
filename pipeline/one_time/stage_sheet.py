"""One-time: convert the original workbook into clean CSVs in data/sheet/ (committed).

The workbook itself is never committed. Run this locally whenever the workbook changes.
Only source sheets are imported (WEEKLY_DATA, SEASON_DATA, RULE_CHANGES); derived
analysis sheets are rebuilt in SQL instead.

Usage:  python pipeline/one_time/stage_sheet.py
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # find pipeline/config.py from one_time/

from config import SHEET_DIR, WORKBOOK


def weekly():
    df = pd.read_excel(WORKBOOK, sheet_name="WEEKLY_DATA").iloc[:, :12].dropna(subset=["season"])
    return pd.DataFrame({
        "season": df.season.astype(int),
        "week": df.week.astype(int),
        "team_id": df.teamId.astype(int),
        "opponent_id": df.opponentTeamId.astype(int),
        "is_home": df.isHome.astype(bool),
        "points_for": df.pointsFor,
        "points_against": df.pointsAgainst,
        "result": df.result,
        "playoff_tier": df.playoffTierType,
    }).sort_values(["season", "week", "team_id"])


def seasons():
    df = pd.read_excel(WORKBOOK, sheet_name="SEASON_DATA").dropna(subset=["season"])
    return pd.DataFrame({
        "season": df.season.astype(int),
        "team_id": df.id.astype(int),
        "abbrev": df.abbrev,
        "team_name": df["name"].str.strip(),
        "owner": df.primaryOwner.str.strip(),
        "playoff_seed": df.playoffSeed,
        "final_rank": df.rankCalculatedFinal,
        "draft_order": df.draftOrder,
        "wins": df["record.overall.wins"],
        "losses": df["record.overall.losses"],
        "ties": df["record.overall.ties"],
        "points_for": df["record.overall.pointsFor"],
        "points_against": df["record.overall.pointsAgainst"],
    }).sort_values(["season", "team_id"])


def rule_changes():
    """The sheet alternates a 'year | team count' row with an optional notes row for that year."""
    raw = pd.read_excel(WORKBOOK, sheet_name="RULE_CHANGES", header=None).iloc[1:, :2]
    rows, current = [], None
    for first, second in raw.itertuples(index=False):
        if pd.isna(first):
            continue
        if isinstance(first, (int, float)):
            current = {"season": int(first), "team_count": second, "notes": ""}
            rows.append(current)
        elif current is not None:
            notes = str(first).replace('"', "").strip()
            current["notes"] = "; ".join(
                line.strip(" -") for line in notes.splitlines() if line.strip(" -"))
    return pd.DataFrame(rows).sort_values("season")


def main():
    SHEET_DIR.mkdir(parents=True, exist_ok=True)
    for name, df in (("weekly", weekly()), ("seasons", seasons()), ("rule_changes", rule_changes())):
        df.to_csv(SHEET_DIR / f"{name}.csv", index=False, encoding="utf-8", lineterminator="\n")
        print(f"data/sheet/{name}.csv: {len(df)} rows")


if __name__ == "__main__":
    main()
