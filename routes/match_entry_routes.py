# routes/match_entry_routes.py
import re
from flask import Blueprint, jsonify, render_template, request
from routes.db import get_db_connection

match_entry_bp = Blueprint('match_entry_bp', __name__)


def _row_value(row, key, idx=0):
    if row is None:
        return None
    if isinstance(row, dict):
        return row.get(key)
    return row[idx]


def _build_match_id(match_date: str, match_seq: int) -> str:
    compact_date = match_date.replace('-', '')
    return f"{compact_date}-M{int(match_seq):02d}"


def _derive_results(teams):
    """依各隊 goals_for 自動推算 Win / Draw / Lose"""
    if not teams:
        return []
    max_gf = max(int(t.get('goals_for') or 0) for t in teams)
    winners = [t for t in teams if int(t.get('goals_for') or 0) == max_gf]
    for t in teams:
        gf = int(t.get('goals_for') or 0)
        if len(teams) == 2:
            other_gf = int(teams[1 if teams[0] is t else 0].get('goals_for') or 0)
            if gf > other_gf:
                t['result'] = 'Win'
            elif gf < other_gf:
                t['result'] = 'Lose'
            else:
                t['result'] = 'Draw'
        else:
            if len(winners) == 1 and t in winners:
                t['result'] = 'Win'
            elif gf == max_gf:
                t['result'] = 'Draw'
            else:
                t['result'] = 'Lose'
    return teams


def _fetch_team_colors(cursor):
    cursor.execute("""
        SELECT DISTINCT TRIM(color) AS color
        FROM (
            SELECT team_color AS color FROM public.match_teams WHERE team_color IS NOT NULL
            UNION
            SELECT UNNEST(STRING_TO_ARRAY(opponent_color, '/')) AS color
            FROM public.match_teams
            WHERE opponent_color IS NOT NULL
        ) sub
        WHERE TRIM(color) <> ''
        ORDER BY color ASC
    """)
    rows = cursor.fetchall() or []
    colors = []
    seen = set()
    for r in rows:
        val = (_row_value(r, 'color', 0) or '').strip()
        key = val.lower()
        if val and key not in seen:
            seen.add(key)
            colors.append(val)
    return colors


@match_entry_bp.route('/match-entry')
def match_entry_page():
    return render_template('match_entry_page.html')


@match_entry_bp.route('/api/match-entry/options')
def api_match_entry_options():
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
            SELECT id, name
            FROM public.locations
            ORDER BY name ASC
        """)
        locations = cursor.fetchall() or []

        team_colors = _fetch_team_colors(cursor)

        cursor.close()
        conn.close()
        return jsonify({
            "players": players,
            "locations": locations,
            "team_colors": team_colors
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@match_entry_bp.route('/api/match-entry/submit', methods=['POST'])
def api_submit_match_entry():
    payload = request.get_json(silent=True) or {}
    match_date = (payload.get('match_date') or '').strip()
    match_seq = payload.get('match_seq', 1)
    custom_match_id = (payload.get('match_id') or '').strip()
    pitch_aside = payload.get('pitch_aside')
    location_id = payload.get('location_id')
    location_name = (payload.get('location_name') or '').strip()
    match_report = (payload.get('match_report') or '').strip()
    teams = payload.get('teams') or []

    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', match_date):
        return jsonify({"error": "match_date must be YYYY-MM-DD"}), 400
    try:
        match_seq = int(match_seq)
    except (TypeError, ValueError):
        return jsonify({"error": "match_seq must be an integer"}), 400
    if match_seq < 1 or match_seq > 99:
        return jsonify({"error": "match_seq must be between 1 and 99"}), 400
    if pitch_aside not in (7, 9):
        return jsonify({"error": "pitch_aside must be 7 or 9"}), 400
    if len(teams) < 2:
        return jsonify({"error": "At least 2 teams are required"}), 400

    seen_players = set()
    seen_colors = set()
    for t in teams:
        color = (t.get('team_color') or '').strip()
        if not color:
            return jsonify({"error": "team_color is required for every team"}), 400
        if color.lower() in seen_colors:
            return jsonify({"error": f"Duplicate team_color '{color}' in match"}), 400
        seen_colors.add(color.lower())
        for p in (t.get('players') or []):
            pid = p.get('player_id')
            if pid in seen_players:
                return jsonify({"error": f"Duplicate player_id {pid} across teams"}), 400
            seen_players.add(pid)

    match_id = custom_match_id or _build_match_id(match_date, match_seq)

    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT 1 FROM public.matches WHERE id = %s", (match_id,))
        if cursor.fetchone():
            cursor.close()
            conn.close()
            return jsonify({"error": f"Match ID '{match_id}' already exists"}), 409

        if not location_id and location_name:
            cursor.execute(
                "SELECT id FROM public.locations WHERE LOWER(name) = LOWER(%s)",
                (location_name,)
            )
            loc_row = cursor.fetchone()
            if loc_row:
                location_id = _row_value(loc_row, 'id', 0)
            else:
                cursor.execute(
                    "INSERT INTO public.locations (name) VALUES (%s) RETURNING id",
                    (location_name,)
                )
                created_loc = cursor.fetchone()
                location_id = _row_value(created_loc, 'id', 0)

        total_gf = sum(int(t.get('goals_for') or 0) for t in teams)
        for t in teams:
            gf = int(t.get('goals_for') or 0)
            t['goals_conceded'] = max(0, total_gf - gf)

        teams = _derive_results(teams)

        cursor.execute("""
            INSERT INTO public.matches (id, match_date, location_id, pitch_aside, match_report)
            VALUES (%s, %s, %s, %s, %s)
        """, (match_id, match_date, location_id, pitch_aside, match_report or None))

        team_colors = [(t.get('team_color') or '').strip() for t in teams]

        for idx, t in enumerate(teams):
            color = team_colors[idx]
            others = [c for i, c in enumerate(team_colors) if i != idx]
            opponent_color = others[0] if len(others) == 1 else '/'.join(others)
            gc = int(t.get('goals_conceded') or 0)
            result = t.get('result') or 'Draw'
            team_cs = bool(t.get('clean_sheet', gc == 0))

            cursor.execute("""
                INSERT INTO public.match_teams
                    (match_id, team_color, opponent_color, result, goals_conceded)
                VALUES (%s, %s, %s, %s, %s)
            """, (match_id, color, opponent_color, result, gc))

            for p in (t.get('players') or []):
                cursor.execute("""
                    INSERT INTO public.player_match_stats
                        (match_id, player_id, team_color, goals, assists, own_goals, clean_sheet)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                """, (
                    match_id,
                    int(p['player_id']),
                    color,
                    int(p.get('goals') or 0),
                    int(p.get('assists') or 0),
                    int(p.get('own_goals') or 0),
                    team_cs
                ))

        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"ok": True, "match_id": match_id}), 201
    except Exception as e:
        if conn:
            conn.rollback()
            conn.close()
        return jsonify({"error": str(e)}), 500