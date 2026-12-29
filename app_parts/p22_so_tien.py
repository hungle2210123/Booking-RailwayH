# p22_so_tien — 💼 Lãi lỗ & chia tiền, part of 📒 Sổ nộp tiền (owner Dec 6 2026: "trong phần nộp tiền làm thêm phần trả tiền
# nhà … thu chi riêng cho Thọ Nhuộm, Hàng Muối, 3 căn chung … ghi chép các khoản thu chi hàng tháng … chia % lợi nhuận sau
# khi trừ hết chi thu, chia 6 và 4 cho tôi và A Tí" + "mọi thứ bao quát hết ở phần nộp tiền về tiền bạc").
# Owner's answers (Dec 6): 6/4 for Thọ Nhuộm + Hàng Muối (3 căn chung = his alone) · the money put in first (sửa nhà, mua đồ,
# cọc nhà) is PAID BACK before any split · income = only money really received (no computed room revenue).
#  · Three places (ST_UNITS). Per month: VÀO = 💵 cash handed in + 💳 guests' transfers (the Sổ nộp tiền pots, p15 `_dep_book`)
#    + ➕ other income · RA = 🏠 rent in the month it was PAID (cash; its months only say "đã trả đến") + ➖ costs → LÃI.
#  · Entries typed here = table so_tien (typ thu / chi / nha / von / rut). Deleting keeps the row (deleted_at) — history.
#  · The Thu chi book (p18 chi_receipts, not 🔒 riêng) is read in too: its căn picks the place (Thọ Nhuộm → tn; Hàng Bạc /
#    Hàng Bè / Hội Vũ / 3 căn chung → chung; Hàng Muối → hm; no căn → hm only for rows before ST_LEGACY_END, else "chưa rõ sổ"). Its hạng
#    mục says what it is: Thuê nhà = rent, set-up costs (_RC_VON) = vốn of its payer ('A tí' → A Tí, else the owner),
#    loans / tenant deposits (_RC_SKIP_THU) = not income. A Thu chi rent row gets its months in so_tien_cover.
#  · Payback + split, per place, month by month: cum. profit first pays back cum. vốn; only profit above it is split
#    (pct for the owner, rest A Tí). Payback goes to each person by their share of the vốn. 💸 rut = money taken out.
import re as _st_re
from collections import defaultdict as _st_dd

# owner Dec 6 ("1 là Thọ Nhuộm, 2 là Hàng Muối, 3 là 3 căn chung" — each its own thu chi book, the split inside it)
# owner Dec 17: "mỗi căn là một phần nộp tiền riêng … không làm 3 căn chung nữa" → Hàng Bạc / Hàng Bè / Hội Vũ each their own
# book from DEP_SPLIT_DAY (p15); '3 căn chung (cũ)' keeps everything before it.
ST_UNITS = [('tn', 'Thọ Nhuộm', '19 Thọ Nhuộm'), ('hm', 'Hàng Muối', 'Nhà Hàng Muối'), ('hb', 'Hàng Bạc', '118 Hàng Bạc'),
            ('hbe', 'Hàng Bè', '18 Hàng Bè'), ('hv', 'Hội Vũ', '25 Hội Vũ'),
            ('chung', '3 căn chung (cũ)', 'Sổ cũ đến 16/12 · Hàng Bạc + Hàng Bè + Hội Vũ')]
ST_PEOPLE = {'me': 'Tôi', 'ti': 'A Tí'}
ST_PCT_DEFAULT = {'tn': 60, 'chung': 100, 'hm': 60, 'hb': 100, 'hbe': 100, 'hv': 100}          # % of the split for the owner; the rest = A Tí
ST_TYPES = ('thu', 'chi', 'nha', 'von', 'rut')
ST_CATS = {'chi': ['Điện nước & internet', 'Lương · dọn phòng', 'Đồ dùng', 'Sửa chữa & bảo trì', 'Phí Booking / Agoda', 'Khác'],
           'thu': ['Tiền phòng khách', 'Khách thuê đóng tiền', 'Khác'],
           'von': ['Sửa nhà · mua đồ', 'Cọc nhà', 'Khác']}
_RC_VON = {'Vật tư & thiết bị', 'Nhân công', 'Mộc', 'Nội thất', 'Cọc nhà', 'Môi giới'}
_RC_SKIP_THU = {'Gia đình góp / cho mượn', 'Vốn đầu tư / vay', 'Góp vốn', 'Cọc khách thuê', 'Tiền mượn (phải trả)'}
ST_READY = False


def _st_ensure(_xdb):
    global ST_READY
    if ST_READY:
        return
    for sql in (
        """CREATE TABLE IF NOT EXISTS so_tien (id SERIAL PRIMARY KEY, unit VARCHAR(8) NOT NULL, typ VARCHAR(4) NOT NULL,
           cat VARCHAR(40) NOT NULL DEFAULT '', amount BIGINT NOT NULL, who VARCHAR(4) NOT NULL DEFAULT '',
           note TEXT NOT NULL DEFAULT '', day DATE NOT NULL, cover_from VARCHAR(7) NOT NULL DEFAULT '',
           cover_n INTEGER NOT NULL DEFAULT 1, created_at TIMESTAMP NOT NULL DEFAULT NOW(), deleted_at TIMESTAMP)""",
        """CREATE TABLE IF NOT EXISTS so_tien_cover (receipt_id INTEGER PRIMARY KEY, cover_from VARCHAR(7) NOT NULL,
           cover_n INTEGER NOT NULL DEFAULT 1)""",
        """CREATE TABLE IF NOT EXISTS so_chot (id SERIAL PRIMARY KEY, amount BIGINT NOT NULL, parts TEXT NOT NULL, snap TEXT NOT NULL,
           rid INTEGER, note TEXT NOT NULL DEFAULT '', at TIMESTAMP NOT NULL, deleted_at TIMESTAMP)""",
    ):
        _xdb.session.execute(text(sql))
    _xdb.session.commit()
    ST_READY = True
    # Dec 6 (owner: "gộp chung vào Nộp & Chi"): thu / chi / tiền nhà typed here before became Thu chi rows → one ledger
    try:
        for r in _xdb.session.execute(text("""SELECT id, unit, typ, cat, amount, note, day, cover_from, cover_n FROM so_tien
                WHERE deleted_at IS NULL AND typ IN ('thu', 'chi', 'nha')""")).fetchall():
            # claim the row first (4 gunicorn workers may run this at the same time → only one moves it)
            got = _xdb.session.execute(text("UPDATE so_tien SET deleted_at = NOW() WHERE id = :i AND deleted_at IS NULL"),
                                       {'i': r[0]}).rowcount
            _xdb.session.commit()
            if not got:
                continue
            _chi_ensure(_xdb)
            rid = st_add_receipt(_xdb, r[1], r[2], int(r[4]), r[3], r[5], r[6].strftime('%Y-%m-%d'), r[7], r[8])
            _xdb.session.execute(text("UPDATE so_tien SET note = note || :n WHERE id = :i"), {'n': f' → Thu chi #{rid}', 'i': r[0]})
            _xdb.session.commit()
    except Exception as e:
        _xdb.session.rollback()
        print(f'⚠️ so_tien → Thu chi: {e}')


ST_APT = {'tn': 'Thọ Nhuộm', 'hm': 'Hàng Muối', 'hb': 'Hàng Bạc', 'hbe': 'Hàng Bè', 'hv': 'Hội Vũ', 'chung': '3 căn chung'}


def st_add_receipt(_xdb, unit, typ, amount, cat, note, day, cover_from='', cover_n=1):
    """A thu / chi / tiền nhà typed in the book → a Thu chi row (căn = the place) + its rent months → its id."""
    kind = 'thu' if typ == 'thu' else 'chi'
    cat = 'Thuê nhà' if typ == 'nha' else (cat or '')
    note = (note or '').strip()[:300] or cat or ('Thu' if kind == 'thu' else 'Chi')
    now = _vn_now().replace(tzinfo=None, microsecond=0)
    at = datetime.combine(datetime.strptime(day, '%Y-%m-%d').date(), now.time())
    rid = _xdb.session.execute(text("""INSERT INTO chi_receipts (at, amount, to_name, to_bank, note, tx_code, chat_id, sender, apt,
        payer, kind, cat, book) VALUES (:at, :a, '', '', :n, '', '', 'Sổ thu chi', :apt, '', :k, :c, :b) RETURNING id"""),
        {'at': at, 'a': int(amount), 'n': note, 'apt': st_apt_map()[unit], 'k': kind, 'c': cat or None,
         'b': chi_guess_book(kind, cat, note)}).scalar()
    if typ == 'nha':
        _xdb.session.execute(text("""INSERT INTO so_tien_cover (receipt_id, cover_from, cover_n) VALUES (:r, :f, :n)
            ON CONFLICT (receipt_id) DO UPDATE SET cover_from = EXCLUDED.cover_from, cover_n = EXCLUDED.cover_n"""),
            {'r': rid, 'f': cover_from or day[:7], 'n': max(1, min(36, int(cover_n or 1)))})
    _xdb.session.commit()
    return rid


def st_unit_of_apt(apt, day=None):
    """The book of a Thu chi row's căn; None = not known (no căn / 'Chung') → listed as "chưa rõ sổ", not counted.
    `day` = the row's day: before DEP_SPLIT_DAY (p15, Dec 17) Hàng Bạc / Hàng Bè / Hội Vũ / 3 căn chung = the old shared book;
    from it each apartment is its own book and "3 căn chung" is not a book any more (chưa rõ sổ → pick the apartment).
    A p23 sổ riêng has one place: every row is in it."""
    if sr_cfg():
        return st_units()[0][0]
    a = _fold(apt or '')
    if 'tho nhuom' in a:
        return 'tn'
    if 'hang muoi' in a:
        return 'hm'
    old = bool(day) and str(day)[:10] < DEP_SPLIT_DAY
    if any(w in a for w in ('hang bac', 'hang be', 'hoi vu', '3 can')) and old:
        return 'chung'
    for w, k in (('hang bac', 'hb'), ('hang be', 'hbe'), ('hoi vu', 'hv')):
        if w in a:
            return k
    return None


ST_LEGACY_END = '2026-12-07'   # Thu chi rows made before the 3 books, with no căn, were all the Hàng Muối project


def st_rent_words(note, day):
    """Rent months said in the words (owner Dec 6: voice to the Zalo bot) → (first month, number of months) or None.
    "tiền nhà Hàng Muối 3 tháng" → (month paid, 3) · "tiền nhà tháng 1" → (that month, 1) · "6 tháng từ tháng 12" → (12, 6)."""
    f = _fold(note or '')
    n = _st_re.search(r'(?:^|[^\d])(\d{1,2}) ?thang\b', f)
    m = _st_re.search(r'thang ?(\d{1,2})\b', f)
    n = int(n.group(1)) if n and 1 <= int(n.group(1)) <= 24 else 0
    mo = int(m.group(1)) if m and 1 <= int(m.group(1)) <= 12 else 0
    if not n and not mo:
        return None
    start = day[:7]
    if mo:                                   # the year that puts this month nearest to the day it was paid
        y = int(day[:4])
        start = min((f'{yy:04d}-{mo:02d}' for yy in (y - 1, y, y + 1)),
                    key=lambda k: abs((int(k[:4]) * 12 + int(k[5:])) - (y * 12 + int(day[5:7]))))
    return start, max(1, n)


def st_receipt_type(kind, cat):
    """What a Thu chi row is in this book: thu / chi / nha / von, or None (a loan, a tenant's deposit … not income)."""
    cat = cat or ''
    if kind == 'thu':
        return None if cat in _RC_SKIP_THU else 'thu'
    if cat == 'Thuê nhà':
        return 'nha'
    return 'von' if cat in _RC_VON else 'chi'


def st_item_type(kind, cat, unit):
    """thu / chi / nha / von, or 'vay' (money in that is not income: loans, góp vốn, a tenant's deposit) — the one rule
    used by the books (st_compute) and by Nộp & Chi (each /api/chi/list item's `mt`). Set-up hạng mục are vốn only for
    Hàng Muối; for a running place they are a cost of the month (cọc nhà / môi giới stay vốn)."""
    typ = st_receipt_type(kind, cat) or 'vay'
    if typ == 'von' and unit not in st_von_units() and (cat or '') not in ('Cọc nhà', 'Môi giới'):
        typ = 'chi'
    return typ


def _st_month_add(m, n):
    y, mo = int(m[:4]), int(m[5:7]) - 1 + n
    return f'{y + mo // 12:04d}-{mo % 12 + 1:02d}'


def st_spread(amount, start, n):
    """{month: part} — rent paid for n months from `start` (YYYY-MM), whole đồng, the last month takes the rest."""
    n = max(1, int(n or 1))
    part = int(amount) // n
    out = {_st_month_add(start, i): part for i in range(n)}
    out[_st_month_add(start, n - 1)] += int(amount) - part * n
    return out


def st_compute(dep_rows, receipts, entries, covers, pct, today):
    """The whole book, pure (tests feed it rows). dep_rows = p15 _dep_book rows; receipts = (id, kind, cat, amount, apt,
    payer, day, note, to_name); entries = so_tien rows as dicts; covers = {receipt_id: (from, n)}; pct = {unit: % owner}."""
    cur = today[:7]
    U = {k: {'m': _st_dd(lambda: _st_dd(int)), 'items': [], 'rent': [], 'unknown_payer': 0} for k, _, _ in st_units()}
    for r in dep_rows:                                   # 📒 Sổ nộp tiền: pots tn / chung — summed + listed in the book
        if r['pot'] in U:
            U[r['pot']]['m'][r['month']]['ck' if r.get('ck') else 'nop'] += r['amount']
            U[r['pot']]['items'].append({'src': 'nop', 'id': r.get('id'), 'typ': 'thu', 'ck': bool(r.get('ck')),
                                         'cat': 'Khách chuyển khoản' if r.get('ck') else 'Tiền mặt đã nộp',
                                         'amount': r['amount'], 'day': r.get('day') or r['month'] + '-01',
                                         'note': (r.get('note') or '').replace('💳 ', '', 1), 'time': '' if r.get('ck') else (r.get('at') or '')[:5]})
    for (rid, kind, cat, amount, apt, payer, day, note, to_name) in receipts:     # 📒 Thu chi rows
        u, amount = st_unit_of_apt(apt, day), int(amount)
        typ = st_item_type(kind, cat, u) if u else 'vay'
        if not u or typ == 'vay':
            continue
        who = 'ti' if _fold(payer or '').replace(' ', '') in ('ati', 'anhti') else 'me'
        it = {'src': 'thuchi', 'id': rid, 'typ': typ, 'cat': cat or '', 'amount': amount, 'day': day,
              'note': ' · '.join(x for x in (to_name or '', note or '') if x)[:160], 'who': who}
        if typ == 'nha':
            said = None if rid in covers else st_rent_words(note, day)
            cf, cn = covers.get(rid) or said or (day[:7], 1)
            it.update(cover_from=cf, cover_n=cn, cover_set=rid in covers or bool(said))
        elif typ == 'von' and not (payer or '').strip():
            U[u]['unknown_payer'] += amount
        U[u]['items'].append(it)
    for e in entries:                                    # 💼 typed here
        if e['unit'] in U:
            U[e['unit']]['items'].append({'src': 'so', **e})
    out = {}
    for k, _, _ in st_units():
        X, p_me = U[k], max(0, min(100, int(pct.get(k, st_pct_default().get(k, 100)))))
        M, von = X['m'], {'me': 0, 'ti': 0}
        rut = {'me': 0, 'ti': 0}
        for it in X['items']:
            mon, a = it['day'][:7], it['amount']
            if it['src'] == 'nop':                       # already summed above
                continue
            if it['typ'] == 'nha':
                # owner Dec 7 ("tổng nộp Thọ Nhuộm là 56 tr … cần xem xét và làm đúng"): money is counted when it really
                # goes out — 56,6 tr in − 44 tr rent paid = 12,6 tr really left to share (spreading it over T12 + T1
                # showed 34,6 tr "to share", more than the money there). The months it pays for = paid-until only.
                it['alloc'] = st_spread(a, it.get('cover_from') or mon, it.get('cover_n') or 1)
                M[mon]['nha'] += a
                X['rent'].append(it)
            elif it['typ'] == 'von':
                M[mon]['von_' + (it.get('who') or 'me')] += a
            elif it['typ'] == 'rut':
                M[mon]['rut_' + (it.get('who') or 'me')] += a
            else:
                M[mon][it['typ']] += a
        ms = sorted(m for m in M if m <= cur)
        if ms:                                           # every month from the first one to now, none skipped
            m, allm = ms[0], []
            while m <= cur:
                allm.append(m)
                m = _st_month_add(m, 1)
            ms = allm
        months, cl, cv, prev, chia = [], 0, 0, 0, {'me': 0, 'ti': 0}
        for m in ms:
            x = M[m]
            vao, ra = x['nop'] + x['ck'] + x['thu'], x['nha'] + x['chi']
            lai = vao - ra
            cl += lai
            cv += x['von_me'] + x['von_ti']
            von['me'] += x['von_me']
            von['ti'] += x['von_ti']
            rut['me'] += x['rut_me']
            rut['ti'] += x['rut_ti']
            dist = max(0, cl - cv)
            split = dist - prev
            prev = dist
            s_me = round(split * p_me / 100)
            chia['me'] += s_me
            chia['ti'] += split - s_me
            months.append({'month': m, 'nop': x['nop'], 'ck': x['ck'], 'thu': x['thu'], 'nha': x['nha'], 'chi': x['chi'],
                           'vao': vao, 'ra': ra, 'lai': lai, 'von': x['von_me'] + x['von_ti'], 'chia': split,
                           'chia_me': s_me, 'chia_ti': split - s_me, 'con_hoan': max(0, cv - cl)})
        hoan = min(max(cl, 0), cv)
        hoan_me = round(hoan * von['me'] / cv) if cv else 0
        people = {w: {'von': von[w], 'hoan': (hoan_me if w == 'me' else hoan - hoan_me), 'chia': chia[w], 'rut': rut[w]}
                  for w in ('me', 'ti')}
        for w in people:
            P = people[w]
            P['con_nhan'] = P['hoan'] + P['chia'] - P['rut']
        covered = sorted({mm for it in X['rent'] for mm in it['alloc']})
        last = max(X['rent'], key=lambda it: (it['day'], it.get('id') or 0)) if X['rent'] else None
        rent = {'paid_until': covered[-1] if covered else '', 'months': covered,
                'unset': [{'id': it['id'], 'amount': it['amount'], 'day': it['day']} for it in X['rent']
                          if it['src'] == 'thuchi' and not it.get('cover_set')],
                'monthly': (last['amount'] // max(1, int(last.get('cover_n') or 1))) if last else 0,
                'last': {'day': last['day'], 'amount': last['amount'], 'cover_from': last.get('cover_from'),
                         'cover_n': last.get('cover_n')} if last else None,
                'this_month': cur in covered, 'next_month': _st_month_add(cur, 1) in covered}
        X['items'].sort(key=lambda it: (it['day'], it.get('time') or '', it.get('id') or 0), reverse=True)
        out[k] = {'months': months[::-1], 'items': X['items'], 'rent': rent, 'pct_me': p_me, 'people': people,
                  'von': cv, 'lai_cum': cl, 'hoan': hoan, 'con_hoan': max(0, cv - cl), 'unknown_payer': X['unknown_payer']}
    return out


def so_tien_data(_xdb):
    _st_ensure(_xdb)
    _dep_ensure(_xdb)
    today = _vn_now().strftime('%Y-%m-%d')
    dep = _dep_book(_xdb)
    try:
        receipts = [(r[0], r[1] or 'chi', r[2] or '', int(r[3] or 0), r[4] or '', r[5] or '', r[6].strftime('%Y-%m-%d'),
                     r[7] or '', r[8] or '')
                    for r in _xdb.session.execute(text("""SELECT id, kind, cat, amount,
                        CASE WHEN COALESCE(apt, '') = '' AND created_at < :le THEN 'Hàng Muối' ELSE COALESCE(apt, '') END,
                        payer, COALESCE(at, created_at), note, to_name FROM chi_receipts
                        WHERE COALESCE(book, '') <> 'rieng' AND amount > 0"""), {'le': st_legacy_end()})]
    except Exception:                                    # the Thu chi tables not made yet (fresh DB)
        _xdb.session.rollback()
        receipts = []
    entries = [{'id': r[0], 'unit': r[1], 'typ': r[2], 'cat': r[3], 'amount': int(r[4]), 'who': r[5], 'note': r[6],
                'day': r[7].strftime('%Y-%m-%d'), 'cover_from': r[8] or r[7].strftime('%Y-%m'), 'cover_n': r[9] or 1}
               for r in _xdb.session.execute(text("""SELECT id, unit, typ, cat, amount, who, note, day, cover_from, cover_n
                   FROM so_tien WHERE deleted_at IS NULL ORDER BY day, id"""))]
    covers = {r[0]: (r[1], r[2]) for r in _xdb.session.execute(text("SELECT receipt_id, cover_from, cover_n FROM so_tien_cover"))}
    pct = {**st_pct_default(), **(_zbot_get(_xdb, 'so_tien_pct') or {})}
    unplaced = [{'id': r[0], 'kind': r[1], 'amount': r[3], 'day': r[6], 'note': (r[8] + ' · ' if r[8] else '') + r[7][:80]}
                for r in receipts if st_receipt_type(r[1], r[2]) and not st_unit_of_apt(r[4], r[6])]
    return {'today': today, 'units': [{'key': k, 'name': n, 'sub': s} for k, n, s in st_units()], 'people': st_people(),
            'cats': ST_CATS, 'unplaced': unplaced, 'data': st_compute(dep, receipts, entries, covers, pct, today)}


# ── 🤝 Chốt sổ với công ty (owner Dec 29: "sau khi tiền về tài khoản của tôi đã nộp cho công ty rồi thì cần có một nút để xác nhận …
# và sau khi tôi nộp vào nữa thì hệ thống cập nhật để tôi biết tôi sẽ chốt sổ với công ty bao nhiêu tiền nữa") ──────────────────
# Công ty = the partnership books Thọ Nhuộm + Hàng Muối. The owner holds the money received and pays the costs out of it, so
#   cần chốt = (every đồng in − out of the two books, the page's "Còn lại") − everything settled before.
# Only the running total decides, so a row added / changed late corrects the next amount by itself. `snap` = the books at the
# moment of a chốt → "mới từ lần chốt trước". A chốt never writes a Thu chi row (typed as "vốn góp" the same money counts twice).
# `rid`: the Dec 21 chốt WAS typed as such a vốn row (chi_receipts id) → it counts only while that row is in the book.
CHOT_KEYS = ('tn', 'hm')


def chot_books(_xdb):
    """{place: {dt: tiền phòng, gop: other money in, ra: money out}} from the start — the same count as the page's cashOf()."""
    B = {k: {'dt': 0, 'gop': 0, 'ra': 0} for k in CHOT_KEYS}
    for r in _dep_book(_xdb):
        if r['pot'] in B:
            B[r['pot']]['dt'] += int(r['amount'])
    for kind, amount, apt, at, old in _xdb.session.execute(text("""SELECT kind, amount, apt, at,
            COALESCE(apt, '') = '' AND created_at < :le FROM chi_receipts WHERE COALESCE(book, '') <> 'rieng'"""), {'le': st_legacy_end()}):
        k = 'hm' if old else st_unit_of_apt(apt, at)
        if k in B:
            B[k]['gop' if kind == 'thu' else 'ra'] += int(amount or 0)
    return B


def chot_compute(B, chots):
    """Pure. chots = [{amount, parts, snap, …}] oldest first → what is new since the last one + what is still to settle."""
    con = lambda x: x['dt'] + x['gop'] - x['ra']
    done = {k: sum(int(c['parts'].get(k, 0)) for c in chots) for k in CHOT_KEYS}
    snap = chots[-1]['snap'] if chots else {k: {'dt': 0, 'gop': 0, 'ra': 0} for k in CHOT_KEYS}
    out = {k: {**{f: B[k][f] - snap[k][f] for f in ('dt', 'gop', 'ra')}, 'cu': con(snap[k]) - done[k], 'due': con(B[k]) - done[k]}
           for k in CHOT_KEYS}
    out['all'] = {f: sum(out[k][f] for k in CHOT_KEYS) for f in ('dt', 'gop', 'ra', 'cu', 'due')}
    return {'rows': out, 'con': sum(con(B[k]) for k in CHOT_KEYS), 'done': sum(done.values())}


def chot_split(amount, due):
    """An amount handed over → its part per book: exactly what each owes when it is the whole sum, else Thọ Nhuộm first."""
    if amount == due['tn'] + due['hm']:
        return {'tn': due['tn'], 'hm': due['hm']}
    tn = max(0, min(amount, due['tn']))
    return {'tn': tn, 'hm': amount - tn}


def chot_items(_xdb, last, rows):
    """What the card's rows are made of since the last chốt (owner Dec 29: "bấm vào đây để xem những khoản chi sau lần chốt đó"):
    {dt | gop | ra: [{k, day, amount, t, s, id, img}]} newest first. New = SAVED after the chốt (created_at is UTC), whatever day it
    carries; a transfer has no saving time → its check-in day. What an old row's change / delete moved = one "khoản cũ" line, so
    every list adds up to its row."""
    out = {'dt': [], 'gop': [], 'ra': []}
    at = datetime.strptime(last['at'], '%H:%M %d/%m/%Y') if last else datetime(2000, 1, 1)
    utc, rid = at - timedelta(hours=7), (last or {}).get('rid') or 0
    new_dep = {r[0] for r in _xdb.session.execute(text("SELECT id FROM cash_deposits WHERE created_at > :t"), {'t': utc})}
    for r in _dep_book(_xdb):
        if r['pot'] in CHOT_KEYS and (r['day'] > f'{at:%Y-%m-%d}' if r['ck'] else r['id'] in new_dep):
            out['dt'].append({'k': r['pot'], 'day': r['day'], 'amount': int(r['amount']), 't': r['note'] or '💵 Tiền mặt nộp',
                              's': 'Khách chuyển khoản' if r['ck'] else 'Tiền mặt', 'id': None, 'img': False})
    for i, kind, amount, apt, d, old, cat, to, note, payer, img in _xdb.session.execute(text("""SELECT id, kind, amount, apt, at,
            COALESCE(apt, '') = '' AND created_at < :le, cat, to_name, note, payer, image IS NOT NULL FROM chi_receipts
            WHERE COALESCE(book, '') <> 'rieng' AND created_at > :t AND id <> :r ORDER BY at DESC"""), {'le': st_legacy_end(), 't': utc, 'r': rid}):
        k = 'hm' if old else st_unit_of_apt(apt, d)
        if k in CHOT_KEYS:
            out['gop' if kind == 'thu' else 'ra'].append({'k': k, 'day': f'{d:%Y-%m-%d}', 'amount': int(amount or 0), 't': note or to or cat or '—',
                's': ' · '.join(x for x in (cat, to if note else '', payer and payer + ' trả') if x), 'id': i, 'img': bool(img)})
    for f, L in out.items():
        for k in CHOT_KEYS:
            d = rows[k][f] - sum(x['amount'] for x in L if x['k'] == k)
            if d:
                L.append({'k': k, 'day': '', 'amount': d, 't': 'Khoản cũ ghi muộn, sửa hoặc xóa sau lần chốt', 's': '', 'id': None, 'img': False})
    return out


def chot_state(_xdb):
    if sr_cfg():
        return None
    rows = []
    for i, amount, parts, snap, rid, note, at, there in _xdb.session.execute(text("""SELECT c.id, c.amount, c.parts, c.snap, c.rid, c.note, c.at,
            EXISTS (SELECT 1 FROM chi_receipts r WHERE r.id = c.rid) FROM so_chot c WHERE c.deleted_at IS NULL ORDER BY c.at, c.id""")):
        parts, snap = json.loads(parts), json.loads(snap)
        gone = rid is not None and not there
        if gone:                                         # its vốn row was deleted: the money is not in the book twice any more
            snap['hm']['gop'] -= int(amount)
            parts = {k: 0 for k in CHOT_KEYS}
        rows.append({'id': i, 'amount': int(amount), 'parts': parts, 'snap': snap, 'rid': rid, 'note': note, 'at': f'{at:%H:%M %d/%m/%Y}'})
    C = chot_compute(chot_books(_xdb), rows)
    last = rows[-1]['id'] if rows else None
    C['items'] = chot_items(_xdb, rows[-1] if rows else None, C['rows'])
    C['list'] = [{**{f: r[f] for f in ('id', 'amount', 'parts', 'note', 'at')}, 'undo': r['id'] == last and r['rid'] is None} for r in reversed(rows)]
    return C


def chot_save(_xdb, amount, expect, note):
    """Settled with the company → (state, error). `expect` = the amount the page showed: a second tap or a new row since = refused."""
    _xdb.session.execute(text('SELECT pg_advisory_xact_lock(872212)'))
    C = chot_state(_xdb)
    if expect != C['rows']['all']['due']:
        _xdb.session.rollback()
        return 'Số cần chốt vừa thay đổi (hoặc đã chốt rồi) — xem lại số mới rồi bấm.'
    _xdb.session.execute(text("INSERT INTO so_chot (amount, parts, snap, note, at) VALUES (:a, :p, :s, :n, :t)"),
                         {'a': amount, 'p': json.dumps(chot_split(amount, {k: C['rows'][k]['due'] for k in CHOT_KEYS})),
                          's': json.dumps(chot_books(_xdb)), 'n': note, 't': _vn_now()})
    _xdb.session.commit()
    return ''


def _st_month_ok(m):
    return bool(_st_re.fullmatch(r'20\d\d-(0[1-9]|1[0-2])', str(m or '')))


@app.route('/so-tien')
def so_tien_page():
    """Dec 7 (owner: "phần Sổ thu chi này không cần thiết, xóa đi vì đã gộp chung với Sổ nộp tiền"): the page is gone —
    Nộp & Chi has it all (book bar, 📚 Tiền nhà / Đầu tư phát sinh, 🤝 Lãi & chia with 🏠 Trả tiền nhà · 💼 Bỏ vốn · 💸 Đã rút ·
    Mấy tháng? · tỉ lệ). Old links land on that book's Lãi & chia."""
    u = request.args.get('u')
    return redirect('/chi-tieu' + (f'?pl={u}' if u in ST_APT else '') + '#lai')


@app.route('/api/sotien', methods=['GET', 'POST'])
def so_tien_api():
    """GET → the whole book. POST {action: add (unit, typ, amount, cat, who, note, day, cover_from, cover_n) | del (id) |
    cover (rid, cover_from, cover_n: months a Thu chi rent row pays for) | pct (unit, me)}."""
    from core.models import db as _xdb
    try:
        if request.method == 'GET':
            D = so_tien_data(_xdb)
            if not request.args.get('brief'):
                D['chot'] = chot_state(_xdb)
            if request.args.get('brief'):                # the 3 rows of the Sổ nộp tiền card on /moi
                cur = D['today'][:7]
                D['data'] = {k: {'month': cur, **{f: next((m[f] for m in X['months'] if m['month'] == cur), 0)
                                                   for f in ('vao', 'ra', 'lai', 'chia_me', 'chia_ti')},
                                 'rent': {f: X['rent'][f] for f in ('paid_until', 'this_month', 'next_month')},
                                 'has_rent': bool(X['rent']['last'])} for k, X in D['data'].items()}
            return jsonify({'success': True, **D})
        _st_ensure(_xdb)
        d = request.get_json(silent=True) or {}
        act = d.get('action')
        units = {k for k, _, _ in st_units()}
        if act == 'add':
            unit, typ = d.get('unit'), d.get('typ')
            amount = int(_st_re.sub(r'\D', '', str(d.get('amount') or '')) or 0)
            if unit not in units or typ not in ST_TYPES:
                return jsonify({'success': False, 'error': 'Chọn nơi và loại khoản'}), 400
            if amount <= 0 or amount > 10_000_000_000:
                return jsonify({'success': False, 'error': 'Gõ số tiền'}), 400
            who = d.get('who') if d.get('who') in st_people() else ''
            if typ in ('von', 'rut') and not who:
                return jsonify({'success': False, 'error': 'Chọn người'}), 400
            day = str(d.get('day') or _vn_now().strftime('%Y-%m-%d'))[:10]
            try:
                datetime.strptime(day, '%Y-%m-%d')
            except ValueError:
                return jsonify({'success': False, 'error': 'Ngày không đúng'}), 400
            if unit in DEP_OLD_POTS and not sr_cfg() and day >= DEP_SPLIT_DAY:      # Dec 17: the old shared book is closed
                return jsonify({'success': False, 'error': 'Sổ 3 căn chung cũ đã khóa — chọn đúng căn (Hàng Bạc / Hàng Bè / Hội Vũ)'}), 400
            cf, cn = day[:7], 1
            if typ == 'nha':
                cf = d.get('cover_from') if _st_month_ok(d.get('cover_from')) else day[:7]
                cn = max(1, min(36, int(d.get('cover_n') or 1)))
            if typ in ('thu', 'chi', 'nha'):              # → the Thu chi book (Nộp & Chi shows it, the bot's rows sit beside it)
                _chi_ensure(_xdb)
                note = str(d.get('note') or '').strip()[:300] or ('Thuê nhà' if typ == 'nha' else str(d.get('cat') or '').strip()[:40]) or ('Thu' if typ == 'thu' else 'Chi')
                st, near = chi_find_dup(_xdb, amount, datetime.combine(datetime.strptime(day, '%Y-%m-%d').date(), _vn_now().time().replace(tzinfo=None)), '',
                                        'thu' if typ == 'thu' else 'chi', note=note)
                if st == 'dup':                            # 🛡 Lưu tapped twice (Dec 21: never the same money twice)
                    _xdb.session.rollback()
                    return jsonify({'success': False, 'error': 'Khoản này vừa ghi rồi: ' + _chi_near_txt(near)}), 409
                rid = st_add_receipt(_xdb, unit, typ, amount, str(d.get('cat') or '').strip()[:40],
                                     str(d.get('note') or ''), day, cf, cn)
                return jsonify({'success': True, 'id': rid, 'src': 'thuchi'})
            i = _xdb.session.execute(text("""INSERT INTO so_tien (unit, typ, cat, amount, who, note, day, cover_from, cover_n)
                VALUES (:u, :t, :c, :a, :w, :n, :d, :cf, :cn) RETURNING id"""),
                {'u': unit, 't': typ, 'c': str(d.get('cat') or '').strip()[:40], 'a': amount, 'w': who,
                 'n': str(d.get('note') or '').strip()[:200], 'd': day, 'cf': cf, 'cn': cn}).scalar()
            _xdb.session.commit()
            return jsonify({'success': True, 'id': i})
        if act == 'del':                                  # kept with deleted_at = the history stays
            n = _xdb.session.execute(text("UPDATE so_tien SET deleted_at = NOW() WHERE id = :i AND deleted_at IS NULL"),
                                     {'i': int(d.get('id') or 0)}).rowcount
            _xdb.session.commit()
            return jsonify({'success': bool(n)})
        if act in ('chot', 'chot_del') and sr_cfg():
            return jsonify({'success': False, 'error': 'Sổ này không có phần chốt với công ty'}), 400
        if act == 'chot':
            amount = int(d.get('amount') or 0)
            if amount <= 0 or amount > 10_000_000_000:
                return jsonify({'success': False, 'error': 'Gõ số tiền đã chốt'}), 400
            err = chot_save(_xdb, amount, int(d.get('expect') or 0), str(d.get('note') or '').strip()[:200])
            return jsonify({'success': not err, 'error': err}), 409 if err else 200
        if act == 'chot_del':                             # ↩ only the last one (kept with deleted_at)
            n = _xdb.session.execute(text("""UPDATE so_chot SET deleted_at = NOW() WHERE id = :i AND rid IS NULL AND deleted_at IS NULL
                AND id = (SELECT id FROM so_chot WHERE deleted_at IS NULL ORDER BY at DESC, id DESC LIMIT 1)"""), {'i': int(d.get('id') or 0)}).rowcount
            _xdb.session.commit()
            return jsonify({'success': bool(n)})
        if act == 'cover':
            if not _st_month_ok(d.get('cover_from')):
                return jsonify({'success': False, 'error': 'Chọn tháng'}), 400
            _xdb.session.execute(text("""INSERT INTO so_tien_cover (receipt_id, cover_from, cover_n) VALUES (:r, :f, :n)
                ON CONFLICT (receipt_id) DO UPDATE SET cover_from = EXCLUDED.cover_from, cover_n = EXCLUDED.cover_n"""),
                {'r': int(d.get('rid') or 0), 'f': d['cover_from'], 'n': max(1, min(36, int(d.get('cover_n') or 1)))})
            _xdb.session.commit()
            return jsonify({'success': True})
        if act == 'pct':
            if d.get('unit') not in units:
                return jsonify({'success': False, 'error': 'Chọn nơi'}), 400
            cur = dict(_zbot_get(_xdb, 'so_tien_pct') or {})
            cur[d['unit']] = max(0, min(100, int(d.get('me') or 0)))
            _zbot_put(_xdb, 'so_tien_pct', cur)
            return jsonify({'success': True})
        return jsonify({'success': False, 'error': 'Không rõ việc cần làm'}), 400
    except (TypeError, ValueError):
        _xdb.session.rollback()
        return jsonify({'success': False, 'error': 'Dữ liệu không đúng'}), 400
    except Exception as e:
        _xdb.session.rollback()
        print(f'❌ so_tien_api: {e}')
        return jsonify({'success': False, 'error': 'Chưa lưu được, thử lại sau ít phút'}), 500
