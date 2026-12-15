"""FFFF projection model (v1): expected score for every team-week, win chances per
game, and playoff bracket odds.

A team's expected score is ESPN's projection of its BEST possible lineup (the top
projected players that fit the lineup slots, wherever they sit on the roster, not
the manager's current starters), calibrated to this league's actual scores with a
straight-line fit on 2018 onward (ESPN projections start in 2018). Win chance comes
from a normal model on the gap between two expected scores, using the spread of
real results around those expectations.

Recent form (the roster's and the team's, recent weeks weighted most) is computed
and saved as context, but kept out of the odds: in a leave-one-season-out back-test
on 2018-2025 it made predictions worse once the projection was known. Other sources
(Sleeper projections, betting lines) are candidates for a later version.

Outputs (committed; no private data):
  data/model/team_expectations.csv  every team-week since 2018, plus 2026's future weeks
  data/model/model_params.json      weights, half-life, spread, back-test scores
  data/model/bracket_odds.csv       playoff round-by-round odds per season and week

Usage:  python pipeline/model_projections.py
"""

import csv
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
ESPN = ROOT / "data" / "espn"
OUT = ROOT / "data" / "model"
FIRST = 2018  # first season with ESPN projections
FLEX = {"RB/WR": {"RB", "WR"}, "RB/WR/TE": {"RB", "WR", "TE"}, "WR/TE": {"WR", "TE"}, "OP": {"QB", "RB", "WR", "TE"}}
SINGLE = {"QB", "RB", "WR", "TE", "K", "D/ST"}


def read(name):
    with (ESPN / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def num(x):
    return float(x) if x not in ("", None) else None


# ---------------------------------------------------------------- data

settings = {int(r["season"]): r for r in read("settings.csv")}
lineups = {s: {k: v for k, v in json.loads(r["lineup_json"]).items() if k not in ("BE", "IR")} for s, r in settings.items()}
seeds = {(int(r["season"]), int(r["team_id"])): int(r["playoff_seed"]) for r in read("team_seasons.csv") if r["playoff_seed"]}

games = defaultdict(dict)  # (season, week) -> team -> {opp, points, tier, done}
for r in read("games.csv"):
    if r["playoff_tier"] not in ("NONE", "WINNERS_BRACKET"):
        continue  # consolation games: dropped from every calculation
    s, w, t = int(r["season"]), int(r["week"]), int(r["team_id"])
    games[(s, w)][t] = {"opp": int(r["opponent_id"]) if r["opponent_id"] else None, "points": num(r["points_base"]),
                        "tier": r["playoff_tier"], "done": r["is_complete"] == "True"}

rosters = defaultdict(list)  # (season, week, team) -> players
player_hist = defaultdict(list)  # (season, player) -> [(week, points)]
for r in read("player_weeks.csv"):
    s, w = int(r["season"]), int(r["week"])
    proj, pts = num(r["projected_points"]), num(r["points"])
    rosters[(s, w, int(r["team_id"]))].append({"id": r["player_id"], "pos": r["position"], "proj": proj})
    if pts is not None and not (pts == 0 and (proj or 0) == 0):  # skip byes / didn't play
        player_hist[(s, r["player_id"])].append((w, pts))

# future weeks of the current season: the latest projection snapshot
latest_snapshot = None
proj_file = ESPN / "projections.csv"
if proj_file.exists():
    snap = read("projections.csv")
    latest_snapshot = max((r["fetched_on"], int(r["season"])) for r in snap) if snap else None
    future = defaultdict(list)
    for r in snap:
        key = (int(r["season"]), int(r["week"]), int(r["team_id"]))
        if (r["fetched_on"], int(r["season"])) == latest_snapshot and not any(g["done"] for g in games.get(key[:2], {}).values()):
            future[key].append({"id": r["player_id"], "pos": r["position"], "proj": num(r["projected_points"])})
    rosters.update(future)  # unplayed weeks: the latest snapshot replaces anything older


# ---------------------------------------------------------------- features

def best_lineup(players, value, slots):
    """Fill single-position slots with the highest values first, then flex slots."""
    pool = sorted(((value(p), p) for p in players if p["pos"]), key=lambda x: -x[0])
    used, total = set(), 0.0
    for slot, n in slots.items():
        if slot in SINGLE:
            for v, p in [x for x in pool if x[1]["pos"] == slot and x[1]["id"] not in used][:n]:
                used.add(p["id"]); total += v
    for slot, n in slots.items():
        if slot in FLEX:
            for v, p in [x for x in pool if x[1]["pos"] in FLEX[slot] and x[1]["id"] not in used][:n]:
                used.add(p["id"]); total += v
    return total


def weighted(pairs, week, half_life):
    """Recency-weighted mean of (week, value) pairs from before `week`."""
    pts = [(w, v) for w, v in pairs if w < week]
    if not pts:
        return None
    ws = [0.5 ** ((week - 1 - w) / half_life) for w, _ in pts]
    return sum(wt * v for wt, (_, v) in zip(ws, pts)) / sum(ws)


def team_history(season):
    hist = defaultdict(list)
    for (s, w), teams in games.items():
        if s == season:
            for t, g in teams.items():
                if g["done"] and g["points"] is not None:
                    hist[t].append((w, g["points"]))
    return hist


def features(season, week, team, half_life, thist):
    players = rosters.get((season, week, team), [])
    slots = lineups[season]
    if len(players) < sum(slots.values()):
        return None  # missing roster (e.g. part of 2019)
    proj = best_lineup(players, lambda p: p["proj"] or 0.0, slots)
    def recent(p):  # player's recent average; no history yet -> fall back to his projection
        v = weighted(player_hist[(season, p["id"])], week, half_life)
        return v if v is not None else (p["proj"] or 0.0)
    form = best_lineup(players, recent, slots)
    tform = weighted(thist[team], week, half_life)
    if tform is None:
        return None
    return proj, form, tform


def build_rows(half_life, seasons):
    rows = []
    for s in seasons:
        thist = team_history(s)
        for (gs, w), teams in sorted(games.items()):
            if gs != s:
                continue
            for t, g in teams.items():
                f = features(s, w, t, half_life, thist)
                if f is None:
                    continue
                rows.append({"season": s, "week": w, "team": t, "opp": g["opp"], "tier": g["tier"], "done": g["done"],
                             "actual": g["points"] if g["done"] else None, "proj": f[0], "form": f[1], "tform": f[2]})
        # playoff teams in playoff weeks with no game of their own (rounds not scheduled yet,
        # or already knocked out): the roster still gives an expected score for the bracket odds.
        # Non-playoff teams get none, since consolation games are left out.
        reg = int(settings[s]["regular_season_weeks"])
        for (rs, w, t) in sorted(k for k in rosters if k[0] == s and k[1] > reg and seeds.get((s, k[2]), 99) <= 8
                                 and k[2] not in games.get((s, k[1]), {})):
            f = features(s, w, t, half_life, thist)
            if f is not None:
                rows.append({"season": s, "week": w, "team": t, "opp": None, "tier": "", "done": False,
                             "actual": None, "proj": f[0], "form": f[1], "tform": f[2]})
    return rows


# ---------------------------------------------------------------- fit and test

def design(rows):
    return np.array([[1.0, r["proj"]] for r in rows])


def fit(rows):
    train = [r for r in rows if r["done"] and r["week"] >= 4]
    X, y = design(train), np.array([r["actual"] for r in train])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return beta


def pairs_of(rows):
    by = {(r["season"], r["week"], r["team"]): r for r in rows}
    out = []
    for r in rows:
        o = by.get((r["season"], r["week"], r["opp"]))
        if o and r["team"] < r["opp"] and r["done"] and r["week"] >= 4 and r["actual"] != o["actual"]:
            out.append((r, o))
    return out


Phi = lambda z: 0.5 * (1 + math.erf(z / math.sqrt(2)))


def score(pairs, expect, sigma):
    """Log loss and Brier score of win probabilities (lower is better), and accuracy."""
    ll = br = acc = 0.0
    for a, b in pairs:
        p = min(max(Phi((expect(a) - expect(b)) / sigma), 1e-6), 1 - 1e-6)
        won = a["actual"] > b["actual"]
        ll += -math.log(p if won else 1 - p); br += (p - won) ** 2; acc += (p > .5) == won
    n = len(pairs)
    return {"games": n, "log_loss": round(ll / n, 4), "brier": round(br / n, 4), "accuracy": round(acc / n, 4)}


def spread(pairs, expect):
    d = [(a["actual"] - b["actual"]) - (expect(a) - expect(b)) for a, b in pairs]
    return float(np.std(d))


HALF_LIFE = 4  # weeks; only for the recent-form context columns


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    seasons = sorted(s for s in settings if s >= FIRST)
    rows = build_rows(HALF_LIFE, seasons)
    done_seasons = sorted({r["season"] for r in rows if r["done"]})

    # back-test: for each finished season, fit on the others and predict its games
    def season_avg(r):  # the old placeholder: season average so far, shrunk toward the league (K=3)
        hist = [v for w, v in team_history(r["season"])[r["team"]] if w < r["week"]]
        league = [v for t, h in team_history(r["season"]).items() for w, v in h if w < r["week"]]
        return (sum(hist) + 3 * np.mean(league)) / (len(hist) + 3)
    totals = defaultdict(lambda: [0.0, 0.0, 0.0, 0])
    for test in [s for s in done_seasons if all(r["done"] for r in rows if r["season"] == s and r["opp"])]:
        train = [r for r in rows if r["season"] != test]
        held = [r for r in rows if r["season"] == test]
        b = fit(train)
        tr_pairs, te_pairs = pairs_of(train), pairs_of(held)
        for name, e in {
            "FFFF v1 (calibrated ESPN best lineup)": lambda r, b=b: float(design([r])[0] @ b),
            "Recent team form": lambda r: r["tform"],
            "Season average (old placeholder)": season_avg,
        }.items():
            sc = score(te_pairs, e, spread(tr_pairs, e))
            t = totals[name]
            t[0] += sc["log_loss"] * sc["games"]; t[1] += sc["brier"] * sc["games"]; t[2] += sc["accuracy"] * sc["games"]; t[3] += sc["games"]
    compare = {k: {"games": v[3], "log_loss": round(v[0] / v[3], 4), "brier": round(v[1] / v[3], 4), "accuracy": round(v[2] / v[3], 4)}
               for k, v in totals.items()}
    for k, v in compare.items():
        print(f"{k:40} {v}")

    # 3) final fit on every season, then expectations for all rows (incl. future 2026 weeks)
    beta = fit(rows)
    expect = lambda r: float(design([r])[0] @ beta)
    sigma = spread(pairs_of(rows), expect)
    with (OUT / "team_expectations.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["season", "week", "team_id", "opponent_id", "espn_best_lineup", "roster_form", "team_form", "expected", "actual"])
        for r in rows:
            w.writerow([r["season"], r["week"], r["team"], r["opp"] or "", round(r["proj"], 2), round(r["form"], 2),
                        round(r["tform"], 2), round(expect(r), 2), "" if r["actual"] is None else r["actual"]])

    params = {
        "version": "v1 (provisional)", "fitted_on": f"{FIRST}-{max(r['season'] for r in rows if r['done'])}",
        "expected_score": f"{round(beta[0], 2)} + {round(beta[1], 3)} x ESPN best-lineup projection",
        "weights": {"intercept": round(beta[0], 3), "espn_best_lineup": round(beta[1], 3)},
        "game_spread_sd": round(sigma, 2), "form_half_life_weeks": HALF_LIFE,
        "projection_snapshot": latest_snapshot[0] if latest_snapshot else None,
        "backtest_leave_one_season_out": compare,
        "note": "Log loss: 0.693 = coin flip; lower is better.",
    }
    (OUT / "model_params.json").write_text(json.dumps(params, indent=2), encoding="utf-8")
    print(params["expected_score"], "| spread", params["game_spread_sd"])

    write_bracket_odds(rows, expect, sigma)


# ---------------------------------------------------------------- bracket

def write_bracket_odds(rows, expect, sigma):
    """For each season and each week from the last regular week on: chance each
    playoff team wins its next game, reaches the final, and wins the title."""
    exp = {(r["season"], r["week"], r["team"]): expect(r) for r in rows}
    p = lambda a, b, wk, s: Phi((exp[(s, wk, a)] - exp[(s, wk, b)]) / sigma)
    out = []
    for s in sorted({r["season"] for r in rows}):
        reg = int(settings[s]["regular_season_weeks"])
        qf_w, sf_w, f_w = reg + 1, reg + 2, reg + 3
        by_seed = {seeds[(s, t)]: t for (ss, t) in seeds if ss == s and seeds[(ss, t)] <= 8}
        if len(by_seed) < 8 or not all((s, wk, t) in exp for wk in (qf_w, sf_w, f_w) for t in by_seed.values()):
            continue
        halves = [[(by_seed[1], by_seed[8]), (by_seed[4], by_seed[5])], [(by_seed[2], by_seed[7]), (by_seed[3], by_seed[6])]]
        winner = lambda wk, t: games[(s, wk)].get(t, {}).get("done") and games[(s, wk)][t]["points"] > games[(s, wk)][games[(s, wk)][t]["opp"]]["points"]
        for as_of in (reg, qf_w, sf_w):  # odds before the QF, before the SF, before the final
            alive = set(by_seed.values())
            if as_of >= qf_w:
                if not all(games[(s, qf_w)].get(t, {}).get("done") for t in alive):
                    continue
                alive = {t for t in alive if winner(qf_w, t)}
            if as_of >= sf_w:
                if not all(games[(s, sf_w)].get(t, {}).get("done") for t in alive):
                    continue
                alive = {t for t in alive if winner(sf_w, t)}
            r1 = {}
            for h in halves:
                for a, b in h:
                    for t, o in ((a, b), (b, a)):
                        r1[t] = (1.0 if t in alive else 0.0) if as_of >= qf_w else p(t, o, qf_w, s)
            r2 = {}
            for h in halves:
                for gi, g in enumerate(h):
                    other = h[1 - gi]
                    for t in g:
                        r2[t] = (1.0 if t in alive else 0.0) if as_of >= sf_w else r1[t] * sum(r1[x] * p(t, x, sf_w, s) for x in other)
            r3 = {}
            for hi, h in enumerate(halves):
                other = [t for g in halves[1 - hi] for t in g]
                for g in h:
                    for t in g:
                        r3[t] = r2[t] * sum(r2[x] * p(t, x, f_w, s) for x in other)
            for t in by_seed.values():
                out.append([s, as_of, t, seeds[(s, t)], round(r1[t], 4), round(r2[t], 4), round(r3[t], 4)])
    with (OUT / "bracket_odds.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["season", "as_of_week", "team_id", "seed", "reach_semis", "reach_final", "win_title"])
        w.writerows(out)
    print(f"bracket odds: {len(out)} rows")


if __name__ == "__main__":
    main()
