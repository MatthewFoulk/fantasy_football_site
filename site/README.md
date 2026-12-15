# The site

Astro + Svelte + D3. Four rooms: the Newsletter (The Foulk Times, `/`), the Press Box
(`/season/`), the Fieldhouse (`/history/`) and the Film Room (`/analysis/`).

The site never reads the database. `pipeline/export_site.py` writes everything it needs
to `src/data/*.json`; newsletter issues live in `src/content/newsletters/` and their
illustrations in `src/assets/newsletters/` (see `docs/art-direction.md`).

```sh
npm install
npm run dev       # local preview with live reload
npm run build     # static site in dist/
```

Optional at build time: `PUBLIC_ESPN_LEAGUE_ID` turns each matchup box into a link to
the ESPN box score.
