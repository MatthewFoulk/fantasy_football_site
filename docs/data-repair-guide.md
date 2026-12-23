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

### 7. Player data: what to trust, by era
- **2018+:** weekly rosters carry each player's slot, points and projection.
  Starters' points add up to the game score in every game (checked on every build).
- **Before 2018:** roster snapshots have unreliable slots and no points. The
  lineup that actually played is stored on each matchup (with points, but every
  slot code reads "QB"), so starters come from the matchup with a blank slot and
  the rest of the roster is listed as bench without points. ESPN has lost some
  old player records: in 14–27% of 2009–2016 team-weeks a starter is missing, so
  the lineup total falls short of the score. Game scores are unaffected.
- **2019:** needs cookies from a manager who was in the league that season; with
  other cookies, lineups don't reconcile. Fixed: `.env` holds a second manager's
  cookies as `ESPN_S2_DAD` / `ESPN_SWID_DAD`, and `COOKIE_PROFILE_BY_SEASON` in
  `pipeline/espn_client.py` points 2019 at them. All 224 team-weeks now reconcile.

### 8. Current-season-only data
ESPN serves the activity log (adds, drops, lineup moves, team name changes)
and player cards only for the current season. The weekly run saves them; once ESPN
starts a new season, earlier ones are gone.

### 8a. Roster weeks are not a player's season
- **Looks like:** adding up a player's (or a D/ST's) points in `player_weeks` gives
  his season total.
- **Actually:** `player_weeks` only has the weeks he sat on a fantasy roster. In
  2026 week 15 this ranked the Seahawks D/ST above the Vikings, which ESPN has #1.
  The old free-agent snapshot made it worse: it took each player's status on the
  day it ran, not his status that week.
- **Fixed:** `nfl_player_weeks` holds every NFL player's points every week since
  2018, rostered or not (`fantasy_team_id` says who had him). `nfl_player_seasons`
  holds ESPN's own season total and position rank. Season-long totals and ranks
  come from `nfl_player_seasons`; `free_agent_weeks` is now the players no team had
  that week. Data checks confirm roster points match the full feed and that ESPN's
  current-season totals equal the sum of the weeks.

### 9. Team logos
- **Looks like:** a logo link per team-season (back to 2009), but 18 of 68 links
  no longer load: dead hosts (MySpace, Webshots), deleted Photobucket images, or
  pages that aren't images.
- **Uploaded logos need a login:** images uploaded to ESPN return 401 without
  cookies. Cookies are sent only to `*.espn.com` (redirects are followed by hand so
  they never leak to another site).
- **Changes:** the weekly run re-downloads current logos and appends to
  `data/espn/logo_history.csv` when a link or image changes. Teams with no logo
  must compare as "unchanged", or every run logs a false change.
- **Privacy:** old links can contain usernames on other sites, so committed files
  hold only the website and a fingerprint of the link.

### 10. Privacy rules applied during collection
- Direct messages are dropped before saving; league chat is kept in `data/raw/` only.
- Trade proposals and declines are dropped (ESPN shows details only for the
  logged-in owner's).
- ESPN usernames, account IDs and owner-assignment events are never staged.
- ESPN's written player outlooks are kept raw only (ESPN's content).

### 11. 2010 playoffs: the championship doesn't follow the bracket
- **Looks like:** Boynton Beach Goblins (Tom Shorrock, No. 10 seed) win the quarterfinal
  (101–95 over the No. 1 seed) and the semifinal (84–62 over the No. 4 seed), but the
  championship is Ravens Rule (Megan Foulk, No. 6 seed) vs Old Aggie (John Kuehler), 70–87.
  Megan spent the first two weeks in the consolation ladder; Tom drops to consolation
  round 3. ESPN's own 2010 bracket page shows exactly this (checked 2026-12-15), so the
  data is faithful to ESPN.
- **Likely cause:** a commissioner edit of the championship matchup, possibly tied to the
  old division playoff rules (see "To fix later: playoff format history"). Unconfirmed.
- **Decision (default, pending the user's call):** keep ESPN's record as played. The
  bracket logic finds no champion, so the site uses the official champion and the
  championship game actually played (`finalFix` in `site/src/lib/fieldhouse.ts`): John
  Kuehler champion, Megan runner-up, and Tom keeps his two playoff wins.

## What ESPN provides, by year
See `reports/espn_data_availability.md`. In short: scores, playoffs, drafts and
settings for every season since 2009; lineups, projections and transactions 2018+
(2019 via a second manager's cookies); lineups only, without projections, before 2018.

## To fix later: playoff format history

The league's playoff rules changed over the years, and the site doesn't show that yet.

- **Divisions.** For some early seasons the league had two divisions, kids and
  adults, with four playoff spots each. The end year still needs to be looked up.
  This probably explains the seeds that don't match their brackets before 2018
  (a "9" or "10" seed in the 2010 and 2012 quarterfinals).
- **Points wildcard.** In at least one more recent season, the 8th playoff spot
  went to the highest points-for team that hadn't otherwise qualified.
  The year still needs to be found.

When fixed: record each season's format (divisions, wildcard rule) in the data,
show divisions in the Scorebook standings, and mark why each team made the
playoffs (division spot, record, points wildcard). Until then, brackets are built
from the games actually played, so they're right even where ESPN's seeds look odd.
