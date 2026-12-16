"""One-time: create the hand-maintained files in data/manual/ from the spreadsheet.

After seeding, these files are edited by hand and never regenerated (the script
refuses to overwrite them). See docs/data-repair-guide.md for what each file is for.

Usage:  python pipeline/one_time/seed_manual.py
"""

import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # find pipeline/config.py from one_time/

from config import LAST_SPREADSHEET_SEASON, MANUAL_DIR, SHEET_DIR

PLACEHOLDER_OWNER = "(no owner)"


def owner_key(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower().replace(" and ", " ")).strip("-")


def write(name, df):
    path = MANUAL_DIR / name
    if path.exists():
        print(f"skip {path.name}: already exists (edit it by hand)")
        return
    df.to_csv(path, index=False, encoding="utf-8", lineterminator="\n")
    print(f"wrote data/manual/{name}: {len(df)} rows")


def main():
    MANUAL_DIR.mkdir(parents=True, exist_ok=True)
    sheet = pd.read_csv(SHEET_DIR / "seasons.csv")
    real = sheet[sheet.owner != PLACEHOLDER_OWNER]

    owners = (real[["owner"]].drop_duplicates()
              .assign(owner_key=lambda d: d.owner.map(owner_key))
              .rename(columns={"owner": "display_name"})[["owner_key", "display_name"]]
              .sort_values("owner_key"))
    write("owners.csv", owners)

    owner_seasons = real.assign(owner_key=real.owner.map(owner_key), source="spreadsheet", note="")
    write("owner_seasons.csv", owner_seasons[["season", "team_id", "owner_key", "source", "note"]])

    placeholders = sheet[sheet.owner == PLACEHOLDER_OWNER][["season", "team_id"]].assign(
        note="Placeholder team for an odd number of teams; scored 85 points every week")
    write("placeholder_teams.csv", placeholders)

    write("score_adjustments.csv", pd.DataFrame([
        *[{"season": 2011, "week": w, "team_id": t, "decision": "ignore",
           "reason": "Commissioner access used after the season to change scores (Matthew)"}
          for w, t in ((5, 2), (8, 2), (8, 4), (10, 2), (10, 10))],
        *[{"season": 2024, "week": w, "team_id": 26, "decision": "keep",
           "reason": "Placeholder team's fixed 85-point score"} for w in range(1, 15)],
    ]))

    write("team_name_alternates.csv", pd.DataFrame([{
        "season": 2020, "team_id": 18, "alternate_name": "Going Allen",
        "note": "Spreadsheet name; ESPN keeps only one name per season ('. .')"}]))

    write("corrections.csv", pd.DataFrame(columns=[
        "table_name", "season", "week", "team_id", "field", "value", "reason"]))

    print(f"owner mapping covers seasons through {LAST_SPREADSHEET_SEASON}; "
          "later seasons carry forward by team ID until confirmed")


if __name__ == "__main__":
    main()
