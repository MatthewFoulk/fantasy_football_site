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
