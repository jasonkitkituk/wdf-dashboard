SELECT 
    COALESCE(SUM(CASE WHEN LOWER(mt.team_color) = 'black' AND LOWER(mt.result) = 'win' THEN 1 ELSE 0 END), 0) AS black_win,
    COALESCE(SUM(CASE WHEN LOWER(mt.team_color) = 'white' AND LOWER(mt.result) = 'win' THEN 1 ELSE 0 END), 0) AS white_win,
    COALESCE(SUM(CASE WHEN LOWER(mt.team_color) = 'blue'  AND LOWER(mt.result) = 'win' THEN 1 ELSE 0 END), 0) AS blue_win,
    COALESCE(SUM(CASE WHEN LOWER(mt.team_color) = 'red'   AND LOWER(mt.result) = 'win' THEN 1 ELSE 0 END), 0) AS red_win,
    COALESCE(SUM(CASE WHEN LOWER(mt.team_color) = 'green' AND LOWER(mt.result) = 'win' THEN 1 ELSE 0 END), 0) AS green_win,

    COALESCE(SUM(CASE WHEN LOWER(mt.team_color) = 'black' AND LOWER(mt.result) = 'draw' THEN 1 ELSE 0 END), 0) AS black_draw,
    COALESCE(SUM(CASE WHEN LOWER(mt.team_color) = 'white' AND LOWER(mt.result) = 'draw' THEN 1 ELSE 0 END), 0) AS white_draw,
    COALESCE(SUM(CASE WHEN LOWER(mt.team_color) = 'blue'  AND LOWER(mt.result) = 'draw' THEN 1 ELSE 0 END), 0) AS blue_draw,
    COALESCE(SUM(CASE WHEN LOWER(mt.team_color) = 'red'   AND LOWER(mt.result) = 'draw' THEN 1 ELSE 0 END), 0) AS red_draw,
    COALESCE(SUM(CASE WHEN LOWER(mt.team_color) = 'green' AND LOWER(mt.result) = 'draw' THEN 1 ELSE 0 END), 0) AS green_draw,

    COALESCE(SUM(CASE WHEN LOWER(mt.team_color) = 'black' AND LOWER(mt.result) = 'lose' THEN 1 ELSE 0 END), 0) AS black_lose,
    COALESCE(SUM(CASE WHEN LOWER(mt.team_color) = 'white' AND LOWER(mt.result) = 'lose' THEN 1 ELSE 0 END), 0) AS white_lose,
    COALESCE(SUM(CASE WHEN LOWER(mt.team_color) = 'blue'  AND LOWER(mt.result) = 'lose' THEN 1 ELSE 0 END), 0) AS blue_lose,
    COALESCE(SUM(CASE WHEN LOWER(mt.team_color) = 'red'   AND LOWER(mt.result) = 'lose' THEN 1 ELSE 0 END), 0) AS red_lose,
    COALESCE(SUM(CASE WHEN LOWER(mt.team_color) = 'green' AND LOWER(mt.result) = 'lose' THEN 1 ELSE 0 END), 0) AS green_lose,

    COALESCE(SUM(CASE WHEN LOWER(mt.team_color) = 'black' THEN 1 ELSE 0 END), 0) AS black_total,
    COALESCE(SUM(CASE WHEN LOWER(mt.team_color) = 'white' THEN 1 ELSE 0 END), 0) AS white_total,
    COALESCE(SUM(CASE WHEN LOWER(mt.team_color) = 'blue'  THEN 1 ELSE 0 END), 0) AS blue_total,
    COALESCE(SUM(CASE WHEN LOWER(mt.team_color) = 'red'   THEN 1 ELSE 0 END), 0) AS red_total,
    COALESCE(SUM(CASE WHEN LOWER(mt.team_color) = 'green' THEN 1 ELSE 0 END), 0) AS green_total
FROM public.match_teams mt
JOIN public.matches m ON mt.match_id = m.id
WHERE (%s = 'all' OR EXTRACT(YEAR FROM m.match_date)::text = %s);