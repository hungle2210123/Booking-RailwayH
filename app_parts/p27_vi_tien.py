# 👛 Tiền đang ở đâu (owner Dec 29 2026: "nhìn vào những cái bảng này tôi cũng chả biết là tiền bạc như thế nào … tìm cách để sau
# này nhìn vào phần nộp chi này biết được rõ ràng hơn"). The books say what came IN and went OUT; this card says WHO HOLDS the money:
#   me   = 💵 cash handed in + money put into the places − every đồng spent (also 🔒 riêng and "chưa rõ căn") − 🤝 chốt ± Thảo ↔ me
#   thao = 💳 every transfer of a guest (collector THAO LE) − what she paid herself (payer "Chị Thảo") − what was given back to me
# Per PERSON (owner Dec 29: "tính toán đc số tiền còn lại của chị thảo và cả của tôi … khoản đầu tư của tôi 2 bên kia cũng phải trừ
# qua thành 1 mục riêng để xem tôi còn bao nhiêu"). The 3 căn = Hàng Bạc / Hàng Bè / Hội Vũ (+ the old 3 căn chung):
#   mine      = cash of the 3 căn I took − what I put into Hàng Muối / Thọ Nhuộm − costs − riêng ∓ cấn với chị Thảo
#             = the money I hold − what is still to settle with the company (always, tested)
#   thao.rows = transfers she received − what she paid for Hàng Muối / Thọ Nhuộm / the rest ± Thảo ↔ me
#   cấn       = she received transfers of Thọ Nhuộm / Hàng Muối guests (I settle those with A Tí from my hands) and paid some of their
#             costs (their books count it as spent, so that money is still with me)
# Table so_vi, one row = one thing the owner typed (deleted_at = undone):
#   kind 'chuyen'  src/dst in (me, thao)             money moved between the two holders
#   kind 'can'     src = own place, dst = tn | hm    money of Hàng Bạc / Hàng Bè / Hội Vũ put into a partnership place. `rid` = its
#                  "vốn góp" row there (chi_receipts) → counted while that row exists. The page takes it off the src place; me does
#                  not change, and the vốn row is not new money. src 'cu' = money from before the deposit book → only a label.
#   kind 'dem'     the owner counted the real money: amount = counted, book = what the app said. me starts again from it: only what
#                  HAPPENED after that moment is added, so old rows typed late or missing can never disturb it again.
#   kind 'mo'      cash of the 3 căn taken before the deposit book opened (Nov 1–21)
# GET /api/vi → vi_state · POST {action: chuyen | can | dem | del}
VI_READY = False
VI_THAO = ('chi thao', 'thao', 'thao le', 'le thao')          # _fold of a payer = she paid it from her own account
VI_OWN = ('hb', 'hbe', 'hv', 'chung')          # the owner's own places: money may leave them for a partnership place


def _vi_ensure(_xdb):
    global VI_READY
    if VI_READY:
        return
    _xdb.session.execute(text("""CREATE TABLE IF NOT EXISTS so_vi (id SERIAL PRIMARY KEY, kind VARCHAR(8) NOT NULL,
        src VARCHAR(8) NOT NULL DEFAULT '', dst VARCHAR(8) NOT NULL DEFAULT '', amount BIGINT NOT NULL, book BIGINT,
        rid INTEGER, note TEXT NOT NULL DEFAULT '', at TIMESTAMP NOT NULL, created_at TIMESTAMP NOT NULL DEFAULT NOW(),
        deleted_at TIMESTAMP)"""))
    _xdb.session.commit()
    VI_READY = True


def vi_compute(flows, count=None):
    """Pure. flows = [{g, at, amount (signed), …}] · count = {amount, at} the last 🔢 Đếm lại tiền or None.
    → {total, groups: {g: sum}, items: {g: rows}}: with a count only the flows after it are added to the counted money."""
    out, items = {}, {}
    for f in flows:
        if f.get('tho'):                        # paid by chị Thảo: never went through the owner's hands
            continue
        if count and f['at'] <= count['at']:
            continue
        if count and f.get('ati'):              # paid by A Tí out of his own pocket: never the owner's money
            continue
        out[f['g']] = out.get(f['g'], 0) + f['amount']
        items.setdefault(f['g'], []).append(f)
    return {'total': (count['amount'] if count else 0) + sum(out.values()), 'groups': out, 'items': items}


def vi_flows(_xdb, moves):
    """Every đồng in / out of the owner's hands, signed."""
    own = {m['rid'] for m in moves if m['kind'] == 'can' and m['rid']}
    names = {k: n for k, n, _ in st_units()}
    L = [{'g': 'nop', 'at': at, 'amount': int(a), 't': names.get(p, p), 's': note or 'Tiền mặt nộp'}
         for p, a, note, at in _xdb.session.execute(text("""SELECT pot, amount, note, deposited_at FROM cash_deposits
             WHERE note NOT LIKE :mv"""), {'mv': DEP_MOVED_NOTE + '%'})]
    L += [{'g': 'nop', 'at': m['at'], 'amount': m['amount'], 't': '3 căn, trước khi mở sổ', 's': m['note']} for m in moves if m['kind'] == 'mo']
    for i, kind, a, apt, at, old, cat, to, note, payer, book, img in _xdb.session.execute(text("""SELECT id, kind, amount, apt,
            COALESCE(at, created_at + INTERVAL '7 hours'), COALESCE(apt, '') = '' AND created_at < :le, cat, to_name, note, payer,
            COALESCE(book, ''), image IS NOT NULL FROM chi_receipts WHERE amount > 0"""), {'le': st_legacy_end()}):
        if i in own:                            # money of the owner's other places: it never left the owner's hands
            continue
        k = 'hm' if old else st_unit_of_apt(apt, at)
        priv = book == 'rieng'
        g = 'gop' if kind == 'thu' else 'rieng' if priv else 'chi_' + (k if k in ('tn', 'hm') else 'can' if k else 'x')
        L.append({'g': g, 'at': at, 'amount': int(a) * (1 if kind == 'thu' else -1), 'id': i, 'img': bool(img),
                  't': 'Khoản riêng' if priv else note or to or cat or '—', 's': '' if priv else ' · '.join(x for x in (names.get(k, 'Chưa rõ căn'), cat, payer) if x),
                  'k': k, 'tho': kind != 'thu' and _fold(payer or '').strip() in VI_THAO,
                  'ati': kind != 'thu' and _fold(payer or '') in ('a ti', 'anh ti')})
    for a, at, note, parts in _xdb.session.execute(text("""SELECT c.amount, c.at, c.note, c.parts FROM so_chot c WHERE c.deleted_at IS NULL
            AND (c.rid IS NULL OR EXISTS (SELECT 1 FROM chi_receipts r WHERE r.id = c.rid))""")):
        p = json.loads(parts)
        L.append({'g': 'chot', 'at': at, 'amount': -int(a), 't': 'Đã đưa công ty (A Tí)',
                  's': ' · '.join(f"{names.get(k, k)} {_vnd(v)}đ" for k, v in p.items() if v)})
    for m in moves:
        if m['kind'] == 'chuyen':
            L.append({'g': 'thao', 'at': m['at'], 'amount': m['amount'] * (1 if m['dst'] == 'me' else -1),
                      't': 'Chị Thảo đưa lại' if m['dst'] == 'me' else 'Đưa cho chị Thảo', 's': m['note']})
    return L


def vi_state(_xdb):
    """Everything the 👛 card shows (owner only)."""
    _st_ensure(_xdb)
    _dep_ensure(_xdb)
    _chi_ensure(_xdb)
    _vi_ensure(_xdb)
    rows = [{'id': r[0], 'kind': r[1], 'src': r[2], 'dst': r[3], 'amount': int(r[4]), 'book': r[5], 'rid': r[6], 'note': r[7], 'at': r[8]}
            for r in _xdb.session.execute(text("""SELECT v.id, v.kind, v.src, v.dst, v.amount, v.book, v.rid, v.note, v.at FROM so_vi v
                WHERE v.deleted_at IS NULL AND (v.rid IS NULL OR EXISTS (SELECT 1 FROM chi_receipts r WHERE r.id = v.rid))
                ORDER BY v.at, v.id"""))]
    counts = [r for r in rows if r['kind'] == 'dem']
    last = counts[-1] if counts else None
    flows = vi_flows(_xdb, rows)
    W = vi_compute(flows, last)
    day = lambda d: d.strftime('%Y-%m-%d')
    keep = lambda f: {**{k: f[k] for k in ('t', 's', 'amount')}, 'day': day(f['at']), 'id': f.get('id'), 'img': f.get('img', False)}
    items = {g: [keep(f) for f in sorted(L, key=lambda f: f['at'], reverse=True)] for g, L in W['items'].items() if g != 'rieng'}   # 🔒 total only
    first = _xdb.session.execute(text("SELECT MIN(deposited_at) FROM cash_deposits")).scalar() or _vn_now()
    ck = _dep_ck_rows(_xdb, first.strftime('%Y-%m') + '-01')
    mon = {}
    for r in ck:
        m = mon.setdefault(r['day'][:7], {})
        m[r['pot']] = m.get(r['pot'], 0) + r['amount']
    back = sum(m['amount'] * (1 if m['dst'] == 'me' else -1) for m in rows if m['kind'] == 'chuyen')
    got = sum(r['amount'] for r in ck)
    can = [{'src': m['src'], 'dst': m['dst'], 'amount': m['amount'], 'day': day(m['at'])} for m in rows if m['kind'] == 'can' and m['src'] in VI_OWN]
    # 🙋 mine and 👩 hers, line by line
    srt = lambda L: [keep(f) for f in sorted(L, key=lambda f: f['at'], reverse=True)]
    paid = [{**f, 'amount': -f['amount']} for f in flows if f.get('tho')]
    names = {k: n for k, n, _ in st_units()}

    def line(out, key, label, v, its=None):
        if v or its:
            out.append({'k': key, 'l': label, 'v': v, 'items': its})
    add = lambda out, key, label, sign, L: line(out, key, label, sign * sum(x['amount'] for x in L), srt([{**x, 'amount': sign * x['amount']} for x in L]))
    mv = lambda t, L: [{'at': m['at'], 'amount': m['amount'], 't': t, 's': m['note']} for m in L]
    can_to = lambda d: [m for m in rows if m['kind'] == 'can' and m['dst'] == d]
    mine, hers = [], []
    add(mine, 'cash', '💵 Tiền mặt 3 căn tôi đã thu', 1, [{'at': at, 'amount': int(a), 't': names.get(p, p), 's': note or ''}
        for p, a, note, at in _xdb.session.execute(text("SELECT pot, amount, note, deposited_at FROM cash_deposits WHERE pot = ANY(:p) AND note NOT LIKE :mv"),
                                                   {'p': list(VI_OWN), 'mv': DEP_MOVED_NOTE + '%'})]
        + mv('3 căn, trước khi mở sổ', [m for m in rows if m['kind'] == 'mo']))
    for d in ('hm', 'tn'):
        add(mine, 'bo' + d, f'🔨 Tôi đã đầu tư vào {names[d]}', -1, mv(f'Lấy từ 3 căn bỏ vào {names[d]}', can_to(d)))
    add(mine, 'chi', '🏠 Chi cho 3 căn', -1, [{**f, 'amount': -f['amount']} for f in flows if f['g'] == 'chi_can' and not f.get('tho')])
    add(mine, 'x', '❔ Chi chưa ghi căn nào', -1, [{**f, 'amount': -f['amount']} for f in flows if f['g'] == 'chi_x' and not f.get('tho')])
    line(mine, 'rieng', '🔒 Chi riêng', sum(f['amount'] for f in flows if f['g'] == 'rieng' and not f.get('tho')))
    co = {p: sum(r['amount'] for r in ck if r['pot'] == p) for p in CHOT_KEYS}
    ung = {p: sum(f['amount'] for f in paid if f['k'] == p) for p in CHOT_KEYS}
    line(mine, 'cn', '↔ Cấn với chị Thảo', sum(ung.values()) - sum(co.values()),
         [{'t': f'Khách {names[p]} chuyển vào chị Thảo, tôi chốt thay với A Tí', 's': '', 'amount': -co[p]} for p in CHOT_KEYS if co[p]]
         + [{'t': f'Chị Thảo trả giúp {names[p]}', 's': '', 'amount': ung[p]} for p in CHOT_KEYS if ung[p]])
    line(mine, 'back', '↔ Tiền qua lại với chị Thảo', back, items.get('thao'))
    company = chot_state(_xdb)['rows']['all']['due']
    left = W['total'] - company
    if last:                                    # the real money was counted: whatever the lines can not explain
        line(mine, 'lech', '🔢 Lệch khi đếm lại tiền', left - sum(x['v'] for x in mine))
    grp = lambda ps: [{'t': f"{names.get(p, p)} · tháng {int(k[5:])}", 's': '', 'amount': mon[k][p]} for k in sorted(mon, reverse=True) for p in ps if mon[k].get(p)]
    for key, label, ps in (('ck3', '💳 Khách 3 căn chuyển khoản', VI_OWN), ('ckc', '💳 Khách Thọ Nhuộm, Hàng Muối chuyển khoản', CHOT_KEYS)):
        L = grp(ps)
        line(hers, key, label, sum(x['amount'] for x in L), L)
    for d in ('hm', 'tn'):
        add(hers, 'p' + d, f'🔨 Chị Thảo đã trả cho {names[d]}', -1, [f for f in paid if f['k'] == d])
    add(hers, 'px', '🧾 Chị Thảo trả lương, chi khác', -1, [f for f in paid if f['k'] not in CHOT_KEYS])
    line(hers, 'back', '↔ Tiền qua lại với tôi', -back)
    # 💰 who put the money into Hàng Muối
    owner = {_fold(r[0]) for r in _xdb.session.execute(text("""SELECT DISTINCT r.payer FROM so_vi v JOIN chi_receipts r ON r.id = v.rid
        WHERE v.kind = 'can' AND COALESCE(r.payer, '') <> ''"""))}     # the owner's own name, never in the code
    moved, von = {m['rid']: m['src'] for m in rows if m['kind'] == 'can'}, []
    for i, a, at, payer, cat, note in _xdb.session.execute(text("""SELECT id, amount, COALESCE(at, created_at), payer, cat, note
            FROM chi_receipts WHERE kind = 'thu' AND amount > 0 AND COALESCE(book, '') <> 'rieng' AND apt = 'Hàng Muối' ORDER BY at DESC""")):
        f = _fold(payer or '')
        w = 'ati' if f in ('a ti', 'anh ti') else 'thao' if f in VI_THAO else 'me' if i in moved or f in owner and cat in _RC_SKIP_THU - {'Cọc khách thuê'} else \
            'vay' if cat in ('Gia đình góp / cho mượn', 'Tiền mượn (phải trả)') else 'khach'
        von.append({'w': w, 'amount': int(a), 'day': day(at), 't': note or cat or '—', 's': 'Tiền 3 căn' if i in moved else cat or ''})
    von += [{**x, 'w': 'thao', 's': 'Chị Thảo trả thẳng'} for x in srt([f for f in paid if f['k'] == 'hm'])]
    log = [{'id': m['id'], 'kind': m['kind'], 'src': m['src'], 'dst': m['dst'], 'amount': m['amount'], 'book': m['book'], 'note': m['note'],
            'day': day(m['at']), 'undo': m['kind'] != 'dem' or m is last} for m in reversed(rows)]
    return {'mine': {'left': left, 'rows': mine}, 'company': company, 'total': W['total'], 'groups': W['groups'], 'items': items, 'since': first.strftime('%Y-%m') + '-01',
            'count': last and {'amount': last['amount'], 'book': last['book'], 'day': day(last['at']), 'time': last['at'].strftime('%H:%M')},
            'thao': {'got': got, 'back': back, 'paid': sum(f['amount'] for f in paid), 'paid_items': srt(paid),
                     'left': got - back - sum(f['amount'] for f in paid), 'rows': hers, 'months': [{'m': k, 'v': mon[k]} for k in sorted(mon, reverse=True)]},
            'von': von, 'can': can, 'log': log, 'today': _vn_now().strftime('%Y-%m-%d')}


@app.route('/api/vi', methods=['GET', 'POST'])
def vi_api():
    """GET → the 👛 Tiền đang ở đâu card. POST {action: chuyen (src, dst: me|thao) | can (src: own place, dst: tn|hm) — amount, day, note |
    dem (amount, expect = the number the page showed) | del (id)}."""
    from core.models import db as _xdb
    if sr_cfg():
        return jsonify({'success': False, 'error': 'Không có ở sổ này'}), 404
    bad = lambda msg, code=400: (_xdb.session.rollback(), (jsonify({'success': False, 'error': msg}), code))[1]
    try:
        if request.method == 'GET':
            return jsonify({'success': True, **vi_state(_xdb)})
        for f in (_st_ensure, _dep_ensure, _chi_ensure, _vi_ensure):
            f(_xdb)
        d = request.get_json(silent=True) or {}
        act, src, dst = d.get('action'), str(d.get('src') or ''), str(d.get('dst') or '')
        _xdb.session.execute(text('SELECT pg_advisory_xact_lock(872213)'))
        if act == 'del':
            r = _xdb.session.execute(text("""UPDATE so_vi SET deleted_at = NOW() WHERE id = :i AND deleted_at IS NULL AND (kind <> 'dem'
                OR id = (SELECT id FROM so_vi WHERE kind = 'dem' AND deleted_at IS NULL ORDER BY at DESC, id DESC LIMIT 1))
                RETURNING kind, rid"""), {'i': int(d.get('id') or 0)}).fetchone()
            if r and r[0] == 'can' and r[1]:    # only the vốn row this button wrote itself goes with it
                _xdb.session.execute(text("DELETE FROM chi_receipts WHERE id = :r AND sender = 'Chuyển tiền'"), {'r': r[1]})
            _xdb.session.commit()
            return jsonify({'success': bool(r)})
        amount = int(re.sub(r'\D', '', str(d.get('amount') or '')) or 0)
        if amount > 10_000_000_000 or (amount <= 0 and not (act == 'dem' and str(d.get('amount')) == '0')):
            return bad('Gõ số tiền')
        now, note = _vn_now().replace(tzinfo=None, microsecond=0), str(d.get('note') or '').strip()[:200]
        put = lambda **v: _xdb.session.execute(text("""INSERT INTO so_vi (kind, src, dst, amount, book, rid, note, at)
            VALUES (:kind, :src, :dst, :amount, :book, :rid, :note, :at) RETURNING id"""),
            {'src': '', 'dst': '', 'book': None, 'rid': None, 'note': note, 'at': now, 'amount': amount, **v}).scalar()
        if act == 'dem':
            book = vi_state(_xdb)['total']
            if int(d.get('expect') if d.get('expect') is not None else -1) != book:
                return bad('Số theo sổ vừa thay đổi — xem lại số mới rồi lưu.', 409)
            i = put(kind='dem', book=book)
            _xdb.session.commit()
            return jsonify({'success': True, 'id': i, 'diff': amount - book})
        if act not in ('chuyen', 'can'):
            return bad('Không rõ việc cần làm')
        if not ((act == 'chuyen' and {src, dst} == {'me', 'thao'}) or (act == 'can' and src in VI_OWN and dst in CHOT_KEYS)):
            return bad('Chọn tiền đi từ đâu, sang đâu')
        try:
            at = datetime.combine(datetime.strptime(str(d.get('day') or now.strftime('%Y-%m-%d'))[:10], '%Y-%m-%d').date(), now.time())
        except ValueError:
            return bad('Ngày không đúng')
        if at.date() > now.date():
            return bad('Ngày chưa tới')
        if _xdb.session.execute(text("""SELECT 1 FROM so_vi WHERE deleted_at IS NULL AND kind = :k AND src = :s AND dst = :d AND amount = :a
                AND at::date = :t AND created_at > NOW() - INTERVAL '2 minutes'"""), {'k': act, 's': src, 'd': dst, 'a': amount, 't': at.date()}).scalar():
            return bad('Khoản này vừa ghi rồi', 409)                  # 🛡 tapped twice = once
        rid = None
        if act == 'can':                        # the receiving place gets its "vốn góp" row, the same way the owner typed them before
            names = {k: n for k, n, _ in st_units()}
            who = _xdb.session.execute(text("""SELECT r.payer FROM so_vi v JOIN chi_receipts r ON r.id = v.rid
                WHERE v.kind = 'can' AND COALESCE(r.payer, '') <> '' ORDER BY v.id LIMIT 1""")).scalar() or ''
            rid = _xdb.session.execute(text("""INSERT INTO chi_receipts (at, amount, to_name, to_bank, note, tx_code, chat_id, sender, apt,
                payer, kind, cat, book) VALUES (:at, :a, '', '', :n, '', '', 'Chuyển tiền', :apt, :p, 'thu', 'Vốn đầu tư / vay', 'ps') RETURNING id"""),
                {'at': at, 'a': amount, 'n': f'Lấy từ {names[src]}' + (f' · {note}' if note else ''), 'apt': st_apt_map()[dst], 'p': who}).scalar()
        i = put(kind=act, src=src, dst=dst, rid=rid, at=at)
        _xdb.session.commit()
        return jsonify({'success': True, 'id': i})
    except (TypeError, ValueError):
        return bad('Dữ liệu không đúng')
    except Exception as e:
        _xdb.session.rollback()
        print(f'❌ vi_api: {e}')
        return jsonify({'success': False, 'error': 'Chưa làm được, thử lại sau ít phút'}), 500
