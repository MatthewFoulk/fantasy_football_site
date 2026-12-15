-- Core tables. Priority: manual decisions > ESPN > spreadsheet.
-- Every table records where its values came from.

-- Owners: people, independent of ESPN team IDs or accounts.
CREATE TABLE owners AS
SELECT owner_key, display_name FROM manual_owners;


-- One row per team per season, with its owner.
-- Owners come from the owner mapping; a season not yet in the mapping (e.g. a new
-- season) carries forward the team ID's most recent owner, flagged for review.
CREATE TABLE team_seasons AS
WITH name_fix AS (
    SELECT season, team_id, value AS team_name
    FROM manual_corrections
    WHERE table_name = 'team_seasons' AND field = 'team_name'
)
SELECT
    t.season,
    t.team_id,
    COALESCE(f.team_name, t.team_name)                 AS team_name,
    CASE WHEN f.team_name IS NULL THEN 'espn' ELSE 'manual' END AS team_name_source,
    a.alternate_name,
    t.abbrev,
    p.team_id IS NOT NULL                              AS is_placeholder,
    CASE WHEN p.team_id IS NULL THEN o.owner_key END   AS owner_key,
    CASE WHEN p.team_id IS NOT NULL THEN 'placeholder'
         WHEN o.season = t.season THEN o.source
         WHEN o.owner_key IS NOT NULL THEN 'carried_forward'
    END                                                AS owner_source,
    t.playoff_seed,
    t.final_rank,
    t.draft_day_projected_rank,
    t.acquisitions,
    t.trades
FROM espn_team_seasons t
LEFT JOIN manual_placeholder_teams p USING (season, team_id)
LEFT JOIN name_fix f USING (season, team_id)
LEFT JOIN manual_team_name_alternates a USING (season, team_id)
ASOF LEFT JOIN manual_owner_seasons o
       ON o.team_id = t.team_id AND t.season >= o.season;


-- One row per team per game.
-- Points exclude ESPN manual adjustments unless an adjustment is marked 'keep'.
-- Results come from ESPN (which applies playoff tiebreakers), except in games with an
-- ignored adjustment, where they are recomputed from the real scores.
CREATE TABLE games AS
WITH scored AS (
    SELECT
        g.*,
        a.decision AS adjustment_decision,
        g.points_base + CASE WHEN g.adjustment <> 0 AND COALESCE(a.decision, 'keep') = 'keep'
                             THEN g.adjustment ELSE 0 END AS points
    FROM espn_games g
    LEFT JOIN manual_score_adjustments a USING (season, week, team_id)
),
paired AS (
    SELECT
        me.*,
        opp.points AS opponent_points,
        (me.adjustment_decision = 'ignore' OR opp.adjustment_decision = 'ignore') AS has_ignored_adjustment
    FROM scored me
    JOIN scored opp
      ON opp.season = me.season AND opp.matchup_id = me.matchup_id AND opp.team_id = me.opponent_id
)
SELECT
    g.season,
    g.week,
    g.matchup_id,
    g.team_id,
    me.owner_key,
    g.opponent_id,
    opp.owner_key                                         AS opponent_owner_key,
    g.is_home,
    g.points,
    g.opponent_points,
    g.points - g.opponent_points                          AS margin,
    CASE WHEN NOT g.is_complete THEN NULL
         WHEN COALESCE(g.has_ignored_adjustment, false) THEN
              CASE WHEN g.points > g.opponent_points THEN 'W'
                   WHEN g.points < g.opponent_points THEN 'L' ELSE 'T' END
         ELSE g.espn_result
    END                                                   AS result,
    CASE WHEN g.playoff_tier = 'WINNERS_BRACKET' THEN 'playoff'
         WHEN g.playoff_tier <> 'NONE'          THEN 'consolation'
         WHEN g.week <= s.regular_season_weeks  THEN 'regular'
         ELSE 'other'
    END                                                   AS game_type,
    g.playoff_tier,
    g.is_complete,
    me.is_placeholder OR opp.is_placeholder               AS is_placeholder_game,
    me.is_placeholder                                     AS is_placeholder_team,
    g.adjustment,
    g.adjustment_decision,
    CASE WHEN COALESCE(g.has_ignored_adjustment, false) THEN 'espn, adjustment ignored (manual)'
         ELSE 'espn' END                                  AS source
FROM paired g
JOIN espn_settings s USING (season)
JOIN team_seasons me  ON me.season = g.season  AND me.team_id = g.team_id
JOIN team_seasons opp ON opp.season = g.season AND opp.team_id = g.opponent_id;


-- One row per season.
CREATE TABLE seasons AS
WITH finals AS (
    -- the championship is the last winners-bracket game of the season
    SELECT season, team_id, owner_key, opponent_id, opponent_owner_key, result, is_complete,
           week = MAX(week) OVER (PARTITION BY season) AS is_final
    FROM games
    WHERE game_type = 'playoff'
),
champs AS (
    SELECT season,
           ANY_VALUE(owner_key)          AS champion_owner_key,
           ANY_VALUE(team_id)            AS champion_team_id,
           ANY_VALUE(opponent_owner_key) AS runner_up_owner_key,
           COUNT(*)                      AS champion_rows
    FROM finals
    WHERE is_final AND is_complete AND result = 'W'
    GROUP BY season
),
scoring AS (
    SELECT season,
           BOOL_OR(points <> FLOOR(points)) AS has_decimal_scores,
           BOOL_AND(is_complete)            AS all_games_complete,
           MAX(week)                        AS last_week_played
    FROM games
    GROUP BY season
)
SELECT
    s.season,
    (SELECT COUNT(*) FROM team_seasons t WHERE t.season = s.season AND NOT t.is_placeholder) AS team_count,
    s.regular_season_weeks,
    s.playoff_team_count,
    s.final_week,
    CASE WHEN sc.has_decimal_scores THEN 'decimal' ELSE 'whole numbers' END AS scoring_precision,
    sc.all_games_complete AND sc.last_week_played = s.final_week            AS is_complete,
    c.champion_owner_key,
    c.champion_team_id,
    c.runner_up_owner_key,
    COALESCE(c.champion_rows, 0) AS champion_rows,
    s.waiver_type,
    s.faab_budget,
    s.lineup_json,
    s.scoring_json
FROM espn_settings s
JOIN scoring sc USING (season)
LEFT JOIN champs c USING (season);


-- Regular-season standings per team-season (official record: placeholder games count).
CREATE TABLE standings AS
SELECT
    season,
    team_id,
    ANY_VALUE(owner_key)                                   AS owner_key,
    COUNT(*) FILTER (WHERE result = 'W')                   AS wins,
    COUNT(*) FILTER (WHERE result = 'L')                   AS losses,
    COUNT(*) FILTER (WHERE result = 'T')                   AS ties,
    ROUND(SUM(points) FILTER (WHERE is_complete), 2)       AS points_for,
    ROUND(SUM(opponent_points) FILTER (WHERE is_complete), 2) AS points_against
FROM games
WHERE game_type = 'regular' AND NOT is_placeholder_team
GROUP BY season, team_id;
