# p17_mail — 📧 Booking.com e-mails → the app (owner, Nov 12: "khi nhận được mail thì hệ thống tự cập nhật trên app là đang có
# một đặt phòng vừa mới đặt" — the Gmail inbox is full, new-booking mails get buried).
#  · A small Google Apps Script in the OWNER'S OWN Gmail (they paste it once; no password is given to anyone) looks every
#    minute for new mails from booking.com and POSTs subject + text to /api/mail-hook/<token>.
#  · The mail only has the booking number, the listing name and the arrival date — enough for "🆕 có đặt phòng mới":
#    the owner gets a Zalo message from the bot at once (= a notification on the iPhone) and the app shows a bar on
#    /moi and /may-tinh (static/js/mail_alerts.js) until they tap "Đã xem" or the booking is imported by the extension.
#  · Nothing is done ON Booking (hard rule): no login, no scraping; a cancellation mail only NOTIFIES (no status change).
import re as _re_m

_MAIL_READY = False
MAIL_KIND = {'last': '🆕 ĐẶT PHÒNG MỚI — PHÚT CUỐI', 'new': '🆕 ĐẶT PHÒNG MỚI', 'cancel': '❌ KHÁCH HỦY trên Booking',
             'change': '✏️ Khách ĐỔI đặt phòng', 'cupd': '⚠️ CẬP NHẬT đặt phòng ĐÃ HỦY'}
# owner, Nov 19: every cancellation mail (any arrival date) and every "Cập nhật về đặt phòng đã hủy …" goes to Zalo
# (except, Nov 25: a cancel mail whose booking's check-out is already past → saved, no Zalo)
MAIL_ALWAYS = ('cancel', 'cupd')
MAIL_MONTH = {'january': 1, 'february': 2, 'march': 3, 'april': 4, 'may': 5, 'june': 6, 'july': 7, 'august': 8,
              'september': 9, 'october': 10, 'november': 11, 'december': 12}


def _mail_ensure(_xdb):
    global _MAIL_READY
    if _MAIL_READY:
        return
    _xdb.session.execute(text("""CREATE TABLE IF NOT EXISTS mail_alerts (
        id SERIAL PRIMARY KEY, at TIMESTAMP NOT NULL, mail_id VARCHAR(80) UNIQUE, kind VARCHAR(10) NOT NULL,
        booking_id VARCHAR(20), prop TEXT, apt VARCHAR(10), day DATE, subject TEXT, seen BOOLEAN NOT NULL DEFAULT FALSE)"""))
    # 💬 guest messages (kind 'msg') · 📥 new guests fetched by the PC later in the day (fetch_tries / fetched_at)
    # fetch_pids / fetch_at (Nov 19): which Chrome profiles already tried a new guest, and when the last one took it
    for col in ('guest TEXT', 'body TEXT', 'co DATE', 'fetch_tries INT NOT NULL DEFAULT 0', 'fetched_at TIMESTAMP',
                'fetch_pids TEXT', 'fetch_at TIMESTAMP'):
        _xdb.session.execute(text(f"ALTER TABLE mail_alerts ADD COLUMN IF NOT EXISTS {col}"))
    _xdb.session.commit()
    _MAIL_READY = True


def _mail_token(_xdb):
    import secrets
    tok = _zbot_get(_xdb, 'mail_token')
    if not tok:
        tok = secrets.token_urlsafe(18)
        _zbot_put(_xdb, 'mail_token', tok)
    return tok


def mail_parse(subject, body=''):
    """A Booking.com mail → {kind, booking_id, day} or None when it is not about a new / cancelled / changed booking.
    Subjects seen (owner's phone, Nov 12): "Booking.com - Đặt phòng mới vào phút cuối (5052369462, Thứ Năm, 12 tháng 11, 2026)"."""
    s = _fold(subject or '')
    kind = ('cupd' if _re_m.search(r'cap nhat|update', s) and _re_m.search(r'\bhuy\b|cancel', s) else
            'cancel' if _re_m.search(r'\bhuy\b|cancel', s) else
            'change' if _re_m.search(r'thay doi|chinh sua|sua doi|modif|changed', s) else
            'last' if _re_m.search(r'phut cuoi|last[- ]minute', s) and _re_m.search(r'dat phong|booking|reservation', s) else
            'new' if _re_m.search(r'dat phong moi|new booking|new reservation', s) else None)
    # Dec 26: "Thay đổi người liên hệ về Đặt phòng" (the owner changed a property's contact e-mail) is not a guest's change
    if not kind or (kind == 'change' and _re_m.search(r'nguoi lien he|contact (?:person|details)', s)):
        return None
    m = _re_m.search(r'(?<!\d)(\d{9,11})(?!\d)', subject or '') or _re_m.search(r'(?<!\d)(\d{10})(?!\d)', body or '')
    day = None
    d = _re_m.search(r'(\d{1,2}) thang (\d{1,2}),? (\d{4})', s)
    try:
        if d:
            day = date(int(d.group(3)), int(d.group(2)), int(d.group(1)))
        else:
            d = _re_m.search(r'(\d{1,2}) ([a-z]+),? (\d{4})', s) or _re_m.search(r'([a-z]+) (\d{1,2}),? (\d{4})', s)
            if d:
                g = d.groups()
                mon = MAIL_MONTH.get(g[1]) or MAIL_MONTH.get(g[0])
                dd = int(g[0]) if g[0].isdigit() else int(g[1])
                day = date(int(g[2]), mon, dd) if mon else None
    except ValueError:
        day = None
    note = _re_m.search(r'\(([^()0-9]{3,80})\)\s*$', (subject or '').strip())   # "(đã đánh dấu vắng mặt)"
    return {'kind': kind, 'booking_id': m.group(1) if m else '', 'day': day, 'note': note.group(1).strip() if note else ''}


def mail_booking_line(_xdb, bid):
    """Details of the booking from the app (owner, Nov 19: "báo cả mã số chi tiết"): guest, stay, apartment, money."""
    if not bid:
        return '', ''
    r = _xdb.session.execute(text("""SELECT COALESCE(g.full_name, b.guest_name), b.checkin_date, b.checkout_date, b.room_amount,
               b.actual_apartment, b.room_no FROM bookings b LEFT JOIN guests g ON g.guest_id = b.guest_id
        WHERE b.booking_id = :b OR b.booking_id LIKE :p ORDER BY b.booking_id LIMIT 1"""), {'b': bid, 'p': bid + '-%'}).fetchone()
    if not r:
        return '', ''
    ci, co = r[1], r[2]
    stay = f"{ci.day}/{ci.month} → {co.day}/{co.month} ({max((co - ci).days, 1)} đêm)" if ci and co else ''
    money = f"{int(r[3]):,}đ".replace(',', '.') if r[3] else ''
    apt = str(r[4] or '').strip()
    return ' · '.join(x for x in ['👤 ' + (r[0] or '').strip(), stay, (f'phòng {r[5]}' if r[5] else ''), money] if x and x != '👤 '), apt


def _mail_date(s):
    """'T5, 12 tháng 11 2026' / '12 November 2026' / 'Nov 12, 2026' (folded text) → date or None."""
    try:
        d = _re_m.search(r'(\d{1,2}) thang (\d{1,2}),? (\d{4})', s)
        if d:
            return date(int(d.group(3)), int(d.group(2)), int(d.group(1)))
        d = _re_m.search(r'(\d{1,2}) ([a-z]{3,9})\.?,? (\d{4})', s) or _re_m.search(r'([a-z]{3,9})\.? (\d{1,2}),? (\d{4})', s)
        if d:
            g = d.groups()
            word, num = (g[1], g[0]) if g[0].isdigit() else (g[0], g[1])
            mon = next((v for k, v in MAIL_MONTH.items() if k.startswith(word[:3])), None)
            return date(int(g[2]), mon, int(num)) if mon else None
    except ValueError:
        pass
    return None


def mail_guest_msg(subject, body):
    """A "guest wrote to you" mail (owner's screenshot, Nov 12: subject "Chúng tôi nhận được tin nhắn này từ Elva Dahlgaard",
    body "… Elva Dahlgaard đã nhắn: <text> Trả lời --> … Nhận phòng: T5, 12 tháng 11 2026 … Tên chỗ nghỉ: …") →
    {guest, text, ci, co, prop, booking_id} or None."""
    m = _re_m.search(r'(?:nhận được tin nhắn này từ|received this message from|new message from)\s+(.+)', subject or '', _re_m.I)
    if not m:
        return None
    guest = m.group(1).strip(' .!')
    b = (body or '').replace('\r', '')
    lines = [x.strip() for x in b.split('\n')]

    def after(*labels):          # the first non-empty line after a label line ("Nhận phòng:" / "Check-in:")
        for i, x in enumerate(lines):
            f = _fold(x).rstrip(':').strip()
            if f in labels or any(_fold(x).startswith(l + ':') for l in labels):
                same = x.split(':', 1)[1].strip() if ':' in x else ''
                if same:
                    return same
                return next((y for y in lines[i + 1:i + 4] if y), '')
        return ''
    txt = b
    cut = _re_m.search(r'(?:đã nhắn|said|wrote)\s*:\s*', txt, _re_m.I)
    if cut:
        txt = txt[cut.end():]
    else:
        txt = _re_m.sub(r'^.*?##-.*?-##', '', txt, count=1, flags=_re_m.S)
        txt = _re_m.sub(r'(?:Mã xác nhận|Confirmation number)\s*:\s*\d+', '', txt, flags=_re_m.I)
    end = _re_m.search(r'\n?\s*(?:Trả lời|Reply)\b|\n\s*(?:Chi tiết đặt phòng|Reservation details|Booking details)', txt, _re_m.I)
    if end:
        txt = txt[:end.start()]
    txt = ' '.join(txt.split())[:600]
    bid = _re_m.search(r'(?:Mã xác nhận|Confirmation number)\s*:\s*(\d{9,11})', b, _re_m.I) or _re_m.search(r'res_id=(\d{9,11})', b)
    return {'guest': guest, 'text': txt, 'ci': _mail_date(_fold(after('nhan phong', 'check-in', 'check in'))),
            'co': _mail_date(_fold(after('tra phong', 'check-out', 'check out'))),
            'prop': after('ten cho nghi', 'property name', 'property')[:120], 'booking_id': bid.group(1) if bid else ''}


def mail_msg_text(g, at, street=''):
    """Zalo text for a message of a guest arriving today (owner: name · what they wrote · dates · listing)."""
    span = ' → '.join(f'{d.day}/{d.month}' for d in (g.get('ci'), g.get('co')) if d)
    return '\n'.join(x for x in [f"💬 KHÁCH ĐẾN HÔM NAY NHẮN — {at:%H:%M}", f"👤 {g['guest']}", f"“{g['text']}”" if g.get('text') else '',
                                 '📅 ' + ' · '.join(x for x in [span, street] if x) if span or street else '',
                                 f"🏠 {g['prop']}" if g.get('prop') else '', f"Mã {g['booking_id']}" if g.get('booking_id') else ''] if x)


def _mail_property(_xdb, blob):
    """The listing named in the mail → (name, apartment id it is usually placed in) — from the names already in bookings."""
    rows = _xdb.session.execute(text("""
        SELECT property_name, actual_apartment, COUNT(*) FROM bookings
        WHERE COALESCE(property_name, '') <> '' AND COALESCE(actual_apartment, '') <> '' GROUP BY 1, 2 ORDER BY 3 DESC""")).fetchall()
    low, best = (blob or '').lower(), ('', '')
    for name, apt, _n in rows:
        n = (name or '').strip()
        if len(n) >= 12 and len(n) > len(best[0]) and n.lower() in low:
            best = (n, str(apt))
    if best[0]:
        return best
    # Owner Dec 15 (farrell phoebe 5078817873, The Bridgeview Loft = Hàng Muối, "căn hộ mới hệ thống vẫn không lấy được"):
    # a NEW property has no old guest → its first mails got no listing → no hotel_id → the extension never opened them.
    # Also the listings Booking itself named (booking_properties; mails may cut a long name → its first 30 letters),
    # apartment = the owner's property → apartment map (bkcal_apt).
    try:
        _ensure_property_column()
        fixed = _zbot_get(_xdb, 'bkcal_apt', {}) or {}
        for hid, name in _xdb.session.execute(text("SELECT hotel_id, name FROM booking_properties")).fetchall():
            n = (name or '').strip()
            if _prop_bad(n) or len(n) < 12 or len(n) <= len(best[0]) or n.lower()[:30] not in low:
                continue
            best = (n, str((fixed.get(str(hid)) if isinstance(fixed, dict) else '') or ''))
    except Exception as e:
        _xdb.session.rollback()
        print(f'⚠️ _mail_property: {e}')
    return best


def mail_text(a, today):
    """The Zalo message / app line for one alert. a['at'] = when Booking sent the mail = when the guest booked / cancelled."""
    street = MOI_STREET.get(int(a['apt'])) if (a.get('apt') or '').isdigit() else ''
    when = ''
    if a.get('day'):
        d = a['day']
        when = ' — đến HÔM NAY' if d == today else ' — đến NGÀY MAI' if d == today + timedelta(days=1) else f' — đến {d.day}/{d.month}'
    at = a.get('at')
    verb = 'Hủy lúc' if a['kind'] == 'cancel' else 'Gửi lúc' if a['kind'] == 'cupd' else 'Đổi lúc' if a['kind'] == 'change' else 'Đặt lúc'
    made = (f"⏱ {verb} {at:%H:%M}" + (' hôm nay' if at.date() == today else ' hôm qua' if at.date() == today - timedelta(days=1)
                                     else f' ngày {at.day}/{at.month}')) if at else ''
    note = a.get('note') or ''
    if note and _re_m.search(r'vang mat|no.?show', _fold(note)):
        note += ' — Booking: khách báo ĐÃ Ở, sẽ tính hoa hồng'
    return '\n'.join(x for x in [MAIL_KIND[a['kind']] + when, (f'📌 {note}' if note else ''), a.get('detail') or '', made, ' · '.join(x for x in [street, a.get('prop') or ''] if x),
                                 f"Mã {a['booking_id']}" if a.get('booking_id') else ''] if x)


@app.route('/api/mail-hook/<token>', methods=['POST'])
def mail_hook(token):
    """Called by the owner's Gmail script for every new mail from booking.com: {id, subject, body}."""
    from core.models import db as _xdb
    _moi_ensure(); _mail_ensure(_xdb)
    if token != _mail_token(_xdb):
        return jsonify({'ok': False}), 403
    d = request.get_json(silent=True) or {}
    subject, body = str(d.get('subject') or '')[:400], str(d.get('body') or '')[:8000]
    _zbot_put(_xdb, 'mail_last', {'at': _vn_now().strftime('%d/%m %H:%M'), 'subject': subject[:80]})    # proof the script is alive
    # the last 40 subjects received (any kind) — to check WHICH mails the Gmail scripts really send (guest messages?)
    if not str(d.get('id') or '').startswith('zz-'):        # (not the tests' mails)
        recent = (_zbot_get(_xdb, 'mail_recent') or [])[-39:] + [f"{_vn_now():%d/%m %H:%M} {subject[:70]}"]
        _zbot_put(_xdb, 'mail_recent', recent)
    mid = str(d.get('id') or '')[:80] or None
    at = _vn_now()
    try:        # the script sends the mail's own time (ms) → exact; an older script without it = the minute it arrived
        if d.get('date'):
            at = min(at, datetime.utcfromtimestamp(float(d['date']) / 1000) + timedelta(hours=7))
    except (TypeError, ValueError, OverflowError, OSError):
        pass
    today = _vn_now().date()
    g = mail_guest_msg(subject, body)
    if g:       # 💬 a guest wrote on Booking — only guests ARRIVING TODAY are reported (owner, Nov 12)
        if not g['ci'] and g['booking_id']:
            g['ci'], g['co'] = _xdb.session.execute(text("SELECT checkin_date, checkout_date FROM bookings WHERE booking_id = :b"),
                                                    {'b': g['booking_id']}).fetchone() or (None, None)
        if g['ci'] != today:
            return jsonify({'ok': True, 'skipped': True, 'why': 'not arriving today'})
        if mid and _xdb.session.execute(text("SELECT 1 FROM mail_alerts WHERE mail_id = :m"), {'m': mid}).fetchone():
            return jsonify({'ok': True, 'dup': True})
        prop, apt = _mail_property(_xdb, g['prop'] or body)
        _xdb.session.execute(text("""INSERT INTO mail_alerts (at, mail_id, kind, booking_id, prop, apt, day, subject, seen, guest, body, co)
            VALUES (:at, :m, 'msg', :b, :p, :a, :d, :s, TRUE, :g, :t, :co)"""),
            {'at': at, 'm': mid, 'b': g['booking_id'], 'p': g['prop'] or prop, 'a': apt, 'd': g['ci'], 's': subject, 'g': g['guest'],
             't': g['text'], 'co': g['co']})
        _xdb.session.commit()
        if at < _vn_now() - timedelta(minutes=30):      # re-sent old mail (guiLaiHomNay): saved for the list, no Zalo
            return jsonify({'ok': True, 'kind': 'msg', 'quiet': True})
        try:
            mail_notify(_xdb, mail_msg_text(g, at, MOI_STREET.get(int(apt)) if (apt or '').isdigit() else ''))
        except Exception as e:
            print(f'⚠️ guest message → Zalo: {e}')
        return jsonify({'ok': True, 'kind': 'msg'})
    p = mail_parse(subject, body)
    if not p:
        return jsonify({'ok': True, 'skipped': True})
    prop, apt = _mail_property(_xdb, subject + '\n' + body)
    # the same booking + kind twice (Booking sometimes sends 2 mails) → one alert
    dup = _xdb.session.execute(text("""SELECT 1 FROM mail_alerts WHERE (mail_id = :m AND :m IS NOT NULL)
        OR (booking_id = :b AND :b <> '' AND kind = :k AND at > :t)"""),
        {'m': mid, 'b': p['booking_id'], 'k': p['kind'], 't': _vn_now() - timedelta(days=2)}).fetchone()
    if dup:
        return jsonify({'ok': True, 'dup': True})
    now = (p['day'] or today) == today
    detail, b_apt = mail_booking_line(_xdb, p['booking_id'])
    apt = apt or (b_apt if b_apt.isdigit() else '')
    _xdb.session.execute(text("""INSERT INTO mail_alerts (at, mail_id, kind, booking_id, prop, apt, day, subject, seen)
        VALUES (:at, :m, :k, :b, :p, :a, :d, :s, :seen)"""), {'at': at, 'm': mid, 'k': p['kind'], 'b': p['booking_id'],
                                                      'p': prop, 'a': apt, 'd': p['day'], 's': subject, 'seen': not now})
    _xdb.session.commit()
    marked = mail_mark_cancelled(_xdb, p) if p['kind'] == 'cancel' else 0
    if marked:
        detail = (detail + '\n' if detail else '') + '→ đã chuyển "Báo hủy" trên lịch (hoàn tác được)'
    if not now and p['kind'] not in MAIL_ALWAYS:    # kept (for the record) but not announced: the guest does not arrive today
        return jsonify({'ok': True, 'kind': p['kind'], 'quiet': True})
    if p['kind'] == 'cancel' and p['booking_id']:   # owner, Nov 25: a cancel mail for a stay whose CHECK-OUT is already
        co = _xdb.session.execute(text("SELECT checkout_date FROM bookings WHERE booking_id = :b"),   # past = no Zalo
                                  {'b': p['booking_id']}).scalar()                                    # ('cupd' unchanged)
        if co and co < today:
            return jsonify({'ok': True, 'kind': p['kind'], 'quiet': True, 'why': 'checked out already'})
    msg = mail_text({'kind': p['kind'], 'booking_id': p['booking_id'], 'prop': prop, 'apt': apt, 'day': p['day'], 'at': at,
                     'note': p.get('note'), 'detail': detail}, _vn_now().date())
    try:        # → the owner's Zalo = a notification on the iPhone
        mail_notify(_xdb, msg + '\nMở Booking để xem chi tiết.')
    except Exception as e:
        print(f'⚠️ mail alert → Zalo: {e}')
    return jsonify({'ok': True, 'kind': p['kind']})


def mail_mark_cancelled(_xdb, p):
    """Booking's "Đặt phòng đã hủy" mail → the booking becomes Báo hủy (owner, Nov 21: Krizza Ceniza booked 6:11, cancelled
    6:51, still on the calendar). Only a stay that has not ended yet (arrival today or later) and nothing collected —
    a cancel mail for a PAST stay is the owner's own no-show mark on Booking and must not touch the revenue.
    Báo hủy is undoable (hard rule: never hide a booking for good). Returns how many rows changed."""
    bid = str(p.get('booking_id') or '')
    if not bid.isdigit():
        return 0
    try:
        rows = _xdb.session.execute(text("""
            UPDATE bookings SET checkin_status = 'cancelling', updated_at = NOW()
            WHERE (booking_id = :b OR booking_id LIKE :b || '-%') AND checkin_date >= :d
              AND COALESCE(checkin_status, '') NOT IN ('cancelling', 'no_show')
              AND COALESCE(booking_status, '') NOT IN ('cancelled', 'deleted')
              AND COALESCE(collected_amount, 0) = 0
            RETURNING booking_id"""), {'b': bid, 'd': _vn_now().date()}).fetchall()
        from core.models import BookingHistory as _BH
        for r in rows:
            _xdb.session.add(_BH(booking_id=r[0], field_name='Trạng thái', old_value='', new_value='Báo hủy',
                                 change_description='Thư Booking "Đặt phòng đã hủy" → Báo hủy', changed_by='booking_mail'))
        _xdb.session.commit()
        return len(rows)
    except Exception as e:
        _xdb.session.rollback()
        print(f'⚠️ mail cancel → Báo hủy: {e}')
        return 0


@app.route('/api/moi/mail_list')
def moi_mail_list():
    """📧 Thư đặt phòng Booking (owner, Nov 12: "một nút để xem các gmail báo đặt phòng phút chót, gồm thời gian đặt phòng và
    mã đặt phòng"): booking mails of TODAY only, newest first, seen or not (owner, Nov 13: "chỉ hiển thị trong ngày hôm
    nay, đã qua ngày là phải xoá") — rows older than 3 days are deleted (2 days are kept for the duplicate check)."""
    from core.models import db as _xdb
    _moi_ensure(); _mail_ensure(_xdb)
    start = _vn_now().replace(hour=0, minute=0, second=0, microsecond=0)
    # ❌ cancellation mails are kept for the whole month, until the 5th of the next month (owner, Nov 19)
    keep = start.replace(day=1)
    if start.day <= 5:
        keep = (keep - timedelta(days=1)).replace(day=1)
    _xdb.session.execute(text("""DELETE FROM mail_alerts WHERE at < :t AND (kind NOT IN ('cancel', 'cupd') OR at < :k)"""),
                         {'t': start - timedelta(days=3), 'k': keep}); _xdb.session.commit()
    rows = _xdb.session.execute(text("""SELECT m.id, m.at, m.kind, m.booking_id, m.prop, m.apt, m.day, m.seen,
               EXISTS (SELECT 1 FROM bookings b WHERE b.booking_id = m.booking_id)
               , m.guest, m.body, m.co, m.subject
        FROM mail_alerts m WHERE (m.at > :t AND (m.day IS NULL OR m.day = m.at::date) AND m.kind <> 'redo')   -- same-day arrivals (owner)
           OR (m.kind IN ('cancel', 'cupd') AND m.at >= :k)
        ORDER BY m.at DESC LIMIT 300"""), {'t': start, 'k': keep}).fetchall()
    today = _vn_now().date()
    lab = lambda d: 'Hôm nay' if d == today else 'Hôm qua' if d == today - timedelta(days=1) else f'{MOI_WEEKDAY[d.weekday()].capitalize()} {d.day}/{d.month}'
    out = []
    for r in rows:
        d = r[6]
        out.append({'id': r[0], 'kind': r[2], 'label': {'last': 'Phút chót', 'new': 'Đặt mới', 'cancel': 'Hủy', 'change': 'Đổi', 'msg': 'Tin khách', 'cupd': 'Cập nhật hủy'}.get(r[2], r[2]),
                    'guest': r[9] or '', 'text': r[10] or '', 'stay': ' → '.join(f'{x.day}/{x.month}' for x in (d, r[11]) if x),
                    'group': lab(r[1].date()), 'time': r[1].strftime('%H:%M'), 'booking_id': r[3] or '',
                    'place': MOI_STREET.get(int(r[5])) if (r[5] or '').isdigit() else '', 'prop': r[4] or '',
                    'arrive': '' if not d else 'hôm nay' if d == today else 'ngày mai' if d == today + timedelta(days=1) else f'{d.day}/{d.month}',
                    'seen': bool(r[7]), 'in_app': bool(r[8]),
                    'detail': mail_booking_line(_xdb, r[3])[0] if r[2] in MAIL_ALWAYS else '',
                    'note': (mail_parse(r[12] or '') or {}).get('note', '') if r[2] == 'cupd' else ''})
    return jsonify({'success': True, 'mails': out, 'last': _zbot_get(_xdb, 'mail_last')})


@app.route('/api/moi/mail_alerts', methods=['GET', 'POST'])
def moi_mail_alerts():
    """The bar on /moi and /may-tinh: alerts of the last 3 days not marked seen. A NEW booking already in the app (imported
    by the extension) is done by itself. POST {id} or {all: true} = Đã xem."""
    from core.models import db as _xdb
    _moi_ensure(); _mail_ensure(_xdb)
    if request.method == 'POST':
        d = request.get_json(silent=True) or {}
        if d.get('all'):
            _xdb.session.execute(text("UPDATE mail_alerts SET seen = TRUE WHERE seen = FALSE"))
        else:
            _xdb.session.execute(text("UPDATE mail_alerts SET seen = TRUE WHERE id = :i"), {'i': int(d.get('id') or 0)})
        _xdb.session.commit()
    _xdb.session.execute(text("""UPDATE mail_alerts m SET seen = TRUE WHERE seen = FALSE AND kind IN ('new', 'last')
        AND EXISTS (SELECT 1 FROM bookings b WHERE b.booking_id = m.booking_id)"""))
    _xdb.session.commit()
    rows = _xdb.session.execute(text("""SELECT id, at, kind, booking_id, prop, apt, day FROM mail_alerts
        WHERE seen = FALSE AND kind <> 'msg' AND at > :t ORDER BY id DESC LIMIT 30"""), {'t': _vn_now().replace(hour=0, minute=0, second=0, microsecond=0)})   # today only (owner, Nov 13).fetchall()
    today = _vn_now().date()
    out = []
    for r in rows:
        a = {'kind': r[2], 'booking_id': r[3] or '', 'prop': r[4] or '', 'apt': r[5] or '', 'day': r[6], 'at': r[1]}
        lines = mail_text(a, today).split('\n')
        out.append({'id': r[0], 'at': ('' if r[1].date() == today else f'{r[1].day}/{r[1].month} ') + r[1].strftime('%H:%M'),
                    'kind': r[2], 'bad': r[2] in MAIL_ALWAYS, 'title': lines[0], 'lines': lines[1:]})
    return jsonify({'success': True, 'alerts': out})


# ── 🤖 Bot riêng cho đặt phòng (owner, Nov 12: "cần lấy con bot khác — con này là dùng cho dọn vệ sinh") ─────────────────
# A SECOND Zalo bot only for booking mails: its token is pasted by the owner in the setup sheet (moi_settings 'zbot2_token'),
# whoever writes to it becomes a receiver ('zbot2_chats'). Until it is set up, alerts go to the owner through the cleaning bot.
def _zbot2_token(_xdb):
    return (_zbot_get(_xdb, 'zbot2_token') or '').strip()


def _zbot2_call(_xdb, method, body=None, token=None):
    import requests as _rq
    tok = token or _zbot2_token(_xdb)
    if not tok:
        return {'ok': False, 'description': 'Chưa có bot đặt phòng'}
    try:
        r = _rq.post(f'{ZBOT_API}{tok}/{method}', json=body or {}, timeout=15)
        try:
            return r.json()
        except ValueError:
            return {'ok': False, 'description': f'HTTP {r.status_code}'}
    except Exception as e:  # network
        return {'ok': False, 'description': str(e)[:200]}


def mail_notify(_xdb, msg):
    """Booking alert → the booking bot's receivers; the cleaning bot's owner chats only while the booking bot is not set up."""
    chats = _zbot_get(_xdb, 'zbot2_chats', {}) or {}
    if _zbot2_token(_xdb) and chats:
        for cid in chats:
            _zbot2_call(_xdb, 'sendMessage', {'chat_id': cid, 'text': msg[:1990]})
        return 'bot2'
    _staff_tell_owners(_xdb, msg)
    return 'bot1'


@app.route('/zalo-bot2/hook', methods=['POST'])
def zbot2_hook():
    """Zalo calls this when someone writes to the BOOKING bot: that person becomes a receiver of the booking alerts."""
    from core.models import db as _xdb
    if request.headers.get('X-Bot-Api-Secret-Token', '') != _zbot_secret(_xdb) + '2':
        return jsonify({'ok': False}), 403
    m = (request.get_json(silent=True) or {}).get('message') or {}
    cid = str((m.get('chat') or {}).get('id') or '')
    if cid:
        chats = _zbot_get(_xdb, 'zbot2_chats', {}) or {}
        new = cid not in chats
        if not new and m.get('text'):            # 🔐 the Booking verification code the owner was asked for
            got = login_code_take(_xdb, m.get('text'))
            if got:
                _zbot2_call(_xdb, 'sendMessage', {'chat_id': cid, 'text': got})
                return jsonify({'ok': True})
        chats[cid] = {'name': (m.get('from') or {}).get('display_name') or (chats.get(cid) or {}).get('name') or ''}
        _zbot_put(_xdb, 'zbot2_chats', chats)
        # owner Dec 19: cô Tuyết (new cleaner) wrote HERE instead of the cleaning bot → every answer names the right bot
        b1 = staff_bot_name(_xdb)
        tip = f'\n👉 Nhân viên dọn phòng: hãy tìm và nhắn bot "{b1}" (bot dọn phòng) — không phải bot này.' if b1 else ''
        _zbot2_call(_xdb, 'sendMessage', {'chat_id': cid, 'text': ('Đã kết nối ✅ Bot này sẽ báo ngay khi Booking gửi thư đặt phòng mới / hủy.'
                                          if new else 'Bot này chỉ báo đặt phòng mới / hủy từ Booking ạ.') + tip})
    return jsonify({'ok': True})


# ── 🔐 Mã xác minh Booking qua Zalo (owner, 17/11/2026) ──────────────────────────────────────────────────────────
# Booking asks "Yêu cầu xác minh bổ sung" → the extension (verify.js) clicks "Nhắn tin cho tôi" and calls 'ask' with a
# random nonce → the booking bot asks the owner for the 6-digit SMS code → the owner answers in Zalo → the extension
# polls 'get' with the SAME nonce, gets the code once (then it is deleted) and types it. Valid 10 minutes.
LOGIN_CODE_KEY = 'booking_login_code'
LOGIN_CODE_TTL = 600
LOGIN_CODE_ALIVE = 75          # a page that waits for a code asks every few seconds; silent longer = it is gone


def _login_code_busy(p, nonce):
    """Another Chrome profile is waiting for ITS code → one SMS and one question at a time (Jan 2 2027: with two profiles
    at once the owner's answer went to the last one that asked, and the other never got its code)."""
    import time as _t
    return bool(p.get('nonce')) and p.get('nonce') != nonce and _t.time() - float(p.get('alive') or p.get('asked_at') or 0) < LOGIN_CODE_ALIVE


def login_code_take(_xdb, text_in):
    """A Zalo message that is just a 4–8 digit code while a code is awaited → kept for the extension; returns the reply
    (None = not a code / nothing awaited, so the message is handled as usual)."""
    import re as _re
    import time as _t
    s = str(text_in or '').strip()
    if not _re.fullmatch(r'(?:mã\s*:?\s*)?[\d\s.\-]{4,12}', s, flags=_re.I):
        return None
    digits = _re.sub(r'\D', '', s)
    if not 4 <= len(digits) <= 8:
        return None
    p = _zbot_get(_xdb, LOGIN_CODE_KEY) or {}
    if not isinstance(p, dict) or not p.get('nonce') or _t.time() - float(p.get('asked_at') or 0) > LOGIN_CODE_TTL:
        return None
    p.update({'code': digits, 'got_at': _t.time()})
    _zbot_put(_xdb, LOGIN_CODE_KEY, p)
    return f'✅ Đã nhận mã {digits}' + (f' cho {p["name"]}' if p.get('name') else '') + '. Máy tính đang điền vào Booking…'


@app.route('/api/ext/login_code', methods=['POST'])
def ext_login_code():
    """{action:'hold', nonce} → may this page ask for an SMS now? ({busy} = another profile is at it) · {action:'ask', nonce, kind:
    sms | app} → the bot asks the owner for the code · {action:'get', nonce} → {code} once ('' = not yet)."""
    import re as _re
    import time as _t
    err = _ext_auth_error()
    if err:
        return err
    from core.models import db as _xdb
    _moi_ensure()
    d = request.get_json(silent=True) or {}
    nonce = str(d.get('nonce') or '')
    if not _re.fullmatch(r'[0-9a-f]{16,64}', nonce):
        return jsonify({'success': False, 'error': 'nonce'}), 400
    p = _zbot_get(_xdb, LOGIN_CODE_KEY) or {}
    if not isinstance(p, dict):
        p = {}
    if d.get('action') == 'ask':
        if p.get('nonce') == nonce and p.get('sent'):              # asked already for this page
            return jsonify({'success': True})
        if _login_code_busy(p, nonce):
            return jsonify({'success': True, 'busy': True})
        name = login_acc_name(_xdb, d)
        _zbot_put(_xdb, LOGIN_CODE_KEY, {'nonce': nonce, 'asked_at': _t.time(), 'alive': _t.time(), 'sent': 1, 'name': name,
                                         'code': (p.get('code') or '') if p.get('nonce') == nonce else ''})
        # Jan 2 2027: the page wanted the code of the Pulse app while the bot spoke of an SMS that never came
        how = ('Lần này Booking KHÔNG gửi SMS: mở app Pulse (hoặc app tạo mã) trên điện thoại, lấy mã 6 số đang hiện rồi trả lời tin này '
               'ngay (mã đổi rất nhanh) — máy tính sẽ tự điền.' if d.get('kind') == 'app' else
               'Mã 6 số vừa được nhắn tới điện thoại chủ nhà (SMS từ Booking). Trả lời tin này bằng đúng mã MỚI NHẤT (vd 123456) '
               'trong 10 phút — máy tính sẽ tự điền.')
        mail_notify(_xdb, f'🔐 Booking cần MÃ XÁC MINH để đăng nhập.\n🏠 {name}\n{how}')
        return jsonify({'success': True})
    if d.get('action') == 'hold':
        if _login_code_busy(p, nonce):
            return jsonify({'success': True, 'busy': True})
        _zbot_put(_xdb, LOGIN_CODE_KEY, {'nonce': nonce, 'asked_at': _t.time(), 'alive': _t.time(), 'code': ''})
        return jsonify({'success': True})
    if d.get('action') == 'get':
        if p.get('nonce') != nonce or _t.time() - float(p.get('asked_at') or 0) > LOGIN_CODE_TTL:
            return jsonify({'success': True, 'code': '', 'expired': True})
        code = p.get('code') or ''
        if code:                                  # one use only
            _xdb.session.execute(text("DELETE FROM moi_settings WHERE key = :k"), {'k': LOGIN_CODE_KEY})
            _xdb.session.commit()
        elif _t.time() - float(p.get('alive') or 0) > 25:          # still waiting (written every 25 s at most)
            p['alive'] = _t.time()
            _zbot_put(_xdb, LOGIN_CODE_KEY, p)
        return jsonify({'success': True, 'code': code})
    return jsonify({'success': False, 'error': 'Không rõ thao tác'}), 400


# ── 🖥 Báo chạy buổi sáng (owner, Nov 17: "7 giờ sáng làm sao tôi biết máy đã mở chưa và mọi thứ diễn ra thế nào") ──
# The extension reports its 7:00 run: 'start' (which properties) and 'done' (saved x/y, who failed) → booking bot.
# morning_watch (zbot_tick, 7:20–7:59 VN, once a day): no 'start' today → "máy tính chưa chạy" (PC off / asleep /
# Chrome closed). Kept in moi_settings 'morning_status' {day, start_at, done_at, warned}.
def _vn_today():
    return (datetime.utcnow() + timedelta(hours=7)).date().isoformat()


@app.route('/api/ext/morning', methods=['POST'])
def ext_morning():
    err = _ext_auth_error()
    if err:
        return err
    from core.models import db as _xdb
    _moi_ensure()
    d = request.get_json(silent=True) or {}
    stage = d.get('stage')
    if stage not in ('start', 'done'):
        return jsonify({'success': False, 'error': 'stage'}), 400
    # Owner, Nov 17 (screenshot): "quá nhiều thông tin, không biết tin nào chính" → ONE short message per account,
    # only at the END: ✅ all saved / ⚠️ something to check / ☑️ no guests today. 'start' is recorded silently;
    # morning_watch warns if a started run never finishes.
    acc = str(d.get('account') or '').strip()[:40] or 'Booking'
    now = (datetime.utcnow() + timedelta(hours=7))
    hm = f"{now.hour}:{now.minute:02d}"
    st = _zbot_get(_xdb, 'morning_status') or {}
    if not isinstance(st, dict) or st.get('day') != _vn_today():
        st = {'day': _vn_today()}
    st.setdefault('open', {})
    msg = None
    if stage == 'start':
        st['start_at'] = st.get('start_at') or now.strftime('%H:%M')
        if d.get('go'):                                    # a run begins → silent, remember it
            st['open'][acc] = now.strftime('%H:%M')
        else:                                              # nothing to do today → this IS the result
            st['open'].pop(acc, None)
            msg = f"☑️ {acc} · {hm}\nHôm nay không có khách đến."
    else:
        st['done_at'] = now.strftime('%H:%M')
        st['open'].pop(acc, None)
        ok, total = int(d.get('ok') or 0), int(d.get('total') or 0)
        bad = [b for b in (d.get('bad') or []) if isinstance(b, dict)][:10]
        note = str(d.get('note') or '').strip()[:220]
        stopped = bool(note)
        if total == 0 and not stopped:
            msg = f"☑️ {acc} · {hm}\nHôm nay không có khách đến."
        elif ok >= total and not bad and not stopped:
            msg = f"✅ {acc} · {hm}\nĐã lưu đủ {total} khách đến hôm nay."
        else:
            msg = f"⚠️ {acc} · {hm}\nĐã lưu {ok}/{total} khách đến hôm nay."
            if stopped:
                msg += '\n' + note
            if bad:
                msg += '\nCần xem tay: ' + ', '.join(f"{b.get('bid')} ({str(b.get('why') or '')[:40]})" for b in bad)
    _zbot_put(_xdb, 'morning_status', st)
    if msg:
        mail_notify(_xdb, msg)
    return jsonify({'success': True})


# ── 📥 Khách đặt trong ngày (owner, Nov 18: "những đặt phòng đến sau tin nhắn sáng … mở máy, tự đăng nhập, vào đúng căn,
# lấy đúng thông tin khách đó"). The Booking mail (mail_hook) already gives booking number + listing; booking_properties
# gives the listing's hotel_id. The extension polls /api/ext/pending every 5 min (only the hotels of ITS Booking account),
# opens that reservation, reveals the phone, saves (→ mail_fetched), then /api/ext/pending {action:'report'} → ONE Zalo
# line. Works while the PC is awake with Chrome open (owner: no extra wake-ups — "Zalo tự báo mà"); a sleeping PC
# fetches when it wakes. Only guests ARRIVING TODAY (later days = the morning run of that day). 3 tries max.
def _pending_rows(_xdb, pid='', hotels=()):
    """Guests this Chrome profile should fetch now. 1st try: a profile whose Booking account has the hotel. A RETRY
    (saved but no phone — owner, Nov 19: a NEW Chrome profile is not allowed to see phone numbers on Booking) goes at
    once to ANOTHER profile (the old one, 'Lộc', can open every property); the same profile again 10 min later
    (Nov 20: was 30 — too slow for a last-minute guest who arrives today)."""
    _mail_ensure(_xdb)
    now = _vn_now()
    out = []
    for r in _pending_query(_xdb):
        tries, pids, last = r[2] or 0, [x for x in (r[4] or '').split(',') if x], r[5]
        # only a profile whose Booking account HAS this property (owner, Nov 19: Thọ Nhuộm is a separate Booking account —
        # a profile signed in to the other account cannot open it, and it never switches accounts)
        ok = bool(r[3]) and r[3] in hotels
        if ok and tries:
            ok = (pid and pid not in pids) or (last is None or last < now - timedelta(minutes=10))
        if ok:
            out.append(r)
    return out


def _pending_query(_xdb):
    _ensure_shot_table()             # (column `method`)
    return _xdb.session.execute(text("""
        SELECT m.booking_id, MAX(m.prop), MIN(COALESCE(m.fetch_tries, 0)), MAX(p.hotel_id), MAX(m.fetch_pids), MAX(m.fetch_at)
        FROM mail_alerts m
        LEFT JOIN booking_properties p ON """ + _prop_eq('p.name', 'm.prop') + """
        -- 'msg' too (owner, Nov 22, Sanka Silva 6437146610): Booking's "đặt phòng mới" mail never reached the app, only the
        -- guest's message mail (same booking number, arriving today) → that alone is enough to open + save the guest
        WHERE m.booking_id <> ''
          -- test rows (9990…, written by the tests on the real DB) are never fetched: Nov 23 the extension opened the
          -- test booking 9990088001 during a test run → "⚠️ Chưa lấy được 9990088001" reached the owner's Zalo
          AND (m.booking_id NOT LIKE '9990%' OR NOT :live)
          AND COALESCE(m.fetch_tries, 0) < 3
          AND (
          -- 🔁 Lấy lại (owner Dec 12): asked by hand → opened again whatever its arrival day / what the app already has,
          -- until saved (fetched_at) or 3 tries, for REDO_HOURS
          (m.kind = 'redo' AND m.fetched_at IS NULL AND m.at > :since) OR
          (m.kind IN ('last', 'new', 'msg') AND m.day = :d
          AND NOT EXISTS (SELECT 1 FROM mail_alerts c WHERE c.kind = 'cancel' AND c.booking_id = m.booking_id)
          -- owner, Nov 21 ("phải lấy được hình ảnh, số điện thoại, thông tin đầy đủ"): done = saved WITH a phone AND the
          -- booking picture. Saved but one of them missing → fetched again (≤ 3 tries) even if the run's report never
          -- came back (5312674826: saved 6:25 without phone/picture, marked fetched, never retried)
          AND NOT EXISTS (SELECT 1 FROM bookings b JOIN guests g ON g.guest_id = b.guest_id
                          JOIN booking_screenshots s ON s.booking_id = b.booking_id
                          WHERE b.booking_id = m.booking_id AND COALESCE(g.phone, '') <> ''
                            AND COALESCE(s.method, '') NOT IN ('dom', 'bad'))   -- 1.49: only a DRAWN picture → try for a real one
          -- a partner booking never shows the guest's phone → once saved with its picture it is done
          AND NOT EXISTS (SELECT 1 FROM bookings b JOIN booking_screenshots s ON s.booking_id = b.booking_id
                          WHERE b.booking_id = m.booking_id AND b.via_partner IS TRUE AND COALESCE(s.method, '') <> 'bad')))
        GROUP BY m.booking_id ORDER BY m.booking_id"""),
        {'d': _vn_now().date(), 'live': is_railway, 'since': _vn_now() - timedelta(hours=REDO_HOURS)}).fetchall()   # the tests run locally


def mail_fetched(bid):
    """The extension saved this booking from its Booking page → it is no longer waiting to be fetched."""
    from core.models import db as _xdb
    if not bid:
        return
    try:
        _mail_ensure(_xdb)
        _xdb.session.execute(text("UPDATE mail_alerts SET fetched_at = NOW() WHERE booking_id = :b AND fetched_at IS NULL"),
                             {'b': str(bid)})
        _xdb.session.commit()
        _property_from_mail(_xdb, bid)
    except Exception as e:
        _xdb.session.rollback()
        print(f'⚠️ mail_fetched: {e}')


def _property_from_mail(_xdb, bid):
    """Owner Dec 5 (Guia Gill 6083139863, 'Hỏi WhatsApp qua Booking' → "Chưa biết chỗ nghỉ Booking"): a guest saved
    without the listing name — the Booking mail of that booking names it → fill bookings.property_name (empty only)."""
    _ensure_property_column()
    base = str(bid or '').split('-')[0]
    if not base:
        return
    _xdb.session.execute(text("""
        UPDATE bookings b SET property_name = m.prop
        FROM (SELECT MAX(prop) AS prop FROM mail_alerts WHERE booking_id = :b AND COALESCE(prop, '') <> '') m
        WHERE (b.booking_id = :b OR b.booking_id LIKE :b || '-%') AND COALESCE(b.property_name, '') = ''
          AND m.prop IS NOT NULL"""), {'b': base})
    _xdb.session.commit()


@app.route('/api/ext/pending', methods=['POST'])
def ext_pending():
    err = _ext_auth_error()
    if err:
        return err
    from core.models import db as _xdb
    _moi_ensure()
    d = request.get_json(silent=True) or {}
    acc = str(d.get('account') or '').strip()[:40] or 'Booking'
    if d.get('action') == 'report':
        now = _vn_now()
        lines, bad = [], [b for b in (d.get('bad') or []) if isinstance(b, dict)][:8]
        if 'đăng xuất' in str(d.get('note') or '') and bad:
            # Dec 31: signed out by Booking (bad cookies) is not the guest's fault → the try is given back. No loop: the
            # extension clears its cookies or stops for 6 h whenever it sends this note
            _xdb.session.execute(text("UPDATE mail_alerts SET fetch_tries = GREATEST(COALESCE(fetch_tries, 0) - 1, 0) WHERE booking_id = ANY(:b)"),
                                 {'b': [str(b.get('bid') or '')[:20] for b in bad]})
            _xdb.session.commit()
        for bid in [str(x)[:20] for x in (d.get('ok') or [])][:8]:
            r = _xdb.session.execute(text("""SELECT b.guest_name, COALESCE(g.phone, ''), b.via_partner IS TRUE,
                EXISTS (SELECT 1 FROM booking_screenshots s WHERE s.booking_id = b.booking_id AND COALESCE(s.method, '') <> 'bad')
                FROM bookings b LEFT JOIN guests g ON g.guest_id = b.guest_id WHERE b.booking_id = :b"""), {'b': bid}).fetchone()
            no_phone, no_pic = not (r and (r[1] or r[2])), not (r and r[3])
            if not no_pic and _xdb.session.execute(text("SELECT 1 FROM mail_alerts WHERE kind = 'redo' AND booking_id = :b AND subject = :s AND at > :t"),
                                                   {'b': bid, 's': PIC_WHY, 't': now - timedelta(hours=REDO_HOURS)}).fetchone():
                continue      # opened only for its picture and it is there → no Zalo line, no 2nd opening for the phone
            if no_phone or no_pic:           # Dec 26: a missing / wrong picture counts too
                # saved but no phone (Nov 19: hidden tab) → try again in 10 min in a VISIBLE window; Zalo only at the last try
                tries = _xdb.session.execute(text("SELECT MIN(COALESCE(fetch_tries, 0)) FROM mail_alerts WHERE booking_id = :b AND kind IN ('last', 'new', 'msg', 'redo')"),
                                             {'b': bid}).scalar() or 0
                if tries < 3:
                    _xdb.session.execute(text("UPDATE mail_alerts SET fetched_at = NULL WHERE booking_id = :b"), {'b': bid})
                    _xdb.session.commit()
                    continue
                miss = ' + '.join(x for x, no in (('SĐT', no_phone), ('ảnh đặt phòng', no_pic)) if no)
                lines.append(f"{(r[0] if r else '') or bid} · chưa thấy {miss} (đã thử 3 lần) — mở Booking lấy giúp")
                continue
            lines.append(f"{r[0] or bid} · {'có SĐT' if r[1] else 'đặt qua đối tác'} · có ảnh")
        for b in bad:
            # Nov 20 (owner: "Chưa lấy được … Thiếu: ngày nhận…" 3 min after the booking — the page was not drawn yet):
            # not read → silent retry (10 min later / another profile); Zalo only when the 3rd try failed too
            bb = str(b.get('bid') or '')[:20]
            tries = _xdb.session.execute(text("SELECT MIN(COALESCE(fetch_tries, 0)) FROM mail_alerts WHERE booking_id = :b AND kind IN ('last', 'new', 'msg', 'redo')"),
                                         {'b': bb}).scalar()
            if tries is not None and tries < 3:
                continue
            lines.append(f"Chưa lấy được {bb} ({str(b.get('why') or '')[:50]})" + (' — đã thử 3 lần, mở Booking xem giúp' if tries else ''))
        note = str(d.get('note') or '').strip()[:220]
        if 'đăng xuất' in note and 'đã tự xóa TOÀN BỘ' not in note:   # Dec 26: just cleaned → that profile tries again
            # Nov 24: Booking logs out on every reservation page (its own block) → no new-guest opening for 6 h
            # Dec 31: only THAT Chrome profile (Booking account) — it used to stop the other accounts too
            p8 = re.sub(r'[^\w]', '', str(d.get('pid') or ''))[:8]
            _zbot_put(_xdb, 'ext_pause_' + (p8 if len(p8) == 8 else 'until'), (now + timedelta(hours=6)).strftime('%Y-%m-%d %H:%M'))
        if note and not note.startswith('✅'):
            lines.append(note)
        if not lines:
            return jsonify({'success': True})
        icon = '⚠️' if bad or (note and not note.startswith('✅')) or any('chưa thấy' in x for x in lines) else '✅'
        mail_notify(_xdb, f"{icon} {acc} · {now.hour}:{now.minute:02d} · khách mới\n" + '\n'.join(lines))
        return jsonify({'success': True})
    hotels = {str(h) for h in (d.get('hotels') or []) if str(h).isdigit()}
    pid = re.sub(r'[^\w-]', '', str(d.get('pid') or ''))[:40]
    # 1.50 (Nov 22: both profiles silently stayed on an old extension for hours): remember which version each Chrome
    # profile runs (written when it changes, else once a day) → `ext_versions` in moi_settings
    ver = re.sub(r'[^\d.]', '', str(d.get('ver') or ''))[:12]
    if ver and pid:
        vs = _zbot_get(_xdb, 'ext_versions') or {}
        stamp = _vn_now().strftime('%d/%m %H:%M')
        if (vs.get(pid) or {}).get('ver') != ver or (vs.get(pid) or {}).get('at', '')[:5] != stamp[:5]:
            vs[pid] = {'ver': ver, 'acc': acc, 'at': stamp}
            _zbot_put(_xdb, 'ext_versions', vs)
    pause = max(str(_zbot_get(_xdb, 'ext_pause_until') or ''), str(_zbot_get(_xdb, 'ext_pause_' + re.sub(r'[^\w]', '', pid)[:8]) or '') if pid else '')
    if pause and _vn_now().strftime('%Y-%m-%d %H:%M') < pause:
        return jsonify({'success': True, 'items': [], 'paused_until': pause})   # Booking block → do not open guests
    if is_railway and d.get('take'):                      # never from the tests (real DB, real guests)
        try:
            pic_queue(_xdb, hotels)
        except Exception as e:
            _xdb.session.rollback()
            print(f'⚠️ pic_queue: {e}')
    items = [{'bid': r[0], 'prop': r[1] or '', 'hotel_id': r[3], 'retry': bool(r[2])} for r in _pending_rows(_xdb, pid, hotels)]
    if items and d.get('take'):
        _xdb.session.execute(text("""UPDATE mail_alerts SET fetch_tries = COALESCE(fetch_tries, 0) + 1, fetch_at = :now,
                fetch_pids = CASE WHEN :pid = '' THEN fetch_pids ELSE concat_ws(',', NULLIF(fetch_pids, ''), :pid) END
            WHERE booking_id = ANY(:b)"""), {'b': [i['bid'] for i in items], 'now': _vn_now(), 'pid': pid})
        _xdb.session.commit()
    return jsonify({'success': True, 'items': items})


# ── 📩 Hỏi WhatsApp từ điện thoại (owner, Nov 27: "khách không có số / đặt qua đối tác … chỉ ngồi máy tính mới bấm được
# tin xin WhatsApp — tạo nút trên app điện thoại … tự động nhắn cho khách, mở Chrome và mở đặt phòng của khách đó").
# /moi button → a job in `ext_chat_jobs` → the extension of the Chrome profile whose Booking account HAS that property
# (polls /api/ext/chat_jobs every minute, PC at home on) opens the reservation, types the 'Xin số …' message (the same
# one 💬 Điền tin preselects: cn → WeChat, vn → Zalo/WhatsApp VI, others → WhatsApp EN) into Booking's chat box and
# presses Booking's Gửi (owner asked for it to be sent, one guest per tap — never in bulk) → /api/ext/chat_done → one
# Zalo line. A job not finished in 10 min is offered again (2 tries); a job that reached the Gửi click is never re-sent.
_CHAT_READY = False


def _chat_ensure(_xdb):
    global _CHAT_READY
    if _CHAT_READY:
        return
    _xdb.session.execute(text("""
        CREATE TABLE IF NOT EXISTS ext_chat_jobs (
            id SERIAL PRIMARY KEY, booking_id VARCHAR(40) NOT NULL, hotel_id VARCHAR(20) NOT NULL, guest VARCHAR(200),
            tpl VARCHAR(200), body TEXT NOT NULL, status VARCHAR(10) NOT NULL DEFAULT 'wait', note TEXT,
            tries INTEGER NOT NULL DEFAULT 0, pid VARCHAR(40), created_at TIMESTAMP NOT NULL, taken_at TIMESTAMP,
            done_at TIMESTAMP)"""))
    # owner Dec 12: a 2nd kind of job — 'huy' = the last-minute cancellation message ('wa' = ask for WhatsApp)
    _xdb.session.execute(text("ALTER TABLE ext_chat_jobs ADD COLUMN IF NOT EXISTS kind VARCHAR(10) NOT NULL DEFAULT 'wa'"))
    _xdb.session.commit()
    _CHAT_READY = True


ASK_WA_EN, ASK_WA_VI = 'Hỏi WhatsApp qua Booking (EN)', 'Hỏi WhatsApp qua Booking (VI)'
# owner Dec 12: "🚫 Nhắn báo hủy phút chót" = this Mẫu Câu template (category '8 · Sự cố phòng – Đổi / Hủy'), sent the same way
HUY_PHUT_CHOT = 'Room Unavailable - HỦY PHÒNG PHÚT CHÓT'
CHAT_KIND_LABEL = {'wa': 'hỏi WhatsApp', 'huy': 'báo hủy phút chót'}


def _chat_label(kind, tpl=''):
    return 'hỏi WeChat' if kind == 'wa' and tpl == AUTO_MSG_ZH_NAME else CHAT_KIND_LABEL.get(kind, 'khách')


def _hotel_by_room(_xdb, bid, room):
    """Last resort (Dec 11): the room type ("Studio with Terrace (101 - 103 TN)") belongs to one Booking property → the
    property id of the other bookings of that room type (saved id, else their listing name)."""
    parts = [re.sub(r'^\s*\d+\s+', '', x).strip() for x in str(room or '').split(' + ') if x.strip()]
    if not parts:
        return None
    return _xdb.session.execute(text("""
        SELECT h FROM (
            SELECT COALESCE(b.hotel_id, (SELECT MIN(p.hotel_id) FROM booking_properties p
                                         WHERE """ + _prop_eq('p.name', 'b.property_name') + """)) AS h
            FROM bookings b WHERE b.booking_id <> :b AND b.accommodation_name ILIKE '%' || :r || '%') x
        WHERE h IS NOT NULL GROUP BY h ORDER BY COUNT(*) DESC LIMIT 1"""), {'b': bid, 'r': parts[0][:120]}).scalar()


def _huy_template(_xdb):
    """The last-minute cancellation template: by its name, else any template whose name says 'PHÚT CHÓT'."""
    r = _xdb.session.execute(text(
        "SELECT template_name, template_content FROM message_templates WHERE template_name = :n "
        "OR template_name ILIKE '%PHÚT CHÓT%' ORDER BY (template_name = :n) DESC, template_name LIMIT 1"),
        {'n': HUY_PHUT_CHOT}).fetchone()
    return {'name': r[0], 'content': r[1]} if r and (r[1] or '').strip() else None


def _ask_wa_text(_xdb, bid, kind='wa', zh=False):
    """(job fields, error) for the Booking-chat message of this booking: 'wa' = ask for a number, 'huy' = last-minute
    cancellation. zh = the WeChat message whatever the name says (owner's 💚 WeChat button / the Booking page says cn)."""
    _ensure_partner_column()
    _ensure_property_column()
    try:
        _mail_ensure(_xdb)
        _property_from_mail(_xdb, bid)       # saved without the listing name → take it from the Booking mail
    except Exception as e:
        _xdb.session.rollback()
        print(f'⚠️ property from mail: {e}')
    r = _xdb.session.execute(text("""
        SELECT COALESCE(g.full_name, b.guest_name), b.checkin_date, b.checkout_date, b.accommodation_name,
               b.property_name, b.booking_status,
               COALESCE(b.hotel_id, (SELECT MIN(p.hotel_id) FROM booking_properties p
                                     WHERE """ + _prop_eq('p.name', 'b.property_name') + """)), g.phone
        FROM bookings b LEFT JOIN guests g ON g.guest_id = b.guest_id
        WHERE b.booking_id = :b"""), {'b': bid}).fetchone()
    if not r:
        return None, 'Không thấy đặt phòng này'
    if (r[5] or '').lower() in ('cancelled', 'deleted'):
        return None, 'Đặt phòng này đã hủy'
    if not re.fullmatch(r'\d{6,12}', bid):
        return None, 'Không phải đặt phòng Booking (không có mã số Booking)'
    if r and not r[6]:
        r = list(r)
        r[6] = _hotel_by_room(_xdb, bid, r[3])
    if not r[6]:
        return None, 'Chưa biết chỗ nghỉ Booking của khách này — mở đặt phòng này trên máy tính một lần'
    name = r[0] or ''
    tpls = {t['name']: t for t in _auto_msg_templates()}
    # owner Nov 27 ("câu bấm trên đt cho khách không liên lạc được"): the button has its OWN messages, editable in Mẫu Câu,
    # category 'Hỏi WhatsApp qua Booking' — "we could not reach you, message me on WhatsApp <owner's number>".
    # Chinese guests keep the WeChat one; the 'Xin số …' ones are only a fallback.
    own = {n: {'name': n, 'content': c} for n, c in _xdb.session.execute(text(
        "SELECT template_name, template_content FROM message_templates WHERE template_name = ANY(:n)"),
        {'n': [ASK_WA_EN, ASK_WA_VI]}).fetchall()}
    if kind == 'huy':
        t = _huy_template(_xdb)
        if not t:
            return None, f'Không thấy mẫu "{HUY_PHUT_CHOT}" — kiểm tra Mẫu Câu'
        own = {}
    vn = _is_vn_guest(name) or _vn_guest_name(name)   # Dec 11: a Vietnamese name without the 'vn' tag (/moi says Tiếng Việt)
    if kind != 'huy':
        t = (tpls.get(AUTO_MSG_ZH_NAME) if zh or _zh_guest(name, r[7]) else None) \
            or own.get(ASK_WA_VI if vn else ASK_WA_EN) \
            or tpls.get(AUTO_MSG_PARTNER_VI_NAME if vn else AUTO_MSG_PARTNER_NAME)
    if not t:
        return None, 'Không thấy mẫu "Xin số …" — kiểm tra Mẫu Câu'
    cho = r[4] or ''
    room = _room_label(r[3])
    ten = re.sub(r'\s+[a-z]{2}$', '', name).strip() or 'bạn'
    body = ((t['content'] or '').replace('{cho}', f' {cho}' if cho else '').replace('{ten}', ten)
            .replace('{nhan}', r[1].strftime('%d/%m') if r[1] else '').replace('{tra}', r[2].strftime('%d/%m') if r[2] else '')
            .replace('{phong}', f' ({room})' if room else ''))
    return {'hotel_id': str(r[6]), 'guest': name[:200], 'tpl': t['name'][:200], 'body': body, 'kind': kind}, None


def _chat_job_info(row):
    return {'id': row[0], 'status': row[1], 'note': row[2] or '', 'at': row[3].strftime('%H:%M %d/%m'),
            'done': row[4].strftime('%H:%M %d/%m') if row[4] else '', 'tpl': row[5] or ''}


@app.route('/api/moi/ask_wa', methods=['GET', 'POST'])
def moi_ask_wa():
    """GET ?booking_id=&kind= → the last job of this guest. POST {booking_id, kind?, again?} → queue the message (the PC
    sends it). kind 'wa' (default) = ask for WhatsApp, 'huy' = last-minute cancellation (owner Dec 12). zh = WeChat."""
    from core.models import db as _xdb
    _chat_ensure(_xdb)
    d = (request.get_json(silent=True) or {}) if request.method == 'POST' else {}
    bid = str(d.get('booking_id') or request.args.get('booking_id') or '').strip()[:40]
    kind = 'huy' if str(d.get('kind') or request.args.get('kind') or '') == 'huy' else 'wa'
    last = _xdb.session.execute(text("""SELECT id, status, note, created_at, done_at, tpl FROM ext_chat_jobs
                                         WHERE booking_id = :b AND kind = :k ORDER BY id DESC LIMIT 1"""),
                                {'b': bid, 'k': kind}).fetchone()
    info = _chat_job_info(last) if last else None
    if request.method == 'GET':
        return jsonify({'success': True, 'job': info})
    zh = kind == 'wa' and bool(d.get('zh'))
    if last and last[1] == 'wait' and zh and last[5] != AUTO_MSG_ZH_NAME:     # WhatsApp still waiting → make it WeChat
        job, err = _ask_wa_text(_xdb, bid, kind, zh=True)
        if err:
            return jsonify({'success': False, 'error': err})
        if _xdb.session.execute(text("UPDATE ext_chat_jobs SET tpl = :t, body = :x WHERE id = :i AND status = 'wait'"),
                                {'t': job['tpl'], 'x': job['body'], 'i': last[0]}).rowcount:
            info['tpl'] = job['tpl']
        _xdb.session.commit()
    if last and last[1] in ('wait', 'taken'):
        return jsonify({'success': True, 'job': info, 'queued': True})
    if last and last[1] == 'sent' and not d.get('again'):
        return jsonify({'success': False, 'job': info, 'already': True,
                        'error': f"Đã nhắn khách này lúc {info['done']}. Gửi lại lần nữa?"})
    job, err = _ask_wa_text(_xdb, bid, kind, zh=zh)
    if err:
        return jsonify({'success': False, 'error': err})
    now = _vn_now()
    i = _xdb.session.execute(text("""INSERT INTO ext_chat_jobs (booking_id, hotel_id, guest, tpl, body, created_at, kind)
                                     VALUES (:b, :h, :g, :t, :x, :now, :k) RETURNING id"""),
                             {'b': bid, 'h': job['hotel_id'], 'g': job['guest'], 't': job['tpl'], 'x': job['body'],
                              'now': now, 'k': kind}).scalar()
    _xdb.session.commit()
    return jsonify({'success': True, 'job': {'id': i, 'status': 'wait', 'note': '', 'tpl': job['tpl'],
                                             'at': now.strftime('%H:%M %d/%m'), 'done': ''}})


@app.route('/api/ext/chat_jobs', methods=['POST'])
def ext_chat_jobs():
    """The extension asks for ONE waiting job of its Booking account's properties (and takes it)."""
    err = _ext_auth_error()
    if err:
        return err
    from core.models import db as _xdb
    _chat_ensure(_xdb)
    d = request.get_json(silent=True) or {}
    hotels = [str(h) for h in (d.get('hotels') or []) if str(h).isdigit()]
    pid = re.sub(r'[^\w-]', '', str(d.get('pid') or ''))[:40]
    now = _vn_now()
    # taken but never finished (tab closed, PC asleep …) and the Gửi click never reported → offered again, 2 tries
    stale = _xdb.session.execute(text("""UPDATE ext_chat_jobs SET status = CASE WHEN tries >= 2 THEN 'fail' ELSE 'wait' END,
                                     note = CASE WHEN tries >= 2 THEN 'máy tính không mở được đặt phòng (2 lần)' ELSE note END,
                                     done_at = CASE WHEN tries >= 2 THEN :now ELSE done_at END
                                 WHERE status = 'taken' AND taken_at < :old RETURNING status, guest, booking_id, kind, tpl"""),
                                 {'now': now, 'old': now - timedelta(minutes=10)}).fetchall()
    _xdb.session.commit()
    for f in stale:
        if f[0] == 'fail':
            mail_notify(_xdb, f"⚠️ Chưa nhắn {_chat_label(f[3], f[4])} được: {f[1] or f[2]} ({f[2]}) — máy tính không mở được đặt phòng")
    row = None
    if hotels:
        row = _xdb.session.execute(text("""SELECT id, booking_id, hotel_id, body, guest FROM ext_chat_jobs
                WHERE status = 'wait' AND hotel_id = ANY(:h) AND created_at > :young
                  AND (booking_id NOT LIKE '9990%' OR NOT :live) ORDER BY id LIMIT 1"""),
                {'h': hotels, 'young': now - timedelta(hours=6), 'live': is_railway}).fetchone()
    if row and d.get('take', True):
        _xdb.session.execute(text("UPDATE ext_chat_jobs SET status = 'taken', taken_at = :now, tries = tries + 1, pid = :p WHERE id = :i"),
                             {'now': now, 'p': pid, 'i': row[0]})
        _xdb.session.commit()
    return jsonify({'success': True, 'jobs': [{'job': row[0], 'bid': row[1], 'hotel_id': row[2], 'text': row[3], 'guest': row[4]}] if row else [],
                    'mai': _mai_offer(_xdb, hotels)})


@app.route('/api/ext/chat_text', methods=['POST'])
def ext_chat_text():
    """{job, text} — the reservation page is open, just before typing: a guest saved without a country code whose page says
    cn / hk / mo / tw gets the WeChat message instead of the WhatsApp one (owner Dec 27). → {text, zh}"""
    err = _ext_auth_error()
    if err:
        return err
    from core.models import db as _xdb
    _chat_ensure(_xdb)
    d = request.get_json(silent=True) or {}
    jid = int(d.get('job') or 0)
    r = _xdb.session.execute(text("SELECT booking_id, guest, kind, tpl, body, status FROM ext_chat_jobs WHERE id = :i"), {'i': jid}).fetchone()
    if not r:
        return jsonify({'success': False, 'error': 'no job'}), 404
    body, zh = r[4], r[3] == AUTO_MSG_ZH_NAME
    if r[2] == 'wa' and r[5] == 'taken' and not zh and _zh_guest(r[1], '', str(d.get('text') or '')[:60000]):
        job, _e = _ask_wa_text(_xdb, r[0], 'wa', zh=True)
        if job and job['tpl'] == AUTO_MSG_ZH_NAME:
            body, zh = job['body'], True
            _xdb.session.execute(text("UPDATE ext_chat_jobs SET tpl = :t, body = :x WHERE id = :i"), {'t': job['tpl'], 'x': body, 'i': jid})
            _xdb.session.commit()
    return jsonify({'success': True, 'text': body, 'zh': zh})


@app.route('/api/ext/chat_done', methods=['POST'])
def ext_chat_done():
    """{job, ok, clicked, final, why} — the extension finished one job → status + one Zalo line."""
    err = _ext_auth_error()
    if err:
        return err
    from core.models import db as _xdb
    _chat_ensure(_xdb)
    d = request.get_json(silent=True) or {}
    jid = int(d.get('job') or 0)
    r = _xdb.session.execute(text("SELECT guest, booking_id, status, tries, kind, tpl FROM ext_chat_jobs WHERE id = :i"), {'i': jid}).fetchone()
    if not r:
        return jsonify({'success': False, 'error': 'no job'}), 404
    ok, why = bool(d.get('ok')), str(d.get('why') or '').strip()[:200]
    # not sent and Gửi never clicked → offered again by the 10-minute rule ('wait'); clicked / final → never again
    st = 'sent' if ok else ('fail' if d.get('clicked') or d.get('final') or (r[3] or 0) >= 2 else 'wait')
    _xdb.session.execute(text("UPDATE ext_chat_jobs SET status = :s, note = :n, done_at = :now WHERE id = :i"),
                         {'s': st, 'n': why, 'now': _vn_now(), 'i': jid})
    _xdb.session.commit()
    if st == 'sent':
        mail_notify(_xdb, f"✅ Đã nhắn {_chat_label(r[4], r[5])} qua Booking: {r[0] or r[1]} ({r[1]})")
    elif st == 'fail':
        mail_notify(_xdb, f"⚠️ Chưa nhắn {_chat_label(r[4], r[5])} được: {r[0] or r[1]} ({r[1]}) — {why or 'lỗi không rõ'}. Mở Booking xem giúp")
    return jsonify({'success': True, 'status': st})


def _claim_today(_xdb, key, day):
    """True for the first caller of the day only (several gunicorn workers tick at the same minute)."""
    got = _xdb.session.execute(text(
        "INSERT INTO moi_settings (key, value) VALUES (:k, :d) ON CONFLICT (key) DO UPDATE "
        "SET value = EXCLUDED.value WHERE moi_settings.value < EXCLUDED.value RETURNING value"),
        {'k': key, 'd': json.dumps(day)}).fetchone()
    _xdb.session.commit()
    return bool(got)


def morning_watch(now):
    """7:20–7:59 VN: no run started today → one warning; a run started > 30 min ago and not finished → one warning."""
    from core.models import db as _xdb
    with app.app_context():
        try:
            st = _zbot_get(_xdb, 'morning_status') or {}
            day = now.date().isoformat()
            today = isinstance(st, dict) and st.get('day') == day
            if today and st.get('start_at'):
                late = []
                for acc, t in (st.get('open') or {}).items():
                    try:
                        h, m = map(int, str(t).split(':'))
                    except ValueError:
                        continue
                    if now.hour * 60 + now.minute - (h * 60 + m) >= 30:
                        late.append(f"{acc} (bắt đầu {h}:{m:02d})")
                if late and _claim_today(_xdb, 'morning_hang_warned', day):
                    mail_notify(_xdb, f"⚠️ {now.hour}:{now.minute:02d} Máy tính chạy chưa xong: {', '.join(late)}.\n"
                                      "Mở máy xem trang Booking đang dừng ở đâu.")
                    return True
                return False
            if today and st.get('warned'):
                return False
            if not _claim_today(_xdb, 'morning_warned', day):
                return False
            mail_notify(_xdb, f"⚠️ {now.hour}:{now.minute:02d} Máy tính chưa chạy sáng nay.\n"
                              "Máy đang tắt / ngủ, hoặc Chrome chưa mở. Mở máy là tự chạy ngay.")
            return True
        except Exception:
            _xdb.session.rollback()
            raise
        finally:
            _xdb.session.remove()


@app.route('/api/moi/mail_bot', methods=['POST'])
def moi_mail_bot():
    """Setup of the booking bot: token (checked with getMe, then setWebhook) · test · remove a receiver · off (back to the cleaning bot)."""
    from core.models import db as _xdb
    _moi_ensure(); _mail_ensure(_xdb)
    d = request.get_json(silent=True) or {}
    act = d.get('action')
    if act == 'token':
        tok = ''.join(str(d.get('token') or '').split())
        if len(tok) < 10:
            return jsonify({'success': False, 'error': 'Mã quá ngắn — copy cả ô Bot Token'})
        if tok == _zbot_token():
            return jsonify({'success': False, 'error': 'Đây là mã của bot dọn phòng — cần tạo một bot MỚI rồi dán mã của bot mới'})
        me = _zbot2_call(_xdb, 'getMe', token=tok)
        if not me.get('ok'):
            return jsonify({'success': False, 'error': 'Zalo chưa nhận mã này: ' + str(me.get('description') or '')[:80]})
        url = 'https://' + request.host_url.split('://', 1)[1].rstrip('/') + '/zalo-bot2/hook'
        r = _zbot2_call(_xdb, 'setWebhook', {'url': url, 'secret_token': _zbot_secret(_xdb) + '2'}, token=tok)
        if not r.get('ok'):
            return jsonify({'success': False, 'error': str(r.get('description') or r)[:200]})
        _zbot_put(_xdb, 'zbot2_token', tok)
        _zbot_put(_xdb, 'zbot2_name', (me.get('result') or {}).get('account_name') or (me.get('result') or {}).get('display_name') or '')
    elif act == 'test':
        if mail_notify(_xdb, '🆕 TIN THỬ — bot báo đặt phòng đang chạy ✅') != 'bot2':
            return jsonify({'success': False, 'error': 'Chưa có ai nhận — mở Zalo, nhắn 1 tin bất kỳ cho bot mới trước'})
    elif act == 'remove':
        chats = _zbot_get(_xdb, 'zbot2_chats', {}) or {}
        chats.pop(str(d.get('id') or ''), None)
        _zbot_put(_xdb, 'zbot2_chats', chats)
    elif act == 'off':
        for k in ('zbot2_token', 'zbot2_chats', 'zbot2_name'):
            _xdb.session.execute(text("DELETE FROM moi_settings WHERE key = :k"), {'k': k})
        _xdb.session.commit()
    else:
        return jsonify({'success': False, 'error': 'Không rõ thao tác'}), 400
    return jsonify(dict(_mail_setup_info(_xdb), success=True))


def _mail_setup_info(_xdb):
    chats = _zbot_get(_xdb, 'zbot2_chats', {}) or {}
    return {'bot2': bool(_zbot2_token(_xdb)), 'bot2_name': _zbot_get(_xdb, 'zbot2_name') or '',
            'bot2_chats': [{'id': k, 'name': c.get('name') or 'Không tên'} for k, c in chats.items()]}


MAIL_SCRIPT = '''// Hotel Pro — báo thư đặt phòng Booking.com lên app. Dán toàn bộ vào script.google.com, chọn hàm "caiDat" rồi bấm Chạy 1 lần.
var HOOK = '__HOOK__';

function kiemTraThuBooking() {
  var props = PropertiesService.getScriptProperties();
  var last = Number(props.getProperty('last') || 0) || (Date.now() - 6 * 3600 * 1000);
  var newest = last;
  var threads = GmailApp.search('from:(booking.com OR guest.booking.com) after:' + Math.floor(last / 1000 - 120), 0, 50);
  threads.forEach(function (t) {
    t.getMessages().forEach(function (m) {
      var at = m.getDate().getTime();
      if (at <= last) return;
      var r = UrlFetchApp.fetch(HOOK, { method: 'post', contentType: 'application/json', muteHttpExceptions: true,
        payload: JSON.stringify({ id: m.getId(), date: at, subject: m.getSubject(), body: m.getPlainBody().slice(0, 6000) }) });
      if (r.getResponseCode() === 200 && at > newest) newest = at;
    });
  });
  if (newest > last) props.setProperty('last', String(newest));
}

// Chạy hàm này 1 lần khi muốn app nhận lại toàn bộ thư Booking từ 0 giờ hôm nay (thư đã báo rồi không báo lại).
function guiLaiHomNay() {
  var d = new Date(); d.setHours(0, 0, 0, 0);
  PropertiesService.getScriptProperties().setProperty('last', String(d.getTime()));
  kiemTraThuBooking();
}

function caiDat() {
  ScriptApp.getProjectTriggers().forEach(function (t) { ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('kiemTraThuBooking').timeBased().everyMinutes(1).create();
  kiemTraThuBooking();
}
'''


@app.route('/api/moi/mail_setup')
def moi_mail_setup():
    """📧 setup sheet: the script to paste into Google Apps Script (with this app's private address) + the last mail received."""
    from core.models import db as _xdb
    _moi_ensure(); _mail_ensure(_xdb)
    hook = 'https://' + request.host_url.split('://', 1)[1].rstrip('/') + '/api/mail-hook/' + _mail_token(_xdb)
    return jsonify(dict(_mail_setup_info(_xdb), success=True, script=MAIL_SCRIPT.replace('__HOOK__', hook),
                        last=_zbot_get(_xdb, 'mail_last'),
                        zalo=any(c.get('role') == 'owner' and c.get('on') for c in _staff_chats(_xdb).values())))


# ── 📅 Lấy cả tháng (owner Nov 25: "lấy khách ở phần Đặt phòng … Nhận phòng, từ ngày hiện tại đến cuối tháng, tình trạng OK,
# lấy toàn bộ … để có cái nhìn bao quát hơn về lịch") ──────────────────────────────────────────────────────────────────
# The extension reads Booking's reservation LIST (search_reservations, arrival date from today to the end of the month,
# status OK — every page) and sends the raw rows here. ONLY guests not in the app yet are added: a list row has less
# than the detail page (no phone, room names cut, price with/without discounts), and saving list rows over existing
# guests once overwrote ~40 of them (Nov 21, ext 1.46). Guests in the app that are no longer OK on the list are only
# REPORTED (could be cancelled / moved) — the mail alerts and the detail page decide that. The new ones get their phone
# and picture when their arrival day comes (the morning run opens each arrival) or when the owner opens them.
def _month_range_ok(row, d_from, d_to):
    ci = row.get('checkin_date')
    return bool(ci) and (not d_from or ci >= d_from) and (not d_to or ci <= d_to)


@app.route('/api/ext/month_sync', methods=['POST'])
def ext_month_sync():
    err = _ext_auth_error()
    if err:
        return err
    from core.models import db as _xdb
    from core.booking_page_parser import parse_reservation_list, is_reservation_list, hotel_id_of
    d = request.get_json(silent=True) or {}
    d_from = str(d.get('date_from') or '')[:10]
    d_to = str(d.get('date_to') or '')[:10]
    acc = str(d.get('account') or '').strip()[:40] or 'Booking'
    created, had, cancelled_rows, bad, seen, outside = [], 0, 0, [], {}, 0
    hid = ''
    for page in (d.get('pages') or [])[:20]:
        if not is_reservation_list(page.get('headers'), page.get('rows')):
            continue
        hid = hotel_id_of(page.get('url')) or str(d.get('hotel_id') or '')
        pname = _property_for(hid) if hid else ''
        for row in parse_reservation_list(page.get('headers'), page.get('rows')):
            bid = row['booking_id']
            if bid in seen:
                continue
            if not _month_range_ok(row, d_from, d_to):
                outside += 1              # the page did not apply the date filter → never report "gone" from it
                continue
            seen[bid] = row
            if row['status'] != 'ok':
                cancelled_rows += 1
                continue
            if _ext_existing(bid) or _ext_existing(f'{bid}-2'):
                had += 1
                continue
            try:
                res, _ = _ext_save_one({**row, 'hotel_id': hid, 'property_name': pname, 'cancelled': False})
            except Exception as e:
                _xdb.session.rollback()
                res = {'success': False, 'error': str(e)}
            if res.get('success') and res.get('action') == 'created':
                created.append({'bid': bid, 'name': row.get('guest_name') or bid, 'ci': row.get('checkin_date'),
                                'co': row.get('checkout_date'), 'listing': row.get('listing') or ''})
            elif res.get('success'):
                had += 1                    # a "Thêm từ ảnh" guest (TAM-…) got its real number
            else:
                bad.append(f"{bid}: {str(res.get('error') or '')[:60]}")
    # guests of this property in the app, arriving in the range, that the OK list does not show any more
    gone = []
    if hid and d_from and d_to and d.get('complete') and not outside:
        pname = _property_for(hid)
        if pname:
            for r in _xdb.session.execute(text("""SELECT booking_id, COALESCE(guest_name, booking_id), checkin_date FROM bookings
                    WHERE property_name = :p AND checkin_date BETWEEN :a AND :b
                      AND COALESCE(booking_status, '') NOT IN ('cancelled', 'deleted')
                      AND COALESCE(checkin_status, '') NOT IN ('cancelling', 'no_show')
                      AND booking_id ~ '^[0-9]{8,12}(-[0-9]+)?$'"""), {'p': pname, 'a': d_from, 'b': d_to}).fetchall():
                if r[0].split('-')[0] not in seen:
                    gone.append({'bid': r[0], 'name': r[1], 'ci': r[2].isoformat()})
    out = {'success': True, 'created': created, 'had': had, 'not_ok': cancelled_rows, 'bad': bad, 'gone': gone,
           'rows': len(seen), 'hotel_id': hid}
    try:                                 # last run per account → shown on the calendar ("Lấy cả tháng lúc …")
        st = _zbot_get(_xdb, 'month_sync') or {}
        st[f'{acc}|{hid}'] = {'at': _vn_now().strftime('%H:%M %d/%m'), 'rows': len(seen), 'new': len(created),
                              'gone': len(gone), 'from': d_from, 'to': d_to, 'acc': acc}
        _zbot_put(_xdb, 'month_sync', st)
    except Exception as e:
        print(f'[month_sync] state not saved: {e}')
    return jsonify(out)


@app.route('/api/ext/month_report', methods=['POST'])
def ext_month_report():
    """One Zalo line after the whole month run (all properties of this profile) — only when something is new / gone."""
    err = _ext_auth_error()
    if err:
        return err
    from core.models import db as _xdb
    d = request.get_json(silent=True) or {}
    acc = str(d.get('account') or '').strip()[:40] or 'Booking'
    new = [x for x in (d.get('created') or []) if isinstance(x, dict)][:30]
    gone = [x for x in (d.get('gone') or []) if isinstance(x, dict)][:15]
    note = str(d.get('note') or '').strip()[:200]
    if not (new or gone or note):
        return jsonify({'success': True, 'sent': False})
    dm = lambda s: f"{str(s)[8:10]}/{str(s)[5:7]}" if s else ''
    lines = [f"📅 {acc} · lịch cả tháng ({dm(d.get('date_from'))}→{dm(d.get('date_to'))}): {int(d.get('rows') or 0)} khách OK"]
    if new:
        lines.append(f"➕ {len(new)} khách mới vào lịch (chưa có SĐT, sẽ lấy khi khách đến):")
        lines += [f"  · {x.get('name')} · {dm(x.get('ci'))}→{dm(x.get('co'))}" for x in new[:12]]
        if len(new) > 12:
            lines.append(f"  … và {len(new) - 12} khách nữa")
    if gone:
        lines.append(f"⚠️ {len(gone)} khách trong app KHÔNG còn OK trên Booking (hủy / đổi?) — kiểm tra:")
        lines += [f"  · {x.get('name')} · {dm(x.get('ci'))} · {x.get('bid')}" for x in gone[:8]]
    if note:
        lines.append(note)
    try:
        mail_notify(_xdb, '\n'.join(lines))
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})
    return jsonify({'success': True, 'sent': True})


# ── 📥 Lấy khách ngày mai (owner, Dec 4: "cho tôi riêng một cái nút để lấy riêng khách ngày mai, chỉ lấy một ngày thôi") ──
# Dec 5: + the same for TODAY ("khi hệ thống tự động không lấy được thì có một nút để tự bấm"); both also work while the
# automatic fetching is stopped (signed out / Booking block). Slots: `mai_req0` today, `mai_req1` tomorrow.
# Button on /moi and /may-tinh → `mai_req<d>` {id, day} → the extension of each Booking account (polls chat_jobs every minute)
# reads Booking's list for THAT day only (month job with one day), adds the missing guests, then opens those of that day
# without phone / picture. State per account: `mai_acc<d>_tn` / `mai_acc<d>_chung` {id, st: run → list → done, rows, new, at}.
MAI_ACC = {'tn': 'Thọ Nhuộm', 'chung': 'Hàng Bạc · Hàng Bè · Hội Vũ · Hàng Muối', '25hv': '25HV'}
MAI_25HV = {'17868176', '17948224'}       # the 3rd account (Dec 25): it used to answer for 'chung' → the main account got no turn


def _mai_acc(_xdb, hotels):
    """Which Booking account a Chrome profile has: its properties include Thọ Nhuộm's (hotel 17144562) or not."""
    hs = {str(h) for h in hotels}
    return 'tn' if '17144562' in hs else '25hv' if hs & MAI_25HV else 'chung'


def _mai_min(at):
    """Minutes since 'YYYY-MM-DD HH:MM:SS'."""
    try:
        return (_vn_now() - datetime.strptime(str(at), '%Y-%m-%d %H:%M:%S')).total_seconds() / 60
    except ValueError:
        return 9999


def _mai_offer(_xdb, hotels):
    """The waiting request for this Chrome profile (today's first), or None (asked > 3 h ago / this account has it already)."""
    for d in (0, 1) if hotels else ():
        q = _zbot_get(_xdb, f'mai_req{d}') or {}
        if not q.get('id') or _mai_min(q.get('at')) > 180:
            continue
        a = _zbot_get(_xdb, f'mai_acc{d}_' + _mai_acc(_xdb, hotels)) or {}
        if a.get('id') != q['id'] or (a.get('st') == 'run' and _mai_min(a.get('at')) > 15 and a.get('n', 1) < 2):
            return {'id': q['id'], 'day': q['day']}
    return None


def _mai_missing(_xdb):
    """Bookings for TODAY whose mail came > 5 min ago but that are not in the app (the automatic fetch did not get them)."""
    _mail_ensure(_xdb)
    now = _vn_now()
    apt = {'1': 'Hàng Bạc', '2': 'Hàng Bè', '506': 'Hội Vũ', '877': 'Thọ Nhuộm', '878': 'Hàng Muối'}
    return [{'bid': r[0], 'apt': apt.get(str(r[1] or ''), '')} for r in _xdb.session.execute(text("""
        SELECT m.booking_id, MAX(m.apt::text) FROM mail_alerts m
        WHERE m.kind IN ('last', 'new') AND m.day = :d AND m.booking_id <> '' AND m.booking_id NOT LIKE '9990%' AND m.at < :t
          AND NOT EXISTS (SELECT 1 FROM mail_alerts c WHERE c.kind = 'cancel' AND c.booking_id = m.booking_id)
          AND NOT EXISTS (SELECT 1 FROM bookings b WHERE b.booking_id = m.booking_id OR b.booking_id LIKE m.booking_id || '-%')
        GROUP BY 1 ORDER BY 1"""), {'d': now.date(), 't': now - timedelta(minutes=5)})]


@app.route('/api/moi/mai', methods=['GET', 'POST'])
def moi_mai():
    """POST {d: 0 today | 1 tomorrow} = the owner tapped the button · GET = how far each Booking account is."""
    from core.models import db as _xdb
    _moi_ensure()
    now = _vn_now()
    if request.method == 'POST':
        d = 0 if (request.get_json(silent=True) or {}).get('d') == 0 else 1
        _zbot_put(_xdb, f'mai_req{d}', {'id': now.strftime('%d%H%M%S') + str(d), 'day': (now + timedelta(days=d)).strftime('%Y-%m-%d'),
                                        'at': now.strftime('%Y-%m-%d %H:%M:%S')})
    reqs = []
    for d in (0, 1):
        q, accs = _zbot_get(_xdb, f'mai_req{d}') or {}, []
        for k, name in MAI_ACC.items():
            a = _zbot_get(_xdb, f'mai_acc{d}_{k}') or {}
            a = a if q.get('id') and a.get('id') == q['id'] else {}
            if k == '25hv' and not a:             # its Chrome is not always open → shown once it answers, never waited for
                continue
            st = a.get('st') or 'wait'
            if st == 'list' and _mai_min(a.get('at')) > 20:    # the guests are in; opening them for the phone got stuck
                st = 'done'
            accs.append({'name': name, 'st': st, 'rows': a.get('rows', 0), 'new': a.get('new', 0)})
        reqs.append({'day': q.get('day') or '', 'age': round(_mai_min(q.get('at')), 1) if q else 9999, 'accs': accs})
    return jsonify({'success': True, 'reqs': reqs, 'missing': _mai_missing(_xdb), 'redo_n': len(_redo_candidates(_xdb))})


@app.route('/api/ext/mai', methods=['POST'])
def ext_mai():
    """The extension: {id, hotels, st: 'run' | 'list' | 'done', rows, created, day}. 'list' → the guests of that day to open."""
    err = _ext_auth_error()
    if err:
        return err
    from core.models import db as _xdb
    d = request.get_json(silent=True) or {}
    rd = 0 if str(d.get('id') or '').endswith('0') else 1         # which button (last digit of the id)
    q = _zbot_get(_xdb, f'mai_req{rd}') or {}
    hotels = [str(h) for h in (d.get('hotels') or []) if str(h).isdigit()]
    st = d.get('st')
    if not hotels or not q.get('id') or d.get('id') != q['id'] or st not in ('run', 'list', 'done'):
        return jsonify({'success': False, 'items': []})
    k = _mai_acc(_xdb, hotels)
    a = _zbot_get(_xdb, f'mai_acc{rd}_{k}') or {}
    a = a if a.get('id') == q['id'] else {'id': q['id']}
    a['at'], a['st'], items = _vn_now().strftime('%Y-%m-%d %H:%M:%S'), st, []
    if st == 'run':
        a['n'] = a.get('n', 0) + 1
    if st == 'list':
        new = [x for x in (d.get('created') or []) if isinstance(x, dict)][:30]
        a['rows'], a['new'] = int(d.get('rows') or 0), len(new)
        _ensure_shot_table()
        seen = set()
        for r in _xdb.session.execute(text("""SELECT b.booking_id, b.property_name, p.hotel_id FROM bookings b
                JOIN booking_properties p ON """ + _prop_eq('p.name', 'b.property_name') + """
                LEFT JOIN guests g ON g.guest_id = b.guest_id
                WHERE b.checkin_date = :d AND p.hotel_id = ANY(:h) AND b.booking_id ~ '^[0-9]{8,12}(-[0-9]+)?$'
                  AND (b.booking_id NOT LIKE '9990%' OR NOT :live) AND b.via_partner IS NOT TRUE
                  AND COALESCE(b.booking_status, '') NOT IN ('cancelled', 'deleted')
                  AND COALESCE(b.checkin_status, '') NOT IN ('cancelling', 'no_show')
                  AND (COALESCE(g.phone, '') = '' OR NOT EXISTS (SELECT 1 FROM booking_screenshots s WHERE s.booking_id = b.booking_id AND COALESCE(s.method, '') <> 'bad'))
                ORDER BY b.booking_id"""), {'d': datetime.strptime(q['day'], '%Y-%m-%d').date(), 'h': hotels, 'live': is_railway}):
            bid = r[0].split('-')[0]
            if bid not in seen and len(items) < 15:
                seen.add(bid)
                items.append({'bid': bid, 'prop': r[1], 'hotel_id': r[2]})
        if not items:
            a['st'] = 'done'
        mail_notify(_xdb, f"📥 Khách {'ngày mai' if rd else 'hôm nay'} {q['day'][8:]}/{q['day'][5:7]} · {MAI_ACC[k]}: {a['rows']} khách, "
                    + (f'{len(new)} khách mới thêm' + (', còn lại đã có sẵn trong app' if a['rows'] > len(new) else '') if new
                       else 'đã có sẵn trong app' if a['rows'] else 'không có ai đến')
                    + ''.join(f"\n  · {x.get('name')}" for x in new[:15]))
    _zbot_put(_xdb, f'mai_acc{rd}_{k}', a)
    return jsonify({'success': True, 'items': items})


# ── 🧹 Xóa sạch cookie from the phone (owner Dec 26: "không có cách nào để bấm trên điện thoại à? Bấm trên app") ──
# One Booking account = one Chrome profile (pid). Its extension asks /api/ext/clean every 30 s (also while signed out / paused)
# → `ext_seen_<pid8>` {hotels, acc, at} (written every 3 min at most). The owner's tap → `ext_clean_<pid8>` {id, at, st: wait →
# taken → done → in | fail}. Handed out ONCE and only within 10 min of the tap: a PC switched on hours later clears nothing.
CLEAN_APT = {'1': 'Hàng Bạc', '2': 'Hàng Bè', '506': 'Hội Vũ', '877': 'Thọ Nhuộm', '878': 'Hàng Muối'}


def _clean_list(_xdb):
    out = []
    for k, v in _xdb.session.execute(text("SELECT key, value FROM moi_settings WHERE key LIKE 'ext\\_seen\\_%' ORDER BY key")).fetchall():
        s, pid = json.loads(v), k[9:]
        if _mai_min(s.get('at')) > 3 * 1440:
            continue
        apts = []
        for h in s.get('hotels') or []:
            n = CLEAN_APT.get(str(_bkcal_apt_of(_xdb, h) or ''))
            if n and n not in apts:
                apts.append(n)
        acc = s.get('acc') if s.get('acc') not in ('', 'Booking', None) else ''
        c = _zbot_get(_xdb, 'ext_clean_' + pid) or {}
        age, st, err = _mai_min(c.get('at')), c.get('st') or '', c.get('err') or ''
        if age > 180:
            st = ''
        elif st == 'wait' and age > 10:
            st, err = 'fail', 'máy tính không nhận lệnh'
        elif st == 'taken' and age > 10:
            st, err = 'fail', 'máy tính không báo lại'
        elif st == 'done' and age > 10:
            st = 'slow'
        out.append({'pid': pid, 'name': ' · '.join(x for x in [acc, ', '.join(apts)] if x) or 'Tài khoản Booking', 'online': _mai_min(s['at']) < 8,
                    'seen': s['at'][11:16] + ' ' + s['at'][8:10] + '/' + s['at'][5:7], 'st': st, 'err': err,
                    'at': str(c.get('at') or '')[11:16] if st else ''})
    return out


@app.route('/api/moi/clean', methods=['GET', 'POST'])
def moi_clean():
    """POST {pid} = the owner asked to clear that Chrome profile · GET = the profiles and how far each one is."""
    from core.models import db as _xdb
    _moi_ensure()
    if request.method == 'POST':
        pid = re.sub(r'[^\w]', '', str((request.get_json(silent=True) or {}).get('pid') or ''))[:8]
        if not pid or not _zbot_get(_xdb, 'ext_seen_' + pid):
            return jsonify({'success': False, 'error': 'Không thấy máy tính này'}), 404
        c = _zbot_get(_xdb, 'ext_clean_' + pid) or {}
        if c.get('st') not in ('wait', 'taken') or _mai_min(c.get('at')) > 10:
            _zbot_put(_xdb, 'ext_clean_' + pid, {'id': secrets.token_hex(6), 'at': _vn_now().strftime('%Y-%m-%d %H:%M:%S'), 'st': 'wait'})
    return jsonify({'success': True, 'list': _clean_list(_xdb)})


@app.route('/api/ext/clean', methods=['POST'])
def ext_clean():
    """The extension: {pid, hotels, account} = anything to clear? → {id} once · {st: done | fail | in, id, error} = the report."""
    err = _ext_auth_error()
    if err:
        return err
    from core.models import db as _xdb
    _moi_ensure()
    d = request.get_json(silent=True) or {}
    pid = re.sub(r'[^\w]', '', str(d.get('pid') or ''))[:8]
    if len(pid) < 8:
        return jsonify({'success': False})
    hotels = sorted({str(h) for h in (d.get('hotels') or []) if str(h).isdigit()})[:30]
    now, st = _vn_now(), d.get('st')
    c = _zbot_get(_xdb, 'ext_clean_' + pid) or {}
    if st in ('done', 'fail', 'in'):
        if d.get('id') and d.get('id') == c.get('id'):
            c.update(st=st, err=str(d.get('error') or '')[:120])
            _zbot_put(_xdb, 'ext_clean_' + pid, c)
        if st == 'done':
            # clean again → the 6 h pause ends, and today's guests of this account that used up their 3 tries get ONE more
            _zbot_put(_xdb, 'ext_pause_until', '')
            if _zbot_get(_xdb, 'ext_pause_' + pid):
                _zbot_put(_xdb, 'ext_pause_' + pid, '')
            _mail_ensure(_xdb)
            _xdb.session.execute(text("""UPDATE mail_alerts m SET fetch_tries = 2
                WHERE ((m.kind IN ('last', 'new', 'msg') AND m.day = :d) OR (m.kind = 'redo' AND m.fetched_at IS NULL AND m.at > :since))
                  AND COALESCE(m.fetch_tries, 0) >= 3
                  AND EXISTS (SELECT 1 FROM booking_properties p WHERE """ + _prop_eq('p.name', 'm.prop') + """ AND p.hotel_id = ANY(:h))"""),
                                 {'d': now.date(), 'h': hotels, 'since': now - timedelta(hours=REDO_HOURS)})
            _xdb.session.commit()
        return jsonify({'success': True})
    s = _zbot_get(_xdb, 'ext_seen_' + pid) or {}
    acc = str(d.get('account') or '').strip()[:40]
    if s.get('hotels') != hotels or s.get('acc') != acc or _mai_min(s.get('at')) > 3:
        _zbot_put(_xdb, 'ext_seen_' + pid, {'hotels': hotels, 'acc': acc, 'at': now.strftime('%Y-%m-%d %H:%M:%S')})
    if c.get('st') == 'wait' and _mai_min(c.get('at')) <= 10:
        c['st'] = 'taken'
        _zbot_put(_xdb, 'ext_clean_' + pid, c)
        return jsonify({'success': True, 'id': c['id']})
    return jsonify({'success': True})


# ── 🔁 Lấy lại đặt phòng (owner Dec 12: "có những lúc không lấy được những đặt phòng mới — có nút nào, hoặc tôi chụp màn hình
# những đặt phòng mới được gửi thông báo qua Zalo bot, và hệ thống lấy lại chính xác những đặt phòng đó"). The owner picks
# booking numbers: from the list of Booking mails whose guest is not (fully) in the app, from screenshots of the Zalo bot's
# messages ("Mã 6373767596", read on the server by RapidOCR — the reader of Nộp & Chi's receipts) or typed by hand → one
# `mail_alerts` row kind 'redo' per booking (prop = the Booking property) → `_pending_query` hands it to the Chrome profile
# whose Booking account has that property, ANY arrival day, for REDO_HOURS, 3 tries → the extension opens + saves it like a
# new guest (no extension change) → mail_fetched marks it done → the usual "✅ … khách mới" Zalo line.
REDO_HOURS = 24
PIC_WHY = 'Thiếu ảnh (tự lấy)'
PIC_MAX = 8            # guests per round: the extension gives one round 12 minutes


def pic_candidates(_xdb):
    """Guests arriving today / tomorrow, not cancelled, whose Booking picture is missing or wrong. Not one opened in the last
    30 minutes (a run may still be on it)."""
    _mail_ensure(_xdb); _ensure_shot_table()
    now = _vn_now()
    return [r[0] for r in _xdb.session.execute(text("""
        SELECT b.booking_id FROM bookings b
        WHERE b.checkin_date BETWEEN :d AND :d2 AND b.booking_id ~ '^[0-9]{8,12}$'
          AND (b.booking_id NOT LIKE '9990%' OR NOT :live)
          AND COALESCE(b.booking_status, '') NOT IN ('cancelled', 'deleted')
          AND COALESCE(b.checkin_status, '') NOT IN ('cancelling', 'no_show')
          AND NOT EXISTS (SELECT 1 FROM booking_screenshots s WHERE s.booking_id = b.booking_id AND COALESCE(s.method, '') <> 'bad')
          AND NOT EXISTS (SELECT 1 FROM mail_alerts m WHERE m.booking_id = b.booking_id AND (m.kind = 'cancel' OR m.fetch_at > :t))
        ORDER BY b.checkin_date, b.booking_id"""),
        {'d': now.date(), 'd2': now.date() + timedelta(days=1), 'live': is_railway, 't': now - timedelta(minutes=30)}).fetchall()]


def pic_queue(_xdb, hotels):
    """Owner Dec 31 ("tại sao rất nhiều khách vẫn không có hình ảnh … phải luôn luôn có hình ảnh"): the daily list adds
    TOMORROW's guests without opening them, so they had no picture until their own arrival morning. Now every such guest of
    this profile's properties goes on the 'Lấy lại' list by itself: 3 tries, a new round after 6 hours, until the picture is in."""
    n = 0
    for bid in pic_candidates(_xdb):
        if n >= PIC_MAX:
            break
        if _xdb.session.execute(text("SELECT 1 FROM mail_alerts WHERE kind = 'redo' AND booking_id = :b AND at > :t"),
                                {'b': bid, 't': _vn_now() - timedelta(hours=6)}).fetchone():
            continue                                         # already asked (by hand or by this) → its 3 tries first
        hid = _redo_info(_xdb, bid)['hotel_id']
        if hid and str(hid) in hotels and redo_queue(_xdb, bid, PIC_WHY, hotel_id=hid):
            n += 1
    return n


_REDO_ID = re.compile(r'^\d{8,12}$')


def redo_numbers(txt):
    """Booking numbers in a text (OCR of a Zalo screenshot / typed): 'Mã 6373767596' first, else any 9–11 digit number not
    starting with 0 (a phone starts with 0 / +84; times and money have separators)."""
    t = str(txt or '')
    out = []
    for m in re.finditer(r'(?<!\w)(?:M[aã](?:\s*s[oố])?|booking|đặt phòng)\s*[:#]?\s*((?:\d[\s.]?){8,11}\d)', t, re.I):
        n = re.sub(r'\D', '', m.group(1))
        n = n[:10] if len(n) > 11 else n          # the next number on the line was glued on ('Mã 6373767596 12/12')
        if 9 <= len(n) <= 11 and n not in out:
            out.append(n)
    for m in re.finditer(r'(?<![\d+.,:/])([1-9]\d{8,10})(?![\d.,:/])', t):
        if m.group(1) not in out:
            out.append(m.group(1))
    return out[:30]


def _redo_info(_xdb, bid):
    """What the app knows of one booking number: guest, stay, place, whether it is complete, its Booking property (hotel_id,
    name — None when unknown → the owner picks it) and the state of a 'Lấy lại' request."""
    _ensure_property_column(); _ensure_shot_table()
    r = _xdb.session.execute(text("""
        SELECT b.booking_id, b.guest_name, b.checkin_date, b.checkout_date, b.hotel_id, b.property_name, b.actual_apartment,
               COALESCE(g.phone, ''), EXISTS (SELECT 1 FROM booking_screenshots s WHERE s.booking_id = b.booking_id AND COALESCE(s.method, '') <> 'bad'),
               b.via_partner IS TRUE, b.accommodation_name, COALESCE(b.checkin_status, ''), COALESCE(b.booking_status, '')
        FROM bookings b LEFT JOIN guests g ON g.guest_id = b.guest_id
        WHERE b.booking_id = :b OR b.booking_id LIKE :b || '-%' ORDER BY b.booking_id LIMIT 1"""), {'b': bid}).fetchone()
    m = _xdb.session.execute(text("""SELECT MAX(prop), MAX(apt), MAX(day), MAX(guest), BOOL_OR(kind = 'cancel')
        FROM mail_alerts WHERE booking_id = :b AND kind <> 'redo'"""), {'b': bid}).fetchone()
    hid = (r[4] if r else None) or None
    for name in ([r[5]] if r else []) + [m[0]]:
        if not hid and name and not _prop_bad(name):
            hid = _xdb.session.execute(text("SELECT MIN(p.hotel_id) FROM booking_properties p WHERE " + _prop_eq('p.name', ':n')),
                                       {'n': name}).scalar()
    if not hid and r and r[10]:
        hid = _hotel_by_room(_xdb, r[0], r[10])
    pname = _xdb.session.execute(text("SELECT name FROM booking_properties WHERE hotel_id = :h"), {'h': hid}).scalar() if hid else None
    apt = str((r[6] if r else '') or (m[1] or ''))
    q = _xdb.session.execute(text("""SELECT at, COALESCE(fetch_tries, 0), fetched_at FROM mail_alerts
        WHERE kind = 'redo' AND booking_id = :b AND at > :t ORDER BY id DESC LIMIT 1"""),
        {'b': bid, 't': _vn_now() - timedelta(hours=REDO_HOURS)}).fetchone()
    st = '' if not q else 'done' if q[2] else 'fail' if q[1] >= 3 else 'run' if q[1] else 'wait'
    ci, co = (r[2], r[3]) if r else (m[2], None)
    return {'bid': bid, 'in_app': bool(r), 'pic_at': moi_shot_times(_xdb, [bid]).get(bid, 0), 'guest': (r[1] if r else '') or (m[3] or ''),
            'stay': ' → '.join(f'{d.day}/{d.month}' for d in (ci, co) if d),
            'place': MOI_STREET.get(int(apt)) if apt.isdigit() and int(apt) in MOI_STREET else '',
            'phone': bool(r and r[7]), 'pic': bool(r and r[8]), 'partner': bool(r and r[9]),
            'cancel': bool(m[4]) or bool(r and (r[11] in ('cancelling', 'no_show') or r[12] in ('cancelled', 'deleted'))),
            'mail': m[0] is not None or m[2] is not None or bool(m[3]),
            'hotel_id': hid, 'prop': pname or '', 'st': st,
            'st_at': (q[2] or q[0]).strftime('%H:%M') if q else ''}


def redo_queue(_xdb, bid, why='Lấy lại (bấm tay)', hotel_id=None, once_hours=0):
    """Put ONE booking on the list the PC opens again on Booking (3 fresh tries). True = queued; None = its Booking property is
    not known. once_hours: not again when a request of that booking is younger (the automatic ones)."""
    _mail_ensure(_xdb)
    bid = re.sub(r'\D', '', re.sub(r'-(?:p)?\d+$', '', str(bid or '')))
    if not _REDO_ID.match(bid):
        return None
    if once_hours and _xdb.session.execute(text("SELECT 1 FROM mail_alerts WHERE kind = 'redo' AND booking_id = :b AND at > :t"),
                                           {'b': bid, 't': _vn_now() - timedelta(hours=once_hours)}).fetchone():
        return True
    hid = hotel_id or _redo_info(_xdb, bid)['hotel_id']
    name = _xdb.session.execute(text("SELECT name FROM booking_properties WHERE hotel_id = :h"), {'h': hid}).scalar() if hid else None
    if not name:
        return None
    apt = _xdb.session.execute(text("SELECT MAX(apt) FROM mail_alerts WHERE booking_id = :b"), {'b': bid}).scalar() or ''
    # one live request per booking: a new tap starts it again; the older mail rows get their 3 tries back too (the pending
    # list counts the FEWEST tries of the booking's rows)
    _xdb.session.execute(text("DELETE FROM mail_alerts WHERE kind = 'redo' AND booking_id = :b"), {'b': bid})
    _xdb.session.execute(text("""INSERT INTO mail_alerts (at, kind, booking_id, prop, apt, subject, seen)
        VALUES (:at, 'redo', :b, :p, :a, :s, TRUE)"""), {'at': _vn_now(), 'b': bid, 'p': name, 'a': apt, 's': why})
    _xdb.session.commit()
    return True


def _ext_paused(_xdb, hotels):
    """'YYYY-MM-DD HH:MM' until which the computer opens no guest of these properties ('' = it does): the whole-app pause, or
    that of a Chrome profile having one of them."""
    out = str(_zbot_get(_xdb, 'ext_pause_until') or '')
    for k, v in _xdb.session.execute(text("SELECT key, value FROM moi_settings WHERE key LIKE 'ext\\_pause\\_%' AND key <> 'ext_pause_until'")).fetchall():
        seen = _zbot_get(_xdb, 'ext_seen_' + k[len('ext_pause_'):]) or {}
        if hotels & {str(h) for h in seen.get('hotels') or []}:
            out = max(out, str(json.loads(v) or ''))
    return out if out and _vn_now().strftime('%Y-%m-%d %H:%M') < out else ''


def _redo_candidates(_xdb):
    """Booking numbers the Zalo bot announced (mails of the last 3 days: new / last-minute / change / guest message, arrival
    TODAY only — owner Dec 12: "chỉ lấy trong ngày thôi, không lấy của những ngày hôm sau" — not cancelled) that are NOT in the app — owner Dec 12: "đã có trên web app rồi thì không cần liệt kê
    nữa … Zalo báo là có nhưng trên app chưa có thì mới hiện ra". A request still running stays until the guest is in."""
    _mail_ensure(_xdb)
    now = _vn_now()
    rows = _xdb.session.execute(text("""
        SELECT m.booking_id FROM mail_alerts m
        WHERE m.booking_id ~ '^[0-9]{8,12}$' AND (m.booking_id NOT LIKE '9990%' OR NOT :live)
          AND NOT EXISTS (SELECT 1 FROM bookings b WHERE b.booking_id = m.booking_id OR b.booking_id LIKE m.booking_id || '-%')
          AND ((m.kind = 'redo' AND m.at > :since)
            OR (m.kind IN ('new', 'last', 'change', 'msg') AND m.at > :t AND m.day = :d
                AND NOT EXISTS (SELECT 1 FROM mail_alerts c WHERE c.kind = 'cancel' AND c.booking_id = m.booking_id)))
        GROUP BY m.booking_id ORDER BY MAX(m.at) DESC LIMIT 30"""),
        {'live': is_railway, 'since': now - timedelta(hours=REDO_HOURS), 't': now - timedelta(days=3), 'd': now.date()}).fetchall()
    return [r[0] for r in rows]


@app.route('/api/moi/redo', methods=['GET', 'POST'])
def moi_redo():
    """GET → {items: candidates + today's requests, props: Booking properties, paused} · GET ?bids=1,2 → those numbers only ·
    POST {bids: [...], hotels: {bid: hotel_id}} → queue 'Lấy lại' for each (a number without a known property needs one)."""
    from core.models import db as _xdb
    _moi_ensure(); _mail_ensure(_xdb)
    if request.method == 'POST':
        d = request.get_json(silent=True) or {}
        chosen = {str(k): str(v) for k, v in (d.get('hotels') or {}).items() if str(v).isdigit()}
        done, need = [], []
        for bid in [re.sub(r'\D', '', str(x)) for x in (d.get('bids') or [])][:30]:
            if not _REDO_ID.match(bid) or bid in done:
                continue
            (done if redo_queue(_xdb, bid, hotel_id=chosen.get(bid)) else need).append(bid)
        _xdb.session.commit()
        return jsonify({'success': True, 'queued': done, 'need_hotel': need,
                        'items': [_redo_info(_xdb, b) for b in done + need]})
    if request.args.get('bids') is not None:
        bids = [b for b in dict.fromkeys(re.sub(r'\D', '', x) for x in request.args['bids'].split(',')) if _REDO_ID.match(b)][:30]
    else:
        bids = _redo_candidates(_xdb)
    props = [{'hotel_id': r[0], 'name': r[1]} for r in _xdb.session.execute(text(
        "SELECT hotel_id, name FROM booking_properties ORDER BY name")).fetchall() if not _prop_bad(r[1])]
    items = [_redo_info(_xdb, b) for b in bids]
    return jsonify({'success': True, 'items': items, 'props': props, 'paused': _ext_paused(_xdb, {str(i['hotel_id']) for i in items if i['hotel_id']})})


@app.route('/api/moi/redo/read', methods=['POST'])
def moi_redo_read():
    """Screenshots of the Zalo bot's booking messages (files 'img') → the booking numbers in them (+ what the app knows)."""
    from core.models import db as _xdb
    _moi_ensure(); _mail_ensure(_xdb)
    found, read = [], 0
    for f in request.files.getlist('img')[:8]:
        img = f.read()
        if not img or len(img) > 15 * 1024 * 1024:
            continue
        lines = chi_ocr_lines(img)
        read += bool(lines)
        for n in redo_numbers('\n'.join(lines)):
            if n not in found:
                found.append(n)
    if not read:
        return jsonify({'success': False, 'error': 'Chưa đọc được ảnh — chụp lại rõ hơn hoặc gõ mã đặt phòng.'})
    return jsonify({'success': True, 'items': [_redo_info(_xdb, b) for b in found]})
