-- sql/player_profile_combos.sql
WITH match_players AS (
    SELECT DISTINCT
        pms.match_id,
        m.match_date,
        pms.player_id,
        pms.team_color,
        mt.result
    FROM public.player_match_stats pms
    JOIN public.matches m ON pms.match_id = m.id
    LEFT JOIN public.match_teams mt
        ON pms.match_id = mt.match_id AND pms.team_color = mt.team_color
    WHERE 1=1
      -- {{DATE_FILTER}}
),
pair_stats AS (
    SELECT
        a.player_id,
        b.player_id AS partner_id,
        pl.name AS partner_name,
        COUNT(*) AS apps,
        SUM(CASE WHEN a.result = 'Win' THEN 1 ELSE 0 END) AS wins,
        SUM(CASE WHEN a.result = 'Draw' THEN 1 ELSE 0 END) AS draws,
        SUM(CASE WHEN a.result = 'Lose' THEN 1 ELSE 0 END) AS losses,
        ROUND(SUM(CASE WHEN a.result = 'Win' THEN 1 ELSE 0 END)::NUMERIC * 100 / NULLIF(COUNT(*), 0), 2) AS win_pct,
        ROUND(SUM(CASE WHEN a.result IN ('Win', 'Draw') THEN 1 ELSE 0 END)::NUMERIC * 100 / NULLIF(COUNT(*), 0), 2) AS unbeaten_pct
    FROM match_players a
    JOIN match_players b
        ON a.match_id = b.match_id
       AND a.team_color = b.team_color
       AND a.player_id <> b.player_id
    JOIN public.players pl ON b.player_id = pl.id
    WHERE a.player_id = %s
      AND pl.is_active = true
    GROUP BY a.player_id, b.player_id, pl.name
    HAVING COUNT(*) >= 6
)
SELECT
    (SELECT json_agg(t) FROM (
        SELECT * FROM pair_stats
        ORDER BY win_pct DESC, apps ASC, wins DESC, partner_name ASC
        LIMIT 3
    ) t) AS best_win,
    (SELECT json_agg(t) FROM (
        SELECT * FROM pair_stats
        ORDER BY unbeaten_pct DESC, apps ASC, wins DESC, partner_name ASC
        LIMIT 3
    ) t) AS best_unbeaten,
    (SELECT json_agg(t) FROM (
        SELECT * FROM pair_stats
        ORDER BY win_pct ASC, apps DESC, wins ASC, partner_name ASC
        LIMIT 3
    ) t) AS worst_win,
    (SELECT json_agg(t) FROM (
        SELECT * FROM pair_stats
        ORDER BY unbeaten_pct ASC, apps DESC, wins ASC, partner_name ASC
        LIMIT 3
    ) t) AS worst_unbeaten;