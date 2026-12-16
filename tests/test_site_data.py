"""The JSON the site is built from: games, owners, champions and the odds model."""

from collections import Counter, defaultdict

import pytest

from conftest import league, load, season, seasons


@pytest.mark.parametrize("year", seasons())
def test_games_are_consistent(year):
    data = season(year)
    teams = {t["team_id"] for t in data["teams"]}
    seen = Counter()
    for g in data["games"]:
        assert g["team_id"] in teams, f"{year} week {g['week']}: unknown team {g['team_id']}"
        if g["opponent_id"] is not None:
            assert g["opponent_id"] in teams
            assert g["opponent_id"] != g["team_id"]
        if g["is_complete"]:
            assert g["points"] >= 0
        for side in (g["team_id"], g["opponent_id"]):
            if side is not None:
                seen[(g["week"], g["game_type"], side)] += 1
    doubled = [k for k, n in seen.items() if n > 1]
    assert not doubled, f"{year}: a team plays twice in one week: {doubled[:3]}"


@pytest.mark.parametrize("year", seasons())
def test_every_real_team_has_a_known_owner(year):
    owners = load("owners.json")
    for t in season(year)["teams"]:
        if not t["is_placeholder"]:
            assert t["owner_key"] in owners, f"{year} team {t['team_id']} has no known owner"


def test_every_finished_season_has_one_champion():
    for s in league():
        if s["is_complete"]:
            assert s["champion_team_id"] is not None, f"{s['season']} is complete but has no champion"
            assert s["champion_owner_key"] != s["runner_up_owner_key"]


def test_owner_names_are_unique():
    names = list(load("owners.json").values())
    assert len(names) == len(set(names))


def test_title_odds_add_up():
    """Each bracket snapshot: 2 finalists and 1 champion in total. Semifinal chances add
    up to 4 before the quarterfinals; once a round is played only live teams count."""
    model = load("model.json")
    cols = model["bracket"]["columns"]
    snaps = defaultdict(list)
    for row in model["bracket"]["rows"]:
        r = dict(zip(cols, row))
        snaps[(r["season"], r["as_of_week"])].append(r)
    assert snaps, "model.json has no bracket odds"
    for key, rows in snaps.items():
        assert 2 - 0.01 <= sum(r["reach_semis"] for r in rows) <= 4 + 0.01, key
        assert sum(r["reach_final"] for r in rows) == pytest.approx(2, abs=0.01), key
        assert sum(r["win_title"] for r in rows) == pytest.approx(1, abs=0.01), key
        for r in rows:
            assert 0 <= r["win_title"] <= r["reach_final"] <= r["reach_semis"] <= 1, key


def test_model_parameters_are_sane():
    params = load("model.json")["params"]
    assert 10 < params["game_spread_sd"] < 60
    accuracy = params["backtest_leave_one_season_out"]
    assert accuracy, "the model has no back-test results"
