-- Sample Analytical Queries for NFL Pass Analytics

-- Query 1: Top 10 receivers by average separation
SELECT 
    receiver,
    COUNT(*) as plays,
    ROUND(AVG(avg_separation), 2) as avg_sep,
    ROUND(AVG(min_separation), 2) as avg_tightest_coverage
FROM separation_metrics
GROUP BY receiver
HAVING COUNT(*) >= 20
ORDER BY avg_sep DESC
LIMIT 10;

-- Query 2: Completion rate by separation level
SELECT 
    CASE 
        WHEN sm.min_separation < 2 THEN 'Tight (<2 yds)'
        WHEN sm.min_separation < 4 THEN 'Moderate (2-4 yds)'
        ELSE 'Open (4+ yds)'
    END as coverage_level,
    COUNT(*) as plays,
    ROUND(AVG(CASE WHEN p.pass_result = 'C' THEN 1.0 ELSE 0.0 END) * 100, 1) as completion_pct,
    ROUND(AVG(p.yards_gained), 1) as avg_yards
FROM separation_metrics sm
JOIN plays p ON sm.game_id = p.game_id AND sm.play_id = p.play_id
GROUP BY coverage_level
ORDER BY MIN(sm.min_separation);

-- Query 3: Top 10 fastest reacting defenders
SELECT 
    defender_name,
    COUNT(*) as plays_analyzed,
    ROUND(AVG(reaction_time), 2) as avg_reaction_sec,
    ROUND(MIN(reaction_time), 2) as fastest_reaction
FROM reaction_metrics
GROUP BY defender_name
HAVING COUNT(*) >= 20
ORDER BY avg_reaction_sec ASC
LIMIT 10;

-- Query 4: Formation effectiveness analysis
SELECT 
    p.offense_formation,
    COUNT(*) as plays,
    ROUND(AVG(CASE WHEN p.pass_result = 'C' THEN 1.0 ELSE 0.0 END) * 100, 1) as completion_pct,
    ROUND(AVG(p.yards_gained), 1) as avg_yards,
    ROUND(AVG(sm.avg_separation), 2) as avg_separation
FROM plays p
JOIN separation_metrics sm ON p.game_id = sm.game_id AND p.play_id = sm.play_id
GROUP BY p.offense_formation
HAVING COUNT(*) >= 50
ORDER BY completion_pct DESC;

-- Query 5: Coverage type vs defender reaction time
SELECT 
    p.team_coverage_type,
    COUNT(DISTINCT rm.defender_id) as defenders,
    COUNT(*) as reactions,
    ROUND(AVG(rm.reaction_time), 3) as avg_reaction_time,
    ROUND(AVG(CASE WHEN p.pass_result = 'C' THEN 1.0 ELSE 0.0 END) * 100, 1) as completion_pct
FROM reaction_metrics rm
JOIN plays p ON rm.game_id = p.game_id AND rm.play_id = p.play_id
WHERE p.team_coverage_type IS NOT NULL
GROUP BY p.team_coverage_type
ORDER BY avg_reaction_time ASC;