-- Player-level tables (from data/espn/, staged by pipeline/stage_players.py).
-- Owners are attached through team_seasons, so player data follows the owner mapping.

CREATE TABLE player_weeks AS
SELECT p.*, t.owner_key
FROM read_csv('data/espn/player_weeks.csv', header = true,
              types = {'player_name': 'VARCHAR', 'position': 'VARCHAR', 'nfl_team': 'VARCHAR'}) p
JOIN team_seasons t USING (season, team_id);

CREATE TABLE draft_picks AS
SELECT d.*, t.owner_key
FROM read_csv('data/espn/draft_picks.csv', header = true,
              types = {'player_name': 'VARCHAR', 'autodrafted': 'BOOLEAN'}) d
LEFT JOIN team_seasons t USING (season, team_id);

CREATE TABLE transactions AS
SELECT x.*, t.owner_key
FROM read_csv('data/espn/transactions.csv', header = true,
              types = {'player_name': 'VARCHAR', 'item_type': 'VARCHAR', 'bid_amount': 'DOUBLE'}) x
LEFT JOIN team_seasons t USING (season, team_id);

CREATE TABLE free_agent_weeks  AS SELECT * FROM read_csv('data/espn/free_agent_weeks.csv', header = true);
CREATE TABLE activity          AS SELECT * FROM read_csv('data/espn/activity.csv', header = true,
                                       types = {'from_slot': 'VARCHAR', 'to_slot': 'VARCHAR', 'player_name': 'VARCHAR'});
CREATE TABLE team_name_changes AS SELECT * FROM read_csv('data/espn/team_name_changes.csv', header = true,
                                       types = {'old_value': 'VARCHAR', 'new_value': 'VARCHAR'});
CREATE TABLE player_cards      AS SELECT * FROM read_csv('data/espn/player_cards.csv', header = true);

-- Starters' points per team-week, to check against the game score.
CREATE TABLE lineup_totals AS
SELECT season, week, team_id,
       -- a starter with no stats row (bye, inactive) scored 0
       ROUND(SUM(COALESCE(points, 0)) FILTER (WHERE is_starter), 2) AS starter_points,
       COUNT(*) FILTER (WHERE is_starter AND points IS NULL) AS starters_missing_points
FROM player_weeks
GROUP BY ALL;
