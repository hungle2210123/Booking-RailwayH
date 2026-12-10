"""👩 Sổ riêng (p23, owner Dec 10 2026: "một phần riêng biệt chỉ có một căn của chị Thảo … tách biệt hoàn toàn với 3 căn
hiện tại … link khác tách biệt … tất cả tính năng giao diện đều phải y chang"): /so/<slug>/ = the same Nộp & Chi on its
own Postgres schema, own PIN, own cookie; nothing else of the hotel app is reachable there.
These tests use a THROWAWAY sổ `zztest` (schema so_zztest, dropped after) — never chị Thảo's real sổ / PIN."""
import re
import pytest

SLUG, SCHEMA = 'zztest', 'so_zztest'


@pytest.fixture()
def sr(app, app_module, db):
    A = app_module
    A.SO_RIENG[SLUG] = {'schema': SCHEMA, 'title': 'Sổ ZZ TEST', 'who': 'ZZ',
                        'places': [{'key': 'zz', 'name': 'Căn ZZ', 'sub': 'test', 'apt': 'Căn ZZ', 'color': '#2563EB'}],
                        'people': {'me': 'ZZ', 'ti': 'Người góp'}, 'pct': {'zz': 100}}
    A._SR_READY.discard(SLUG)
    yield A
    A.SO_RIENG.pop(SLUG, None)
    A._SR_READY.discard(SLUG)
    A._HP_CACHE.pop(SLUG, None)
    db.session.remove()
    db.session.execute(A.text(f'DROP SCHEMA IF EXISTS {SCHEMA} CASCADE'))
    db.session.commit()


def test_routes_and_blocked_pages(client, sr):
    assert client.get(f'/so/{SLUG}').status_code == 301
    r = client.get(f'/so/{SLUG}/')
    h = r.get_data(as_text=True)
    assert r.status_code == 200 and 'Sổ ZZ TEST' in h and '"tenant": "zztest"' in h and f'"base": "/so/{SLUG}"' in h
    assert 'title="Sổ riêng của chị Thảo"' not in h and 'aria-label="Về trang chính"' not in h      # no way back into the owner's app
    # nothing of the hotel app through a sổ riêng link
    for p in ('/moi', '/may-tinh', '/api/moi/data', '/api/chi/bot', '/api/so-rieng', '/so-tien', '/api/dashboard/overview',
              '/api/templates', '/journey', '/tin-nhanh'):
        assert client.get(f'/so/{SLUG}{p}').status_code == 404, p
    assert client.get('/so/khong-co/').status_code == 404
    j = client.get(f'/so/{SLUG}/api/sotien').get_json()
    assert j['success'] and list(j['data']) == ['zz'] and j['people']['me'] == 'ZZ' and j['data']['zz']['pct_me'] == 100
    d = client.get(f'/so/{SLUG}/api/moi/deposits').get_json()
    assert [p['key'] for p in d['pots']] == ['zz'] and d['transfer_months'] == {}     # no guests' transfers from bookings
    assert client.get(f'/so/{SLUG}/api/chi/list?month=all').get_json()['apts'] == ['Căn ZZ']


@pytest.mark.db_write
def test_data_never_crosses(client, sr, db):
    """A row written in the sổ riêng is only there; the owner's rows never show in it; the owner's pots / places unchanged."""
    owner_before = {r['id']: r['note'] for r in client.get('/api/chi/list?month=all').get_json()['items']}
    owner_dep = client.get('/api/moi/deposits').get_json()['all_rows']
    r = client.post(f'/so/{SLUG}/api/chi/add', data={'amount': '1234567', 'what': 'ZZ TEST so rieng', 'kind': 'chi', 'book': 'ps',
                                                      'apt': 'Căn ZZ', 'cat': 'Vật tư & thiết bị'})
    assert r.get_json()['success'], r.get_json()
    assert client.post(f'/so/{SLUG}/api/moi/deposits', json={'pot': 'zz', 'amount': 7654321, 'note': 'ZZ TEST nop'}).get_json()['success']
    assert not client.post('/api/moi/deposits', json={'pot': 'zz', 'amount': 1}).get_json()['success']   # the owner has no pot zz
    mine = client.get(f'/so/{SLUG}/api/chi/list?month=all').get_json()['items']
    assert [x['note'] for x in mine] == ['ZZ TEST so rieng'] and mine[0]['place'] == 'zz'
    assert mine[0]['mt'] == 'von'                      # a new place being set up: vật tư = vốn (paid back first)
    owner_after = client.get('/api/chi/list?month=all').get_json()['items']
    assert not any('ZZ TEST so rieng' in (x['note'] or '') for x in owner_after)
    assert {x['id'] for x in owner_after} == set(owner_before)
    assert client.get('/api/moi/deposits').get_json()['all_rows'] == owner_dep
    sot = client.get(f'/so/{SLUG}/api/sotien').get_json()['data']['zz']
    assert sum(m['nop'] for m in sot['months']) == 7654321 and sot['von'] == 1234567
    assert 'zz' not in client.get('/api/sotien').get_json()['data']
    # the rows really live in the other schema
    assert db.session.execute(sr.text(f"SELECT COUNT(*) FROM {SCHEMA}.chi_receipts")).scalar() == 1
    assert db.session.execute(sr.text("SELECT COUNT(*) FROM public.chi_receipts WHERE note = 'ZZ TEST so rieng'")).scalar() == 0
    # back to the owner's request: the connection's search_path is public again
    assert db.session.execute(sr.text('SHOW search_path')).scalar().strip().startswith('public')


@pytest.mark.db_write
def test_own_lock_own_cookie(client, sr, app, db):
    """Locked: the sổ asks ITS PIN; a one-time link from the owner sets it; its cookie is hpk_<slug> on /so/<slug> only —
    the owner's key never opens it and its key never opens the owner's app."""
    app.config['HP_LOCK_FORCE'] = True
    try:
        r = client.get(f'/so/{SLUG}/')
        assert r.status_code == 302 and r.headers['Location'].startswith(f'/so/{SLUG}/khoa')
        assert client.get(f'/so/{SLUG}/api/chi/list').status_code == 401
        page = client.get(f'/so/{SLUG}/khoa').get_data(as_text=True)
        assert 'Sổ chưa có mã PIN' in page and '"pin": false' in page
        assert not client.post(f'/so/{SLUG}/api/khoa', json={'action': 'setup', 'code': 'sai', 'pin': '1357'}).get_json()['success']
        # the owner (his own lock off for this call) makes the one-time link
        app.config['HP_LOCK_FORCE'] = False
        link = client.post('/api/so-rieng', json={'slug': SLUG, 'action': 'link'}).get_json()['link']
        app.config['HP_LOCK_FORCE'] = True
        code = re.search(r'ma=([\w-]+)', link).group(1)
        assert '"setup": "' + code in client.get(f'/so/{SLUG}/khoa?ma={code}').get_data(as_text=True)
        r = client.post(f'/so/{SLUG}/api/khoa', json={'action': 'setup', 'code': code, 'pin': '1357'})
        assert r.get_json()['success']
        ck = r.headers.get('Set-Cookie', '')
        assert ck.startswith(f'hpk_{SLUG}=') and f'Path=/so/{SLUG}' in ck
        assert client.get(f'/so/{SLUG}/').status_code == 200                           # open on this device
        assert client.get(f'/so/{SLUG}/api/chi/list').status_code == 200
        assert client.get('/moi').status_code == 302                                   # the owner's app: still locked
        assert client.get('/api/chi/list').status_code == 401
        # the link works once
        assert not client.post(f'/so/{SLUG}/api/khoa', json={'action': 'setup', 'code': code, 'pin': '2468'}).get_json()['success']
        # its PIN lives in its schema, not in the owner's
        assert db.session.execute(sr.text(f"SELECT COUNT(*) FROM {SCHEMA}.moi_settings WHERE key = 'chi_pin'")).scalar() == 1
        # lock this device → asks again
        client.post(f'/so/{SLUG}/api/khoa', json={'action': 'lock'})
        client.delete_cookie(f'hpk_{SLUG}', path=f'/so/{SLUG}')
        assert client.get(f'/so/{SLUG}/').status_code == 302
        assert client.post(f'/so/{SLUG}/api/khoa', json={'action': 'open', 'pin': '1357'}).get_json()['success']
    finally:
        app.config.pop('HP_LOCK_FORCE', None)


def test_page_scripts_parse(client, sr):
    import shutil, subprocess, tempfile, os
    node = shutil.which('node')
    if not node:
        pytest.skip('node not installed')
    for url in (f'/so/{SLUG}/', '/chi-tieu'):
        html = client.get(url).get_data(as_text=True)
        for i, js in enumerate(re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', html, re.S)):
            with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as f:
                f.write(js)
            try:
                r = subprocess.run([node, '--check', f.name], capture_output=True, text=True, encoding='utf-8')
                assert r.returncode == 0, f'{url} script #{i}: {r.stderr[:400]}'
            finally:
                os.unlink(f.name)
