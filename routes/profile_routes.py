# routes/profile_routes.py
import math
import os
from flask import Blueprint, jsonify, request
from routes.db import get_db_connection

profile_bp = Blueprint('profile_bp', __name__)

RADAR_RANGES = {
    "attacking": (55, 96),
    "defense": (55, 95),
    "playmaking": (50, 94),
    "result_impact": (50, 98),
    "momentum": (60, 97),
    "availability": (50, 97),
}

OVERALL_RATING_WEIGHTS = {
    "attacking": 0.23,
    "defense": 0.23,
    "playmaking": 0.20,
    "result_impact": 0.22,
    "momentum": 0.07,
    "availability": 0.05,
}

RADAR_TIER_WEIGHTS = [
    ("t1", 0.08, 90, 100),
    ("t2", 0.18, 80, 89),
    ("t3", 0.36, 70, 79),
    ("t4", 0.30, 60, 69),
    ("t5", 0.08, 0, 59),
]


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
    """依賽制（overall / nine_side / seven_side）計算同年份基準上限。"""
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


def _allocate_tier_counts(total_n):
    """使用最大餘額法將 8% / 18% / 36% / 30% / 8% 分配成總和為 total_n 的整數。"""
    if total_n <= 0:
        return [0, 0, 0, 0, 0]
    exact = [total_n * w[1] for w in RADAR_TIER_WEIGHTS]
    counts = [int(math.floor(x)) for x in exact]
    remainder = total_n - sum(counts)
    order = sorted(range(len(exact)), key=lambda i: (exact[i] - counts[i], -i), reverse=True)
    for idx in order[:remainder]:
        counts[idx] += 1
    return counts


def compute_own_goal_penalty(og):
    """
    Own Goal 階梯式扣分：
    - 1 球: -1
    - 2~3 球: -2
    - 4~5 球: -3
    - >5 球: -4
    """
    og = int(og or 0)
    if og <= 0:
        return 0.0
    if og == 1:
        return 1.0
    if og <= 3:
        return 2.0
    if og <= 5:
        return 3.0
    return 4.0


def compute_overall_rating(scores):
    """依自訂權重計算綜合平均分（保留一位小數）。"""
    if not scores:
        return None
    total = sum(float(scores.get(k, 0)) * w for k, w in OVERALL_RATING_WEIGHTS.items())
    return round(total, 1)


def compute_radar_rankings(all_rows, benchmarks):
    """
    僅針對 OVERALL apps >= 10 的球員計算六邊形分數，
    並依各軸排名按 8% / 18% / 36% / 30% / 8% 分配至自訂 Range。
    """
    overall_bm = (benchmarks or {}).get("overall") or {}
    max_goals = max(float(overall_bm.get("max_goals", 5)), 1.0)
    max_assists = max(float(overall_bm.get("max_assists", 5)), 1.0)
    max_goal_rate = max(float(overall_bm.get("max_goal_rate", 0.5)), 0.1)
    max_assist_rate = max(float(overall_bm.get("max_assist_rate", 0.5)), 0.1)
    max_gc_rate = max(float(overall_bm.get("max_gc_rate", 4.0)), 1.0)
    max_cs = max(float(overall_bm.get("max_clean_sheets", 5)), 1.0)
    max_ws = max(float(overall_bm.get("max_win_streak", 5)), 1.0)
    max_ubs = max(float(overall_bm.get("max_unbeaten_streak", 8)), 1.0)
    max_apps = max(float(overall_bm.get("max_apps", 10)), 1.0)

    def clamp100(v):
        return max(0.0, min(100.0, float(v or 0.0)))

    eligible_rows = [
        r for r in (all_rows or [])
        if r.get("pitch_aside") is None and int(r.get("apps") or 0) >= 10
    ]

    raw_by_player = {}
    for r in eligible_rows:
        pid = r.get("player_id")
        apps = int(r.get("apps") or 0)
        wins = int(r.get("wins") or 0)
        goals = int(r.get("goals") or 0)
        assists = int(r.get("assists") or 0)
        goal_rate = float(r.get("goal_rate") or 0.0)
        assist_rate = float(r.get("assist_rate") or 0.0)
        win_rate = float(r.get("win_rate")) if r.get("win_rate") is not None else (wins / apps if apps else 0.0)
        unbeaten_rate = float(r.get("unbeaten_rate") or 0.0)
        gc_rate = float(r.get("gc_rate") or 0.0)
        cs = int(r.get("clean_sheets") or 0)
        og = int(r.get("own_goals") or 0)
        ws = int(r.get("win_streak") or 0)
        ubs = int(r.get("unbeaten_streak") or 0)

        goal_cnt_s = clamp100((goals / max_goals) * 100.0)
        assist_cnt_s = clamp100((assists / max_assists) * 100.0)
        goal_pct_s = clamp100((goal_rate / max_goal_rate) * 100.0)
        assist_pct_s = clamp100((assist_rate / max_assist_rate) * 100.0)
        win_pct_s = clamp100(win_rate * 100.0)
        unbeaten_pct_s = clamp100(unbeaten_rate * 100.0)
        low_gc_s = clamp100(((1.0 - min(gc_rate, max_gc_rate) / max_gc_rate) ** 0.65) * 100.0)
        cs_s = clamp100((cs / max_cs) * 100.0)
        og_penalty = compute_own_goal_penalty(og)
        ws_s = clamp100((ws / max_ws) * 100.0)
        ubs_s = clamp100((ubs / max_ubs) * 100.0)

        raw_by_player[pid] = {
            "apps": apps,
            "player_name": r.get("player_name") or "",
            "attacking": clamp100(0.15 * goal_cnt_s + 0.45 * goal_pct_s + 0.15 * assist_cnt_s + 0.30 * assist_pct_s),
            "playmaking": clamp100(0.20 * assist_cnt_s + 0.60 * assist_pct_s + 0.20 * unbeaten_pct_s),
            "result_impact": clamp100(0.50 * unbeaten_pct_s + 0.50 * win_pct_s),
            "defense": clamp100((0.80 * low_gc_s + 0.20 * cs_s) * 1 - og_penalty),
            "momentum": clamp100(0.60 * ws_s + 0.40 * ubs_s),
            "availability": clamp100((apps / max_apps) * 100.0),
        }

    total_n = len(eligible_rows)
    tier_counts = _allocate_tier_counts(total_n)
    scores_by_player = {pid: {} for pid in raw_by_player}
    ranks_by_player = {pid: {} for pid in raw_by_player}

    for axis, (axis_min, axis_max) in RADAR_RANGES.items():
        ordered = sorted(
            raw_by_player.items(),
            key=lambda kv: (-kv[1][axis], -kv[1]["apps"], kv[1]["player_name"], kv[0])
        )

        cursor_idx = 0
        for tier_idx, count in enumerate(tier_counts):
            if count <= 0:
                continue
            _, _, tier_low, tier_high = RADAR_TIER_WEIGHTS[tier_idx]
            seg_low = max(axis_min, tier_low)
            seg_high = min(axis_max, tier_high)
            if seg_high < seg_low:
                seg_low = seg_high = max(axis_min, min(axis_max, tier_high))

            chunk = ordered[cursor_idx:cursor_idx + count]
            m = len(chunk)
            for pos, (pid, _) in enumerate(chunk):
                rank_num = cursor_idx + pos + 1
                ranks_by_player[pid][axis] = rank_num

                if m == 1:
                    val = round((seg_low + seg_high) / 2.0)
                else:
                    ratio = pos / (m - 1)  # 0 (最高) -> 1 (最低)
                    val = round(seg_high - ratio * (seg_high - seg_low))
                scores_by_player[pid][axis] = int(max(axis_min, min(axis_max, val)))

            cursor_idx += count

    overall_ratings_by_player = {
        pid: compute_overall_rating(sc)
        for pid, sc in scores_by_player.items()
    }

    return {
        "min_apps_required": 10,
        "eligible_count": total_n,
        "ranges": {k: {"min": v[0], "max": v[1]} for k, v in RADAR_RANGES.items()},
        "overall_weights": OVERALL_RATING_WEIGHTS,
        "tier_distribution": [
            {"tier": t[0], "pct": int(round(t[1] * 100)), "band": f"{t[2]}–{t[3]}"}
            for t in RADAR_TIER_WEIGHTS
        ],
        "scores_by_player": scores_by_player,
        "ranks_by_player": ranks_by_player,
        "overall_ratings_by_player": overall_ratings_by_player,
    }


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
        radar_meta = compute_radar_rankings(all_rows, benchmarks)

        buckets = {"overall": None, "nine_side": None, "seven_side": None}
        for r in rows:
            pitch = r.get('pitch_aside')
            if pitch is None:
                buckets["overall"] = r
            elif pitch == 9:
                buckets["nine_side"] = r
            elif pitch == 7:
                buckets["seven_side"] = r

        overall_apps = int((buckets["overall"] or {}).get("apps") or 0)
        eligible_radar = overall_apps >= 10
        player_radar_scores = radar_meta["scores_by_player"].get(player_id) if eligible_radar else None
        player_radar_ranks = radar_meta["ranks_by_player"].get(player_id) if eligible_radar else None
        player_overall_rating = radar_meta["overall_ratings_by_player"].get(player_id) if eligible_radar else None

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
            "radar": {
                "eligible": eligible_radar,
                "min_apps_required": radar_meta["min_apps_required"],
                "overall_apps": overall_apps,
                "eligible_count": radar_meta["eligible_count"],
                "ranges": radar_meta["ranges"],
                "overall_weights": radar_meta["overall_weights"],
                "tier_distribution": radar_meta["tier_distribution"],
                "scores": player_radar_scores,
                "ranks": player_radar_ranks,
                "overall_rating": player_overall_rating,
            },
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