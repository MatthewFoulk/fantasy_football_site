# Fantasy League Hub

A stats site for our ESPN fantasy football league (2009–present): league history,
records, the current season, and research tools for the weekly newsletter.

**Status:** in development (launch target: Dec 28, 2026).

## Why this exists

I started playing fantasy football when I was 8 years old, and I've played with my
family since 2009. In 2024 I started writing a weekly newsletter to recap each week
and highlight the things I found fun and interesting. The next year I took over as
league manager.

In 2025 I put together a season recap: I analyzed all of the league's historical
data in a massive spreadsheet, then summarized it in a holiday presentation for my
family. In 2026 I wanted to take it further, so I'm building this website as a
permanent home for my newsletters and our league's history.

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
.venv\Scripts\python pipeline\fetch_players.py # rosters, player points, drafts, transactions (--all once)
.venv\Scripts\python pipeline\fetch_projections.py # ESPN projections for the weeks left (dated snapshot)
.venv\Scripts\python pipeline\stage_espn.py    # raw ESPN JSON -> data/espn/*.csv
.venv\Scripts\python pipeline\stage_players.py # raw player data -> data/espn/*.csv
.venv\Scripts\python pipeline\fetch_logos.py   # download team logos, log changes (after stage_espn)
.venv\Scripts\python pipeline\build_db.py      # CSVs -> data/league.duckdb, then data checks
.venv\Scripts\python pipeline\model_projections.py # FFFF projection model -> data/model/ (back-test, odds)
```

## Build the site

```
.venv\Scripts\python pipeline\export_site.py   # database -> site/src/data/*.json (all the site sees)
cd site && npm install && npm run dev          # preview at http://localhost:4321
```

Newsletter issues go in `site/src/content/newsletters/` (one Markdown file each, the email
word for word). Illustrations go through `pipeline\prepare_art.py`; see
[docs/art-direction.md](docs/art-direction.md).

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

## Weekly update (GitHub Actions)

[.github/workflows/weekly-update.yml](.github/workflows/weekly-update.yml) runs every Tuesday
(after Monday night's game) and Thursday (ESPN stat corrections), or by hand from the
Actions tab. It fetches the current season, runs the whole pipeline and its data checks,
checks that the site builds, and commits any changes; the site host redeploys from that commit.

- GitHub's servers have no raw data, so only the current season is re-staged; every
  earlier season keeps its committed rows (`write_staged` in `pipeline/config.py`).
- Needs three repository secrets: `ESPN_LEAGUE_ID`, `ESPN_S2`, `ESPN_SWID`. ESPN cookies
  expire eventually; when the run starts failing on HTTP 401, copy fresh ones from
  espn.com into the secrets.
- A failed run sends GitHub's usual failure email and commits nothing.

## Day 1 spike

```
.venv\Scripts\python pipeline\spike_fetch.py    # pull a sample of every season from ESPN
.venv\Scripts\python pipeline\spike_report.py   # compare with the spreadsheet
```

Output: `reports/espn_data_availability.md`.
