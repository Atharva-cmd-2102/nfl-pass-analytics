-- Advanced Analytical Queries - PostgreSQL Compatible

-- Query 1: Do fast-reacting defenders actually succeed more?
-- Uses nearest defender per play (by avg_distance_to_receiver) so each play
-- counts once, then NTILE bucketing for balanced groups
WITH nearest_defender AS (
    SELECT DISTINCT ON (rm.game_id, rm.play_id)
        rm.game_id, rm.play_id, rm.defender_name,
        rm.reaction_time, rm.avg_distance_to_receiver
    FROM reaction_metrics rm
    WHERE rm.avg_distance_to_receiver IS NOT NULL
    ORDER BY rm.game_id, rm.play_id, rm.avg_distance_to_receiver ASC
),
bucketed AS (
    SELECT
        nd.defender_name,
        nd.reaction_time,
        p.pass_result,
        p.yards_gained,
        NTILE(3) OVER (ORDER BY nd.reaction_time) as speed_tercile
    FROM nearest_defender nd
    JOIN plays p ON nd.game_id = p.game_id AND nd.play_id = p.play_id
)
SELECT
    CASE speed_tercile
        WHEN 1 THEN 'Fast (bottom tercile)'
        WHEN 2 THEN 'Average (middle tercile)'
        WHEN 3 THEN 'Slow (top tercile)'
    END as reaction_speed,
    COUNT(DISTINCT defender_name) as num_defenders,
    COUNT(*) as plays,
    ROUND(CAST(MIN(reaction_time) AS numeric), 3) as min_reaction_time,
    ROUND(CAST(MAX(reaction_time) AS numeric), 3) as max_reaction_time,
    ROUND(CAST(AVG(CASE WHEN pass_result = 'C' THEN 1.0 ELSE 0.0 END) * 100 AS numeric), 1) as completion_pct_allowed,
    ROUND(CAST(AVG(yards_gained) AS numeric), 1) as avg_yards_allowed
FROM bucketed
GROUP BY speed_tercile
ORDER BY speed_tercile;

-- Query 2: Separation vs Target Rate
-- (Do QBs throw to receivers with LESS separation because they're better?)
SELECT 
    sm.receiver,
    COUNT(*) as targets,
    ROUND(CAST(AVG(sm.avg_separation) AS numeric), 2) as avg_separation,
    ROUND(CAST(AVG(CASE WHEN p.pass_result = 'C' THEN 1.0 ELSE 0.0 END) * 100 AS numeric), 1) as catch_rate,
    ROUND(CAST(AVG(p.yards_gained) AS numeric), 1) as yards_per_target
FROM separation_metrics sm
JOIN plays p ON sm.game_id = p.game_id AND sm.play_id = p.play_id
GROUP BY sm.receiver
HAVING COUNT(*) >= 30
ORDER BY targets DESC
LIMIT 15;

-- Query 3: Down & Distance Impact on Separation
-- (Does defense play tighter on obvious passing downs?)
SELECT 
    CASE 
        WHEN p.down = 1 THEN '1st Down'
        WHEN p.down = 2 AND p.yards_to_go >= 7 THEN '2nd & Long'
        WHEN p.down = 2 THEN '2nd & Short'
        WHEN p.down = 3 AND p.yards_to_go >= 7 THEN '3rd & Long'
        WHEN p.down = 3 THEN '3rd & Short'
        ELSE '4th Down'
    END as situation,
    COUNT(*) as plays,
    ROUND(CAST(AVG(sm.avg_separation) AS numeric), 2) as avg_separation,
    ROUND(CAST(AVG(sm.min_separation) AS numeric), 2) as avg_tightest_coverage,
    ROUND(CAST(AVG(CASE WHEN p.pass_result = 'C' THEN 1.0 ELSE 0.0 END) * 100 AS numeric), 1) as completion_pct
FROM plays p
JOIN separation_metrics sm ON p.game_id = sm.game_id AND p.play_id = sm.play_id
WHERE p.down IS NOT NULL
GROUP BY situation
ORDER BY 
    CASE 
        WHEN CASE 
            WHEN p.down = 1 THEN '1st Down'
            WHEN p.down = 2 AND p.yards_to_go >= 7 THEN '2nd & Long'
            WHEN p.down = 2 THEN '2nd & Short'
            WHEN p.down = 3 AND p.yards_to_go >= 7 THEN '3rd & Long'
            WHEN p.down = 3 THEN '3rd & Short'
            ELSE '4th Down'
        END = '1st Down' THEN 1
        WHEN CASE 
            WHEN p.down = 1 THEN '1st Down'
            WHEN p.down = 2 AND p.yards_to_go >= 7 THEN '2nd & Long'
            WHEN p.down = 2 THEN '2nd & Short'
            WHEN p.down = 3 AND p.yards_to_go >= 7 THEN '3rd & Long'
            WHEN p.down = 3 THEN '3rd & Short'
            ELSE '4th Down'
        END = '2nd & Short' THEN 2
        WHEN CASE 
            WHEN p.down = 1 THEN '1st Down'
            WHEN p.down = 2 AND p.yards_to_go >= 7 THEN '2nd & Long'
            WHEN p.down = 2 THEN '2nd & Short'
            WHEN p.down = 3 AND p.yards_to_go >= 7 THEN '3rd & Long'
            WHEN p.down = 3 THEN '3rd & Short'
            ELSE '4th Down'
        END = '2nd & Long' THEN 3
        WHEN CASE 
            WHEN p.down = 1 THEN '1st Down'
            WHEN p.down = 2 AND p.yards_to_go >= 7 THEN '2nd & Long'
            WHEN p.down = 2 THEN '2nd & Short'
            WHEN p.down = 3 AND p.yards_to_go >= 7 THEN '3rd & Long'
            WHEN p.down = 3 THEN '3rd & Short'
            ELSE '4th Down'
        END = '3rd & Short' THEN 4
        WHEN CASE 
            WHEN p.down = 1 THEN '1st Down'
            WHEN p.down = 2 AND p.yards_to_go >= 7 THEN '2nd & Long'
            WHEN p.down = 2 THEN '2nd & Short'
            WHEN p.down = 3 AND p.yards_to_go >= 7 THEN '3rd & Long'
            WHEN p.down = 3 THEN '3rd & Short'
            ELSE '4th Down'
        END = '3rd & Long' THEN 5
        ELSE 6
    END;

-- Query 4: Best Separation Creators vs Tough Coverage
-- (Who creates space even when defenders are close at snap?)
WITH play_separation AS (
    SELECT 
        sm.receiver,
        sm.game_id,
        sm.play_id,
        sm.min_separation as tightest_moment,
        sm.max_separation as most_open,
        (sm.max_separation - sm.min_separation) as separation_gained,
        p.pass_result
    FROM separation_metrics sm
    JOIN plays p ON sm.game_id = p.game_id AND sm.play_id = p.play_id
    WHERE sm.min_separation < 3.0  -- Started with tight coverage
)
SELECT 
    receiver,
    COUNT(*) as plays_in_tight_coverage,
    ROUND(CAST(AVG(separation_gained) AS numeric), 2) as avg_separation_created,
    ROUND(CAST(MAX(separation_gained) AS numeric), 2) as max_separation_created,
    ROUND(CAST(AVG(CASE WHEN pass_result = 'C' THEN 1.0 ELSE 0.0 END) * 100 AS numeric), 1) as catch_rate
FROM play_separation
GROUP BY receiver
HAVING COUNT(*) >= 50
ORDER BY avg_separation_created DESC
LIMIT 15;

-- Query 5: Red Zone vs Midfield - Does space matter more?
-- Uses actual field position (yardline_side + yardline_number) to compute
-- yards from opponent's end zone, not yards_to_go (which is distance to first down)
SELECT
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
    COUNT(*) as plays,
    ROUND(CAST(AVG(sm.avg_separation) AS numeric), 2) as avg_separation,
    ROUND(CAST(AVG(CASE WHEN p.pass_result = 'C' THEN 1.0 ELSE 0.0 END) * 100 AS numeric), 1) as completion_pct,
    ROUND(CAST(AVG(CASE WHEN p.pass_result = 'C' THEN p.yards_gained ELSE 0 END) AS numeric), 1) as avg_yards_on_completion
FROM plays p
JOIN separation_metrics sm ON p.game_id = sm.game_id AND p.play_id = sm.play_id
WHERE p.yardline_side IS NOT NULL AND p.yardline_number IS NOT NULL
GROUP BY field_zone;

-- Query 6: Does baseline defender speed predict reaction time?
-- (Are faster players faster to react?)
-- Uses nearest defender per play so each play counts once
WITH nearest_defender AS (
    SELECT DISTINCT ON (rm.game_id, rm.play_id)
        rm.game_id, rm.play_id,
        rm.baseline_speed, rm.reaction_time
    FROM reaction_metrics rm
    WHERE rm.avg_distance_to_receiver IS NOT NULL
    ORDER BY rm.game_id, rm.play_id, rm.avg_distance_to_receiver ASC
)
SELECT
    CASE
        WHEN nd.baseline_speed < 1.5 THEN 'Slow (<1.5 yds/s)'
        WHEN nd.baseline_speed < 2.5 THEN 'Medium (1.5-2.5 yds/s)'
        ELSE 'Fast (>2.5 yds/s)'
    END as pre_snap_speed,
    COUNT(*) as plays,
    ROUND(CAST(AVG(nd.reaction_time) AS numeric), 3) as avg_reaction_time,
    ROUND(CAST(MIN(nd.reaction_time) AS numeric), 3) as fastest_reaction,
    ROUND(CAST(AVG(CASE WHEN p.pass_result = 'C' THEN 1.0 ELSE 0.0 END) * 100 AS numeric), 1) as completion_pct_allowed
FROM nearest_defender nd
JOIN plays p ON nd.game_id = p.game_id AND nd.play_id = p.play_id
GROUP BY pre_snap_speed
ORDER BY MIN(nd.baseline_speed);



