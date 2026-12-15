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

## Day 1 spike

```
.venv\Scripts\python pipeline\spike_fetch.py    # pull a sample of every season from ESPN
.venv\Scripts\python pipeline\spike_report.py   # compare with the spreadsheet
```

Output: `reports/espn_data_availability.md`.
