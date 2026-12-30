# 💰 Tiền (owner Dec 25 2026: "mỗi lần kiểm tra số tiền phải lướt dài … rất là rối … làm lại cả phần thu tiền, nộp tiền, check
# khách đã trả hay chưa", mock-up approved). ONE way for every guest:  Chưa trả → 📦 Trong hộp → 🏦 Đã nộp  (a transfer = done).
#   POST /api/moi/paid  the guest paid: cash → in the box of the apartment (payment_marks.claimed_at + claim_amount), bank →
#                       collected at once into Thảo Lê's account; disc = the rest is a discount (the room price goes down)
#   POST /api/moi/nop   the owner empties one or several boxes = one bank deposit (cash_deposits rows sharing `batch`); the
#                       chosen guests become collected (LOC LE) by themselves — no "Đã thu cả", no "Chốt sổ" any more
#   GET  /api/moi/nop   every deposit, newest first, one entry per trip to the bank (search a bank amount → which apartment)


def _tien_ensure(_xdb):
    _ensure_pay_table()
    _dep_ensure(_xdb)


def tien_left(total, got):
    """What the guest still owes; under 1.000đ = paid (same rule as moi_data 'paid')."""
    left = float(total or 0) - float(got or 0)
    return left if left > 1000 else 0


def tien_box(total, got, claimed_at, claim_amount):
    """(money of this guest lying in the box, what is still not paid at all). claim_amount None = an old tick = everything."""
    left = tien_left(total, got)
    box = min(float(claim_amount) if claim_amount is not None else left, left) if claimed_at else 0
    due = left - box
    return box, (due if due > 1000 else 0)


def _tien_row(_xdb, bid):
    return _xdb.session.execute(text("""
        SELECT b.room_amount, b.collected_amount, b.collector, b.actual_apartment, p.claimed_at, p.claim_amount, p.disc,
               COALESCE(g.full_name, b.guest_name, b.booking_id), b.room_no
        FROM bookings b LEFT JOIN payment_marks p ON p.booking_id = b.booking_id LEFT JOIN guests g ON g.guest_id = b.guest_id
        WHERE b.booking_id = :b FOR UPDATE OF b"""), {'b': bid}).fetchone()


def _tien_set(_xdb, bid, by, **vals):
    """Change booking money columns, with the booking history, in ONE transaction (Dec 30: the history used to commit half a deposit)."""
    record_booking_history(bid, vals, changed_by=by, commit=False)
    _xdb.session.execute(text("UPDATE bookings SET " + ', '.join(f"{k} = :{k}" for k in vals) +
                              ", updated_at = NOW() WHERE booking_id = :b"), {**vals, 'b': bid})


def _tien_log(_xdb, bid, amount, who, tail='', undo=False):
    line = f"{_vn_now().strftime('%H:%M %d/%m')} · {'↩️ Hoàn tác ' if undo else '💰 '}{int(round(amount)):,}đ".replace(',', '.') + f" · {who}{tail}"
    _xdb.session.execute(text("""
        INSERT INTO payment_marks (booking_id, log) VALUES (:b, :l)
        ON CONFLICT (booking_id) DO UPDATE SET log = CONCAT_WS(E'\\n', payment_marks.log, :l), updated_at = NOW()"""), {'b': bid, 'l': line})


def _tien_num(v):
    try:
        return max(int(round(float(v or 0))), 0)
    except (TypeError, ValueError):
        return 0


@app.route('/api/moi/paid', methods=['POST'])
def moi_paid():
    """{booking_id, amount, how: 'cash' | 'bank', disc?: true = the rest is a discount} · {booking_id, undo: true}."""
    from core.models import db as _xdb
    _tien_ensure(_xdb)
    d = request.get_json(silent=True) or {}
    bid = str(d.get('booking_id') or '').strip()
    bad = lambda msg, code=400: (_xdb.session.rollback(), (jsonify({'success': False, 'error': msg}), code))[1]
    r = _tien_row(_xdb, bid) if bid else None
    if not r:
        return bad('Không tìm thấy đặt phòng', 404)
    total, got = float(r[0] or 0), float(r[1] or 0)
    box, due = tien_box(total, got, r[4], r[5])
    if d.get('undo'):
        disc = float(r[6] or 0)
        one = d.get('last') if isinstance(d.get('last'), dict) else None
        if one:                                   # ↩ the bar right after a tap: only THAT payment, earlier ones stay
            amt, dd = _tien_num(one.get('amount')), min(_tien_num(one.get('disc')), disc)
            bank = one.get('how') == 'bank'
            if amt <= 0 or amt > (got if bank else box) + 1:
                return bad('Tiền của khách này vừa được đổi ở máy khác — mở lại để xem', 409)
            back = {'room_amount': total + dd} if dd else {}
            if bank:
                rest = max(got - amt, 0)
                back.update(collected_amount=rest, collector=one.get('prev') if rest and one.get('prev') in ('LOC LE', 'THAO LE') else '')
            if back:
                _tien_set(_xdb, bid, 'tien_undo', **back)
            if bank:
                _tien_log(_xdb, bid, amt, 'THAO LE', undo=True)
            keep = 0 if bank else max(box - amt, 0)
            _xdb.session.execute(text("UPDATE payment_marks SET disc = NULLIF(COALESCE(disc, 0) - :d, 0), "
                                      + ("" if bank else "claim_amount = :k, " + ("" if keep else "claimed_at = NULL, claim_method = NULL, "))
                                      + "updated_at = NOW() WHERE booking_id = :b"), {'d': dd, 'b': bid, **({} if bank else {'k': keep or None})})
            _xdb.session.commit()
            return jsonify({'success': True})
        if box:                                   # still in the box → only the tick goes away
            back = {'room_amount': total + disc} if disc else {}
        elif got > 0:
            back = {'collected_amount': 0, 'collector': ''}
            if disc:
                back['room_amount'] = total + disc
        else:
            return bad('Khách này chưa trả tiền')
        if back:
            _tien_set(_xdb, bid, 'tien_undo', **back)
        if not box:
            _tien_log(_xdb, bid, got, r[2] or 'LOC LE', undo=True)
        _xdb.session.execute(text("UPDATE payment_marks SET claimed_at = NULL, claim_method = NULL, claim_amount = NULL, disc = NULL, "
                                  "updated_at = NOW() WHERE booking_id = :b"), {'b': bid})
        _xdb.session.commit()
        return jsonify({'success': True})
    how, amount = d.get('how'), _tien_num(d.get('amount'))
    if how not in ('cash', 'bank') or amount <= 0:
        return bad('Cần số tiền và cách trả')
    if due <= 0:
        return bad('Khách này đã trả đủ rồi', 409)          # a second tap never counts twice
    if amount > due + 1000:
        return bad(f"Nhiều hơn số còn thiếu ({_vnd(due)}đ)")
    if how == 'cash' and str(r[3] or '') not in DEP_APT_POT:
        return bad('Khách chưa xếp căn — xếp căn trước để biết tiền ở hộp nào')
    disc = round(due - amount) if d.get('disc') and due - amount > 0 else 0
    vals = {'room_amount': total - disc} if disc else {}
    if how == 'bank':
        vals.update(collected_amount=got + amount, collector='THAO LE')
    if vals:
        _tien_set(_xdb, bid, 'tien_paid', **vals)
    if how == 'bank':
        _tien_log(_xdb, bid, amount, 'THAO LE', ' · Chuyển khoản')
    _xdb.session.execute(text("INSERT INTO payment_marks (booking_id) VALUES (:b) ON CONFLICT (booking_id) DO NOTHING"), {'b': bid})
    if how == 'cash':
        _xdb.session.execute(text("UPDATE payment_marks SET claimed_at = NOW(), claim_method = 'cash', claim_amount = :a, updated_at = NOW() "
                                  "WHERE booking_id = :b"), {'a': box + amount, 'b': bid})
    if disc:
        _xdb.session.execute(text("UPDATE payment_marks SET disc = COALESCE(disc, 0) + :d WHERE booking_id = :b"), {'d': disc, 'b': bid})
    _xdb.session.commit()
    return jsonify({'success': True, 'last': {'amount': amount, 'disc': disc, 'how': how, 'prev': r[2] or ''}})


def _nop_reverse(_xdb, dep_ids):
    """↩ Undo deposits made here: their guests go back into the box, the deposit rows are deleted (kept in the edit log)."""
    for did in dep_ids:
        for bid, amt in _xdb.session.execute(text("SELECT booking_id, amount FROM cash_deposit_items WHERE deposit_id = :d"), {'d': did}).fetchall():
            r = _tien_row(_xdb, bid)
            if not r or float(r[1] or 0) + 1000 < amt:       # undone by hand meanwhile → left alone
                continue
            left = max(float(r[1] or 0) - amt, 0)
            _tien_set(_xdb, bid, 'nop_undo', collected_amount=left, collector=(r[2] or '') if left else '')
            _tien_log(_xdb, bid, amt, r[2] or 'LOC LE', undo=True)
            _xdb.session.execute(text("UPDATE payment_marks SET claimed_at = NOW(), claim_method = 'cash', claim_amount = :a "
                                      "WHERE booking_id = :b"), {'a': amt, 'b': bid})
        _dep_log(_xdb, did, 'xoa', _vn_now().replace(microsecond=0))
        _xdb.session.execute(text("DELETE FROM cash_deposit_items WHERE deposit_id = :d"), {'d': did})
        _xdb.session.execute(text("DELETE FROM cash_deposits WHERE id = :d"), {'d': did})


@app.route('/api/moi/nop', methods=['GET', 'POST'])
def moi_nop():
    """POST {key, lines: [{pot, amount, guests: [booking ids]}]} = one trip to the bank · {undo: key}. GET → {trips}."""
    from core.models import db as _xdb
    _tien_ensure(_xdb)
    names = {k: n for k, n, _ in DEPOSIT_POTS}
    if request.method == 'GET':
        from core import journey as J
        deps = _xdb.session.execute(text("""SELECT id, pot, amount, note, deposited_at, batch FROM cash_deposits
                                            ORDER BY deposited_at DESC, id DESC LIMIT 500""")).fetchall()
        its = {}
        for did, amt, name in _xdb.session.execute(text("""
                SELECT i.deposit_id, i.amount, COALESCE(g.full_name, b.guest_name, i.booking_id) FROM cash_deposit_items i
                LEFT JOIN bookings b ON b.booking_id = i.booking_id LEFT JOIN guests g ON g.guest_id = b.guest_id
                WHERE i.deposit_id = ANY(:d) ORDER BY i.id"""), {'d': [x[0] for x in deps] or [0]}).fetchall():
            its.setdefault(did, []).append({'name': J.clean_name((name or '').strip()), 'amount': int(amt)})
        trips, by = [], {}
        for did, pot, amt, note, at, batch in deps:
            g = its.get(did, [])
            # before Dec 25 a deposit kept EVERY ticked guest of that day → shown only when they really add up to it
            if not batch and abs(sum(x['amount'] for x in g) - int(amt)) > 400_000:
                g = []
            t = by.get(batch) if batch else None
            if not t:
                t = {'key': batch or '', 'day': at.strftime('%Y-%m-%d'), 'at': at.strftime('%H:%M'), 'total': 0, 'lines': []}
                trips.append(t)
                if batch:
                    by[batch] = t
            t['total'] += int(amt)
            t['lines'].append({'id': did, 'pot': pot, 'name': names.get(pot, pot), 'amount': int(amt), 'note': note or '', 'guests': g})
        return jsonify({'success': True, 'trips': trips})
    d = request.get_json(silent=True) or {}
    _xdb.session.execute(text("SELECT pg_advisory_xact_lock(74120015)"))
    if d.get('undo'):
        ids = [x[0] for x in _xdb.session.execute(text("SELECT id FROM cash_deposits WHERE batch = :k"), {'k': str(d['undo'])}).fetchall()]
        if not ids:
            _xdb.session.rollback()
            return jsonify({'success': False, 'error': 'Không tìm thấy lần nộp này'}), 404
        _nop_reverse(_xdb, ids)
        _xdb.session.commit()
        return jsonify({'success': True, 'n': len(ids)})
    key = re.sub(r'[^\w-]', '', str(d.get('key') or ''))[:40]
    lines = d.get('lines') if isinstance(d.get('lines'), list) else []
    apt_of = {p: a for a, p in DEP_APT_POT.items()}
    clean = [(x.get('pot'), _tien_num(x.get('amount')), [str(i) for i in (x.get('guests') or [])][:80]) for x in lines if isinstance(x, dict)]
    if not key or not clean or len({p for p, _, _ in clean}) != len(clean) or any(p not in apt_of or not 0 < a <= 10_000_000_000 for p, a, _ in clean):
        _xdb.session.rollback()
        return jsonify({'success': False, 'error': 'Chọn căn và số tiền nộp'}), 400
    if _xdb.session.execute(text("SELECT 1 FROM cash_deposits WHERE batch = :k LIMIT 1"), {'k': key}).scalar():
        _xdb.session.rollback()
        return jsonify({'success': True, 'dup': True, 'key': key})        # 🛡 tapped twice = once
    now, n = _vn_now().replace(microsecond=0), 0
    for pot, amount, guests in clean:
        m = 0
        did = _xdb.session.execute(text("INSERT INTO cash_deposits (pot, amount, note, deposited_at, batch) VALUES (:p, :a, '', :t, :k) RETURNING id"),
                                   {'p': pot, 'a': amount, 't': now, 'k': key}).scalar()
        for bid in dict.fromkeys(guests):
            r = _tien_row(_xdb, bid)
            box = tien_box(r[0], r[1], r[4], r[5])[0] if r and str(r[3] or '') == apt_of[pot] else 0
            if box <= 0:                                    # moved / undone on another phone meanwhile
                continue
            _tien_set(_xdb, bid, 'nop_tien', collected_amount=float(r[1] or 0) + box, collector='LOC LE')
            _tien_log(_xdb, bid, box, 'LOC LE', ' · Tiền mặt · nộp')
            _xdb.session.execute(text("UPDATE payment_marks SET claimed_at = NULL, claim_method = NULL, claim_amount = NULL WHERE booking_id = :b"), {'b': bid})
            _dep_items_add(_xdb, did, [{'booking_id': bid, 'amount': box}])
            n, m = n + 1, m + 1
        if not m:      # 🛡 Dec 30: money saved with no guest = the box still shows it (or it was already deposited on another phone)
            _xdb.session.rollback()
            return jsonify({'success': False, 'error': f"Tiền trong hộp {names.get(pot, pot)} vừa thay đổi, xem lại rồi bấm nộp"}), 409
    _xdb.session.commit()
    return jsonify({'success': True, 'key': key, 'guests': n, 'total': sum(a for _, a, _ in clean)})
