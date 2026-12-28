import os
from flask import Flask, render_template, request
#from flask import request, jsonify
#from itertools import combinations
#from datetime import datetime, timedelta
import psycopg2
import psycopg2.extras



from routes.part_routes import part_bp
from routes.wld_routes import wld_bp
from routes.gaos_routes import gaos_bp
from routes.rank_routes import rank_bp
from routes.lmf_routes import lmf_bp 
from routes.match_routes import match_bp
from routes.db import get_db_connection
from routes.profile_routes import profile_bp

from routes.match_entry_routes import match_entry_bp


app = Flask(__name__)

app.register_blueprint(part_bp)
app.register_blueprint(wld_bp)
app.register_blueprint(gaos_bp)
app.register_blueprint(rank_bp)
app.register_blueprint(lmf_bp)
app.register_blueprint(match_bp)
app.register_blueprint(profile_bp)

app.register_blueprint(match_entry_bp)

# 優先讀取 Render 環境變數的 DATABASE_URL


def load_sql_query(filename):
    path = os.path.join('sql', filename)
    with open(path, 'r', encoding='utf-8') as f:
        return f.read()

@app.route('/')
def index():
    selected_year = (request.args.get('year') or 'all').strip()
    if selected_year != 'all' and not selected_year.isdigit():
        selected_year = 'all'

    format_stats = None
    team_stats = None
    location_stats = []
    available_years = []  # 完全由 DB 決定，不 hardcode 任何年份
    rank_win_overall = []
    rank_win_9side = []
    rank_win_7side = []
    rank_winpct_overall = []
    rank_winpct_9side = []
    rank_winpct_7side = []

    date_range = {"from_date": "N/A", "end_date": "N/A"}

    try:
        conn = get_db_connection()
        cur = conn.cursor()

        # 只從 matches 實際存在的 match_date 抓年份（有 2028 賽事就會出現 2028，沒有就不會出現）
        cur.execute("""
            SELECT DISTINCT EXTRACT(YEAR FROM match_date)::int AS y
            FROM public.matches
            WHERE match_date IS NOT NULL
            ORDER BY y DESC;
        """)
        available_years = [
            str(r['y']) for r in (cur.fetchall() or []) if r.get('y') is not None
        ]

        # 若網址帶的 ?year= 在 DB 裡不存在，自動退回 'all'
        if selected_year != 'all' and selected_year not in available_years:
            selected_year = 'all'

        # 查詢 matches 最早與最遲日期
        cur.execute("SELECT MIN(match_date) AS min_date, MAX(match_date) AS max_date FROM public.matches;")
        date_res = cur.fetchone()
        if date_res and date_res.get('min_date') and date_res.get('max_date'):
            date_range["from_date"] = date_res['min_date'].strftime('%d-%b-%Y')
            date_range["end_date"] = date_res['max_date'].strftime('%d-%b-%Y')

        year_params = (selected_year, selected_year)

        # 1. General Metrics
        sql_format = load_sql_query('format_stats.sql')
        cur.execute(sql_format, year_params)
        format_stats = cur.fetchone()

        # 2. Team Color WLD
        sql_team = load_sql_query('team_color_stats.sql')
        cur.execute(sql_team, year_params)
        team_stats = cur.fetchone()

        # 3. Location Stats
        sql_location = load_sql_query('location_stats.sql')
        cur.execute(sql_location, year_params)
        location_stats = cur.fetchall()

        # 4. 首頁 Win / Win% 排行榜
        sql_wins = load_sql_query('rank_wins_all.sql').replace('-- {{DATE_FILTER}}', '')
        cur.execute(sql_wins)
        rank_wins_data = cur.fetchone() or {}
        rank_win_overall = rank_wins_data.get('overall') or []
        rank_win_9side = rank_wins_data.get('nine_side') or []
        rank_win_7side = rank_wins_data.get('seven_side') or []

        sql_winpct = load_sql_query('rank_winpct_all.sql').replace('-- {{DATE_FILTER}}', '')
        cur.execute(sql_winpct)
        rank_winpct_data = cur.fetchone() or {}
        rank_winpct_overall = rank_winpct_data.get('overall') or []
        rank_winpct_9side = rank_winpct_data.get('nine_side') or []
        rank_winpct_7side = rank_winpct_data.get('seven_side') or []

        cur.close()
        conn.close()
    except Exception as e:
        print(f"資料庫查詢錯誤: {e}")

    return render_template(
        'index.html',
        selected_year=selected_year,
        available_years=available_years,
        format_stats=format_stats,
        team_stats=team_stats,
        location_stats=location_stats,
        rank_overall=rank_win_overall,
        rank_9side=rank_win_9side,
        rank_7side=rank_win_7side,
        winpct_overall=rank_winpct_overall,
        winpct_9side=rank_winpct_9side,
        winpct_7side=rank_winpct_7side,
        date_range=date_range
    )





if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port)