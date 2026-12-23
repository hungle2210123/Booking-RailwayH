# p20_khoa — 🔒 Khóa web quản lý bằng mã PIN (owner, Dec 5 2026: "làm sao để những phần này [trang Điểm danh] không thể nào
# truy cập được vào hệ thống web quản lý của tôi" → chose "Khóa web bằng mã PIN" + "Dùng lại PIN Riêng tôi").
# Until then the hotel app had NO login: anyone who knew the address (now inside the Điểm danh link) saw every guest.
#  · Every page / API is LOCKED unless the browser holds a device key (cookie `hp_key`, 5 years; only its sha256 is kept in
#    moi_settings `hp_keys`, last 40 devices). The key is given at /khoa for the PIN of 🔒 Riêng tôi (p18 `chi_pin`, same
#    5 wrong → 15 min rule, same "Quên mã" → 6-digit code to the owner's Zalo).
#  · OPEN (machines and shared links, each with its own secret where it matters): Chrome extension /api/ext/*, the 3 Zalo
#    bot hooks, Gmail → /api/mail-hook/<secret>, iPhone calendar /cal/<secret>, cleaners' /don-phong/<secret>, shared
#    Nộp & Chi /chi/xem/<secret> (+ its 3 APIs only with that secret), Điểm danh /diem-danh/<secret> + /api/dd/*, PC tool
#    downloads + /api/tools/version, /chay-ngay (morning task page), /health, /static.
#  · Only on Railway (local runs, tests and the preview stay open). Emergency switch: Railway variable HP_LOCK=0 → off.
#  · Locked requests are noted (path + time, `hp_denied`, last 40) so a blocked automation shows up.
import hashlib as _hl
from urllib.parse import quote as _q

HP_OPEN_PREFIX = ('/static/', '/api/ext/', '/zalo-bot', '/api/mail-hook/', '/cal/', '/don-phong/', '/chi/xem/',
                  '/diem-danh/', '/api/dd/', '/nop-bai/', '/api/nb/', '/khoa', '/api/khoa')
HP_OPEN_EXACT = {'/health', '/dd-icon.png', '/extension.zip', '/bo-cong-cu.zip', '/dien-ten-sdt.zip',
                 '/tu-dong-dang-nhap.user.js', '/api/tools/version', '/chay-ngay', '/tin-nhanh.webmanifest',
                 '/favicon.ico', '/robots.txt'}
HP_SHARE = ('/api/chi/list', '/api/chi/nop', '/api/chi/img/')      # the shared Nộp & Chi page, with ITS secret only
_HP_CACHE = {}                 # per sổ ('' = the owner's app, else a p23 sổ riêng): {'at', 'keys'}
_HP_DENIED_AT = {}


def _hp_lock_on():
    if app.config.get('HP_LOCK_FORCE') is not None:
        return bool(app.config['HP_LOCK_FORCE'])
    return bool(is_railway) and os.getenv('HP_LOCK', '1') != '0'


def _hp_open_path(p):
    return p in HP_OPEN_EXACT or p.startswith(HP_OPEN_PREFIX)


def _hp_ck():
    """The device-key cookie: the owner's `hp_key` on /, a p23 sổ riêng's own `hpk_<slug>` only on /so/<slug> — never
    the same cookie, so opening chị Thảo's sổ can never touch the owner's key (or the other way round)."""
    s = sr_slug() if 'sr_slug' in globals() else None
    return (f'hpk_{s}', f'/so/{s}') if s else ('hp_key', '/')


def _hp_cache():
    return _HP_CACHE.setdefault((sr_slug() if 'sr_slug' in globals() else None) or '', {'at': 0.0, 'keys': set()})


def _hp_cache_reset():
    _hp_cache()['at'] = 0


def _hp_keys(_xdb, fresh=False):
    c = _hp_cache()
    if fresh or time.time() - c['at'] > 30:
        c['keys'] = {k.get('h') for k in (_zbot_get(_xdb, 'hp_keys', []) or []) if isinstance(k, dict)}
        c['at'] = time.time()
    return c['keys']


def hp_key_ok(_xdb):
    tok = request.cookies.get(_hp_ck()[0]) or ''
    if not tok:
        return False
    h = _hl.sha256(tok.encode()).hexdigest()
    return h in _hp_keys(_xdb) or h in _hp_keys(_xdb, fresh=True)   # a key just given by another worker


def _hp_grant(_xdb, resp):
    tok = secrets.token_urlsafe(32)
    keys = [k for k in (_zbot_get(_xdb, 'hp_keys', []) or []) if isinstance(k, dict)]
    ua = request.headers.get('User-Agent', '')
    dev = ('iPhone' if 'iPhone' in ua else 'iPad' if 'iPad' in ua else 'Android' if 'Android' in ua
           else 'Mac' if 'Macintosh' in ua else 'Windows' if 'Windows' in ua else 'máy khác')
    keys.append({'h': _hl.sha256(tok.encode()).hexdigest(), 'at': _vn_now().strftime('%d/%m/%Y %H:%M'), 'dev': dev})
    _zbot_put(_xdb, 'hp_keys', keys[-40:])
    _hp_cache_reset()
    name, path = _hp_ck()
    resp.set_cookie(name, tok, max_age=5 * 365 * 86400, httponly=True, samesite='Lax', path=path,
                    secure=request.is_secure or request.headers.get('X-Forwarded-Proto', '') == 'https')
    return resp


def _hp_note_denied(_xdb, p):
    if app.config.get('HP_LOCK_FORCE') is not None:  # the tests' own 401s are not real visitors
        return
    now = time.time()
    if now - _HP_DENIED_AT.get(p, 0) < 600:          # one note per path per 10 minutes and worker
        return
    _HP_DENIED_AT[p] = now
    try:
        lst = list(_zbot_get(_xdb, 'hp_denied', []) or [])
        lst.append({'p': p[:120], 'm': request.method, 'at': _vn_now().strftime('%d/%m %H:%M'),
                    'ua': request.headers.get('User-Agent', '')[:60]})
        _zbot_put(_xdb, 'hp_denied', lst[-40:])
    except Exception:
        pass


def _hp_safe_next(n):
    n = str(n or '').strip()
    return n if n.startswith('/') and not n.startswith('//') and not n.startswith('/khoa') else '/'


@app.before_request
def _hp_gate():
    if not _hp_lock_on() or request.method == 'OPTIONS':
        return None
    p = request.path
    if _hp_open_path(p):
        return None
    from core.models import db as _xdb
    try:
        if p.startswith(HP_SHARE) and request.args.get('t') and _chi_share_ok(_xdb, request.args.get('t')):
            return None
        if hp_key_ok(_xdb):
            return None
    except Exception as e:                            # DB down: stay locked, say why
        _xdb.session.rollback()
        print(f'⚠️ hp gate: {e}')
    _hp_note_denied(_xdb, p)
    if p.startswith('/api/') or request.method not in ('GET', 'HEAD'):
        r = jsonify({'success': False, 'locked': True, 'error': 'Cần mã PIN — tải lại trang để mở khóa'})
        r.headers['X-HP-Locked'] = '1'
        return r, 401
    base = request.script_root                       # '' or a p23 sổ riêng's /so/<slug>
    nxt = base + request.full_path.rstrip('?')
    return redirect(base + '/khoa' + ('' if nxt in (base + '/', base) else '?next=' + _q(nxt, safe='')))


# Pages opened BEFORE the lock (or whose key was removed) keep calling APIs → 401 → this tiny script sends them to /khoa.
_HP_FETCH_JS = ("<script>(function(){var f=window.fetch;if(!f||f._hp)return;window.fetch=function(){return f.apply(this,arguments)"
                ".then(function(r){if(r.status===401&&r.headers.get('X-HP-Locked')){location.href='/khoa?next='+"
                "encodeURIComponent(location.pathname+location.search);}return r;});};window.fetch._hp=1;})();</script>")


@app.after_request
def _hp_inject(resp):
    try:
        if (_hp_lock_on() and resp.status_code == 200 and (resp.mimetype or '') == 'text/html'
                and not _hp_open_path(request.path) and not resp.direct_passthrough):
            body = resp.get_data(as_text=True)
            if '</head>' in body and '_hp)return' not in body:
                js = _HP_FETCH_JS.replace("'/khoa?next='", json.dumps(request.script_root + '/khoa?next=').replace('"', "'"))
                resp.set_data(body.replace('</head>', js + '</head>', 1))
    except Exception:
        pass
    return resp


_KHOA_HTML = """<!doctype html><html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="robots" content="noindex,nofollow">
<meta name="apple-mobile-web-app-capable" content="yes"><title>Cần mã PIN</title>
<style>*{box-sizing:border-box}body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#f4f4f3;
font:16px/1.4 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif;color:#111;padding:20px}
.b{background:#fff;border:1px solid #e6e6e4;border-radius:20px;padding:26px 22px;width:100%;max-width:360px;text-align:center}
h1{font-size:21px;margin:6px 0 4px}p{color:#6b7280;font-size:14.5px;margin:0 0 16px}
input{width:100%;font-size:26px;letter-spacing:8px;text-align:center;padding:12px;border:1.5px solid #d4d4d0;border-radius:14px;margin:6px 0}
input:focus{outline:none;border-color:#111}input.s{font-size:17px;letter-spacing:2px}
button{width:100%;font:inherit;font-weight:700;padding:14px;border-radius:14px;border:0;background:#111;color:#fff;margin-top:8px;cursor:pointer}
button.l{background:none;color:#6b7280;font-weight:600;text-decoration:underline;padding:8px}button:disabled{opacity:.5}
.e{color:#dc2626;font-size:14.5px;min-height:20px;margin-top:8px}.ok{color:#15803d}.hide{display:none}.ic{font-size:34px}</style></head>
<body><div class="b"><div class="ic">🔒</div>
<div id="v1"><h1>Cần mã PIN</h1><p>Nhập mã PIN để mở trên máy này (chỉ cần một lần).</p>
<input id="pin" type="password" inputmode="numeric" pattern="[0-9]*" autocomplete="off" maxlength="8" autofocus>
<button id="go">Mở khóa</button><div class="e" id="e1"></div><button class="l" id="fg">Quên mã PIN?</button></div>
<div id="v2" class="hide"><h1>Đặt lại mã PIN</h1><p>Mã 6 số vừa gửi qua Zalo (bot đặt phòng). Dùng trong 10 phút.</p>
<input id="code" class="s" inputmode="numeric" pattern="[0-9]*" autocomplete="one-time-code" maxlength="6" placeholder="Mã Zalo">
<input id="np" class="s" type="password" inputmode="numeric" pattern="[0-9]*" maxlength="8" placeholder="Mã PIN mới (4–8 số)">
<button id="rs">Đổi mã và mở khóa</button><div class="e" id="e2"></div><button class="l" id="bk">Quay lại</button></div>
<div id="v3" class="hide"><h1>Máy này đã mở khóa</h1><p id="n3"></p><button id="home">Vào trang quản lý</button>
<button class="l" id="lk">Khóa lại máy này</button><button class="l" id="lo">Khóa tất cả máy khác</button><div class="e ok" id="e3"></div></div>
</div><script>
var NEXT=__NEXT__,OPEN=__OPEN__;
function $(i){return document.getElementById(i)}
function post(b){return fetch('/api/khoa',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)}).then(function(r){return r.json()})}
function show(v){['v1','v2','v3'].forEach(function(x){$(x).classList.toggle('hide',x!==v)})}
if(OPEN){show('v3');$('n3').textContent=OPEN}
$('go').onclick=function(){var b=this;b.disabled=true;$('e1').textContent='';post({action:'open',pin:$('pin').value}).then(function(j){
 if(j.success)location.replace(NEXT);else{$('e1').textContent=j.error||'Sai mã';b.disabled=false;$('pin').value='';$('pin').focus()}})
 .catch(function(){$('e1').textContent='Mất mạng — thử lại';b.disabled=false})};
$('pin').onkeydown=function(e){if(e.key==='Enter')$('go').click()};
$('fg').onclick=function(){if(!confirm('Gửi mã đặt lại PIN qua Zalo?'))return;post({action:'forgot'}).then(function(){show('v2');$('code').focus()})};
$('bk').onclick=function(){show('v1')};
$('rs').onclick=function(){var b=this;b.disabled=true;post({action:'reset',code:$('code').value,pin:$('np').value}).then(function(j){
 if(j.success)location.replace(NEXT);else{$('e2').textContent=j.error||'Không đổi được';b.disabled=false}})};
$('home').onclick=function(){location.replace(NEXT)};
$('lk').onclick=function(){post({action:'lock'}).then(function(){location.replace('/khoa')})};
$('lo').onclick=function(){if(!confirm('Mọi máy khác (điện thoại, máy tính) sẽ phải nhập lại mã PIN. Tiếp tục?'))return;
 post({action:'lock_others'}).then(function(j){$('e3').textContent=j.success?'✓ Đã khóa '+j.n+' máy khác':(j.error||'Lỗi')})};
</script></body></html>"""


@app.route('/khoa')
def hp_khoa_page():
    from core.models import db as _xdb
    if sr_cfg():                                     # a p23 sổ riêng has its own lock page (its own PIN, set by link)
        return sr_khoa_page()
    _moi_ensure()
    nxt = _hp_safe_next(request.args.get('next'))
    opened = ''
    if hp_key_ok(_xdb):
        if request.args.get('next'):
            return redirect(nxt)
        opened = f"Đang có {len(_hp_keys(_xdb, fresh=True))} máy được mở khóa."
    html = _KHOA_HTML.replace('__NEXT__', json.dumps(nxt)).replace('__OPEN__', json.dumps(opened))
    resp = app.response_class(html, mimetype='text/html')
    resp.headers['Cache-Control'] = 'no-store'
    return resp


@app.route('/api/khoa', methods=['POST'])
def hp_khoa_api():
    """{action: open (pin) | forgot | reset (code, pin) | lock | lock_others}."""
    from core.models import db as _xdb
    if sr_cfg():
        return sr_khoa_api()
    _moi_ensure()
    d = request.get_json(silent=True) or {}
    act = d.get('action')
    if act == 'open':
        err = chi_pin_check(_xdb, d.get('pin'))
        return jsonify({'success': False, 'error': err}) if err else _hp_grant(_xdb, jsonify({'success': True}))
    if act == 'forgot':
        rs = _zbot_get(_xdb, 'chi_pin_reset') or {}
        if float(rs.get('until') or 0) - 600 + 60 > time.time():      # one code a minute at most (no Zalo spam)
            return jsonify({'success': True})
        code = f'{secrets.randbelow(10 ** 6):06d}'
        _zbot_put(_xdb, 'chi_pin_reset', {'h': _hl.sha256(code.encode()).hexdigest(), 'until': time.time() + 600, 'n': 0})
        mail_notify(_xdb, f'🔒 Mã đặt lại PIN web quản lý (cũng là PIN "Riêng tôi"): {code}\n'
                          f'Dùng trong 10 phút. Không phải bạn bấm "Quên mã PIN"? Bỏ qua tin này.')
        return jsonify({'success': True})
    if act == 'reset':
        pin = re.sub(r'\D', '', str(d.get('pin') or ''))
        if not 4 <= len(pin) <= 8:
            return jsonify({'success': False, 'error': 'Mã PIN gồm 4 đến 8 chữ số'})
        rs = _zbot_get(_xdb, 'chi_pin_reset') or {}
        code = re.sub(r'\D', '', str(d.get('code') or ''))
        if not rs or float(rs.get('until') or 0) < time.time() or int(rs.get('n') or 0) >= 5:
            return jsonify({'success': False, 'error': 'Mã hết hạn — bấm "Quên mã PIN" lại'})
        if not secrets.compare_digest(_hl.sha256(code.encode()).hexdigest(), rs['h']):
            rs['n'] = int(rs.get('n') or 0) + 1
            _zbot_put(_xdb, 'chi_pin_reset', rs)
            return jsonify({'success': False, 'error': 'Sai mã Zalo'})
        _zbot_put(_xdb, 'chi_pin_reset', {})
        salt = secrets.token_hex(16)
        _zbot_put(_xdb, 'chi_pin', {'s': salt, 'h': _chi_pin_hash(pin, salt)})
        _zbot_put(_xdb, 'chi_pin_fail', {})
        _zbot_put(_xdb, 'chi_priv_keys', [])           # same as p18's reset: Riêng tôi asks the new PIN everywhere
        return _hp_grant(_xdb, jsonify({'success': True}))
    if act in ('lock', 'lock_others'):
        if not hp_key_ok(_xdb):
            return jsonify({'success': False, 'error': 'Máy này chưa mở khóa'})
        mine = _hl.sha256((request.cookies.get('hp_key') or '').encode()).hexdigest()
        keys = [k for k in (_zbot_get(_xdb, 'hp_keys', []) or []) if isinstance(k, dict)]
        keep = [k for k in keys if (k.get('h') == mine) == (act == 'lock_others')]
        _zbot_put(_xdb, 'hp_keys', keep)
        _hp_cache_reset()
        resp = jsonify({'success': True, 'n': len(keys) - len(keep)})
        if act == 'lock':
            resp.delete_cookie('hp_key')
        return resp
    return jsonify({'success': False, 'error': 'Không rõ việc cần làm'})
