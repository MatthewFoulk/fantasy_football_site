# Fantasy League Hub

The home of FFFF (Foulk Family Fantasy Football), a family ESPN league played since 2009:
every newsletter issue, this season's scores and standings, and every champion and
league record in the league's history.

**Live site:** https://fantasy-football-site.mewuzhere12.workers.dev/

![The Foulk Times: a newsletter issue with its illustration and sidebar](docs/images/newsletter.webp)

## Why this exists

I started playing fantasy football when I was 8 years old, and I've played with my
family since 2009. In 2024 I started writing a weekly newsletter to recap each week
and highlight the things I found fun and interesting. The next year I took over as
league manager.

In 2025 I put together a season recap: I analyzed all of the league's historical
data in a massive spreadsheet, then summarized it in a holiday presentation for my
family. This website takes that further, as a permanent home for my newsletters and
our league's history.

## What's on the site

The site has four rooms, each with its own look:

- **The Foulk Times** (the newsletter): every issue, word for word as it was emailed,
  laid out like a vintage newspaper. Each issue has a pen-and-ink illustration and a
  sidebar that follows the season: top scores, matchups and standings early on, the
  playoff race down the stretch, the bracket and title odds in the playoffs, and the
  season awards and a link to the Fieldhouse in the final issue. Starting
  with 2026 week 14, each issue also has an email version that pastes straight into Gmail.
- **The Scorebook**: every week of every season. Weekly highlights ranked against
  league history, a scoring chart, standings, season progression and, in the
  playoffs, title odds round by round.
- **The Fieldhouse**: champions' banners, league and postseason record boards, a wall
  of shame, and a page for each season.
- **The Film Room**: deeper analysis (coming soon).

![The Scorebook: weekly highlights, scoring chart and standings](docs/images/scorebook.webp)

![The Fieldhouse: a banner for every champion since 2009](docs/images/fieldhouse.webp)

## How it works

```
ESPN API ─┐
          ├─> Python pipeline ─> DuckDB + data checks ─> JSON ─> Astro site ─> Cloudflare
Original  ┘                                                        ▲
spreadsheet                                Newsletter issues (Markdown) + illustrations
```

- **Data:** about 1,800 games, 26 managers and 59,000 player-weeks, pulled from ESPN's
  API for a private league and reconciled against the original league spreadsheet.
- **Database:** CSVs are loaded into DuckDB, then 17 data checks run on every build:
  every game has both sides, scores agree, every season has exactly one champion,
  every team-season has an owner, and so on.
- **Site:** a static Astro site with Svelte and D3 charts. It never reads the
  database; `pipeline/export_site.py` writes the JSON it needs.
- **Automation:** GitHub Actions runs the whole pipeline every Tuesday (after Monday
  night's game) and Thursday (after ESPN's stat corrections), checks that the site
  builds, and commits the changes. Cloudflare redeploys from that commit.

### Things that took some care

- **Repairing the history.** ESPN's old seasons don't match what really happened. In
  2011, commissioner score adjustments of +1,000 points make one team look 14–0; it
  was really 11–2–1. Every ESPN adjustment has a recorded decision, two managers named
  John are kept apart as John K and John G, and the order of trust when sources
  disagree is manual corrections, then ESPN, then the spreadsheet. See
  [docs/data-repair-guide.md](docs/data-repair-guide.md).
- **Playoff odds.** A small model turns ESPN's projection for each team's best
  possible lineup into a win chance for each matchup, then carries those chances
  through the bracket. Tested on every game since 2018, leaving one season out at a
  time, it picks the winner 61% of the time, compared with 54% for season averages.
- **Illustrations.** Each issue's art is drawn by an image model from a written brief
  and a shared house style ([docs/art-briefs.md](docs/art-briefs.md)). A script locks
  every image to the site's three-color palette so all issues match
  ([docs/art-direction.md](docs/art-direction.md)).

## Built with Claude

I built this site with Claude Code. I decided what the site should be and how it should look and feel, and Claude wrote most of the code and ran it.

**What I did**

- Came up with the concept: the four rooms, the vintage newspaper, the scorebook
  ledger, the banners in the rafters.
- Wrote every newsletters rough draft.
- Reviewed every change in the browser before it was committed.
- Made each issue's illustration in ChatGPT from the briefs.

**What Claude did**

- Built the ESPN pipeline (although I had done this previously in 2025 to create my spreadsheet analysis in 2025), the DuckDB database and its data checks, the Astro site, the odds model and the weekly GitHub Action.
- Wrote the briefs for the illustrations and the script that prepares each image.

## Running it locally

Needs Python 3.14 and Node. ESPN access needs your own league ID and cookies.

```
py -3.14 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env   # then fill in your league ID and ESPN cookies
```

### Build the database

```
.venv\Scripts\python pipeline\fetch_espn.py        # current season from ESPN (--all for every season)
.venv\Scripts\python pipeline\fetch_players.py     # rosters, player points, drafts, transactions (--all once)
.venv\Scripts\python pipeline\fetch_projections.py # ESPN projections for the weeks left
.venv\Scripts\python pipeline\stage_espn.py        # raw ESPN JSON -> data/espn/*.csv
.venv\Scripts\python pipeline\stage_players.py     # raw player data -> data/espn/*.csv
.venv\Scripts\python pipeline\fetch_logos.py       # team logos (after stage_espn)
.venv\Scripts\python pipeline\build_db.py          # CSVs -> data/league.duckdb, then the data checks
.venv\Scripts\python pipeline\model_projections.py # odds model -> data/model/ (back-test, bracket odds)
```

When projections move mid-week, `.venv\Scripts\python pipeline\refresh_odds.py` refreshes
the projections, reruns the odds model and updates the site data in one step.

### Build the site

```
.venv\Scripts\python pipeline\export_site.py   # database -> site/src/data/*.json
cd site && npm install && npm run dev          # preview at http://localhost:4321
```

Newsletter issues go in `site/src/content/newsletters/`, one Markdown file each.
Illustrations go through `pipeline\prepare_art.py`; see
[docs/art-direction.md](docs/art-direction.md).

### Where the data comes from

| Folder | Contents | Edited by |
|---|---|---|
| `data/espn/` | Cleaned ESPN data | Pipeline |
| `data/sheet/` | Cleaned original spreadsheet | One-time import (`pipeline\one_time\stage_sheet.py`) |
| `data/manual/` | Owner mapping, score-adjustment decisions, corrections | Hand |

### One-time scripts

`pipeline/one_time/` keeps the scripts that set the data up the first time: the original
spreadsheet import (`stage_sheet.py`), the hand-edited starting files in `data/manual/`
(`seed_manual.py`), and the day 1 survey of what ESPN still has (`spike_fetch.py`,
`spike_report.py`, with their output in [reports/](reports/README.md)). They need two
extra packages: `pip install -r requirements-one-time.txt`.

### Tests

```
.venv\Scripts\python -m pytest -q
```

The tests check the site data (games, owners, champions, title odds), every newsletter
issue (front matter, art files, stat callouts, John K and John G in headlines and decks)
and, once `npm run build` has run, the finished site (links, link previews, the 404 page,
nothing private published, the two Johns told apart, and every page fitting a phone
screen with no sideways scrolling, newsletter tables included). The phone check opens
each page in headless Chrome, so it needs `.venv\Scripts\python -m playwright install
chromium` once; it is skipped without it. Run the tests after `npm run build` before
pushing a newsletter. They run on every push to main
([tests.yml](.github/workflows/tests.yml)) and in the weekly update, which commits
nothing if a test fails.

### Weekly update

[.github/workflows/weekly-update.yml](.github/workflows/weekly-update.yml) also runs by
hand from the Actions tab.

- GitHub's servers have no raw data, so only the current season is re-staged; earlier
  seasons keep their committed rows (`write_staged` in `pipeline/config.py`).
- It needs three repository secrets: `ESPN_LEAGUE_ID`, `ESPN_S2` and `ESPN_SWID`. ESPN
  cookies expire eventually; when the run starts failing with HTTP 401, copy fresh
  ones from espn.com into the secrets.
- A failed run sends GitHub's usual failure email and commits nothing.

## Docs

| Doc | What it covers |
|---|---|
| [docs/newsletter-voice.md](docs/newsletter-voice.md) | How the newsletter is written and fact-checked |
| [docs/data-repair-guide.md](docs/data-repair-guide.md) | How ESPN's history was repaired, and why |
| [docs/art-direction.md](docs/art-direction.md) | The illustration style and image pipeline |
| [docs/art-briefs.md](docs/art-briefs.md) | The brief for every issue's illustration |
| [docs/draft-analysis.md](docs/draft-analysis.md) | Does draft position or draft quality decide the season? |
