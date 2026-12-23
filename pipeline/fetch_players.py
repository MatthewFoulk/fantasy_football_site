"""Fetch player-level data from ESPN: weekly rosters and points, drafts, transactions,
every NFL player's weekly points and ESPN's season totals and ranks (rostered or not),
and (current season only) the activity log and player cards.

Everything is saved compressed under data/raw/espn/<season>/ (gitignored).
Completed seasons are fetched once; the current season is refreshed every run,
because ESPN discards its activity log and free-agent history when a new season starts.

Privacy: direct messages are dropped before anything is saved. Trade proposals and
declines are dropped too (ESPN shows details only for the logged-in owner's).

Usage:  python pipeline/fetch_players.py             # current season
        python pipeline/fetch_players.py --all       # every season since 2009 (slow, once)
        python pipeline/fetch_players.py 2018 2020   # specific seasons
        add --refresh to re-fetch weeks already saved
"""

import sys

from config import all_seasons, current_season
from espn_client import EspnClient, EspnError, load_credentials, load_raw_gz, save_raw_gz

DROPPED_TRANSACTION_TYPES = {"TRADE_PROPOSAL", "TRADE_DECLINE"}
DROPPED_TOPIC_TYPES = {"CHAT_DIRECT_MESSAGE"}
NFL_PLAYER_LIMIT = 2000  # ESPN's player pool is about 1,100 players; this takes them all
ALL_STATUSES = ["FREEAGENT", "WAIVERS", "ONTEAM"]
STARTER_POINTS_FROM_BOXSCORE_BEFORE = 2018  # older rosters carry no weekly points


def trim_player(player: dict, week: int) -> dict:
    """Keep identity plus only this week's stats (ESPN sends the whole season every time)."""
    return {
        "id": player.get("id"),
        "fullName": player.get("fullName"),
        "defaultPositionId": player.get("defaultPositionId"),
        "proTeamId": player.get("proTeamId"),
        "injuryStatus": player.get("injuryStatus"),
        "stats": [s for s in player.get("stats", [])
                  if s.get("scoringPeriodId") == week and s.get("statSplitTypeId") == 1],
    }


def trim_entry(entry: dict, week: int) -> dict:
    pool = entry.get("playerPoolEntry", {})
    return {
        "playerId": entry.get("playerId"),
        "lineupSlotId": entry.get("lineupSlotId"),
        "acquisitionType": entry.get("acquisitionType"),
        "acquisitionDate": entry.get("acquisitionDate"),
        "appliedStatTotal": pool.get("appliedStatTotal"),
        "player": trim_player(pool.get("player", {}), week),
    }


def weeks_of(league: dict) -> range:
    status = league.get("status", {})
    last = min(status.get("latestScoringPeriod", 0), status.get("finalScoringPeriod", 0))
    return range(1, last + 1)


def fetch_rosters(client, season, week):
    data = client.get(season, ["mRoster"], scoring_period=week)
    return {t["id"]: [trim_entry(e, week) for e in t.get("roster", {}).get("entries", [])]
            for t in data.get("teams", [])}


def fetch_starters(client, season, week):
    """Pre-2018: starters' points live on the matchup, not the roster."""
    flt = {"schedule": {"filterMatchupPeriodIds": {"value": [week]}}}
    data = client.get(season, ["mMatchupScore", "mScoreboard"], scoring_period=week, fantasy_filter=flt)
    out = {}
    for game in data.get("schedule", []):
        for side in ("home", "away"):
            if side in game:
                roster = game[side].get("rosterForMatchupPeriod", {}).get("entries", [])
                out[game[side]["teamId"]] = [trim_entry(e, week) for e in roster]
    return out


def fetch_transactions(client, season, week):
    data = client.get(season, ["mTransactions2"], scoring_period=week)
    return [t for t in data.get("transactions", []) if t.get("type") not in DROPPED_TRANSACTION_TYPES]


def fetch_nfl_players(client, season, week):
    """Every NFL player's points and projection for one week, rostered or not.

    Rosters only cover the weeks a player sat on a fantasy team, so adding up roster
    weeks undercounts anyone who spent time on waivers. This is the full record."""
    flt = {"players": {
        "filterStatus": {"value": ALL_STATUSES},
        "limit": NFL_PLAYER_LIMIT,
        "sortAppliedStatTotal": {"sortAsc": False, "sortPriority": 1, "value": f"01{season}{week}"},
    }}
    data = client.get(season, ["kona_player_info"], scoring_period=week, fantasy_filter=flt)
    players = [trim_player(p.get("player", {}), week) for p in data.get("players", [])]
    return [p for p in players if p["stats"]]


def fetch_nfl_season(client, season):
    """ESPN's season total and position rank for every NFL player: the numbers ESPN's
    player pages show. Use these for season-long ranks, never sums of roster weeks."""
    flt = {"players": {
        "filterStatus": {"value": ALL_STATUSES},
        "limit": NFL_PLAYER_LIMIT,
        "sortAppliedStatTotal": {"sortAsc": False, "sortPriority": 1, "value": f"00{season}"},
    }}
    data = client.get(season, ["kona_player_info"], fantasy_filter=flt)
    out = []
    for p in data.get("players", []):
        player = p.get("player", {})
        total = next((s.get("appliedTotal") for s in player.get("stats", [])
                      if s.get("seasonId") == season and s.get("statSourceId") == 0
                      and s.get("statSplitTypeId") == 0), None)
        rating = (p.get("ratings") or {}).get("0") or {}
        out.append({
            "id": player.get("id"), "fullName": player.get("fullName"),
            "defaultPositionId": player.get("defaultPositionId"), "proTeamId": player.get("proTeamId"),
            "points": total, "positionalRanking": rating.get("positionalRanking"),
            "totalRanking": rating.get("totalRanking"),
        })
    return out


def fetch_activity(client, season):
    topics, offset = [], 0
    while True:
        flt = {"communication": {"topics": {
            "limit": 200, "offset": offset, "sortMessageDate": {"sortPriority": 1, "sortAsc": False}}}}
        page = client.get(season, ["kona_league_communication"], fantasy_filter=flt)
        batch = page.get("communication", {}).get("topics", [])
        topics += [t for t in batch if t.get("type") not in DROPPED_TOPIC_TYPES]
        if len(batch) < 200:
            return topics
        offset += 200


def fetch_player_cards(client, season, player_ids):
    """ESPN returns at most 50 cards per request and rejects an explicit limit."""
    ids, players = sorted(player_ids), []
    for i in range(0, len(ids), 50):
        flt = {"players": {"filterIds": {"value": ids[i:i + 50]}}}
        players += client.get(season, ["kona_playercard"], fantasy_filter=flt).get("players", [])
    cards = []
    for p in players:
        player = p.get("player", {})
        cards.append({
            "id": p.get("id"), "onTeamId": p.get("onTeamId"), "status": p.get("status"),
            "draftAuctionValue": p.get("draftAuctionValue"), "keeperValue": p.get("keeperValue"),
            "ratings": p.get("ratings"),
            "player": {k: player.get(k) for k in (
                "id", "fullName", "defaultPositionId", "proTeamId", "injuryStatus", "injured",
                "ownership", "draftRanksByRankType", "rankings", "outlooks", "lastNewsDate")},
        })
    return cards


def fetch_season(season, refresh=False):
    client = EspnClient(*load_credentials(season))
    is_current = season == current_season()
    league = client.get(season, ["mStatus", "mSettings"])

    draft = client.get(season, ["mDraftDetail"]).get("draftDetail", {})
    save_raw_gz(season, "draft", {"draftDetail": draft,
                                  "draftSettings": league.get("settings", {}).get("draftSettings")})

    weeks = list(weeks_of(league))
    recent = set(weeks[-2:]) if is_current else set()  # current week may still change
    rostered = set()
    for week in weeks:
        name = f"rosters/week{week:02d}"
        if refresh or week in recent or load_raw_gz(season, name) is None:
            rosters = fetch_rosters(client, season, week)
            if season < STARTER_POINTS_FROM_BOXSCORE_BEFORE:
                save_raw_gz(season, f"starters/week{week:02d}", fetch_starters(client, season, week))
            save_raw_gz(season, name, rosters)
        else:
            rosters = load_raw_gz(season, name)
        rostered |= {e["playerId"] for entries in rosters.values() for e in entries}

        tx_name = f"transactions/week{week:02d}"
        if season >= 2018 and (refresh or week in recent or load_raw_gz(season, tx_name) is None):
            save_raw_gz(season, tx_name, fetch_transactions(client, season, week))

        nfl_name = f"nfl_players/week{week:02d}"
        if refresh or week in recent or load_raw_gz(season, nfl_name) is None:
            try:
                save_raw_gz(season, nfl_name, fetch_nfl_players(client, season, week))
            except EspnError as e:  # ESPN may not serve the player pool for its oldest seasons
                print(f"  {season} week {week:2d}: no NFL player data ({e})")
        print(f"  {season} week {week:2d} done")

    if is_current or refresh or load_raw_gz(season, "nfl_season") is None:
        try:
            save_raw_gz(season, "nfl_season", fetch_nfl_season(client, season))
        except EspnError as e:
            print(f"  {season}: no NFL season totals ({e})")

    if is_current:
        save_raw_gz(season, "activity", fetch_activity(client, season))
        save_raw_gz(season, "player_cards", fetch_player_cards(client, season, rostered))
        print(f"  {season} activity log and {len(rostered)} player cards saved")


def main():
    args = sys.argv[1:]
    refresh = "--refresh" in args
    args = [a for a in args if a != "--refresh"]
    seasons = list(all_seasons()) if args == ["--all"] else [int(a) for a in args] or [current_season()]
    for season in seasons:
        try:
            fetch_season(season, refresh)
        except EspnError as e:
            print(f"  {season} FAILED: {e}")


if __name__ == "__main__":
    main()
