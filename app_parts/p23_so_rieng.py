# p23_so_rieng — 👩 Sổ riêng: Nộp & Chi for someone else's place, fully apart from the owner's 3 books (owner Dec 10 2026:
# "thêm một phần riêng biệt chỉ có một căn của chị Thảo … căn mới chưa có dữ liệu … tách biệt hoàn toàn với 3 căn hiện tại …
# link khác tách biệt … đừng liên quan tới app quản lý của tôi … tất cả tính năng giao diện đều phải y chang").
# Owner's choices (Dec 10): same server + its own link (not a 2nd Railway service) · chị Thảo uses it herself with her own
# PIN · lãi 100% chị Thảo for now (tỉ lệ can be changed on the page) · no Zalo receipt bot yet.
#
# HOW IT IS KEPT APART — one Postgres SCHEMA per sổ riêng (here `so_thao`): its own chi_receipts, cash_deposits, so_tien,
# so_tien_cover, moi_settings (= its own PIN, device keys, share link, tỉ lệ) … created by the same _ensure functions.
#  · `/so/<slug>/…` is the only way in. `_SoRiengMW` (WSGI) strips the prefix, sets SCRIPT_NAME (so the page knows its
#    base) and the context variable `_SR_CTX`; only the Nộp & Chi addresses are let through (`_SR_ALLOW`) — every other page
#    / API of the hotel app is 404 there.
#  · `_sr_checkout`: every time SQLAlchemy takes a DB connection from the pool it sets `search_path` to the schema of the
#    request (the sổ riêng's schema ALONE — a table it does not have is an error, never the owner's table — or `public`),
#    committed so a later rollback cannot undo it. So the SAME code (p15 deposits, p18 Thu chi, p22 Lãi & chia) reads and
#    writes only that sổ. Background threads (bots, timers) have no context → public.
#  · Its own lock: cookie `hpk_<slug>` (path /so/<slug>, never the owner's `hp_key`), its own PIN in its own moi_settings.
#    First PIN / forgotten PIN = a one-time link the owner makes (`/api/so-rieng`, button on the owner's Nộp & Chi).
#  · The owner's place lists (3 books, 2 pots, Hàng Muối legacy rows, guests' transfers from bookings) are read through
#    small functions below that give the sổ riêng's own single place instead.
import contextvars as _sr_cv
import threading as _sr_th
from contextlib import contextmanager as _sr_cm
from markupsafe import escape as _sr_esc
from sqlalchemy import event as _sr_event

SO_RIENG = {
    'thao': {
        'schema': 'so_thao', 'title': 'Sổ căn chị Thảo', 'who': 'chị Thảo',
        'places': [{'key': 'thao', 'name': 'Căn chị Thảo', 'sub': 'Căn của chị Thảo', 'apt': 'Căn chị Thảo', 'color': '#2563EB'}],
        'people': {'me': 'Chị Thảo', 'ti': 'Người góp vốn'},
        'pct': {'thao': 100},
    },
}
_SR_CTX = _sr_cv.ContextVar('so_rieng', default=None)
# the addresses a sổ riêng link may reach (after /so/<slug>): its Nộp & Chi page + the APIs that page calls + its lock
_SR_ALLOW = ('/chi-tieu', '/chi/xem/', '/api/chi/', '/api/moi/deposits', '/api/sotien', '/khoa', '/api/khoa', '/static/',
             '/zalo-bot3/hook')                     # its own Zalo receipt bot (owner Dec 10: "thêm phần Zalo")
_SR_DENY = ()


def sr_slug():
    return _SR_CTX.get()


def sr_cfg():
    s = _SR_CTX.get()
    return SO_RIENG.get(s) if s else None


# ── the owner's lists, or the sổ riêng's own ──────────────────────────────────────────────────────────────────────────
def dep_pots():
    """Sổ nộp tiền pots: the owner's Thọ Nhuộm + 3 căn chung, or the sổ riêng's one place."""
    c = sr_cfg()
    return [(p['key'], p['name'], p['sub']) for p in c['places']] if c else DEPOSIT_POTS


def st_units():
    c = sr_cfg()
    return [(p['key'], p['name'], p['sub']) for p in c['places']] if c else ST_UNITS


def st_people():
    c = sr_cfg()
    return c['people'] if c else ST_PEOPLE


def st_pct_default():
    c = sr_cfg()
    return c['pct'] if c else ST_PCT_DEFAULT


def st_apt_map():
    c = sr_cfg()
    return {p['key']: p['apt'] for p in c['places']} if c else ST_APT


def st_von_units():
    """Places still being set up: their vật tư / thợ / nội thất … are vốn (paid back first), not a month's cost — the owner's
    Hàng Muối, and a sổ riêng's new place."""
    c = sr_cfg()
    return {p['key'] for p in c['places']} if c else {'hm'}


def st_legacy_end():
    """Before this day a Thu chi row with no căn was the owner's Hàng Muối project — never in a sổ riêng."""
    return '2000-01-01' if sr_cfg() else ST_LEGACY_END


def chi_apts():
    c = sr_cfg()
    return [p['apt'] for p in c['places']] if c else CHI_APTS


def chi_page_cfg():
    """What chi.html needs to draw its places (the owner's 3 books, or the sổ riêng's one) + the link base."""
    c = sr_cfg()
    if c:
        pl = c['places']
        return {'tenant': sr_slug(), 'title': c['title'], 'base': request.script_root,
                'places': [{'k': p['key'], 'name': p['name'], 'apt': p['apt'], 'color': p['color']} for p in pl],
                'pots': [p['key'] for p in pl], 'def': pl[0]['key'], 'all': c['title']}
    return {'tenant': '', 'title': 'Nộp & Chi', 'base': '',
            # Dec 17: one book per apartment; '3 căn chung (cũ)' = the old shared book (before DEP_SPLIT_DAY)
            'places': [{'k': k, 'name': n, 'apt': ST_APT[k], 'color': ST_COLORS.get(k, '#64748B')} for k, n, _ in ST_UNITS],
            'pots': [k for k, _, _ in DEPOSIT_POTS], 'def': 'hm', 'all': 'Tất cả sổ'}


ST_COLORS = {'tn': '#2563EB', 'hm': '#0D9488', 'hb': '#D97706', 'hbe': '#DB2777', 'hv': '#7C3AED', 'chung': '#94A3B8'}


def sr_bot_tokens_elsewhere(_xdb):
    """The "Chi tiêu" bot tokens of every OTHER sổ (the owner's + each sổ riêng's) — schema-qualified reads, so a sổ can
    never take over another sổ's bot (setting its webhook would move that bot's receipts into this sổ)."""
    here = _sr_schema()
    out = set()
    for sch in ['public'] + [c['schema'] for c in SO_RIENG.values()]:
        if sch == here:
            continue
        try:
            if _xdb.session.execute(text("SELECT to_regclass(:t)"), {'t': f'{sch}.moi_settings'}).scalar():
                v = _xdb.session.execute(text(f"SELECT value FROM {sch}.moi_settings WHERE key = 'zbot3_token'")).scalar()
                if v:
                    out.add(str(json.loads(v) if v.startswith('"') else v).strip())
        except Exception:
            _xdb.session.rollback()
    return out


def sr_run_in(slug, fn, *a):
    """Run a background job (its own app context) inside a sổ riêng — e.g. the day-1 bot report."""
    so_rieng_ready(slug)
    tok = _SR_CTX.set(slug)
    try:
        return fn(*a)
    finally:
        _SR_CTX.reset(tok)


# ── the DB connection follows the request's sổ ────────────────────────────────────────────────────────────────────────
def _sr_schema():
    c = sr_cfg()
    return c['schema'] if c else 'public'


def _sr_checkout(dbapi_conn, rec, _proxy):
    want = _sr_schema()
    if rec.info.get('hp_sp') == want:
        return
    cur = dbapi_conn.cursor()
    try:
        cur.execute(f'SET search_path TO {want}')    # a name from SO_RIENG only, never from the request
    finally:
        cur.close()
    dbapi_conn.commit()                              # kept even if the request's own transaction is rolled back
    rec.info['hp_sp'] = want


def _sr_listen():
    from core.models import db as _xdb
    try:
        with app.app_context():
            eng = _xdb.engine
            if eng.dialect.name == 'postgresql' and not _sr_event.contains(eng, 'checkout', _sr_checkout):
                _sr_event.listen(eng, 'checkout', _sr_checkout)
    except Exception as e:                           # no DB at import (e.g. a tool): the sổ riêng links just stay closed
        print(f'⚠️ sổ riêng: {e}')


_sr_listen()


@_sr_cm
def sr_use(slug):
    """Run a few statements in another sổ from inside a request (the owner's /api/so-rieng): the session is closed before
    and after, so the next connection is taken (and its search_path set) for the right sổ."""
    from core.models import db as _xdb
    _xdb.session.commit()
    _xdb.session.remove()
    tok = _SR_CTX.set(slug)
    try:
        yield _xdb
        _xdb.session.commit()
    except Exception:
        _xdb.session.rollback()
        raise
    finally:
        _xdb.session.remove()
        _SR_CTX.reset(tok)


# ── tables of a sổ riêng: made once per process, AFTER the owner's own (each _ensure keeps a once-per-process flag) ──
_SR_READY = set()
_SR_LOCK = _sr_th.Lock()


def so_rieng_ready(slug):
    global CHI_READY, _DEP_READY, ST_READY
    if slug in _SR_READY:
        return
    with _SR_LOCK:
        if slug in _SR_READY:
            return
        from core.models import db as _xdb
        with app.app_context():
            # 1) the owner's tables first, so a sổ riêng run can never be the one that sets these flags for public
            _moi_ensure(); _chi_ensure(_xdb); _dep_ensure(_xdb); _st_ensure(_xdb)
            _xdb.session.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SO_RIENG[slug]['schema']}"))
            _xdb.session.commit()
            _xdb.session.remove()
            tok = _SR_CTX.set(slug)
            try:
                CHI_READY = _DEP_READY = ST_READY = False
                _zbot_get(_xdb, 'hp_keys')               # moi_settings
                _chi_ensure(_xdb); _dep_ensure(_xdb); _st_ensure(_xdb)
            finally:
                CHI_READY = _DEP_READY = ST_READY = True
                _xdb.session.remove()
                _SR_CTX.reset(tok)
        _SR_READY.add(slug)


# ── /so/<slug>/… → the same app, inside that sổ ─────────────────────────────────────────────────────────────────────
class _SoRiengMW:
    def __init__(self, wsgi):
        self.wsgi = wsgi

    def __call__(self, environ, start_response):
        p = environ.get('PATH_INFO') or ''
        if not p.startswith('/so/'):
            return self.wsgi(environ, start_response)
        m = re.match(r'^/so/([a-z0-9-]{1,30})(/.*)?$', p)
        slug = m.group(1) if m else ''
        if slug not in SO_RIENG:
            start_response('404 Not Found', [('Content-Type', 'text/plain; charset=utf-8')])
            return ['Không có sổ này.'.encode()]
        rest = m.group(2)
        if rest is None:                                  # /so/thao → /so/thao/
            qs = environ.get('QUERY_STRING')
            start_response('301 Moved Permanently', [('Location', f'/so/{slug}/' + ('?' + qs if qs else ''))])
            return [b'']
        if rest == '/':
            rest = '/chi-tieu'
        if not rest.startswith(_SR_ALLOW) or rest.startswith(_SR_DENY):
            start_response('404 Not Found', [('Content-Type', 'text/plain; charset=utf-8')])
            return ['Trang này không có trong sổ riêng.'.encode()]
        try:
            so_rieng_ready(slug)
        except Exception as e:
            print(f'❌ sổ riêng {slug}: {e}')
            start_response('503 Service Unavailable', [('Content-Type', 'text/plain; charset=utf-8')])
            return ['Sổ chưa mở được — thử lại sau ít phút.'.encode()]
        environ['PATH_INFO'] = rest
        environ['SCRIPT_NAME'] = environ.get('SCRIPT_NAME', '') + f'/so/{slug}'
        _sr_release()                                     # a session still open from outside (tests) must not be reused
        tok = _SR_CTX.set(slug)
        try:
            # the whole body is built while the context is set, so nothing touches the DB after it is reset
            it = self.wsgi(environ, start_response)
            try:
                return list(it)
            finally:
                if hasattr(it, 'close'):
                    it.close()
        finally:
            _sr_release()                                 # nothing of this sổ's connection stays for the next request
            _SR_CTX.reset(tok)


app.wsgi_app = _SoRiengMW(app.wsgi_app)


def _sr_release():
    """Close the scoped session if an app context is already there (only in tests / tools: gunicorn has none between
    requests), so the next statement takes a connection — and its search_path — for the right sổ."""
    from flask import has_app_context
    if has_app_context():
        from core.models import db as _xdb
        try:
            _xdb.session.remove()
        except Exception:
            pass


def _sr_guard():
    """2nd lock (owner Dec 10, after a test showed a reused session wrote into the owner's book): a sổ riêng request checks
    the connection REALLY reads its schema before anything runs; if not → closed session, checked again, else refused."""
    c = sr_cfg()
    if not c:
        return None
    from core.models import db as _xdb
    for _ in range(2):
        try:
            sp = str(_xdb.session.execute(text('SHOW search_path')).scalar() or '').strip()
        except Exception:
            _xdb.session.rollback()
            sp = ''
        if sp == c['schema']:
            return None
        _xdb.session.remove()
    print(f'❌ sổ riêng {sr_slug()}: search_path = {sp!r} — refused')
    return jsonify({'success': False, 'error': 'Sổ chưa mở được — thử lại'}), 503


app.before_request_funcs.setdefault(None, []).insert(0, _sr_guard)     # before the PIN gate (it reads the DB too)


# ── the sổ riêng's own lock page (first PIN / forgotten PIN = a one-time link from the owner) ───────────────────────────
_SR_KHOA_HTML = """<!doctype html><html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="robots" content="noindex,nofollow">
<meta name="apple-mobile-web-app-capable" content="yes"><title>__TITLE__</title>
<style>*{box-sizing:border-box}body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#f4f4f3;
font:16px/1.4 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif;color:#111;padding:20px}
.b{background:#fff;border:1px solid #e6e6e4;border-radius:20px;padding:26px 22px;width:100%;max-width:360px;text-align:center}
h1{font-size:21px;margin:6px 0 4px}p{color:#6b7280;font-size:14.5px;margin:0 0 16px}
input{width:100%;font-size:26px;letter-spacing:8px;text-align:center;padding:12px;border:1.5px solid #d4d4d0;border-radius:14px;margin:6px 0}
input:focus{outline:none;border-color:#111}
button{width:100%;font:inherit;font-weight:700;padding:14px;border-radius:14px;border:0;background:#111;color:#fff;margin-top:8px;cursor:pointer}
button.l{background:none;color:#6b7280;font-weight:600;text-decoration:underline;padding:8px}button:disabled{opacity:.5}
.e{color:#dc2626;font-size:14.5px;min-height:20px;margin-top:8px}.hide{display:none}.ic{font-size:34px}.t{font-weight:800;color:#6b7280;font-size:13px}</style></head>
<body><div class="b"><div class="ic">🔒</div><div class="t">__TITLE__</div>
<div id="v1" class="hide"><h1>Nhập mã PIN</h1><p>Mở sổ trên máy này (chỉ cần một lần).</p>
<input id="pin" type="password" inputmode="numeric" pattern="[0-9]*" autocomplete="off" maxlength="8">
<button id="go">Mở sổ</button><div class="e" id="e1"></div>
<p style="margin-top:14px;font-size:13px">Quên mã PIN? Nhờ anh Lộc gửi lại link đặt mã mới.</p></div>
<div id="v2" class="hide"><h1>Đặt mã PIN của bạn</h1><p>Mã 4–8 chữ số, chỉ bạn biết. Mỗi máy nhập một lần.</p>
<input id="np" type="password" inputmode="numeric" pattern="[0-9]*" autocomplete="new-password" maxlength="8" placeholder="Mã PIN mới">
<input id="np2" type="password" inputmode="numeric" pattern="[0-9]*" autocomplete="new-password" maxlength="8" placeholder="Nhập lại">
<button id="set">Lưu mã và mở sổ</button><div class="e" id="e2"></div></div>
<div id="v0" class="hide"><h1>Sổ chưa có mã PIN</h1><p>Mở bằng link đặt mã mà anh Lộc gửi (link chỉ dùng được một lần).</p></div>
<div id="v3" class="hide"><h1>Máy này đã mở sổ</h1><button id="home">Vào sổ</button><button class="l" id="lk">Khóa lại máy này</button></div>
</div><script>
var S=__STATE__,BASE=__BASE__,NEXT=__NEXT__;
function $(i){return document.getElementById(i)}
function post(b){return fetch(BASE+'/api/khoa',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)}).then(function(r){return r.json()})}
function show(v){['v0','v1','v2','v3'].forEach(function(x){$(x).classList.toggle('hide',x!==v)})}
show(S.open?'v3':S.setup?'v2':S.pin?'v1':'v0');if(S.setup)$('np').focus();else if(S.pin&&!S.open)$('pin').focus();
$('go').onclick=function(){var b=this;b.disabled=true;$('e1').textContent='';post({action:'open',pin:$('pin').value}).then(function(j){
 if(j.success)location.replace(NEXT);else{$('e1').textContent=j.error||'Sai mã';b.disabled=false;$('pin').value='';$('pin').focus()}})
 .catch(function(){$('e1').textContent='Mất mạng — thử lại';b.disabled=false})};
$('pin').onkeydown=function(e){if(e.key==='Enter')$('go').click()};
$('set').onclick=function(){var b=this;if($('np').value!==$('np2').value){$('e2').textContent='Hai lần nhập không giống nhau';return}
 b.disabled=true;post({action:'setup',code:S.setup,pin:$('np').value}).then(function(j){
 if(j.success)location.replace(BASE+'/');else{$('e2').textContent=j.error||'Chưa lưu được';b.disabled=false}})};
$('home').onclick=function(){location.replace(NEXT)};
$('lk').onclick=function(){post({action:'lock'}).then(function(){location.replace(BASE+'/khoa')})};
</script></body></html>"""


def _sr_setup_ok(_xdb, code):
    st = _zbot_get(_xdb, 'sr_setup') or {}
    code = str(code or '')
    return bool(code and st.get('h') and float(st.get('until') or 0) > time.time()
                and secrets.compare_digest(_hl.sha256(code.encode()).hexdigest(), st['h']))


def sr_khoa_page():
    from core.models import db as _xdb
    base = request.script_root
    nxt = request.args.get('next') or ''
    nxt = nxt if nxt.startswith(base + '/') and not nxt.startswith('//') else base + '/'
    code = request.args.get('ma') or ''
    state = {'pin': bool(_zbot_get(_xdb, 'chi_pin')), 'open': hp_key_ok(_xdb),
             'setup': code if _sr_setup_ok(_xdb, code) else ''}
    if state['open'] and request.args.get('next') and not state['setup']:
        return redirect(nxt)
    html = (_SR_KHOA_HTML.replace('__TITLE__', str(_sr_esc(sr_cfg()['title']))).replace('__STATE__', json.dumps(state))
            .replace('__BASE__', json.dumps(base)).replace('__NEXT__', json.dumps(nxt)))
    resp = app.response_class(html, mimetype='text/html')
    resp.headers['Cache-Control'] = 'no-store'
    resp.headers['Referrer-Policy'] = 'no-referrer'         # the one-time code is in the address
    return resp


def sr_khoa_api():
    from core.models import db as _xdb
    d = request.get_json(silent=True) or {}
    act = d.get('action')
    if act == 'open':
        err = chi_pin_check(_xdb, d.get('pin'))
        if err and 'Chưa đặt mã PIN' in err:
            err = 'Sổ chưa có mã PIN — mở bằng link đặt mã của anh Lộc'
        return jsonify({'success': False, 'error': err}) if err else _hp_grant(_xdb, jsonify({'success': True}))
    if act == 'setup':
        pin = re.sub(r'\D', '', str(d.get('pin') or ''))
        if not 4 <= len(pin) <= 8:
            return jsonify({'success': False, 'error': 'Mã PIN gồm 4 đến 8 chữ số'})
        if not _sr_setup_ok(_xdb, d.get('code')):
            return jsonify({'success': False, 'error': 'Link đặt mã đã dùng hoặc hết hạn — nhờ anh Lộc gửi link mới'})
        salt = secrets.token_hex(16)
        _zbot_put(_xdb, 'sr_setup', {})                 # one use
        _zbot_put(_xdb, 'chi_pin', {'s': salt, 'h': _chi_pin_hash(pin, salt)})
        _zbot_put(_xdb, 'chi_pin_fail', {})
        _zbot_put(_xdb, 'hp_keys', [])                  # a new PIN = every other device asks it again
        _zbot_put(_xdb, 'chi_priv_keys', [])
        _hp_cache_reset()
        return _hp_grant(_xdb, jsonify({'success': True}))
    if act == 'lock':
        if hp_key_ok(_xdb):
            mine = _hl.sha256((request.cookies.get(_hp_ck()[0]) or '').encode()).hexdigest()
            _zbot_put(_xdb, 'hp_keys', [k for k in (_zbot_get(_xdb, 'hp_keys', []) or []) if isinstance(k, dict) and k.get('h') != mine])
            _hp_cache_reset()
        resp = jsonify({'success': True})
        resp.delete_cookie(_hp_ck()[0], path=_hp_ck()[1])
        return resp
    return jsonify({'success': False, 'error': 'Không rõ việc cần làm'})


# ── the owner's side: is the sổ set up, and the one-time link to set chị Thảo's PIN (also = "quên mã") ────────────────────
@app.route('/api/so-rieng', methods=['GET', 'POST'])
def so_rieng_api():
    """GET → each sổ riêng: link, PIN set?, devices, how many rows. POST {slug, action: 'link'} → a one-time link (7 days)
    that lets its user set a NEW PIN (every device then asks the new PIN). Owner only (behind the owner's PIN lock)."""
    if sr_slug():
        return jsonify({'success': False}), 404
    host = request.host_url.rstrip('/')
    if request.method == 'POST':
        d = request.get_json(silent=True) or {}
        slug = d.get('slug')
        if slug not in SO_RIENG or d.get('action') != 'link':
            return jsonify({'success': False, 'error': 'Không rõ sổ'}), 400
        so_rieng_ready(slug)
        code = secrets.token_urlsafe(18)
        with sr_use(slug) as _xdb:
            _zbot_put(_xdb, 'sr_setup', {'h': _hl.sha256(code.encode()).hexdigest(), 'until': time.time() + 7 * 86400})
        return jsonify({'success': True, 'link': f'{host}/so/{slug}/khoa?ma={code}', 'days': 7})
    out = []
    for slug, c in SO_RIENG.items():
        so_rieng_ready(slug)
        with sr_use(slug) as _xdb:
            n = {t: int(_xdb.session.execute(text(f'SELECT COUNT(*) FROM {t}')).scalar() or 0)
                 for t in ('chi_receipts', 'cash_deposits')}
            st = _zbot_get(_xdb, 'sr_setup') or {}
            out.append({'slug': slug, 'title': c['title'], 'who': c['who'], 'link': f'{host}/so/{slug}/',
                        'pin': bool(_zbot_get(_xdb, 'chi_pin')), 'devices': len(_zbot_get(_xdb, 'hp_keys', []) or []),
                        'setup_open': float(st.get('until') or 0) > time.time(), 'rows': n})
    return jsonify({'success': True, 'books': out})
