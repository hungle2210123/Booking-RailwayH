# ⏰ Zalo báo khách sắp đến (owner Dec 31: "gần trước đó một tí sẽ gửi tin nhắn thông báo qua Zalo là khách này ở căn này, phòng này
# sẽ đến"). zbot_tick calls eta_remind every minute → the booking bot (mail_notify) writes ONE message per reservation:
#   · room known   → 60 minutes before the arrival time,
#   · no room yet  → already 2 hours before ("CHƯA XẾP PHÒNG"), then again 60 minutes before once the room is chosen.
# Time = the owner's note (arrival_times), else the start of the guest's own time on Booking (booking_eta_bk).
ETA_LEAD, ETA_LEAD_NOROOM, ETA_LATE_OK = 60, 120, 10        # minutes; LATE_OK = the web was restarting at that minute


def _eta_h(t):
    return f'{int(t[:2])}h' + ('' if t[3:5] == '00' else t[3:5])


def _eta_claim(_xdb, base, val):
    """True once per reservation + time + with/without room (every gunicorn worker ticks). A changed time is told again."""
    got = _xdb.session.execute(text(
        "INSERT INTO moi_settings (key, value) VALUES (:k, :v) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value "
        "WHERE moi_settings.value IS DISTINCT FROM EXCLUDED.value RETURNING 1"),
        {'k': f'eta_told:{base}', 'v': json.dumps(val)}).fetchone()
    if got:
        _xdb.session.execute(text("DELETE FROM moi_settings WHERE key LIKE 'eta_told:%' AND value < :d"),
                             {'d': json.dumps((datetime.utcnow() - timedelta(days=4)).date().isoformat())})
    _xdb.session.commit()
    return bool(got)


def eta_due(_xdb, now):
    """[(reservation, 'HH:MM', arrival datetime, own note?, rows of its rooms)] arriving within ETA_LEAD_NOROOM."""
    day = now.date()
    rows = _xdb.session.execute(text("""
        SELECT b.booking_id, COALESCE(g.full_name, b.guest_name), g.phone, b.via_partner, b.actual_apartment, b.room_no,
               b.checkin_date, b.checkout_date, b.room_amount, b.collected_amount, m.claimed_at, m.claim_amount, t.arrival_time
        FROM bookings b LEFT JOIN guests g ON g.guest_id = b.guest_id
        LEFT JOIN payment_marks m ON m.booking_id = b.booking_id
        LEFT JOIN arrival_times t ON t.booking_id = b.booking_id
        WHERE b.checkin_date BETWEEN :a AND :z AND b.checkout_date >= :z0 AND b.booking_id !~ '-p[0-9]+$'
          AND COALESCE(b.booking_status, '') NOT IN ('cancelled', 'deleted')
          AND COALESCE(b.checkin_status, '') NOT IN ('cancelling', 'no_show', 'confirmed')
        ORDER BY b.booking_id"""), {'a': day - timedelta(days=1), 'z': day + timedelta(days=1), 'z0': day}).fetchall()
    if not rows:
        return []
    own = eta_bk_of(_xdb, [r[0] for r in rows])
    dayuse = set(_zbot_get(_xdb, 'dayuse', []) or [])
    res = {}
    for r in rows:
        if r[0] not in dayuse:
            res.setdefault(re.sub(r'-\d+$', '', r[0]), []).append(r)
    out = []
    for base, rs in res.items():
        note = min((r[12].strftime('%H:%M') for r in rs if r[12]), default='')
        t = note or (own.get(rs[0][0]) or '')[:5]
        if not re.match(r'\d\d:\d\d$', t):
            continue
        # 00:00–04:59 = the night after the check-in day (same rule as the calendar)
        at = datetime.combine(rs[0][6], datetime.strptime(t, '%H:%M').time()) + timedelta(days=1 if t < '05:00' else 0)
        if -ETA_LATE_OK <= (at - now).total_seconds() / 60 <= ETA_LEAD_NOROOM:
            out.append((base, t, at, bool(note), rs))
    return out


def eta_text(_xdb, now, base, t, at, note, rs):
    from core import journey as J
    apts = {str(a['id']): a for a in _moi_apartments(_xdb)}
    left = round((at - now).total_seconds() / 60)
    soon = 'bây giờ' if left < 5 else f'còn khoảng {left} phút' if left < 55 else 'còn khoảng 1 tiếng' if left < 75 else \
        f'còn khoảng {left // 60}h{left % 60:02d}'
    r = rs[0]
    n = guestn_of(_xdb, [base]).get(base) or 0
    where = []
    for x in rs:
        a = apts.get(str(x[4] or ''))
        where.append('⚠️ CHƯA XẾP PHÒNG' if not a else (MOI_STREET.get(a['id']) or a['name']) + ' · '
                     + (re.sub(r'^(?=\d)', 'phòng ', _moi_room_label(a, x[5])) if x[5] else '⚠️ chưa chọn phòng'))
    due = sum(tien_box(float(x[8] or 0), float(x[9] or 0), x[10], x[11])[1] for x in rs)
    phone = _real_guest_phone(r[2], bool(r[3]))
    nights = max((r[7] - r[6]).days, 1)
    lines = [f"⏰ Khách sắp đến lúc {_eta_h(t)} ({soon})", f"👤 {J.clean_name((r[1] or base).strip())}" + (f' · {n} người' if n else '') + f' · {nights} đêm']
    lines += [f'🏠 {w}' + (f' ({where.count(w)} phòng)' if where.count(w) > 1 else '') for w in dict.fromkeys(where)]
    if phone:
        lines.append(f'📞 {phone}')
    if due:
        lines.append(f"💰 Chưa trả {due:,.0f}đ".replace(',', '.'))
    if not note:
        lines.append('(Giờ khách tự ghi trên Booking)')
    return '\n'.join(lines)


def eta_remind(now):
    """Called every minute by zbot_tick. Returns the messages sent."""
    from core.models import db as _xdb
    said = []
    with app.app_context():
        try:
            for base, t, at, note, rs in eta_due(_xdb, now):
                ready = all(r[4] and r[5] for r in rs)
                if ready and (at - now).total_seconds() / 60 > ETA_LEAD:
                    continue
                if not _eta_claim(_xdb, base, f"{rs[0][6]} {t} {'P' if ready else 'U'}"):
                    continue
                said.append(eta_text(_xdb, now, base, t, at, note, rs))
                mail_notify(_xdb, said[-1])
            return said
        except Exception:
            _xdb.session.rollback()
            raise
        finally:
            _xdb.session.remove()
