-- sql/rank_avg_point.sql
WITH player_avgpoint_stats AS (
    SELECT 
        pl.id AS player_id,
        pl.name AS player_name,
        SUM(CASE 
            WHEN mt.result = 'Win' THEN 3 
            WHEN mt.result = 'Draw' THEN 1 
            ELSE 0 
        END) AS total_points,
        COUNT(pms.match_id) AS appearances
    FROM player_match_stats pms
    JOIN players pl ON pms.player_id = pl.id
    JOIN matches m ON pms.match_id = m.id
    JOIN match_teams mt ON pms.match_id = mt.match_id AND pms.team_color = mt.team_color
    WHERE pl.is_active = true
      AND (%s::integer IS NULL OR m.pitch_aside = %s::integer)
      -- {{DATE_FILTER}}
    GROUP BY pl.id, pl.name
    HAVING COUNT(pms.match_id) >= %s
)
SELECT 
    ROW_NUMBER() OVER (
        ORDER BY (p.total_points::NUMERIC / NULLIF(p.appearances, 0)) DESC, 
                 p.total_points DESC, 
                 p.player_name ASC
    ) AS rank,
    p.player_name,
    ROUND(p.total_points::NUMERIC / NULLIF(p.appearances, 0), 2) AS avg_point,
    p.appearances
FROM player_avgpoint_stats p
ORDER BY avg_point DESC, p.total_points DESC, p.player_name ASC
LIMIT 10;