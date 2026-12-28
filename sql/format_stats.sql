WITH filtered_matches AS (
    SELECT id, pitch_aside, match_date
    FROM public.matches
    WHERE (%s = 'all' OR EXTRACT(YEAR FROM match_date)::text = %s)
),
match_counts AS (
    SELECT 
        COUNT(CASE WHEN pitch_aside = 9 THEN 1 END) AS games_9,
        COUNT(CASE WHEN pitch_aside = 7 THEN 1 END) AS games_7,
        COUNT(*) AS games_overall
    FROM filtered_matches
),
stat_sums AS (
    SELECT 
        COALESCE(SUM(CASE WHEN m.pitch_aside = 9 THEN pms.goals ELSE 0 END), 0) AS goals_9,
        COALESCE(SUM(CASE WHEN m.pitch_aside = 7 THEN pms.goals ELSE 0 END), 0) AS goals_7,
        COALESCE(SUM(pms.goals), 0) AS goals_overall,
        
        COALESCE(SUM(CASE WHEN m.pitch_aside = 9 THEN pms.assists ELSE 0 END), 0) AS assists_9,
        COALESCE(SUM(CASE WHEN m.pitch_aside = 7 THEN pms.assists ELSE 0 END), 0) AS assists_7,
        COALESCE(SUM(pms.assists), 0) AS assists_overall,
        
        COALESCE(SUM(CASE WHEN m.pitch_aside = 9 THEN pms.own_goals ELSE 0 END), 0) AS og_9,
        COALESCE(SUM(CASE WHEN m.pitch_aside = 7 THEN pms.own_goals ELSE 0 END), 0) AS og_7,
        COALESCE(SUM(pms.own_goals), 0) AS og_overall
    FROM public.player_match_stats pms
    JOIN filtered_matches m ON pms.match_id = m.id
),
clean_sheet_sums AS (
    SELECT 
        COALESCE(SUM(CASE WHEN m.pitch_aside = 9 AND mt.goals_conceded = 0 THEN 1 ELSE 0 END), 0) AS cs_9,
        COALESCE(SUM(CASE WHEN m.pitch_aside = 7 AND mt.goals_conceded = 0 THEN 1 ELSE 0 END), 0) AS cs_7,
        COALESCE(SUM(CASE WHEN mt.goals_conceded = 0 THEN 1 ELSE 0 END), 0) AS cs_overall
    FROM public.match_teams mt
    JOIN filtered_matches m ON mt.match_id = m.id
)
SELECT * FROM match_counts, stat_sums, clean_sheet_sums;