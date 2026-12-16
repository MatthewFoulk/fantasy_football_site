// The Fieldhouse's all-time boards: the Record Board (career, season, single game), the
// Postseason board, and the Wall of Shame. Every list is a top 5 with shared ranks for ties.
//
// Rules: win %, career wins, all-play and weekly high/low scores count the regular season
// only. Postseason numbers count the championship bracket only (consolation games are not
// in the site data). Streaks run within one season, regular season and playoffs together.
// Playoff streaks and droughts run over the seasons a manager played: a year away from the
// league neither breaks nor extends them. The season in progress counts once its regular
// season is over (making the bracket counts as a playoff appearance).
import { seasons, getSeason, teamMap, ownerName, shortName, fmt } from "./data";
import { history } from "./season";
import { seasonPage, streaks, weeklyHighs } from "./fieldhouse";
import { ROUNDS } from "./playoffs";
import { topLines, type Entry, type Record } from "./records";

const pct3 = (p: number) => p.toFixed(3).replace(/^0/, "");
const wlt = (w: number, l: number, t = 0) => `${w}–${l}${t ? `–${t}` : ""}`;
const span = (a: number, b: number) => (a === b ? `${a}` : `${a}–${b}`);
const regOf = new Map(seasons.map((m) => [m.season, m.regular_season_weeks]));
const ownerOf = (season: number, team: number) => teamMap(getSeason(season)).get(team)?.owner_key ?? null;
const teamName = (season: number, team: number) => teamMap(getSeason(season)).get(team)?.team_name ?? "";
const full = (season: number, team: number) => ownerName(ownerOf(season, team));
const short = (season: number, team: number) => shortName(ownerOf(season, team));
/** for a team-season, as named in a folded tie: "Molly 2021" */
const shortYear = (season: number, team: number) => `${short(season, team)} ${season}`;
const ownerYear = (owner: string, season: number) => `${shortName(owner)} ${season}`;
const weekName = (season: number, week: number) => {
  const reg = regOf.get(season)!;
  return week <= reg ? `week ${week}` : ROUNDS[week - reg - 1]?.toLowerCase() ?? `week ${week}`;
};
const weekHref = (season: number, week: number) => `/season/${season}/week-${week}/`;
const seasonHref = (season: number) => `/history/${season}/`;
const latest = seasons.at(-1)!.season;

// ---------------------------------------------------------------- regular seasons
/** Final regular-season standings of every season whose regular season is over. */
const seasonRows = seasons.flatMap((m) => {
  const rows = getSeason(m.season).standings[String(m.regular_season_weeks)];
  if (!rows) return [];
  const tm = teamMap(getSeason(m.season));
  return rows.flatMap((r) => {
    const t = tm.get(r.team_id);
    if (!t?.owner_key || t.is_placeholder) return [];
    const g = r.wins + r.losses + r.ties;
    return [{ season: m.season, team: r.team_id, owner: t.owner_key, teamName: t.team_name, ...r,
      pct: (r.wins + r.ties / 2) / g, games: g }];
  });
});

const careers = new Map<string, { w: number; l: number; t: number; n: number }>();
for (const r of seasonRows) {
  const c = careers.get(r.owner) ?? { w: 0, l: 0, t: 0, n: 0 };
  c.w += r.wins; c.l += r.losses; c.t += r.ties; c.n += 1; careers.set(r.owner, c);
}
const careerPct = (c: { w: number; l: number; t: number }) => (c.w + c.t / 2) / (c.w + c.l + c.t);

/** All-play: every regular-season week, each team against every other team's score. */
function allPlay() {
  const done = new Set(seasonRows.map((r) => r.season));
  const byWeek = new Map<string, { team: number; points: number }[]>();
  for (const x of history().scores) {
    if (!done.has(x.season) || x.week > regOf.get(x.season)!) continue;
    const k = `${x.season}-${x.week}`;
    if (!byWeek.has(k)) byWeek.set(k, []);
    byWeek.get(k)!.push({ team: x.team_id, points: x.points });
  }
  const rec = new Map<string, { season: number; team: number; w: number; l: number; t: number }>();
  for (const [k, xs] of byWeek) {
    const season = Number(k.split("-")[0]);
    for (const a of xs) {
      const key = `${season}-${a.team}`;
      const r = rec.get(key) ?? { season, team: a.team, w: 0, l: 0, t: 0 };
      for (const b of xs) if (b !== a) { if (a.points > b.points) r.w++; else if (a.points < b.points) r.l++; else r.t++; }
      rec.set(key, r);
    }
  }
  return [...rec.values()];
}

// ---------------------------------------------------------------- playoffs
type Trip = { season: number; owner: string; team: number; made: boolean };
const trips: Trip[] = [];
const po = new Map<string, { w: number; l: number; apps: number; semis: number; finals: number; titles: number }>();
const poOf = (o: string) => po.get(o) ?? (po.set(o, { w: 0, l: 0, apps: 0, semis: 0, finals: 0, titles: 0 }), po.get(o)!);
const titleYears = new Map<string, number[]>();

for (const m of seasons) {
  const v = seasonPage(m.season);
  const p = v.bracket;
  if (!v.rows.some((r) => r.result)) continue;  // regular season not over yet
  for (const r of v.rows) {
    if (!r.owner) continue;
    const made = r.result !== "" && r.result !== "Missed playoffs";
    trips.push({ season: m.season, owner: r.owner, team: r.id, made });
    if (made) poOf(r.owner).apps++;
  }
  if (!p) continue;
  const sides = (games: typeof p.qf) => games.flatMap((g) => [g.a, g.b]).filter((x): x is NonNullable<typeof x> => !!x);
  for (const s of sides(p.sf)) { const o = ownerOf(m.season, s.id); if (o) poOf(o).semis++; }
  // finals and titles: the official champion and runner-up (the banners' source)
  if (m.is_complete && m.champion_owner_key) {
    const o = m.champion_owner_key;
    poOf(o).titles++; poOf(o).finals++;
    titleYears.set(o, [...(titleYears.get(o) ?? []), m.season]);
    if (m.runner_up_owner_key) poOf(m.runner_up_owner_key).finals++;
  }
  const played = [...p.qf, ...p.sf, ...p.fin].filter((g) => g.played && g.a && g.b)
    .map((g) => (g.a!.won ? [g.a!, g.b!] : [g.b!, g.a!]));
  if (v.finalFix) played.push([v.finalFix.champ, v.finalFix.runner]);
  for (const [win, lose] of played) {
    const wo = ownerOf(m.season, win.id), lo = ownerOf(m.season, lose.id);
    if (wo) poOf(wo).w++;
    if (lo) poOf(lo).l++;
  }
}

/** Longest run of seasons played with (or without) a playoff trip, per owner. */
function runs(made: boolean) {
  const byOwner = new Map<string, Trip[]>();
  for (const t of trips) byOwner.set(t.owner, [...(byOwner.get(t.owner) ?? []), t]);
  return [...byOwner].flatMap(([owner, ts]) => {
    ts.sort((a, b) => a.season - b.season);
    let best = { length: 0, from: 0, to: 0 }, run = 0, start = 0;
    for (const t of ts) {
      if (t.made === made) { if (run === 0) start = t.season; run++; if (run > best.length) best = { length: run, from: start, to: t.season }; }
      else run = 0;
    }
    const active = best.length > 0 && best.to === ts.at(-1)!.season && best.to === latest;
    return best.length ? [{ owner, ...best, active }] : [];
  });
}

// ---------------------------------------------------------------- entries
const { games, scores, ties } = history();
const scoreEntry = (x: (typeof scores)[number]): Entry => ({
  value: x.points, show: fmt(x.points), who: full(x.season, x.team_id),
  when: `${x.season} · ${weekName(x.season, x.week)} · ${teamName(x.season, x.team_id)}`, href: weekHref(x.season, x.week) });
const gameEntry = (g: (typeof games)[number]): Entry => ({
  value: g.margin, show: fmt(g.margin), who: `${short(g.season, g.winner)} over ${short(g.season, g.loser)}`,
  when: `${g.season} · ${weekName(g.season, g.week)} · ${fmt(g.wPts)}–${fmt(g.lPts)}`, href: weekHref(g.season, g.week) });
const streakEntry = (x: ReturnType<typeof streaks>[number]): Entry => ({
  value: x.length, show: `${x.length}`, who: full(x.season, x.team), short: shortYear(x.season, x.team),
  when: `${x.season} · ${x.from === x.to ? weekName(x.season, x.from) : `${weekName(x.season, x.from)} to ${weekName(x.season, x.to)}`}`,
  href: seasonHref(x.season) });
const careerHighs = new Map<string, { n: number; seasons: Set<number> }>();
for (const x of weeklyHighs("high")) {
  const o = ownerOf(x.season, x.team); if (!o) continue;
  const c = careerHighs.get(o) ?? { n: 0, seasons: new Set() };
  c.n += x.weeks.length; c.seasons.add(x.season); careerHighs.set(o, c);
}

// ---------------------------------------------------------------- the boards
// Each board lists its records row by row, so on a wide screen each column is one theme.

/** Record Board: Career | Season | Single game */
export const recordBoard: Record[] = [
  { label: "Most career wins", lines: topLines([...careers].map(([k, c]) => ({
      value: c.w, show: String(c.w), who: ownerName(k), short: shortName(k), when: `${wlt(c.w, c.l, c.t)} over ${c.n} seasons` })), "high") },
  { label: "Best regular season record", lines: topLines(seasonRows.map((r) => ({
      value: r.pct, show: wlt(r.wins, r.losses, r.ties), who: ownerName(r.owner), short: ownerYear(r.owner, r.season),
      when: `${r.season} · ${r.teamName}`, href: seasonHref(r.season) })), "high") },
  { label: "Highest score", lines: topLines(scores.map(scoreEntry), "high") },

  { label: "Best career win %", lines: topLines([...careers].filter(([, c]) => c.n >= 3).map(([k, c]) => ({
      value: careerPct(c), show: pct3(careerPct(c)), who: ownerName(k), short: shortName(k), when: `${wlt(c.w, c.l, c.t)} over ${c.n} seasons` })), "high") },
  { label: "Best single-season all-play", lines: topLines(allPlay().map((r) => {
      const p = (r.w + r.t / 2) / (r.w + r.l + r.t);
      return { value: p, show: pct3(p), who: full(r.season, r.team), short: shortYear(r.season, r.team),
        when: `${r.season} · ${wlt(r.w, r.l, r.t)} against the league`, href: seasonHref(r.season) };
    }), "high") },
  { label: "Biggest blowout", lines: topLines(games.map(gameEntry), "high", undefined, "games") },

  { label: "Most career weekly high scores", lines: topLines([...careerHighs].map(([k, c]) => ({
      value: c.n, show: String(c.n), who: ownerName(k), short: shortName(k),
      when: `over ${careers.get(k)?.n ?? c.seasons.size} seasons` })), "high") },
  { label: "Longest win streak", lines: topLines(streaks("win").map(streakEntry), "high") },
  { label: "Closest game", lines: topLines(games.map(gameEntry), "low", undefined, "games"),
    note: `Excluding ${ties} tied games` },
];

/** Postseason: Titles | Getting there | Winning there (semifinals on the last row) */
const poRows = [...po];
export const postseasonBoard: Record[] = [
  { label: "Most championships", lines: topLines([...titleYears].map(([k, ys]) => ({
      value: ys.length, show: String(ys.length), who: ownerName(k), short: shortName(k), when: ys.join(", ") })), "high") },
  { label: "Most playoff appearances", lines: topLines(poRows.filter(([, r]) => r.apps).map(([k, r]) => ({
      value: r.apps, show: String(r.apps), who: ownerName(k), short: shortName(k), when: `in ${careers.get(k)?.n ?? 0} seasons` })), "high") },
  { label: "Most playoff wins", lines: topLines(poRows.filter(([, r]) => r.w).map(([k, r]) => ({
      value: r.w, show: String(r.w), who: ownerName(k), short: shortName(k), when: `${wlt(r.w, r.l)} in the playoffs` })), "high") },

  { label: "Most championship appearances", lines: topLines(poRows.filter(([, r]) => r.finals).map(([k, r]) => ({
      value: r.finals, show: String(r.finals), who: ownerName(k), short: shortName(k),
      when: `Won ${r.titles}, lost ${r.finals - r.titles}` })), "high") },
  { label: "Most consecutive playoff appearances", lines: topLines(runs(true).map((x) => ({
      value: x.length, show: String(x.length), who: ownerName(x.owner), short: shortName(x.owner),
      when: `${span(x.from, x.to)}${x.active ? " · active" : ""}` })), "high") },
  { label: "Best playoff win %", lines: topLines(poRows.filter(([, r]) => r.w + r.l >= 5).map(([k, r]) => ({
      value: r.w / (r.w + r.l), show: pct3(r.w / (r.w + r.l)), who: ownerName(k), short: shortName(k),
      when: `${wlt(r.w, r.l)} (5+ playoff games)` })), "high") },

  { label: "Most semifinal appearances", lines: topLines(poRows.filter(([, r]) => r.semis).map(([k, r]) => ({
      value: r.semis, show: String(r.semis), who: ownerName(k), short: shortName(k), when: `in ${r.apps} playoff appearances` })), "high") },
];

/** Wall of Shame: Career | Season | Single game */
const everWon = new Set(titleYears.keys());
const played = new Map<string, number[]>();
for (const t of trips) played.set(t.owner, [...(played.get(t.owner) ?? []), t.season]);

export const shameBoard: Record[] = [
  { label: "Most seasons without a title", lines: topLines([...played].filter(([k]) => !everWon.has(k)).map(([k, ys]) => ({
      value: ys.length, show: String(ys.length), who: ownerName(k), short: shortName(k),
      when: `${span(Math.min(...ys), Math.max(...ys))}${ys.includes(latest) ? " · still trying" : ""}` })), "high") },
  { label: "Longest losing streak", lines: topLines(streaks("loss").map(streakEntry), "high") },
  { label: "Lowest score", lines: topLines(scores.map(scoreEntry), "low") },

  { label: "Longest playoff drought", lines: topLines(runs(false).map((x) => ({
      value: x.length, show: String(x.length), who: ownerName(x.owner), short: shortName(x.owner),
      when: `${span(x.from, x.to)}${x.active ? " · active" : ""}` })), "high") },
  { label: "Most weekly low scores", lines: topLines(weeklyHighs("low").map((x) => ({
      value: x.weeks.length, show: String(x.weeks.length), who: full(x.season, x.team), short: shortYear(x.season, x.team),
      when: `${x.season} · ${x.weeks.length === 1 ? "week" : "weeks"} ${x.weeks.join(", ")}`, href: seasonHref(x.season) })), "high") },
];
