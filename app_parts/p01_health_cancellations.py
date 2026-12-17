# p01_health_cancellations — health, cancellations centre, OK status, auto-sync, debug routes
# Part of app.py (lines 612-1426 before the Oct 25 split). Runs inside app.py's namespace
# (see the loader at the end of app.py): every name defined in app.py and earlier parts is available here.
# ⏱ Owner Dec 15 ("app cực kỳ lắc và chậm"): every response says where its time went — header
# `Server-Timing: app;dur=…, db;dur=…;desc="N queries", pool;dur=…` (total / in DB statements / waiting for a DB
# connection) — and slow requests (≥ 1.5 s) are kept in memory: /health?slow=1 lists the last 40 (path + timings only).
import time as _tm
import collections as _tcol
_T_SLOW = _tcol.deque(maxlen=40)


def _t_listen():
    from flask import g, has_request_context
    from sqlalchemy import event as _tev
    from core.models import db as _xdb

    def _b(conn, cur, st, params, ctx, many):
        conn.info['_t0'] = _tm.perf_counter()

    def _a(conn, cur, st, params, ctx, many):
        if has_request_context():
            g._t_db = getattr(g, '_t_db', 0.0) + (_tm.perf_counter() - conn.info.get('_t0', _tm.perf_counter()))
            g._t_n = getattr(g, '_t_n', 0) + 1
    try:
        with app.app_context():
            eng = _xdb.engine
            if eng.dialect.name == 'postgresql':
                _tev.listen(eng, 'before_cursor_execute', _b)
                _tev.listen(eng, 'after_cursor_execute', _a)
                orig = eng.raw_connection       # (not pool.connect: post_fork's dispose() makes a NEW pool)

                def _timed_connect(*a, **k):      # time spent getting a connection (pool wait / new connection / ping)
                    t = _tm.perf_counter()
                    try:
                        return orig(*a, **k)
                    finally:
                        if has_request_context():
                            g._t_pool = getattr(g, '_t_pool', 0.0) + (_tm.perf_counter() - t)
                eng.raw_connection = _timed_connect
    except Exception as e:
        print(f'⚠️ timing: {e}')


_t_listen()


# 🔒 DDL guard (owner Dec 17: "bấm xếp khoảng 5 giây … kiểm tra lại toàn bộ chậm lắc ở đâu, fix triệt để"). The "ensure"
# helpers run `ALTER TABLE … ADD COLUMN IF NOT EXISTS` / `CREATE INDEX IF NOT EXISTS` in every new process (4 workers after
# each deploy / restart, every test run). Postgres takes the table's ACCESS EXCLUSIVE lock BEFORE it sees the column is
# already there: the ALTER waits for any open transaction on `bookings`, and every request behind it waits too — all 4
# workers stalled 5–7 s at once (19:40:30, /api/moi/data 7 s, Xếp phòng 5.4 s). Now an ALTER / CREATE INDEX whose column
# / index already exists is swapped for a harmless SELECT (catalog check, no lock); only a really missing one runs, and
# then with lock_timeout 3 s so it can never hold the app up for long.


import re as _re_ddl
_DDL_COL = _re_ddl.compile(r'^\s*ALTER\s+TABLE\s+(\w+)\s+ADD\s+COLUMN\s+IF\s+NOT\s+EXISTS\s+(\w+)', _re_ddl.I)
_DDL_IDX = _re_ddl.compile(r'^\s*CREATE\s+(?:UNIQUE\s+)?INDEX\s+IF\s+NOT\s+EXISTS\s+(\w+)', _re_ddl.I)
_DDL_KNOWN = set()


def ddl_rewrite(cur, st):
    """The statement to really send for `st` (DB-API cursor `cur`, only catalog SELECTs run on it): an ensure-ALTER /
    CREATE INDEX whose column / index already exists → 'SELECT 1' (no lock); a missing one → itself with lock_timeout 3 s;
    anything else → unchanged."""
    m, n = _DDL_COL.match(st or ''), _DDL_IDX.match(st or '')
    if not (m or n):
        return st
    key = (m.group(1).lower(), m.group(2).lower()) if m else ('#idx', n.group(1).lower())
    try:
        cur.execute('SELECT current_schema()')
        key = (cur.fetchone()[0],) + key            # a p23 sổ riêng has its own schema
        if key not in _DDL_KNOWN:
            if m:
                cur.execute("""SELECT 1 FROM information_schema.columns WHERE table_schema = current_schema()
                               AND table_name = %s AND column_name = %s""", (key[1], key[2]))
            else:
                cur.execute("SELECT 1 FROM pg_class c JOIN pg_namespace s ON s.oid = c.relnamespace "
                            "WHERE s.nspname = current_schema() AND c.relname = %s", (key[2],))
            if cur.fetchone():
                _DDL_KNOWN.add(key)
        return 'SELECT 1' if key in _DDL_KNOWN else "SET LOCAL lock_timeout = '3s'; " + st
    except Exception:
        return st


def _ddl_guard():
    from sqlalchemy import event as _tev
    from core.models import db as _xdb

    def _g(conn, cur, st, params, ctx, many):
        return ddl_rewrite(cur, st), params
    try:
        with app.app_context():
            eng = _xdb.engine
            if eng.dialect.name == 'postgresql':
                _tev.listen(eng, 'before_cursor_execute', _g, retval=True)
    except Exception as e:
        print(f'⚠️ ddl guard: {e}')


_ddl_guard()


@app.before_request
def _t_start():
    from flask import g
    g._t_start = _tm.perf_counter()


@app.after_request
def _t_header(resp):
    from flask import g
    try:
        tot = (_tm.perf_counter() - g._t_start) * 1000
        db_ms, n, pool_ms = getattr(g, '_t_db', 0.0) * 1000, getattr(g, '_t_n', 0), getattr(g, '_t_pool', 0.0) * 1000
        resp.headers['Server-Timing'] = f'app;dur={tot:.0f}, db;dur={db_ms:.0f};desc="{n} queries", pool;dur={pool_ms:.0f}'
        if tot >= 1500:
            _T_SLOW.append({'at': datetime.now().strftime('%H:%M:%S'), 'path': request.path[:80], 'm': request.method,
                            'ms': round(tot), 'db_ms': round(db_ms), 'n': n, 'pool_ms': round(pool_ms), 'pid': os.getpid()})
    except Exception:
        pass
    return resp


@app.route('/health')
def healthcheck():
    """Railway healthcheck endpoint - returns 200 OK without database access"""
    if request.args.get('slow'):
        return jsonify({'slow': list(_T_SLOW), 'pid': os.getpid(), 'net': globals().get('DB_NET', '?')})
    return jsonify({
        'status': 'healthy',
        'service': 'hotel-booking-system',
        'version': '2.0',
        'timestamp': datetime.now().isoformat()
    }), 200


