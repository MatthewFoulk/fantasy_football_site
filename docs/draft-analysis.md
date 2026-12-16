# Draft impact analysis (December 2026)

Saved for later: a possible Film Room page or an offseason newsletter data dig.
Script: `analysis/draft_impact.py` (run from the repo root; reads data/espn and site/src/data).

**Scope:** 255 team-seasons, 2009–2026. Playoff numbers use the 241 team-seasons through 2025 (2026's postseason wasn't finished).

**How draft quality is measured:** the regular-season starter points each team's draft picks scored, for any team that started them. This separates "drafted well" from "kept and played their picks". Each draft is ranked within its season, so 12- and 16-team years compare fairly.

## 1. Where you pick barely matters

| First-round slot | Win % | Playoff rate | Titles |
|---|---|---|---|
| 1–3 | .507 | 57% | 4 |
| 4–6 | .496 | 62% | 2 |
| 7–9 | .538 | 63% | 4 |
| 10–12 | .495 | 59% | 6 |
| 13–16 | .459 | 39% | 1 |

- Slot vs win %: Spearman −0.07, close to zero.
- The No. 1 pick has won 2 of 17 titles (Tom 2023, Jeff 2025) and makes the playoffs at about the normal rate.
- The only real penalty is picking 13th–16th, which only happens in 16-team years.

## 2. How well you pick matters a lot

| Draft quality, within the season | Win % | Playoff rate | Playoff wins per season | Titles |
|---|---|---|---|---|
| Top 25% | .625 | 91% | 0.96 | 11 |
| Upper-middle | .511 | 59% | 0.54 | 3 |
| Lower-middle | .484 | 53% | 0.24 | 1 |
| Bottom 25% | .385 | 24% | 0.21 | 2 |

- Draft talent vs win %: Spearman 0.446.
- Counting only picks the team kept and started, the top quarter has 8 titles.
- The share of a team's points that came from its own draft barely relates to win % (≈ 0.06).

## 3. A strong draft isn't required to win it all

- Champions with weak drafts: Jean 2011 and 2022 (10th-best draft both years), Matt 2015 (12th of 14).
- Jean drafts in the bottom 40% on average but has a .571 career win % and three titles: the best in-season manager.
- Matt's drafts average in the bottom quarter; career win % .528.

## 4. Autodraft (2019 on; ESPN has no flag for 2024)

| | Team-seasons | Win % | Playoff rate |
|---|---|---|---|
| Drafted themselves | 36 | .525 | 74% |
| Mostly autodrafted | 60 | .485 | 49% |

The autodrafted teams' drafts rated slightly *better*, so the gap likely reflects in-season attention, not the picks. Small samples.

## 5. Notable drafts and drafters

- Best draft ever: John G 2014, 1.6× the season average. Won the title.
- 2026: Megan and Andrew had the top drafts. Cade had the worst, yet went 9–5 and made the playoffs.
- Best drafters (5+ seasons): Jeff (beats 74% of the league on average; best win % of anyone with 5+ seasons), then Kelly and Andrew.
- Lowest-rated drafters: John K and Matt.

## Caveats

- Correlation, not causation: good drafters may also be more active managers.
- Before 2018 the data only has starters, so a pick who sat on the bench all year counts as 0.
