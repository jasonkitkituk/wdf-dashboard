-- sql/rank_winstreak_all.sql
WITH base_matches AS (
    SELECT DISTINCT
        p.id AS player_id,
        p.name AS player_name,
        m.id AS match_id,
        m.match_date,
        m.pitch_aside,
        mt.result
    FROM public.players p
    JOIN public.player_match_stats pms ON p.id = pms.player_id
    JOIN public.match_teams mt ON pms.match_id = mt.match_id AND pms.team_color = mt.team_color
    JOIN public.matches m ON pms.match_id = m.id
    WHERE p.is_active = true
      -- {{DATE_FILTER}}
),
-- 1. Overall 連勝計算
overall_seq AS (
    SELECT 
        player_id,
        player_name,
        result,
        ROW_NUMBER() OVER (PARTITION BY player_id ORDER BY match_date ASC, match_id ASC)
        - ROW_NUMBER() OVER (PARTITION BY player_id, result ORDER BY match_date ASC, match_id ASC) AS grp
    FROM base_matches
),
overall_streaks AS (
    SELECT 
        player_id,
        player_name,
        COUNT(*) AS streak
    FROM overall_seq
    WHERE result = 'Win'
    GROUP BY player_id, player_name, grp
),
overall_apps AS (
    SELECT 
        player_id,
        COUNT(DISTINCT match_id) AS appearances
    FROM base_matches
    GROUP BY player_id
),
overall_agg AS (
    SELECT 
        a.player_id,
        b.player_name,
        COALESCE(MAX(s.streak), 0) AS win_streak,
        a.appearances
    FROM overall_apps a
    JOIN (SELECT DISTINCT player_id, player_name FROM base_matches) b ON a.player_id = b.player_id
    LEFT JOIN overall_streaks s ON a.player_id = s.player_id
    GROUP BY a.player_id, b.player_name, a.appearances
),
-- 2. 9-a-side 連勝計算
nine_base AS (
    SELECT * FROM base_matches WHERE pitch_aside = 9
),
nine_seq AS (
    SELECT 
        player_id,
        player_name,
        result,
        ROW_NUMBER() OVER (PARTITION BY player_id ORDER BY match_date ASC, match_id ASC)
        - ROW_NUMBER() OVER (PARTITION BY player_id, result ORDER BY match_date ASC, match_id ASC) AS grp
    FROM nine_base
),
nine_streaks AS (
    SELECT 
        player_id,
        player_name,
        COUNT(*) AS streak
    FROM nine_seq
    WHERE result = 'Win'
    GROUP BY player_id, player_name, grp
),
nine_apps AS (
    SELECT 
        player_id,
        COUNT(DISTINCT match_id) AS appearances
    FROM nine_base
    GROUP BY player_id
),
nine_agg AS (
    SELECT 
        a.player_id,
        b.player_name,
        COALESCE(MAX(s.streak), 0) AS win_streak,
        a.appearances
    FROM nine_apps a
    JOIN (SELECT DISTINCT player_id, player_name FROM nine_base) b ON a.player_id = b.player_id
    LEFT JOIN nine_streaks s ON a.player_id = s.player_id
    GROUP BY a.player_id, b.player_name, a.appearances
),
-- 3. 7-a-side 連勝計算
seven_base AS (
    SELECT * FROM base_matches WHERE pitch_aside = 7
),
seven_seq AS (
    SELECT 
        player_id,
        player_name,
        result,
        ROW_NUMBER() OVER (PARTITION BY player_id ORDER BY match_date ASC, match_id ASC)
        - ROW_NUMBER() OVER (PARTITION BY player_id, result ORDER BY match_date ASC, match_id ASC) AS grp
    FROM seven_base
),
seven_streaks AS (
    SELECT 
        player_id,
        player_name,
        COUNT(*) AS streak
    FROM seven_seq
    WHERE result = 'Win'
    GROUP BY player_id, player_name, grp
),
seven_apps AS (
    SELECT 
        player_id,
        COUNT(DISTINCT match_id) AS appearances
    FROM seven_base
    GROUP BY player_id
),
seven_agg AS (
    SELECT 
        a.player_id,
        b.player_name,
        COALESCE(MAX(s.streak), 0) AS win_streak,
        a.appearances
    FROM seven_apps a
    JOIN (SELECT DISTINCT player_id, player_name FROM seven_base) b ON a.player_id = b.player_id
    LEFT JOIN seven_streaks s ON a.player_id = s.player_id
    GROUP BY a.player_id, b.player_name, a.appearances
),
rank_overall AS (
    SELECT 
        ROW_NUMBER() OVER (ORDER BY win_streak DESC, appearances ASC, player_name ASC) AS rank,
        player_name,
        win_streak,
        appearances
    FROM overall_agg
    WHERE win_streak > 0
    ORDER BY win_streak DESC, appearances ASC, player_name ASC
    LIMIT 10
),
rank_9side AS (
    SELECT 
        ROW_NUMBER() OVER (ORDER BY win_streak DESC, appearances ASC, player_name ASC) AS rank,
        player_name,
        win_streak,
        appearances
    FROM nine_agg
    WHERE win_streak > 0
    ORDER BY win_streak DESC, appearances ASC, player_name ASC
    LIMIT 10
),
rank_7side AS (
    SELECT 
        ROW_NUMBER() OVER (ORDER BY win_streak DESC, appearances ASC, player_name ASC) AS rank,
        player_name,
        win_streak,
        appearances
    FROM seven_agg
    WHERE win_streak > 0
    ORDER BY win_streak DESC, appearances ASC, player_name ASC
    LIMIT 10
)
SELECT 
    (SELECT json_agg(r) FROM rank_overall r) AS overall,
    (SELECT json_agg(r) FROM rank_9side r) AS nine_side,
    (SELECT json_agg(r) FROM rank_7side r) AS seven_side;