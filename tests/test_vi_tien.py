"""👛 Tiền đang ở đâu (owner Dec 29 2026), app_parts/p27_vi_tien.py."""
from datetime import datetime as D

import pytest
from sqlalchemy import text


def test_vi_compute(app_module):
    """No count: everything adds up. After 🔢 Đếm lại tiền: the counted money + only what happened later."""
    F = [{'g': 'nop', 'at': D(2099, 1, 1), 'amount': 100}, {'g': 'chi_hm', 'at': D(2099, 1, 2), 'amount': -30, 'ati': True},
         {'g': 'nop', 'at': D(2099, 1, 5), 'amount': 50}, {'g': 'chi_x', 'at': D(2099, 1, 6), 'amount': -7},
         {'g': 'chi_hm', 'at': D(2099, 1, 7), 'amount': -9, 'ati': True}, {'g': 'chi_hm', 'at': D(2099, 1, 8), 'amount': -500, 'tho': True}]
    assert app_module.vi_compute(F)['total'] == 104
    W = app_module.vi_compute(F, {'amount': 40, 'at': D(2099, 1, 3)})
    assert W['total'] == 40 + 50 - 7 and W['groups'] == {'nop': 50, 'chi_x': -7}


def test_vi_page_numbers(client):
    """Chị Thảo = every transfer, once; a list adds up to its line; 🔒 riêng is a total only, never its items."""
    v = client.get('/api/vi').get_json()
    assert v['success'] and v['total'] == sum(v['groups'].values()) + (v['count']['amount'] if v['count'] else 0)
    for g, L in v['items'].items():
        assert sum(x['amount'] for x in L) == v['groups'][g], g
    assert 'rieng' not in v['items']
    # 🙋 mine / 👩 hers: the big number = the sum of its lines, every line = the sum of its items; mine + công ty = in my hands
    for X in (v['mine'], v['thao']):
        assert X['left'] == sum(x['v'] for x in X['rows'])
        assert all(x['v'] == sum(i['amount'] for i in x['items']) for x in X['rows'] if x['items'])
    assert v['mine']['left'] + v['company'] + v['direct'] == v['total']
    # the rule: Hàng Muối rows under my name / chị Thảo's = what leaves the 3 căn chung book, person by person
    for w, X, k in (('me', v['mine'], 'bohm'), ('thao', v['thao'], 'phm')):
        assert sum(x['amount'] for x in v['out'] if x['w'] == w and x['dst'] == 'hm') == -sum(x['v'] for x in X['rows'] if x['k'] == k) == sum(x['amount'] for x in v['von'] if x['w'] == w)
    ck = [r['amount'] for r in client.get('/api/moi/deposits').get_json()['all_rows'] if r.get('ck')]
    assert v['thao']['got'] == sum(ck) == sum(x['v'] for x in v['thao']['rows'] if x['k'] in ('ck3', 'ckc'))
    for bad in ({'action': 'chuyen', 'src': 'me', 'dst': 'me', 'amount': 5}, {'action': 'can', 'src': 'tn', 'dst': 'hm', 'amount': 5},
                {'action': 'chuyen', 'src': 'thao', 'dst': 'me', 'amount': 0}, {'action': 'zz', 'amount': 5}):
        assert client.post('/api/vi', json=bad).status_code == 400
    assert client.post('/api/vi', json={'action': 'dem', 'amount': 5, 'expect': v['total'] + 1}).status_code == 409


@pytest.mark.db_write
def test_vi_moves(client, db):
    """↔ Thảo → me moves money between the two; own place → Hàng Muối writes ONE vốn row there, leaves my total alone, and ↩ takes both away."""
    ids, g = [], lambda: client.get('/api/vi').get_json()
    a = g()
    try:
        r = client.post('/api/vi', json={'action': 'chuyen', 'src': 'thao', 'dst': 'me', 'amount': '1.111', 'note': 'ZZ TEST'}).get_json()
        ids.append(r['id'])
        b = g()
        assert b['mine']['left'] == a['mine']['left'] + 1111
        assert b['total'] == a['total'] + 1111 and b['thao']['left'] == a['thao']['left'] - 1111
        assert client.post('/api/vi', json={'action': 'chuyen', 'src': 'thao', 'dst': 'me', 'amount': 1111}).status_code == 409   # tapped twice
        due = client.get('/api/sotien').get_json()['chot']['rows']['hm']['due']
        ids.append(client.post('/api/vi', json={'action': 'can', 'src': 'hb', 'dst': 'hm', 'amount': 2222, 'note': 'ZZ TEST'}).get_json()['id'])
        c = g()
        assert c['mine']['left'] == b['mine']['left'] - 2222     # my money of the 3 căn went into Hàng Muối
        assert c['total'] == b['total'] and sum(x['amount'] for x in c['out']) == sum(x['amount'] for x in b['out']) + 2222
        assert client.get('/api/sotien').get_json()['chot']['rows']['hm']['due'] == due + 2222
        for i in ids:
            assert client.post('/api/vi', json={'action': 'del', 'id': i}).get_json()['success']
        z = g()
        assert (z['total'], z['thao'], z['out']) == (a['total'], a['thao'], a['out'])
        assert client.get('/api/sotien').get_json()['chot']['rows']['hm']['due'] == due
    finally:
        db.session.execute(text("DELETE FROM chi_receipts WHERE sender = 'Chuyển tiền' AND note LIKE '%ZZ TEST%'"))
        db.session.execute(text("DELETE FROM so_vi WHERE note = 'ZZ TEST'"))
        db.session.commit()
