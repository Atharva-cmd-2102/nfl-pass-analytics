-- NFL Pass Analytics Database Schema

-- Games table
CREATE TABLE IF NOT EXISTS games (
    game_id INTEGER PRIMARY KEY,
    season INTEGER,
    week INTEGER,
    game_date TEXT,
    home_team_abbr TEXT,
    visitor_team_abbr TEXT
);

-- Plays table
CREATE TABLE IF NOT EXISTS plays (
    game_id INTEGER,
    play_id INTEGER,
    quarter INTEGER,
    game_clock TEXT,
    down INTEGER,
    yards_to_go INTEGER,
    yardline_side TEXT,
    yardline_number INTEGER,
    possession_team TEXT,
    defensive_team TEXT,
    offense_formation TEXT,
    receiver_alignment TEXT,
    route_of_targeted_receiver TEXT,
    play_action TEXT,
    dropback_type TEXT,
    dropback_distance REAL,
    pass_result TEXT,
    pass_length TEXT,
    pass_location_type TEXT,
    defenders_in_the_box INTEGER,
    team_coverage_man_zone TEXT,
    team_coverage_type TEXT,
    yards_gained INTEGER,
    expected_points_added REAL,
    pre_snap_home_score INTEGER,
    pre_snap_visitor_score INTEGER,
    play_description TEXT,
    PRIMARY KEY (game_id, play_id),
    FOREIGN KEY (game_id) REFERENCES games(game_id)
);

-- Separation metrics table
CREATE TABLE IF NOT EXISTS separation_metrics (
    game_id INTEGER,
    play_id INTEGER,
    avg_separation REAL,
    min_separation REAL,
    max_separation REAL,
    avg_2nd_defender REAL,
    receiver TEXT,
    PRIMARY KEY (game_id, play_id),
    FOREIGN KEY (game_id, play_id) REFERENCES plays(game_id, play_id)
);

-- Reaction time metrics table
CREATE TABLE IF NOT EXISTS reaction_metrics (
    game_id INTEGER,
    play_id INTEGER,
    defender_id INTEGER,
    defender_name TEXT,
    baseline_speed REAL,
    reaction_frame INTEGER,
    reaction_time REAL,
    avg_distance_to_receiver REAL,
    PRIMARY KEY (game_id, play_id, defender_id),
    FOREIGN KEY (game_id, play_id) REFERENCES plays(game_id, play_id)
);

-- Flattened view for Power BI dashboard
-- Joins games + plays + separation into one row per play with computed fields
CREATE OR REPLACE VIEW vw_play_analysis AS
SELECT
    g.season,
    g.week,
    g.game_date,
    g.home_team_abbr,
    g.visitor_team_abbr,
    p.game_id,
    p.play_id,
    p.quarter,
    p.game_clock,
    p.down,
    p.yards_to_go,
    p.possession_team,
    p.defensive_team,
    p.offense_formation,
    p.receiver_alignment,
    p.route_of_targeted_receiver,
    p.play_action,
    p.dropback_type,
    p.dropback_distance,
    p.pass_result,
    p.pass_length,
    p.pass_location_type,
    p.defenders_in_the_box,
    p.team_coverage_man_zone,
    p.team_coverage_type,
    p.yards_gained,
    p.expected_points_added,
    p.pre_snap_home_score,
    p.pre_snap_visitor_score,
    p.play_description,
    -- Computed field position
    CASE WHEN p.yardline_side = p.possession_team
         THEN 100 - p.yardline_number
         ELSE p.yardline_number
    END as yards_to_endzone,
    CASE
        WHEN CASE WHEN p.yardline_side = p.possession_team
                  THEN 100 - p.yardline_number
                  ELSE p.yardline_number
             END <= 20 THEN 'Red Zone'
        WHEN CASE WHEN p.yardline_side = p.possession_team
                  THEN 100 - p.yardline_number
                  ELSE p.yardline_number
             END <= 50 THEN 'Midfield'
        ELSE 'Own Territory'
    END as field_zone,
    -- Completion flag for easy aggregation
    CASE WHEN p.pass_result = 'C' THEN 1 ELSE 0 END as is_complete,
    -- Separation metrics
    sm.receiver,
    sm.avg_separation,
    sm.min_separation,
    sm.max_separation,
    sm.avg_2nd_defender,
    -- Nearest defender reaction (1 per play)
    nd.defender_name as nearest_defender,
    nd.reaction_time as nearest_defender_reaction_time,
    nd.baseline_speed as nearest_defender_baseline_speed
FROM plays p
JOIN games g ON p.game_id = g.game_id
LEFT JOIN separation_metrics sm ON p.game_id = sm.game_id AND p.play_id = sm.play_id
LEFT JOIN (
    SELECT DISTINCT ON (game_id, play_id)
        game_id, play_id, defender_name, reaction_time, baseline_speed
    FROM reaction_metrics
    WHERE avg_distance_to_receiver IS NOT NULL
    ORDER BY game_id, play_id, avg_distance_to_receiver ASC
) nd ON p.game_id = nd.game_id AND p.play_id = nd.play_id;

-- Create indexes for better query performance
CREATE INDEX IF NOT EXISTS idx_plays_team ON plays(possession_team);
CREATE INDEX IF NOT EXISTS idx_plays_result ON plays(pass_result);
CREATE INDEX IF NOT EXISTS idx_separation_receiver ON separation_metrics(receiver);
CREATE INDEX IF NOT EXISTS idx_reaction_defender ON reaction_metrics(defender_name);