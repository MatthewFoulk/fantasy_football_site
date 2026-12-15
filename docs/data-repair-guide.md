# Data repair guide

How this league's history was cleaned up, written so the same problems can be
spotted and fixed in other ESPN leagues. Each entry: what the problem looks like,
how it was detected, and what we decided.

**Sources, in priority order:** manual corrections (`data/manual/`) → ESPN API →
original spreadsheet. Every disagreement is listed in the reconciliation report
for review before anything is overridden.

## Problems found

### 1. Commissioner score adjustments (ESPN)
- **Looks like:** a team with an impossible record or points total (2011: 14–0, 4,448 points).
- **Cause:** ESPN stores manual adjustments separately from the real score
  (`adjustment` on each side of a matchup). Winners and season records include them.
- **Detect:** any matchup side with a non-zero `adjustment`.
- **Decision:** ignore adjustments; results and records are recomputed from real
  game scores. In 2011, Matthew used commissioner access after the season to add
  +1,000 to his own score in weeks 5, 8 and 10 (+200 to John G. in week 8, +999
  to Joe in week 10). Kept as a footnote on the site.

- **Watch out:** ESPN changed how it stores adjustments. Up to at least 2011,
  `totalPoints` excludes the adjustment; by 2024 it includes it (the placeholder's
  85 points are both its total and its adjustment). We assume the switch happened
  in 2018 (`ADJUSTMENT_INCLUDED_FROM` in `pipeline/stage_espn.py`); no adjustments
  exist in between to confirm it.
- **How it's enforced:** every adjustment needs a `keep` or `ignore` decision in
  `data/manual/score_adjustments.csv`, or the build fails. Results in games with an
  ignored adjustment are recomputed from the real scores; all other results come
  from ESPN, which applies its playoff tiebreakers.
- **Effect in 2011:** Matthew's real record is 11–2–1 (a 119–119 tie with Joe in
  week 10, which the spreadsheet recorded as a win for Joe).

### 2. ESPN account ≠ actual owner
- **Looks like:** the wrong person credited with a season (e.g. "chuck k" for Cade
  2012–16, Joe's account for Molly 2018–20, John G.'s account for Jeannie 2011–13).
- **Cause:** ESPN only knows which account managed a team.
- **Detect:** compare ESPN member names with the spreadsheet's owner per team-season.
- **Decision:** owners come from the owner mapping (seeded from the spreadsheet),
  never from ESPN accounts.
- **New seasons:** a season missing from `data/manual/owner_seasons.csv` carries
  forward each team ID's previous owner, and the build warns until someone adds
  confirmed rows. Check ESPN for new accounts first (2026: team 25 moved from
  Molly's account to a new one).

### 3. Team IDs reused by different owners; owners returning with new IDs
- **Looks like:** one team ID with several owners over the years (IDs 3, 10, 11,
  14, 17, 18), or one owner with two IDs (8 owners).
- **Decision:** identify owners by season + team ID through the owner mapping.

### 4. Placeholder team in an odd-sized season (2024)
- **Looks like:** team 26 scoring exactly 85 every week (ESPN stores it as an
  adjustment).
- **Decision:** games against it count in official W–L records, but not in
  scoring records, upsets or beatdowns. Listed in `data/manual/placeholder_teams.csv`.
- **Note:** ESPN gives it 0 points in its consolation games (weeks 15–17); the
  spreadsheet has 85. Irrelevant to stats, so ESPN's values stand.

### 5. Spreadsheet derived values out of date or wrong
- 2025 final ranks were captured before the playoffs finished (champion was right).
- 2011 season tab has Jeff's points off by 200 (game data is correct).
- RULE_CHANGES team counts for 2011, 2012 and 2021 (ESPN: 14 each).
- Emoji in team names garbled by Excel (ESPN has them correctly).
- **Decision:** recompute season values from game data; ESPN wins for names.

### 6. Team names: one per season only
- **Looks like:** spreadsheet and ESPN disagree on a team name (2020 team 18:
  ESPN ". .", spreadsheet "Going Allen").
- **Cause:** ESPN keeps one name per season (probably the final one) and no
  change history.
- **Decision:** ESPN's name is official; the spreadsheet's is kept as an
  alternate name. From 2026, the weekly pull records names every week.

## What ESPN provides, by year
See `reports/espn_data_availability.md`. In short: scores, playoffs, drafts and
settings for every season since 2009; lineups 2009–2018 and 2020+; projections
and transactions 2018 and 2020+; 2019 has scores and playoffs only.
