-- Load committed CSVs as-is. Prefixes show where each table comes from:
--   espn_*   cleaned ESPN API data        (data/espn/)
--   sheet_*  the original spreadsheet     (data/sheet/)
--   manual_* hand-maintained decisions    (data/manual/)

CREATE TABLE espn_games        AS SELECT * FROM read_csv('data/espn/games.csv', header = true);
CREATE TABLE espn_team_seasons AS SELECT * FROM read_csv('data/espn/team_seasons.csv', header = true,
                                                         types = {'team_name': 'VARCHAR', 'abbrev': 'VARCHAR'});
CREATE TABLE espn_settings     AS SELECT * FROM read_csv('data/espn/settings.csv', header = true);
-- ESPN's playoff odds by week, saved weekly from 2026 week 14 on (ESPN keeps no history)
CREATE TABLE playoff_odds      AS SELECT * FROM read_csv('data/espn/playoff_odds.csv', header = true,
                                                         types = {'clinch_type': 'VARCHAR'});

CREATE TABLE sheet_weekly       AS SELECT * FROM read_csv('data/sheet/weekly.csv', header = true);
CREATE TABLE sheet_seasons      AS SELECT * FROM read_csv('data/sheet/seasons.csv', header = true,
                                                          types = {'team_name': 'VARCHAR', 'abbrev': 'VARCHAR'});
CREATE TABLE sheet_rule_changes AS SELECT * FROM read_csv('data/sheet/rule_changes.csv', header = true);

CREATE TABLE manual_owners            AS SELECT * FROM read_csv('data/manual/owners.csv', header = true);
CREATE TABLE manual_owner_seasons     AS SELECT * FROM read_csv('data/manual/owner_seasons.csv', header = true,
                                                                types = {'note': 'VARCHAR'});
CREATE TABLE manual_placeholder_teams AS SELECT * FROM read_csv('data/manual/placeholder_teams.csv', header = true);
CREATE TABLE manual_score_adjustments AS SELECT * FROM read_csv('data/manual/score_adjustments.csv', header = true);
CREATE TABLE manual_team_name_alternates AS SELECT * FROM read_csv('data/manual/team_name_alternates.csv', header = true);
CREATE TABLE manual_corrections AS SELECT * FROM read_csv('data/manual/corrections.csv', header = true,
    columns = {'table_name': 'VARCHAR', 'season': 'INTEGER', 'week': 'INTEGER', 'team_id': 'INTEGER',
               'field': 'VARCHAR', 'value': 'VARCHAR', 'reason': 'VARCHAR'});
