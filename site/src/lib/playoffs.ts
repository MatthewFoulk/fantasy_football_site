// The playoff bracket as it stood after a given week: games played so far,
// games still to come (with the FFFF model's win chances), title odds by round.
// Bracket shape (checked against every season): 1v8 and 4v5 meet in one semifinal,
// 2v7 and 3v6 in the other. Model odds exist from 2018 (ESPN projections start then).
import model from "../data/model.json";
import { getSeason, ownerName, seasons, shortName, teamMap } from "./data";

const SD = model.params.game_spread_sd;
const expected = new Map(model.expectations.rows.map((r) => [`${r[0]}-${r[1]}-${r[2]}`, r[3] as number]));
const bracketRows = model.bracket.rows;

/** Standard normal CDF (Abramowitz–Stegun 7.1.26). */
function phi(z: number) {
  const t = 1 / (1 + 0.3275911 * Math.abs(z) / Math.SQRT2);
  const y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-(z * z) / 2);
  return 0.5 * (1 + Math.sign(z) * y);
}

/** Chance `a` beats `b` in week `w`, from the two expected scores; null when the model has no projection. */
export function winChance(season: number, w: number, a: number, b: number) {
  const ea = expected.get(`${season}-${w}-${a}`), eb = expected.get(`${season}-${w}-${b}`);
  return ea == null || eb == null ? null : phi((ea - eb) / SD);
}
/** A team's model-expected score for a week. Not used at the moment; kept for future odds views. */
export const expectedScore = (season: number, w: number, t: number) => expected.get(`${season}-${w}-${t}`) ?? null;

export type Side = { id: number; seed: number; name: string; full: string; team: string; points: number | null; won: boolean };
export type BGame = { round: number; week: number; a: Side | null; b: Side | null; played: boolean; chanceA: number | null; upset: boolean };

// Back-test of the current model (leave one season out), for notes on the page.
const bt = (model.params.backtest_leave_one_season_out as Record<string, { accuracy: number }>);
export const backtest = {
  accuracy: Object.entries(bt).find(([k]) => k.startsWith("FFFF"))?.[1].accuracy ?? null,
};
export const ROUNDS = ["Quarterfinals", "Semifinals", "Championship"];
export const ROUND_SHORT = ["QF", "SF", "Final"];

/** "Week 9" in the regular season, the round name ("Quarterfinals") in the playoffs. */
export function weekLabel(season: number, week: number) {
  const reg = seasons.find((s) => s.season === season)?.regular_season_weeks ?? Infinity;
  return week <= reg ? `Week ${week}` : ROUNDS[week - reg - 1] ?? `Week ${week}`;
}

export function phaseOf(season: number, week: number) {
  const meta = seasons.find((s) => s.season === season)!;
  const reg = meta.regular_season_weeks;
  if (week < reg) return "regular" as const;
  if (week === reg) return "preview" as const;
  if (week >= meta.final_week) return "champion" as const;
  return "playoffs" as const;
}

export function playoffView(season: number, week: number) {
  const meta = seasons.find((s) => s.season === season)!;
  const reg = meta.regular_season_weeks;
  const data = getSeason(season);
  const teams = teamMap(data);
  const bySeed = new Map(data.teams.filter((t) => t.playoff_seed && t.playoff_seed <= 8).map((t) => [t.playoff_seed!, t.team_id]));
  const seedOf = (id: number) => teams.get(id)?.playoff_seed ?? 0;
  const side = (id: number, points: number | null, won: boolean): Side =>
    ({ id, seed: seedOf(id), name: shortName(teams.get(id)?.owner_key), full: ownerName(teams.get(id)?.owner_key),
       team: teams.get(id)?.team_name ?? "", points, won });

  const findGame = (w: number, a: number) =>
    data.games.find((g) => g.week === w && g.game_type === "playoff" && (g.team_id === a || g.opponent_id === a));

  // Build from the games actually scheduled. Rounds not scheduled yet are filled from
  // winners; QF games are ordered so each pair feeds one semifinal (from the real
  // semifinals when they exist, otherwise the 1v8/4v5 and 2v7/3v6 rule used since 2018).
  const games: BGame[] = [];
  const toGame = (round: number, x: number | null, y: number | null): BGame => {
    const w = reg + round + 1;
    if (x == null || y == null)
      return { round, week: w, a: x == null ? null : side(x, null, false), b: y == null ? null : side(y, null, false), played: false, chanceA: null, upset: false };
    const g = findGame(w, x);
    const played = !!g && g.is_complete && w <= week;
    const ap = played ? (g!.team_id === x ? g!.points : g!.opponent_points) : null;
    const bp = played ? (g!.team_id === y ? g!.points : g!.opponent_points) : null;
    // ties happen (2017): the team that shows up in the next round won ESPN's tiebreaker
    const advanced = (t: number) => data.games.some((n) => n.week === w + 1 && n.game_type === "playoff" && (n.team_id === t || n.opponent_id === t));
    const aWon = played && ((ap ?? 0) !== (bp ?? 0) ? (ap ?? 0) > (bp ?? 0)
      : advanced(x) || (!advanced(y) && (g!.team_id === x ? g!.result === "W" : g!.result === "L")));
    const chanceA = winChance(season, w, x, y);
    // an upset is the lower seed winning (works for every season, model or not)
    return { round, week: w, a: side(x, ap, aWon), b: side(y, bp, played && !aWon), played, chanceA,
      upset: played && (aWon ? seedOf(x) > seedOf(y) : seedOf(y) > seedOf(x)) };
  };
  const scheduled = (w: number) => data.games.filter((g) => g.week === w && g.game_type === "playoff" && g.opponent_id != null)
    .map((g) => [g.team_id, g.opponent_id!] as [number, number]);
  // QF pairs, best seed first within each game
  let qfPairs = scheduled(reg + 1).map(([x, y]) => (seedOf(x) <= seedOf(y) ? [x, y] : [y, x]) as [number, number]);
  if (!qfPairs.length) qfPairs = [[1, 8], [4, 5], [2, 7], [3, 6]].map(([x, y]) => [bySeed.get(x)!, bySeed.get(y)!]);
  const sfSched = scheduled(reg + 2);
  const inGame = (pair: [number, number], ids: number[]) => pair.some((t) => ids.includes(t));
  let ordered: [number, number][];
  if (sfSched.length === 2) {
    ordered = sfSched.flatMap((sf) => sf.map((t) => qfPairs.find((q) => q.includes(t))!)).filter(Boolean);
  } else {
    const byBest = [...qfPairs].sort((p1, p2) => seedOf(p1[0]) - seedOf(p2[0]));  // games led by seeds 1,2,3,4
    ordered = byBest.length === 4 ? [byBest[0], byBest[3], byBest[1], byBest[2]] : byBest;
  }
  const qf = ordered.map((q) => toGame(0, q[0], q[1]));
  const winnerOf = (g: BGame | undefined) => (g?.played ? (g.a!.won ? g.a!.id : g.b!.id) : null);
  const sfPair = (i: number): [number | null, number | null] => {
    const real = sfSched.find((sf) => inGame(sf, ordered.slice(i * 2, i * 2 + 2).flat()));
    if (real && week >= reg + 1) return [winnerOf(qf[i * 2]) ?? real[0], winnerOf(qf[i * 2 + 1]) ?? real[1]];
    return [winnerOf(qf[i * 2]), winnerOf(qf[i * 2 + 1])];
  };
  const sf = [0, 1].map((i) => { const [x, y] = sfPair(i); return toGame(1, x, y); });
  const fin = [toGame(2, winnerOf(sf[0]), winnerOf(sf[1]))];
  games.push(...qf, ...sf, ...fin);
  const champion = fin[0].played ? (fin[0].a!.won ? fin[0].a! : fin[0].b!) : null;

  // round results shown on this week's page, and the next round's games
  const thisRound = week > reg ? games.filter((g) => g.week === week) : [];
  const nextRound = games.filter((g) => g.week === week + 1);

  // title odds as of this week (the model has them before the QF, SF and final)
  const odds = bracketRows.filter((r) => r[0] === season && r[1] === week)
    .map((r) => ({ ...side(r[2], null, false), semis: r[4], final: r[5], title: r[6] }))
    .sort((a, b) => b.title - a.title || a.seed - b.seed);

  // the champion's road: regular-season record, then each playoff win
  let road: { label: string; detail: string }[] = [];
  if (champion) {
    const st = data.standings[String(reg)]?.find((r) => r.team_id === champion.id);
    const rec = st ? `${st.wins}–${st.losses}${st.ties ? `–${st.ties}` : ""}` : "";
    road = [{ label: "Regular season", detail: `${rec}${rec ? " · " : ""}No. ${champion.seed} seed` },
      ...[qf, sf, fin].map((round, i) => {
        const g = round.find((x) => x.a?.id === champion.id || x.b?.id === champion.id)!;
        const opp = g.a!.id === champion.id ? g.b! : g.a!;
        const me = g.a!.id === champion.id ? g.a! : g.b!;
        return { label: ROUNDS[i], detail: `Def. ${opp.name} ${fmtPts(me.points)}–${fmtPts(opp.points)}` };
      })];
  }

  return { reg, games, qf, sf, fin, champion, thisRound, nextRound, odds, road, hasModel: season >= 2018 };
}

const fmtPts = (n: number | null) => (n == null ? "" : n.toFixed(2));

/** Playoff-only highlights for a round's page: top score, closest finish, biggest seed upset, best losing score. */
export function roundHighlights(season: number, week: number) {
  const games = playoffView(season, week).thisRound.filter((g) => g.played);
  if (!games.length) return null;
  const sides = games.flatMap((g) => [g.a!, g.b!]);
  const top = sides.reduce((x, y) => ((y.points ?? 0) > (x.points ?? 0) ? y : x));
  const pairs = games.map((g) => {
    const [w, l] = g.a!.won ? [g.a!, g.b!] : [g.b!, g.a!];
    return { w, l, margin: Math.abs((w.points ?? 0) - (l.points ?? 0)), upset: g.upset };
  });
  const closest = pairs.reduce((x, y) => (y.margin < x.margin ? y : x));
  const upset = pairs.filter((p) => p.upset).sort((x, y) => (y.w.seed - y.l.seed) - (x.w.seed - x.l.seed))[0] ?? null;
  const out = pairs.map((p) => p.l).reduce((x, y) => ((y.points ?? 0) > (x.points ?? 0) ? y : x));
  const ties = pairs.filter((p) => p.margin === 0);  // decided on the tiebreaker; all shown, none hidden
  return { top, closest, upset, out, ties };
}
export type PlayoffView = ReturnType<typeof playoffView>;
