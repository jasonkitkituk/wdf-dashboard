-- sql/rank_ga_pct.sql
WITH player_ga_stats AS (
    SELECT 
        pl.id AS player_id,
        pl.name AS player_name,
        SUM(COALESCE(pms.goals, 0) + COALESCE(pms.assists, 0)) AS ga,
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
        ORDER BY (p.ga::NUMERIC / NULLIF(p.appearances, 0)) DESC, 
                 p.ga DESC, 
                 p.player_name ASC
    ) AS rank,
    p.player_name,
    p.ga,
    p.appearances,
    ROUND((p.ga::NUMERIC / NULLIF(p.appearances, 0)) * 100, 2) AS ga_pct
FROM player_ga_stats p
ORDER BY ga_pct DESC, p.ga DESC, p.player_name ASC
LIMIT 10;