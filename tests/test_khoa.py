"""🔒 Khóa web quản lý bằng mã PIN (p20, owner Dec 5 2026): the hotel pages / APIs need a device key given for the
'Riêng tôi' PIN; machines (extension, Zalo bots, Gmail, calendar, tools) and the shared links keep working.
The real PIN is never typed here — chi_pin_check is stubbed (a wrong real PIN would count toward the 15-min lock)."""
import pytest


@pytest.fixture()
def locked(app, app_module):
    app.config['HP_LOCK_FORCE'] = True
    real = app_module.chi_pin_check
    app_module.chi_pin_check = lambda _db, pin: None if str(pin) == '2468' else 'Sai mã PIN (còn 4 lần)'
    yield app_module
    app_module.chi_pin_check = real
    app.config.pop('HP_LOCK_FORCE', None)


def test_hotel_locked_machines_open(client, db, locked):
    A = locked
    # hotel pages → the PIN page, hotel APIs → 401 (+ header the page script reacts to)
    r = client.get('/moi')
    assert r.status_code == 302 and r.headers['Location'].startswith('/khoa?next=%2Fmoi')
    assert client.get('/').headers['Location'] == '/khoa'
    for url in ('/api/moi/data', '/api/dashboard/overview', '/api/templates', '/api/chi/list'):
        r = client.get(url)
        assert r.status_code == 401 and r.headers.get('X-HP-Locked') == '1', url
    assert client.post('/api/pay/collect', json={}).status_code == 401
    # machines + shared links: never asked for the PIN
    assert client.get('/health').status_code == 200
    assert client.get('/khoa').status_code == 200
    assert client.get('/api/tools/version').status_code == 200
    assert client.get('/chay-ngay').status_code == 200
    for url in ('/api/ext/ping', '/cal/sai.ics', '/don-phong/sai.txt', '/chi/xem/sai', '/diem-danh/sai', '/api/dd/data?t=sai'):
        assert client.get(url).status_code != 401 and '/khoa' not in client.get(url).headers.get('Location', ''), url
    for url in ('/zalo-bot/hook', '/zalo-bot2/hook', '/zalo-bot3/hook', '/api/mail-hook/sai'):
        assert client.post(url, json={}).status_code != 401, url
    A._dd_ensure(db)
    tok = db.session.execute(A.text("SELECT token FROM dd_books WHERE NOT archived ORDER BY id LIMIT 1")).scalar()
    if tok:
        assert client.get(f'/diem-danh/{tok}').status_code == 200
    assert client.get('/so-diem-danh').headers['Location'].startswith('/khoa')         # the owner's list of books: locked
    assert client.post('/api/sodd', json={'action': 'list'}).status_code == 401
    assert client.get('/so-mua-do').headers['Location'].startswith('/khoa')           # 🛒 Sổ mua đồ: owner only
    assert client.get('/api/somua').status_code == 401 and client.get('/api/somua/pic/x').status_code == 401
    assert client.get('/so-tien').headers['Location'].startswith('/khoa')             # 💼 Lãi lỗ & chia tiền: owner only
    assert client.get('/api/sotien').status_code == 401
    # the shared Nộp & Chi page: its 3 APIs with ITS secret only
    share = str(A._zbot_get(db, 'chi_share') or '')
    if share:
        assert client.get(f'/api/chi/list?t={share}').status_code == 200
        assert client.get('/api/chi/list?t=sai').status_code == 401


def test_pin_gives_this_device_a_key(client, db, locked):
    A = locked
    r = client.post('/api/khoa', json={'action': 'open', 'pin': '1111'}).get_json()
    assert not r['success'] and 'Sai' in r['error']
    assert client.get('/api/moi/data').status_code == 401
    r = client.post('/api/khoa', json={'action': 'open', 'pin': '2468'})
    assert r.get_json()['success'] and 'hp_key=' in r.headers.get('Set-Cookie', '') and 'HttpOnly' in r.headers['Set-Cookie']
    try:
        assert client.get('/api/moi/data').status_code == 200
        html = client.get('/moi').get_data(as_text=True)
        assert "r.headers.get('X-HP-Locked')" in html                       # pages opened earlier find /khoa by themselves
        assert client.get('/khoa?next=%2Fmay-tinh').headers['Location'] == '/may-tinh'
        assert client.get('/khoa?next=%2F%2Fevil.com').headers['Location'] == '/'   # never leaves the site
        # another browser (no cookie) is still locked
        other = A.app.test_client()
        assert other.get('/api/moi/data').status_code == 401
        assert not other.post('/api/khoa', json={'action': 'lock_others'}).get_json()['success']
    finally:
        assert client.post('/api/khoa', json={'action': 'lock'}).get_json()['success']   # removes this test key
    assert client.get('/api/moi/data').status_code == 401


def test_lock_is_off_locally_and_by_switch(client, app, app_module, monkeypatch):
    """Local runs / tests / preview are never locked; on Railway HP_LOCK=0 is the emergency switch."""
    assert app.config.get('HP_LOCK_FORCE') is None
    monkeypatch.setattr(app_module, 'is_railway', False)
    assert client.get('/api/moi/data').status_code == 200
    monkeypatch.setattr(app_module, 'is_railway', True)
    monkeypatch.setenv('HP_LOCK', '0')
    assert not app_module._hp_lock_on()
    monkeypatch.setenv('HP_LOCK', '1')
    assert app_module._hp_lock_on()


def test_extension_reset_keeps_the_pin_key():
    """Owner Dec 6 ("mỗi lần vào đều phải nhập pin à bất tiện"): the extension's sign-out fix clears ALL website data of
    its Chrome profile — it must keep the hotel web's own data (the hp_key device cookie), or that PC asks for the PIN again."""
    import pathlib, re, json
    root = pathlib.Path(__file__).resolve().parents[1] / 'chrome_extension'
    js = (root / 'background.js').read_text(encoding='utf-8')
    body = js[js.index('async function cookieReset()'):js.index("chrome.alarms.onAlarm.addListener")]
    assert 'excludeOrigins: keep' in body and 'new URL((await settings()).server).origin' in body
    ver = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))['version']
    assert re.search(r"const BG_VER = '" + re.escape(ver) + "'", js)
