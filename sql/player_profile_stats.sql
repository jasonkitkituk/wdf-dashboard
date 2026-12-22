-- sql/player_profile_stats.sql
WITH filtered_matches AS (
    SELECT DISTINCT
        p.id AS player_id,
        p.name AS player_name,
        m.id AS match_id,
        m.match_date,
        m.pitch_aside,
        pms.team_color,
        COALESCE(pms.goals, 0) AS goals,
        COALESCE(pms.assists, 0) AS assists,
        COALESCE(pms.own_goals, 0) AS own_goals,
        COALESCE(pms.clean_sheet, false) AS clean_sheet,
        mt.result,
        COALESCE(mt.goals_conceded, 0) AS goals_conceded,
        COALESCE(l.name, 'Unknown') AS location_name
    FROM public.players p
    JOIN public.player_match_stats pms ON p.id = pms.player_id
    JOIN public.matches m ON pms.match_id = m.id
    LEFT JOIN public.match_teams mt
        ON pms.match_id = mt.match_id AND pms.team_color = mt.team_color
    LEFT JOIN public.locations l ON m.location_id = l.id
    WHERE p.is_active = true
      -- {{DATE_FILTER}}
),
player_base AS (
    SELECT
        player_id,
        player_name,
        pitch_aside,
        COUNT(*) AS apps,
        SUM(CASE WHEN result = 'Win' THEN 1 ELSE 0 END) AS wins,
        SUM(CASE WHEN result = 'Draw' THEN 1 ELSE 0 END) AS draws,
        SUM(CASE WHEN result = 'Lose' THEN 1 ELSE 0 END) AS losses,
        SUM(goals) AS goals,
        SUM(assists) AS assists,
        SUM(goals + assists) AS ga,
        SUM(goals_conceded) AS gc,
        SUM(CASE WHEN clean_sheet THEN 1 ELSE 0 END) AS clean_sheets,
        SUM(own_goals) AS own_goals
    FROM filtered_matches
    GROUP BY player_id, player_name, pitch_aside
),
overall_base AS (
    SELECT
        player_id,
        player_name,
        NULL::integer AS pitch_aside,
        SUM(apps) AS apps,
        SUM(wins) AS wins,
        SUM(draws) AS draws,
        SUM(losses) AS losses,
        SUM(goals) AS goals,
        SUM(assists) AS assists,
        SUM(ga) AS ga,
        SUM(gc) AS gc,
        SUM(clean_sheets) AS clean_sheets,
        SUM(own_goals) AS own_goals
    FROM player_base
    GROUP BY player_id, player_name
),
all_buckets AS (
    SELECT * FROM overall_base
    UNION ALL
    SELECT * FROM player_base WHERE pitch_aside IN (9, 7)
),
streak_seq AS (
    SELECT
        player_id,
        pitch_aside,
        result,
        ROW_NUMBER() OVER (PARTITION BY player_id, pitch_aside ORDER BY match_date ASC, match_id ASC)
        - ROW_NUMBER() OVER (PARTITION BY player_id, pitch_aside, result ORDER BY match_date ASC, match_id ASC) AS grp
    FROM filtered_matches
),
streak_overall_seq AS (
    SELECT
        player_id,
        NULL::integer AS pitch_aside,
        result,
        ROW_NUMBER() OVER (PARTITION BY player_id ORDER BY match_date ASC, match_id ASC)
        - ROW_NUMBER() OVER (PARTITION BY player_id, result ORDER BY match_date ASC, match_id ASC) AS grp
    FROM filtered_matches
),
all_streaks AS (
    SELECT player_id, pitch_aside, COUNT(*) AS streak
    FROM streak_seq
    WHERE result = 'Win'
    GROUP BY player_id, pitch_aside, grp
    UNION ALL
    SELECT player_id, pitch_aside, COUNT(*) AS streak
    FROM streak_overall_seq
    WHERE result = 'Win'
    GROUP BY player_id, pitch_aside, grp
),
max_streaks AS (
    SELECT
        player_id,
        pitch_aside,
        COALESCE(MAX(streak), 0) AS max_win_streak
    FROM all_streaks
    GROUP BY player_id, pitch_aside
),
unbeaten_flagged AS (
    SELECT
        player_id,
        pitch_aside,
        match_date,
        match_id,
        CASE WHEN result IN ('Win', 'Draw') THEN 1 ELSE 0 END AS is_unbeaten
    FROM filtered_matches
),
unbeaten_seq AS (
    SELECT
        player_id,
        pitch_aside,
        is_unbeaten,
        ROW_NUMBER() OVER (PARTITION BY player_id, pitch_aside ORDER BY match_date ASC, match_id ASC)
        - ROW_NUMBER() OVER (PARTITION BY player_id, pitch_aside, is_unbeaten ORDER BY match_date ASC, match_id ASC) AS grp
    FROM unbeaten_flagged
),
unbeaten_overall_seq AS (
    SELECT
        player_id,
        NULL::integer AS pitch_aside,
        is_unbeaten,
        ROW_NUMBER() OVER (PARTITION BY player_id ORDER BY match_date ASC, match_id ASC)
        - ROW_NUMBER() OVER (PARTITION BY player_id, is_unbeaten ORDER BY match_date ASC, match_id ASC) AS grp
    FROM unbeaten_flagged
),
all_unbeaten_streaks AS (
    SELECT player_id, pitch_aside, COUNT(*) AS streak
    FROM unbeaten_seq
    WHERE is_unbeaten = 1
    GROUP BY player_id, pitch_aside, grp
    UNION ALL
    SELECT player_id, pitch_aside, COUNT(*) AS streak
    FROM unbeaten_overall_seq
    WHERE is_unbeaten = 1
    GROUP BY player_id, pitch_aside, grp
),
max_unbeaten_streaks AS (
    SELECT
        player_id,
        pitch_aside,
        COALESCE(MAX(streak), 0) AS max_unbeaten_streak
    FROM all_unbeaten_streaks
    GROUP BY player_id, pitch_aside
),
enriched AS (
    SELECT
        b.*,
        COALESCE(ms.max_win_streak, 0) AS win_streak,
        COALESCE(mus.max_unbeaten_streak, 0) AS unbeaten_streak,
        ROUND((b.wins * 3 + b.draws * 1)::NUMERIC / NULLIF(b.apps, 0), 2) AS avg_point,
        ROUND(b.wins::NUMERIC / NULLIF(b.apps, 0), 4) AS win_rate,
        ROUND(b.wins::NUMERIC * 100 / NULLIF(b.apps, 0), 2) AS win_pct,
        ROUND(b.goals::NUMERIC / NULLIF(b.apps, 0), 2) AS goal_rate,
        ROUND(b.assists::NUMERIC / NULLIF(b.apps, 0), 2) AS assist_rate,
        ROUND(b.ga::NUMERIC / NULLIF(b.apps, 0), 2) AS ga_rate,
        ROUND((b.wins + b.draws)::NUMERIC / NULLIF(b.apps, 0), 2) AS unbeaten_rate,
        ROUND((b.wins + b.draws)::NUMERIC * 100 / NULLIF(b.apps, 0), 2) AS unbeaten_pct,
        ROUND(b.gc::NUMERIC / NULLIF(b.apps, 0), 2) AS gc_rate,
        CASE
            WHEN b.pitch_aside = 7 THEN (b.apps >= 3)
            ELSE (b.apps >= 10)
        END AS meets_rate_threshold
    FROM all_buckets b
    LEFT JOIN max_streaks ms
        ON b.player_id = ms.player_id
       AND b.pitch_aside IS NOT DISTINCT FROM ms.pitch_aside
    LEFT JOIN max_unbeaten_streaks mus
        ON b.player_id = mus.player_id
       AND b.pitch_aside IS NOT DISTINCT FROM mus.pitch_aside
),
ranked AS (
    SELECT
        e.*,
        -- 出賽與 W / D / L 排名（全體有出賽者）
        RANK() OVER (PARTITION BY pitch_aside ORDER BY apps DESC, wins DESC, player_name ASC) AS apps_rank,
        COUNT(*) OVER (PARTITION BY pitch_aside) AS apps_total,

        RANK() OVER (PARTITION BY pitch_aside ORDER BY wins DESC, apps ASC, player_name ASC) AS wins_rank,
        COUNT(*) OVER (PARTITION BY pitch_aside) AS wins_total,

        RANK() OVER (PARTITION BY pitch_aside ORDER BY draws DESC, apps ASC, player_name ASC) AS draws_rank,
        COUNT(*) OVER (PARTITION BY pitch_aside) AS draws_total,

        RANK() OVER (PARTITION BY pitch_aside ORDER BY losses ASC, apps DESC, player_name ASC) AS losses_rank,
        COUNT(*) OVER (PARTITION BY pitch_aside) AS losses_total,

        -- 總數排名（全體有出賽者）
        RANK() OVER (PARTITION BY pitch_aside ORDER BY goals DESC, apps ASC, player_name ASC) AS goal_rank,
        COUNT(*) OVER (PARTITION BY pitch_aside) AS goal_total,

        RANK() OVER (PARTITION BY pitch_aside ORDER BY assists DESC, apps ASC, player_name ASC) AS assist_rank,
        COUNT(*) OVER (PARTITION BY pitch_aside) AS assist_total,

        RANK() OVER (PARTITION BY pitch_aside ORDER BY ga DESC, apps ASC, player_name ASC) AS ga_rank,
        COUNT(*) OVER (PARTITION BY pitch_aside) AS ga_total,

        RANK() OVER (PARTITION BY pitch_aside ORDER BY win_streak DESC, apps ASC, player_name ASC) AS ws_rank,
        COUNT(*) OVER (PARTITION BY pitch_aside) AS ws_total,

        RANK() OVER (PARTITION BY pitch_aside ORDER BY unbeaten_streak DESC, apps ASC, player_name ASC) AS ubs_rank,
        COUNT(*) OVER (PARTITION BY pitch_aside) AS ubs_total,

        RANK() OVER (PARTITION BY pitch_aside ORDER BY clean_sheets DESC, apps ASC, player_name ASC) AS cs_rank,
        COUNT(*) OVER (PARTITION BY pitch_aside) AS cs_total,

        RANK() OVER (PARTITION BY pitch_aside ORDER BY own_goals DESC, apps ASC, player_name ASC) AS og_rank,
        COUNT(*) OVER (PARTITION BY pitch_aside) AS og_total,

        -- 率值排名（僅計達門檻者：Overall/9-a-side >= 10, 7-a-side >= 3）
        CASE WHEN meets_rate_threshold THEN
            RANK() OVER (PARTITION BY pitch_aside, meets_rate_threshold ORDER BY avg_point DESC, wins DESC, player_name ASC)
        END AS avg_point_rank,
        CASE WHEN meets_rate_threshold THEN
            COUNT(*) OVER (PARTITION BY pitch_aside, meets_rate_threshold)
        END AS avg_point_total,

        CASE WHEN meets_rate_threshold THEN
            RANK() OVER (PARTITION BY pitch_aside, meets_rate_threshold ORDER BY win_pct DESC, wins DESC, player_name ASC)
        END AS win_pct_rank,
        CASE WHEN meets_rate_threshold THEN
            COUNT(*) OVER (PARTITION BY pitch_aside, meets_rate_threshold)
        END AS win_pct_total,

        CASE WHEN meets_rate_threshold THEN
            RANK() OVER (PARTITION BY pitch_aside, meets_rate_threshold ORDER BY goal_rate DESC, goals DESC, player_name ASC)
        END AS goal_rate_rank,
        CASE WHEN meets_rate_threshold THEN
            COUNT(*) OVER (PARTITION BY pitch_aside, meets_rate_threshold)
        END AS goal_rate_total,

        CASE WHEN meets_rate_threshold THEN
            RANK() OVER (PARTITION BY pitch_aside, meets_rate_threshold ORDER BY assist_rate DESC, assists DESC, player_name ASC)
        END AS assist_rate_rank,
        CASE WHEN meets_rate_threshold THEN
            COUNT(*) OVER (PARTITION BY pitch_aside, meets_rate_threshold)
        END AS assist_rate_total,

        CASE WHEN meets_rate_threshold THEN
            RANK() OVER (PARTITION BY pitch_aside, meets_rate_threshold ORDER BY ga_rate DESC, ga DESC, player_name ASC)
        END AS ga_rate_rank,
        CASE WHEN meets_rate_threshold THEN
            COUNT(*) OVER (PARTITION BY pitch_aside, meets_rate_threshold)
        END AS ga_rate_total,

        CASE WHEN meets_rate_threshold THEN
            RANK() OVER (PARTITION BY pitch_aside, meets_rate_threshold ORDER BY unbeaten_rate DESC, wins DESC, player_name ASC)
        END AS unbeaten_rate_rank,
        CASE WHEN meets_rate_threshold THEN
            COUNT(*) OVER (PARTITION BY pitch_aside, meets_rate_threshold)
        END AS unbeaten_rate_total,

        CASE WHEN meets_rate_threshold THEN
            RANK() OVER (PARTITION BY pitch_aside, meets_rate_threshold ORDER BY gc_rate ASC, gc ASC, player_name ASC)
        END AS gc_rate_rank,
        CASE WHEN meets_rate_threshold THEN
            COUNT(*) OVER (PARTITION BY pitch_aside, meets_rate_threshold)
        END AS gc_rate_total
    FROM enriched e
)
SELECT *
FROM ranked
WHERE player_id = %s;