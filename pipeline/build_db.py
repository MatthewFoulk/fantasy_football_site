"""Rebuild the DuckDB database from committed CSVs, then run the data checks.

Runs every sql/*.sql file in name order against a fresh data/league.duckdb.
Exits with an error if any check with severity 'error' fails.

Usage:  python pipeline/build_db.py
"""

import os
import sys

import duckdb

from config import DB_PATH, ROOT, SQL_DIR


def main() -> int:
    os.chdir(ROOT)  # SQL files use paths relative to the project root
    DB_PATH.unlink(missing_ok=True)
    con = duckdb.connect(str(DB_PATH))
    for sql_file in sorted(SQL_DIR.glob("*.sql")):
        con.execute(sql_file.read_text(encoding="utf-8"))
        print(f"ran {sql_file.name}")

    checks = con.execute(
        "SELECT severity, check_name, failures, example FROM data_checks "
        "ORDER BY severity, failures = 0, check_name").fetchall()
    print("\nData checks:")
    errors = 0
    for severity, name, failures, example in checks:
        status = "ok  " if failures == 0 else ("FAIL" if severity == "error" else "warn")
        detail = f" ({failures}, e.g. {example})" if failures else ""
        print(f"  {status} {name}{detail}")
        errors += severity == "error" and failures > 0

    tables = con.execute(
        "SELECT table_name, estimated_size FROM duckdb_tables() "
        "WHERE table_name IN ('owners','team_seasons','games','seasons','standings',"
        "'player_weeks','draft_picks','transactions','nfl_player_weeks','nfl_player_seasons',"
        "'free_agent_weeks','activity',"
        "'team_name_changes','player_cards','team_logos','logo_history') "
        "ORDER BY table_name").fetchall()
    print("\nCore tables: " + ", ".join(f"{t} ({n})" for t, n in tables))
    con.close()
    if errors:
        print(f"\n{errors} check(s) failed")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
