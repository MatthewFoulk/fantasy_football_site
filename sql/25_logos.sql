-- Team logos (pipeline/fetch_logos.py). Image files themselves live in data/raw/logos/.
CREATE TABLE team_logos AS
SELECT * FROM read_csv('data/espn/team_logos.csv', header = true,
                       types = {'logo_host': 'VARCHAR', 'logo_link_id': 'VARCHAR', 'logo_type': 'VARCHAR', 'file': 'VARCHAR', 'sha256': 'VARCHAR'});

-- Append-only log of current-season logo changes, one row per change seen by the weekly run.
CREATE TABLE logo_history AS
SELECT * FROM read_csv('data/espn/logo_history.csv', header = true,
                       types = {'logo_host': 'VARCHAR', 'logo_link_id': 'VARCHAR', 'sha256': 'VARCHAR'});
