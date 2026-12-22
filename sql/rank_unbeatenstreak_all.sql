WITH match_records AS (
    SELECT DISTINCT
        pms.player_id,
        p.name AS player_name,
        m.pitch_aside,
        m.match_date,
        m.id AS match_id,
        mt.result
    FROM public.player_match_stats pms
    JOIN public.players p ON pms.player_id = p.id
    JOIN public.matches m ON pms.match_id = m.id
    LEFT JOIN public.match_teams mt
        ON pms.match_id = mt.match_id AND pms.team_color = mt.team_color
    WHERE p.is_active = true
      -- {{DATE_FILTER}}
),
expanded AS (
    SELECT player_id, player_name, NULL::int AS pitch_aside, match_date, match_id, result FROM match_records
    UNION ALL
    SELECT player_id, player_name, pitch_aside, match_date, match_id, result FROM match_records WHERE pitch_aside IN (9, 7)
),
streak_groups AS (
    SELECT
        player_id,
        player_name,
        pitch_aside,
        result,
        SUM(CASE WHEN result = 'Lose' THEN 1 ELSE 0 END)
            OVER (PARTITION BY player_id, pitch_aside ORDER BY match_date, match_id) AS loss_grp
    FROM expanded
),
streak_segments AS (
    SELECT
        player_id,
        player_name,
        pitch_aside,
        loss_grp,
        COUNT(*) AS grp_apps,
        COUNT(*) FILTER (WHERE result IN ('Win', 'Draw')) AS streak_len
    FROM streak_groups
    GROUP BY player_id, player_name, pitch_aside, loss_grp
),
player_streaks AS (
    SELECT
        player_id,
        player_name,
        pitch_aside,
        SUM(grp_apps) AS appearances,
        COALESCE(MAX(streak_len), 0) AS unbeaten_streak
    FROM streak_segments
    GROUP BY player_id, player_name, pitch_aside
),
ranked AS (
    SELECT
        player_id,
        player_name,
        pitch_aside,
        appearances,
        unbeaten_streak,
        DENSE_RANK() OVER (
            PARTITION BY pitch_aside
            ORDER BY unbeaten_streak DESC, appearances DESC, player_name ASC
        ) AS rank
    FROM player_streaks
    WHERE (pitch_aside IS NULL AND appearances >= 10)
       OR (pitch_aside = 9 AND appearances >= 10)
       OR (pitch_aside = 7 AND appearances >= 3)
),
top10 AS (
    SELECT *
    FROM ranked
    WHERE rank <= 10
),
bucket_json AS (
    SELECT
        pitch_aside,
        json_agg(
            json_build_object(
                'rank', rank,
                'player_name', player_name,
                'unbeaten_streak', unbeaten_streak,
                'appearances', appearances
            )
            ORDER BY rank ASC, appearances DESC, player_name ASC
        ) AS items
    FROM top10
    GROUP BY pitch_aside
)
SELECT
    COALESCE((SELECT items FROM bucket_json WHERE pitch_aside IS NULL), '[]'::json) AS overall,
    COALESCE((SELECT items FROM bucket_json WHERE pitch_aside = 9), '[]'::json) AS nine_side,
    COALESCE((SELECT items FROM bucket_json WHERE pitch_aside = 7), '[]'::json) AS seven_side;