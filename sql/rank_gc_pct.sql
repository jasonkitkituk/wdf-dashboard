-- sql/rank_gc_pct.sql
WITH player_gc_stats AS (
    SELECT 
        pl.id AS player_id,
        pl.name AS player_name,
        COALESCE(SUM(mt.goals_conceded), 0)::bigint AS gc,
        COUNT(pms.match_id)::bigint AS appearances
    FROM player_match_stats pms
    JOIN players pl ON pms.player_id = pl.id
    JOIN matches m ON pms.match_id = m.id
    JOIN match_teams mt ON pms.match_id = mt.match_id AND pms.team_color = mt.team_color
    WHERE pl.is_active = true
      AND (%s::integer IS NULL OR m.pitch_aside = %s::integer)
      -- {{DATE_FILTER}}
    GROUP BY pl.id, pl.name
    HAVING COUNT(pms.match_id) >= %s
),
ranked AS (
    SELECT 
        ROW_NUMBER() OVER (
            ORDER BY (p.gc::NUMERIC / NULLIF(p.appearances, 0)) ASC,
                     p.gc ASC,
                     p.appearances DESC,
                     p.player_name ASC
        ) AS rank,
        p.player_id,
        p.player_name,
        p.gc,
        p.appearances,
        ROUND(p.gc::NUMERIC / NULLIF(p.appearances, 0), 2) AS gc_pct
    FROM player_gc_stats p
)
SELECT
    rank,
    player_id,
    player_name,
    gc,
    appearances,
    gc_pct
FROM ranked
ORDER BY rank ASC
LIMIT 10;