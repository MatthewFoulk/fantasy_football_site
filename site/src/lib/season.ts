// Everything the season page shows, computed "as of" a given week.
// Methods here are placeholders (the user wants to define the real power-ranking
// and odds models later): power = all-play record, odds = simulatePlayoffOdds.
import { getSeason, teamMap, seasons, odds as espnOdds, ownerName, shortName, scores as allScores, simulatePlayoffOdds, type Game, type StandingRow } from "./data";

export type Row = StandingRow & {
  place: number; move: number | null; result: "W" | "L" | "T" | null; streak: string;
  allPlayW: number; allPlayL: number; luck: number;
  ppg: number; last3: number; best: number; worst: number;
};

/** Regular-season weeks that have standings, per season (for the timeline). */
/** Weeks with a page, per season: regular weeks with standings, then playoff weeks once every game in them is final. */
export function weeksBySeason() {
  return Object.fromEntries(seasons.map(({ season }) => {
    const d = getSeason(season);
    const reg = Object.keys(d.standings).map(Number);
    const post = [...new Set(d.games.filter((g) => g.game_type !== "regular").map((g) => g.week))]
      .filter((w) => d.games.filter((g) => g.week === w).every((g) => g.is_complete));
    return [season, [...new Set([...reg, ...post])].sort((a, b) => a - b)];
  }));
}

const oddsCache = new Map<string, Map<number, number>>();
/** Proxy playoff odds after a week; memoized because every week page reuses earlier weeks for the trend line. */
export function proxyOdds(season: number, week: number) {
  const key = `${season}-${week}`;
  if (!oddsCache.has(key)) oddsCache.set(key, simulatePlayoffOdds(season, week, 5000));
  return oddsCache.get(key)!;
}

const viewCache = new Map<string, ReturnType<typeof buildView>>();
export function seasonView(season: number, week: number) {
  const key = `${season}-${week}`;
  if (!viewCache.has(key)) viewCache.set(key, buildView(season, week));
  return viewCache.get(key)!;
}

function buildView(season: number, week: number) {
  const data = getSeason(season);
  const meta = seasons.find((s) => s.season === season)!;
  const teams = teamMap(data);
  const real = (id: number | null | undefined) => id != null && teams.has(id) && !teams.get(id)!.is_placeholder;
  const name = (id: number) => teams.get(id)?.team_name ?? `Team ${id}`;
  const owner = (id: number) => ownerName(teams.get(id)?.owner_key);
  const short = (id: number) => shortName(teams.get(id)?.owner_key);

  const regWeeks = meta.regular_season_weeks;
  const regWeek = Math.min(week, regWeeks);  // standings and odds stop at the end of the regular season
  const done = data.games.filter((g) => g.is_complete && g.week <= week);
  const regular = done.filter((g) => g.game_type === "regular");

  // every team-score through this week (both sides), real teams only
  const sides = (gs: Game[]) => gs.flatMap((g) => [
    { team_id: g.team_id, opp: g.opponent_id, week: g.week, points: g.points, opp_points: g.opponent_points, type: g.game_type },
    ...(g.opponent_id != null ? [{ team_id: g.opponent_id, opp: g.team_id as number | null, week: g.week, points: g.opponent_points ?? 0, opp_points: g.points as number | null, type: g.game_type }] : []),
  ]).filter((s) => real(s.team_id));
  const regScores = sides(regular);

  // all-play: each week, a team "beats" every real team it outscored
  const allPlay = new Map<number, { w: number; l: number }>();
  for (let w = 1; w <= week; w++) {
    const wk = regScores.filter((s) => s.week === w);
    for (const s of wk) {
      const a = allPlay.get(s.team_id) ?? { w: 0, l: 0 };
      for (const o of wk) if (o.team_id !== s.team_id) { if (s.points > o.points) a.w++; else if (s.points < o.points) a.l++; }
      allPlay.set(s.team_id, a);
    }
  }

  const table = (data.standings[String(regWeek)] ?? []).filter((r) => real(r.team_id));
  const prev = (week <= regWeeks ? data.standings[String(week - 1)] ?? [] : []).filter((r) => real(r.team_id));
  const prevPlace = new Map(prev.map((r, i) => [r.team_id, i + 1]));

  const rows: Row[] = table.map((r, i) => {
    const mine = regScores.filter((s) => s.team_id === r.team_id).sort((a, b) => a.week - b.week);
    const res = mine.map((s) => (s.opp_points == null ? null : s.points > s.opp_points ? "W" : s.points < s.opp_points ? "L" : "T"));
    const thisWeek = mine.find((s) => s.week === week);
    const last = res.at(-1);
    let n = 0;
    for (let j = res.length - 1; j >= 0 && res[j] === last; j--) n++;
    const ap = allPlay.get(r.team_id) ?? { w: 0, l: 0 };
    const games = r.wins + r.losses + r.ties;
    const expWins = ap.w + ap.l ? (ap.w / (ap.w + ap.l)) * games : 0;
    const pts = mine.map((s) => s.points);
    return {
      ...r, place: i + 1,
      move: prevPlace.has(r.team_id) ? prevPlace.get(r.team_id)! - (i + 1) : null,
      result: thisWeek ? (res[mine.indexOf(thisWeek)] as Row["result"]) : null,
      streak: last ? `${last}${n}` : "–",
      allPlayW: ap.w, allPlayL: ap.l, luck: r.wins + r.ties / 2 - expWins,
      ppg: pts.reduce((a, b) => a + b, 0) / (pts.length || 1),
      last3: pts.slice(-3).reduce((a, b) => a + b, 0) / Math.min(3, pts.length || 1),
      best: Math.max(...pts), worst: Math.min(...pts),
    };
  });

  // ---- power rankings (proxy: all-play win %, then points per game) ----
  const apPct = (r: { allPlayW: number; allPlayL: number }) => r.allPlayW / (r.allPlayW + r.allPlayL || 1);
  const rankPower = (rs: { team_id: number; allPlayW: number; allPlayL: number; ppg: number }[]) =>
    [...rs].sort((a, b) => apPct(b) - apPct(a) || b.ppg - a.ppg).map((r) => r.team_id);
  const power = rankPower(rows);
  const prevPower = week > 1 && week <= regWeeks ? rankPower(seasonView(season, week - 1).rows) : [];

  // ---- playoff odds (proxy model) + ESPN where saved ----
  const regularLeft = week < regWeeks;
  const oddsNow = proxyOdds(season, regWeek);
  const trend = new Map<number, number[]>(rows.map((r) => [r.team_id, []]));
  for (let w = 1; w <= regWeek; w++) {
    const o = proxyOdds(season, w);
    for (const r of rows) trend.get(r.team_id)!.push(o.get(r.team_id) ?? 0);
  }
  const espn = new Map(espnOdds.filter((o) => o.season === season && o.as_of_week === week).map((o) => [o.team_id, o.playoff_pct]));

  // strength of what's left: average of each remaining opponent's points per game
  const ppgOf = new Map(rows.map((r) => [r.team_id, r.ppg]));
  const remaining = data.games.filter((g) => g.game_type === "regular" && g.week > week && g.week <= regWeeks);
  const sos = new Map(rows.map((r) => {
    const opps = remaining.flatMap((g) => (g.team_id === r.team_id ? [g.opponent_id] : g.opponent_id === r.team_id ? [g.team_id] : []))
      .filter((id): id is number => real(id));
    const avg = opps.length ? opps.reduce((a, id) => a + ppgOf.get(id)!, 0) / opps.length : null;
    return [r.team_id, { opps, avg }];
  }));

  // ---- scoring by week, with the same week in earlier seasons for context ----
  const history = new Map<number, number[]>();
  for (const s of seasons.filter((s) => s.season < season)) {
    const d = getSeason(s.season), tm = teamMap(d);
    for (const g of d.games.filter((g) => g.game_type === "regular" && g.is_complete)) {
      for (const [id, p] of [[g.team_id, g.points], [g.opponent_id, g.opponent_points]] as const) {
        if (id != null && p != null && !tm.get(id)?.is_placeholder) history.set(g.week, [...(history.get(g.week) ?? []), p]);
      }
    }
  }
  const mean = (xs: number[]) => xs.reduce((a, b) => a + b, 0) / (xs.length || 1);
  const weekly = Array.from({ length: regWeek }, (_, k) => k + 1).map((w) => {
    const wk = regScores.filter((s) => s.week === w);
    const hi = wk.reduce((a, b) => (b.points > a.points ? b : a));
    const lo = wk.reduce((a, b) => (b.points < a.points ? b : a));
    const past = history.get(w);
    return { week: w, avg: mean(wk.map((s) => s.points)), hi, lo, pastAvg: past ? mean(past) : null, scores: wk };
  });

  // ---- season highlights through this week (regular + playoffs) ----
  const all = sides(done);
  const games = done.filter((g) => real(g.team_id) && real(g.opponent_id)).map((g) => {
    const homeWon = g.points >= (g.opponent_points ?? 0);
    return {
      week: g.week, winner: homeWon ? g.team_id : g.opponent_id!, loser: homeWon ? g.opponent_id! : g.team_id,
      wPts: Math.max(g.points, g.opponent_points ?? 0), lPts: Math.min(g.points, g.opponent_points ?? 0),
      margin: Math.abs(g.points - (g.opponent_points ?? 0)),
    };
  }).filter((g) => g.margin > 0);
  type Item = { value: number; team: number; vs?: number; week: number };
  const median = (xs: number[]) => { const a = [...xs].sort((x, y) => x - y); return a.length ? (a[(a.length - 1) >> 1] + a[a.length >> 1]) / 2 : 0; };
  // each board: top 5 plus the season's typical (median) value, so bars can show distance from normal
  const board = (title: string, unit: string, xs: Item[], dir: "high" | "low") => ({
    title, unit, dir, typical: median(xs.map((x) => x.value)),
    items: [...xs].sort((a, b) => (dir === "high" ? b.value - a.value : a.value - b.value)).slice(0, 5),
  });
  const scoreItems = all.map((s) => ({ value: s.points, team: s.team_id, week: s.week }));
  const marginItems = games.map((g) => ({ value: g.margin, team: g.winner, vs: g.loser, week: g.week }));
  const highlights = [
    board("Highest score", "pts", scoreItems, "high"),
    board("Lowest score", "pts", scoreItems, "low"),
    board("Biggest blowout", "pt margin", marginItems, "high"),
    board("Closest game", "pt margin", marginItems, "low"),
    board("Most points in a loss", "pts", games.map((g) => ({ value: g.lPts, team: g.loser, vs: g.winner, week: g.week })), "high"),
    board("Fewest points in a win", "pts", games.map((g) => ({ value: g.wPts, team: g.winner, vs: g.loser, week: g.week })), "low"),
  ];

  return {
    season, week, meta, data, teams, name, owner, short, rows, regScores, power, prevPower, regularLeft,
    oddsNow, trend, espn, sos, weekly, highlights,
    playoffSpots: meta.playoff_team_count, weeksLeft: Math.max(0, regWeeks - week), regWeek, allScores: sides(done),
  };
}
export type SeasonView = ReturnType<typeof seasonView>;

// ---------- this week's highlights, ranked within the season and all-time ----------

type G = { season: number; week: number; winner: number; loser: number; wPts: number; lPts: number; margin: number };
type S = { season: number; week: number; team_id: number; points: number; vs: number | null };
let _hist: { games: G[]; scores: S[] } | null = null;
/** Every completed game and team-score between real teams, all seasons (regular + playoffs). */
export function history() {
  if (_hist) return _hist;
  const games: G[] = [], scores: S[] = [];
  // tied games between real teams: left out of margin records, counted on their own
  const tieList: { season: number; week: number; a: number; b: number }[] = [];
  for (const { season } of seasons) {
    const d = getSeason(season), tm = teamMap(d);
    const real = (id: number | null) => id != null && tm.has(id) && !tm.get(id)!.is_placeholder;
    for (const g of d.games.filter((g) => g.is_complete)) {
      if (real(g.team_id)) scores.push({ season, week: g.week, team_id: g.team_id, points: g.points, vs: g.opponent_id });
      if (real(g.opponent_id)) scores.push({ season, week: g.week, team_id: g.opponent_id!, points: g.opponent_points ?? 0, vs: g.team_id });
      if (real(g.team_id) && real(g.opponent_id) && g.points === g.opponent_points) tieList.push({ season, week: g.week, a: g.team_id, b: g.opponent_id! });
      if (real(g.team_id) && real(g.opponent_id) && g.points !== g.opponent_points) {
        const aWon = g.points > (g.opponent_points ?? 0);
        games.push({
          season, week: g.week, winner: aWon ? g.team_id : g.opponent_id!, loser: aWon ? g.opponent_id! : g.team_id,
          wPts: Math.max(g.points, g.opponent_points ?? 0), lPts: Math.min(g.points, g.opponent_points ?? 0),
          margin: Math.round(Math.abs(g.points - (g.opponent_points ?? 0)) * 100) / 100,
        });
      }
    }
  }
  return (_hist = { games, scores, ties: tieList.length, tieSeasons: tieList.map((t) => t.season), tieList });
}

export function weekHighlights(season: number, week: number) {
  const { games, scores, tieList } = history();
  const upTo = (x: { season: number; week: number }) => x.season < season || (x.season === season && x.week <= week);
  const inSeason = (x: { season: number; week: number }) => x.season === season && x.week <= week;
  const thisWeek = (x: { season: number; week: number }) => x.season === season && x.week === week;
  const rank = (pool: number[], v: number, dir: "high" | "low") => pool.filter((p) => (dir === "high" ? p > v : p < v)).length + 1;

  const make = <T extends { season: number; week: number }>(
    title: string, word: string, unit: string, list: T[], val: (x: T) => number, dir: "high" | "low", who: (x: T) => { team: number; vs: number | null },
  ) => {
    const wk = list.filter(thisWeek);
    if (!wk.length) return null;
    const pick = wk.reduce((a, b) => ((dir === "high" ? val(b) > val(a) : val(b) < val(a)) ? b : a));
    const v = val(pick);
    return {
      title, word, unit, value: v, ...who(pick),
      seasonRank: rank(list.filter(inSeason).map(val), v, dir),
      allTimeRank: rank(list.filter(upTo).map(val), v, dir),
      allTimeOf: list.filter(upTo).length,
    };
  };
  // a tie that week is the closest game: shown as a tie, counted among ties ("1st tie of the season")
  const closestOrTie = () => {
    const wk = tieList.filter(thisWeek);
    if (!wk.length) return make("Closest game", "closest", "pt margin", games, (g) => g.margin, "low", won);
    const earlier = (x: { season: number; week: number }) => x.season < season || (x.season === season && x.week < week);
    const t = wk[0];
    return {
      title: wk.length > 1 ? `${wk.length} ties` : "Closest game", word: "tie", unit: "", value: 0,
      team: t.a, vs: t.b as number | null, tie: true, pairs: wk.map((x) => [x.a, x.b] as [number, number]),
      seasonRank: tieList.filter((x) => x.season === season && x.week < week).length + 1,
      allTimeRank: tieList.filter(earlier).length + 1, allTimeOf: tieList.length,
    };
  };
  const sc = (s: S) => ({ team: s.team_id, vs: null });
  const won = (g: G) => ({ team: g.winner, vs: g.loser });
  const lost = (g: G) => ({ team: g.loser, vs: g.winner });
  return [
    make("Top score", "highest", "pts", scores, (s) => s.points, "high", sc),
    make("Low score", "lowest", "pts", scores, (s) => s.points, "low", sc),
    make("Biggest blowout", "biggest", "pt margin", games, (g) => g.margin, "high", won),
    closestOrTie(),
    make("Most points in a loss", "most", "pts", games, (g) => g.lPts, "high", lost),
    make("Fewest points in a win", "fewest", "pts", games, (g) => g.wPts, "low", won),
  ].filter((x) => x != null);
}

// ---------- what the Scorebook's interactive pieces need ----------

/** This week's scores (for the dot plot) and each team's place / points / odds by week (for the progression chart). */
export function scorebookData(season: number, week: number) {
  const v = seasonView(season, week);
  const { rows, short, name } = v;
  const ids = rows.map((r) => r.team_id);
  const wk = v.allScores.filter((s) => s.week === week);
  const all = v.regScores.map((s) => s.points);
  const sorted = [...wk].map((s) => s.points).sort((a, b) => a - b);
  const median = sorted.length ? (sorted[(sorted.length - 1) >> 1] + sorted[sorted.length >> 1]) / 2 : 0;
  const dots = wk.map((s) => ({
    id: s.team_id, owner: short(s.team_id), team: name(s.team_id), points: s.points,
    opp: s.opp != null && rows.some((r) => r.team_id === s.opp) ? short(s.opp) : "Bye",
    oppPoints: s.opp_points, result: s.opp_points == null ? null : s.points > s.opp_points ? "W" : s.points < s.opp_points ? "L" : "T",
    allPlay: `${wk.filter((o) => o.points < s.points).length}–${wk.filter((o) => o.points > s.points).length}`,
  }));
  const matchups = v.data.games.filter((g) => g.week === week && g.is_complete && ids.includes(g.team_id))
    .map((g) => ({ a: short(g.team_id), ap: g.points, b: g.opponent_id != null && ids.includes(g.opponent_id) ? short(g.opponent_id) : "Bye", bp: g.opponent_points }));

  const weeks = Array.from({ length: v.regWeek }, (_, i) => i + 1);
  const placeBy = weeks.map((w) => new Map((v.data.standings[String(w)] ?? []).filter((r) => ids.includes(r.team_id)).map((r, i) => [r.team_id, i + 1])));
  const series = Object.fromEntries(ids.map((id) => [id, {
    place: placeBy.map((m) => m.get(id) ?? null),
    points: weeks.map((w) => v.regScores.find((s) => s.team_id === id && s.week === w)?.points ?? null),
    odds: v.trend.get(id)!.map((p) => Math.round(p * 1000) / 10),
  }]));

  // one scale for every week of every season (all completed scores, rounded out to 20s)
  const pts = allScores.map((s) => s.points);
  const lo = Math.floor(Math.min(...pts) / 20) * 20, hi = Math.ceil(Math.max(...pts) / 20) * 20;
  return {
    dots, matchups, domain: [Math.max(0, lo), hi] as [number, number],
    avg: wk.reduce((a, s) => a + s.points, 0) / (wk.length || 1), median, series, weeks,
  };
}
