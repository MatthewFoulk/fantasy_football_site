-- Data checks. Each row is one check: severity 'error' fails the build, 'warning' is
-- listed for review. `failures` counts offending rows; `example` shows one of them.

CREATE TABLE data_checks AS
WITH checks AS (

    -- every ESPN game row became exactly one game row (nothing lost in pairing)
    SELECT 'every ESPN game row is paired with its opponent' AS check_name, 'error' AS severity,
           (SELECT COUNT(*) FROM espn_games) - (SELECT COUNT(*) FROM games) AS failures,
           NULL AS example

    UNION ALL
    SELECT 'no duplicate team-weeks', 'error', COUNT(*), ANY_VALUE(season || ' wk ' || week || ' team ' || team_id)
    FROM (SELECT season, week, team_id FROM games GROUP BY ALL HAVING COUNT(*) > 1)

    UNION ALL
    SELECT 'both sides of every game agree on the score', 'error', COUNT(*), ANY_VALUE(a.season || ' wk ' || a.week)
    FROM games a JOIN games b
      ON a.season = b.season AND a.matchup_id = b.matchup_id AND a.opponent_id = b.team_id
    WHERE a.points <> b.opponent_points OR (a.result = 'W') <> (b.result = 'L')

    UNION ALL
    SELECT 'every real team-season has an owner', 'error', COUNT(*), ANY_VALUE(season || ' team ' || team_id)
    FROM team_seasons WHERE owner_key IS NULL AND NOT is_placeholder

    UNION ALL
    SELECT 'no owner has two teams in one season', 'error', COUNT(*), ANY_VALUE(season || ' ' || owner_key)
    FROM (SELECT season, owner_key FROM team_seasons WHERE owner_key IS NOT NULL GROUP BY ALL HAVING COUNT(*) > 1)

    UNION ALL
    SELECT 'owner mapping uses known owners', 'error', COUNT(*), ANY_VALUE(owner_key)
    FROM manual_owner_seasons WHERE owner_key NOT IN (SELECT owner_key FROM owners)

    UNION ALL
    SELECT 'owner mapping rows match an ESPN team-season', 'error', COUNT(*), ANY_VALUE(season || ' team ' || team_id)
    FROM manual_owner_seasons m
    WHERE NOT EXISTS (SELECT 1 FROM espn_team_seasons t WHERE t.season = m.season AND t.team_id = m.team_id)

    UNION ALL
    SELECT 'every ESPN score adjustment has a decision', 'error', COUNT(*), ANY_VALUE(season || ' wk ' || week || ' team ' || team_id)
    FROM games WHERE adjustment <> 0 AND adjustment_decision IS NULL

    UNION ALL
    SELECT 'every completed season has exactly one champion', 'error', COUNT(*), ANY_VALUE(season)
    FROM seasons WHERE is_complete AND champion_rows <> 1

    UNION ALL
    SELECT 'real teams play the same number of regular-season games', 'error', COUNT(*), ANY_VALUE(season)
    FROM (SELECT season FROM standings
          JOIN seasons USING (season) WHERE seasons.is_complete
          GROUP BY season HAVING COUNT(DISTINCT wins + losses + ties) > 1)

    -- warnings: things for a person to look at
    UNION ALL
    SELECT 'owners carried forward from the previous season (confirm in owner_seasons.csv)', 'warning',
           COUNT(*), ANY_VALUE(season || ' team ' || team_id || ' -> ' || owner_key)
    FROM team_seasons WHERE owner_source = 'carried_forward'

    UNION ALL
    SELECT 'spreadsheet game scores that differ from ESPN', 'warning', COUNT(*),
           ANY_VALUE(g.season || ' wk ' || g.week || ' team ' || g.team_id)
    FROM games g JOIN sheet_weekly w USING (season, week, team_id)
    WHERE ABS(g.points - w.points_for) > 0.01 AND NOT g.is_placeholder_game

    UNION ALL
    SELECT 'spreadsheet results that differ from ours', 'warning', COUNT(*),
           ANY_VALUE(g.season || ' wk ' || g.week || ' team ' || g.team_id)
    FROM games g JOIN sheet_weekly w USING (season, week, team_id)
    WHERE g.result <> w.result AND NOT g.is_placeholder_game

    UNION ALL
    SELECT 'starters'' points add up to the game score (2018+)', 'warning',
           COUNT(*), ANY_VALUE(g.season || ' wk ' || g.week || ' team ' || g.team_id || ': ' || l.starter_points || ' vs ' || g.points)
    FROM games g JOIN lineup_totals l USING (season, week, team_id)
    WHERE g.is_complete AND NOT g.is_placeholder_team AND g.season >= 2018
      AND ABS(l.starter_points - g.points) > 0.05

    UNION ALL
    SELECT 'pre-2018 lineups where ESPN no longer has every starter (info)', 'warning', COUNT(*),
           ANY_VALUE(g.season || ' wk ' || g.week || ' team ' || g.team_id || ': ' || l.starter_points || ' vs ' || g.points)
    FROM games g JOIN lineup_totals l USING (season, week, team_id)
    WHERE g.is_complete AND NOT g.is_placeholder_team AND g.season < 2018
      AND ABS(l.starter_points - g.points) > 0.05

    UNION ALL
    SELECT 'completed games with no lineup data', 'warning', COUNT(*), ANY_VALUE(g.season || ' wk ' || g.week)
    FROM games g LEFT JOIN lineup_totals l USING (season, week, team_id)
    WHERE g.is_complete AND NOT g.is_placeholder_team AND l.team_id IS NULL

    -- nfl_player_weeks is the full record of player points; roster points must agree with it
    UNION ALL
    SELECT 'rostered players'' points match ESPN''s all-player feed', 'warning', COUNT(*),
           ANY_VALUE(r.season || ' wk ' || r.week || ' ' || r.player_name || ': ' || r.points || ' vs ' || n.points)
    FROM player_weeks r JOIN nfl_player_weeks n USING (season, week, player_id)
    WHERE ABS(r.points - n.points) > 0.05

    UNION ALL
    SELECT 'rostered players who scored are in ESPN''s all-player feed', 'warning', COUNT(*),
           ANY_VALUE(r.season || ' wk ' || r.week || ' ' || r.player_name)
    FROM player_weeks r
    WHERE r.points <> 0
      AND r.season IN (SELECT DISTINCT season FROM nfl_player_weeks)
      AND r.week <= (SELECT MAX(week) FROM nfl_player_weeks n WHERE n.season = r.season)
      AND NOT EXISTS (SELECT 1 FROM nfl_player_weeks n
                      WHERE n.season = r.season AND n.week = r.week AND n.player_id = r.player_id)

    -- ESPN's season totals (used for ranks) must equal the weeks we have, so a season-long
    -- rank never comes from partial data. Current season only: a finished season's ESPN
    -- total also counts the NFL weeks after our fantasy season ends.
    UNION ALL
    SELECT 'ESPN season totals match the sum of every week', 'warning', COUNT(*),
           ANY_VALUE(s.season || ' ' || s.player_name || ': ' || s.points || ' vs ' || w.total)
    FROM nfl_player_seasons s
    JOIN (SELECT season, player_id, ROUND(SUM(points), 2) AS total FROM nfl_player_weeks GROUP BY ALL) w
      USING (season, player_id)
    WHERE ABS(s.points - w.total) > 0.1 AND s.season = (SELECT MAX(season) FROM nfl_player_seasons)

    UNION ALL
    SELECT 'spreadsheet season records that differ from ours', 'warning', COUNT(*),
           ANY_VALUE(s.season || ' team ' || s.team_id)
    FROM standings s JOIN sheet_seasons x USING (season, team_id)
    WHERE s.wins <> x.wins OR s.losses <> x.losses OR s.ties <> x.ties
       OR ABS(s.points_for - x.points_for) > 0.01
)
SELECT * FROM checks;
