"""🛒 Sổ mua đồ homestay (p21, owner Dec 6 2026: "thêm cái sổ này vào web luôn") — the claude.ai shopping ledger moved into
the web: /so-mua-do (owner page, PIN-locked on Railway) + /api/somua documents (projects / items / sellers) + pictures."""
import io
import pytest
from sqlalchemy import text

PID = 'zztest-somua'


def _clean(db):
    db.session.execute(text("DELETE FROM sm_pics WHERE id IN (SELECT jsonb_array_elements_text(data->'anh') FROM sm_docs "
                            "WHERE (col = 'items' AND data->>'pid' LIKE 'zztest%') OR id LIKE 'zztest%')"))
    db.session.execute(text("DELETE FROM sm_docs WHERE id LIKE 'zztest%' OR (col = 'items' AND data->>'pid' LIKE 'zztest%') "
                            "OR (col = 'sellers' AND data->>'ten' = 'ZZ Shop')"))
    db.session.commit()


def test_page_and_script(client):
    import re, shutil, subprocess, tempfile, os
    html = client.get('/so-mua-do').get_data(as_text=True)
    assert 'Sổ mua đồ homestay' in html and 'noindex' in html and '{% raw' not in html
    assert '/api/somua' in html and 'claude.use' not in html and '_blob' not in html     # no claude.ai storage left
    node = shutil.which('node')
    if not node:
        pytest.skip('node not installed')
    for i, js in enumerate(re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', html, re.S)):
        with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as f:
            f.write(js)
        try:
            r = subprocess.run([node, '--check', f.name], capture_output=True, text=True, encoding='utf-8')
            assert r.returncode == 0, f'script #{i}: {r.stderr[:400]}'
        finally:
            os.unlink(f.name)


def test_price_kept_when_an_item_is_saved_again(client):
    """Bug found while moving the book (Dec 6): the editor shows a price as '100.000' (vi-VN) and read it back as 100 →
    every save of a priced item divided its price by 1000. Price = digits only; amounts accept '1,5'."""
    import re, shutil, subprocess
    node = shutil.which('node')
    if not node:
        pytest.skip('node not installed')
    html = client.get('/so-mua-do').get_data(as_text=True)
    defs = '\n'.join(re.search(rf'^const {n}=.*$', html, re.M).group(0) for n in ('num', 'money', 'dec'))
    assert "d.gia=money(v('#fGia'))" in html and "g=money($('#fGia')" in html
    js = defs + r"""
const ok=(a,b)=>{if(a!==b){console.log('BAD',a,b);process.exit(1)}};
ok(money((100000).toLocaleString('vi-VN')),100000);ok(money('1.250.000 đ'),1250000);ok(money('85 000'),85000);ok(money(''),0);
ok(dec('1,5'),1.5);ok(dec('2'),2);ok(dec(''),0);"""
    r = subprocess.run([node, '-e', js], capture_output=True, text=True, encoding='utf-8')
    assert r.returncode == 0, r.stdout + r.stderr


def test_links_on_phone_and_computer(client):
    assert '/so-mua-do' in client.get('/moi').get_data(as_text=True)
    assert '/so-mua-do' in client.get('/may-tinh').get_data(as_text=True)


@pytest.mark.db_write
def test_shopping_flow(client, db):
    """New đợt → item with a picture → seller → tick bought (merge keeps the rest) → copy the đợt → deletes."""
    P = lambda **b: client.post('/api/somua', json=b).get_json()
    _clean(db)
    try:
        assert P(action='put', col='projects', id=PID, data={'ten': 'ZZ TEST đợt', 'soPhong': 3, 'tao': '2026-12-06'})['success']
        assert P(action='put', col='nope', data={})['success'] is False
        pic = client.post('/api/somua/pic', data={'file': (io.BytesIO(b'\xff\xd8\xff' + b'0' * 50), 'a.jpg', 'image/jpeg')},
                          content_type='multipart/form-data').get_json()
        assert pic['success']
        assert client.get(f"/api/somua/pic/{pic['id']}").data.startswith(b'\xff\xd8\xff')
        assert not client.post('/api/somua/pic', data={'file': (io.BytesIO(b'x'), 'a.txt', 'text/plain')},
                               content_type='multipart/form-data').get_json()['success']
        sid = P(action='put', col='sellers', data={'ten': 'ZZ Shop', 'kenh': 'Chợ', 'sdt': '0900000000'})['id']
        iid = P(action='put', col='items', data={'pid': PID, 'khu': 'Trang trí', 'ten': 'ZZ Gối', 'slPhong': 2, 'slChung': 1,
                                                  'dvt': 'cái', 'gia': 50000, 'st': 'can', 'muc': 'bb', 'sellerId': sid,
                                                  'anh': [pic['id']]})['id']
        assert P(action='put', col='items', id=iid, data={'st': 'mua', 'ngay': '2026-12-06'}, merge=True)['success']
        d = client.get('/api/somua').get_json()
        it = next(x for x in d['items'] if x['id'] == iid)
        assert (it['st'], it['ngay'], it['ten'], it['gia'], it['sellerId']) == ('mua', '2026-12-06', 'ZZ Gối', 50000, sid)
        assert any(p['id'] == PID and p['soPhong'] == 3 for p in d['projects'])
        # "+ Đợt mới" copying the list: one call, new ids, same picture ids
        assert P(action='many', col='items', list=[{**it, 'pid': PID + '-2', 'st': 'can', 'ngay': ''}])['n'] == 1
        # deleting the seller unlinks its items; deleting an item keeps a picture another item still uses
        assert P(action='del', col='sellers', id=sid)['success']
        assert next(x for x in client.get('/api/somua').get_json()['items'] if x['id'] == iid)['sellerId'] == ''
        assert P(action='del', col='items', id=iid)['success']
        assert client.get(f"/api/somua/pic/{pic['id']}").status_code == 200
        copy = next(x for x in client.get('/api/somua').get_json()['items'] if x.get('pid') == PID + '-2')
        assert P(action='del', col='items', id=copy['id'])['success']
        assert client.get(f"/api/somua/pic/{pic['id']}").status_code == 404     # last user gone → picture gone
    finally:
        _clean(db)
