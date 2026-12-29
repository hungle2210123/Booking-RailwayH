"""💼 Lãi lỗ & chia tiền (p22, owner Dec 6 2026) — in 📒 Sổ nộp tiền: per place (Thọ Nhuộm · 3 căn chung · Hàng Muối) money
really received − rent (spread over the months it pays for) − costs; vốn paid back first, then 60/40 (owner / A Tí) for
Thọ Nhuộm + Hàng Muối, 3 căn chung = the owner's alone."""
import pytest
from sqlalchemy import text


def test_spread_and_places(app_module):
    A = app_module
    assert A.st_spread(10, '2099-11', 3) == {'2099-11': 3, '2099-12': 3, '2100-01': 4}
    assert A.st_spread(44_000_000, '2099-12', 1) == {'2099-12': 44_000_000}
    old = '2026-12-16'                                                             # before the split (Dec 17)
    assert [A.st_unit_of_apt(a, old) for a in ('Thọ Nhuộm', 'Hàng Bè', '3 căn chung', 'Hàng Muối', 'Chung', '')] == \
        ['tn', 'chung', 'chung', 'hm', None, None]                                  # no căn = "chưa rõ sổ"
    # owner Dec 17: "mỗi căn là một phần nộp tiền riêng … không làm 3 căn chung nữa" → each apartment its own book
    new = '2026-12-17'
    assert [A.st_unit_of_apt(a, new) for a in ('Hàng Bạc', 'Hàng Bè', 'Hội Vũ', '3 căn chung', 'Thọ Nhuộm', 'Hàng Muối')] == \
        ['hb', 'hbe', 'hv', None, 'tn', 'hm']
    # rent months said to the Zalo bot
    w = A.st_rent_words
    assert w('Tiền nhà Hàng Muối 3 tháng', '2026-12-06') == ('2026-12', 3)
    assert w('tien nha tho nhuom thang 1', '2026-12-20') == ('2027-01', 1)
    assert w('đóng 6 tháng từ tháng 12', '2026-11-28') == ('2026-12', 6)
    assert w('tien nha 44tr', '2026-12-06') is None
    assert A.st_receipt_type('thu', 'Gia đình góp / cho mượn') is None          # a loan is not income
    assert A.st_receipt_type('thu', 'Cọc khách thuê') is None                   # a tenant's deposit is not income
    assert A.CHI_LOAN in A.THU_CATS and A.st_receipt_type('thu', A.CHI_LOAN) is None      # borrowed money neither, in both books
    assert A.CHI_LOAN not in A._NHA_CATS
    assert [A.st_receipt_type('chi', c) for c in ('Thuê nhà', 'Nội thất', 'Cọc nhà', 'Điện nước & internet')] == \
        ['nha', 'von', 'von', 'chi']


def test_month_profit_payback_then_split(app_module):
    """Rent 6 tr paid in January for 2 months: counted in January (cash — owner Dec 7: the split must match the money
    really there), paid-until = February; vốn 4 tr is paid back before anything is split; 60/40."""
    A = app_module
    dep = [{'pot': 'tn', 'month': '2099-01', 'amount': 10_000_000, 'ck': False},
           {'pot': 'tn', 'month': '2099-01', 'amount': 2_000_000, 'ck': True},
           {'pot': 'chung', 'month': '2099-01', 'amount': -2_000_000, 'ck': True, 'off': True}]
    E = lambda i, typ, amount, day, **k: {'id': i, 'unit': k.pop('unit', 'tn'), 'typ': typ, 'cat': '', 'amount': amount,
                                          'who': k.pop('who', ''), 'note': '', 'day': day, 'cover_from': k.pop('cf', day[:7]),
                                          'cover_n': k.pop('n', 1)}
    entries = [E(1, 'nha', 6_000_000, '2099-01-03', cf='2099-01', n=2), E(2, 'chi', 1_000_000, '2099-01-20'),
               E(3, 'von', 4_000_000, '2099-01-02', who='me'), E(4, 'rut', 500_000, '2099-02-01', who='ti')]
    receipts = [(901, 'chi', 'Nội thất', 5_000_000, 'Hàng Muối', 'A tí', '2099-01-05', '', ''),
                (902, 'chi', 'Thuê nhà', 12_000_000, 'Hàng Muối', 'Lê Đức Lộc', '2099-01-01', '', ''),
                (903, 'thu', 'Gia đình góp / cho mượn', 50_000_000, 'Hàng Muối', '', '2099-01-01', '', ''),
                (904, 'thu', 'Khách thuê đóng tiền', 20_000_000, 'Hàng Muối', '', '2099-01-10', '', ''),
                (905, 'chi', 'Điện nước & internet', 700_000, 'Thọ Nhuộm', '', '2099-02-10', '', ''),
                (906, 'chi', 'Nội thất', 300_000, 'Thọ Nhuộm', '', '2099-02-11', 'rèm', ''),      # a running place: a cost
                (907, 'chi', 'Đồ dùng', 999_000, '', '', '2099-02-12', 'không nói nơi nào', '')]  # no căn: in no book
    out = A.st_compute(dep, receipts, entries, {902: ('2099-01', 3)}, {'tn': 60, 'chung': 100, 'hm': 60}, '2099-02-15')
    tn = out['tn']
    jan, feb = {m['month']: m for m in tn['months']}['2099-01'], tn['months'][0]
    assert (jan['nop'], jan['ck'], jan['vao'], jan['nha'], jan['chi'], jan['lai']) == \
        (10_000_000, 2_000_000, 12_000_000, 6_000_000, 1_000_000, 5_000_000)
    assert (jan['chia'], jan['chia_me'], jan['chia_ti']) == (1_000_000, 600_000, 400_000)       # 5 − vốn 4
    assert (feb['month'], feb['nha'], feb['chi'], feb['lai']) == ('2099-02', 0, 1_000_000, -1_000_000)
    assert feb['chia'] == -1_000_000                     # a loss month takes back from what was split
    assert tn['lai_cum'] == 12_000_000 - 6_000_000 - 2_000_000   # = the money really left: in − rent paid − costs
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
    assert (hj['thu'], hj['nha'], hj['von']) == (20_000_000, 12_000_000, 5_000_000)
    assert hm['people']['ti']['von'] == 5_000_000 and hm['rent']['paid_until'] == '2099-03'
    assert hm['lai_cum'] == 20_000_000 - 12_000_000 and hm['hoan'] == 5_000_000 and hm['con_hoan'] == 0
    assert hm['rent']['unset'] == []
    # every deposit of a pot is listed in that place's book (read-only copy; the sums come from the pots)
    nop = [it for it in tn['items'] if it['src'] == 'nop']
    assert sorted((it['cat'], it['amount']) for it in nop) == [('Khách chuyển khoản', 2_000_000), ('Tiền mặt đã nộp', 10_000_000)]
    assert [u for u, _, _ in A.ST_UNITS] == ['tn', 'hm', 'hb', 'hbe', 'hv', 'chung']   # owner's order (Dec 17: one per apartment)
    # a Thu chi rent row whose months are not set yet: all in the month paid + listed so the page asks "Mấy tháng?"
    hm2 = A.st_compute([], receipts, [], {}, {}, '2099-02-15')['hm']
    assert hm2['rent']['unset'] == [{'id': 902, 'amount': 12_000_000, 'day': '2099-01-01'}]
    assert {m['month']: m for m in hm2['months']}['2099-01']['nha'] == 12_000_000


def test_one_person_several_names(app_module):
    """owner Dec 21: "vừa thêm vào của Pham Luong Thang … k hiển thị … a tí với phạm lương thắng là 1" — every spelling is one person."""
    A = app_module
    P = [{'name': 'A tí', 'full': 'Phạm Văn Thử', 'alias': ['Anh Tí']}, {'name': 'Lê Văn Mẫu', 'alias': ['Mau Le']}]
    for x in ('a tí', 'A Ti', 'anh tí', 'PHAM VAN THU', 'PHAMVAN THU', 'Phạm Văn Thử'):
        assert A.chi_person(P, x) == 'A tí', x
    assert A.chi_person(P, 'LE VAN MAU') == 'Lê Văn Mẫu' and A.chi_person(P, 'Nguyen Van Thu') == '' and A.chi_person(P, '') == ''
    for x in ('A tí đầu tư thêm hàng muối', 'MBVCB.173924.63 40BFTVGLZNDK8K.PHA MVANTHU', 'Anh Tí đầu tư thêm · PHAM VAN THU transfer'):
        assert A.chi_person_in(P, x) == 'A tí', x
    assert A.chi_person_in(P, 'tra tien dien') == '' and A.chi_person_in(P, 'a tien thuong') == ''
    assert A.chi_person_in(P, 'A tí nhờ LE VAN MAU chuyển') == ''               # two people = not guessed


def test_page_script_and_links(client):
    """Dec 7 (owner: "Sổ thu chi này không cần thiết, xóa đi vì đã gộp chung" + "thống kê tôi đã chia ra tiền nhà riêng,
    đầu tư phát sinh riêng … đã bị mất"): /so-tien is gone (old links → that book's Lãi & chia), its buttons live in
    Nộp & Chi, and the 🏠 Tiền nhà / 🔨 Đầu tư phát sinh tiles are back under the overview."""
    import re, shutil, subprocess, tempfile, os
    r = client.get('/so-tien?u=tn')
    assert r.status_code == 302 and r.headers['Location'].endswith('/chi-tieu?pl=tn#lai')
    assert client.get('/so-tien').headers['Location'].endswith('/chi-tieu#lai')
    assert "'/chi-tieu#lai'" in client.get('/moi').get_data(as_text=True)     # tab Tiền › Đã nộp › Lãi & chia (Dec 25)
    assert '/so-tien' not in client.get('/may-tinh').get_data(as_text=True)
    html = client.get('/chi-tieu').get_data(as_text=True)
    assert 'href="/so-tien' not in html
    # the overview = ONE way of counting (owner Dec 7 evening): Tổng vào − Tổng ra = Còn lại, "Gồm" rows + every hạng mục
    for w in ('Tổng tiền vào', 'Tổng tiền ra', 'Còn lại (vào − ra)', 'Gồm những gì', "'💵 Doanh thu'", "'🏠 Góp vào tiền nhà'", "'🔨 Vốn góp đầu tư'", "'🏠 Trả tiền nhà'",
              "'🔨 Chi đầu tư phát sinh'", 'Doanh thu ${mshort(C.g.pot.vao)}', "Chi.only('${c.k}')",  # owner Dec 11: doanh thu ≠ vốn, a column per book

              'Chi.catGo(', 'Lãi kinh doanh từ đầu'):
        assert w in html, w
    # owner Dec 8: the left column = the 2 books in detail (Vào / Ra / Còn lại + every hạng mục, tap = those items)
    assert "$('led').innerHTML = bookPanel()" in html and 'Chi.bc(' in html and "Lọc & phân loại" not in html
    # owner Dec 8: a "Gồm" row → its full detail on the right of the overview (every hạng mục, to whom, who paid, months);
    # nothing chosen = everything incl. the pots' tiền phòng, so it shows the same totals as the left
    for w in ('function detailPanel(C, keys)', 'function potDetail(keys)', "Chi.gsel('pot')", 'const POT = b ? 0 : C.g.pot.vao', 'Trả cho ai / mua gì'):
        assert w in html, w
    assert 'class="dn"' not in html.split('function detailPanel')[1].split('function potDetail')[0]   # .dn = the donut's class
    # owner Dec 17: Doanh thu split into its 2 parts per book (tiền mặt nộp / khách chuyển khoản), with count + %
    for w in ("vrow('sub', '└ Tiền mặt'", "vrow('sub', '└ Chuyển khoản'", 'nNop', 'nCk', '.ovm tr.sub td'):
        assert w in html, w
    # owner Dec 21 ("chọn nhiều căn thì phải kéo qua kéo lại … bảng bên phải quá nhiều chỗ trống"): computer + several places =
    # one wide table with every place and every hạng mục; the right side = who paid / biggest items / the row tapped
    for w in ('MTB = WIDE.matches && cols.length > 1', "${cats('chi', 'ps', C.ra)}", 'Chi.csel(', 'Trả cho ai nhiều nhất', 'const byWho = (list)', 'const others = (rs)', 'lần tháng khác', 'recs(rec.slice(0, 20), T)', 'Chi.xo(', 'const each = (rs, old)', '.mt .ovsc { overflow-x:visible; }',
              'const NAR = !WIDE.matches && allC.length > 2', 'b ? C.R.filter((r) => r.book === b) : C.R'):
        assert w in html, w
    # owner Dec 21 ("hiển thị hai phần có thể chọn riêng được của hai căn"): several books → the panel has a button per căn
    for w in ('function detailBody(C, keys)', "let DP = null", 'Chi.dp(', 'Chi.dpc(', 'cashOf([one])', 'if (p) window.Chi.only(p)'):
        assert w in html, w
    # owner Dec 21: money in is listed per PERSON (both names), never by its words
    for w in ("if (r.kind === 'thu') return r.payer ? pn(r.payer) : v.title;", 'const pn = (p)', 'chưa ghi từ ai',
              # … and 💰 Ai đầu tư bao nhiêu: a tile per person → every time he put money in; costs he paid by hand stay apart
              'function inTree(xs, pot, only)', '🔑 Phải trả lại', '💵 Kiếm được', 'Chi.psel(', 'Tổng tiền đã đầu tư', 'Đứng ra trả các khoản chi', 'class="edb" onclick="Chi.edit(', 'id="ePay"'):
        assert w in html, w
    for btn in ("Chi.lai('${k}', 'nha')", "Chi.lai('${k}', 'von')", "Chi.lai('${k}', 'rut')", 'Chi.cover(', 'Chi.pct(', 'Chi.vonDel('):
        assert btn in html, btn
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
        assert r['success'] and r['src'] == 'thuchi'            # one ledger: the rent is a Thu chi row of Thọ Nhuộm
        rc = r['id']
        row = next(x for x in client.get('/api/chi/list').get_json()['items'] if x['id'] == rc)
        assert (row['apt'], row['cat'], row['book'], row['place'], row['amount']) == ('Thọ Nhuộm', 'Thuê nhà', 'nha', 'tn', 44_000_000)
        d = client.get('/api/sotien').get_json()
        it = next(x for x in d['data']['tn']['items'] if x.get('src') == 'thuchi' and x['id'] == rc)
        assert it['amount'] == 44_000_000 and it['alloc'][day[:7]] == 22_000_000 and len(it['alloc']) == 2
        assert d['data']['tn']['rent']['this_month'] and d['data']['tn']['rent']['next_month']
        b = client.get('/api/sotien?brief=1').get_json()                            # the /moi card rows
        assert [u['key'] for u in b['units']] == ['tn', 'hm', 'hb', 'hbe', 'hv', 'chung'] and b['data']['tn']['rent']['this_month']
        assert {'vao', 'ra', 'lai', 'has_rent'} <= set(b['data']['tn']) and 'items' not in b['data']['tn']
        assert client.post('/api/chi/delete', json={'id': rc}).get_json()['success']
        assert not any(x['id'] == rc for x in client.get('/api/sotien').get_json()['data']['tn']['items'] if x.get('src') == 'thuchi')
        # vốn góp / rút stay in the book's own table; deleting keeps the row (history)
        rid = P(action='add', unit='hm', typ='von', amount=5, who='ti', day=day, note='ZZ TEST vốn').get_json()['id']
        assert any(x.get('src') == 'so' and x['id'] == rid for x in client.get('/api/sotien').get_json()['data']['hm']['items'])
        assert P(action='del', id=rid).get_json()['success']
        assert db.session.execute(text("SELECT deleted_at IS NOT NULL FROM so_tien WHERE id = :i"), {'i': rid}).scalar()  # kept
        assert P(action='cover', rid=-999999, cover_from=day[:7], cover_n=6).get_json()['success']
        assert P(action='cover', rid=-999999, cover_from='bad').status_code == 400
        assert P(action='pct', unit='tn', me=55).get_json()['success']
        assert client.get('/api/sotien').get_json()['data']['tn']['pct_me'] == 55
    finally:
        db.session.execute(text("DELETE FROM so_tien_cover WHERE receipt_id IN (SELECT id FROM chi_receipts WHERE note LIKE 'ZZ TEST%')"))
        db.session.execute(text("DELETE FROM chi_receipts WHERE note LIKE 'ZZ TEST%'"))
        db.session.execute(text("DELETE FROM so_tien WHERE note LIKE 'ZZ TEST%'"))
        db.session.execute(text("DELETE FROM so_tien_cover WHERE receipt_id = -999999"))
        db.session.commit()
        app_module._zbot_put(db, 'so_tien_pct', old_pct or {})


def test_zalo_words_pick_the_book(db, app_module):
    """Owner Dec 6: "voice vào Zalo là tiền nhà Hàng Muối hoặc tiền mua đồ Thọ Nhuộm thì tự phân loại căn luôn"."""
    A = app_module
    assert A.chi_apt('Tiền nhà Hàng Muối 3 tháng') == 'Hàng Muối'
    assert A.chi_apt('tiền mua đồ thợ nhuộm') == 'Thọ Nhuộm'                    # voice-typed "thợ"
    assert A.chi_apt('điện nước ba căn chung') == '' and A.chi_apt('Hàng Bạc, Hội Vũ') == ''   # Dec 17: no shared book → ask
    assert A.chi_apt('điện nước Hội Vũ') == 'Hội Vũ'
    assert A.chi_apt('mua 4 đèn mây') == ''
    assert [A.chi_book_of_apt(a) for a in ('Hàng Bè', 'Thọ Nhuộm', 'Chung', '', '3 căn chung')] == ['Hàng Bè', 'Thọ Nhuộm', '', '', '']
    g = A.chi_guess_cat
    assert g(db, 'chi', '', 'tiền mua đồ thợ nhuộm') == 'Đồ dùng'               # was Nhân công ("thợ" = a worker)
    assert g(db, 'chi', '', 'Tiền nhà Hàng Muối 3 tháng') == 'Thuê nhà'
    assert g(db, 'chi', '', 'thuê thợ sửa điện Thọ Nhuộm') == 'Nhân công'          # a real worker still is
    import pathlib
    src = (pathlib.Path(A.__file__).parent / 'app_parts' / 'p18_chi.py').read_text(encoding='utf-8')
    assert '\x08' not in src                                                       # no backspace where \b was meant


def test_nop_chi_has_the_3_books(client, db):
    """Owner Dec 6: "gộp chung vào Nộp & Chi … ở Nộp và Chi cũng phải có 3 phần tách riêng · thu chi hiện tại là toàn bộ của
    Hàng Muối": /chi-tieu has the place bar + the 🤝 Lãi & chia tab (owner only); every Thu chi item says its book."""
    import re, shutil, subprocess, tempfile, os
    html = client.get('/chi-tieu').get_data(as_text=True)
    assert 'id="places"' in html and "Chi.tab('lai')" in html and 'id="pLai"' in html
    assert 'PS.has(r.place)' in html and 'plKeys()' in html          # ☑ several books ticked at once (owner Dec 7)
    items = client.get('/api/chi/list?month=all').get_json()['items']
    assert items and all(r['place'] in ('tn', 'hm', 'hb', 'hbe', 'hv', 'chung', '') for r in items)
    old = [r for r in items if not r['apt'] and r['day'] < '2026-12-07' and r['book'] != 'rieng']
    assert all(r['place'] == 'hm' for r in old)                                      # the old book = Hàng Muối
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


def test_overview_cash_adds_up(client):
    """Owner Dec 7 evening ("Tiền vào 16 triệu đây là gì? … tổng tiền vào, tổng tiền ra, còn lại bao nhiêu"): the top of
    Nộp & Chi counts EVERY đồng in / out of the books ticked (pots + all Thu chi rows, loans / vốn included, never 🔒) and the
    "Gồm" rows (tiền phòng · 🏠 Tiền nhà · 🔨 Đầu tư phát sinh) add up to it — same sums as the page's cashOf()."""
    items = client.get('/api/chi/list?month=all').get_json()['items']
    dep = client.get('/api/moi/deposits').get_json()
    assert all(r['book'] in ('nha', 'ps', 'rieng') for r in items)
    for k in ('tn', 'hm', 'chung'):
        R = [r for r in items if r['book'] != 'rieng' and r['place'] == k]
        pot = sum(r['amount'] for r in dep.get('all_rows', []) if r['pot'] == k)
        g = {b: (sum(r['amount'] for r in R if r['book'] == b and r['kind'] == 'thu'),
                 sum(r['amount'] for r in R if r['book'] == b and r['kind'] == 'chi')) for b in ('nha', 'ps')}
        vao = pot + sum(r['amount'] for r in R if r['kind'] == 'thu')
        ra = sum(r['amount'] for r in R if r['kind'] == 'chi')
        assert vao == pot + g['nha'][0] + g['ps'][0] and ra == g['nha'][1] + g['ps'][1], k
        by_cat_in = sum(r['amount'] for r in R if r['kind'] == 'thu')            # the hạng mục lines cover every row
        assert by_cat_in + pot == vao


def test_overview_and_books_agree(client):
    """Owner Dec 7 ("rối, lặp, chưa logic"): the Nộp & Chi overview (pot money + Thu chi rows by `mt`, same as the page's
    pfig) gives EXACTLY the books' numbers (/api/sotien) for every place, from the start; one pot's deposits only on ?pot=."""
    items = client.get('/api/chi/list?month=all').get_json()['items']
    assert all(r['mt'] in ('thu', 'chi', 'nha', 'von', 'vay') for r in items)
    dep = client.get('/api/moi/deposits').get_json()
    books = client.get('/api/sotien').get_json()['data']
    for k in ('tn', 'hm', 'chung'):
        R = [r for r in items if r['book'] != 'rieng' and r['place'] == k]
        s2 = lambda t: sum(r['amount'] for r in R if r['mt'] == t)
        pot = [r for r in dep.get('all_rows', []) if r['pot'] == k]
        vao = sum(r['amount'] for r in pot) + s2('thu')
        ra = s2('nha') + s2('chi')
        assert vao == sum(m['vao'] for m in books[k]['months']), k
        assert ra == sum(m['ra'] for m in books[k]['months']), k
    for v in ('ck', 'nop'):
        rows = client.get(f'/api/moi/deposits?{v}=1&pot=tn').get_json()['ck_rows']
        assert rows and all(r['pot'] == 'tn' for r in rows), v
    tm = dep.get('transfer_months') or {}
    assert all(x['n'] == sum(v for k, v in x.items() if k.startswith('n_')) for x in tm.values())     # Dec 17: a pot per apartment


def test_each_apartment_its_own_book(client, app_module):
    """Owner Dec 17: "Làm lại phần nộp tiền … mỗi căn là một phần nộp tiền riêng để giám sát cực kỳ chặt chẽ, không làm 3 căn
    chung nữa" + "Giữ sổ cũ riêng": Hàng Bạc / Hàng Bè / Hội Vũ / Thọ Nhuộm / Hàng Muối each have a pot and a book; the old
    '3 căn chung' keeps everything before Dec 17 and takes no new money."""
    A = app_module
    pot = A.dep_pot_of
    assert [pot(a, '2026-12-16') for a in ('1', '2', '506', '877', '878', '')] == ['chung', 'chung', 'chung', 'tn', 'hm', 'chung']
    assert [pot(a, '2026-12-17') for a in ('1', '2', '506', '877', '878')] == ['hb', 'hbe', 'hv', 'tn', 'hm']
    d = client.get('/api/moi/deposits').get_json()
    assert [p['key'] for p in d['pots']] == ['tn', 'hm', 'hb', 'hbe', 'hv', 'chung']
    # the old shared pot is closed for new money (the phone's ＋ is gone; the server refuses too)
    r = client.post('/api/moi/deposits', json={'pot': 'chung', 'amount': 1000})
    assert r.status_code == 400 and 'đã khóa' in r.get_json()['error']
    # a transfer after the split is in its own apartment's pot, never taken off another pot
    late = [r for r in d['all_rows'] if r.get('ck') and r['day'] >= '2026-12-17']
    assert all(r['pot'] != 'chung' or 'Chưa xếp căn' in r['note'] for r in late)
    assert not any(r.get('off') and r['day'] >= '2026-12-17' for r in d['all_rows'])
    # the money books follow: 6 places, Hàng Bạc / Hàng Bè / Hội Vũ = 100 % the owner's (like the old shared book)
    s = client.get('/api/sotien').get_json()
    assert [u['key'] for u in s['units']] == ['tn', 'hm', 'hb', 'hbe', 'hv', 'chung']
    assert {k: s['data'][k]['pct_me'] for k in ('tn', 'hm', 'hb', 'hbe', 'hv', 'chung')} == \
        {'tn': 60, 'hm': 60, 'hb': 100, 'hbe': 100, 'hv': 100, 'chung': 100}
    r = client.post('/api/sotien', json={'action': 'add', 'unit': 'chung', 'typ': 'chi', 'amount': 1000, 'day': '2026-12-20'})
    assert r.status_code == 400 and 'đã khóa' in r.get_json()['error']
    # Nộp & Chi draws the 6 books from the page config
    with client.application.test_request_context('/chi-tieu'):
        cfg = app_module.chi_page_cfg()
    assert [(p['k'], p['name']) for p in cfg['places']] == [('tn', 'Thọ Nhuộm'), ('hm', 'Hàng Muối'), ('hb', 'Hàng Bạc'),
        ('hbe', 'Hàng Bè'), ('hv', 'Hội Vũ'), ('chung', '3 căn chung (cũ)')] and cfg['all'] == 'Tất cả sổ'
    assert len({p['color'] for p in cfg['places']}) == 6                          # every book its own colour


def test_chot_with_the_company(app_module):
    """Owner Dec 29: "một nút để xác nhận những số tiền tôi đã chốt sổ cho công ty … nộp vào nữa thì hệ thống cập nhật để tôi
    biết sẽ chốt bao nhiêu nữa": what is still to settle = everything in − out − settled before, late rows included."""
    A = app_module
    B0 = {'tn': {'dt': 100, 'gop': 0, 'ra': 60}, 'hm': {'dt': 20, 'gop': 50, 'ra': 50}}
    c0 = A.chot_compute(B0, [])
    assert c0['rows']['all']['due'] == 60 and c0['con'] == 60 and c0['done'] == 0
    due = {k: c0['rows'][k]['due'] for k in ('tn', 'hm')}
    chot = {'amount': 60, 'parts': A.chot_split(60, due), 'snap': B0}
    assert A.chot_compute(B0, [chot])['rows']['all'] == {'dt': 0, 'gop': 0, 'ra': 0, 'cu': 0, 'due': 0}
    # more deposits + a cost (any date) → only the new money; every column adds up
    B1 = {'tn': {'dt': 130, 'gop': 0, 'ra': 65}, 'hm': {'dt': 25, 'gop': 50, 'ra': 50}}
    R = A.chot_compute(B1, [chot])['rows']
    assert (R['tn']['due'], R['hm']['due'], R['all']['due']) == (25, 5, 30)
    assert all(r['dt'] + r['gop'] - r['ra'] + r['cu'] == r['due'] for r in R.values())
    # only a part handed over → the rest is carried to the next one; too much → a minus
    part = {'amount': 20, 'parts': A.chot_split(20, {'tn': 25, 'hm': 5}), 'snap': B1}
    R = A.chot_compute(B1, [chot, part])['rows']
    assert R['all']['cu'] == R['all']['due'] == 10
    assert A.chot_split(40, {'tn': 25, 'hm': 5}) == {'tn': 25, 'hm': 15}


def test_chot_matches_the_page(client):
    """The card's "Còn lại từ đầu" is the overview's own number, and a chốt with an old amount (second tap) writes nothing."""
    s = client.get('/api/sotien').get_json()
    C = s['chot']
    items = client.get('/api/chi/list?month=all').get_json()['items']
    dep = client.get('/api/moi/deposits').get_json()
    con = sum(r['amount'] for r in dep['all_rows'] if r['pot'] in ('tn', 'hm')) + sum(
        r['amount'] * (1 if r['kind'] == 'thu' else -1) for r in items if r['book'] != 'rieng' and r['place'] in ('tn', 'hm'))
    assert C['con'] == con and C['rows']['all']['due'] == con - C['done']
    for f, L in C['items'].items():                          # tap a row = its items: they add up to the row, per book
        for k in ('tn', 'hm'):
            assert sum(x['amount'] for x in L if x['k'] == k) == C['rows'][k][f], (f, k)
    r = client.post('/api/sotien', json={'action': 'chot', 'amount': 1000, 'expect': C['rows']['all']['due'] + 1})
    assert r.status_code == 409
    assert len(client.get('/api/sotien').get_json()['chot']['list']) == len(C['list'])
    first = [c for c in C['list'] if not c['undo']]
    assert not first or not client.post('/api/sotien', json={'action': 'chot_del', 'id': first[-1]['id']}).get_json()['success']
