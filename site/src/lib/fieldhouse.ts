// The Fieldhouse's season pages: the champion, final standings with how far each team
// got, and the season's highlights ranked against every season since 2009.
// Consolation games are already left out of the site data.
import { getSeason, ownerName, seasons, shortName, teamMap, record, type StandingRow } from "./data";
import { history, weeksBySeason } from "./season";
import { playoffView, ROUNDS } from "./playoffs";

export const metaOf = (season: number) => seasons.find((s) => s.season === season)!;

/** Final regular-season standings of every season that finished its regular season. */
function finalStandings() {
  return seasons.flatMap((m) => {
    const rows = getSeason(m.season).standings[String(m.regular_season_weeks)];
    return rows ? rows.map((r) => ({ season: m.season, ...r, pct: (r.wins + r.ties / 2) / Math.max(1, r.wins + r.losses + r.ties) })) : [];
  });
}

/** Longest winning streak of each team in each season (regular season + playoffs, in week order). */
function streaks() {
  const out: { season: number; team: number; length: number; from: number; to: number }[] = [];
  for (const m of seasons) {
    const byTeam = new Map<number, { week: number; won: boolean }[]>();
    for (const g of history().games.filter((g) => g.season === m.season)) {
      for (const [t, won] of [[g.winner, true], [g.loser, false]] as [number, boolean][]) {
        if (!byTeam.has(t)) byTeam.set(t, []);
        byTeam.get(t)!.push({ week: g.week, won });
      }
    }
    for (const [team, rs] of byTeam) {
      rs.sort((a, b) => a.week - b.week);
      let best = { length: 0, from: 0, to: 0 }, run = 0, start = 0;
      for (const r of rs) {
        if (r.won) { if (run === 0) start = r.week; run++; if (run > best.length) best = { length: run, from: start, to: r.week }; }
        else run = 0;
      }
      if (best.length) out.push({ season: m.season, team, ...best });
    }
  }
  return out;
}

const rankOf = (pool: number[], v: number, dir: "high" | "low") => pool.filter((p) => (dir === "high" ? p > v : p < v)).length + 1;

export function seasonPage(season: number) {
  const meta = metaOf(season);
  const data = getSeason(season);
  const teams = teamMap(data);
  const reg = meta.regular_season_weeks;
  const done = weeksBySeason()[season] ?? [];
  const lastWeek = done.at(-1) ?? 1;
  const name = (id: number) => shortName(teams.get(id)?.owner_key);
  const full = (id: number) => (teams.get(id)?.owner_key ? ownerName(teams.get(id)!.owner_key) : teams.get(id)?.team_name ?? "");

  // ---- playoffs: how far each team got ----
  const p = done.some((w) => w > reg) || lastWeek >= reg ? playoffView(season, Math.max(lastWeek, reg)) : null;
  const result = new Map<number, string>();
  if (p) {
    for (const g of p.qf) for (const s of [g.a, g.b]) if (s) result.set(s.id, "Playoffs");
    [p.qf, p.sf, p.fin].forEach((round, i) => {
      for (const g of round) if (g.played) {
        const loser = g.a!.won ? g.b! : g.a!;
        result.set(loser.id, i === 2 ? "Runner-up" : `Lost ${ROUNDS[i].toLowerCase().replace(/s$/, "")}`);
      }
    });
    if (p.champion) result.set(p.champion.id, "Champion");
  }

  // ---- standings: final order when the season is over, otherwise the latest table ----
  const stWeek = Math.min(lastWeek, reg);
  const st = data.standings[String(stWeek)] ?? [];
  const regPlace = new Map(st.map((r, i) => [r.team_id, i + 1]));
  const rows = st.map((r: StandingRow) => {
    const t = teams.get(r.team_id)!;
    return {
      id: r.team_id, name: name(r.team_id), team: t.team_name, record: record(r), pf: r.points_for, pa: r.points_against,
      seed: t.playoff_seed && result.has(r.team_id) ? t.playoff_seed : null, regPlace: regPlace.get(r.team_id)!,
      finish: meta.is_complete && t.final_rank ? t.final_rank : regPlace.get(r.team_id)!,
      result: result.get(r.team_id) ?? (meta.is_complete || stWeek >= reg ? "Missed playoffs" : ""),
    };
  }).sort((a, b) => a.finish - b.finish || a.regPlace - b.regPlace);

  // ---- champion ----
  const champ = p?.champion ?? null;
  const fin = p?.fin[0];
  const runner = champ && fin?.a && fin.b ? (fin.a.id === champ.id ? fin.b : fin.a) : null;
  const champRow = champ ? rows.find((r) => r.id === champ.id) : null;

  // ---- highlights, each ranked against every season ----
  const { games, scores } = history();
  const sScores = scores.filter((x) => x.season === season), sGames = games.filter((g) => g.season === season);
  const pick = <T,>(xs: T[], v: (x: T) => number, dir: "high" | "low") =>
    xs.length ? xs.reduce((a, b) => ((dir === "high" ? v(b) > v(a) : v(b) < v(a)) ? b : a)) : null;
  const hi = pick(sScores, (x) => x.points, "high"), lo = pick(sScores, (x) => x.points, "low");
  const blow = pick(sGames, (g) => g.margin, "high"), close = pick(sGames, (g) => g.margin, "low");
  const fs = finalStandings(), mine = fs.filter((r) => r.season === season);
  const bestRec = stWeek >= reg ? pick(mine, (r) => r.pct * 10000 + r.points_for / 1e4, "high") : null;
  const mostPts = stWeek >= reg ? pick(mine, (r) => r.points_for, "high") : null;
  const sk = streaks(), streak = pick(sk.filter((x) => x.season === season), (x) => x.length * 100 - x.from / 100, "high");
  const weekLabel = (w: number) => (w <= reg ? `Week ${w}` : ROUNDS[w - reg - 1] ?? `Week ${w}`);
  const href = (w: number) => `/season/${season}/week-${w}/`;

  type HL = { title: string; value: string; who: string; detail: string; allTime: number; word: string; href: string };
  const hls: HL[] = [];
  if (hi) hls.push({ title: "Highest score", value: hi.points.toFixed(2), who: name(hi.team_id), detail: weekLabel(hi.week),
    allTime: rankOf(scores.map((x) => x.points), hi.points, "high"), word: "highest", href: href(hi.week) });
  if (lo) hls.push({ title: "Lowest score", value: lo.points.toFixed(2), who: name(lo.team_id), detail: weekLabel(lo.week),
    allTime: rankOf(scores.map((x) => x.points), lo.points, "low"), word: "lowest", href: href(lo.week) });
  if (blow) hls.push({ title: "Biggest blowout", value: blow.margin.toFixed(2), who: `${name(blow.winner)} over ${name(blow.loser)}`,
    detail: `${weekLabel(blow.week)} · ${blow.wPts.toFixed(2)}–${blow.lPts.toFixed(2)}`, allTime: rankOf(games.map((g) => g.margin), blow.margin, "high"), word: "largest", href: href(blow.week) });
  if (close) hls.push({ title: "Closest game", value: close.margin.toFixed(2), who: `${name(close.winner)} over ${name(close.loser)}`,
    detail: `${weekLabel(close.week)} · ${close.wPts.toFixed(2)}–${close.lPts.toFixed(2)}`, allTime: rankOf(games.map((g) => g.margin), close.margin, "low"), word: "closest", href: href(close.week) });
  if (bestRec) hls.push({ title: "Best record", value: record(bestRec), who: name(bestRec.team_id), detail: "Regular season",
    allTime: rankOf(fs.map((r) => r.pct), bestRec.pct, "high"), word: "best", href: href(reg) });
  if (mostPts) hls.push({ title: "Most points", value: mostPts.points_for.toFixed(0), who: name(mostPts.team_id), detail: "Regular season",
    allTime: rankOf(fs.map((r) => r.points_for), mostPts.points_for, "high"), word: "most", href: href(reg) });
  if (streak) hls.push({ title: "Longest win streak", value: `${streak.length}`, who: name(streak.team),
    detail: `${weekLabel(streak.from)} to ${weekLabel(streak.to).toLowerCase()}`, allTime: rankOf(sk.map((x) => x.length), streak.length, "high"), word: "longest", href: href(streak.to) });

  return {
    meta, complete: !!meta.is_complete, rows, champ, runner, champRow, fullName: champ ? full(champ.id) : "",
    highlights: hls, weeks: done.map((w) => ({ w, label: w <= reg ? String(w) : ["QF", "SF", "Final"][w - reg - 1], href: href(w) })),
    reg, inPlayoffs: !!p && !champ && lastWeek > reg,
  };
}
