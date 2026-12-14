# routes/rank_routes.py
from flask import Blueprint, jsonify, request
import psycopg2
import psycopg2.extras
import os
from routes.db import get_db_connection

rank_bp = Blueprint('rank_bp', __name__)


def load_sql_query(filename):
    path = os.path.join('sql', filename)
    with open(path, 'r', encoding='utf-8') as f:
        return f.read()


def build_date_filter(days):
    """
    依 days 參數產生 SQL 日期篩選條件：
    - '2026': 合併包含 2025 年及更早賽事（<= 2026）
    - 其他 4 位數年份（如 '2027', '2028'）: 精準篩選該年份
    - 'all' 或其他: 不限制年份
    """
    if days == '2026':
        return "AND EXTRACT(YEAR FROM m.match_date)::int <= 2026"
    if days and days.isdigit() and len(days) == 4:
        return f"AND EXTRACT(YEAR FROM m.match_date)::int = {int(days)}"
    return ""


def apply_date_filter(sql_query, days):
    date_cond = build_date_filter(days)
    if "-- {{DATE_FILTER}}" in sql_query:
        return sql_query.replace("-- {{DATE_FILTER}}", date_cond)
    return sql_query


@rank_bp.route('/api/rank-wins-all')
def api_rank_wins_all():
    days = request.args.get('days', 'all')
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        sql_query = apply_date_filter(load_sql_query('rank_wins_all.sql'), days)

        cursor.execute(sql_query)
        res = cursor.fetchone() or {}

        cursor.close()
        conn.close()

        return jsonify({
            "overall": res.get('overall') or [],
            "nine_side": res.get('nine_side') or [],
            "seven_side": res.get('seven_side') or []
        })
    except Exception as e:
        print(f"Error in /api/rank-wins-all: {e}")
        return jsonify({"error": str(e)}), 500


@rank_bp.route('/api/rank-goals-all')
def api_rank_goals_all():
    days = request.args.get('days', 'all')
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        sql_query = apply_date_filter(load_sql_query('rank_goals.sql'), days)

        cursor.execute(sql_query, (None, None, 6))
        rank_overall = cursor.fetchall()

        cursor.execute(sql_query, (9, 9, 6))
        rank_9side = cursor.fetchall()

        cursor.execute(sql_query, (7, 7, 3))
        rank_7side = cursor.fetchall()

        cursor.close()
        conn.close()

        return jsonify({
            "overall": rank_overall,
            "nine_side": rank_9side,
            "seven_side": rank_7side
        })
    except Exception as e:
        print(f"Error in /api/rank-goals-all: {e}")
        return jsonify({"error": str(e)}), 500


@rank_bp.route('/api/rank-winpct-all')
def api_rank_winpct_all():
    days = request.args.get('days', 'all')
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        sql_query = apply_date_filter(load_sql_query('rank_win_pct.sql'), days)

        cursor.execute(sql_query, (None, None, 6))
        winpct_overall = cursor.fetchall()

        cursor.execute(sql_query, (9, 9, 6))
        winpct_9side = cursor.fetchall()

        cursor.execute(sql_query, (7, 7, 3))
        winpct_7side = cursor.fetchall()

        cursor.close()
        conn.close()

        return jsonify({
            "overall": winpct_overall,
            "nine_side": winpct_9side,
            "seven_side": winpct_7side
        })
    except Exception as e:
        print(f"Error in /api/rank-winpct-all: {e}")
        return jsonify({"error": str(e)}), 500


@rank_bp.route('/api/rank-goalpct-all')
def api_rank_goalpct_all():
    days = request.args.get('days', 'all')
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        sql_query = apply_date_filter(load_sql_query('rank_goal_pct.sql'), days)

        cursor.execute(sql_query, (None, None, 6))
        goalpct_overall = cursor.fetchall()

        cursor.execute(sql_query, (9, 9, 6))
        goalpct_9side = cursor.fetchall()

        cursor.execute(sql_query, (7, 7, 3))
        goalpct_7side = cursor.fetchall()

        cursor.close()
        conn.close()

        return jsonify({
            "overall": goalpct_overall,
            "nine_side": goalpct_9side,
            "seven_side": goalpct_7side
        })
    except Exception as e:
        print(f"Error in /api/rank-goalpct-all: {e}")
        return jsonify({"error": str(e)}), 500


@rank_bp.route('/api/rank-unbeatenpct-all')
def api_rank_unbeatenpct_all():
    days = request.args.get('days', 'all')
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        sql_query = apply_date_filter(load_sql_query('rank_unbeaten_pct.sql'), days)

        cursor.execute(sql_query, (None, None, 6))
        unbeatenpct_overall = cursor.fetchall()

        cursor.execute(sql_query, (9, 9, 6))
        unbeatenpct_9side = cursor.fetchall()

        cursor.execute(sql_query, (7, 7, 3))
        unbeatenpct_7side = cursor.fetchall()

        cursor.close()
        conn.close()

        return jsonify({
            "overall": unbeatenpct_overall,
            "nine_side": unbeatenpct_9side,
            "seven_side": unbeatenpct_7side
        })
    except Exception as e:
        print(f"Error in /api/rank-unbeatenpct-all: {e}")
        return jsonify({"error": str(e)}), 500


@rank_bp.route('/api/rank-assists-all')
def api_rank_assists_all():
    days = request.args.get('days', 'all')
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        sql_query = apply_date_filter(load_sql_query('rank_assist.sql'), days)

        cursor.execute(sql_query, (None, None, 6))
        assists_overall = cursor.fetchall()

        cursor.execute(sql_query, (9, 9, 6))
        assists_9side = cursor.fetchall()

        cursor.execute(sql_query, (7, 7, 3))
        assists_7side = cursor.fetchall()

        cursor.close()
        conn.close()

        return jsonify({
            "overall": assists_overall,
            "nine_side": assists_9side,
            "seven_side": assists_7side
        })
    except Exception as e:
        print(f"Error in /api/rank-assists-all: {e}")
        return jsonify({"error": str(e)}), 500


@rank_bp.route('/api/rank-assistpct-all')
def api_rank_assistpct_all():
    days = request.args.get('days', 'all')
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        sql_query = apply_date_filter(load_sql_query('rank_assist_pct.sql'), days)

        cursor.execute(sql_query, (None, None, 6))
        assistpct_overall = cursor.fetchall()

        cursor.execute(sql_query, (9, 9, 6))
        assistpct_9side = cursor.fetchall()

        cursor.execute(sql_query, (7, 7, 3))
        assistpct_7side = cursor.fetchall()

        cursor.close()
        conn.close()

        return jsonify({
            "overall": assistpct_overall,
            "nine_side": assistpct_9side,
            "seven_side": assistpct_7side
        })
    except Exception as e:
        print(f"Error in /api/rank-assistpct-all: {e}")
        return jsonify({"error": str(e)}), 500


@rank_bp.route('/api/rank-ga-all')
def api_rank_ga_all():
    days = request.args.get('days', 'all')
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        sql_query = apply_date_filter(load_sql_query('rank_ga.sql'), days)

        cursor.execute(sql_query, (None, None, 6))
        ga_overall = cursor.fetchall()

        cursor.execute(sql_query, (9, 9, 6))
        ga_9side = cursor.fetchall()

        cursor.execute(sql_query, (7, 7, 3))
        ga_7side = cursor.fetchall()

        cursor.close()
        conn.close()

        return jsonify({
            "overall": ga_overall,
            "nine_side": ga_9side,
            "seven_side": ga_7side
        })
    except Exception as e:
        print(f"Error in /api/rank-ga-all: {e}")
        return jsonify({"error": str(e)}), 500


@rank_bp.route('/api/rank-gapct-all')
def api_rank_gapct_all():
    days = request.args.get('days', 'all')
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        sql_query = apply_date_filter(load_sql_query('rank_ga_pct.sql'), days)

        cursor.execute(sql_query, (None, None, 6))
        gapct_overall = cursor.fetchall()

        cursor.execute(sql_query, (9, 9, 6))
        gapct_9side = cursor.fetchall()

        cursor.execute(sql_query, (7, 7, 3))
        gapct_7side = cursor.fetchall()

        cursor.close()
        conn.close()

        return jsonify({
            "overall": gapct_overall,
            "nine_side": gapct_9side,
            "seven_side": gapct_7side
        })
    except Exception as e:
        print(f"Error in /api/rank-gapct-all: {e}")
        return jsonify({"error": str(e)}), 500


@rank_bp.route('/api/rank-appearances-all')
def api_rank_appearances_all():
    days = request.args.get('days', 'all')
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        sql_query = apply_date_filter(load_sql_query('rank_appearances.sql'), days)

        cursor.execute(sql_query, (None, None, 6))
        app_overall = cursor.fetchall()

        cursor.execute(sql_query, (9, 9, 6))
        app_9side = cursor.fetchall()

        cursor.execute(sql_query, (7, 7, 3))
        app_7side = cursor.fetchall()

        cursor.close()
        conn.close()

        return jsonify({
            "overall": app_overall,
            "nine_side": app_9side,
            "seven_side": app_7side
        })
    except Exception as e:
        print(f"Error in /api/rank-appearances-all: {e}")
        return jsonify({"error": str(e)}), 500


@rank_bp.route('/api/rank-gcpct-all')
def api_rank_gcpct_all():
    days = request.args.get('days', 'all')
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        sql_query = apply_date_filter(load_sql_query('rank_gc_pct.sql'), days)

        cursor.execute(sql_query, (None, None, 6))
        gcpct_overall = cursor.fetchall()

        cursor.execute(sql_query, (9, 9, 6))
        gcpct_9side = cursor.fetchall()

        cursor.execute(sql_query, (7, 7, 3))
        gcpct_7side = cursor.fetchall()

        cursor.close()
        conn.close()

        return jsonify({
            "overall": gcpct_overall,
            "nine_side": gcpct_9side,
            "seven_side": gcpct_7side
        })
    except Exception as e:
        print(f"Error in /api/rank-gcpct-all: {e}")
        return jsonify({"error": str(e)}), 500


@rank_bp.route('/api/rank-cleansheet-all')
def api_rank_cleansheet_all():
    days = request.args.get('days', 'all')
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        sql_query = apply_date_filter(load_sql_query('rank_clean_sheet.sql'), days)

        cursor.execute(sql_query, (None, None))
        cs_overall = cursor.fetchall()

        cursor.execute(sql_query, (9, 9))
        cs_9side = cursor.fetchall()

        cursor.execute(sql_query, (7, 7))
        cs_7side = cursor.fetchall()

        cursor.close()
        conn.close()

        return jsonify({
            "overall": cs_overall,
            "nine_side": cs_9side,
            "seven_side": cs_7side
        })
    except Exception as e:
        print(f"Error in /api/rank-cleansheet-all: {e}")
        return jsonify({"error": str(e)}), 500


@rank_bp.route('/api/rank-owngoals-all')
def api_rank_owngoals_all():
    days = request.args.get('days', 'all')
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        sql_query = apply_date_filter(load_sql_query('rank_own_goal.sql'), days)

        cursor.execute(sql_query, (None, None))
        owngoal_overall = cursor.fetchall()

        cursor.execute(sql_query, (9, 9))
        owngoal_9side = cursor.fetchall()

        cursor.execute(sql_query, (7, 7))
        owngoal_7side = cursor.fetchall()

        cursor.close()
        conn.close()

        return jsonify({
            "overall": owngoal_overall,
            "nine_side": owngoal_9side,
            "seven_side": owngoal_7side
        })
    except Exception as e:
        print(f"Error in /api/rank-owngoals-all: {e}")
        return jsonify({"error": str(e)}), 500


@rank_bp.route('/api/rank-avgpoint-all')
def api_rank_avgpoint_all():
    days = request.args.get('days', 'all')
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        sql_query = apply_date_filter(load_sql_query('rank_avg_point.sql'), days)

        cursor.execute(sql_query, (None, None, 6))
        avgpoint_overall = cursor.fetchall()

        cursor.execute(sql_query, (9, 9, 6))
        avgpoint_9side = cursor.fetchall()

        cursor.execute(sql_query, (7, 7, 3))
        avgpoint_7side = cursor.fetchall()

        cursor.close()
        conn.close()

        return jsonify({
            "overall": avgpoint_overall,
            "nine_side": avgpoint_9side,
            "seven_side": avgpoint_7side
        })
    except Exception as e:
        print(f"Error in /api/rank-avgpoint-all: {e}")
        return jsonify({"error": str(e)}), 500