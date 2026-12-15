# Fantasy League Hub

A stats site for our ESPN fantasy football league (2009–present): league history,
records, the current season, and research tools for the weekly newsletter.

**Status:** in development (launch target: Dec 28, 2026).

## How it works

ESPN API + original spreadsheet → Python pipeline → DuckDB → Astro site (Svelte + D3 graphics) → Cloudflare,
rebuilt automatically every week by GitHub Actions.

## Local setup

```
py -3.14 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env   # then fill in your league ID and ESPN cookies
```

## Build the database

```
.venv\Scripts\python pipeline\fetch_espn.py    # current season from ESPN (--all for every season)
.venv\Scripts\python pipeline\stage_espn.py    # raw ESPN JSON -> data/espn/*.csv
.venv\Scripts\python pipeline\build_db.py      # CSVs -> data/league.duckdb, then data checks
```

One-time steps (already done; their outputs are committed):
`pipeline\stage_sheet.py` (spreadsheet -> `data/sheet/`) and
`pipeline\seed_manual.py` (starting files in `data/manual/`, then edited by hand).

### Where data comes from

| Folder | Contents | Edited by |
|---|---|---|
| `data/espn/` | Cleaned ESPN data | Pipeline |
| `data/sheet/` | Cleaned original spreadsheet | One-time import |
| `data/manual/` | Owner mapping, score-adjustment decisions, corrections | Hand |

Priority when sources disagree: manual > ESPN > spreadsheet. See
[docs/data-repair-guide.md](docs/data-repair-guide.md).

## Day 1 spike

```
.venv\Scripts\python pipeline\spike_fetch.py    # pull a sample of every season from ESPN
.venv\Scripts\python pipeline\spike_report.py   # compare with the spreadsheet
```

Output: `reports/espn_data_availability.md`.
