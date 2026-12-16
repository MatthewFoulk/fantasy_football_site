// Read-only helpers over the JSON exported by pipeline/export_site.py.
import league from "../data/league.json";
import owners from "../data/owners.json";
import scoresFile from "../data/scores.json";
import playoffOdds from "../data/playoff_odds.json";

export type Team = {
  team_id: number; team_name: string; abbrev: string; owner_key: string | null;
  is_placeholder: boolean; playoff_seed: number | null; final_rank: number | null;
};
export type Game = {
  week: number; matchup_id: number; team_id: number; opponent_id: number | null;
  points: number; opponent_points: number | null; result: string | null;
  game_type: string; is_complete: boolean;
};
export type StandingRow = {
  team_id: number; wins: number; losses: number; ties: number; points_for: number; points_against: number;
};
export type Season = {
  season: number; teams: Team[]; games: Game[]; standings: Record<string, StandingRow[]>;
};
export type Score = {
  season: number; week: number; team_id: number; owner_key: string; points: number; game_type: string;
};

export const seasons = league as Array<{
  season: number; team_count: number; regular_season_weeks: number; playoff_team_count: number;
  final_week: number; is_complete: boolean; champion_owner_key: string | null;
  champion_team_id: number | null; runner_up_owner_key: string | null;
}>;
export const currentSeason = seasons[seasons.length - 1].season;

const seasonFiles = import.meta.glob<Season>("../data/season_*.json", { eager: true, import: "default" });
export function getSeason(season: number): Season {
  const s = seasonFiles[`../data/season_${season}.json`];
  if (!s) throw new Error(`no data for season ${season}`);
  return s;
}

export function ownerName(key: string | null | undefined): string {
  if (!key) return "Unknown";
  return (owners as Record<string, string>)[key] ?? key;
}

/** First name, plus a last initial when another owner shares it ("John G"). Use this for every short name. */
const firstCounts = Object.values(owners as Record<string, string>).reduce<Record<string, number>>((m, n) => {
  const f = n.split(" ")[0]; m[f] = (m[f] ?? 0) + 1; return m;
}, {});
export function shortName(key: string | null | undefined): string {
  const full = ownerName(key), [first, ...rest] = full.split(" ");
  return firstCounts[first] > 1 && rest.length ? `${first} ${rest.at(-1)![0]}` : first;
}

export function teamMap(season: Season): Map<number, Team> {
  return new Map(season.teams.map((t) => [t.team_id, t]));
}

export const scores: Score[] = scoresFile.rows.map((r: any[]) => ({
  season: r[0], week: r[1], team_id: r[2], owner_key: r[3], points: r[4], game_type: r[5],
}));

export const odds = playoffOdds as Array<{
  season: number; as_of_week: number; team_id: number; playoff_pct: number;
  projected_rank: number; clinch_type: string | null;
}>;

/** Rank of a score among all completed games (1 = lowest / highest). Ties share a rank.
 *  Not used at the moment; kept for the Film Room (ScoreRank.svelte). */
export function scoreRank(points: number, dir: "low" | "high", since?: number) {
  const pool = since ? scores.filter((s) => s.season >= since) : scores;
  const better = pool.filter((s) => (dir === "low" ? s.points < points : s.points > points)).length;
  return { rank: better + 1, of: pool.length };
}

export const fmt = (n: number | null | undefined, digits = 2) =>
  n == null ? "–" : n.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });

export function ordinal(n: number) {
  const s = ["th", "st", "nd", "rd"], v = n % 100;
  return n + (s[(v - 20) % 10] || s[v] || s[0]);
}

export function roman(n: number) {
  const map: [number, string][] = [[1000, "M"], [900, "CM"], [500, "D"], [400, "CD"], [100, "C"], [90, "XC"],
    [50, "L"], [40, "XL"], [10, "X"], [9, "IX"], [5, "V"], [4, "IV"], [1, "I"]];
  let out = "";
  for (const [v, r] of map) while (n >= v) { out += r; n -= v; }
  return out;
}

export const record = (r: StandingRow) => `${r.wins}–${r.losses}${r.ties ? `–${r.ties}` : ""}`;

// ---------- rankings for weekly accolades ----------

/** Every completed game between two real teams, once per matchup, with its margin. */
export type Matchup = { season: number; week: number; winner: number; loser: number; margin: number; game_type: string };
let _matchups: Matchup[] | null = null;
export function allMatchups(): Matchup[] {
  if (_matchups) return _matchups;
  _matchups = seasons.flatMap(({ season }) => {
    const s = getSeason(season);
    const placeholder = new Set(s.teams.filter((t) => t.is_placeholder).map((t) => t.team_id));
    return s.games
      .filter((g) => g.is_complete && g.opponent_id != null && !placeholder.has(g.team_id) && !placeholder.has(g.opponent_id))
      .map((g) => {
        const homeWon = g.points >= (g.opponent_points ?? 0);
        return {
          season, week: g.week, game_type: g.game_type,
          winner: homeWon ? g.team_id : g.opponent_id!, loser: homeWon ? g.opponent_id! : g.team_id,
          margin: Math.round(Math.abs(g.points - (g.opponent_points ?? 0)) * 100) / 100,
        };
      });
  });
  return _matchups;
}

/** Rank of `value` in a list (1 = best). dir "high": bigger is better; "low": smaller is "better" (e.g. lowest score). */
export function rankIn(values: number[], value: number, dir: "high" | "low") {
  const better = values.filter((v) => (dir === "high" ? v > value : v < value)).length;
  return { rank: better + 1, of: values.length };
}

/** Season-to-date pool (through `week`) and all-time pool (everything up to that point in time). */
export function scorePools(season: number, week: number) {
  const upTo = (s: { season: number; week: number }) => s.season < season || (s.season === season && s.week <= week);
  return {
    season: scores.filter((s) => s.season === season && s.week <= week).map((s) => s.points),
    allTime: scores.filter(upTo).map((s) => s.points),
  };
}
export function marginPools(season: number, week: number) {
  const ms = allMatchups();
  const upTo = (m: Matchup) => m.season < season || (m.season === season && m.week <= week);
  return {
    // ties (margin 0) are left out, as on the record boards
    season: ms.filter((m) => m.season === season && m.week <= week && m.margin > 0).map((m) => m.margin),
    allTime: ms.filter((m) => upTo(m) && m.margin > 0).map((m) => m.margin),
  };
}

/** "Highest of 2026" / "3rd-highest of 2026"; "97th-highest all-time" */
export function rankPhrase(r: { rank: number }, word: string, scope: string) {
  return r.rank === 1 ? `${cap(word)} ${scope}` : `${ordinal(r.rank)}-${word} ${scope}`;
}
const cap = (s: string) => s[0].toUpperCase() + s.slice(1);

// ---------- playoff odds model (used when ESPN's odds weren't saved) ----------

/** Seeded random numbers so every build gives the same odds. */
function rng(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/**
 * Chance each team makes the playoffs after `week`, by simulating the rest of the
 * regular season. Each team's score is drawn from a normal distribution: its own
 * average so far (pulled a little toward the league average) and the league's
 * spread. Seeds go by wins, then points for (the league's tiebreaker).
 */
export function simulatePlayoffOdds(season: number, week: number, runs = 20000): Map<number, number> {
  const data = getSeason(season);
  const meta = seasons.find((s) => s.season === season)!;
  const real = data.teams.filter((t) => !t.is_placeholder).map((t) => t.team_id);
  const table = data.standings[String(week)];
  if (!table) return new Map();

  const played = data.games.filter((g) => g.game_type === "regular" && g.is_complete && g.week <= week);
  const pts = new Map<number, number[]>(real.map((id) => [id, []]));
  for (const g of played) {
    pts.get(g.team_id)?.push(g.points);
    if (g.opponent_id != null) pts.get(g.opponent_id)?.push(g.opponent_points ?? 0);
  }
  const all = [...pts.values()].flat();
  const leagueMean = all.reduce((a, b) => a + b, 0) / all.length;
  const leagueSd = Math.sqrt(all.reduce((a, b) => a + (b - leagueMean) ** 2, 0) / all.length);
  const K = 3;  // shrink each team's average toward the league's, as if it had 3 extra average games
  const mean = new Map(real.map((id) => {
    const p = pts.get(id)!;
    return [id, (p.reduce((a, b) => a + b, 0) + K * leagueMean) / (p.length + K)];
  }));

  const remaining = data.games.filter((g) => g.game_type === "regular" && g.week > week && g.week <= meta.regular_season_weeks);
  const base = new Map(table.map((r) => [r.team_id, r]));
  const rand = rng(season * 100 + week);
  const normal = () => {  // Box-Muller
    const u = 1 - rand(), v = rand();
    return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v);
  };
  const made = new Map(real.map((id) => [id, 0]));
  for (let i = 0; i < runs; i++) {
    const wins = new Map(real.map((id) => [id, (base.get(id)?.wins ?? 0) + (base.get(id)?.ties ?? 0) / 2]));
    const pf = new Map(real.map((id) => [id, base.get(id)?.points_for ?? 0]));
    for (const g of remaining) {
      const draw = (id: number) => (real.includes(id) ? mean.get(id)! + leagueSd * normal() : g.points);
      const a = draw(g.team_id);
      const b = g.opponent_id != null ? draw(g.opponent_id) : -Infinity;
      if (wins.has(g.team_id)) { pf.set(g.team_id, pf.get(g.team_id)! + a); if (a > b) wins.set(g.team_id, wins.get(g.team_id)! + 1); }
      if (g.opponent_id != null && wins.has(g.opponent_id)) {
        pf.set(g.opponent_id, pf.get(g.opponent_id)! + b); if (b > a) wins.set(g.opponent_id, wins.get(g.opponent_id)! + 1);
      }
    }
    const order = [...real].sort((x, y) => wins.get(y)! - wins.get(x)! || pf.get(y)! - pf.get(x)!);
    for (const id of order.slice(0, meta.playoff_team_count)) made.set(id, made.get(id)! + 1);
  }
  return new Map([...made].map(([id, n]) => [id, n / runs]));
}

// ---------- streaks (regular season, within one season) ----------

export type Streak = { team_id: number; kind: "W" | "L"; length: number; from: number; to: number };

/** Each real team's results in order, regular season, through `week`. */
function results(season: number, week: number) {
  const s = getSeason(season);
  const placeholder = new Set(s.teams.filter((t) => t.is_placeholder).map((t) => t.team_id));
  const out = new Map<number, { week: number; r: "W" | "L" | "T" }[]>();
  for (const g of s.games) {
    if (g.game_type !== "regular" || !g.is_complete || g.week > week || g.opponent_id == null) continue;
    const opp = g.opponent_points ?? 0;
    const sides: [number, number, number][] = [[g.team_id, g.points, opp], [g.opponent_id, opp, g.points]];
    for (const [id, pf, pa] of sides) {
      if (placeholder.has(id)) continue;
      if (!out.has(id)) out.set(id, []);
      out.get(id)!.push({ week: g.week, r: pf > pa ? "W" : pf < pa ? "L" : "T" });
    }
  }
  for (const list of out.values()) list.sort((a, b) => a.week - b.week);
  return out;
}

/** The streak each team is on after `week` (ties end a streak). */
export function currentStreaks(season: number, week: number): Streak[] {
  const out: Streak[] = [];
  for (const [team_id, list] of results(season, week)) {
    const last = list.at(-1);
    if (!last || last.r === "T") continue;
    let i = list.length - 1;
    while (i > 0 && list[i - 1].r === last.r) i--;
    out.push({ team_id, kind: last.r, length: list.length - i, from: list[i].week, to: last.week });
  }
  return out;
}

/** Longest in-season streak of each kind in the seasons before `season`. */
export function streakRecord(kind: "W" | "L", season: number) {
  let best: { length: number; season: number; owner_key: string | null } | null = null;
  for (const m of seasons) {
    if (m.season >= season) continue;
    const teams = teamMap(getSeason(m.season));
    for (const [team_id, list] of results(m.season, 99)) {
      let run = 0;
      for (const g of list) {
        run = g.r === kind ? run + 1 : 0;
        if (!best || run > best.length) best = { length: run, season: m.season, owner_key: teams.get(team_id)?.owner_key ?? null };
      }
    }
  }
  return best;
}

/** Points per game for every finished regular season before `season`, best first. */
export function seasonPaces(season: number) {
  const by = new Map<string, { owner_key: string; season: number; pts: number; n: number }>();
  for (const s of scores) {
    if (s.game_type !== "regular" || s.season >= season || !s.owner_key) continue;
    const k = `${s.season}|${s.owner_key}`;
    const v = by.get(k) ?? { owner_key: s.owner_key, season: s.season, pts: 0, n: 0 };
    v.pts += s.points; v.n++; by.set(k, v);
  }
  return [...by.values()].map((v) => ({ ...v, ppg: v.pts / v.n })).sort((a, b) => b.ppg - a.ppg);
}
