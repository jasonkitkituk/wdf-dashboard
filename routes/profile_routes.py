# routes/profile_routes.py
import os
from flask import Blueprint, jsonify, request
from routes.db import get_db_connection

profile_bp = Blueprint('profile_bp', __name__)


def load_sql_query(filename):
    path = os.path.join('sql', filename)
    with open(path, 'r', encoding='utf-8') as f:
        return f.read()


def build_year_filter(year_param):
    """
    - '2026': 合併包含 2025 年及更早賽事（<= 2026）
    - 其他 4 位數年份（如 '2027', '2028'）: 精準篩選該年份
    - 'all': 不限制年份
    """
    if year_param == '2026':
        return "AND EXTRACT(YEAR FROM m.match_date)::int <= 2026"
    if year_param and year_param.isdigit() and len(year_param) == 4:
        return f"AND EXTRACT(YEAR FROM m.match_date)::int = {int(year_param)}"
    return ""


def apply_year_filter(sql_query, year_param):
    cond = build_year_filter(year_param)
    if "-- {{DATE_FILTER}}" in sql_query:
        return sql_query.replace("-- {{DATE_FILTER}}", cond)
    return sql_query


def compute_benchmarks(all_rows):
    """依賽制（overall / nine_side / seven_side）計算同年份基準上限，供雷達圖 0-100 正規化。"""
    grouped = {
        "overall": [],
        "nine_side": [],
        "seven_side": [],
    }
    for r in all_rows or []:
        pitch = r.get('pitch_aside')
        if pitch is None:
            grouped["overall"].append(r)
        elif pitch == 9:
            grouped["nine_side"].append(r)
        elif pitch == 7:
            grouped["seven_side"].append(r)

    benchmarks = {}
    for key, items in grouped.items():
        if not items:
            benchmarks[key] = {
                "max_goals": 5,
                "max_assists": 5,
                "max_goal_rate": 0.5,
                "max_assist_rate": 0.5,
                "max_gc_rate": 4.0,
                "max_clean_sheets": 5,
                "max_win_streak": 5,
                "max_unbeaten_streak": 8,
                "max_apps": 10,
            }
            continue

        eligible = [x for x in items if x.get('meets_rate_threshold')] or items

        def max_of(rows_list, field, fallback=0.0):
            vals = [float(x[field]) for x in rows_list if x.get(field) is not None]
            return max(vals) if vals else fallback

        benchmarks[key] = {
            "max_goals": max(int(max_of(items, 'goals', 0)), 1),
            "max_assists": max(int(max_of(items, 'assists', 0)), 1),
            "max_goal_rate": max(max_of(eligible, 'goal_rate', 0.0), 0.1),
            "max_assist_rate": max(max_of(eligible, 'assist_rate', 0.0), 0.1),
            "max_gc_rate": max(max_of(eligible, 'gc_rate', 0.0), 1.0),
            "max_clean_sheets": max(int(max_of(items, 'clean_sheets', 0)), 1),
            "max_win_streak": max(int(max_of(items, 'win_streak', 0)), 1),
            "max_unbeaten_streak": max(int(max_of(items, 'unbeaten_streak', 0)), 1),
            "max_apps": max(int(max_of(items, 'apps', 0)), 1),
        }
    return benchmarks


@profile_bp.route('/api/player-profile/options')
def api_player_profile_options():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, name
            FROM public.players
            WHERE is_active = true
            ORDER BY name ASC
        """)
        players = cursor.fetchall() or []

        cursor.execute("""
            SELECT DISTINCT EXTRACT(YEAR FROM match_date)::int AS year
            FROM public.matches
            ORDER BY year DESC
        """)
        raw_years = [row['year'] for row in (cursor.fetchall() or []) if row.get('year')]

        years = ["all"]
        has_2026_or_earlier = any(y <= 2026 for y in raw_years)
        if has_2026_or_earlier:
            years.append("2026")
        for y in sorted({y for y in raw_years if y > 2026}):
            years.append(str(y))

        cursor.close()
        conn.close()

        return jsonify({
            "players": players,
            "years": years,
            "default_year": "all"
        })
    except Exception as e:
        print(f"Error in /api/player-profile/options: {e}")
        return jsonify({"error": str(e)}), 500


@profile_bp.route('/api/player-profile')
def api_player_profile():
    player_id = request.args.get('player_id', type=int)
    year = request.args.get('year', 'all')

    if not player_id:
        return jsonify({"error": "player_id is required"}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        stats_sql = apply_year_filter(load_sql_query('player_profile_stats.sql'), year)
        base_stats_sql = stats_sql.strip().rstrip(';')
        if "WHERE player_id = %s" in base_stats_sql:
            all_sql = base_stats_sql.replace("WHERE player_id = %s", "") + ";"
            cursor.execute(all_sql)
            all_rows = cursor.fetchall() or []
            rows = [r for r in all_rows if r.get('player_id') == player_id]
        else:
            cursor.execute(stats_sql, (player_id,))
            rows = cursor.fetchall() or []
            all_rows = rows

        benchmarks = compute_benchmarks(all_rows)

        buckets = {"overall": None, "nine_side": None, "seven_side": None}
        for r in rows:
            pitch = r.get('pitch_aside')
            if pitch is None:
                buckets["overall"] = r
            elif pitch == 9:
                buckets["nine_side"] = r
            elif pitch == 7:
                buckets["seven_side"] = r

        combos_sql = apply_year_filter(load_sql_query('player_profile_combos.sql'), year)
        cursor.execute(combos_sql, (player_id,))
        combo_row = cursor.fetchone() or {}

        cursor.execute(apply_year_filter("""
            SELECT
                COALESCE(pms.team_color, 'Unknown') AS team_color,
                COUNT(*) AS apps,
                SUM(CASE WHEN mt.result = 'Win' THEN 1 ELSE 0 END) AS wins,
                SUM(CASE WHEN mt.result = 'Draw' THEN 1 ELSE 0 END) AS draws,
                SUM(CASE WHEN mt.result = 'Lose' THEN 1 ELSE 0 END) AS losses,
                ROUND(SUM(CASE WHEN mt.result = 'Win' THEN 1 ELSE 0 END)::NUMERIC * 100 / NULLIF(COUNT(*), 0), 1) AS win_pct
            FROM public.player_match_stats pms
            JOIN public.matches m ON pms.match_id = m.id
            LEFT JOIN public.match_teams mt
                ON pms.match_id = mt.match_id AND pms.team_color = mt.team_color
            WHERE pms.player_id = %s
              -- {{DATE_FILTER}}
            GROUP BY COALESCE(pms.team_color, 'Unknown')
            ORDER BY apps DESC, win_pct DESC, team_color ASC
        """, year), (player_id,))
        team_color_stats = cursor.fetchall() or []

        cursor.execute(apply_year_filter("""
            SELECT
                COALESCE(l.name, 'Unknown') AS location_name,
                COUNT(*) AS apps,
                SUM(CASE WHEN mt.result = 'Win' THEN 1 ELSE 0 END) AS wins,
                SUM(CASE WHEN mt.result = 'Draw' THEN 1 ELSE 0 END) AS draws,
                SUM(CASE WHEN mt.result = 'Lose' THEN 1 ELSE 0 END) AS losses,
                ROUND(SUM(CASE WHEN mt.result = 'Win' THEN 1 ELSE 0 END)::NUMERIC * 100 / NULLIF(COUNT(*), 0), 1) AS win_pct
            FROM public.player_match_stats pms
            JOIN public.matches m ON pms.match_id = m.id
            LEFT JOIN public.locations l ON m.location_id = l.id
            LEFT JOIN public.match_teams mt
                ON pms.match_id = mt.match_id AND pms.team_color = mt.team_color
            WHERE pms.player_id = %s
              -- {{DATE_FILTER}}
            GROUP BY COALESCE(l.name, 'Unknown')
            ORDER BY apps DESC, win_pct DESC
        """, year), (player_id,))
        venue_stats = cursor.fetchall() or []

        cursor.close()
        conn.close()

        return jsonify({
            "player_id": player_id,
            "year": year,
            "buckets": buckets,
            "benchmarks": benchmarks,
            "combos": {
                "best_win": combo_row.get("best_win") or [],
                "best_unbeaten": combo_row.get("best_unbeaten") or [],
                "worst_win": combo_row.get("worst_win") or [],
                "worst_unbeaten": combo_row.get("worst_unbeaten") or []
            },
            "team_color_stats": team_color_stats,
            "venue_stats": venue_stats
        })
    except Exception as e:
        print(f"Error in /api/player-profile: {e}")
        return jsonify({"error": str(e)}), 500