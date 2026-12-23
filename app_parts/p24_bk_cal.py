# ---------------------------------------------------------------------------------------------------------------------
# 🏷️ Giá & phòng Booking (owner Dec 13 2026: "một nút gọn, đa năng: đổi giá, mở/đóng phòng, chọn loại phòng, phòng trống
# còn mấy … cho từng căn"). The owner picks a Booking property + room type + days on /moi or /may-tinh and what to change
# (Mở/Đóng, Phòng trống = rooms left to sell, Giá/đêm) → ONE job per confirmed tap in bk_cal_jobs → the home PC's Chrome
# extension (chrome_extension/bkcal.js) opens that property's "Lịch" page in the owner's own signed-in Booking, fills the
# "Ngày & giá" panel, presses Lưu, reloads and READS THE GRID BACK → /api/ext/bkcal_done → one Zalo line.
# Never bulk, never scheduled: one tap = one job. Sanity guards here: price 300.000 – 8.000.000 đ, at most 31 days, from
# today to one year ahead; a price 30 % away from what the grid showed (or an unknown current price) needs `sure`.
# The extension also reads the grid whenever the calendar page is open (bk_cal_rooms / bk_cal_days = what the sheet shows
# as "đang là"), and keeps trimmed HTML snapshots (bk_cal_snaps) so the page-reading rules can be fixed from real pages.
# ---------------------------------------------------------------------------------------------------------------------
_BKCAL_READY = False
BKCAL_PRICE_MIN, BKCAL_PRICE_MAX = 300_000, 8_000_000
BKCAL_MAX_DAYS, BKCAL_AHEAD_DAYS, BKCAL_JUMP = 31, 365, 0.30
BKCAL_SNAP_KEEP, BKCAL_SNAP_MAX = 30, 900_000
BKCAL_ALL_NIGHTS = 7                # owner Dec 19: every opening of the sheet reads ALL properties, ≥ 7 nights
BKCAL_PUB_DAYS = 14                 # 1.82 💲 guest prices: nights read per tap (one public page each)
BKCAL_FULL_DAYS = 45                # owner Dec 23: nights checked for "app đầy mà Booking còn bán" (🔒 Đóng hết phòng)
# owner Dec 13: "chỉ lấy những căn hộ hiện tại thôi, những căn đã đóng thì không nên lấy" → hidden in this sheet and never
# read / changed by the extension. A list of Booking property ids in moi_settings 'bkcal_hidden' (the sheet's
# "Chỗ nghỉ đã đóng" shows / unhides them). booking_properties rows stay (old bookings + property lookup need them).
# Until the owner changes it: 2 Double Beds Heart of Hanoi · Ha Noi Apartment Thao · Ha Noi Old Quarter Apartment L'Thao ·
# Hanoi Vintage Studio - Bathtub & Projector.
BKCAL_HIDDEN_DEFAULT = ['16993599', '16113561', '15428016', '17394751']


def _bkcal_ensure(_xdb):
    global _BKCAL_READY
    if _BKCAL_READY:
        return
    _ensure_property_column()          # booking_properties
    for q in (
        """CREATE TABLE IF NOT EXISTS bk_cal_rooms (hotel_id VARCHAR(20) NOT NULL, room_id VARCHAR(20) NOT NULL,
               name VARCHAR(200) NOT NULL, pos INTEGER NOT NULL DEFAULT 0, seen_at TIMESTAMP NOT NULL,
               PRIMARY KEY (hotel_id, room_id))""",
        """CREATE TABLE IF NOT EXISTS bk_cal_days (hotel_id VARCHAR(20) NOT NULL, room_id VARCHAR(20) NOT NULL, day DATE NOT NULL,
               status VARCHAR(10), to_sell INTEGER, booked INTEGER, price INTEGER, prices JSONB, read_at TIMESTAMP NOT NULL,
               PRIMARY KEY (hotel_id, room_id, day))""",
        """CREATE TABLE IF NOT EXISTS bk_cal_jobs (id SERIAL PRIMARY KEY, kind VARCHAR(10) NOT NULL DEFAULT 'set',
               hotel_id VARCHAR(20) NOT NULL, room_id VARCHAR(20), room_name VARCHAR(200), d_from DATE, d_to DATE,
               set_open BOOLEAN, to_sell INTEGER, price INTEGER, before JSONB, status VARCHAR(10) NOT NULL DEFAULT 'wait',
               note TEXT, tries INTEGER NOT NULL DEFAULT 0, pid VARCHAR(40), created_at TIMESTAMP NOT NULL,
               taken_at TIMESTAMP, done_at TIMESTAMP, result JSONB)""",
        """CREATE TABLE IF NOT EXISTS bk_cal_snaps (id SERIAL PRIMARY KEY, hotel_id VARCHAR(20), kind VARCHAR(20),
               url TEXT, html TEXT, at TIMESTAMP NOT NULL)""",
        # owner Dec 13 "lúc tiếng Anh lúc tiếng Việt": Booking names a room in the PAGE's language ("Deluxe King Studio" /
        # "Studio Deluxe Có Giường Cỡ King") → both kept, the app always shows ONE: the English one when known
        "ALTER TABLE bk_cal_rooms ADD COLUMN IF NOT EXISTS name_en VARCHAR(200)",
        # 1.82 (owner Dec 14 "lấy luôn cái giá mà được hiện tại đang hiển thị trên booking"): what a GUEST sees on the
        # property's public page for ONE night, 2 adults — per room type: the cheapest price now (after Genius / Late
        # Escape … ), its struck price, every rate plan; avail = false when the room type is not offered that night
        """CREATE TABLE IF NOT EXISTS bk_cal_pub (hotel_id VARCHAR(20) NOT NULL, room_id VARCHAR(20) NOT NULL, day DATE NOT NULL,
               avail BOOLEAN NOT NULL, price INTEGER, was INTEGER, left_n INTEGER, name VARCHAR(200), rates JSONB,
               read_at TIMESTAMP NOT NULL, PRIMARY KEY (hotel_id, room_id, day))"""):
        _xdb.session.execute(text(q))
    _xdb.session.commit()
    _BKCAL_READY = True


def _bkcal_hidden(_xdb):
    v = _zbot_get(_xdb, 'bkcal_hidden', BKCAL_HIDDEN_DEFAULT)
    return {str(x) for x in v} if isinstance(v, list) else set(BKCAL_HIDDEN_DEFAULT)


def _bkcal_props(_xdb):
    """Booking properties + the room types the calendar page showed for each (read by the extension); closed ones
    (bkcal_hidden) carry hidden=True."""
    props = [{'hotel_id': h, 'name': n, 'rooms': []} for h, n in _xdb.session.execute(text(
        "SELECT hotel_id, name FROM booking_properties WHERE hotel_id NOT LIKE '9990%' OR NOT :live ORDER BY name"),
        {'live': is_railway}).fetchall()]
    by = {p['hotel_id']: p for p in props}
    for h, r, n, s in _xdb.session.execute(text(
            "SELECT hotel_id, room_id, COALESCE(NULLIF(name_en, ''), name), seen_at FROM bk_cal_rooms ORDER BY hotel_id, pos, name")).fetchall():
        if h in by:
            by[h]['rooms'].append({'room_id': r, 'name': n})
            by[h]['read_at'] = max(by[h].get('read_at') or s, s)
    hidden = _bkcal_hidden(_xdb)
    # v5 (owner Dec 14 "rõ ràng"): the property's buttons say the APARTMENT the owner knows ("25 Hoi Vu"), not Booking's
    # long listing name
    try:
        from core.occupancy import load_apartments
        apts = load_apartments(_xdb.session, text)
    except Exception:
        _xdb.session.rollback()
        apts = {}
    for p in props:
        if p['hotel_id'] not in hidden and apts:
            a = _bkcal_apt_of(_xdb, p['hotel_id'])
            p['apt'] = apts[a]['name'] if a in apts else ''
        p['read_iso'] = (p['read_at'] - timedelta(hours=7)).isoformat() + 'Z' if p.get('read_at') else ''   # VN time → UTC
        p['read_at'] = p['read_at'].strftime('%H:%M %d/%m') if p.get('read_at') else ''
        p['hidden'] = p['hotel_id'] in hidden
    props.sort(key=lambda p: (not p['rooms'], p['name']))       # properties already read first
    return props


def _bkcal_days(_xdb, hotel_id, d_from, d_to, room_id=None):
    """{room_id: {iso day: {status, to_sell, booked, price, prices, read_at}}} as last read from the Booking grid."""
    rows = _xdb.session.execute(text("""SELECT room_id, day, status, to_sell, booked, price, prices, read_at FROM bk_cal_days
        WHERE hotel_id = :h AND day BETWEEN :a AND :b AND (:r IS NULL OR room_id = :r) ORDER BY day"""),
        {'h': hotel_id, 'a': d_from, 'b': d_to, 'r': room_id}).fetchall()
    out = {}
    for r in rows:
        out.setdefault(r[0], {})[r[1].isoformat()] = {'status': r[2], 'to_sell': r[3], 'booked': r[4], 'price': r[5],
                                                      'prices': r[6] or {}, 'read_at': r[7].strftime('%H:%M %d/%m')}
    return out


def _bkcal_apt_of(_xdb, hid):
    """The app apartment a Booking property's guests stay in: moi_settings 'bkcal_apt' {hotel_id: apartment id} if the
    owner set one, else where most of that property's guests were placed (bookings.actual_apartment — never a guess from
    names). 16980252 Cozy Studio → 506 (25 Hội Vũ), 17144562 → 877 (19 Thọ Nhuộm), 16496275 → 1, 16332093 → 2."""
    fixed = _zbot_get(_xdb, 'bkcal_apt', {}) or {}
    if isinstance(fixed, dict) and str(fixed.get(hid) or '').isdigit():
        return int(fixed[hid])
    name = _xdb.session.execute(text("SELECT name FROM booking_properties WHERE hotel_id = :h"), {'h': hid}).scalar()
    apt = _xdb.session.execute(text("""SELECT actual_apartment FROM bookings
        WHERE (hotel_id = :h OR (CAST(:n AS TEXT) IS NOT NULL AND property_name = :n)) AND actual_apartment ~ '^[0-9]+$'
          AND COALESCE(booking_status, '') NOT IN ('cancelled', 'deleted')
        GROUP BY actual_apartment ORDER BY COUNT(*) DESC, actual_apartment LIMIT 1"""), {'h': hid, 'n': name}).scalar()
    return int(apt) if apt else None


def _bkcal_app(_xdb, hid, a, b):
    """Owner Dec 13: 'ngày mai căn Hội Vũ có bao nhiêu khách trả, trên app đã có mấy khách book' — what the APP knows of
    the apartment behind a Booking property, every channel: per day {occ, total, free, arr, dep, stay, pend} (booking ids)
    + the guests. Same rules as the vacancy page (core/occupancy.night_status): placed guests only, confirmed from their
    arrival day, Báo hủy / no-show out; 'pend' = this apartment's unconfirmed guests + this property's unplaced ones."""
    from core.occupancy import load_apartments, night_status, guest_shown_on, apartment_abbr, IGNORED_CHECKIN_STATUSES
    apt_id = _bkcal_apt_of(_xdb, hid)
    apts = load_apartments(_xdb.session, text)
    if apt_id not in apts:
        return None
    apt = apts[apt_id]
    name = _xdb.session.execute(text("SELECT name FROM booking_properties WHERE hotel_id = :h"), {'h': hid}).scalar()
    rows = _xdb.session.execute(text("""SELECT booking_id, guest_name, checkin_date, checkout_date, checkin_status,
            actual_apartment, accommodation_name, room_no, hotel_id, property_name, room_amount, collected_amount, collector
        FROM bookings WHERE checkin_date <= :b AND checkout_date >= :a
          AND COALESCE(booking_status, '') NOT IN ('cancelled', 'deleted')
          AND (actual_apartment = :apt OR ((actual_apartment IS NULL OR actual_apartment = '')
               AND (hotel_id = :h OR (CAST(:n AS TEXT) IS NOT NULL AND property_name = :n))))
        ORDER BY checkin_date, booking_id"""), {'a': a, 'b': b, 'apt': str(apt_id), 'h': hid, 'n': name}).fetchall()
    bks = [{'booking_id': r[0], 'guest_name': r[1] or r[0], 'checkin_date': r[2], 'checkout_date': r[3],
            'checkin_status': r[4], 'actual_apartment': r[5], 'accommodation_name': r[6] or ''} for r in rows]
    room_no = {r[0]: r[7] for r in rows}
    money = {r[0]: (float(r[10] or 0), float(r[11] or 0), r[12] or '') for r in rows}
    dayuse = set(_zbot_get(_xdb, 'dayuse', []) or [])
    today = _vn_now().date()
    active = set(apts.keys())
    guests, days = {}, {}
    d = a
    while d <= b:
        x = {'occ': 0, 'total': apt['capacity'], 'arr': [], 'dep': [], 'stay': [], 'pend': []}
        for bk in bks:
            bid, ci, co, st = bk['booking_id'], bk['checkin_date'], bk['checkout_date'], bk['checkin_status']
            here = str(bk['actual_apartment'] or '') == str(apt_id)
            kind, val = night_status(bk, d, today, active)
            if kind == 'apt' and val == apt_id:
                x['stay'].append(bid)
            elif kind == 'pending':
                x['pend'].append(bid)
            if st not in IGNORED_CHECKIN_STATUSES:
                if ci == d and (kind != 'ignore'):
                    x['arr'].append(bid)
                if co == d and here and guest_shown_on(d, ci, st, today):
                    x['dep'].append(bid)
            # 1.82: every guest of the range (not Báo hủy / no-show) — the mini room calendar draws them all
            if bid not in guests and st not in IGNORED_CHECKIN_STATUSES:
                acc = bk['accommodation_name']
                m = re.search(r'\(([^()]+)\)\s*$', acc)
                tot, got, who = money[bid]
                n = max((co - ci).days, 1)
                guests[bid] = {'name': bk['guest_name'], 'ci': ci.isoformat(), 'co': co.isoformat(),
                               'nights': (co - ci).days, 'room': (m.group(1) if m else acc)[:40],
                               'no': room_no.get(bid), 'placed': here, 'ok': st == 'confirmed',
                               'total': tot, 'per': round(tot / n) if tot else 0, 'got': got,
                               'paid': (got >= tot - 1000) if tot > 0 else bool(who), 'du': bid in dayuse}
        x['occ'] = len(x['stay'])
        x['free'] = max(x['total'] - x['occ'], 0)
        days[d.isoformat()] = x
        d += timedelta(days=1)
    ma = next((x for x in _moi_apartments(_xdb) if x['id'] == apt_id), {}) or {}
    n_rooms = max(int(ma.get('rooms') or 0), int(apt['capacity'] or 0))
    names = ma.get('room_names') or {}
    rooms = [{'no': i, 'name': names.get(i) or f'Phòng {i}'} for i in range(1, n_rooms + 1)]
    return {'apt': {'id': apt_id, 'name': apt['name'], 'abbr': apartment_abbr(apt['name']), 'total': apt['capacity'],
                    'color': ma.get('color') or '#475569'},
            'rooms': rooms, 'days': days, 'guests': guests}


def _bkcal_pub(_xdb, hotel_id, d_from, d_to):
    """{room_id: {iso day: {avail, price, was, left, name, rates, read_at, read_iso}}} — the property's public page as a
    guest saw it (1 night, 2 adults), read by the extension (1.82)."""
    out = {}
    for r in _xdb.session.execute(text("""SELECT room_id, day, avail, price, was, left_n, name, rates, read_at FROM bk_cal_pub
            WHERE hotel_id = :h AND day BETWEEN :a AND :b"""), {'h': hotel_id, 'a': d_from, 'b': d_to}).fetchall():
        out.setdefault(r[0], {})[r[1].isoformat()] = {
            'avail': r[2], 'price': r[3], 'was': r[4], 'left': r[5], 'name': r[6] or '', 'rates': r[7] or [],
            'read_at': r[8].strftime('%H:%M %d/%m'), 'read_iso': (r[8] - timedelta(hours=7)).isoformat() + 'Z'}
    return out


def _bkcal_pub_path(_xdb, hid):
    v = _zbot_get(_xdb, 'bkcal_pub_path', {}) or {}
    p = str(v.get(hid) or '') if isinstance(v, dict) else ''
    return p if re.fullmatch(r'/hotel/[a-z]{2}/[\w.-]+\.html', p) else ''


def _bkcal_fmt_vnd(v):
    return f"{int(v):,}".replace(',', '.') + 'đ'


def _bkcal_range(a, b):
    return a.strftime('%d/%m') if a == b else f"{a.strftime('%d/%m')}–{b.strftime('%d/%m')}"


def _bkcal_changes(open_, to_sell, price):
    ch = []
    if open_ is not None:
        ch.append('Mở bán' if open_ else 'Đóng phòng')
    if to_sell is not None:
        ch.append(f'phòng trống {to_sell}')
    if price is not None:
        ch.append(f'giá {_bkcal_fmt_vnd(price)}/đêm')
    return ', '.join(ch)


def _bkcal_job_info(r):
    """r = id, kind, hotel_id, room_id, room_name, d_from, d_to, set_open, to_sell, price, status, note, created_at, done_at, before, result"""
    return {'id': r[0], 'kind': r[1], 'hotel_id': r[2], 'room_id': r[3] or '', 'room': r[4] or '',
            'from': r[5].isoformat() if r[5] else '', 'to': r[6].isoformat() if r[6] else '',
            'range': _bkcal_range(r[5], r[6]) if r[5] and r[6] else '',
            'open': r[7], 'to_sell': r[8], 'price': r[9], 'changes': _bkcal_changes(r[7], r[8], r[9]),
            'status': r[10], 'note': r[11] or '', 'at': r[12].strftime('%H:%M %d/%m'),
            'done': r[13].strftime('%H:%M %d/%m') if r[13] else '', 'before': r[14] or {}, 'result': r[15] or {}}


_BKCAL_JOB_COLS = ("id, kind, hotel_id, room_id, room_name, d_from, d_to, set_open, to_sell, price, status, note, "
                   "created_at, done_at, before, result")


def _bkcal_prop_name(_xdb, hotel_id):
    return _xdb.session.execute(text("SELECT name FROM booking_properties WHERE hotel_id = :h"), {'h': hotel_id}).scalar() or hotel_id


def _bkcal_check(_xdb, d, today):
    """(clean job fields, error, warn) — warn = a 2nd confirmation is needed (big price jump / unknown current price)."""
    hid = str(d.get('hotel_id') or '').strip()
    rid = str(d.get('room_id') or '').strip()
    if not hid.isdigit():
        return None, 'Chọn chỗ nghỉ Booking', ''
    if hid in _bkcal_hidden(_xdb):
        return None, 'Chỗ nghỉ này đã ẩn (đã đóng) — hiện lại trước nếu vẫn kinh doanh', ''
    room = _xdb.session.execute(text("SELECT COALESCE(NULLIF(name_en, ''), name) FROM bk_cal_rooms WHERE hotel_id = :h AND room_id = :r"),
                                {'h': hid, 'r': rid}).scalar()
    if not room:
        return None, 'Chưa biết loại phòng này — bấm "Đọc lịch Booking" trước', ''
    try:
        a = datetime.strptime(str(d.get('from') or ''), '%Y-%m-%d').date()
        b = datetime.strptime(str(d.get('to') or d.get('from') or ''), '%Y-%m-%d').date()
    except ValueError:
        return None, 'Chọn ngày', ''
    if a < today:
        return None, 'Không sửa được ngày đã qua', ''
    if b < a:
        return None, 'Ngày cuối phải sau ngày đầu', ''
    if (b - a).days + 1 > BKCAL_MAX_DAYS:
        return None, f'Tối đa {BKCAL_MAX_DAYS} ngày một lần', ''
    if b > today + timedelta(days=BKCAL_AHEAD_DAYS):
        return None, 'Chỉ sửa được trong vòng 1 năm tới', ''
    open_ = d.get('open')
    open_ = None if open_ in (None, '') else bool(open_)
    to_sell = d.get('to_sell')
    price = d.get('price')
    try:
        to_sell = None if to_sell in (None, '') else int(to_sell)
        price = None if price in (None, '') else int(re.sub(r'[^\d]', '', str(price)) or 0)
    except (TypeError, ValueError):
        return None, 'Số không hợp lệ', ''
    if to_sell is not None and not 0 <= to_sell <= 10:
        return None, 'Phòng trống phải từ 0 đến 10', ''
    if price is not None and not BKCAL_PRICE_MIN <= price <= BKCAL_PRICE_MAX:
        return None, (f'Giá {_bkcal_fmt_vnd(price)} không hợp lý — phải từ {_bkcal_fmt_vnd(BKCAL_PRICE_MIN)} '
                      f'đến {_bkcal_fmt_vnd(BKCAL_PRICE_MAX)} một đêm'), ''
    if open_ is None and to_sell is None and price is None:
        return None, 'Chưa chọn thay đổi nào (Mở/Đóng, Phòng trống hoặc Giá)', ''
    cur = (_bkcal_days(_xdb, hid, a, b, rid).get(rid) or {})
    prices = [v['price'] for v in cur.values() if v.get('price')]
    before = {'days': len(cur), 'of': (b - a).days + 1,
              'price_min': min(prices) if prices else None, 'price_max': max(prices) if prices else None,
              'to_sell': sorted({v['to_sell'] for v in cur.values() if v.get('to_sell') is not None}),
              'status': sorted({v['status'] for v in cur.values() if v.get('status')})}
    warn = ''
    if price is not None:
        if not prices:
            warn = 'Chưa biết giá hiện tại của những ngày này trên Booking.'
        else:
            far = max(abs(price - p) / p for p in prices)
            if far > BKCAL_JUMP:
                warn = (f'Giá mới {_bkcal_fmt_vnd(price)} khác giá hiện tại ({_bkcal_fmt_vnd(min(prices))}'
                        f"{' – ' + _bkcal_fmt_vnd(max(prices)) if max(prices) != min(prices) else ''}) "
                        f'{round(far * 100)}%.')
    if open_ is False and to_sell:
        return None, 'Đóng phòng thì không đặt Phòng trống — chọn một trong hai', ''
    # 1.77: Booking's "Ngày & giá" panel always has Mở or Đóng ticked and Lưu applies it to the WHOLE range → a price /
    # Phòng trống keeps each day's Mở/Đóng only when the range is all open or all closed (the PC re-checks it)
    if open_ is None and 'closed' in before['status'] and len(before['status']) > 1:
        return None, ('Trong những ngày này có ngày đang Đóng và ngày đang mở — Booking sẽ đặt Mở/Đóng chung cho cả '
                      'khoảng khi Lưu. Chọn riêng đoạn ngày đang Đóng và đoạn đang mở.'), ''
    return {'hotel_id': hid, 'room_id': rid, 'room_name': room, 'd_from': a, 'd_to': b, 'set_open': open_,
            'to_sell': to_sell, 'price': price, 'before': before}, None, warn


def _bkcal_sell(rooms, days, d):
    """Rooms Booking still sells that night, all room types summed (same rule as static/js/bkcal.js bkSell): 'Phòng để
    bán' IS what is left; a room type not read that night → None (unknown)."""
    n = 0
    for r in rooms:
        x = (days.get(r['room_id']) or {}).get(d)
        if not x:
            return None
        if not x.get('status'):
            if x.get('to_sell') == 0:
                continue
            return None
        if x['status'] == 'open':
            if x.get('to_sell') is None:
                return None
            n += max(0, int(x['to_sell']))
    return n


def _bkcal_full(_xdb, props, today):
    """🔒 Owner Dec 23 ("lịch đang full hết rồi, nhưng khách vô tình hủy thì lịch vẫn mở ra … khi app full hết rồi thì tạo
    cho tôi một cái nút … đóng tất cả các phòng luôn"): {hotel_id: [{d, bk, free, total, queued}]} = the nights (today …
    +BKCAL_FULL_DAYS) where the APP has no free room left (placed + waiting guests ≥ rooms, the sheet's rule) while Booking,
    as last read, still sells n rooms. queued = a close order for that night is already waiting / being done."""
    out = {}
    b = today + timedelta(days=BKCAL_FULL_DAYS - 1)
    for p in props:
        if p.get('hidden') or not p.get('rooms'):
            continue
        hid = p['hotel_id']
        try:
            ap = _bkcal_app(_xdb, hid, today, b)
        except Exception:
            _xdb.session.rollback()
            continue
        if not ap:
            continue
        bk = _bkcal_days(_xdb, hid, today, b)
        jobs = _xdb.session.execute(text("""SELECT d_from, d_to FROM bk_cal_jobs WHERE kind = 'set' AND hotel_id = :h
            AND set_open = FALSE AND status IN ('wait', 'taken')"""), {'h': hid}).fetchall()
        lst = []
        for d, a in sorted(ap['days'].items()):
            free = a['total'] - a['occ'] - len(a['pend'])
            if free > 0:
                continue
            n = _bkcal_sell(p['rooms'], bk, d)
            if n:
                dd = datetime.strptime(d, '%Y-%m-%d').date()
                lst.append({'d': d, 'bk': n, 'free': free, 'total': a['total'],
                            'queued': any(x[0] <= dd <= x[1] for x in jobs)})
        if lst:
            out[hid] = lst
    return out


def _bkcal_insert(_xdb, job, now):
    """One 'set' order (fields from _bkcal_check) → its id; the same order already waiting → that one (queued=True)."""
    same = _xdb.session.execute(text("""SELECT id FROM bk_cal_jobs WHERE kind = 'set' AND status IN ('wait', 'taken')
        AND hotel_id = :hotel_id AND room_id = :room_id AND d_from = :d_from AND d_to = :d_to
        AND set_open IS NOT DISTINCT FROM :set_open AND to_sell IS NOT DISTINCT FROM :to_sell
        AND price IS NOT DISTINCT FROM :price"""), {k: v for k, v in job.items() if k != 'before' and k != 'room_name'}).scalar()
    if same:
        return same, True
    i = _xdb.session.execute(text("""INSERT INTO bk_cal_jobs (kind, hotel_id, room_id, room_name, d_from, d_to, set_open,
            to_sell, price, before, created_at) VALUES ('set', :hotel_id, :room_id, :room_name, :d_from, :d_to, :set_open,
            :to_sell, :price, CAST(:before AS JSONB), :now) RETURNING id"""),
                             {**job, 'before': json.dumps(job['before']), 'now': now}).scalar()
    return i, False


def _bkcal_close_all(_xdb, hid, day_list, today, now):
    """🔒 Đóng hết phòng (owner Dec 23): every room type of the property → Đóng, for the nights given (≤ BKCAL_MAX_DAYS,
    consecutive nights = one order per room type). A room type already Đóng on all those nights (as last read) is left.
    One confirmed tap on the phone; the PC does the orders one by one, the Zalo bot reports each."""
    ds = sorted({datetime.strptime(str(x)[:10], '%Y-%m-%d').date() for x in (day_list or [])
                 if re.match(r'^\d{4}-\d{2}-\d{2}', str(x))})
    if not ds:
        return None, 'Chưa chọn ngày'
    if len(ds) > BKCAL_MAX_DAYS:
        return None, f'Tối đa {BKCAL_MAX_DAYS} ngày một lần'
    runs = []
    for d in ds:
        if runs and (d - runs[-1][1]).days == 1:
            runs[-1][1] = d
        else:
            runs.append([d, d])
    rooms = [r[0] for r in _xdb.session.execute(text("SELECT room_id FROM bk_cal_rooms WHERE hotel_id = :h ORDER BY pos, name"),
                                                {'h': hid}).fetchall()]
    if not rooms:
        return None, 'Chưa biết loại phòng của chỗ nghỉ này — bấm "↻ Đọc lại" trước'
    cur = _bkcal_days(_xdb, hid, ds[0], ds[-1])
    made, left, errs = [], 0, []
    for rid in rooms:
        for a, b in runs:
            sts = [(cur.get(rid) or {}).get((a + timedelta(days=k)).isoformat(), {}).get('status') for k in range((b - a).days + 1)]
            if all(x == 'closed' for x in sts):
                left += 1
                continue
            job, err, _ = _bkcal_check(_xdb, {'hotel_id': hid, 'room_id': rid, 'from': a.isoformat(), 'to': b.isoformat(),
                                              'open': False}, today)
            if err:
                errs.append(err)
                continue
            made.append(_bkcal_insert(_xdb, job, now)[0])
    _xdb.session.commit()
    if not made and errs:
        return None, errs[0]
    return {'jobs': made, 'already': left, 'rooms': len(rooms), 'ranges': len(runs)}, None


@app.route('/api/moi/bkcal', methods=['GET', 'POST'])
def moi_bkcal():
    """GET ?hotel_id=&from=&to= → {props, days (that property, as last read), jobs (latest 10)}; GET ?full=1 → {full}
    (🔒 nights where the app is full but Booking still sells, every property — _bkcal_full).
    POST {close_all: true, hotel_id, days: [iso]} → 🔒 every room type Đóng on those nights (_bkcal_close_all).
    POST {hotel_id, room_id, from, to, open?, to_sell?, price?, sure?} → one job for the PC (confirm on the phone first);
    POST {hotel_id, read: true} → the PC only opens the calendar and reads it (fresh "đang là" values)."""
    from core.models import db as _xdb
    _bkcal_ensure(_xdb)
    today = _vn_now().date()
    if request.method == 'GET':
        hid = str(request.args.get('hotel_id') or '').strip()
        try:
            a = datetime.strptime(request.args.get('from') or '', '%Y-%m-%d').date()
        except ValueError:
            a = today
        try:
            b = datetime.strptime(request.args.get('to') or '', '%Y-%m-%d').date()
        except ValueError:
            b = a + timedelta(days=30)
        b = min(max(a, b), a + timedelta(days=62))
        jobs = [_bkcal_job_info(r) for r in _xdb.session.execute(text(
            f"SELECT {_BKCAL_JOB_COLS} FROM bk_cal_jobs WHERE created_at > :old AND kind <> 'dry' ORDER BY id DESC LIMIT 10"),
            {'old': _vn_now() - timedelta(days=7)}).fetchall()]
        if request.args.get('full'):
            # 🔒 nights where the app is full but Booking still sells, every property — its own request (the sheet asks
            # it in the background after it painted; ~6 queries per property)
            return jsonify({'success': True, 'full': _bkcal_full(_xdb, _bkcal_props(_xdb), today)})
        return jsonify({'success': True, 'today': today.isoformat(), 'props': _bkcal_props(_xdb),
                        'days': _bkcal_days(_xdb, hid, a, b) if hid.isdigit() else {}, 'jobs': jobs,
                        'app': _bkcal_app(_xdb, hid, a, b) if hid.isdigit() else None,
                        'pub': _bkcal_pub(_xdb, hid, a, b) if hid.isdigit() else {},
                        'limits': {'min': BKCAL_PRICE_MIN, 'max': BKCAL_PRICE_MAX, 'days': BKCAL_MAX_DAYS}})
    d = request.get_json(silent=True) or {}
    now = _vn_now()
    if d.get('pub'):
        # 1.82 💲 the prices guests see: the PC opens the property's public Booking page once per night (2 adults) and
        # reads every room type's price — at most BKCAL_PUB_DAYS nights per tap
        hid = str(d.get('hotel_id') or '').strip()
        if not hid.isdigit():
            return jsonify({'success': False, 'error': 'Chọn chỗ nghỉ Booking'})
        if hid in _bkcal_hidden(_xdb):
            return jsonify({'success': False, 'error': 'Chỗ nghỉ này đã ẩn (đã đóng)'})
        try:
            a = datetime.strptime(str(d.get('from') or ''), '%Y-%m-%d').date()
        except ValueError:
            a = today
        try:
            b = datetime.strptime(str(d.get('to') or ''), '%Y-%m-%d').date()
        except ValueError:
            b = a + timedelta(days=BKCAL_PUB_DAYS - 1)
        return jsonify({'success': True, 'job': _bkcal_queue_pub(_xdb, hid, a, b)})
    if d.get('all'):
        # owner Dec 19: "mỗi lần bấm vào giá Booking … đọc lại tất cả các trang một lần luôn … cho từng nhiều căn, chứ không
        # phải mỗi lần chỉ đọc một căn, và ít nhất là 7 ngày gần nhất" — every open property: its calendar (read) + the
        # guests' prices of the next BKCAL_ALL_NIGHTS nights (pub); skipped when one is waiting or was read < 10 min ago
        fresh = now - timedelta(minutes=10)
        b = today + timedelta(days=BKCAL_ALL_NIGHTS - 1)
        out = {'read': 0, 'pub': 0, 'fresh': 0}
        for p in _bkcal_props(_xdb):
            hid = p['hotel_id']
            if p.get('hidden'):
                continue
            busy = {r[0] for r in _xdb.session.execute(text("""SELECT DISTINCT kind FROM bk_cal_jobs WHERE hotel_id = :h
                AND status IN ('wait', 'taken')"""), {'h': hid}).fetchall()}
            seen = _xdb.session.execute(text("SELECT MAX(seen_at) FROM bk_cal_rooms WHERE hotel_id = :h"), {'h': hid}).scalar()
            if 'read' not in busy and not (seen and seen > fresh):
                _xdb.session.execute(text("INSERT INTO bk_cal_jobs (kind, hotel_id, created_at) VALUES ('read', :h, :now)"),
                                     {'h': hid, 'now': now})
                out['read'] += 1
            elif seen and seen > fresh:
                out['fresh'] += 1
            pub_old = _xdb.session.execute(text("""SELECT COUNT(DISTINCT day) FILTER (WHERE read_at > :f) FROM bk_cal_pub
                WHERE hotel_id = :h AND day BETWEEN :a AND :b"""), {'h': hid, 'a': today, 'b': b, 'f': fresh}).scalar() or 0
            if 'pub' not in busy and pub_old < BKCAL_ALL_NIGHTS:
                _xdb.session.execute(text("""INSERT INTO bk_cal_jobs (kind, hotel_id, d_from, d_to, created_at)
                    VALUES ('pub', :h, :a, :b, :now)"""), {'h': hid, 'a': today, 'b': b, 'now': now})
                out['pub'] += 1
        _xdb.session.commit()
        return jsonify({'success': True, **out})
    if d.get('close_all'):
        # 🔒 owner Dec 23: "khi app full hết rồi … một cái nút … đóng tất cả các phòng luôn, không mở phòng nào hết"
        hid = str(d.get('hotel_id') or '').strip()
        if not hid.isdigit():
            return jsonify({'success': False, 'error': 'Chọn chỗ nghỉ Booking'})
        if hid in _bkcal_hidden(_xdb):
            return jsonify({'success': False, 'error': 'Chỗ nghỉ này đã ẩn (đã đóng)'})
        res, err = _bkcal_close_all(_xdb, hid, d.get('days'), today, now)
        if err:
            return jsonify({'success': False, 'error': err})
        return jsonify({'success': True, **res})
    if d.get('read'):
        hid = str(d.get('hotel_id') or '').strip()
        if not hid.isdigit():
            return jsonify({'success': False, 'error': 'Chọn chỗ nghỉ Booking'})
        if hid in _bkcal_hidden(_xdb):
            return jsonify({'success': False, 'error': 'Chỗ nghỉ này đã ẩn (đã đóng)'})
        old = _xdb.session.execute(text("SELECT id FROM bk_cal_jobs WHERE kind = 'read' AND hotel_id = :h AND status IN ('wait', 'taken')"),
                                   {'h': hid}).scalar()
        if not old:
            old = _xdb.session.execute(text("INSERT INTO bk_cal_jobs (kind, hotel_id, created_at) VALUES ('read', :h, :now) RETURNING id"),
                                       {'h': hid, 'now': now}).scalar()
            _xdb.session.commit()
        return jsonify({'success': True, 'job': old})
    job, err, warn = _bkcal_check(_xdb, d, today)
    if err:
        return jsonify({'success': False, 'error': err})
    if warn and not d.get('sure'):
        return jsonify({'success': False, 'need_sure': True, 'error': warn + ' Chắc chắn gửi giá này?'})
    # the same order tapped twice (double tap / slow network) → the job already waiting
    i, same = _bkcal_insert(_xdb, job, now)
    _xdb.session.commit()
    return jsonify({'success': True, 'job': i, **({'queued': True} if same else {})})


def _bkcal_queue_pub(_xdb, hid, a, b):
    """One 'pub' job (guest prices of the public page) for nights a..b (from today, ≤ BKCAL_PUB_DAYS) — or the one
    already waiting for that property. Returns the job id."""
    today, now = _vn_now().date(), _vn_now()
    a = max(a, today)
    b = min(max(a, b), a + timedelta(days=BKCAL_PUB_DAYS - 1), today + timedelta(days=BKCAL_AHEAD_DAYS))
    old = _xdb.session.execute(text("""SELECT id FROM bk_cal_jobs WHERE kind = 'pub' AND hotel_id = :h
        AND status IN ('wait', 'taken')"""), {'h': hid}).scalar()
    if not old:
        old = _xdb.session.execute(text("""INSERT INTO bk_cal_jobs (kind, hotel_id, d_from, d_to, created_at)
            VALUES ('pub', :h, :a, :b, :now) RETURNING id"""), {'h': hid, 'a': a, 'b': b, 'now': now}).scalar()
        _xdb.session.commit()
    return old


@app.route('/api/ext/bkcal_view', methods=['POST'])
def ext_bkcal_view():
    """1.84 (owner Dec 19: 'làm những cái dòng … tình trạng phòng so với app thực tế … và cái giá hiển thị của khách
    lên cái trang Booking này luôn') — what the extension draws UNDER each room type on Booking's own calendar page:
    {hotel_id, from, to, pub?} → app = per day {free, total, occ, arr, dep, pend, who} of the apartment behind the
    property (same rules as the phone sheet) + its rooms and guests (1.84.1: drawn as the web app's room calendar in a
    box of its own), pub = guest prices as last read, pub_job = a fresh read queued when the
    first 14 nights were never read / older than 6 h (or pub: true = the owner's ↻). Read-only on Booking."""
    err = _ext_auth_error()
    if err:
        return err
    from core.models import db as _xdb
    _bkcal_ensure(_xdb)
    d = request.get_json(silent=True) or {}
    hid = str(d.get('hotel_id') or '').strip()
    if not hid.isdigit():
        return jsonify({'success': False, 'error': 'hotel_id'})
    if hid in _bkcal_hidden(_xdb):
        return jsonify({'success': False, 'hidden': True})
    today = _vn_now().date()
    try:
        a = datetime.strptime(str(d.get('from') or ''), '%Y-%m-%d').date()
    except ValueError:
        a = today
    try:
        b = datetime.strptime(str(d.get('to') or ''), '%Y-%m-%d').date()
    except ValueError:
        b = a + timedelta(days=30)
    b = min(max(a, b), a + timedelta(days=62))
    app_ = _bkcal_app(_xdb, hid, a, b)
    days = {}
    if app_:
        for k, x in app_['days'].items():
            days[k] = {'total': x['total'], 'occ': x['occ'], 'arr': len(x['arr']), 'dep': len(x['dep']), 'pend': len(x['pend'])}
    pub = _bkcal_pub(_xdb, hid, a, b)
    job = None
    pa, pb = max(a, today), min(b, today + timedelta(days=BKCAL_PUB_DAYS - 1))
    if pa <= pb:
        newest = _xdb.session.execute(text("""SELECT MIN(r) FROM (SELECT day, MAX(read_at) AS r FROM bk_cal_pub
            WHERE hotel_id = :h AND day BETWEEN :a AND :b GROUP BY day) t"""), {'h': hid, 'a': pa, 'b': pb}).scalar()
        n_read = _xdb.session.execute(text("""SELECT COUNT(DISTINCT day) FROM bk_cal_pub
            WHERE hotel_id = :h AND day BETWEEN :a AND :b"""), {'h': hid, 'a': pa, 'b': pb}).scalar() or 0
        stale = n_read < (pb - pa).days + 1 or not newest or newest < _vn_now() - timedelta(hours=6)
        # never more than one automatic read per property per 2 h (a page that cannot be read must not reopen every poll)
        recent = _xdb.session.execute(text("""SELECT 1 FROM bk_cal_jobs WHERE kind = 'pub' AND hotel_id = :h
            AND created_at > :t LIMIT 1"""), {'h': hid, 't': _vn_now() - timedelta(hours=2)}).scalar()
        waiting = _xdb.session.execute(text("""SELECT id FROM bk_cal_jobs WHERE kind = 'pub' AND hotel_id = :h
            AND status IN ('wait', 'taken')"""), {'h': hid}).scalar()
        if waiting or d.get('pub') or (stale and not recent):
            job = waiting or _bkcal_queue_pub(_xdb, hid, pa, pb)
    return jsonify({'success': True, 'today': today.isoformat(),
                    'apt': (app_ or {}).get('apt'), 'days': days, 'rooms': (app_ or {}).get('rooms') or [],
                    'guests': (app_ or {}).get('guests') or {}, 'pub': pub, 'pub_job': job})


@app.route('/api/moi/bkcal/hide', methods=['POST'])
def moi_bkcal_hide():
    """{hotel_id, hide: true|false} — a closed property out of the sheet (and of the extension's calendar work), or back."""
    from core.models import db as _xdb
    _bkcal_ensure(_xdb)
    d = request.get_json(silent=True) or {}
    hid = str(d.get('hotel_id') or '').strip()
    if not hid.isdigit():
        return jsonify({'success': False, 'error': 'hotel_id'})
    hidden = _bkcal_hidden(_xdb)
    (hidden.add if d.get('hide', True) else hidden.discard)(hid)
    _zbot_put(_xdb, 'bkcal_hidden', sorted(hidden))
    if hid in hidden:      # its waiting orders are dropped
        _xdb.session.execute(text("UPDATE bk_cal_jobs SET status = 'cancel', done_at = :now WHERE hotel_id = :h AND status = 'wait'"),
                             {'h': hid, 'now': _vn_now()})
        _xdb.session.commit()
    return jsonify({'success': True, 'hidden': sorted(hidden)})


@app.route('/api/moi/bkcal/cancel', methods=['POST'])
def moi_bkcal_cancel():
    """{id} — a job the PC has not taken yet is withdrawn."""
    from core.models import db as _xdb
    _bkcal_ensure(_xdb)
    jid = int((request.get_json(silent=True) or {}).get('id') or 0)
    n = _xdb.session.execute(text("UPDATE bk_cal_jobs SET status = 'cancel', done_at = :now WHERE id = :i AND status = 'wait'"),
                             {'i': jid, 'now': _vn_now()}).rowcount
    _xdb.session.commit()
    return jsonify({'success': bool(n), 'error': '' if n else 'Máy tính đã nhận lệnh này rồi'})


@app.route('/api/ext/bkcal_jobs', methods=['POST'])
def ext_bkcal_jobs():
    """The extension asks for ONE waiting calendar job of its Booking account's properties (and takes it)."""
    err = _ext_auth_error()
    if err:
        return err
    from core.models import db as _xdb
    _bkcal_ensure(_xdb)
    d = request.get_json(silent=True) or {}
    hidden = _bkcal_hidden(_xdb)
    hotels = [str(h) for h in (d.get('hotels') or []) if str(h).isdigit() and str(h) not in hidden]
    pid = re.sub(r'[^\w-]', '', str(d.get('pid') or ''))[:40]
    now = _vn_now()
    # taken but never reported (tab closed, PC asleep …) → offered again; the 2nd time → failed + Zalo. A job whose Lưu
    # was pressed reports itself (bkcal_done clicked) and is never repeated.
    stale = _xdb.session.execute(text("""UPDATE bk_cal_jobs SET status = CASE WHEN tries >= 2 THEN 'fail' ELSE 'wait' END,
            note = CASE WHEN tries >= 2 THEN 'máy tính không mở được lịch Booking (2 lần)' ELSE note END,
            done_at = CASE WHEN tries >= 2 THEN :now ELSE done_at END
        WHERE status = 'taken' AND (taken_at < :old OR (kind = 'read' AND taken_at < :old_read)) RETURNING id, status, kind"""),
        {'now': now, 'old': now - timedelta(minutes=12), 'old_read': now - timedelta(minutes=4)}).fetchall()   # 1.78: a read tab gives up after 3 min
    # never picked up within 6 h (PC off) → dropped: an old price order must not run tomorrow by surprise
    late = _xdb.session.execute(text("""UPDATE bk_cal_jobs SET status = 'fail', note = 'máy tính không nhận lệnh trong 6 giờ — gửi lại nếu vẫn cần',
            done_at = :now WHERE status = 'wait' AND created_at < :young RETURNING id, kind"""),
        {'now': now, 'young': now - timedelta(hours=6)}).fetchall()
    _xdb.session.commit()
    for f in [x for x in stale if x[1] == 'fail' and x[2] == 'set'] + [x for x in late if x[1] == 'set']:
        _bkcal_tell(_xdb, f[0], False, 'máy tính không làm được (máy tắt / Booking không mở) — Booking chưa đổi gì')
    row = None
    if hotels:
        row = _xdb.session.execute(text(f"""SELECT {_BKCAL_JOB_COLS} FROM bk_cal_jobs WHERE status = 'wait' AND hotel_id = ANY(:h)
                AND (hotel_id NOT LIKE '9990%' OR NOT :live)
                ORDER BY CASE kind WHEN 'set' THEN 0 WHEN 'read' THEN 1 ELSE 2 END, id LIMIT 1"""),
                {'h': hotels, 'live': is_railway}).fetchone()
    if row and d.get('take', True):
        # 1.78: two checks of the same PC (30-s alarm + 1-min check) or two profiles may ask at once -> only one gets it
        got = _xdb.session.execute(text("""UPDATE bk_cal_jobs SET status = 'taken', taken_at = :now, tries = tries + 1, pid = :p
            WHERE id = :i AND status = 'wait' RETURNING id"""), {'now': now, 'p': pid, 'i': row[0]}).scalar()
        _xdb.session.commit()
        if not got:
            row = None
    jobs = []
    if row:
        j = _bkcal_job_info(row)
        jobs = [{'job': j['id'], 'kind': j['kind'], 'hotel_id': j['hotel_id'], 'room_id': j['room_id'], 'room': j['room'],
                 'from': j['from'], 'to': j['to'], 'open': j['open'], 'to_sell': j['to_sell'], 'price': j['price'],
                 'before': j['before'], 'pub_path': _bkcal_pub_path(_xdb, j['hotel_id']) if j['kind'] == 'pub' else ''}]
    return jsonify({'success': True, 'jobs': jobs})


def _bkcal_tell(_xdb, jid, ok, why='', checked=None):
    r = _xdb.session.execute(text(f"SELECT {_BKCAL_JOB_COLS} FROM bk_cal_jobs WHERE id = :i"), {'i': jid}).fetchone()
    if not r or r[1] != 'set':
        return
    j = _bkcal_job_info(r)
    where = f"{_bkcal_prop_name(_xdb, j['hotel_id'])} · {j['room']} · {j['range']}"
    if ok:
        mail_notify(_xdb, f"🏷️ ✅ Đã đổi trên Booking: {where}: {j['changes']}"
                          + (' — đã đọc lại lịch, khớp.' if checked else ' — đã Lưu (chưa đọc lại được lịch, mở Booking xem giúp).'))
    else:
        mail_notify(_xdb, f"🏷️ ⚠️ Chưa đổi được trên Booking: {where} ({j['changes']}) — {why or 'lỗi không rõ'}")


@app.route('/api/ext/bkcal_done', methods=['POST'])
def ext_bkcal_done():
    """{job, ok, why, clicked (Lưu was pressed), final, checked (days compared on the grid), seen} → status + one Zalo line."""
    err = _ext_auth_error()
    if err:
        return err
    from core.models import db as _xdb
    _bkcal_ensure(_xdb)
    d = request.get_json(silent=True) or {}
    jid = int(d.get('job') or 0)
    r = _xdb.session.execute(text("SELECT status, tries, kind FROM bk_cal_jobs WHERE id = :i"), {'i': jid}).fetchone()
    if not r:
        return jsonify({'success': False, 'error': 'no job'}), 404
    if r[0] in ('done', 'fail', 'cancel'):
        return jsonify({'success': True, 'status': r[0]})
    ok, why = bool(d.get('ok')), str(d.get('why') or '').strip()[:300]
    checked = int(d.get('checked') or 0)
    # not done and Lưu never pressed → offered again by the 12-minute rule; pressed / final / 2nd try → never again
    st = 'done' if ok else ('fail' if d.get('clicked') or d.get('final') or (r[1] or 0) >= 2 else 'wait')
    res = {'checked': checked, 'clicked': bool(d.get('clicked')), 'seen': d.get('seen') if isinstance(d.get('seen'), dict) else {}}
    _xdb.session.execute(text("""UPDATE bk_cal_jobs SET status = :s, note = :n, done_at = :now, result = CAST(:r AS JSONB),
                                 taken_at = CASE WHEN :s = 'wait' THEN NULL ELSE taken_at END WHERE id = :i"""),
                         {'s': st, 'n': why, 'now': _vn_now(), 'r': json.dumps(res)[:20000], 'i': jid})
    _xdb.session.commit()
    if st in ('done', 'fail'):
        _bkcal_tell(_xdb, jid, st == 'done', why, checked)
    return jsonify({'success': True, 'status': st})


def _bkcal_status(s):
    f = _fold_vi(s) if s else ''
    if not f:
        return None
    if 'ban het' in f or 'sold out' in f:
        return 'soldout'
    if 'dong' in f or 'close' in f or 'khong dat duoc' in f or 'khong the dat' in f or 'not bookable' in f or 'unbookable' in f:
        return 'closed'
    if 'gioi han' in f or 'restrict' in f:          # "Bị nhiều giới hạn" / "Restricted" = still bookable
        return 'open'
    if 'dat duoc' in f or 'bookable' in f or f in ('mo', 'open'):
        return 'open'
    return None


def _fold_vi(s):
    import unicodedata
    s = unicodedata.normalize('NFD', str(s or '')).replace('đ', 'd').replace('Đ', 'D')
    return re.sub(r'\s+', ' ', ''.join(c for c in s if unicodedata.category(c) != 'Mn')).lower().strip()


def _bkcal_main_price(prices):
    """The price of the base rate plan: 'Standard Rate' / 'Giá tiêu chuẩn', else the first one read."""
    if not isinstance(prices, dict) or not prices:
        return None
    for k, v in prices.items():
        if re.search(r'standard|tieu chuan', _fold_vi(k)) and v:
            return int(v)
    v = next(iter(prices.values()))
    return int(v) if v else None


@app.route('/api/ext/bkcal_grid', methods=['POST'])
def ext_bkcal_grid():
    """{hotel_id, rooms: [{room_id, name, days: [{d, status, to_sell, booked, prices: {rate name: VND}}]}]} — what the
    calendar page shows (read by the extension whenever that page is open) → bk_cal_rooms / bk_cal_days."""
    err = _ext_auth_error()
    if err:
        return err
    from core.models import db as _xdb
    _bkcal_ensure(_xdb)
    d = request.get_json(silent=True) or {}
    hid = str(d.get('hotel_id') or '').strip()
    if not hid.isdigit():
        return jsonify({'success': False, 'error': 'hotel_id'}), 400
    if hid in _bkcal_hidden(_xdb):
        return jsonify({'success': True, 'days': 0, 'hidden': True})      # a closed property: nothing kept
    now = _vn_now()
    n = 0
    en = str(d.get('lang') or '').lower().startswith('en')
    for pos, rm in enumerate((d.get('rooms') or [])[:20]):
        rid, name = str(rm.get('room_id') or '').strip(), str(rm.get('name') or '').strip()[:200]
        if not rid.isdigit() or not name:
            continue
        # an English page fills name_en; any other page the (Vietnamese) name — never one over the other
        _xdb.session.execute(text("""INSERT INTO bk_cal_rooms (hotel_id, room_id, name, name_en, pos, seen_at)
            VALUES (:h, :r, :n, :ne, :p, :now)
            ON CONFLICT (hotel_id, room_id) DO UPDATE SET pos = EXCLUDED.pos, seen_at = EXCLUDED.seen_at,
              name = CASE WHEN :en THEN bk_cal_rooms.name ELSE EXCLUDED.name END,
              name_en = CASE WHEN :en THEN EXCLUDED.name_en ELSE bk_cal_rooms.name_en END"""),
                             {'h': hid, 'r': rid, 'n': name, 'ne': name if en else None, 'en': en, 'p': pos, 'now': now})
        for x in (rm.get('days') or [])[:400]:
            try:
                day = datetime.strptime(str(x.get('d') or ''), '%Y-%m-%d').date()
            except ValueError:
                continue
            prices = {str(k)[:80]: int(v) for k, v in (x.get('prices') or {}).items()
                      if str(v).isdigit() and 0 < int(v) < 1_000_000_000} if isinstance(x.get('prices'), dict) else {}
            num = lambda v: int(v) if str(v).lstrip('-').isdigit() and 0 <= int(v) < 1000 else None
            _xdb.session.execute(text("""INSERT INTO bk_cal_days (hotel_id, room_id, day, status, to_sell, booked, price, prices, read_at)
                VALUES (:h, :r, :d, :s, :t, :b, :p, CAST(:ps AS JSONB), :now)
                ON CONFLICT (hotel_id, room_id, day) DO UPDATE SET status = EXCLUDED.status, to_sell = EXCLUDED.to_sell,
                    booked = EXCLUDED.booked, price = EXCLUDED.price, prices = EXCLUDED.prices, read_at = EXCLUDED.read_at"""),
                                 {'h': hid, 'r': rid, 'd': day, 's': _bkcal_status(x.get('status')) or None,
                                  't': num(x.get('to_sell')), 'b': num(x.get('booked')), 'p': _bkcal_main_price(prices),
                                  'ps': json.dumps(prices), 'now': now})
            n += 1
    _xdb.session.commit()
    return jsonify({'success': True, 'days': n})


def _bkcal_int(v, lo=0, hi=1_000_000_000):
    try:
        v = int(round(float(v)))
    except (TypeError, ValueError):
        return None
    return v if lo <= v < hi else None


@app.route('/api/ext/bkcal_pub', methods=['POST'])
def ext_bkcal_pub():
    """{job, hotel_id, day, path, none, rooms: [{room_id, name, left, rates: [{plan, now, was, off, deals: [{t, n, v}],
    nonref, free, pay_at, occ, member}]}]} — ONE night of the property's public page (2 adults) as the extension read it.
    Room types of the property not on the page that night → avail false. `path` (/hotel/vn/<name>.html) is kept so the
    next read opens the page straight away."""
    err = _ext_auth_error()
    if err:
        return err
    from core.models import db as _xdb
    _bkcal_ensure(_xdb)
    d = request.get_json(silent=True) or {}
    hid = str(d.get('hotel_id') or '').strip()
    try:
        day = datetime.strptime(str(d.get('day') or ''), '%Y-%m-%d').date()
    except ValueError:
        return jsonify({'success': False, 'error': 'day'}), 400
    if not hid.isdigit() or hid in _bkcal_hidden(_xdb):
        return jsonify({'success': False, 'error': 'hotel_id'}), 400
    now = _vn_now()
    path = str(d.get('path') or '')
    if re.fullmatch(r'/hotel/[a-z]{2}/[\w.-]+\.html', path) and path != _bkcal_pub_path(_xdb, hid):
        v = _zbot_get(_xdb, 'bkcal_pub_path', {}) or {}
        v = v if isinstance(v, dict) else {}
        v[hid] = path
        _zbot_put(_xdb, 'bkcal_pub_path', v)
    seen = set()
    for rm in (d.get('rooms') or [])[:20] if not d.get('none') else []:
        rid = str(rm.get('room_id') or '').strip()
        if not rid.isdigit() or not rid.startswith(hid) or rid in seen:
            continue
        rates = []
        for x in (rm.get('rates') or [])[:8]:
            now_p = _bkcal_int(x.get('now'), 1000)
            if not now_p:
                continue
            deals = [{'t': str(z.get('t') or '')[:30], 'n': str(z.get('n') or '')[:60], 'v': _bkcal_int(z.get('v'))}
                     for z in (x.get('deals') or [])[:6] if isinstance(z, dict) and z.get('n')]
            rates.append({'plan': str(x.get('plan') or '')[:60], 'now': now_p, 'was': _bkcal_int(x.get('was'), 1000),
                          'off': _bkcal_int(x.get('off'), 0, 100), 'deals': deals, 'occ': _bkcal_int(x.get('occ'), 0, 50),
                          'nonref': bool(x.get('nonref')), 'free': bool(x.get('free')), 'pay_at': bool(x.get('pay_at')),
                          'member': bool(x.get('member'))})
        if not rates:
            continue
        seen.add(rid)
        low = min(rates, key=lambda x: x['now'])
        _xdb.session.execute(text("""INSERT INTO bk_cal_pub (hotel_id, room_id, day, avail, price, was, left_n, name, rates, read_at)
            VALUES (:h, :r, :d, TRUE, :p, :w, :l, :n, CAST(:x AS JSONB), :now)
            ON CONFLICT (hotel_id, room_id, day) DO UPDATE SET avail = TRUE, price = EXCLUDED.price, was = EXCLUDED.was,
                left_n = EXCLUDED.left_n, name = EXCLUDED.name, rates = EXCLUDED.rates, read_at = EXCLUDED.read_at"""),
                             {'h': hid, 'r': rid, 'd': day, 'p': low['now'], 'w': low['was'], 'l': _bkcal_int(rm.get('left'), 0, 100),
                              'n': str(rm.get('name') or '')[:200], 'x': json.dumps(rates), 'now': now})
    known = {r[0] for r in _xdb.session.execute(text("SELECT room_id FROM bk_cal_rooms WHERE hotel_id = :h"), {'h': hid})}
    for rid in known - seen:                     # not offered to a guest that night (sold out / closed / rules)
        _xdb.session.execute(text("""INSERT INTO bk_cal_pub (hotel_id, room_id, day, avail, read_at) VALUES (:h, :r, :d, FALSE, :now)
            ON CONFLICT (hotel_id, room_id, day) DO UPDATE SET avail = FALSE, price = NULL, was = NULL, left_n = NULL,
                rates = NULL, read_at = EXCLUDED.read_at"""), {'h': hid, 'r': rid, 'd': day, 'now': now})
    jid = _bkcal_int(d.get('job'))
    if jid and d.get('note'):
        _xdb.session.execute(text("UPDATE bk_cal_jobs SET note = :n WHERE id = :i AND kind = 'pub' AND status = 'taken'"),
                             {'n': str(d.get('note'))[:120], 'i': jid})
    _xdb.session.commit()
    return jsonify({'success': True, 'rooms': len(seen), 'none': len(known - seen)})


@app.route('/api/ext/bkcal_snap', methods=['POST'])
def ext_bkcal_snap():
    """{hotel_id, kind ('grid' | 'panel' | 'fail'), url, html} — a trimmed copy of the calendar page (no scripts / styles /
    pictures, session ids removed) so the page-reading rules can be fixed from the real page. The newest 12 are kept."""
    err = _ext_auth_error()
    if err:
        return err
    from core.models import db as _xdb
    _bkcal_ensure(_xdb)
    d = request.get_json(silent=True) or {}
    html = str(d.get('html') or '')[:BKCAL_SNAP_MAX]
    if not html:
        return jsonify({'success': False}), 400
    url = re.sub(r'([?&]ses=)[^&]*', r'\1…', str(d.get('url') or ''))[:500]
    _xdb.session.execute(text("INSERT INTO bk_cal_snaps (hotel_id, kind, url, html, at) VALUES (:h, :k, :u, :x, :now)"),
                         {'h': str(d.get('hotel_id') or '')[:20], 'k': str(d.get('kind') or 'grid')[:20], 'u': url,
                          'x': html, 'now': _vn_now()})
    _xdb.session.execute(text("DELETE FROM bk_cal_snaps WHERE id NOT IN (SELECT id FROM bk_cal_snaps ORDER BY id DESC LIMIT :k)"),
                         {'k': BKCAL_SNAP_KEEP})
    _xdb.session.commit()
    return jsonify({'success': True})
