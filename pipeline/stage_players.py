"""Turn raw player-level ESPN data into clean CSVs in data/espn/ (committed).

Writes:
  player_weeks.csv       every rostered player, every week: slot, points, projection
  draft_picks.csv        every draft pick, every season
  transactions.csv       adds, drops, waiver claims (with bids), accepted trades
  nfl_player_weeks.csv   every NFL player's points each week, rostered or not (2018+)
  nfl_player_seasons.csv ESPN's season total and position rank for every NFL player (2018+)
  activity.csv           timestamped moves incl. lineup changes (saved from the current season on)
  team_name_changes.csv  team name / abbreviation changes (saved from the current season on)
  player_cards.csv       ESPN ownership %, rankings, injury status (latest snapshot)

Kept out on purpose: chat, ESPN usernames/account IDs, owner-assignment events,
trade proposals and declines, and ESPN's written player outlooks (ESPN's content).

Seasons with no raw data on this machine keep their committed rows (see config.write_staged).

Usage:  python pipeline/stage_players.py
"""

from datetime import datetime, timezone

from espn_api.football.constant import POSITION_MAP, PRO_TEAM_MAP

from config import RAW_ESPN, current_season, seasons_with_raw, write_staged
from espn_client import load_raw_gz

# ESPN's defaultPositionId (a player's position) is not the same code as a lineup slot
PLAYER_POSITION = {1: "QB", 2: "RB", 3: "WR", 4: "TE", 5: "K", 16: "D/ST"}
BENCH_SLOTS = {"BE", "IR"}
ACTIVITY_LABELS = {
    178: "free agent added", 179: "dropped", 180: "waiver claim", 181: "dropped",
    239: "dropped", 244: "traded", 188: "lineup move",
}
NAME_CHANGE_LABELS = {164: "team name", 162: "abbreviation"}


def to_iso(ms):
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat() if ms else None


def points(player, source):
    """source 0 = actual points, 1 = ESPN projection, for the week stored with the player."""
    for s in player.get("stats", []):
        if s.get("statSourceId") == source:
            return round(s.get("appliedTotal", 0), 2)
    return None


def weeks_saved(season, kind):
    folder = RAW_ESPN / str(season) / kind
    return sorted(int(p.name[4:6]) for p in folder.glob("week*.json.gz")) if folder.exists() else []


def player_row(season, week, team, entry, slot, is_starter, actual, source):
    p = entry["player"]
    return {
        "season": season, "week": week, "team_id": int(team),
        "player_id": entry["playerId"], "player_name": p.get("fullName"),
        "position": PLAYER_POSITION.get(p.get("defaultPositionId")),
        "nfl_team": PRO_TEAM_MAP.get(p.get("proTeamId")),
        "lineup_slot": slot, "is_starter": is_starter,
        "points": actual, "projected_points": points(p, 1),
        "acquisition_type": entry.get("acquisitionType"), "source": source,
    }


def player_weeks(season):
    """Every rostered player, every week.

    2018+: the weekly roster has each player's slot and points.
    Before 2018: the roster snapshot's slots are unreliable and carry no points. The
    starting lineup that actually played (with points) is stored on the matchup, but
    its slot codes are meaningless, so starters get a blank slot; everyone else on the
    roster is listed as bench without points.
    """
    rows = []
    for week in weeks_saved(season, "rosters"):
        rosters = load_raw_gz(season, f"rosters/week{week:02d}")
        starters = load_raw_gz(season, f"starters/week{week:02d}")
        for team, entries in rosters.items():
            if starters is None:
                for e in entries:
                    slot = POSITION_MAP.get(e["lineupSlotId"], e["lineupSlotId"])
                    rows.append(player_row(season, week, team, e, slot, slot not in BENCH_SLOTS,
                                           points(e["player"], 0), "roster"))
                continue
            lineup = starters.get(team, [])
            started = {e["playerId"] for e in lineup}
            rows += [player_row(season, week, team, e, None, True, e.get("appliedStatTotal"), "matchup")
                     for e in lineup]
            rows += [player_row(season, week, team, e, "BE", False, None, "roster")
                     for e in entries if e["playerId"] not in started]
    return rows


def player_names(rows):
    return {r["player_id"]: r["player_name"] for r in rows}


def draft_picks(season, names):
    raw = load_raw_gz(season, "draft") or {}
    picks = raw.get("draftDetail", {}).get("picks", [])
    return [{
        "season": season, "overall_pick": p.get("overallPickNumber"), "round": p.get("roundId"),
        "round_pick": p.get("roundPickNumber"), "team_id": p.get("teamId"),
        "player_id": p.get("playerId"), "player_name": names.get(p.get("playerId")),
        # ESPN only records autodraft from 2019; earlier seasons show 0 for everyone
        "autodrafted": bool(p.get("autoDraftTypeId")) if season >= 2019 else None,
        "keeper": p.get("keeper"), "bid_amount": p.get("bidAmount") or None,
    } for p in picks]


def transactions(season, names):
    rows = []
    for week in weeks_saved(season, "transactions"):
        for t in load_raw_gz(season, f"transactions/week{week:02d}"):
            items = t.get("items") or [{}]
            for item in items:
                rows.append({
                    "season": season, "week": t.get("scoringPeriodId"), "transaction_id": t.get("id"),
                    "date": to_iso(t.get("processDate") or t.get("proposedDate")),
                    "type": t.get("type"), "status": t.get("status"), "team_id": t.get("teamId"),
                    "bid_amount": t.get("bidAmount"), "item_type": item.get("type"),
                    "player_id": item.get("playerId"), "player_name": names.get(item.get("playerId")),
                    "from_team_id": item.get("fromTeamId"), "to_team_id": item.get("toTeamId"),
                    "details_missing": t.get("type") == "TRADE_ACCEPT" and not t.get("items"),
                })
    return rows


def nfl_player_weeks(season):
    rows = []
    for week in weeks_saved(season, "nfl_players"):
        for p in load_raw_gz(season, f"nfl_players/week{week:02d}"):
            rows.append({
                "season": season, "week": week, "player_id": p.get("id"), "player_name": p.get("fullName"),
                "position": PLAYER_POSITION.get(p.get("defaultPositionId")),
                "nfl_team": PRO_TEAM_MAP.get(p.get("proTeamId")),
                "points": points(p, 0), "projected_points": points(p, 1),
            })
    return rows


def nfl_player_seasons(season):
    rows = []
    for p in load_raw_gz(season, "nfl_season") or []:
        rows.append({
            "season": season, "player_id": p.get("id"), "player_name": p.get("fullName"),
            "position": PLAYER_POSITION.get(p.get("defaultPositionId")),
            "nfl_team": PRO_TEAM_MAP.get(p.get("proTeamId")),
            "points": None if p.get("points") is None else round(p["points"], 2),
            "position_rank": p.get("positionalRanking"), "overall_rank": p.get("totalRanking"),
        })
    return rows


def activity(season, names):
    moves, renames = [], []
    for topic in load_raw_gz(season, "activity") or []:
        if topic.get("type") not in ("ACTIVITY_TRANSACTIONS", "ACTIVITY_SETTINGS"):
            continue  # chat, reminders and status events are not staged
        for m in topic.get("messages", []):
            kind, when = m.get("messageTypeId"), to_iso(m.get("date"))
            if kind in ACTIVITY_LABELS:
                is_lineup = kind == 188
                moves.append({
                    "season": season, "date": when, "event": ACTIVITY_LABELS[kind],
                    "team_id": m.get("for") if is_lineup else m.get("to"),
                    "player_id": m.get("targetId"), "player_name": names.get(m.get("targetId")),
                    "from_slot": POSITION_MAP.get(m.get("from")) if is_lineup else None,
                    "to_slot": POSITION_MAP.get(m.get("to")) if is_lineup else None,
                    "bid_amount": m.get("for") if kind == 180 else None,
                })
            elif kind in NAME_CHANGE_LABELS:
                renames.append({"season": season, "date": when, "team_id": m.get("targetId"),
                                "field": NAME_CHANGE_LABELS[kind],
                                "old_value": m.get("from"), "new_value": m.get("to")})
    return moves, renames


def player_cards(season):
    rows = []
    for c in load_raw_gz(season, "player_cards") or []:
        p, own = c["player"], c["player"].get("ownership") or {}
        rows.append({
            "season": season, "player_id": c.get("id"), "player_name": p.get("fullName"),
            "position": PLAYER_POSITION.get(p.get("defaultPositionId")),
            "on_team_id": c.get("onTeamId"), "injury_status": p.get("injuryStatus"),
            "percent_owned": round(own.get("percentOwned", 0), 1),
            "percent_started": round(own.get("percentStarted", 0), 1),
            "average_draft_position": round(own.get("averageDraftPosition", 0), 1),
            "auction_value": c.get("draftAuctionValue"),
        })
    return rows


def main():
    out = {k: [] for k in ("player_weeks", "draft_picks", "transactions", "nfl_player_weeks",
                           "nfl_player_seasons", "activity", "team_name_changes", "player_cards")}
    staged = seasons_with_raw("rosters")  # other seasons keep their committed rows
    for season in staged:
        weeks = player_weeks(season)
        names = player_names(weeks)
        out["player_weeks"] += weeks
        out["draft_picks"] += draft_picks(season, names)
        out["transactions"] += transactions(season, names)
        nfl_weeks = nfl_player_weeks(season)
        out["nfl_player_weeks"] += nfl_weeks
        out["nfl_player_seasons"] += nfl_player_seasons(season)
        if season == current_season():
            names |= {r["player_id"]: r["player_name"] for r in nfl_weeks}
            moves, renames = activity(season, names)
            out["activity"] += moves
            out["team_name_changes"] += renames
            out["player_cards"] += player_cards(season)
    for name, rows in out.items():
        print(f"data/espn/{name}.csv: {write_staged(name, rows, staged):,} rows")


if __name__ == "__main__":
    main()
