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


