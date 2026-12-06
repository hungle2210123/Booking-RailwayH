"""💼 Lãi lỗ & chia tiền (p22, owner Dec 6 2026) — in 📒 Sổ nộp tiền: per place (Thọ Nhuộm · 3 căn chung · Hàng Muối) money
really received − rent (spread over the months it pays for) − costs; vốn paid back first, then 60/40 (owner / A Tí) for
Thọ Nhuộm + Hàng Muối, 3 căn chung = the owner's alone."""
import pytest
from sqlalchemy import text


def test_spread_and_places(app_module):
    A = app_module
    assert A.st_spread(10, '2099-11', 3) == {'2099-11': 3, '2099-12': 3, '2100-01': 4}
    assert A.st_spread(44_000_000, '2099-12', 1) == {'2099-12': 44_000_000}
    assert [A.st_unit_of_apt(a) for a in ('Thọ Nhuộm', 'Hàng Bè', '3 căn chung', 'Hàng Muối', 'Chung', '')] == \
        ['tn', 'chung', 'chung', 'hm', 'hm', 'hm']
    assert A.st_receipt_type('thu', 'Gia đình góp / cho mượn') is None          # a loan is not income
    assert A.st_receipt_type('thu', 'Cọc khách thuê') is None                   # a tenant's deposit is not income
    assert [A.st_receipt_type('chi', c) for c in ('Thuê nhà', 'Nội thất', 'Cọc nhà', 'Điện nước & internet')] == \
        ['nha', 'von', 'von', 'chi']


def test_month_profit_payback_then_split(app_module):
    """Rent 6 tr for 2 months = 3 tr a month; vốn 4 tr is paid back before anything is split; 60/40."""
    A = app_module
    dep = [{'pot': 'tn', 'month': '2099-01', 'amount': 10_000_000, 'ck': False},
           {'pot': 'tn', 'month': '2099-01', 'amount': 2_000_000, 'ck': True},
           {'pot': 'chung', 'month': '2099-01', 'amount': -2_000_000, 'ck': True, 'off': True}]
    E = lambda i, typ, amount, day, **k: {'id': i, 'unit': k.pop('unit', 'tn'), 'typ': typ, 'cat': '', 'amount': amount,
                                          'who': k.pop('who', ''), 'note': '', 'day': day, 'cover_from': k.pop('cf', day[:7]),
                                          'cover_n': k.pop('n', 1)}
    entries = [E(1, 'nha', 6_000_000, '2099-01-03', cf='2099-01', n=2), E(2, 'chi', 1_000_000, '2099-01-20'),
               E(3, 'von', 4_000_000, '2099-01-02', who='me'), E(4, 'rut', 500_000, '2099-02-01', who='ti')]
    receipts = [(901, 'chi', 'Nội thất', 5_000_000, '', 'A tí', '2099-01-05', '', ''),
                (902, 'chi', 'Thuê nhà', 12_000_000, 'Hàng Muối', 'Lê Đức Lộc', '2099-01-01', '', ''),
                (903, 'thu', 'Gia đình góp / cho mượn', 50_000_000, '', '', '2099-01-01', '', ''),
                (904, 'thu', 'Khách thuê đóng tiền', 20_000_000, '', '', '2099-01-10', '', ''),
                (905, 'chi', 'Điện nước & internet', 700_000, 'Thọ Nhuộm', '', '2099-02-10', '', '')]
    out = A.st_compute(dep, receipts, entries, {902: ('2099-01', 3)}, {'tn': 60, 'chung': 100, 'hm': 60}, '2099-02-15')
    tn = out['tn']
    jan, feb = {m['month']: m for m in tn['months']}['2099-01'], tn['months'][0]
    assert (jan['nop'], jan['ck'], jan['vao'], jan['nha'], jan['chi'], jan['lai']) == \
        (10_000_000, 2_000_000, 12_000_000, 3_000_000, 1_000_000, 8_000_000)
    assert (jan['chia'], jan['chia_me'], jan['chia_ti']) == (4_000_000, 2_400_000, 1_600_000)   # 8 − vốn 4
    assert (feb['month'], feb['nha'], feb['chi'], feb['lai']) == ('2099-02', 3_000_000, 700_000, -3_700_000)
    assert feb['chia'] == -3_700_000                     # a loss month takes back from what was split
    assert tn['rent']['paid_until'] == '2099-02' and tn['rent']['this_month'] and not tn['rent']['next_month']
    assert tn['rent']['monthly'] == 3_000_000
    P = tn['people']
    assert (P['me']['von'], P['me']['hoan'], P['ti']['rut']) == (4_000_000, 4_000_000, 500_000)
    assert P['ti']['con_nhan'] == P['ti']['chia'] - 500_000
    # 3 căn chung: only the −2 tr (a Thọ Nhuộm transfer taken off the pot) → 100 % the owner's
    ch = out['chung']
    assert ch['months'][-1]['lai'] == -2_000_000 and ch['pct_me'] == 100
    # Hàng Muối from the Thu chi book: rent 12 tr over 3 months, A Tí's vốn, the loan left out, the tenant's rent counted
    hm = out['hm']
    hj = {m['month']: m for m in hm['months']}['2099-01']
    assert (hj['thu'], hj['nha'], hj['von']) == (20_000_000, 4_000_000, 5_000_000)
    assert hm['people']['ti']['von'] == 5_000_000 and hm['rent']['paid_until'] == '2099-03'
    assert hm['lai_cum'] == 20_000_000 - 8_000_000 and hm['hoan'] == 5_000_000 and hm['con_hoan'] == 0
    assert hm['rent']['unset'] == []
    # a Thu chi rent row whose months are not set yet: all in the month paid + listed so the page asks "Mấy tháng?"
    hm2 = A.st_compute([], receipts, [], {}, {}, '2099-02-15')['hm']
    assert hm2['rent']['unset'] == [{'id': 902, 'amount': 12_000_000, 'day': '2099-01-01'}]
    assert {m['month']: m for m in hm2['months']}['2099-01']['nha'] == 12_000_000


def test_page_script_and_links(client):
    import re, shutil, subprocess, tempfile, os
    html = client.get('/so-tien').get_data(as_text=True)
    assert 'Lãi lỗ & chia tiền' in html and 'noindex' in html and '{% raw' not in html
    assert '/so-tien#nha' in client.get('/moi').get_data(as_text=True)          # 🏠 Trả tiền nhà in the Sổ nộp tiền card
    assert '/so-tien' in client.get('/may-tinh').get_data(as_text=True)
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


@pytest.mark.db_write
def test_add_delete_cover_pct(client, db, app_module):
    P = lambda **b: client.post('/api/sotien', json=b)
    day = app_module._vn_now().strftime('%Y-%m-%d')
    old_pct = app_module._zbot_get(db, 'so_tien_pct')
    try:
        assert P(action='add', unit='xx', typ='chi', amount=5).status_code == 400
        assert P(action='add', unit='tn', typ='chi', amount='0').status_code == 400
        assert P(action='add', unit='tn', typ='von', amount=5).status_code == 400            # vốn needs a person
        r = P(action='add', unit='tn', typ='nha', amount='44.000.000', day=day, cover_from=day[:7], cover_n=2,
              note='ZZ TEST tiền nhà').get_json()
        assert r['success']
        rid = r['id']
        d = client.get('/api/sotien').get_json()
        it = next(x for x in d['data']['tn']['items'] if x.get('src') == 'so' and x['id'] == rid)
        assert it['amount'] == 44_000_000 and it['alloc'][day[:7]] == 22_000_000 and len(it['alloc']) == 2
        assert d['data']['tn']['rent']['this_month'] and d['data']['tn']['rent']['next_month']
        assert P(action='del', id=rid).get_json()['success']
        assert not any(x.get('src') == 'so' and x['id'] == rid for x in client.get('/api/sotien').get_json()['data']['tn']['items'])
        assert db.session.execute(text("SELECT deleted_at IS NOT NULL FROM so_tien WHERE id = :i"), {'i': rid}).scalar()  # kept
        assert P(action='cover', rid=-999999, cover_from=day[:7], cover_n=6).get_json()['success']
        assert P(action='cover', rid=-999999, cover_from='bad').status_code == 400
        assert P(action='pct', unit='tn', me=55).get_json()['success']
        assert client.get('/api/sotien').get_json()['data']['tn']['pct_me'] == 55
    finally:
        db.session.execute(text("DELETE FROM so_tien WHERE note LIKE 'ZZ TEST%'"))
        db.session.execute(text("DELETE FROM so_tien_cover WHERE receipt_id = -999999"))
        db.session.commit()
        app_module._zbot_put(db, 'so_tien_pct', old_pct or {})
