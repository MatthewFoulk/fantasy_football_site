# Reports

One-time reports from setting up the data. Nothing regenerates them during the weekly
update; they're kept as a record of what the starting data looked like.

| File | What it is | Made by |
|---|---|---|
| `espn_data_availability.md` | What ESPN still has for each season (2009 on) and how it compares with the original spreadsheet | `pipeline/one_time/spike_report.py` |
| `spike_game_mismatches.csv` | Every game where ESPN and the spreadsheet disagreed | `pipeline/one_time/spike_report.py` |
| `spike_season_mismatches.csv` | Every season total where ESPN and the spreadsheet disagreed | `pipeline/one_time/spike_report.py` |
| `logos_needed.csv` | Team logos that couldn't be downloaded (dead hosts like MySpace and Webshots), to find by hand if wanted | an early version of `pipeline/fetch_logos.py` |

The mismatches were settled by hand; the decisions are in `data/manual/` and explained in
[docs/data-repair-guide.md](../docs/data-repair-guide.md).
