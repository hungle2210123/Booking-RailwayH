"""
Read a Booking.com extranet reservation page (as captured by the "Gửi về Hotel Pro"
Chrome extension) into booking fields.

The extension sends what is on screen — no requests are made to Booking.com:
  url      page URL (the reservation number is usually its `res_id` parameter)
  text     document.body.innerText
  pairs    [[label, value], ...] read from label/value elements on the page
  tel      phone numbers from tel: links
  mailto   e-mail addresses from mailto: links

Labels are matched in Vietnamese and English. Nothing here is trusted blindly: the
extension shows the result for the user to check/fix before anything is saved.
"""
import re
import unicodedata
from datetime import date, datetime, timedelta
from urllib.parse import urlparse, parse_qs


def _fold(s):
    s = unicodedata.normalize('NFD', str(s or ''))
    s = ''.join(c for c in s if unicodedata.category(c) != 'Mn')
    return s.replace('đ', 'd').replace('Đ', 'D').lower().strip()


# label variants (accent-folded, lower case); matched at the start of a label/line
LABELS = {
    'booking_id': ['booking number', 'reservation number', 'confirmation number', 'ma dat phong',
                   'so dat phong', 'ma so dat phong', 'so xac nhan', 'ma dat cho'],
    'guest_name': ['guest name', 'guest', 'booker name', 'booked by', 'ten khach', 'ten nguoi dat',
                   'nguoi dat', 'ten khach hang', 'khach'],
    'checkin': ['check-in', 'check in', 'checkin', 'arrival', 'nhan phong', 'ngay nhan phong', 'ngay den'],
    'checkout': ['check-out', 'check out', 'checkout', 'departure', 'tra phong', 'ngay tra phong', 'ngay di'],
    'total': ['total price', 'total amount', 'total', 'price', 'tong gia', 'tong tien', 'tong cong',
              'tong thanh toan', 'gia'],
    'commission': ['commission', 'hoa hong'],
    'phone': ['phone number', 'phone', 'telephone', 'mobile', 'so dien thoai', 'dien thoai', 'sdt'],
    'email': ['email', 'e-mail', 'thu dien tu'],
    'country': ['country', 'nationality', 'booker country', 'quoc gia', 'quoc tich'],
    'guests': ['total guests', 'number of guests', 'guests', 'tong so khach', 'so khach', 'so luong khach'],
    'room': ['unit type', 'room type', 'unit', 'room', 'accommodation', 'loai phong', 'loai cho nghi',
             'phong', 'can ho'],
}

CANCEL_WORDS = ['cancelled', 'canceled', 'da huy', 'bi huy', 'huy dat phong']
NOSHOW_WORDS = ['no-show', 'no show', 'khach khong den']
# Owner Dec 2: since Booking shows the page in ENGLISH, its own texts "Mark as a no-show" (a button), "If cancelled or
# modified up to … no fee" (the policy), "Guest didn't show up?" sat in the top 40 lines → 6 last-minute guests became
# Báo hủy and new guests were refused as "vắng mặt". Only a SHORT status line counts — never a button, policy or question.
_STATUS_SKIP = ('if ', 'neu ', 'mark ', 'danh dau', 'request', 'yeu cau', 'report', 'bao cao', 'what ', 'how ')
_STATUS_NOISE = ('policy', 'chinh sach', 'fee', 'phi ', 'charge', 'free', 'mien phi', '?', 'modified', 'thay doi',
                 'until', 'truoc ', 'before', 'can cancel', 'co the huy', 'cancellation')


def page_status(lines):
    """'cancelled' / 'no_show' / 'ok' from the top of a reservation page: a short line that IS the status
    ("Canceled", "Cancelled by guest", "Đã hủy", "No-show"), not a button / policy sentence / question."""
    for line in lines[:40]:
        f = _fold(line)
        if len(f) > 60 or f.startswith(_STATUS_SKIP) or any(w in f for w in _STATUS_NOISE):
            continue
        if any(w in f for w in NOSHOW_WORDS):
            return 'no_show'
        if any(w in f for w in CANCEL_WORDS):
            return 'cancelled'
    return 'ok'

MONTHS = {
    'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'may': 5, 'jun': 6, 'jul': 7, 'aug': 8,
    'sep': 9, 'sept': 9, 'oct': 10, 'nov': 11, 'dec': 12,
}

PHONE_RE = re.compile(r'(\+?\d[\d \t \-().]{6,}\d)')   # one line only: the address below starts with digits
EMAIL_RE = re.compile(r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}')


def parse_date(text):
    """'Fri, 3 Oct 2026' · 'Oct 3, 2026' · '2026-10-03' · '03/10/2026' · 'T6, 3 thg 10, 2026'
    · 'Thứ Sáu, 3 tháng 10 năm 2026' → date (day-first for numeric dates)."""
    t = _fold(text)
    m = re.search(r'(\d{4})-(\d{1,2})-(\d{1,2})', t)
    if m:
        return _mk(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = re.search(r'(\d{1,2})\s*(?:thg|thang)\s*(\d{1,2})(?:\s*,?\s*(?:nam)?\s*(\d{4}))?', t)
    if m:
        return _mk(int(m.group(3) or date.today().year), int(m.group(2)), int(m.group(1)))
    m = re.search(r'(\d{1,2})\s+([a-z]{3,9})\.?,?\s+(\d{4})', t)          # 3 Oct 2026
    if m and m.group(2)[:3] in MONTHS:
        return _mk(int(m.group(3)), MONTHS[m.group(2)[:3]], int(m.group(1)))
    m = re.search(r'([a-z]{3,9})\.?\s+(\d{1,2}),?\s+(\d{4})', t)           # Oct 3, 2026
    if m and m.group(1)[:3] in MONTHS:
        return _mk(int(m.group(3)), MONTHS[m.group(1)[:3]], int(m.group(2)))
    m = re.search(r'(\d{1,2})[/.](\d{1,2})[/.](\d{4})', t)                 # 03/10/2026 (day first)
    if m:
        return _mk(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    return None


def _mk(y, m, d):
    try:
        return date(y, m, d)
    except (TypeError, ValueError):
        return None


def parse_money(text):
    """'VND 1,234,567' · '₫ 1.234.567' · '1 234 567 ₫' · 'US$120.50' → float (largest number found)."""
    best = None
    for raw in re.findall(r'\d[\d.,\s]*\d|\d', str(text or '')):
        s = raw.replace(' ', '').replace(' ', '')
        if re.fullmatch(r'\d{1,3}([.,]\d{3})+', s):                 # thousands separators only
            v = float(re.sub(r'[.,]', '', s))
        elif re.fullmatch(r'\d+([.,]\d{1,2})', s):                   # decimals
            v = float(s.replace(',', '.'))
        else:
            digits = re.sub(r'[^\d]', '', s)
            if not digits:
                continue
            v = float(digits)
        if best is None or v > best:
            best = v
    return best


def clean_phone(text):
    m = PHONE_RE.search(str(text or ''))
    if not m:
        return None
    raw = m.group(1).strip()
    digits = re.sub(r'\D', '', raw)
    if len(digits) < 8 or len(digits) > 15:
        return None
    return ('+' if raw.startswith('+') else '') + digits


def _from_pairs(pairs, field):
    """Most specific label first ('total price' before 'total'), exact matches only, so a
    'Total guests' row is never read as the price."""
    folded = [(_fold(l).rstrip(':').strip(), v) for l, v in (pairs or []) if v]
    for variant in LABELS[field]:
        for label, value in folded:
            if label == variant or label.startswith(variant + ' (') or label.startswith(variant + ' -'):
                return str(value).strip()
    return None


def _from_lines(lines, field):
    """Value on the same line after the label ('Phone: +84…') or on the next line.
    Exact/colon matches win over 'label value' on one line, so 'Total guests'
    is never taken for 'Total …'."""
    for i, line in enumerate(lines):
        f = _fold(line)
        for v in LABELS[field]:
            if f == v or f == v + ':':
                return lines[i + 1] if i + 1 < len(lines) else None
            if f.startswith(v + ':') or f.startswith(v + ' :'):
                rest = line.split(':', 1)[1].strip()
                return rest or (lines[i + 1] if i + 1 < len(lines) else None)
    for line in lines:
        f = _fold(line)
        for v in LABELS[field]:
            if f.startswith(v + ' ') and len(f) > len(v) + 1:
                # 'Check-in Fri, 3 Oct 2026' — label and value on one line without a colon
                return line[len(v):].strip()
    return None


_CLOCK = r'(\d{1,2})(?:[:.h](\d{2}))?\s*(am|pm|sa|ch)?\b'


def arrival_window(page, lines):
    """The guest's own arrival time on the reservation page → '19:00-20:00' (owner Dec 31: late guests on over-full days).
    'Approximate arrival time' / 'Between 5:00 PM and 6:00 PM' · 'Thời gian đến dự kiến' / 'Từ 7:00 PM đến 8:00 PM'.
    None when the guest gave no time (most of them)."""
    names = ('approximate arrival time', 'approximated arrival time', 'estimated arrival time', 'thoi gian den du kien', 'gio den du kien')
    found = [str(v) for l, v in (page.get('pairs') or []) if v and _fold(l).rstrip(':').strip() in names]
    for i, line in enumerate(lines):
        f = _fold(line)
        n = next((x for x in names if f.startswith(x)), None)
        if n:
            found.append(f[len(n):].strip(' :') or (lines[i + 1] if i + 1 < len(lines) else ''))
    for v in found:
        out = []
        for h, m, ap in re.findall(_CLOCK, _fold(v)):
            if not (m or ap):
                continue
            h, m = int(h), int(m or 0)
            h = h % 12 + (12 if ap in ('pm', 'ch') else 0) if ap else h
            if h < 24 and m < 60:
                out.append(f'{h:02d}:{m:02d}')
        if out:
            return '-'.join(out[:2])
    return None


_PEOPLE = r'(\d+)\s*(?:adults?|child(?:ren)?|kids?|infants?|bab(?:y|ies)|nguoi lon|tre em|tre nho|em be)\b'


def guest_total(v):
    """'2 adults, 3 children (11, 14 and 16 years old)' → 5 (owner Dec 25: only the first number was read → a family of 5
    was stored as 2 and the cleaner was never told). The ages in brackets are not people."""
    f = re.sub(r'\([^)]*\)?', ' ', _fold(v or ''))
    n = sum(int(x) for x in re.findall(_PEOPLE, f))
    if n:
        return n
    g = re.search(r'\d+', f)
    return int(g.group(0)) if g else None


_VND_LINE = re.compile(r'^(vnd|₫|đ)?\s?[\d.,]{4,}\s?(vnd|₫|đ)?$', re.I)
_ALL_LABELS = [v for vs in LABELS.values() for v in vs]


def _room_block(lines):
    """The detail page has no "room type" label: the room box shows its title, then the price, then the dates
    ("Suite Có Sân Hiên (104 TN)" / "VND 664.000" / "CN, 4 tháng 10 2026"). Several rooms → joined with ' + '."""
    found = []
    for i in range(len(lines) - 2):
        t, price, nxt = lines[i], lines[i + 1], lines[i + 2]
        f = _fold(t)
        if not _VND_LINE.match(price.replace(' ', ' ')) or not parse_date(nxt):
            continue
        if any(f == v or f.startswith(v + ':') for v in _ALL_LABELS) or f.startswith(('tong', 'total', 'khoan', 'hoa hong')):
            continue
        if looks_like_room(t) and not _is_rate_line(t) and t not in found:
            found.append(t)
    return ' + '.join(found) or None


_ROOM_WORD = re.compile(r'\b(studio|room|suite|apartment|deluxe|standard|superior|family|double|twin|king|queen|'
                        r'bedroom|phong|can ho|gia dinh|giuong)\b')


def _room_title_line(lines):
    """Last resort when the room box is laid out differently (Nov 23: the English page gave only "photo"): the room
    title is a short line naming a room kind and ending with the owner's note in brackets
    ("Standard Studio (Sofa Hàng Bạc)", "Suite Có Sân Hiên (104 TN)"). First such line, else None."""
    for i, t in enumerate(lines):
        t = t.strip()
        f = _fold(t)
        near = lines[i + 1:i + 4]          # the room box: price / dates right after the title ("Deluxe King Studio")
        boxed = any(_VND_LINE.match(x.replace(' ', ' ')) or parse_date(x) for x in near)
        if ((re.search(r'\([^()]{2,40}\)$', t) or boxed) and _ROOM_WORD.search(f) and len(t.split()) <= 12
                and ':' not in t and '@' not in t and not any(f == v for v in _ALL_LABELS)
                and looks_like_room(t) and not _is_rate_line(t)):
            return t
    return None


# Rate-plan lines sit in the room box too ("Standard Rate, Country Rate: Domestic(20%), Basic Deal(17%), Giảm giá
# Genius 15%") — never a room.
_RATE_LINE = re.compile(r'%|\brate\b|\bdeal\b|genius|giam gia|discount|non-refundable|khong hoan', re.I)


def _is_rate_line(t):
    return bool(_RATE_LINE.search(_fold(t)))


ROOM_CANCEL_WORDS = ('huy boi khach', 'da huy', 'cancelled by guest', 'canceled by guest', 'cancelled', 'canceled')


def room_blocks(lines):
    """Every room box on the detail page, in page order: title ("1 Studio … (Phòng Thường Hội Vũ) Hủy bởi khách"),
    price, check-in, check-out. A booking of several rooms gives several boxes; a room the guest cancelled carries
    the "Hủy bởi khách" badge (same line or the next one). Returns [{title, price, checkin, checkout, cancelled}]."""
    out = []
    for i in range(len(lines) - 2):
        t, j, cancelled = lines[i], i + 1, False
        if _fold(lines[j]) in ROOM_CANCEL_WORDS:          # badge on its own line
            cancelled, j = True, j + 1
        if j + 1 >= len(lines) or not _VND_LINE.match(lines[j].replace('\u00a0', ' ')):
            continue
        d1 = parse_date(lines[j + 1])
        if not d1:
            continue
        f = _fold(t)
        if any(f == v or f.startswith(v + ':') for v in _ALL_LABELS) or f.startswith(('tong', 'total', 'khoan', 'hoa hong')):
            continue
        title = re.sub(r'^\d{1,2}\s+', '', t).strip()             # the "1" / "2" number box
        for w in ('Hủy bởi khách', 'Cancelled by guest', 'Canceled by guest', 'Đã hủy', 'Cancelled', 'Canceled'):
            if _fold(title).endswith(_fold(w)):
                cancelled, title = True, title[:len(title) - len(w)].strip()
                break
        if not looks_like_room(title) or _is_rate_line(title):
            continue
        d2 = parse_date(lines[j + 2]) if j + 2 < len(lines) else None
        price = parse_money(lines[j])
        if any(b['title'] == title and b['price'] == price for b in out):
            continue
        out.append({'title': title, 'price': price, 'cancelled': cancelled,
                    'checkin': d1.isoformat(), 'checkout': d2.isoformat() if d2 and d2 > d1 else None})
    return out


def _value(page, lines, field):
    return _from_pairs(page.get('pairs'), field) or _from_lines(lines, field)


def hotel_id_of(url):
    q = parse_qs(urlparse(url or '').query)
    v = (q.get('hotel_id') or q.get('hotelid') or [''])[0]
    return v if re.fullmatch(r'\d{5,10}', v or '') else None


def is_date_line(t):
    """'24 - 25 Tháng 12' / '24 – 25 Dec 2026': the dates beside the search box, read as a listing name (Dec 26)."""
    f = _fold(t).strip()
    return bool(re.fullmatch(r"(?:\w{2,9},?\s+)?\d{1,2}(?:\s*(?:thang|thg)\s*\d{1,2}|\s+[a-z]{3,9})?\s*[-–—]\s*(?:\w{2,9},?\s+)?\d{1,2}\s*"
                             r"(?:(?:thang|thg)\s*\d{1,2}|jan\w*|feb\w*|mar\w*|apr\w*|may|jun\w*|jul\w*|aug\w*|sep\w*|oct\w*|nov\w*|dec\w*)"
                             r"(?:,?\s*\d{4})?", f))


def _property_ok(name):
    n = re.sub(r'\s+', ' ', str(name or '')).strip(' ·-|')
    if not (4 <= len(n) <= 150) or not re.search(r'[^\W\d_]{3}', n) or _fold(n) in ('booking.com', 'extranet') \
            or is_date_line(n) or _is_rate_line(n):        # Dec 11: "Non-refundable Rate-Family Room-01, Country Rate …" is a price, not a name
        return None
    return n


def property_from_page(url, text):
    """Listing name in the extranet's top bar: "Studio Hanoi Old Quarter - Steps to Everything  16496275"
    (name next to the property id that is also in the URL). The bar truncates it on screen, the text is whole."""
    hid = hotel_id_of(url)
    lines = [l.strip() for l in str(text or '').splitlines() if l.strip()][:60]
    for i, l in enumerate(lines):
        if hid and hid in l:
            rest = _property_ok(l.replace(hid, ''))
            if rest:
                return rest
            if i > 0:
                return _property_ok(lines[i - 1])
    return None


# Booking badges glued to the guest name (owner Nov 21: "Quay lại Atawhai Thomas" — the returning-guest badge made the
# app think the guest was Vietnamese and greet "Chào Quay lại …").
_NAME_BADGE = re.compile(r'^\s*(?:(?:kh[aá]ch\s+)?quay\s+l[aạ]i|returning(?:\s+guest)?|repeat\s+guest|genius(?:\s+level\s*\d)?)\b[\s:·•\-]*', re.I)


def strip_name_badges(name):
    if not name:
        return name
    n = str(name).strip()
    for _ in range(3):
        m = _NAME_BADGE.match(n)
        if not m or not n[m.end():].strip():
            break
        n = n[m.end():].strip()
    return n


def parse_reservation_page(page):
    url = page.get('url') or ''
    text = page.get('text') or ''
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    out, notes = {}, []

    # Reservation number: URL parameter is the most reliable
    q = parse_qs(urlparse(url).query)
    bid = next((q[k][0] for k in ('res_id', 'reservation_id', 'booking_id', 'bn') if q.get(k)), None)
    if not bid:
        v = _value(page, lines, 'booking_id')
        m = re.search(r'\d{8,12}', v or '')
        bid = m.group(0) if m else None
    if not bid:
        m = re.search(r'(?:booking number|reservation number|ma dat phong|so dat phong)\D{0,20}(\d{8,12})', _fold(text))
        bid = m.group(1) if m else None
    out['booking_id'] = bid

    name = _value(page, lines, 'guest_name')
    if not name and page.get('heading'):
        # The reservation page title is usually the guest's name
        h = str(page['heading']).strip()
        if 2 <= len(h) <= 60 and not re.search(r'\d{4,}', h):
            name = h
    if name and len(name) > 80:
        name = None
    out['guest_name'] = strip_name_badges(name)

    out['checkin_date'] = parse_date(_value(page, lines, 'checkin') or '')
    out['checkout_date'] = parse_date(_value(page, lines, 'checkout') or '')

    total = _value(page, lines, 'total')
    out['room_amount'] = parse_money(total) if total else None
    comm = _value(page, lines, 'commission')
    out['commission'] = parse_money(comm) if comm else None

    phone = next((clean_phone(t) for t in page.get('tel') or [] if clean_phone(t)), None)
    if not phone:
        phone = clean_phone(_value(page, lines, 'phone'))
    out['phone'] = phone

    email = next((e for e in page.get('mailto') or [] if EMAIL_RE.fullmatch(e or '')), None)
    if not email:
        v = _value(page, lines, 'email')
        m = EMAIL_RE.search(v or '') or EMAIL_RE.search(text)
        email = m.group(0) if m else None
    out['email'] = email

    out['nationality'] = (_value(page, lines, 'country') or '')[:60] or None
    out['guests'] = guest_total(_value(page, lines, 'guests'))
    out['arrival'] = arrival_window(page, lines)
    room = _value(page, lines, 'room')
    out['listing'] = (room if looks_like_room(room) else None) or _room_block(lines) or _room_title_line(lines)
    # Several rooms in one reservation → each is saved as its own booking on the web (<id>, <id>-2, …)
    blocks = room_blocks(lines)
    out['rooms'] = blocks if len(blocks) >= 2 else []
    if out['rooms']:
        out['listing'] = ' + '.join(b['title'] for b in blocks)

    out['status'] = page_status(lines)

    if out['checkin_date'] and out['checkout_date'] and out['checkout_date'] <= out['checkin_date']:
        notes.append('Ngày trả phòng không sau ngày nhận phòng — kiểm tra lại')
        out['checkout_date'] = None

    out['hotel_id'] = hotel_id_of(url)
    out['property_name'] = property_from_page(url, text)
    out['missing'] = [k for k in ('booking_id', 'guest_name', 'checkin_date', 'checkout_date',
                                  'room_amount', 'phone') if not out.get(k)]
    out['notes'] = notes
    for k in ('checkin_date', 'checkout_date'):
        out[k] = out[k].isoformat() if out[k] else None
    return out


# ── Reservations LIST page ("Đặt phòng" table) ────────────────────────────────
LIST_COLUMNS = {
    'booking_id': ['ma so dat phong', 'ma dat phong', 'so dat phong', 'so dat cho', 'ma dat cho', 'booking number',
                   'reservation number', 'confirmation number'],   # "Số đặt chỗ" = Booking's new name (Dec 2)
    'guest_name': ['ten khach', 'guest name', 'guest', 'booker'],
    'checkin': ['nhan phong', 'check-in', 'check in', 'arrival'],
    'checkout': ['ngay di', 'tra phong', 'check-out', 'check out', 'departure'],
    'room': ['phong', 'room', 'unit', 'loai phong'],
    'booked_on': ['duoc dat vao', 'da dat vao', 'booked on', 'ngay dat'],
    'status': ['tinh trang', 'status', 'trang thai'],
    'price': ['gia', 'price', 'tong gia'],
    'commission': ['hoa hong', 'commission'],
}


# Fields claim columns in this order, so short names ('phong', 'gia') can only take what is left
_CLAIM_ORDER = ['booking_id', 'booked_on', 'checkin', 'checkout', 'commission', 'status',
                'guest_name', 'price', 'room']


def _column_index(headers):
    """header texts → {field: column index}.
    Headers may carry extra hidden text (sort buttons, arrows), so matching goes
    exact → starts with → contains, each field taking a column nobody claimed yet."""
    folded = [re.sub(r'\s+', ' ', _fold(h)).strip() for h in headers or []]
    idx = {}
    for how in ('exact', 'start', 'contains'):
        for field in _CLAIM_ORDER:
            if field in idx:
                continue
            for name in LIST_COLUMNS[field]:
                for i, h in enumerate(folded):
                    if i in idx.values() or not h:
                        continue
                    ok = (h == name if how == 'exact' else
                          h.startswith(name + ' ') or h.startswith(name + ':') if how == 'start' else
                          re.search(r'(^|\s)' + re.escape(name) + r'(\s|$)', h) is not None)
                    if ok:
                        idx[field] = i
                        break
                if field in idx:
                    break
    return idx


def _infer_columns(rows):
    """No usable headers: recognise columns from their content.
    10-digit numbers → booking number; dates (in page order) → check-in, check-out, booked on;
    'VND …' → price then commission; OK/Đã hủy → status; first text column → guest; next → room."""
    if not rows:
        return {}
    ncol = max(len(r) for r in rows)

    def col(i):
        return [((r[i] or {}).get('text') if isinstance(r[i], dict) else str(r[i])) or ''
                for r in rows if i < len(r)]

    kinds = []
    for i in range(ncol):
        vals = [v for v in col(i) if v.strip()]
        n = max(len(vals), 1)
        if sum(bool(re.fullmatch(r'\s*\d{8,12}\s*', v)) for v in vals) / n > .6:
            kinds.append('id')
        elif sum(parse_date(v) is not None for v in vals) / n > .6:
            kinds.append('date')
        elif sum(bool(re.search(r'vnd|₫|\bd\b', _fold(v))) for v in vals) / n > .6:
            kinds.append('money')
        elif sum(_fold(v).split(' ')[0] in ('ok', 'da', 'huy', 'cancelled', 'canceled', 'no-show') for v in vals) / n > .6:
            kinds.append('status')
        else:
            kinds.append('text')
    idx = {}
    dates = [i for i, k in enumerate(kinds) if k == 'date']
    money = [i for i, k in enumerate(kinds) if k == 'money']
    texts = [i for i, k in enumerate(kinds) if k == 'text']
    if 'id' in kinds:
        idx['booking_id'] = kinds.index('id')
    for f, i in zip(('checkin', 'checkout', 'booked_on'), dates):
        idx[f] = i
    for f, i in zip(('price', 'commission'), money):
        idx[f] = i
    if 'status' in kinds:
        idx['status'] = kinds.index('status')
    for f, i in zip(('guest_name', 'room'), texts):
        idx[f] = i
    return idx


def is_reservation_list(headers, rows=None):
    idx = _column_index(headers or [])
    if 'booking_id' in idx and 'checkin' in idx:
        return True
    inferred = _infer_columns(rows or [])
    return 'booking_id' in inferred and 'checkin' in inferred


_NOTICE_WORDS = ('quy vi', 'ban het', 'bao cao', 'vui long', 'luu y', 'please', 'you can', 'sold out',
                 'availability', 'tinh trang phong')


def looks_like_room(text):
    """A room / unit name ("Studio Có Sân Hiên (101 - 103 TN)", "2 PN Hàng Bè") — not one of Booking's
    notice sentences that also start with "Phòng …" ("…này đã được bán hết… Quý vị có thể…")."""
    t = re.sub(r'\s+', ' ', str(text or '')).strip()
    if not t or len(t) > 80 or len(t.split()) > 16:
        return False
    f = _fold(t)
    if _PICTURE_WORD.fullmatch(f):
        return False
    return not any(w in f for w in _NOTICE_WORDS) and t.count('. ') == 0


# Nov 23: the morning runs saved 7 guests with the room "photo" — the label of the room's picture on the reservation
# page was read as its name. A picture label is never a room (the room box title is read instead).
_PICTURE_WORD = re.compile(r'(room |phong )?(photos?|images?|pictures?|anh|hinh|hinh anh|anh phong|xem anh|'
                           r'show photos?|view photos?)')


def split_rooms(cell_text):
    """'101 - 103 TN' → ('101 - 103 TN', 1); two lines or '2 x Phòng Đôi' → several rooms.
    Returns (listing text with rooms joined by ' + ', number of rooms)."""
    lines = [re.sub(r'\s+', ' ', l).strip() for l in str(cell_text or '').split('\n')]
    lines = [l for l in lines if l and looks_like_room(l)]     # drop notice lines inside the cell
    total = 0
    for l in lines:
        m = re.match(r'^(\d{1,2})\s*[x×]\s+', l, re.I)
        total += int(m.group(1)) if m else 1
    return ' + '.join(lines), total


def parse_reservation_list(headers, rows):
    """rows: [[{'text': cell innerText, 'link': first link text}, ...], ...]"""
    idx = _column_index(headers or [])
    if not ('booking_id' in idx and 'checkin' in idx and 'checkout' in idx):
        idx = {**_infer_columns(rows), **{k: v for k, v in idx.items() if k in ('guest_name', 'room')}}
    out = []

    def cell(row, field):
        i = idx.get(field)
        if i is None or i >= len(row):
            return {'text': '', 'link': ''}
        c = row[i] or {}
        return c if isinstance(c, dict) else {'text': str(c), 'link': ''}

    for row in rows or []:
        bid_text = cell(row, 'booking_id')
        m = re.search(r'\d{8,12}', (bid_text.get('link') or '') + ' ' + (bid_text.get('text') or ''))
        if not m:
            continue
        g = cell(row, 'guest_name')
        # Name = link text (or first line), without badges like "Genius"
        name = (g.get('link') or (g.get('text') or '').split('\n')[0]).strip()
        name = strip_name_badges(re.sub(r'\s*\bGenius\b\s*', ' ', name).strip())
        status_txt = _fold(cell(row, 'status').get('text'))
        if any(w in status_txt for w in CANCEL_WORDS) or status_txt.startswith('huy'):
            status = 'cancelled'
        elif any(w in status_txt for w in NOSHOW_WORDS):
            status = 'no_show'
        else:
            status = 'ok'
        ci = parse_date(cell(row, 'checkin').get('text'))
        co = parse_date(cell(row, 'checkout').get('text'))
        price = parse_money(cell(row, 'price').get('text'))
        comm = parse_money(cell(row, 'commission').get('text'))
        room, rooms = split_rooms(cell(row, 'room').get('text'))
        item = {
            'booking_id': m.group(0), 'guest_name': name or None,
            'checkin_date': ci.isoformat() if ci else None,
            'checkout_date': co.isoformat() if co else None,
            # cancelled rows show price 0 on Booking — never use that as the price
            'room_amount': price if (price and status == 'ok') else None,
            'commission': comm if (comm is not None and status == 'ok') else None,
            'listing': room or None, 'rooms': rooms, 'status': status,
        }
        item['missing'] = [k for k in ('guest_name', 'checkin_date', 'checkout_date') if not item[k]]
        out.append(item)
    return out


# ── Booking.com Pulse (phone app) screenshot, read by OCR on the phone ────────────────────────────────
# Used by /messages "📷 Thêm từ ảnh" for bookings made while the owner is away from the computer.
# The text is OCR output (one or more screenshots joined), so every field is a best guess the owner checks.
_PULSE_DATE = re.compile(r'(\d{1,2})\s*th[aá]ng\s*(\d{1,2}),?\s*(\d{4})', re.I)
_PULSE_DATE_LOOSE = re.compile(r'(\d{1,2})\s*th[aáà]ng\s*(\d{1,2})(?:,?\s*(?:n[aă]m\s*)?(\d{4}))?', re.I)


def parse_pulse_texts(texts):
    """Several screenshots of one booking (booking screen, call dialog with the phone, booking number…): each is read
    on its own, then merged — the dates come from the screenshot that shows the booking, never a pair made of one date
    from the dimmed call screen and one from the booking screen."""
    texts = [t for t in (texts or []) if str(t or '').strip()]
    if len(texts) <= 1:
        return parse_pulse_text(texts[0] if texts else '')
    parsed = [parse_pulse_text(t) for t in texts]

    def score(p):
        both = bool(p.get('checkin_date') and p.get('checkout_date'))
        return (both, bool(p.get('room_amount')), bool(p.get('listing')), not p.get('phone'))
    order = sorted(parsed, key=score, reverse=True)
    out = dict(order[0])
    for p in order[1:]:
        for k, v in p.items():
            if k != 'missing' and v and not out.get(k):
                out[k] = v
    if not (out.get('checkin_date') and out.get('checkout_date')):
        out['checkin_date'] = out['checkout_date'] = None
    out['missing'] = [k for k in ('booking_id', 'guest_name', 'checkin_date', 'checkout_date', 'listing', 'room_amount')
                      if not out.get(k)]
    return out


def _pulse_stay(run):
    """(check-in, check-out) from the folded text after "Nhận phòng". Dec 2026 app: two columns, the check-out wraps under
    other text ("T6, 4 thang 122026 CN, 6 thang Chua cho biet thoi gian 12 2026 … 2 dem") → the day of each column,
    the month / year where they can be read, and the number of nights to complete or confirm the check-out."""
    run = re.split(r'\d+\s*nguoi lon', run)[0]
    n = re.search(r'\b(\d{1,2})\s*dem\b', run)
    nights = int(n.group(1)) if n else None
    days = [(int(m.group(1)), m.end()) for m in re.finditer(r'(?<!\d)(\d{1,2})\s*th\Sng\b', run)][:2]
    if not days:
        return None
    month_year = re.compile(r'(?<![\d:.])(1[0-2]|0?[1-9])[\s,]*(20[2-9]\d)(?!\d)')
    near = re.match(r'\s*(1[0-2]|0?[1-9])(?=\D|20[2-9]\d|$)', run[days[0][1]:])
    pairs = [(int(a), int(b)) for a, b in month_year.findall(run)]
    year = re.search(r'20[2-9]\d', run)
    if near:
        month = int(near.group(1))
        year = next((y for m, y in pairs if m == month), int(year.group(0)) if year else date.today().year)
    elif pairs:
        month, year = pairs[0]
    else:
        return None
    ci = _mk(year, month, days[0][0])
    if not ci:
        return None
    co_day = days[1][0] if len(days) > 1 else None
    by_nights = ci + timedelta(days=nights) if nights else None
    if by_nights and (co_day is None or by_nights.day == co_day):
        return ci, by_nights
    if co_day:                                  # nights not read: the first such day after the check-in
        co = _mk(year, month, co_day)
        if not co or co <= ci:
            co = _mk(year + month // 12, month % 12 + 1, co_day)
        if co and co > ci:
            return ci, co
    return None


def parse_pulse_text(text):
    lines = [re.sub(r'\s+', ' ', l).strip() for l in str(text or '').splitlines()]
    lines = [l for l in lines if l]
    folded = [_fold(l) for l in lines]
    out = {'booking_id': None, 'guest_name': None, 'checkin_date': None, 'checkout_date': None,
           'listing': None, 'room_amount': None, 'guests': None, 'phone': None, 'property_name': None}

    # Booking number: after its label, else a lone 10-digit number
    m = re.search(r'(?:ma so dat phong|so dat phong|ma dat phong|booking number|reservation number)\D{0,25}(\d{9,11})',
                  ' '.join(folded))
    m = m or re.search(r'(?<![\d+])([1-9]\d{9})(?!\d)', ' '.join(lines))   # booking numbers never start with 0 (phones do)
    out['booking_id'] = m.group(1) if m else None

    # Guest name: the header line just above the property name ("Cozy Studio Hanoi Old Quarter"), which may still
    # carry the back link ("< Tin nhắn EMERAUD Clement"); else the line under "Tên khách".
    # Never the bottom tab bar ("Trang chủ  Các đặt phòng  Phòng trống  Tin nhắn  Khác").
    def _name(raw):
        n = re.sub(r'^\W*', '', raw)
        n = re.sub(r'^(?:t\s*i\s*n\s*n\s*h\S*)\s*', '', n, flags=re.I)  # "Tin nhắn" / "Tinnhắn" back link
        n = re.sub(r'(\s+[a-z]{1,2})+$', '', n.strip())           # trailing icon / country code ("li", "nl")
        n = re.sub(r'[^\w\s.\'-]+', '', n).strip()
        toks = n.split()
        icon = lambda t: len(t) == 1 or re.search(r'\d', t) or not re.search(r'[^\W\d_]', t)
        while toks and icon(toks[0]):                               # back arrow read as "4", "<", "«"
            toks.pop(0)
        while toks and (icon(toks[-1]) or re.fullmatch(r'[a-z]{1,2}', toks[-1])):   # share icon "0", "U)"
            toks.pop()
        n = ' '.join(toks)
        bad = _fold(n)
        if not (2 <= len(n) <= 60) or bad in ('khac', 'tin nhan') or re.search(r'\d{3,}|trang chu|phong trong|dat phong', bad):
            return None
        return n
    prop = next((i for i, f in enumerate(folded[:12]) if re.search(r'cozy|ha ?noi|homestay|old quarter|hostel', f)), None)
    if prop is None:                                                # blue bar under the name (Dec 2026 app)
        prop = next((i for i, f in enumerate(folded[:5]) if re.search(r'apartment|studio|suite', f)), None)
    if prop is not None:
        ptoks = lines[prop].split()
        while ptoks and (len(ptoks[-1]) <= 2 and not ptoks[-1].isalnum() or len(ptoks[-1]) == 1):   # "U)" share icon
            ptoks.pop()
        out['property_name'] = _property_ok(' '.join(ptoks))
    if prop:
        for j in range(prop - 1, max(-1, prop - 3), -1):
            if re.match(r'\W*\d{1,2}[:.]\d\d\b', lines[j]):         # the phone's status bar ("14:01 5G")
                continue
            out['guest_name'] = _name(lines[j])
            if out['guest_name']:
                break
    if not out['guest_name']:
        for i, f in enumerate(folded[:-1]):
            if f.startswith(('ten khach', 'guest name')):
                out['guest_name'] = lines[i + 1][:60]
                break

    # Dates: the first two after "Nhận phòng" (check-in, check-out)
    # The year can wrap onto the next line ("T3, 20 tháng 10" / "2026"), so the text after "Nhận phòng" is read as one
    # run and a date without its year takes the check-in's year (the next year when it would fall before it).
    start = next((i for i, f in enumerate(folded) if 'nhan phong' in f or 'check-in' in f), 0)
    run = ' '.join(lines[start:start + 12])
    found = []
    for d, mth, y in _PULSE_DATE_LOOSE.findall(run):
        yr = int(y) if y else (found[0].year if found else date.today().year)
        dt = _mk(yr, int(mth), int(d))
        if dt and not y and found and dt <= found[0]:
            dt = _mk(yr + 1, int(mth), int(d))
        if dt:
            found.append(dt)
    if len(found) >= 2 and found[1] > found[0]:
        out['checkin_date'], out['checkout_date'] = found[0].isoformat(), found[1].isoformat()
    else:
        stay = _pulse_stay(' '.join(folded[start:start + 12]))
        if stay:
            out['checkin_date'], out['checkout_date'] = stay[0].isoformat(), stay[1].isoformat()

    # Room: the line under "1 phòng" / "2 phòng"
    for i, f in enumerate(folded[:-1]):
        if re.fullmatch(r'\d+\s*phong', f) and looks_like_room(lines[i + 1]):
            out['listing'] = lines[i + 1]
            break

    # Total price ("Tổng giá tiền đặt phòng"; OCR often reads "Téng gia tién dat phong") — never the commission line
    for l, f in zip(lines, folded):
        if 'hoa hong' in f or 'commission' in f:
            continue
        if (f.startswith(('tong gia', 'tong tien', 'total price'))
                or re.search(r'\bgia ti\S*n \S*at ph\S*ng|^t\S{2,3} gia\b', f)):
            v = parse_money(l)
            if v:
                out['room_amount'] = v
                break

    g = re.search(r'\d+\s*nguoi lon(?:\W+(?:va\s+)?\d+\s*(?:tre em|tre nho|em be))*', ' '.join(folded))
    out['guests'] = guest_total(g.group(0)) if g else None
    for l in lines:
        # "+84 90 4288459", "+91 79-04749633" (any country; spaces, dashes, dots, brackets inside)
        p = clean_phone(l) if re.search(r'\+\s?\d[\d\s().-]{7,}', l) else None
        if not p:
            # the app's call dialog "Gọi +91 79-04749633 bằng" (OCR sometimes loses the "+")
            c = re.search(r'\b(?:goi|call)\s*(\+?)\s*(\d[\d \t().-]{7,17}\d)', _fold(l))
            d = re.sub(r'\D', '', c.group(2)) if c else ''
            if 9 <= len(d) <= 15:
                p = d if d.startswith('0') else '+' + d       # a number not starting with 0 is international
        if p:
            out['phone'] = p
            break
    out['missing'] = [k for k in ('booking_id', 'guest_name', 'checkin_date', 'checkout_date', 'listing', 'room_amount')
                      if not out[k]]
    return out
