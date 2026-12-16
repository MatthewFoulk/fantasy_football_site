"""Draft impact analysis (Dec 2026). Run from the repo root:
.venv/Scripts/python.exe analysis/draft_impact.py
Findings are written up in docs/draft-analysis.md."""
import json
import pandas as pd
import numpy as np

pd.set_option("display.width", 200)
dp = pd.read_csv("data/espn/draft_picks.csv")
pw = pd.read_csv("data/espn/player_weeks.csv", low_memory=False)
league = {s["season"]: s for s in json.load(open("site/src/data/league.json", encoding="utf-8"))}

rows = []
for y in range(2009, 2027):
    d = json.load(open(f"site/src/data/season_{y}.json", encoding="utf-8"))
    reg = league[y]["regular_season_weeks"] if "regular_season_weeks" in league[y] else None
    for t in d["teams"]:
        if t["is_placeholder"]:
            continue
        gs = [g for g in d["games"] if g["is_complete"] and (g["team_id"] == t["team_id"] or g["opponent_id"] == t["team_id"])]
        w = l = ti = 0; pf = 0.0; pw_ = 0; pl = 0
        for g in gs:
            me = g["points"] if g["team_id"] == t["team_id"] else g["opponent_points"]
            op = g["opponent_points"] if g["team_id"] == t["team_id"] else g["points"]
            res = g["result"] if g["team_id"] == t["team_id"] else {"W": "L", "L": "W", "T": "T"}.get(g["result"], g["result"])
            if g["game_type"] == "regular":
                pf += me
                if me > op: w += 1
                elif me < op: l += 1
                else: ti += 1
            elif g["game_type"] == "playoff":
                if res == "W": pw_ += 1
                else: pl += 1
        rows.append(dict(season=y, team_id=t["team_id"], owner=t["owner_key"], seed=t["playoff_seed"],
                         w=w, l=l, t=ti, pf=pf, po_w=pw_, po_l=pl,
                         champ=league[y].get("champion_team_id") == t["team_id"] and league[y].get("is_complete", False)))
o = pd.DataFrame(rows)
o["games"] = o.w + o.l + o.t
o["win_pct"] = (o.w + o.t / 2) / o.games
o["made_po"] = o.po_w + o.po_l > 0
o["pf_rank"] = o.groupby("season").pf.rank(ascending=False)
o["n_teams"] = o.groupby("season").team_id.transform("count")

# draft position: first-round slot
slot = dp[dp["round"] == 1][["season", "team_id", "round_pick"]].rename(columns={"round_pick": "slot"})
o = o.merge(slot, on=["season", "team_id"], how="left")

# draft value: starter points from players the team itself drafted, while on that team
st = pw[pw.is_starter == True].drop_duplicates(["season", "week", "team_id", "player_id"])
st = st.merge(o[["season"]].drop_duplicates(), on="season")
picks = dp[["season", "team_id", "player_id"]].assign(drafted=True)
st = st.merge(picks, on=["season", "team_id", "player_id"], how="left")
st["drafted"] = st.drafted.fillna(False).astype(bool)
# regular season weeks only for value
regw = {y: (league[y].get("regular_season_weeks") or 13) for y in league}
st = st[st.week <= st.season.map(regw)]
v = st.groupby(["season", "team_id"]).apply(lambda x: pd.Series(dict(
    draft_pts=x.loc[x.drafted, "points"].sum(), all_pts=x.points.sum()))).reset_index()
o = o.merge(v, on=["season", "team_id"], how="left")
o["draft_share"] = o.draft_pts / o.all_pts
o["draft_rank"] = o.groupby("season").draft_pts.rank(ascending=False)
o["draft_q"] = o.groupby("season").draft_pts.transform(lambda x: pd.qcut(x.rank(method="first"), 4, labels=["Bottom 25%", "Lower-mid", "Upper-mid", "Top 25%"]))

# autodraft share (2019+, flag missing for 2024)
ad = dp[dp.season >= 2019].groupby(["season", "team_id"]).autodrafted.apply(lambda x: (x == True).mean()).rename("auto_share").reset_index()
o = o.merge(ad, on=["season", "team_id"], how="left")

done = o[o.season < 2026]  # postseason complete
print("team-seasons:", len(o), "| with postseason:", len(done))

print("\n== 1. Draft slot (first-round pick position) ==")
o["slot_grp"] = pd.cut(o.slot, [0, 3, 6, 9, 12, 16], labels=["1-3", "4-6", "7-9", "10-12", "13-16"])
done = o[o.season < 2026]
g = o.groupby("slot_grp", observed=True).agg(n=("win_pct", "size"), win_pct=("win_pct", "mean"), pf_rank=("pf_rank", "mean"))
g2 = done.groupby("slot_grp", observed=True).agg(n_po=("made_po", "size"), playoff_rate=("made_po", "mean"), po_wins=("po_w", "mean"), titles=("champ", "sum"))
print(g.join(g2).round(3).to_string())
print("Spearman slot vs win%:", round(o[["slot", "win_pct"]].corr("spearman").iloc[0, 1], 3))
print("No. 1 pick:", o[o.slot == 1].agg(dict(win_pct="mean", made_po="mean")).round(3).to_dict(), "titles:", int(done[done.slot == 1].champ.sum()), "of", len(done[done.slot == 1]))

print("\n== 2. Draft value (starter points from own draft picks, regular season) ==")
g = o.groupby("draft_q", observed=True).agg(n=("win_pct", "size"), win_pct=("win_pct", "mean"), pf_rank=("pf_rank", "mean"), share=("draft_share", "mean"))
g2 = done.groupby("draft_q", observed=True).agg(playoff_rate=("made_po", "mean"), po_wins=("po_w", "mean"), titles=("champ", "sum"))
print(g.join(g2).round(3).to_string())
print("Spearman draft_pts vs win%:", round(o[["draft_pts", "win_pct"]].corr("spearman").iloc[0, 1], 3),
      "| draft_share vs win%:", round(o[["draft_share", "win_pct"]].corr("spearman").iloc[0, 1], 3))
print("Among playoff teams, draft rank vs playoff wins (Spearman):", round(done[done.made_po][["draft_rank", "po_w"]].corr("spearman").iloc[0, 1], 3))

print("\n== 3. Champions ==")
ch = done[done.champ][["season", "owner", "slot", "draft_rank", "n_teams", "draft_share", "win_pct"]]
print(ch.round(3).to_string(index=False))
print("Median champion draft rank:", ch.draft_rank.median(), "| champs with top-4 draft:", int((ch.draft_rank <= 4).sum()), "of", len(ch))

print("\n== 4. Share of starting points from the draft, by era ==")
o["era"] = pd.cut(o.season, [2008, 2013, 2018, 2022, 2026], labels=["2009-13", "2014-18", "2019-22", "2023-26"])
print(o.groupby("era", observed=True).draft_share.mean().round(3).to_string())

print("\n== 5. Autodraft (2019-2026, 2024 flag missing) ==")
a = o[(o.season >= 2019) & (o.season != 2024)].copy()
a["auto"] = np.where(a.auto_share >= 0.5, "Mostly autodraft", "Drafted themselves")
ad_done = a[a.season < 2026]
print(a.groupby("auto").agg(n=("win_pct", "size"), win_pct=("win_pct", "mean"), draft_rank=("draft_rank", "mean")).join(
    ad_done.groupby("auto").agg(playoff_rate=("made_po", "mean"), titles=("champ", "sum"))).round(3).to_string())

print("\n== 6. Best and worst drafts (draft points vs season average) ==")
o["draft_vs_avg"] = o.draft_pts / o.groupby("season").draft_pts.transform("mean")
cols = ["season", "owner", "slot", "draft_pts", "draft_vs_avg", "w", "l", "t", "made_po", "champ"]
print(o.sort_values("draft_vs_avg", ascending=False).head(6)[cols].round(2).to_string(index=False))
print(o.sort_values("draft_vs_avg").head(6)[cols].round(2).to_string(index=False))

print("\n== 7. Best drafters by owner (5+ seasons): average draft rank as % of league ==")
o["draft_pctile"] = 1 - (o.draft_rank - 1) / (o.n_teams - 1)
b = o.groupby("owner").agg(seasons=("season", "size"), draft_pctile=("draft_pctile", "mean"), win_pct=("win_pct", "mean"))
print(b[b.seasons >= 5].sort_values("draft_pctile", ascending=False).round(3).to_string())
