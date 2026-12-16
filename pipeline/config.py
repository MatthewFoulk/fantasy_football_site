"""League-specific settings and project paths, kept in one place."""

from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_ESPN = ROOT / "data" / "raw" / "espn"      # raw API responses (gitignored)
ESPN_DIR = ROOT / "data" / "espn"              # cleaned ESPN data (committed)
SHEET_DIR = ROOT / "data" / "sheet"            # cleaned spreadsheet data (committed)
MANUAL_DIR = ROOT / "data" / "manual"          # hand-maintained decisions (committed)
WORKBOOK = ROOT / "data" / "raw" / "foulk_fantasy_analysis_v2.xlsx"
DB_PATH = ROOT / "data" / "league.duckdb"      # rebuilt on every run (gitignored)
SQL_DIR = ROOT / "sql"

FIRST_SEASON = 2009
LAST_SPREADSHEET_SEASON = 2025


def current_season(today: date | None = None) -> int:
    """NFL seasons start in September; January games belong to the previous season."""
    today = today or date.today()
    return today.year if today.month >= 8 else today.year - 1


def all_seasons() -> range:
    return range(FIRST_SEASON, current_season() + 1)


def seasons_with_raw(marker: str) -> list[int]:
    """Seasons whose raw ESPN data is on this machine (data/raw/espn/<season>/<marker>).
    Everything locally; on GitHub's servers only what this run fetched (the current season)."""
    return [s for s in all_seasons() if (RAW_ESPN / str(s) / marker).exists()]


def write_staged(name: str, rows: list[dict], staged: list[int]) -> int:
    """Write data/espn/<name>.csv: the seasons staged this run replace their old rows;
    every other season keeps its committed rows, so a run that only has the current
    season's raw data never erases history."""
    import pandas as pd
    out = ESPN_DIR / f"{name}.csv"
    new = pd.DataFrame(rows)
    # whole-number columns print as 2, not 2.0, however many seasons are in the file
    for c in new.columns:
        if new[c].dtype.kind == "f":
            vals = new[c].dropna()
            if len(vals) and (vals == vals.round()).all():
                new[c] = new[c].astype("Int64")
    if out.exists() and out.stat().st_size > 1:
        # read as plain text so kept rows are written back exactly as committed
        old = pd.read_csv(out, dtype=str, keep_default_na=False)
        if "season" in old.columns:
            kept = old[~old.season.isin([str(x) for x in staged])]
            if len(kept):
                # season order only, so rows within a season stay in the order staged
                new = pd.concat([kept, new], ignore_index=True) if len(new) else kept
                new = new.sort_values("season", key=lambda c: c.astype(int), kind="stable")
    new.to_csv(out, index=False, encoding="utf-8", lineterminator="\n")
    return len(new)
