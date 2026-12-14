-- sql/rank_goal_pct.sql
WITH player_goal_stats AS (
    SELECT 
        pl.id AS player_id,
        pl.name AS player_name,
        SUM(COALESCE(pms.goals, 0)) AS goal,
        COUNT(pms.match_id) AS appearances
    FROM player_match_stats pms
    JOIN players pl ON pms.player_id = pl.id
    JOIN matches m ON pms.match_id = m.id
    WHERE pl.is_active = true
      AND (%s::integer IS NULL OR m.pitch_aside = %s::integer)
      -- {{DATE_FILTER}}
    GROUP BY pl.id, pl.name
    HAVING COUNT(pms.match_id) >= %s
)
SELECT 
    ROW_NUMBER() OVER (
        ORDER BY (p.goal::NUMERIC / NULLIF(p.appearances, 0)) DESC, 
                 p.goal DESC, 
                 p.player_name ASC
    ) AS rank,
    p.player_name,
    p.goal,
    p.appearances,
    ROUND((p.goal::NUMERIC / NULLIF(p.appearances, 0)) * 100, 2) AS goal_pct
FROM player_goal_stats p
ORDER BY goal_pct DESC, p.goal DESC, p.player_name ASC
LIMIT 10;