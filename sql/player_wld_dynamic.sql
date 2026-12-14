SELECT 
    pl.id AS player_id,
    pl.name AS player_name,
    SUM(CASE WHEN mt.result = 'Win' THEN 1 ELSE 0 END) AS win,
    SUM(CASE WHEN mt.result = 'Draw' THEN 1 ELSE 0 END) AS draw,
    SUM(CASE WHEN mt.result = 'Lose' THEN 1 ELSE 0 END) AS lose,
    COUNT(pms.match_id) AS total,
    SUM(CASE WHEN mt.result IN ('Win', 'Draw') THEN 1 ELSE 0 END) AS unbeaten,
    SUM(CASE 
        WHEN mt.result = 'Win' THEN 3 
        WHEN mt.result = 'Draw' THEN 1 
        ELSE 0 
    END) AS point,
    
    CASE WHEN COUNT(pms.match_id) >= 6 THEN ROUND(SUM(CASE WHEN mt.result = 'Win' THEN 3 WHEN mt.result = 'Draw' THEN 1 ELSE 0 END)::NUMERIC / NULLIF(COUNT(pms.match_id), 0), 2) ELSE NULL END AS avg_point,
    CASE WHEN COUNT(pms.match_id) >= 6 THEN ROUND((SUM(CASE WHEN mt.result = 'Win' THEN 1 ELSE 0 END)::NUMERIC / NULLIF(COUNT(pms.match_id), 0)) * 100, 2) ELSE NULL END AS win_pct,
    CASE WHEN COUNT(pms.match_id) >= 6 THEN ROUND((SUM(CASE WHEN mt.result = 'Draw' THEN 1 ELSE 0 END)::NUMERIC / NULLIF(COUNT(pms.match_id), 0)) * 100, 2) ELSE NULL END AS draw_pct,
    CASE WHEN COUNT(pms.match_id) >= 6 THEN ROUND((SUM(CASE WHEN mt.result = 'Lose' THEN 1 ELSE 0 END)::NUMERIC / NULLIF(COUNT(pms.match_id), 0)) * 100, 2) ELSE NULL END AS lose_pct,
    CASE WHEN COUNT(pms.match_id) >= 6 THEN ROUND((SUM(CASE WHEN mt.result IN ('Win', 'Draw') THEN 1 ELSE 0 END)::NUMERIC / NULLIF(COUNT(pms.match_id), 0)) * 100, 2) ELSE NULL END AS unbeaten_pct

FROM 
    player_match_stats pms
JOIN 
    players pl ON pms.player_id = pl.id
JOIN 
    match_teams mt ON pms.match_id = mt.match_id AND pms.team_color = mt.team_color
JOIN 
    matches m ON pms.match_id = m.id
WHERE 
    pl.is_active = true
    AND (:aside = 'all' OR m.pitch_aside = :aside::integer)
    AND (
        :days = 'all'
        OR (
            :days = '2026'
            AND EXTRACT(YEAR FROM m.match_date)::integer <= 2026
        )
        OR (
            :days != '2026'
            AND :days ~ '^\d{4}$'
            AND EXTRACT(YEAR FROM m.match_date)::integer = :days::integer
        )
        OR (
            :days ~ '^\d+$'
            AND :days !~ '^\d{4}$'
            AND m.match_date >= (CURRENT_DATE - (:days::integer * INTERVAL '1 day'))::date
        )
    )
GROUP BY 
    pl.id, pl.name
HAVING 
    COUNT(pms.match_id) > 0
ORDER BY 
    {sort_col_1} {sort_dir_1},
    {sort_col_2} {sort_dir_2},
    {sort_col_3} {sort_dir_3};