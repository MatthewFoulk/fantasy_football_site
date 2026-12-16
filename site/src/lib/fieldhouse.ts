// The Fieldhouse's season pages: the champion, final standings with how far each team
// got, and the season's records (top 5 each, the leader ranked against every season since 2009).
// Consolation games are already left out of the site data.
import { getSeason, ownerName, seasons, shortName, teamMap, record, ordinal, type StandingRow } from "./data";
import { topLines, type Entry, type Record } from "./records";
import { history, weeksBySeason } from "./season";
import { playoffView, ROUNDS, type Side } from "./playoffs";

export const metaOf = (season: number) => seasons.find((s) => s.season === season)!;

/** Weekly high (or low) scores: for each regular-season week, the team(s) with the week's
 *  top (or bottom) score; a tie credits everyone tied. One row per team per season, with the weeks. */
export function weeklyHighs(dir: "high" | "low" = "high") {
  const pick = dir === "high" ? Math.max : Math.min;
  const top = new Map<string, number>();  // "season-week" -> top (or bottom) score
  const regWeeks = new Map(seasons.map((m) => [m.season, m.regular_season_weeks]));
  const reg = history().scores.filter((x) => x.week <= regWeeks.get(x.season)!);
  for (const x of reg) {
    const k = `${x.season}-${x.week}`;
    top.set(k, top.has(k) ? pick(top.get(k)!, x.points) : x.points);
  }
  const out = new Map<string, { season: number; team: number; weeks: number[] }>();
  for (const x of reg) {
    if (x.points !== top.get(`${x.season}-${x.week}`)) continue;
    const k = `${x.season}-${x.team_id}`;
    if (!out.has(k)) out.set(k, { season: x.season, team: x.team_id, weeks: [] });
    out.get(k)!.weeks.push(x.week);
  }
  return [...out.values()].map((r) => ({ ...r, weeks: r.weeks.sort((a, b) => a - b) }));
}

/** Longest winning (or losing) streak of each team in each season (regular season + playoffs,
 *  in week order; tied games are skipped). */
export function streaks(kind: "win" | "loss" = "win") {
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
        if (r.won === (kind === "win")) { if (run === 0) start = r.week; run++; if (run > best.length) best = { length: run, from: start, to: r.week }; }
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
  // 2010: ESPN's bracket doesn't line up with its own championship game (the team that
  // won both earlier rounds is not the one that played the final; see the data repair
  // guide). When the bracket finds no champion in a finished season, use the official
  // champion and the championship game it actually played.
  let finalFix: { champ: Side; runner: Side } | null = null;
  if (p && !p.champion && meta.is_complete && meta.champion_team_id != null) {
    const cid = meta.champion_team_id;
    const g = data.games.find((g) => g.week === meta.final_week && g.is_complete && g.game_type === "playoff"
      && (g.team_id === cid || g.opponent_id === cid));
    if (g && g.opponent_id != null) {
      const rid = g.team_id === cid ? g.opponent_id : g.team_id;
      const pts = (id: number) => (id === g.team_id ? g.points : g.opponent_points);
      const side = (id: number, won: boolean): Side => ({ id, seed: teams.get(id)?.playoff_seed ?? 0, name: name(id), full: full(id),
        team: teams.get(id)?.team_name ?? "", points: pts(id), won });
      finalFix = { champ: side(cid, true), runner: side(rid, false) };
      result.set(cid, "Champion");
      result.set(rid, "Runner-up");
    }
  }

  // ---- standings: final order when the season is over, otherwise the latest table ----
  const stWeek = Math.min(lastWeek, reg);
  const st = data.standings[String(stWeek)] ?? [];
  const regPlace = new Map(st.map((r, i) => [r.team_id, i + 1]));
  const rows = st.map((r: StandingRow) => {
    const t = teams.get(r.team_id)!;
    return {
      id: r.team_id, owner: t.owner_key, name: name(r.team_id), team: t.team_name, record: record(r), pf: r.points_for, pa: r.points_against,
      seed: t.playoff_seed && result.has(r.team_id) ? t.playoff_seed : null, regPlace: regPlace.get(r.team_id)!,
      finish: meta.is_complete && t.final_rank ? t.final_rank : regPlace.get(r.team_id)!,
      result: result.get(r.team_id) ?? (meta.is_complete || stWeek >= reg ? "Missed playoffs" : ""),
    };
  }).sort((a, b) => a.finish - b.finish || a.regPlace - b.regPlace);

  // ---- champion ----
  const champ = p?.champion ?? finalFix?.champ ?? null;
  const fin = p?.fin[0];
  const runner = finalFix?.runner ?? (champ && fin?.a && fin.b ? (fin.a.id === champ.id ? fin.b : fin.a) : null);
  const champRow = champ ? rows.find((r) => r.id === champ.id) : null;

  // ---- season records: top 5 within the season; the leader also gets its all-time rank ----
  const { games, scores, tieSeasons } = history();
  const sScores = scores.filter((x) => x.season === season), sGames = games.filter((g) => g.season === season);
  const highs = weeklyHighs(), myHighs = highs.filter((x) => x.season === season);
  const sk = streaks(), mySk = sk.filter((x) => x.season === season);
  const weekLabel = (w: number) => (w <= reg ? `Week ${w}` : ROUNDS[w - reg - 1] ?? `Week ${w}`);
  const href = (w: number) => `/season/${season}/week-${w}/`;
  const allTime = (pool: number[], v: number, dir: "high" | "low", word: string) => {
    const r = rankOf(pool, v, dir);
    return r === 1 ? `All-time ${word}` : `${ordinal(r)} ${word} all-time`;
  };
  const scorePool = scores.map((x) => x.points), marginPool = games.map((g) => g.margin);
  const scoreEntry = (dir: "high" | "low", word: string) => (x: (typeof sScores)[number]): Entry => ({
    value: x.points, show: x.points.toFixed(2), who: name(x.team_id), when: weekLabel(x.week), href: href(x.week),
    note: allTime(scorePool, x.points, dir, word) });
  const gameEntry = (dir: "high" | "low", word: string) => (g: (typeof sGames)[number]): Entry => ({
    value: g.margin, show: g.margin.toFixed(2), who: `${name(g.winner)} over ${name(g.loser)}`,
    when: `${weekLabel(g.week)} · ${g.wPts.toFixed(2)}–${g.lPts.toFixed(2)}`, href: href(g.week), note: allTime(marginPool, g.margin, dir, word) });

  const tieNote = (n: number) => (n ? `Excluding ${n} tied ${n === 1 ? "game" : "games"}` : undefined);
  // listed row by row, so on a wide screen each column is one theme:
  // scoring (highest, lowest), matchups (blowout, closest), performance (streak, weekly highs)
  const recs: Record[] = [
    { label: "Highest score", lines: topLines(sScores.map(scoreEntry("high", "highest")), "high") },
    { label: "Biggest blowout", lines: topLines(sGames.map(gameEntry("high", "largest")), "high") },
    { label: "Longest win streak", lines: topLines(mySk.map((x) => ({ value: x.length, show: `${x.length}`, who: name(x.team),
        when: x.from === x.to ? weekLabel(x.from) : `${weekLabel(x.from)} to ${weekLabel(x.to).toLowerCase()}`, href: href(x.to),
        note: allTime(sk.map((y) => y.length), x.length, "high", "longest") })), "high") },
    { label: "Lowest score", lines: topLines(sScores.map(scoreEntry("low", "lowest")), "low") },
    { label: "Closest game", lines: topLines(sGames.map(gameEntry("low", "closest")), "low"), note: tieNote(tieSeasons.filter((y) => y === season).length) },
    { label: "Most weekly high scores", lines: topLines(myHighs.map((x) => ({ value: x.weeks.length, show: `${x.weeks.length}`, who: name(x.team),
        when: `${x.weeks.length === 1 ? "Week" : "Weeks"} ${x.weeks.join(", ")}`,
        note: allTime(highs.map((y) => y.weeks.length), x.weeks.length, "high", "most") })), "high") },
  ].filter((r) => r.lines.length > 0);

  return {
    meta, complete: !!meta.is_complete, rows, champ, runner, champRow, fullName: champ ? full(champ.id) : "",
    records: recs, weeks: done.map((w) => ({ w, label: w <= reg ? String(w) : ["QF", "SF", "Final"][w - reg - 1], href: href(w) })),
    reg, inPlayoffs: !!p && !champ && lastWeek > reg, bracket: p, finalFix,
  };
}
