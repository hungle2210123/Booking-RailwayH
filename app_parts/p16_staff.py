# p16_staff — 👥 Nhân viên (owner, Nov 6): the cleaners talk to the Zalo bot (p15_moi zbot_*) in plain words.
#  · a cleaner writes "mai em xin nghỉ" → a leave waits for the owner → the owner taps Duyệt in /moi (or answers the bot
#    "duyệt") → the cleaner is told; on her day off the 8:00 message skips her and the others get her rooms
#    under "🤝 DỌN GIÙM" with HER numbers + the letter a (1a, 3a) — see clean_scope.
#  · extra work ("làm thêm"): the owner records it in /moi (or writes to the bot "hôm nay cô Dung dọn 2 phòng thêm 150")
#    → saved at once and the cleaner is told; a cleaner reporting it herself waits for the owner like a leave.
#  · month view: days off + extra jobs + total extra money per cleaner; "Gửi tổng kết" sends each one her own month.
# No salary is computed (owner: "không tính lương") — only days off and extra money.
# Roles of the bot chats (moi_settings 'zbot_chats'[id]['role']): 'staff' (a cleaner) · 'owner' · '' (other).
import re as _re
from datetime import date
import unicodedata as _ud

STAFF_DAY_RATE = 150000          # owner, Nov 6: one day off = −150k for her, +150k for the one who covers
STAFF_WD = ['thứ hai', 'thứ ba', 'thứ tư', 'thứ năm', 'thứ sáu', 'thứ bảy', 'chủ nhật']
_STAFF_READY = False


def _staff_ensure(_xdb):
    global _STAFF_READY
    if _STAFF_READY:
        return
    _xdb.session.execute(text("""CREATE TABLE IF NOT EXISTS staff_log (
        id SERIAL PRIMARY KEY, chat_id VARCHAR(64) NOT NULL, kind VARCHAR(10) NOT NULL, day DATE NOT NULL,
        rooms INTEGER, amount INTEGER, note TEXT, status VARCHAR(12) NOT NULL DEFAULT 'pending',
        source VARCHAR(10) NOT NULL DEFAULT 'bot', created_at TIMESTAMP DEFAULT NOW(), decided_at TIMESTAMP)"""))
    # 💬 every message bot ↔ cleaner (owner, Nov 12: "quản lý tất cả các tin nhắn") — read in /moi → Nhân viên → Tin nhắn bot
    _xdb.session.execute(text("""CREATE TABLE IF NOT EXISTS zbot_msgs (
        id SERIAL PRIMARY KEY, at TIMESTAMP NOT NULL, chat_id VARCHAR(64) NOT NULL, dir VARCHAR(3) NOT NULL, body TEXT NOT NULL)"""))
    _xdb.session.execute(text("CREATE INDEX IF NOT EXISTS zbot_msgs_at ON zbot_msgs (at)"))
    _xdb.session.commit()
    _STAFF_READY = True


def zbot_log(cid, direction, body):
    """Keep one message of a CLEANER's chat ('out' = bot → her, 'in' = she → bot). Never raises; test chats (zz-…) are skipped."""
    from core.models import db as _xdb
    cid = str(cid or '')
    if not cid or cid.startswith('zz-') or not (body or '').strip():
        return
    try:
        if (_staff_chats(_xdb).get(cid) or {}).get('role') != 'staff':
            return
        _staff_ensure(_xdb)
        _xdb.session.execute(text("INSERT INTO zbot_msgs (at, chat_id, dir, body) VALUES (:t, :c, :d, :b)"),
                             {'t': _vn_now(), 'c': cid, 'd': direction, 'b': body[:4000]})
        _xdb.session.commit()
    except Exception as e:
        _xdb.session.rollback()
        print(f'⚠️ zbot log: {e}')


def zbot_msg_kind(direction, body):
    """'don' (dọn phòng: list, asks, numbers, ưu tiên) · 'nv' (nghỉ, làm thêm, bồi dưỡng, trừ tiền) · 'khac'."""
    t = _fold(body)
    if any(k in t for k in ('nghi', 'boi duong', 'tru tien', 'lam them', 'thu hoi', 'duyet', 'cong / tru')):
        return 'nv'
    if any(k in t for k in ('don phong', 'don xong', 'don som', 'chua bao xong', 'don toi dau', 'bo dau', 'con lai', 'khong co phong so',
                            'danh sach don', 'nhan so')):
        return 'don'
    toks = _re.findall(r'[a-z]+|\d+', t)
    if direction == 'in' and toks and all(w.isdigit() or w in CLEAN_NUM or w in CLEAN_FILL or w in CLEAN_UNDO for w in toks):
        return 'don'
    return 'khac'


@app.route('/api/moi/zbot_log')
def moi_zbot_log():
    """💬 Tin nhắn bot ↔ các cô, newest first (last 30 days, 500 at most): [{id, chat_id, dir, at, day, body, kind}]."""
    from core.models import db as _xdb
    _moi_ensure(); _staff_ensure(_xdb)
    _xdb.session.execute(text("DELETE FROM zbot_msgs WHERE at < :t"), {'t': _vn_now() - timedelta(days=60)})
    _xdb.session.commit()
    rows = _xdb.session.execute(text("SELECT id, at, chat_id, dir, body FROM zbot_msgs WHERE at >= :t ORDER BY id DESC LIMIT 500"),
                                {'t': _vn_now() - timedelta(days=30)}).fetchall()
    people = _staff_people(_xdb)
    today = _vn_now().date()
    lab = lambda d: 'Hôm nay' if d == today else 'Hôm qua' if d == today - timedelta(days=1) else f'{MOI_WEEKDAY[d.weekday()].capitalize()} {d.day}/{d.month}'
    return jsonify({'success': True, 'people': [{'id': k, 'name': _staff_name(c)} for k, c in people.items()],
                    'msgs': [{'id': r[0], 'chat_id': r[2], 'dir': r[3], 'at': r[1].strftime('%H:%M'), 'day': lab(r[1].date()),
                              'body': r[4], 'kind': zbot_msg_kind(r[3], r[4])} for r in rows]})


def _vn_now():
    return datetime.utcnow() + timedelta(hours=7)


def _fold(s):
    """lower case, no accents ("Hường" → "huong"), đ → d."""
    s = _ud.normalize('NFD', (s or '').lower().replace('đ', 'd'))
    return ''.join(ch for ch in s if _ud.category(ch) != 'Mn')


def _staff_day_label(d):
    return f"{STAFF_WD[d.weekday()]} {d.day}/{d.month}"


_STAFF_NUM = {'mot': 1, 'hai': 2, 'ba': 3, 'bon': 4, 'tu': 4, 'nam': 5, 'sau': 6, 'bay': 7, 'tam': 8, 'chin': 9, 'muoi': 10,
              'muoi mot': 11, 'muoi hai': 12}


def _staff_dates_norm(t):
    """Voice typing: 'ngày 6 tháng 11' / 'sáu tháng 11' / '6 tháng mười một' → '6/11' (folded text)."""
    w = r'(\d{1,2}|muoi mot|muoi hai|mot|hai|ba|bon|tu|nam|sau|bay|tam|chin|muoi)'
    num = lambda x: int(x) if x.isdigit() else _STAFF_NUM[x]
    return _re.sub(r'\b(?:ngay\s*)?' + w + r'\s*thang\s*' + w + r'\b', lambda m: f'{num(m.group(1))}/{num(m.group(2))}', t)


def _staff_is_mot(text_, t):
    """'mốt' = the day after tomorrow. 'một' (= one) is NOT: both fold to 'mot' — owner Dec 7, cô Dung "Mai xin nghỉ một
    ngày" (= tomorrow 8/12) was booked for thứ tư 9/12. Unaccented 'mot' counts only without 'mai' and not before a
    counting word (một ngày / một buổi …)."""
    low = _ud.normalize('NFC', str(text_ or '')).lower()
    if _re.search(r'(?<!\w)mốt(?!\w)', low):
        return True
    rest = _fold(_re.sub(r'(?<!\w)một(?!\w)', ' ', low))
    if _re.search(r'\bmai\b', t):
        return False
    return bool(_re.search(r'\bmot\b(?!\s*(ngay|buoi|hom|tuan|thang|lan|chut|it|phong|nua|ti)\b)', rest))


def staff_parse_days(text_, today):
    """Dates in a Vietnamese message → list of dates ([] = none said). Understands hôm nay / nay, mai / ngày mai,
    mốt / ngày kia, hôm qua, thứ 2..7 / chủ nhật (the next one), 10/11, 10-12/11, 10/11-12/11, 6 tháng 11."""
    t = _staff_dates_norm(_fold(text_))
    m = _re.search(r'\b(\d{1,2})(?:/(\d{1,2}))?\s*(?:-|den|toi)\s*(\d{1,2})/(\d{1,2})\b', t)
    if m:
        d1, m1, d2, m2 = int(m.group(1)), int(m.group(2) or m.group(4)), int(m.group(3)), int(m.group(4))
        try:
            a = date(today.year, m1, d1); b = date(today.year, m2, d2)
            if b < a:
                b = date(today.year + 1, m2, d2)
            if a < today - timedelta(days=60):
                a, b = date(a.year + 1, a.month, a.day), date(b.year + 1, b.month, b.day)
            if 0 <= (b - a).days <= 31:
                return [a + timedelta(days=i) for i in range((b - a).days + 1)]
        except ValueError:
            pass
    out = []
    for dd, mm in _re.findall(r'\b(\d{1,2})/(\d{1,2})\b', t):
        try:
            d = date(today.year, int(mm), int(dd))
            if d < today - timedelta(days=60):
                d = date(today.year + 1, int(mm), int(dd))
            out.append(d)
        except ValueError:
            pass
    if out:
        return out
    if _re.search(r'\bngay kia\b', t) or _staff_is_mot(text_, t):
        return [today + timedelta(days=2)]
    if _re.search(r'\bmai\b', t):
        return [today + timedelta(days=1)]
    if _re.search(r'\bhom qua\b', t):
        return [today - timedelta(days=1)]
    m = _re.search(r'\b(?:thu\s*(2|3|4|5|6|7|hai|ba|tu|nam|sau|bay)|(chu nhat|cn))\b', t)
    if m:
        names = {'2': 0, 'hai': 0, '3': 1, 'ba': 1, '4': 2, 'tu': 2, '5': 3, 'nam': 3, '6': 4, 'sau': 4, '7': 5, 'bay': 5}
        wd = 6 if m.group(2) else names[m.group(1)]
        return [today + timedelta(days=(wd - today.weekday()) % 7)]
    if _re.search(r'\b(hom nay|nay)\b', t):
        return [today]
    return []


_STAFF_W = r'(?:\d{1,2}|muoi mot|muoi hai|mot|hai|ba|bon|tu|nam|sau|bay|tam|chin|muoi)'


def staff_leave_count(text_):
    """'xin nghỉ 3 ngày …' → 3; None = no count said."""
    m = _re.search(r'\bnghi(?:\s+(?:phep|lien|luon|them|khoang))*\s+(' + _STAFF_W + r')\s+ngay\b', _fold(text_))
    return None if not m else int(m.group(1)) if m.group(1).isdigit() else _STAFF_NUM[m.group(1)]


def staff_leave_days(text_, today):
    """ALL the days off of a message. Owner Jan 1 2027: cô Tuyết "xin nghỉ 3 ngày mùng 1 2 3 tháng 1" was booked for 3/1 only,
    so on 1/1 she still got the rooms and the "dọn sớm". Also "1, 2 và 3/1", "từ mùng 1 đến mùng 3 tháng 1", "3 ngày từ mai",
    "thứ 7 và chủ nhật", "mai với mốt"."""
    days, n, t = staff_parse_days(text_, today), staff_leave_count(text_), _fold(text_)
    t = _re.sub(r'(\bnghi(?:\s+(?:phep|lien|luon|them|khoang))*)\s+' + _STAFF_W + r'\s+ngay\b', r'\1', t)
    t = _staff_dates_norm(_re.sub(r'\b(?:ngay|mung|mong)\s+(?=' + _STAFF_W + r'\b)', '', t))
    sep = r'(?:\s*[,+&]\s*|\s+(?:va\s+|voi\s+)?)'
    got = []
    for m in _re.finditer(r'(?<![\d/])\b(' + _STAFF_W + '(?:' + sep + _STAFF_W + r')+)/(\d{1,2})\b', t):
        nums = [int(x) if x.isdigit() else _STAFF_NUM[x] for x in _re.findall(r'\b' + _STAFF_W + r'\b', m.group(1))]
        if nums == sorted(set(nums)) and nums[-1] - nums[0] <= 14:
            got += [d for v in nums for d in staff_parse_days(f'{v}/{m.group(2)}', today)]
    if got:
        return sorted(set(got + days))
    if len(days) < 2 and '/' in t:
        more = staff_parse_days(t, today)
        days = more if len(more) > len(days) else days
    if len(days) == 1 and not _re.search(r'\d/\d', t):
        wd = _re.findall(r'\b(?:thu\s*(?:2|3|4|5|6|7|hai|ba|tu|nam|sau|bay)|chu nhat|cn)\b', t)
        low = _ud.normalize('NFC', str(text_ or '')).lower()
        if len(wd) > 1:
            days = sorted({d for w in wd for d in staff_parse_days(w, today)})
        elif _re.search(r'\bmai\s*(?:,|và|với)?\s*(?:ngày\s+)?(?:mốt|kia)\b', low):
            days = [today + timedelta(days=1), today + timedelta(days=2)]
    if len(days) == 1 and n and 1 < n <= 14 and not _re.search(r'\b(den|toi|het)\b', t):
        days = [days[0] + timedelta(days=i) for i in range(n)]          # "3 ngày từ mai" → that day and the next ones
    return days


def staff_parse_money(text_):
    """'thêm 150' / '150k' / '150.000' / '150 nghìn' → 150000; None if no amount."""
    t = _staff_dates_norm(_fold(text_))
    best = None
    for m in _re.finditer(r'(\d{1,3}(?:[.,]\d{3})+|\d+)\s*(k|nghin|ngan|ng|d|dong|tr|trieu)?(?=\s|$|[.,!?)])', t):
        num, unit = m.group(1), m.group(2) or ''
        tail = t[m.end():m.end() + 7]
        if _re.match(r'\s*(phong|p\b)', tail) or _re.match(r'\s*/', t[m.end():m.end() + 2]):
            continue                                   # "2 phòng" / "10/11" are not money
        if t[max(0, m.start() - 1):m.start()] == '/' or _re.search(r'(phong|p)\s*$', t[:m.start()]):
            continue                                   # "6/11", "phòng 102" are not money
        v = int(num.replace('.', '').replace(',', ''))
        if unit in ('tr', 'trieu'):
            v *= 1000000
        elif unit in ('k', 'nghin', 'ngan', 'ng') or v < 5000:
            v *= 1000
        if v >= 10000:
            best = v
    return best


def staff_parse_rooms(text_):
    m = _re.search(r'(\d{1,2})\s*(?:phong|p)\b', _fold(text_))
    return int(m.group(1)) if m else None


def _staff_chats(_xdb):
    return _zbot_get(_xdb, 'zbot_chats', {}) or {}


def _staff_people(_xdb):
    return {k: c for k, c in _staff_chats(_xdb).items() if c.get('role') == 'staff'}


def staff_bot_name(_xdb):
    """The cleaning bot's name as people see it in Zalo ("Bot - cleanning message"), asked once and kept."""
    v = _zbot_get(_xdb, 'zbot_name') or ''
    if not v and _zbot_get(_xdb, 'zbot_token'):
        me = (_zbot_call('getMe', {}) or {}).get('result') or {}
        v = me.get('display_name') or me.get('account_name') or ''
        if v:
            _zbot_put(_xdb, 'zbot_name', v)
    return v


def staff_wrong_bot(_xdb):
    """Owner Dec 19 (cô Tuyết wrote to the booking bot): people in the booking / expenses bots who are NOT in the
    cleaning bot → [{name, bot}] so the 👥 sheet can say "nhắn nhầm bot"."""
    have = {_fold(c.get('name') or '') for c in _staff_chats(_xdb).values()}
    out = []
    for key, label in (('zbot2_chats', 'Bot đặt phòng (Gmail Booking)'), ('zbot3_chats', 'Bot Chi tiêu')):
        for c in (_zbot_get(_xdb, key, {}) or {}).values():
            nm = (c or {}).get('name') or ''
            if nm and _fold(nm) not in have:
                out.append({'name': nm, 'bot': label})
    return out


def _staff_name(c):
    return (c or {}).get('name') or 'Nhân viên'


def _staff_find(_xdb, text_):
    """A cleaner named in the owner's message ("cô Dung", "chị Hường") → (chat id, chat) or (None, None)."""
    t = ' ' + _fold(text_) + ' '
    hits = []
    for cid, c in _staff_people(_xdb).items():
        for tok in _fold(_staff_name(c)).split():
            if len(tok) >= 3 and f' {tok} ' in t and tok not in ('nguyen', 'tran', 'pham', 'hoang', 'phan', 'thi', 'van'):
                hits.append((cid, c)); break
    return hits[0] if len(hits) == 1 else (None, None)


def _staff_say(cid, msg, copy=True):
    """Send to one chat; anything sent to a cleaner is also copied to the owner(s) (owner, Nov 6: "tôi muốn nhìn thấy
    toàn bộ tin nhắn")."""
    if not cid:
        return
    _zbot_call('sendMessage', {'chat_id': cid, 'text': msg[:1990]})
    if copy:
        from core.models import db as _xdb
        chats = _staff_chats(_xdb)
        c = chats.get(cid) or {}
        if c.get('role') != 'owner':
            _staff_tell_owners(_xdb, f"📨 Bot → {_staff_name(c)}:\n{msg}")


def _staff_tell_owners(_xdb, msg):
    for cid, c in _staff_chats(_xdb).items():
        if c.get('role') == 'owner':
            _zbot_call('sendMessage', {'chat_id': cid, 'text': msg[:1990]})


def staff_off_on(_xdb, day):
    """chat ids of cleaners with an approved day off on `day`."""
    _staff_ensure(_xdb)
    return {r[0] for r in _xdb.session.execute(text(
        "SELECT chat_id FROM staff_log WHERE kind = 'leave' AND status = 'approved' AND day = :d"), {'d': day}).fetchall()}


def staff_clean_note(_xdb, day, cid):
    """Line put on top of the 8:00 message for cleaner `cid` when she covers another one that day."""
    c = _staff_people(_xdb).get(cid)
    names = [g['who'] for g in clean_scope(_xdb, day, c) if g['who'] and g['off']] if c else []
    if not names:
        return ''
    return f"⚠️ Hôm nay {', '.join(names)} nghỉ — nhờ dọn giùm phòng của {', '.join(names)} nhé.\n\n"


# ── 🤝 Dọn giùm (owner, Dec 28: "hôm nào mà cô này làm giùm cho cô khác thì cũng cần hướng dẫn và cho cô đó có quyền nhắn
#    tin khi dọn phòng xong. Chỉ cần nhập thêm chữ A"). A room keeps the number of the cleaner whose side it is; whoever
#    covers answers that number + the letter a (1a, 3a; small, owner Dec 28, capitals work too). Before, the numbers went on after her own ones: the same room was
#    9 for one cleaner and 5 for the other. Two sides covered at once → A and B.
#    Who covers: a cleaner on an approved day off → ONE cleaner: the one the owner named ("mai cô Hường dọn giùm cô Dung"),
#    else the working one whose apartments are nearest (owner Jan 1 2027: "chỉ chọn một cô để làm thôi, ưu tiên cô ở gần").
#    A cleaner may also say it herself on any day ("em dọn giùm cô Dung").
#    Stored as staff_log kind 'help': chat_id = who helps, note = chat id of the one helped, source 'owner' | 'bot'.
COVER_NEAR = {1: [2, 878, 506, 877], 2: [1, 878, 506, 877], 878: [2, 1, 506, 877], 506: [877, 1, 2, 878], 877: [506, 1, 2, 878]}   # apartment → the others, nearest first
COVER_ONE_FROM = date(2027, 1, 1)     # before that day every working cleaner covered and got the +150k: old months keep their sums


def cover_main(people, off, target):
    """Chat id of the ONE cleaner who covers `target` when the owner named nobody: works that day, nearest apartments, then
    the fewest apartments of her own. None = nobody is left."""
    ids = clean_side(people.get(target))
    near = lambda a, b: COVER_NEAR[a].index(b) if b in COVER_NEAR.get(a, []) else 9
    free = [(not c.get('on'), min(near(a, b) for a in ids for b in clean_side(c)), len(clean_side(c)), k) for k, c in people.items()
            if ids and k != target and k not in off and clean_side(c)]
    return min(free)[-1] if free else None


def cover_map(_xdb, day):
    """{cleaner: [the cleaners she covers that day]}."""
    return {k: [g['cid'] for g in clean_scope(_xdb, day, c) if g['cid']] for k, c in _staff_people(_xdb).items()}


def cover_tell(_xdb, before, target=None):
    """Who covers whom may have changed → only the cleaners concerned are told, one message for all the days.
    before = {day: cover_map before the change}; the one who covers `target` is told even if nothing changed for her."""
    people, plus, less = _staff_people(_xdb), {}, {}
    for day in sorted(before):
        now, off = cover_map(_xdb, day), staff_off_on(_xdb, day)
        for k in people:
            if k in off:
                continue
            for t in now[k]:
                if t == target or t not in before[day].get(k, []):
                    plus.setdefault((k, t), []).append(day)
            for t in before[day].get(k, []):
                if t not in now[k]:
                    by = ' + '.join(_staff_name(people[x]) for x in people if x not in off and t in now[x]) if t in off else ''
                    less.setdefault((k, t, by), []).append(day)
    lab = lambda ds: ', '.join(_staff_day_label(d) for d in ds)
    for (k, t), ds in plus.items():
        who = _staff_name(people[t])
        _staff_say(k, staff_cover_text(_xdb, ds[0], people[k], f"📢 {lab(ds)} {who} nghỉ — nhờ dọn giùm phòng của {who} nhé."))
    for (k, t, by), ds in less.items():
        who = _staff_name(people[t])
        _staff_say(k, f"↩️ {lab(ds)}: " + (f"{by} dọn giùm {who} rồi" if by else f"{who} vẫn đi làm") + " — mình không cần dọn giùm nữa nhé.", copy=False)


def staff_helps(_xdb, day):
    """[(helper, helped, by_owner)] of that day."""
    _staff_ensure(_xdb)
    return [(r[0], r[1], r[2] == 'owner') for r in _xdb.session.execute(text(
        "SELECT chat_id, note, source FROM staff_log WHERE kind = 'help' AND status = 'approved' AND day = :d ORDER BY id"),
        {'d': day}).fetchall()]


def clean_scope(_xdb, day, chat):
    """What cleaner `chat` covers on `day` besides her own side:
    [{l: 'a', who: 'Dung', off: True, chat: her chat or None, apts: [ids]}]. The last one may be the apartments that belong
    to nobody (who = ''). [] = only her own rooms."""
    side = clean_side(chat)
    if not side:
        return []
    people = _staff_people(_xdb)
    cid = next((k for k, c in people.items() if c == chat), None) or next(
        (k for k, c in people.items() if clean_side(c) == side and _staff_name(c) == _staff_name(chat)), None)
    off, helps = staff_off_on(_xdb, day), staff_helps(_xdb, day)
    if cid in off:
        return []
    out = []
    for o, c in sorted(people.items(), key=lambda kv: kv[0] not in off):       # the ones on a day off first → letter A
        apts = [i for i in clean_side(c) if i not in side]
        if o == cid or not apts:
            continue
        mine = any(h == cid and t == o for h, t, _ in helps)
        named = {h for h, t, own in helps if t == o and own and h not in off}   # the owner named who does it → only her
        if mine or (o in off and not named and cover_main(people, off, o) == cid):
            out.append({'who': _staff_name(c), 'off': o in off, 'chat': c, 'cid': o, 'apts': apts})
    owned = {i for c in people.values() for i in clean_side(c)} | set(side)
    loose = [a['id'] for a in _moi_apartments(_xdb) if a['id'] not in owned]
    if loose:
        out.append({'who': '', 'off': False, 'chat': None, 'cid': None, 'apts': loose})
    for g, letter in zip(out, 'abcdefgh'):
        g['l'] = letter
    return out


def clean_apts(_xdb, day, chat):
    """Every apartment id she cleans that day (her own + the ones she covers)."""
    return clean_side(chat) + [i for g in clean_scope(_xdb, day, chat) for i in g['apts']]


def clean_codes(_xdb, day, chat, apts, scope=None):
    """{"apt:room": what she answers} — '3' for her own room, '3A' for a room she covers."""
    side, nums = clean_side(chat), clean_nums(apts, chat)
    out = {k: str(n) for k, n in nums.items() if int(k.split(':')[0]) in side}
    for g in (clean_scope(_xdb, day, chat) if scope is None else scope):
        theirs = clean_nums([a for a in apts if a['id'] in g['apts']] if not g['chat'] else apts, g['chat'])
        out.update({k: f"{n}{g['l']}" for k, n in theirs.items() if int(k.split(':')[0]) in g['apts']})
    return out


def clean_who(_xdb, day, apt):
    """First names of everyone who cleans that apartment on `day` ('Hường + Tuyết'), '' = nobody."""
    off = staff_off_on(_xdb, day)
    return ' + '.join(_staff_name(c).split()[0] for cid, c in _staff_people(_xdb).items()
                      if cid not in off and apt in clean_apts(_xdb, day, c))


def staff_cover_text(_xdb, day, chat, head):
    """`head` + how to answer (+ today's list when the 8:00 message is already out)."""
    out, codes = head, []
    if day == _vn_now().date() and (_zbot_get(_xdb, 'clean_sent') or {}).get('day') == day.isoformat():
        left = [x for x in clean_view(_xdb, day, chat) if not x['done']]
        codes = [x['c'] for x in left if x['g']]
        out += '\n\nHôm nay còn:\n' + clean_lines(left) if left else '\n\nHôm nay không còn phòng nào cần dọn.'
    return out + '\n\n' + clean_guide(codes or [f"{n}{g['l']}" for g in clean_scope(_xdb, day, chat)[:1] for n in (1, 3)])


def clean_guide(codes=(), near=None):
    """📖 How to answer for the rooms she cleans for another cleaner (owner, Dec 28: "cần có một hướng dẫn cho người dọn giùm
    biết cú pháp"). `codes` = real ones from her list ('1a', '3a'). Sent with every "dọn giùm" message and the 8:00 list,
    and as the answer to "hướng dẫn"."""
    c = (list(codes) + ['1a', '3a'])[:2] if len(codes) != 1 else [codes[0]]
    return ('📖 CÁCH NHẮN PHÒNG DỌN GIÙM\n'
            f'Nhắn số phòng + chữ {c[0][-1]}, viết liền:\n'
            f'• Xong 1 phòng → nhắn: {c[0]}\n'
            + (f'• Xong 2 phòng → nhắn: {c[0]} {c[1]}\n' if len(c) > 1 else '')
            + f'• Nhắn nhầm → nhắn: bỏ {c[0]}\n'
            'Phòng của mình thì nhắn số như mọi ngày, không thêm chữ' + (f' (vd: {near}).' if near else '.'))


def staff_help_set(_xdb, helper, target, day, by_owner, on=True, tell=True):
    """Cleaner `helper` cleans for `target` on `day` (or not any more). `tell` = send her the message."""
    _staff_ensure(_xdb)
    had = _xdb.session.execute(text("SELECT id, source FROM staff_log WHERE kind = 'help' AND status = 'approved' AND chat_id = :h "
                                    "AND note = :t AND day = :d"), {'h': helper, 't': target, 'd': day}).fetchall()
    people = _staff_people(_xdb)
    who, d = _staff_name(people.get(target)), _staff_day_label(day)
    covering = lambda: {k for k, v in cover_map(_xdb, day).items() if target in v}
    if on:
        before = covering() if by_owner else set()
        if had and by_owner:
            _xdb.session.execute(text("UPDATE staff_log SET source = 'owner' WHERE id = :i"), {'i': had[0][0]})
            _xdb.session.commit()
        elif not had:
            _staff_add(_xdb, helper, 'help', day, 'approved', 'owner' if by_owner else 'bot', note=target)
        if tell:
            _staff_say(helper, staff_cover_text(_xdb, day, people.get(helper), f"🤝 {d}: nhờ dọn giùm phòng của {who} nhé."), copy=False)
        for k in (before - covering() - {helper} if by_owner else ()):      # were asked before the owner named one → freed
            _staff_say(k, f"↩️ {d}: {_staff_name(people.get(helper))} dọn giùm {who} rồi — mình không cần dọn giùm nữa nhé.", copy=False)
    elif had:
        before = covering()
        _xdb.session.execute(text("UPDATE staff_log SET status = 'deleted' WHERE id = ANY(:i)"), {'i': [r[0] for r in had]})
        _xdb.session.commit()
        if tell and helper not in covering():
            _staff_say(helper, f"↩️ {d}: không cần dọn giùm {who} nữa nhé.", copy=False)
        for k in covering() - before:          # the day off is back on the nearest cleaner
            _staff_say(k, staff_cover_text(_xdb, day, people[k], f"📢 {d} {who} nghỉ — nhờ dọn giùm phòng của {who} nhé."))
    return bool(had)


STAFF_HELP_VERB = r'\b(?:don|lam)(?: (?:xong|phong|rui|roi|dep|viec))*\s+(?:gium|giup|dum|ho|thay)\b'


def staff_help_parse(_xdb, msg, me=None):
    """'em dọn giùm cô Dung' · 'mai cô Hường dọn thay cô Dung' · 'nhờ cô Dung dọn giùm em' → (helper, helped, on) or None.
    Needs the verb AND a name in the right place ("dung" is also đúng / đừng / dùng)."""
    t = _fold(msg)
    m = _re.search(STAFF_HELP_VERB, t)
    if not m:
        return None
    names = {}
    for cid, c in _staff_people(_xdb).items():
        for w in _fold(_staff_name(c)).split():
            if len(w) >= 3 and w not in ('nguyen', 'tran', 'pham', 'hoang', 'phan', 'thi', 'van'):
                names[w] = cid if names.get(w, cid) == cid else None       # a word two of them share names nobody
    names = {w: cid for w, cid in names.items() if cid}
    if not names:
        return None
    one = r'\b(' + '|'.join(sorted(names, key=len, reverse=True)) + r')\b'
    before, after = t[:m.start()], t[m.end():]
    a = _re.match(r'\s*(?:cho\s+)?(?:(?:phong|ben|phan|viec)\s+)?(?:cua\s+|cho\s+)?(?:(?:co|chi|em|c|ban)\s+)?' + one, after)
    b = [names[x] for x in _re.findall(r'\b(?:co|chi|em|c|ban|nho)\s+' + one, before)] or [names[x] for x in _re.findall('^' + one, before.strip())]
    if a:
        helper, target = (b[-1] if b else me), names[a.group(1)]
    elif me and b and _re.match(r'\s*(?:cho\s+)?(?:em|minh|toi|chi|co)\b', after):
        helper, target = b[-1], me
    else:
        return None
    if not helper or helper == target:
        return None
    on = not _re.search(r'\b(khong|ko|k|thoi|huy|bo|khoi)(?:\s+(?:can|phai|nhan|nua|co|em|chi))*\s*$', before)
    return helper, target, on


def _staff_add(_xdb, cid, kind, day, status, source, rooms=None, amount=None, note=''):
    _staff_ensure(_xdb)
    rid = _xdb.session.execute(text(
        "INSERT INTO staff_log (chat_id, kind, day, rooms, amount, note, status, source, decided_at) "
        "VALUES (:c, :k, :d, :r, :a, :n, :s, :src, CASE WHEN :s = 'pending' THEN NULL ELSE NOW() END) RETURNING id"),
        {'c': cid, 'k': kind, 'd': day, 'r': rooms, 'a': amount, 'n': (note or '')[:300], 's': status, 'src': source}).scalar()
    _xdb.session.commit()
    return rid


def _staff_row(_xdb, rid):
    r = _xdb.session.execute(text("SELECT id, chat_id, kind, day, rooms, amount, note, status, source FROM staff_log WHERE id = :i"),
                             {'i': rid}).mappings().fetchone()
    return dict(r) if r else None


def _staff_extra_text(r):
    bits = [f"{r['rooms']} phòng" if r.get('rooms') else 'bồi dưỡng']
    if r.get('amount'):
        bits.append(f"{r['amount']:,}đ".replace(',', '.'))
    return ' — '.join(bits)


def staff_leave(_xdb, cid, d, by_owner, note='', hold=None):
    """ONE day off per cleaner per day, whoever writes it (owner, Nov 6: "nếu cả hai cùng nhắn thì cũng phải lọc").
    hold = a list: the owner's rows are put there and the caller approves them together (one message for several days).
    Returns 'new' (waiting) · 'waiting' (already asked) · 'done' (already approved) · 'approved' (owner approved now)."""
    _staff_ensure(_xdb)
    ex = _xdb.session.execute(text(
        "SELECT id, status FROM staff_log WHERE kind = 'leave' AND chat_id = :c AND day = :d AND status IN ('pending', 'approved') "
        "ORDER BY (status = 'approved') DESC, id LIMIT 1"), {'c': cid, 'd': d}).fetchone()
    if ex and ex[1] == 'approved':
        return 'done'
    if ex:                                   # she asked already → the owner's message approves that request
        if by_owner:
            hold.append(ex[0]) if hold is not None else staff_decide(_xdb, ex[0], True)
            return 'approved'
        return 'waiting'
    rid = _staff_add(_xdb, cid, 'leave', d, 'pending', 'owner' if by_owner else 'bot', note=note)
    if by_owner:
        hold.append(rid) if hold is not None else staff_decide(_xdb, rid, True)
        return 'approved'
    return 'new'


def staff_decide(_xdb, rid, ok):
    """Owner approves / refuses a waiting leave or extra → the cleaner is told; a day off is told to the one who covers her
    too, with how to answer (1a, 3a…)."""
    return next(iter(staff_decide_many(_xdb, [rid], ok)), None)


def staff_decide_many(_xdb, rids, ok):
    """Several days of one request → everybody gets ONE message with all the days. Returns the rows that were waiting."""
    rows = [r for r in (_staff_row(_xdb, i) for i in rids) if r and r['status'] == 'pending']
    today = _vn_now().date()
    before = {r['day']: cover_map(_xdb, r['day']) for r in rows if ok and r['kind'] == 'leave' and r['day'] >= today}
    told = [r for r in rows if _staff_decide_row(_xdb, r, ok)]
    people = _staff_people(_xdb)
    for cid in dict.fromkeys(r['chat_id'] for r in told if r['kind'] == 'leave'):
        ds = sorted(r['day'] for r in told if r['kind'] == 'leave' and r['chat_id'] == cid)
        _staff_say(cid, f"{'✅ Đã duyệt' if ok else '❌ Chưa duyệt được'}: nghỉ {', '.join(_staff_day_label(d) for d in ds)}.")
        if cid in people:
            cover_tell(_xdb, {d: before[d] for d in ds if d in before}, cid)
    for r in told:
        if r['kind'] != 'leave':
            _staff_say(r['chat_id'], f"{'✅ Đã ghi' if ok else '❌ Không ghi'}: làm thêm {_staff_day_label(r['day'])} — {_staff_extra_text(r)}.")
    return rows


def _staff_decide_row(_xdb, r, ok):
    """Write the decision. False = the same day off was approved already (this row goes away, nobody is told again)."""
    rid = r['id']
    if ok and r['kind'] == 'leave' and _xdb.session.execute(text(
            "SELECT 1 FROM staff_log WHERE kind = 'leave' AND chat_id = :c AND day = :d AND status = 'approved' AND id <> :i"),
            {'c': r['chat_id'], 'd': r['day'], 'i': rid}).fetchone():
        _xdb.session.execute(text("UPDATE staff_log SET status = 'deleted' WHERE id = :i"), {'i': rid})   # same day twice
        _xdb.session.commit()
        return False
    _xdb.session.execute(text("UPDATE staff_log SET status = :s, decided_at = NOW() WHERE id = :i"),
                         {'s': 'approved' if ok else 'rejected', 'i': rid})
    _xdb.session.commit()
    return True


def staff_recall_text(r):
    """Message to the cleaner when the owner deletes a bồi dưỡng / day off she was already told about."""
    d = _staff_day_label(r['day'])
    if r['kind'] == 'leave':
        return f"↩️ THU HỒI: tin duyệt nghỉ {d} — ghi nhầm, chị bỏ qua giúp em nhé."
    what = (f"trừ tiền {_staff_vnd(r['amount'])}" if r['kind'] == 'fine' else
            f"bồi dưỡng {_staff_vnd(r['amount'])}" if r.get('amount') else 'làm thêm')
    return f"↩️ THU HỒI: tin {what}" + (f" — {r['note']}" if r.get('note') else '') + f" ({d}) — gửi nhầm, chị bỏ qua giúp em nhé."


def staff_month(_xdb, ym):
    """{chat id: {name, leaves: [...], extras: [...], extra_total}} for month 'YYYY-MM' (+ pending list)."""
    _staff_ensure(_xdb)
    y, m = int(ym[:4]), int(ym[5:7])
    a = date(y, m, 1); b = date(y + (m == 12), m % 12 + 1, 1)
    rows = _xdb.session.execute(text(
        "SELECT id, chat_id, kind, day, rooms, amount, note, status, source FROM staff_log "
        "WHERE day >= :a AND day < :b AND status <> 'deleted' ORDER BY day, id"), {'a': a, 'b': b}).mappings().fetchall()
    named = {}                                 # 🤝 {(day, who is off): {the cleaners the owner named}} → only they get the +150k
    for r in rows:
        if r['kind'] == 'help' and r['source'] == 'owner':
            named.setdefault((r['day'].isoformat(), r['note']), set()).add(r['chat_id'])
    rows = [r for r in rows if r['kind'] != 'help']
    people = _staff_people(_xdb)
    out = {cid: {'id': cid, 'name': _staff_name(c), 'leaves': [], 'extras': [], 'extra_total': 0, 'leave_days': 0,
                 'fines': [], 'fine_total': 0} for cid, c in people.items()}
    for r in rows:
        p = out.setdefault(r['chat_id'], {'id': r['chat_id'], 'name': _staff_name(_staff_chats(_xdb).get(r['chat_id'])),
                                          'leaves': [], 'extras': [], 'extra_total': 0, 'leave_days': 0,
                                          'fines': [], 'fine_total': 0})
        item = {'id': r['id'], 'day': r['day'].isoformat(), 'label': _staff_day_label(r['day']), 'rooms': r['rooms'],
                'amount': r['amount'], 'note': r['note'], 'status': r['status'], 'source': r['source']}
        if r['kind'] == 'leave':
            if r['status'] == 'approved' and any(x['day'] == item['day'] and x['status'] == 'approved' for x in p['leaves']):
                continue                       # duplicate of the same day (written twice before Nov 6) → once
            p['leaves'].append(item)
            p['leave_days'] += r['status'] == 'approved'
        elif r['kind'] == 'fine':
            p['fines'].append(item)
            if r['status'] == 'approved':
                p['fine_total'] += r['amount'] or 0
        else:
            p['extras'].append(item)
            if r['status'] == 'approved':
                p['extra_total'] += r['amount'] or 0
    # money rule (owner, Nov 6): every approved day off = −150.000đ for her, +150.000đ for the cleaner who covers
    # (from COVER_ONE_FROM only ONE: the named one, else cover_main; before, each other cleaner not off that day);
    # bồi dưỡng (extras) are added on top
    rate = STAFF_DAY_RATE
    off_by_day = {}
    for p in out.values():
        for x in p['leaves']:
            if x['status'] == 'approved':
                off_by_day.setdefault(x['day'], set()).add(p['id'])
    for p in out.values():
        p['covers'] = []
        for d, offs in sorted(off_by_day.items()):
            if p['id'] in offs or p['id'] not in people:
                continue
            one = date.fromisoformat(d) >= COVER_ONE_FROM
            hers = [o for o in offs if (p['id'] in named[(d, o)] if named.get((d, o), set()) - offs else
                                        not one or cover_main(people, offs, o) == p['id'])]
            if hers:
                p['covers'].append({'day': d, 'label': _staff_day_label(date.fromisoformat(d)),
                                    'who': ', '.join(out[o]['name'] for o in hers if o in out)})
        p['minus'] = p['leave_days'] * rate
        p['plus'] = len(p['covers']) * rate
        p['net'] = p['plus'] - p['minus'] + p['extra_total'] - p['fine_total']
    return list(out.values())


def _staff_vnd(v, sign=False):
    t = f"{abs(v):,}đ".replace(',', '.')
    return (('+' if v > 0 else '−' if v < 0 else '') if sign else ('−' if v < 0 else '')) + t


def staff_month_text(p, ym):
    lv = [x for x in p['leaves'] if x['status'] == 'approved']
    ex = [x for x in p['extras'] if x['status'] == 'approved']
    lines = [f"📋 Tổng kết tháng {int(ym[5:7])}/{ym[:4]} — {p['name']}",
             f"• Nghỉ {len(lv)} ngày: {_staff_vnd(-p['minus'], True)}" + (f" ({', '.join(x['label'] for x in lv)})" if lv else ''),
             f"• Dọn thay {len(p['covers'])} ngày: {_staff_vnd(p['plus'], True)}" + (f" ({', '.join(c['label'] for c in p['covers'])})" if p['covers'] else '')]
    if ex:
        lines.append(f"• Bồi dưỡng: {_staff_vnd(p['extra_total'], True)}")
        for x in ex:
            lines.append(f"   – {x['label']}: {_staff_extra_text(x)}" + (f" ({x['note']})" if x.get('note') and x.get('source') == 'app' else ''))
    fn = [x for x in p.get('fines', []) if x['status'] == 'approved']
    if fn:
        lines.append(f"• Trừ tiền: {_staff_vnd(-p['fine_total'], True)}")
        for x in fn:
            lines.append(f"   – {x['label']}: {_staff_vnd(x['amount'] or 0)}" + (f" ({x['note']})" if x.get('note') else ''))
    lines.append(f"= Cộng / trừ tháng này: {_staff_vnd(p['net'], True)}")
    return '\n'.join(lines)


STAFF_HELP = ("Nhắn cho bot:\n• Xin nghỉ: \"mai em xin nghỉ\" / \"nghỉ thứ 7\" / \"nghỉ 10-12/11\"\n"
              "• Dọn giùm: \"em dọn giùm cô ...\" → xong phòng nào nhắn số kèm chữ a (vd: 1a)\n"
              "• Làm thêm: \"hôm nay em làm thêm 2 phòng\"\n• Xem tháng: \"xem tháng\"\n• Hủy tin vừa gửi: \"hủy\"")



# ── 🧹 Dọn xong (owner, Nov 11): the cleaners' phones are slow → no link, no page. Each cleaner has her OWN FIXED numbers
# (owner: "chia ra rõ 2 bên cho 2 cô" — cô Dung 1-4 = Hàng Bạc, 5-6 = Hàng Bè · chị Hường 1-4 = Thợ Nhuộm, 5-8 = Hội Vũ):
# a room has the same number every day. The 8:00 message lists HER rooms of the day; she answers the number ("1", "1 3",
# "xong một") and the room is marked cleaned. 12:30 the bot asks "dọn tới đâu rồi", 13:00 and 13:30 it reminds the rooms
# still open. When the other cleaner is off she also gets the other side (numbers continue after hers).
# State = moi_settings 'clean_state' {day, done: {"apt:room": {at, by}}, prio: ["apt:room"]}.
CLEAN_NUM = {'mot': 1, 'hai': 2, 'ba': 3, 'bon': 4, 'tu': 4, 'nam': 5, 'sau': 6, 'bay': 7, 'tam': 8, 'chin': 9, 'muoi': 10}
CLEAN_FILL = {'xong', 'roi', 'da', 'don', 'phong', 'so', 'em', 'chi', 'co', 'a', 'nhe', 'nha', 'ok', 'va', 'het', 'ca', 'tat'}
CLEAN_FILL |= {'song', 'xog', 'xg', 'sog', 'sach', 'se', 'rui', 'r', 'ah', 'ak', 'nhe', 'hoi', 'vu', 'hang', 'bac', 'be', 'tho', 'nhuom', 'ben'}
CLEAN_UNDO = {'bo', 'chua', 'nham', 'huy'}
CLEAN_DONE = {'xong', 'song', 'xog', 'xg', 'sog', 'sach'}          # "Đã song" = đã xong (owner's screenshot, Nov 12)
CLEAN_BLOCK = {'nghi', 'them', 'thang', 'mai', 'hom', 'thu', 'ngay', 'tuan', 'k', 'nghin', 'ngan', 'trieu', 'tien', 'luong', 'xem'}
STAFF_ACK = 'Dạ, bot đã chuyển lời cho anh Lộc ạ.'
CLEAN_HINT = 'Dọn xong phòng nào, nhắn SỐ của phòng đó (vd: 1 — hoặc 1 3 nếu xong 2 phòng).'


def clean_hint(items, full=False):
    """How to answer, with an example from HER list; a covered room: the number + the letter (full = the whole 📖 guide)."""
    far = [x['c'] for x in items if x.get('g')]
    if not far:
        return CLEAN_HINT
    ex = f"(vd: {far[0]}" + (f" — hoặc {far[0]} {far[1]} nếu xong 2 phòng)" if len(far) > 1 else ')')
    near = next((x['c'] for x in items if not x.get('g')), None)
    if full:
        return clean_guide(far, near)
    return ((f'Dọn xong phòng nào, nhắn SỐ của phòng đó (vd: {near}).\n' if near else '')
            + f'Phòng DỌN GIÙM: nhắn số kèm chữ {far[0][-1]}, viết liền {ex}.')


CLEAN_SIDES = {'dung': [1, 2], 'huong': [877, 506], 'tuyet': [878]}   # first name (folded) → her apartments (owner Dec 19: cô Tuyết = Hàng Muối)


def clean_side(chat):
    """Apartment ids a cleaner looks after ([] = not a cleaner with a side, e.g. the owner). chat['apts'] overrides the name."""
    chat = chat or {}
    if chat.get('apts'):
        return [int(x) for x in chat['apts']]
    if chat.get('role') != 'staff':
        return []
    return next((CLEAN_SIDES[w] for w in _fold(_staff_name(chat)).split() if w in CLEAN_SIDES), [])


def clean_nums(apts, chat):
    """{"apt:room": her fixed number} — her apartments first (in her order), then the others (used when she covers)."""
    side = clean_side(chat)
    order = [a for i in side for a in apts if a['id'] == i] + [a for a in apts if a['id'] not in side]
    out, n = {}, 0
    for a in order:
        for no in range(1, a['rooms'] + 1):
            n += 1
            out[f"{a['id']}:{no}"] = n
    return out


def clean_label(a, no):
    return f"{MOI_STREET.get(a['id']) or a['name']} {_moi_room_label(a, no)}"


def clean_rooms(_xdb, day):
    """Rooms to clean on `day` (guests marked arrived who leave that day, with a room number) →
    ([{key, apt, no, label, prio, done}], state, apartments). `prio` = the owner marked it '⚡ dọn sớm' in the app."""
    iso = day.isoformat()
    st = _zbot_get(_xdb, 'clean_state') or {}
    if st.get('day') != iso:       # a new day; `last` = the day each room was last reported cleaned (clean_ready)
        st = {'day': iso, 'done': {}, 'prio': [], 'stay': [],
              'last': dict(st.get('last') or {}, **{k: st['day'] for k in (st.get('done') or {}) if st.get('day')})}
    st.setdefault('done', {}); st.setdefault('prio', []); st.setdefault('stay', [])
    rows = _xdb.session.execute(text("""
        SELECT actual_apartment, room_no FROM bookings
        WHERE checkout_date = :d AND COALESCE(booking_status, '') NOT IN ('cancelled', 'deleted')
          AND checkin_status = 'confirmed' AND room_no IS NOT NULL AND COALESCE(actual_apartment, '') <> ''"""), {'d': day}).fetchall()
    apts, items = _moi_apartments(_xdb), []
    for a in apts:
        out_nos = {r[1] for r in rows if str(r[0]) == str(a['id'])}
        # 🧽 owner Dec 2: rooms of guests STAYING on that the owner asked to clean (button "Dọn phòng khách đang ở")
        stay_nos = {int(k.split(':')[1]) for k in st['stay'] if k.split(':')[0] == str(a['id'])} - out_nos
        for no in sorted(out_nos | {n for n in stay_nos if 1 <= n <= a['rooms']}):
            key = f"{a['id']}:{no}"
            items.append({'key': key, 'apt': a['id'], 'no': no, 'label': clean_label(a, no),
                          'prio': key in st['prio'], 'done': st['done'].get(key), 'stay': no in stay_nos})
    return items, st, apts


def clean_view(_xdb, day, chat, got=None):
    """The rooms of the day THIS cleaner must clean: her side, then the ones she covers (clean_scope). Each item gets
    c = what she answers ('3' / '3A'), g = 0 for her own · 1, 2… for a covered side, who = whose side it is."""
    side = clean_side(chat)
    if not side:
        return []
    items, _, apts = got or clean_rooms(_xdb, day)
    scope = clean_scope(_xdb, day, chat)
    nums, codes = clean_nums(apts, chat), clean_codes(_xdb, day, chat, apts, scope)
    out = []
    for x in items:
        g = 0 if x['apt'] in side else next((i for i, s in enumerate(scope, 1) if x['apt'] in s['apts']), None)
        if g is not None and x['key'] in codes:
            out.append(dict(x, n=nums.get(x['key'], 0), c=codes[x['key']], g=g, who=scope[g - 1]['who'] if g else '',
                            off=bool(g and scope[g - 1]['off'])))
    return sorted(out, key=lambda x: (x['g'], int(_re.match(r'\d+', x['c']).group())))


def clean_board(_xdb, day, got=None):
    """All rooms of the day for the owner / the app: each with the number and name of the cleaner whose side it is;
    help = who cleans it instead / as well ('Hường + Tuyết'), off = the cleaner of that side is off."""
    items, _, apts = got or clean_rooms(_xdb, day)
    people, off, memo = _staff_people(_xdb), staff_off_on(_xdb, day), {}
    out = []
    for x in items:
        if x['apt'] not in memo:
            cid = next((k for k, p in people.items() if x['apt'] in clean_side(p)), None)
            c = people.get(cid)
            who = [w for w in clean_who(_xdb, day, x['apt']).split(' + ') if w and (not c or w != _staff_name(c).split()[0])]
            memo[x['apt']] = (c, cid in off, ' + '.join(who))
        c, is_off, helpers = memo[x['apt']]
        out.append(dict(x, n=clean_nums(apts, c).get(x['key'], 0) if c else 0, who=_staff_name(c) if c else '', off=is_off, help=helpers))
    return sorted(out, key=lambda x: (x['who'] == '', x['who'], x['n']))


def clean_lines(items):
    """One line per room; the rooms she covers come under their own title."""
    out, g = [], 0
    for x in items:
        if x.get('g') and x['g'] != g:
            g = x['g']
            out.append(('\n' if out else '') + (f"🤝 DỌN GIÙM {x['who']}" + (' (nghỉ)' if x.get('off') else '') if x['who'] else '🤝 PHÒNG CHƯA CÓ NGƯỜI')
                       + f" — nhắn kèm chữ {x['c'][-1]}:")
        num = x.get('c') or x.get('n')
        out.append((f'{num}. ' if num else '• ') + x['label'] + (' (khách đang ở)' if x.get('stay') else '')
                   + (' — ⚡ ƯU TIÊN dọn sớm' if x['prio'] else '')
                   + (f" ✅ {x['done'].get('at', '')}".rstrip() if x['done'] else ''))
    return '\n'.join(out)


def clean_groups(board):
    out = []
    for who in dict.fromkeys(x['who'] for x in board):
        x = next(x for x in board if x['who'] == who)
        extra = (' (nghỉ)' if x.get('off') else '') + (f" · {x['help']} dọn giùm" if x.get('help') else '')
        out.append(f"— {who or 'Chưa chia cho ai'}{extra} —\n" + clean_lines([x for x in board if x['who'] == who]))
    return '\n'.join(out)


def clean_short(items):
    """'Thợ Nhuộm 103 · Hội Vũ 101, 103' — room names for the owner (numbers are only for the cleaners)."""
    by = {}
    for x in items:
        street, room = x['label'].rsplit(' ', 1)
        by.setdefault(street, []).append(room + (' ⚡' if x['prio'] and not x['done'] else ''))
    return ' · '.join(f"{s} {', '.join(r)}" for s, r in by.items())


def clean_status(_xdb, day, every=False):
    """One line per cleaner for the owner: what is left (or, every=True, all her rooms of the day). A side that others
    cover has its own line with their names — not repeated under each of them."""
    board, off, out = clean_board(_xdb, day), staff_off_on(_xdb, day), []
    rows = [(_staff_name(c), cid in off) for cid, c in _staff_people(_xdb).items() if clean_side(c)]
    if any(not x['who'] for x in board):
        rows.append(('', False))
    for name, is_off in rows:
        v = [x for x in board if x['who'] == name]
        if is_off and not v:
            continue
        who = name.split()[0] if name else 'Chưa chia cho ai'
        helper = next((x['help'] for x in v if x['help']), '')
        who += (' nghỉ' if is_off else '') + (f' → {helper} dọn giùm' if helper else ' → CHƯA CÓ AI DỌN' if is_off else '')
        if not v:
            out.append(f'• {who}: không có phòng')
        elif every:
            out.append(f'• {who} ({len(v)} phòng): {clean_short(v)}')
        else:
            left = [x for x in v if not x['done']]
            out.append(f'• {who}: còn {len(left)}/{len(v)} — {clean_short(left)}' if left else f'• {who}: xong hết {len(v)}/{len(v)} ✅')
    return '\n'.join(out)


def clean_message(_xdb, day, chat=None):
    """The 8:00 message. A cleaner gets HER rooms with her fixed numbers + how to answer; the owner gets both lists."""
    got = clean_rooms(_xdb, day)
    head = f'Dọn phòng {MOI_WEEKDAY[day.weekday()]} {day.day}/{day.month}\n'
    loose = _xdb.session.execute(text("""
        SELECT COUNT(*) FROM bookings WHERE checkout_date = :d AND COALESCE(booking_status, '') NOT IN ('cancelled', 'deleted')
          AND checkin_status = 'confirmed' AND (room_no IS NULL OR COALESCE(actual_apartment, '') = '')"""), {'d': day}).scalar() or 0
    tail = f'\nChưa ghi số phòng: {loose} phòng' if loose else ''
    beds = extra_beds(_xdb, day)        # 🛏 owner Dec 18: 5 guests → one more mattress + set
    if clean_side(chat):
        v = clean_view(_xdb, day, chat, got)
        eb = extra_bed_lines(extra_beds_for(_xdb, day, chat, beds))
        eb = '\n\n' + eb if eb else ''
        if not v:
            return head + 'Hôm nay bên mình không có phòng trả.' + tail + eb
        own = '' if any(not x['g'] for x in v) else 'Phần của mình hôm nay không có phòng.\n\n'
        return head + own + clean_lines(v) + tail + eb + '\n\n' + clean_hint(v, full=True)
    eb = extra_bed_lines(beds, names=True)
    if not got[0]:
        return _moi_clean_text(_xdb, day) + ('\n\n' + eb if eb else '')
    return head + clean_groups(clean_board(_xdb, day, got)) + tail + ('\n\n' + eb if eb else '')


# ── 🛏 Khách đông (owner Dec 18: "khi khách để là 5 người thì cần phải làm cho bot Zalo báo cho cô dọn dẹp là phải set up
#    thêm một nệm nữa cho người thứ 5 và đồ cho người thứ 5"). The guest count ("Total guests: 5 adults") is read by the
#    extension's page parser every time a reservation is opened (p02 ext_booking_parse → guestn_note) and kept in
#    booking_guest_n (own small table: no ALTER on bookings). Arrivals of the day with ≥ EXTRA_BED_FROM guests are listed
#    in the 8:00 message of the cleaner of that apartment; learned after the 8:00 message → she is told at once.
EXTRA_BED_FROM = 5          # rooms are made up for 4 → from the 5th guest: one more mattress + one more set per guest
_GUESTN_READY = False


def _guestn_ready(_xdb):
    global _GUESTN_READY
    if not _GUESTN_READY:
        _xdb.session.execute(text("""CREATE TABLE IF NOT EXISTS booking_guest_n (
            booking_id VARCHAR(50) PRIMARY KEY, n INTEGER NOT NULL, updated_at TIMESTAMP NOT NULL DEFAULT NOW())"""))
        _xdb.session.commit()
        _GUESTN_READY = True


def guestn_save(_xdb, bid, n):
    """Store the guest count of a reservation. Returns the count stored before (None = none)."""
    _guestn_ready(_xdb)
    old = _xdb.session.execute(text("SELECT n FROM booking_guest_n WHERE booking_id = :b"), {'b': bid}).scalar()
    if old != n:
        _xdb.session.execute(text("""INSERT INTO booking_guest_n (booking_id, n) VALUES (:b, :n)
            ON CONFLICT (booking_id) DO UPDATE SET n = :n, updated_at = NOW()"""), {'b': bid, 'n': n})
        _xdb.session.commit()
    return old


def guestn_of(_xdb, bids):
    """{booking_id: guests} — a room of a split reservation (<id>-2) has no count of its own (the total is for all rooms);
    a later part of a stay moved to another room (<id>-p2) is the same people → the count of the stay."""
    bids = [b for b in bids if b]
    if not bids:
        return {}
    try:
        _guestn_ready(_xdb)
        base = {b: _re.sub(r'-p\d+$', '', str(b)) for b in bids}
        got = {r[0]: r[1] for r in _xdb.session.execute(text(
            "SELECT booking_id, n FROM booking_guest_n WHERE booking_id = ANY(:b)"), {'b': list(set(base.values()))}).fetchall()}
        return {b: got[x] for b, x in base.items() if x in got}
    except Exception:
        _xdb.session.rollback()
        return {}


def extra_bed_text(n):
    k = n - EXTRA_BED_FROM + 1
    who = ', '.join(str(i) for i in range(EXTRA_BED_FROM, n + 1))
    return (f"khách {n} người → kê thêm {k} nệm + đủ đồ cho người thứ {who} "
            f"(ga, gối, chăn, khăn tắm, dép, bàn chải)")


def extra_beds(_xdb, day):
    """Arrivals of `day` with ≥ EXTRA_BED_FROM guests (one room only): [{id, apt, no, label, n, name}]. A stay that moves to
    another room that day (<id>-p2) counts too: the new room needs the mattress."""
    try:
        _guestn_ready(_xdb)
        rows = _xdb.session.execute(text("""
            SELECT b.booking_id, b.actual_apartment, b.room_no, g.n, b.guest_name FROM bookings b
            JOIN booking_guest_n g ON g.booking_id = regexp_replace(b.booking_id, '-p[0-9]+$', '')
            WHERE b.checkin_date = :d AND g.n >= :k AND COALESCE(b.booking_status, '') NOT IN ('cancelled', 'deleted')
              AND COALESCE(b.checkin_status, '') NOT IN ('cancelling', 'no_show')
              AND NOT EXISTS (SELECT 1 FROM bookings s WHERE s.booking_id = g.booking_id || '-2')
              AND NOT EXISTS (SELECT 1 FROM bookings s WHERE b.booking_id <> g.booking_id AND s.checkout_date = b.checkin_date
                AND (s.booking_id = g.booking_id OR s.booking_id LIKE g.booking_id || '-p%')
                AND s.actual_apartment = b.actual_apartment AND s.room_no = b.room_no)
            ORDER BY b.actual_apartment, b.room_no"""), {'d': day, 'k': EXTRA_BED_FROM}).fetchall()
    except Exception:
        _xdb.session.rollback()
        return []
    apts = {a['id']: a for a in _moi_apartments(_xdb)}
    out = []
    for bid, apt, no, n, name in rows:
        try:
            aid = int(apt) if apt not in (None, '') else None
        except ValueError:
            aid = None
        a = apts.get(aid)
        label = (clean_label(a, no) if no else f"{MOI_STREET.get(a['id']) or a['name']} (chưa xếp phòng)") if a else 'Chưa xếp căn'
        out.append({'id': bid, 'apt': aid if a else None, 'no': no, 'label': label, 'n': n, 'name': name or bid})
    return out


def extra_bed_lines(rows, names=False):
    if not rows:
        return ''
    return ('🛏 KHÁCH ĐÔNG hôm nay — chuẩn bị thêm:\n'
            + '\n'.join(f"• {x['label']}{' · ' + x['name'] if names else ''}: {extra_bed_text(x['n'])}" for x in rows))


def extra_beds_for(_xdb, day, chat, rows=None):
    """The 🛏 rows a cleaner must prepare: her apartments + those nobody working today has (same rule as clean_view)."""
    rows = extra_beds(_xdb, day) if rows is None else rows
    if not clean_side(chat):
        return rows
    hers = clean_apts(_xdb, day, chat)
    return [x for x in rows if x['apt'] is not None and x['apt'] in hers]


def guestn_note(_xdb, bid, n):
    """Called with every parsed reservation page. Stores the count, then tells the cleaner if a big group arrives today."""
    try:
        n = int(n)
    except (TypeError, ValueError):
        return
    if not (1 <= n <= 30) or not bid:
        return
    guestn_save(_xdb, bid, n)
    if n >= EXTRA_BED_FROM:
        extra_changes(_xdb, _vn_now())


def _extra_key(x):
    return f"{x['id']}|{x['apt'] or '-'}|{x['no'] or '-'}|{x['n']}"


def extra_changes(_xdb, now):
    """🛏 Big groups of today the cleaners were NOT told about yet → told at once. Owner Dec 25 (a family, 2 adults + 3
    children): the apartment was chosen at 8:05, after the 8:00 message, and nothing was sent any more. Runs after every
    saved change (_clean_after_booking_change), every parsed page and every minute of zbot_tick. 'extra_told' = {day,
    keys: id|apartment|room|guests}: another room or another count = told again. Compare-and-swap → never sent twice."""
    day = now.date()
    vals = dict(_xdb.session.execute(text("SELECT key, value FROM moi_settings WHERE key IN ('clean_sent', 'extra_told')")).fetchall())

    def load(k):
        try:
            v = json.loads(vals.get(k) or 'null')
        except ValueError:
            v = None
        return v if isinstance(v, dict) and v.get('day') == day.isoformat() else None
    if not load('clean_sent'):
        return False                    # the 8:00 message is still to come and will carry them
    old = set((load('extra_told') or {}).get('keys') or [])
    rows = [x for x in extra_beds(_xdb, day) if _extra_key(x) not in old]
    if not rows:
        return False
    nxt = json.dumps({'day': day.isoformat(), 'keys': sorted(old | {_extra_key(x) for x in rows})}, ensure_ascii=False)
    if 'extra_told' in vals:
        won = _xdb.session.execute(text("UPDATE moi_settings SET value = :n WHERE key = 'extra_told' AND value = :o RETURNING key"),
                                   {'n': nxt, 'o': vals['extra_told']}).fetchone()
    else:
        won = _xdb.session.execute(text("INSERT INTO moi_settings (key, value) VALUES ('extra_told', :n) ON CONFLICT (key) DO NOTHING RETURNING key"),
                                   {'n': nxt}).fetchone()
    _xdb.session.commit()
    if not won:
        return False                    # another worker is telling them
    line = lambda x: f"🛏 KHÁCH ĐÔNG hôm nay: {x['label']} — {extra_bed_text(x['n'])}."
    placed = [x for x in rows if x['apt'] is not None]
    for x in rows:
        if x['apt'] is None:            # no apartment yet → only the owner, to place the guest
            for cid, c in _staff_chats(_xdb).items():
                if c.get('on') and not clean_side(c):
                    _zbot_call('sendMessage', {'chat_id': cid, 'text': line(x) + f" ({x['name']}) — xếp căn để bot báo cô dọn."})
    if not placed:
        return True

    def make(c):
        return '\n'.join(line(x) + ('' if clean_side(c) else f" ({x['name']})") for x in extra_beds_for(_xdb, day, c, placed))
    _clean_send(_xdb, day, make, lambda: '\n'.join(
        f"🛏 Đã báo cô dọn: {x['label']} — {x['name']}, {x['n']} người, kê thêm nệm + đồ." for x in placed))
    return True


def clean_ready(_xdb, day, got=None):
    """🟩 Lịch, ô hôm nay (owner, Dec 28: "phòng nào sẵn sàng rồi thì điền dấu / màu vào ô hôm nay … được cô đánh dấu dọn xong
    rồi"). {"apt:room": {s, at, by, out}} for every room WITHOUT a guest inside now:
    done = reported cleaned today · ok = reported on / after the last check-out (an earlier day) · todo = on today's list, not
    reported · ask = the last guest left before today and nobody ever reported it (never shown as ready)."""
    items, st, apts = got or clean_rooms(_xdb, day)
    board, last = {x['key']: x for x in items}, st.get('last') or {}
    rows = _xdb.session.execute(text("""
        SELECT actual_apartment, room_no, BOOL_OR(checkin_date <= :d AND checkout_date > :d), MAX(checkout_date) FILTER (WHERE checkout_date < :d)
        FROM bookings WHERE checkin_status = 'confirmed' AND COALESCE(booking_status, '') NOT IN ('cancelled', 'deleted')
          AND room_no IS NOT NULL AND COALESCE(actual_apartment, '') <> '' GROUP BY 1, 2"""), {'d': day}).fetchall()
    past, out = {f'{r[0]}:{r[1]}': (r[2], r[3]) for r in rows}, {}
    for a in apts:
        for no in range(1, a['rooms'] + 1):
            k = f"{a['id']}:{no}"
            inside, left = past.get(k, (False, None))
            x = board.get(k)
            if inside:
                continue
            if x:
                out[k] = {'s': 'done', 'at': x['done'].get('at') or '', 'by': x['done'].get('by') or ''} if x['done'] else {'s': 'todo'}
            elif not left or (last.get(k) or '') >= left.isoformat():
                out[k] = {'s': 'ok', 'at': last.get(k) or ''}
            else:
                out[k] = {'s': 'ask', 'out': left.isoformat()}
    return out


def clean_mark(_xdb, key, on, by=''):
    """Mark / unmark one room of today as cleaned (the owner, in the app). Returns the fresh board."""
    today = _vn_now().date()
    items, st, apts = clean_rooms(_xdb, today)
    if not any(x['key'] == key for x in items) and any(key == f"{a['id']}:{n}" for a in apts for n in range(1, a['rooms'] + 1)):
        st.setdefault('last', {})             # a room of an earlier day (clean_ready 'ask'): the owner says it is clean
        if on:
            st['last'][key] = today.isoformat()
        else:
            st['last'].pop(key, None)
        _zbot_put(_xdb, 'clean_state', st)
    if any(x['key'] == key for x in items):
        if on:
            st['done'][key] = {'at': _vn_now().strftime('%H:%M'), 'by': by}
        else:
            st['done'].pop(key, None)
        _zbot_put(_xdb, 'clean_state', st)
    return clean_board(_xdb, today)


def _clean_send(_xdb, day, make, note=None):
    """make(chat) → text or '' for every cleaner that is on and not off that day; then the other chats (the owner) get
    ONE short note() — owner, Nov 12: copies of every reminder were "rất rối". Returns how many cleaners were told."""
    off, n = staff_off_on(_xdb, day), 0
    live = {cid: c for cid, c in _staff_chats(_xdb).items() if c.get('on') and cid not in off}
    rest = [cid for cid, c in live.items() if not clean_side(c)]
    girls = {cid: c for cid, c in live.items() if clean_side(c)}
    for cid, c in girls.items():
        msg = make(c)
        if msg:
            _zbot_call('sendMessage', {'chat_id': cid, 'text': msg[:1990]})
            n += 1
    if girls and n and note:
        for o in rest:
            _zbot_call('sendMessage', {'chat_id': o, 'text': note()[:1990]})
    if not girls:
        for cid in rest:
            msg = make(live[cid])
            if msg:
                _zbot_call('sendMessage', {'chat_id': cid, 'text': msg[:1990]})
                n += 1
    return n


def clean_prio(_xdb, key, on):
    """⚡ The owner picks a room to clean first (a guest comes early) → saved; the cleaner who has that room (and the
    owner) is told at once, with HER number."""
    today = _vn_now().date()
    items, st, _ = clean_rooms(_xdb, today)
    x = next((i for i in items if i['key'] == key), None)
    if not x or bool(on) == x['prio']:
        return clean_board(_xdb, today)
    st['prio'] = [k for k in st['prio'] if k != key] + ([key] if on else [])
    _zbot_put(_xdb, 'clean_state', st)

    def make(c):
        if clean_side(c):
            v = next((i for i in clean_view(_xdb, today, c) if i['key'] == key), None)
            if not v:
                return ''
            name = f"{v['c']}. {x['label']}"
            return (f"⚡ ƯU TIÊN dọn sớm: {name} — khách vào sớm, dọn phòng này TRƯỚC giúp em. Xong nhắn số {v['c']}."
                    if on else f"↩️ {name} không cần dọn sớm nữa, dọn như bình thường nhé.")
        return ''
    who = clean_who(_xdb, today, x['apt']) or 'các cô'
    _clean_send(_xdb, today, make, lambda: (f"⚡ Đã báo {who} dọn sớm: {x['label']}." if on else f"↩️ Đã báo {who} bỏ ưu tiên: {x['label']}."))
    return clean_board(_xdb, today)


def clean_stay(_xdb, key, on):
    """🧽 owner Dec 2 ("thêm một nút để yêu cầu dọn phòng cho những khách đang ở"): the owner asks to clean the room of a
    guest who stays on → it joins today's cleaning list (same numbers, answers, reminders, "Dọn xong hôm nay") and the
    cleaner of that room is told at once. on=False takes it off again (she is told not to)."""
    today = _vn_now().date()
    _, st, apts = clean_rooms(_xdb, today)
    a = next((x for x in apts if str(x['id']) == key.split(':')[0]), None)
    try:
        no = int(key.split(':')[1])
    except (IndexError, ValueError):
        no = 0
    if not a or not 1 <= no <= a['rooms'] or (key in st['stay']) == bool(on):
        return clean_board(_xdb, today)
    st['stay'] = [k for k in st['stay'] if k != key] + ([key] if on else [])
    if not on:
        st['prio'] = [k for k in st['prio'] if k != key]
        st['done'].pop(key, None)
    _zbot_put(_xdb, 'clean_state', st)
    # the 8:00 list already sent → count this room as told, so the "đổi lịch" check does not announce it a second time
    raw = _xdb.session.execute(text("SELECT value FROM moi_settings WHERE key = 'clean_sent'")).scalar()
    try:
        sent = json.loads(raw) if raw else None
    except ValueError:
        sent = None
    if sent and sent.get('day') == today.isoformat():
        keys = set(sent.get('keys') or [])
        keys = keys | {key} if on else keys - {key}
        _xdb.session.execute(text("UPDATE moi_settings SET value = :v WHERE key = 'clean_sent'"),
                             {'v': json.dumps({'day': today.isoformat(), 'keys': sorted(keys)}, ensure_ascii=False)})
        _xdb.session.commit()
    label = clean_label(a, no)

    def make(c):
        n = clean_codes(_xdb, today, c, apts).get(key) if clean_side(c) else None
        if not n:
            return ''
        return (f"🧽 Dọn phòng KHÁCH ĐANG Ở: {n}. {label} — khách vẫn ở tiếp. Xong nhắn số {n}." if on
                else f"↩️ {n}. {label} (khách đang ở) KHÔNG cần dọn nữa.")
    who = clean_who(_xdb, today, a['id']) or 'các cô'
    _clean_send(_xdb, today, make, lambda: (f"🧽 Đã báo {who} dọn phòng khách đang ở: {label}." if on
                                            else f"↩️ Đã báo {who} không cần dọn {label} nữa."))
    return clean_board(_xdb, today)


def _clean_words(msg):
    """[(kind, value, letter, sure)] of a report, in order: ('n', 3, 'a', True) for 3a / 3A / 3 A · ('n', 3, 'a', False) for '3 a'
    (it may be the polite "3 ạ" typed without accents) · ('n', 3, '', True) · ('w', 'xong', '', True). 'ạ' is never a letter."""
    raw = _ud.normalize('NFC', msg or '')
    tk = [(m.group(), m.start(), m.end()) for m in _re.finditer(r'\d+|[^\W\d_]+', raw)]
    letter = lambda i: 0 <= i < len(tk) and tk[i][0] in ('A', 'a', 'B', 'b', 'C', 'c')
    out, i = [], 0
    while i < len(tk):
        w, s, e = tk[i]
        f = _fold(w)
        val = int(w) if w.isdigit() else CLEAN_NUM.get(f)
        nxt = tk[i + 1] if letter(i + 1) else None
        if w in ('A', 'a', 'B', 'b') and i + 1 < len(tk) and tk[i + 1][0].isdigit() and tk[i + 1][1] == e:       # "a1"
            out.append(('n', int(tk[i + 1][0]), w.lower(), True)); i += 2
            continue
        if val is not None and nxt:
            gap = raw[e:nxt[1]]
            if gap in ('', '-', '.', ' - ') or (not gap.strip() and '\n' not in gap):
                if gap.strip() or not gap or nxt[0].isupper() or nxt[0] in 'ab':
                    out.append(('n', val, nxt[0].lower(), bool(gap.strip()) or not gap or nxt[0] != 'a')); i += 2
                    continue
        out.append(('n', val, '', True) if w.isdigit() else ('w', f, w.lower() if w in ('A', 'a', 'B', 'b') else '', w != 'a'))
        i += 1
    return out


def staff_clean_reply(_xdb, chat, msg):
    """'1' / '1 3' / 'xong một' / 'xong hết' / 'bỏ 2' from a cleaner → mark HER rooms of today; '1a' / '1a 3a' / 'xong hết a'
    → the rooms she cleans for another cleaner. None = the message is about something else (or the sender has no side —
    the owner ticks in the app)."""
    if not clean_side(chat):
        return None
    t = _fold(msg)
    toks = _re.findall(r'[a-z]+|\d+', t)
    # not a room report: other requests (nghỉ, làm thêm, tiền…), dates / times / money
    if not toks or any(w in CLEAN_BLOCK for w in toks) or _re.search(r'\d\s*[/:]\s*\d|\d[.,]\d{3}|\d{4,}', t):
        return None
    words = _clean_words(msg)
    plain = [v for k, v, _l, _s in words if k == 'w']
    known = all(w in CLEAN_NUM or w in CLEAN_FILL or w in CLEAN_UNDO for w in plain)
    said = any(w in CLEAN_DONE for w in toks)
    if not (known or said):         # free text with a number in it ("phòng 5 hết giấy") is NOT a report
        return None
    asked = [(v, l, s) for k, v, l, s in words if k == 'n']
    if known:
        asked += [(CLEAN_NUM[w], '', True) for w in plain if w in CLEAN_NUM]
    undo = bool(asked) and any(w in CLEAN_UNDO for w in toks)
    every = not asked and said and ('het' in toks or 'ca' in toks) and not any(w in CLEAN_UNDO for w in toks)
    if not asked and not every:
        return None
    today = _vn_now().date()
    me = next((k for k, c in _staff_people(_xdb).items() if c == chat), None)
    hp = staff_help_parse(_xdb, msg, me) if me else None
    if hp and hp[0] == me and hp[2]:           # "xong 1 3 giùm cô Dung": the numbers are cô Dung's
        if _re.search(r'\d\s*phong\b', t):    # "dọn xong giùm cô Dung 2 phòng" = how many, not which
            return None
        staff_help_set(_xdb, me, hp[1], today, False, tell=False)
        her = _staff_people(_xdb).get(hp[1])
        let = next((g['l'] for g in clean_scope(_xdb, today, chat) if g['chat'] == her), '')
        asked = [(v, l or let, True) for v, l, s in asked]
    got = clean_rooms(_xdb, today)
    items, st, apts = got
    view, scope = clean_view(_xdb, today, chat, got), clean_scope(_xdb, today, chat)
    codes = clean_codes(_xdb, today, chat, apts, scope)
    key_of = {c: k for k, c in codes.items()}
    room = lambda k: clean_label(next(a for a in apts if str(a['id']) == k.split(':')[0]), int(k.split(':')[1]))
    people, side = _staff_people(_xdb), clean_side(chat)

    def others(n):
        """nA when she covers nobody by name today: the rooms with number n on the other cleaners' lists."""
        out = []
        for c in people.values():
            for x in items:
                if x['apt'] in clean_side(c) and x['apt'] not in side and (
                        clean_nums(apts, c).get(x['key']) == n or x['label'].split()[-1] == str(n)):
                    out.append(dict(x, c=f"{clean_nums(apts, c).get(x['key'])}a", g=1, who=_staff_name(c), off=False))
        return out
    hit, bad = [], []

    def take(x):
        if x['key'] not in [h['key'] for h in hit]:
            hit.append(x)
    if every:
        far, sure = next(((l, s) for k, _v, l, s in words if k == 'w' and l), ('', True))      # "xong hết a" = the rooms she covers
        mine, theirs = ([x for x in view if not x['done'] and bool(x['g']) == g] for g in (False, True))
        if not sure and mine and theirs:       # … or the polite "xong hết ạ" without accents → never guess
            return ('Xong hết phòng nào ạ?\n• Phòng của mình → nhắn: ' + ' '.join(x['c'] for x in mine)
                    + '\n• Phòng dọn giùm → nhắn: ' + ' '.join(x['c'] for x in theirs))
        if not sure and not theirs:
            far = ''
        hit = [x for x in view if not x['done'] and (x['g'] and x['c'].endswith(far) if far else not x['g'])]
    for n, letter, sure in asked:
        own = next((i for i in view if not i['g'] and i['c'] == str(n)), None)
        if letter:
            far = [i for i in view if i['c'] == f'{n}{letter}'] or [
                i for i in view if i['g'] and i['c'].endswith(letter) and i['label'].split()[-1] == str(n)]
            if not far and letter == 'a' and not any(g['who'] for g in scope):
                far = others(n)
            if not sure:                       # "1 a": 1a, or the polite "1 ạ"?
                if own and not own['done'] and any(not x['done'] for x in far) and not undo:
                    bad.append(f"Số {n} là phòng nào ạ? {own['label']} thì nhắn {n} · {far[0]['label']} (dọn giùm {far[0]['who']}) thì nhắn liền {n}{letter}.")
                    continue
                if own and (not own['done'] or undo or not far) or not far:
                    letter = ''
            if letter:
                if len(far) == 1:
                    take(far[0])
                elif far:
                    bad.append(f"{n}{letter} là phòng của ai ạ? " + ' · '.join(f"{x['label']} ({x['who']})" for x in far)
                               + f'. Nhắn "dọn giùm cô {far[0]["who"].split()[0]}" trước, rồi nhắn lại {n}{letter}.')
                elif f'{n}{letter}' in key_of:
                    bad.append(f"{n}{letter} là {room(key_of[f'{n}{letter}'])} — hôm nay phòng này không có trong danh sách dọn.")
                else:
                    bad.append(f'Hôm nay không có phòng dọn giùm số {n}{letter}.')
                continue
        x = own
        if not x and str(n) not in key_of:
            same = [i for i in view if i['label'].split()[-1] == str(n)]      # she typed the ROOM number (101)
            if len(same) > 1:
                bad.append(f"Phòng {n} có ở {', '.join(i['label'].rsplit(' ', 1)[0] for i in same)} — nhắn số thứ tự: "
                           + ' hoặc '.join(i['c'] for i in same))
                continue
            # the number a covered room had before Dec 28 (after her own ones) is still understood
            x = same[0] if same else next((i for i in view if i['g'] and i['n'] == n), None)
        if x:
            take(x)
        elif str(n) in key_of:
            far = next((i for i in view if i['g'] and not i['done'] and _re.match(r'\d+', i['c']).group() == str(n)), None)
            bad.append(f"Số {n} là {room(key_of[str(n)])} — hôm nay phòng này không có trong danh sách dọn."
                       + (f" Nếu xong {far['label']} (dọn giùm {far['who']}) thì nhắn {far['c']}." if far else ''))
        else:
            bad.append(f'Không có phòng số {n}.')
    by, at = _staff_name(chat), _vn_now().strftime('%H:%M')
    for x in hit:
        if undo:
            st['done'].pop(x['key'], None)
        else:
            st['done'][x['key']] = {'at': at, 'by': by}
    if hit:
        _zbot_put(_xdb, 'clean_state', st)
        _clean_tell_others(_xdb, today, me, chat, hit, undo, apts)
    left = [x for x in clean_view(_xdb, today, chat) if not x['done']]
    out = []
    if hit:
        out.append(('↩️ Đã bỏ dấu: ' if undo else '✅ Đã ghi dọn xong: ')
                   + ', '.join(x['label'] + (f" (giùm {x['who']})" if x['g'] and x['who'] else '') for x in hit) + '.')
    out += bad
    if left:
        out.append('Còn lại:\n' + clean_lines(left))
        if every and all(x['g'] for x in left):
            out.append(f"Phòng dọn giùm xong thì nhắn riêng: {left[0]['c']}, hoặc \"xong hết {left[0]['c'][-1]}\".")
    elif hit:
        out.append('🎉 Hôm nay đã dọn xong hết. Cảm ơn chị!')
    return '\n'.join(out)


def _clean_tell_others(_xdb, day, me, chat, hit, undo, apts):
    """Two cleaners have the same room on their list (one covers, or two cover together) → the other one is told at once
    that it is done, so nobody goes there twice."""
    off, who = staff_off_on(_xdb, day), _staff_name(chat)
    for cid, c in _staff_people(_xdb).items():
        if cid == me or cid in off or not c.get('on') or c == chat:
            continue
        codes = clean_codes(_xdb, day, c, apts)
        rows = [f"{codes[x['key']]}. {x['label']}" for x in hit if x['key'] in codes]
        if rows:
            _staff_say(cid, (f"↩️ {who} báo lại CHƯA dọn xong: " if undo else f"✅ {who} đã dọn xong: ") + ', '.join(rows)
                       + ('.' if undo else ' — không cần dọn nữa nhé.'), copy=False)


def clean_ask(_xdb, now):
    """12:30 "dọn tới đâu rồi", 13:00 and 13:30 reminders → each cleaner gets HER open rooms, the owner gets all of them.
    Each is sent once (claimed in moi_settings 'zbot_ask'), and only to someone who still has a room not marked cleaned."""
    hm = (now.hour, now.minute)
    slot = '1230' if (12, 30) <= hm < (12, 55) else '1300' if (13, 0) <= hm < (13, 25) else '1330' if (13, 30) <= hm < (14, 0) else None
    if not slot:
        return False
    got = _xdb.session.execute(text(
        "INSERT INTO moi_settings (key, value) VALUES ('zbot_ask', :d) ON CONFLICT (key) DO UPDATE "
        "SET value = EXCLUDED.value WHERE moi_settings.value < EXCLUDED.value RETURNING value"),
        {'d': f'{now.date().isoformat()}-{slot}'}).fetchone()
    _xdb.session.commit()
    if not got:
        return False
    day, rooms = now.date(), clean_rooms(_xdb, now.date())

    def make(c):
        side = clean_side(c)
        every = clean_view(_xdb, day, c, rooms) if side else clean_board(_xdb, day, rooms)
        left = [x for x in every if not x['done']]
        if not left:
            return ''
        lines = clean_lines(left) if side else clean_groups(left)
        if slot == '1230':
            return (f'🧹 12:30 — dọn tới đâu rồi ạ? Đã xong {len(every) - len(left)}/{len(every)} phòng.\nChưa báo xong:\n'
                    + lines + ('\n\n' + clean_hint(left) if side else ''))
        return (f'⏰ {slot[:2]}:{slot[2:]} — còn {len(left)} phòng chưa báo xong:\n' + lines
                + ('\n\nXong phòng nào nhắn số' + (f" (phòng dọn giùm nhớ kèm chữ, vd {next(x['c'] for x in left if x['g'])})" if any(x['g'] for x in left) else '') + ' giúp em. Chưa kịp phòng nào thì báo anh Lộc nhé.' if side else ''))
    return _clean_send(_xdb, day, make, lambda: f'⏰ {slot[:2]}:{slot[2:]} — bot đã nhắc các cô.\n' + clean_status(_xdb, day)) > 0


# ── Changes after the 8:00 message (owner, Nov 14: a Hàng Bạc guest leaving today asked for 2 more nights, the owner
#    extended the booking in the app, but the cleaner was never told the room no longer needs cleaning).
#    'clean_sent' = {day, keys}: the rooms the cleaners were told today. After every save in the app (_clean_after_save)
#    the live list is compared with it; a room gone (extended / cancelled / moved) or added → the cleaner of that side is told at once
#    with HER number, the owner gets one short line. Compare-and-swap on the row → several workers never send twice.
def clean_sent_save(_xdb, day, keys=None):
    if keys is None:
        keys = [x['key'] for x in clean_rooms(_xdb, day)[0]]
    _zbot_put(_xdb, 'clean_sent', {'day': day.isoformat(), 'keys': sorted(keys)})


def extra_told_save(_xdb, day, rows):
    """The big groups that were in the 8:00 message (extra_changes only tells what is new after it)."""
    cur = _zbot_get(_xdb, 'extra_told') or {}
    keys = set(cur.get('keys') or []) if cur.get('day') == day.isoformat() else set()      # the list sent again the same day
    _zbot_put(_xdb, 'extra_told', {'day': day.isoformat(), 'keys': sorted(keys | {_extra_key(x) for x in rows})})


def _clean_gone_why(_xdb, day, apt, no):
    """Why a room left today's list: the guest of that room now stays past today → 'khách ở thêm đến 16/11'."""
    r = _xdb.session.execute(text("""
        SELECT checkout_date FROM bookings WHERE actual_apartment = :a AND room_no = :n
          AND COALESCE(booking_status, '') NOT IN ('cancelled', 'deleted') AND COALESCE(checkin_status, '') <> 'cancelling'
          AND checkin_date <= :d AND checkout_date > :d ORDER BY checkout_date DESC LIMIT 1"""),
        {'a': str(apt), 'n': no, 'd': day}).fetchone()
    return f'khách ở thêm đến {r[0].day}/{r[0].month}' if r else 'khách hủy / đổi phòng'


def clean_changes(_xdb, now):
    """Tell the cleaners about rooms removed from / added to today's list since the 8:00 message. True = something sent."""
    day = now.date()
    raw = _xdb.session.execute(text("SELECT value FROM moi_settings WHERE key = 'clean_sent'")).scalar()
    try:
        sent = json.loads(raw) if raw else None
    except ValueError:
        sent = None
    if not sent or sent.get('day') != day.isoformat():
        return False                    # today's message not sent yet → it will carry the current list anyway
    got = clean_rooms(_xdb, day)
    items, _, apts = got
    now_keys, old = {x['key'] for x in items}, set(sent.get('keys') or [])
    gone, new = old - now_keys, now_keys - old
    if not gone and not new:
        return False
    nxt = json.dumps({'day': day.isoformat(), 'keys': sorted(now_keys)}, ensure_ascii=False)
    won = _xdb.session.execute(text("UPDATE moi_settings SET value = :n WHERE key = 'clean_sent' AND value = :o RETURNING key"),
                               {'n': nxt, 'o': raw}).fetchone()
    _xdb.session.commit()
    if not won:
        return False                    # another worker already told them
    st = got[1]
    by_key = {f"{a['id']}:{no}": (a, no) for a in apts for no in range(1, a['rooms'] + 1)}
    gone_rows = []
    for k in sorted(gone):
        if k in by_key and not st['done'].get(k):   # already cleaned → nothing to undo for her
            a, no = by_key[k]
            gone_rows.append({'key': k, 'apt': a['id'], 'label': clean_label(a, no), 'why': _clean_gone_why(_xdb, day, a['id'], no)})
    new_rows = [x for x in items if x['key'] in new]
    if not gone_rows and not new_rows:
        return False
    def make(c):
        if not clean_side(c):
            return ''
        code = clean_codes(_xdb, day, c, apts)
        lines = [f"❌ KHÔNG cần dọn nữa: {code[x['key']]}. {x['label']} — {x['why']}." for x in gone_rows if x['key'] in code]
        lines += [f"➕ THÊM phòng cần dọn: {code[x['key']]}. {x['label']} — xong nhắn số {code[x['key']]}."
                  for x in new_rows if x['key'] in code]
        if not lines:
            return ''
        left = [x for x in clean_view(_xdb, day, c, got) if not x['done']]
        return ('🔄 Đổi lịch dọn hôm nay:\n' + '\n'.join(lines)
                + ('\n\nCòn lại:\n' + clean_lines(left) if left else '\n\nHôm nay không còn phòng nào cần dọn.'))

    def note():
        return ('🔄 Đã báo các cô đổi lịch dọn:\n'
                + '\n'.join([f"❌ {x['label']} — {x['why']}" for x in gone_rows] + [f"➕ {x['label']}" for x in new_rows]))
    return _clean_send(_xdb, day, make, note) > 0


# owner, Nov 14: "bấm gia hạn thêm thì hệ thống cũng phải tự báo lại" — no timer: right after the owner saves a change
# to a booking (gia hạn / đổi ngày / đổi phòng / báo hủy / đã đến …) the list is compared and the cleaner is told.
CLEAN_WATCH_PATHS = {'/api/moi/stay', '/api/moi/room', '/api/moi/split', '/api/moi/dayuse', '/api/set_actual_apartment',
                     '/api/set_checkin_status', '/api/booking_from_photo/save', '/api/ext/booking/save'}


@app.after_request
def _clean_after_booking_change(resp):
    if request.method == 'POST' and resp.status_code < 400 and request.path in CLEAN_WATCH_PATHS:
        from core.models import db as _xdb
        try:
            clean_changes(_xdb, _vn_now())
            extra_changes(_xdb, _vn_now())      # 🛏 a big group placed / moved after 8:00
        except Exception as e:
            _xdb.session.rollback()
            print(f'⚠️ clean changes: {e}')
    return resp


def staff_leave_cover(_xdb, msg):
    """The owner's "cô Dung nghỉ mai, cô Hường dọn giùm / dọn thay" → (Hường, Dung, True) or None."""
    t = _fold(msg)
    v, off = _re.search(STAFF_HELP_VERB, t), _re.search(r'\bnghi\b', t)
    if not v or not off:
        return None
    a, _ = _staff_find(_xdb, t[:off.start()])
    b, _ = _staff_find(_xdb, t[off.end():v.start()]) if off.end() < v.start() else (None, None)
    return (b, a, True) if a and b and a != b else None


def staff_handle_text(_xdb, cid, chat, msg):
    """A message to the bot from a cleaner or the owner. Returns the reply text ('' = none)."""
    _staff_ensure(_xdb)
    role = chat.get('role') or ''
    t = _fold(msg).strip()
    today = _vn_now().date()
    if not t:
        return ''
    done = staff_clean_reply(_xdb, chat, msg)          # '1' / '1 3' / 'xong một' → room cleaned
    if done is not None:
        return done
    if role == 'owner':
        if _re.fullmatch(r'(duyet|ok|dong y|yes)[.! ]*', t) or _re.fullmatch(r'(khong|ko|k|tu choi|no)[.! ]*', t):
            ok = not _re.match(r'(khong|ko|k|tu choi|no)', t)
            rid = _xdb.session.execute(text("SELECT id FROM staff_log WHERE status = 'pending' ORDER BY id DESC LIMIT 1")).scalar()
            if not rid:
                return 'Không có yêu cầu nào đang chờ duyệt.'
            # one message asking for 3 days = 3 waiting rows → one "duyệt" answers them all
            rids = [x[0] for x in _xdb.session.execute(text(
                "SELECT a.id FROM staff_log a JOIN staff_log b ON b.id = :i AND a.chat_id = b.chat_id AND a.kind = b.kind "
                "WHERE a.id = b.id OR (a.kind = 'leave' AND a.status = 'pending' AND a.note = b.note AND a.note <> '') ORDER BY a.day"),
                {'i': rid}).fetchall()]
            rs = staff_decide_many(_xdb, rids, ok)
            who, r = _staff_name(_staff_chats(_xdb).get(rs[0]['chat_id'])), rs[0]
            return (f"{'✅ Đã duyệt' if ok else '❌ Đã từ chối'}: {who} — {'nghỉ' if r['kind'] == 'leave' else 'làm thêm'} "
                    + ', '.join(_staff_day_label(x['day']) for x in rs) + '.')
        cid2, c2 = _staff_find(_xdb, msg)
        days = staff_parse_days(msg, today)
        hp = staff_help_parse(_xdb, msg) or staff_leave_cover(_xdb, msg)
        if hp:                                 # 🤝 "mai cô Hường dọn giùm cô Dung" · "cô Dung nghỉ mai, cô Hường dọn giùm"
            helper, target, on = hp
            if _re.search(r'\bnghi\b', t):
                days = staff_leave_days(msg, today)
            ppl, ds, hold = _staff_people(_xdb), [d for d in (days or [today]) if d >= today], []
            if not ds or len(ds) > 14:
                return 'Chưa rõ ngày nào — ghi vd "mai cô Hường dọn giùm cô Dung".'
            leave = on and bool(_re.search(r'\bnghi\b', t))
            for d in ds:
                if leave and target not in staff_off_on(_xdb, d):     # first who covers, then the day off → only she is told
                    staff_help_set(_xdb, helper, target, d, True, tell=False)
                    staff_leave(_xdb, target, d, True, msg, hold)
                else:
                    staff_help_set(_xdb, helper, target, d, True, on)
            staff_decide_many(_xdb, hold, True)
            hn, tn, dl = _staff_name(ppl[helper]), _staff_name(ppl[target]), ', '.join(_staff_day_label(d) for d in ds)
            out = (f"✅ Đã ghi: {dl} — {tn} nghỉ, {hn} dọn giùm." if leave else f"🤝 Đã báo {hn} dọn giùm {tn}: {dl}." if on
                   else f"↩️ Đã báo {hn} không cần dọn giùm {tn} nữa: {dl}.")
            if not on and any(target in cover_map(_xdb, d).get(helper, []) for d in ds):
                out = f"ℹ️ {tn} nghỉ, {hn} ở gần nhất nên vẫn dọn giùm ({dl}). Muốn cô khác thì nhắn vd: \"{_staff_day_label(ds[0])} cô ... dọn giùm cô {tn.split()[-1]}\"."
            money = staff_parse_money(msg) if on else None
            if money:
                rid = _staff_add(_xdb, helper, 'extra', ds[0], 'approved', 'owner', rooms=staff_parse_rooms(msg), amount=money, note=msg)
                r = _staff_row(_xdb, rid)
                _staff_say(helper, f"🎁 Đã ghi {_staff_day_label(ds[0])}: {_staff_extra_text(r)}.")
                out += f" + {_staff_extra_text(r)}."
            return out
        if _re.search(r'\bnghi\b', t) and not _re.search(r'\bthem\b', t):
            if not cid2:
                return 'Chưa rõ cô nào — ghi tên, vd "cô Dung nghỉ mai".'
            days, hold = staff_leave_days(msg, today) or [today], []
            res = {d: staff_leave(_xdb, cid2, d, True, msg, hold) for d in days}
            staff_decide_many(_xdb, hold, True)
            new = [d for d in days if res[d] != 'done']
            old = [d for d in days if res[d] == 'done']
            out = []
            if new:
                out.append(f"✅ Đã ghi: {_staff_name(c2)} nghỉ {', '.join(_staff_day_label(d) for d in new)}.")
            if old:
                out.append(f"ℹ️ {', '.join(_staff_day_label(d) for d in old)} đã có trong sổ rồi — không ghi thêm.")
            return ' '.join(out)
        rooms, money = staff_parse_rooms(msg), staff_parse_money(msg)
        if cid2 and (rooms or money or _re.search(r'\b(them|don|boi duong)\b', t)):
            # owner's message with money = bồi dưỡng (owner, Nov 6) — days off are counted by themselves (−/+150k)
            d = (days or [today])[0]
            rid = _staff_add(_xdb, cid2, 'extra', d, 'approved', 'owner', rooms=rooms, amount=money, note=msg)
            r = _staff_row(_xdb, rid)
            _staff_say(cid2, f"🎁 Đã ghi {_staff_day_label(d)}: {_staff_extra_text(r)}.")
            return f"✅ Đã ghi: {_staff_name(c2)} {_staff_day_label(d)} — {_staff_extra_text(r)}."
        if _re.search(r'\b(nghi|them|don)\b', t):
            return 'Chưa hiểu — ghi rõ tên cô, vd "hôm nay cô Dung dọn 2 phòng thêm 150" hoặc "cô Hường nghỉ mai".'
        return ''
    if role != 'staff':
        return ''
    if _re.fullmatch(r'(huy|xoa)( .*)?', t):
        rid = _xdb.session.execute(text("SELECT id FROM staff_log WHERE chat_id = :c AND status = 'pending' AND source = 'bot' ORDER BY id DESC LIMIT 1"), {'c': cid}).scalar()
        if not rid:
            return 'Không có tin nào đang chờ để hủy.'
        _xdb.session.execute(text("UPDATE staff_log a SET status = 'deleted' FROM staff_log b WHERE b.id = :i AND (a.id = b.id OR (a.chat_id = b.chat_id "
                                  "AND a.kind = 'leave' AND b.kind = 'leave' AND a.status = 'pending' AND a.note = b.note AND a.note <> ''))"), {'i': rid}); _xdb.session.commit()
        return '🗑 Đã hủy tin vừa gửi.'
    if _re.search(r'\b(xem thang|tong ket|thang nay)\b', t):
        ym = today.strftime('%Y-%m')
        p = next((x for x in staff_month(_xdb, ym) if x['id'] == cid), None)
        return staff_month_text(p, ym) if p else 'Chưa có gì trong tháng này.'
    days = staff_parse_days(msg, today)
    hp = None if _re.search(r'\bnghi\b', t) else staff_help_parse(_xdb, msg, cid)
    if hp:                                     # 🤝 "em dọn giùm cô Dung" → she may answer that side's rooms with 1a, 3a…
        helper, target, on = hp
        ds = [d for d in (days or [today]) if d >= today][:14]
        ppl = _staff_people(_xdb)
        for d in ds:
            staff_help_set(_xdb, helper, target, d, False, on, tell=helper != cid)
        if ds:
            dl, tn = ', '.join(_staff_day_label(d) for d in ds), _staff_name(ppl[target])
            if helper != cid:
                return f"🤝 Đã báo {_staff_name(ppl[helper])}: {dl}."
            out = staff_cover_text(_xdb, ds[0], ppl[cid], f"🤝 Đã ghi: {dl} dọn giùm {tn}.") if on else f"↩️ Đã bỏ: {dl} không dọn giùm {tn} nữa."
            if on and (staff_parse_rooms(msg) or staff_parse_money(msg)):     # with a count / money = also an extra job, as before
                rid = _staff_add(_xdb, cid, 'extra', ds[0], 'pending', 'bot', rooms=staff_parse_rooms(msg), amount=staff_parse_money(msg), note=msg)
                out += f"\n\n📝 Làm thêm: {_staff_extra_text(_staff_row(_xdb, rid))} — chờ duyệt."
            return out
    if _re.search(r'\bnghi\b', t) and not _re.search(r'\blam them\b', t):
        days = staff_leave_days(msg, today)
        if not days:
            return 'Em nghỉ ngày nào ạ? Nhắn vd "nghỉ mai", "nghỉ thứ 7" hoặc "nghỉ 10/11".'
        if len(days) > 14:
            return 'Nhiều ngày quá — nhắn từng đợt ngắn hơn ạ.'
        res = {d: staff_leave(_xdb, cid, d, False, msg) for d in days}
        lab = lambda ks: ', '.join(_staff_day_label(d) for d in days if res[d] in ks)
        out = []
        if lab(('new',)):
            out.append(f"📝 Đã gửi xin nghỉ {lab(('new',))} — chờ duyệt. Nhắn \"hủy\" nếu nhầm.")
        if lab(('waiting',)):
            out.append(f"⏳ Nghỉ {lab(('waiting',))} đã gửi rồi, đang chờ duyệt.")
        if lab(('done',)):
            out.append(f"✅ Nghỉ {lab(('done',))} đã được duyệt rồi ạ.")
        n = staff_leave_count(msg)
        if n and n != len(days):
            out.append(f"⚠️ Tin ghi {n} ngày nhưng bot chỉ hiểu {len(days)} ngày — nhắn lại đủ ngày giúp em, vd \"nghỉ 1/1, 2/1, 3/1\".")
        return '\n'.join(out)
    if _re.search(r'\b(lam them|them)\b', t) or staff_parse_rooms(msg):
        d = (days or [today])[0]
        rooms, money = staff_parse_rooms(msg), staff_parse_money(msg)
        rid = _staff_add(_xdb, cid, 'extra', d, 'pending', 'bot', rooms=rooms, amount=money, note=msg)
        r = _staff_row(_xdb, rid)
        return f"📝 Đã ghi làm thêm {_staff_day_label(d)}: {_staff_extra_text(r)} — chờ duyệt."
    if _re.fullmatch(r'(ok|oke|okay|vang|da|nhan|da nhan|ok a|vang a|da a)[.! a]*', t):
        return ''
    if _re.fullmatch(r'(cho em |xem )?(help|huong dan|giup|cach nhan|cu phap|\?)( don gium| nhan tin| su dung)?[.! ?a]*', t):
        far = [x['c'] for x in clean_view(_xdb, today, chat) if x['g']]
        return '📖 ' + STAFF_HELP + '\n\n' + clean_guide(far)
    return STAFF_ACK        # owner, Nov 12: no long "Bot chưa hiểu" menu — her words go to the owner as they are


@app.route('/api/moi/staff', methods=['GET', 'POST'])
def moi_staff():
    """👥 Nhân viên sheet in /moi: waiting requests, who is off today, month list; actions: decide, add (leave/extra),
    delete, role (staff/owner/''), send the month summary."""
    from core.models import db as _xdb
    _moi_ensure(); _staff_ensure(_xdb)
    today = _vn_now().date()
    if request.method == 'POST':
        d = request.get_json(silent=True) or {}
        act = d.get('action')
        if act == 'decide':
            if not staff_decide(_xdb, int(d.get('id') or 0), bool(d.get('ok'))):
                return jsonify({'success': False, 'error': 'Yêu cầu này đã được xử lý'})
        elif act == 'add':
            cid = d.get('chat_id')
            if cid not in _staff_people(_xdb):
                return jsonify({'success': False, 'error': 'Chọn cô'})
            try:
                day = date.fromisoformat(d.get('day') or today.isoformat())
            except ValueError:
                return jsonify({'success': False, 'error': 'Ngày không đúng'})
            if d.get('kind') == 'leave':
                staff_leave(_xdb, cid, day, True, d.get('note') or '')
            else:
                rooms = int(d['rooms']) if str(d.get('rooms') or '').isdigit() else None
                amount = int(d['amount']) if str(d.get('amount') or '').isdigit() else None
                if not amount:
                    return jsonify({'success': False, 'error': 'Nhập số tiền'})
                note = (d.get('note') or '').strip()
                fine = d.get('kind') == 'fine'          # ➖ Trừ tiền (owner, Nov 11): same form, subtracted in the month
                _staff_add(_xdb, cid, 'fine' if fine else 'extra', day, 'approved', 'app', rooms=None if fine else rooms,
                           amount=amount, note=note)
                if d.get('tell', True):
                    _staff_say(cid, (f"➖ Trừ tiền {_staff_vnd(amount)}" if fine else f"🎁 Bồi dưỡng {_staff_vnd(amount)}")
                               + (f" — {note}" if note else '') + f" ({_staff_day_label(day)})." + ('' if fine else ' Cảm ơn chị!'))
        elif act == 'delete':
            r = _staff_row(_xdb, int(d.get('id') or 0))
            back = r and r['kind'] == 'leave' and r['status'] == 'approved' and r['day'] >= today
            before = {r['day']: cover_map(_xdb, r['day'])} if back else {}
            _xdb.session.execute(text("UPDATE staff_log SET status = 'deleted' WHERE id = :i"), {'i': int(d.get('id') or 0)})
            _xdb.session.commit()
            if r and r['status'] == 'approved':      # she was told → take it back (owner, Nov 11: "bấm nhầm người")
                _staff_say(r['chat_id'], staff_recall_text(r))
                if back:                             # the one who was to cover is told she need not
                    _xdb.session.execute(text("UPDATE staff_log SET status = 'deleted' WHERE kind = 'help' AND status = 'approved' AND note = :t AND day = :d"),
                                         {'t': r['chat_id'], 'd': r['day']})
                    _xdb.session.commit()
                    cover_tell(_xdb, before)
        elif act == 'role':
            chats = _staff_chats(_xdb)
            if d.get('id') in chats and d.get('role') in ('staff', 'owner', ''):
                chats[d['id']]['role'] = d['role']
                _zbot_put(_xdb, 'zbot_chats', chats)
        elif act == 'apts':
            # owner Dec 19 (cô Tuyết for Hàng Muối, "không có nút thêm ở đâu cả"): the apartments a cleaner looks after,
            # chosen in the app — chat['apts'] overrides CLEAN_SIDES (by first name); [] = back to the name rule
            chats = _staff_chats(_xdb)
            if d.get('id') in chats:
                ids = {a['id'] for a in _moi_apartments(_xdb)}
                v = [int(x) for x in (d.get('apts') or []) if str(x).isdigit() and int(x) in ids]
                if v:
                    chats[d['id']]['apts'] = v
                else:
                    chats[d['id']].pop('apts', None)
                _zbot_put(_xdb, 'zbot_chats', chats)
        elif act == 'rename':
            chats = _staff_chats(_xdb)
            nm = ' '.join(str(d.get('name') or '').split())[:40]
            if d.get('id') in chats and nm:
                chats[d['id']]['name'] = nm
                _zbot_put(_xdb, 'zbot_chats', chats)
        elif act == 'price':
            _zbot_put(_xdb, 'staff_room_price', max(0, int(d.get('price') or 0)))
        elif act == 'summary':
            ym = d.get('month') or today.strftime('%Y-%m')
            n = 0
            for p in staff_month(_xdb, ym):
                _staff_say(p['id'], staff_month_text(p, ym)); n += 1
            if not n:
                return jsonify({'success': False, 'error': 'Chưa có cô nào'})
        else:
            return jsonify({'success': False, 'error': 'Không rõ thao tác'}), 400
    ym = request.args.get('month') or (request.get_json(silent=True) or {}).get('month') or today.strftime('%Y-%m')
    people = _staff_people(_xdb)
    pend = _xdb.session.execute(text(
        "SELECT id, chat_id, kind, day, rooms, amount, note FROM staff_log WHERE status = 'pending' ORDER BY day, id")).mappings().fetchall()
    off = staff_off_on(_xdb, today)
    return jsonify({'success': True, 'month': ym, 'today': today.isoformat(),
                    'staff': [{'id': k, 'name': _staff_name(c)} for k, c in people.items()],
                    'chats': [{'id': k, 'name': c.get('name') or '', 'role': c.get('role') or '', 'apts': clean_side(c),
                               'seen': c.get('seen') or ''} for k, c in _staff_chats(_xdb).items()],
                    'bot_name': staff_bot_name(_xdb), 'wrong_bot': staff_wrong_bot(_xdb),
                    'apartments': [{'id': a['id'], 'abbr': a.get('short') or a.get('name') or str(a['id'])} for a in _moi_apartments(_xdb)],
                    'off_today': [_staff_name(people.get(o)) for o in off if o in people],
                    'off_by': ' + '.join(dict.fromkeys(_staff_name(people[k]) for k, v in cover_map(_xdb, today).items() if set(v) & off)) if off else '',
                    'pending': [{'id': r['id'], 'who': _staff_name(people.get(r['chat_id'])), 'kind': r['kind'],
                                 'label': _staff_day_label(r['day']), 'rooms': r['rooms'], 'amount': r['amount'],
                                 'note': r['note']} for r in pend],
                    'people': staff_month(_xdb, ym), 'price': _zbot_get(_xdb, 'staff_room_price', 0) or 0})


def staff_copy_owner(_xdb, chat, text_, reply, tail=''):
    """Copy of a cleaner's message to the bot + the bot's answer → the owner(s)."""
    who, said = _staff_name(chat).split()[0], ' '.join((text_ or '').split())
    head = (reply or '').split('\n')[0]
    if head.startswith(('✅ Đã ghi dọn xong', '↩️ Đã bỏ dấu')):      # a room report → one short status, room NAMES
        msg = (head.replace('Đã ghi dọn xong', f'{who} báo xong').replace('Đã bỏ dấu', f'{who} bỏ dấu')
               + '\n' + clean_status(_xdb, _vn_now().date()))
    else:
        msg = f"💬 {who}: {said}"
        if reply and reply != STAFF_ACK:
            msg += f"\n🤖 Bot: {reply}"
    _staff_tell_owners(_xdb, msg + tail)
