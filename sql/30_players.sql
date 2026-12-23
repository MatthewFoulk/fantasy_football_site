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

-- Every NFL player's points each week, rostered or not, with the fantasy team (if any)
-- that had him that week. Season-long totals and ranks come from nfl_player_seasons
-- (ESPN's own numbers): never add up player_weeks for them, because it only covers the
-- weeks a player was on a fantasy roster.
CREATE TABLE nfl_player_weeks AS
SELECT n.*, r.team_id AS fantasy_team_id, r.owner_key
FROM read_csv('data/espn/nfl_player_weeks.csv', header = true,
              types = {'player_name': 'VARCHAR', 'position': 'VARCHAR', 'nfl_team': 'VARCHAR',
                       'points': 'DOUBLE', 'projected_points': 'DOUBLE'}) n
LEFT JOIN player_weeks r USING (season, week, player_id);

-- ESPN's full NFL regular season (for finished seasons this includes the weeks after
-- our fantasy season ends), with ESPN's position and overall ranks
CREATE TABLE nfl_player_seasons AS
SELECT * FROM read_csv('data/espn/nfl_player_seasons.csv', header = true,
                       types = {'player_name': 'VARCHAR', 'position': 'VARCHAR', 'nfl_team': 'VARCHAR',
                                'points': 'DOUBLE'});

-- Players no fantasy team had that week
CREATE TABLE free_agent_weeks AS
SELECT season, week, player_id, player_name, position, nfl_team, points, projected_points
FROM nfl_player_weeks WHERE fantasy_team_id IS NULL;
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
