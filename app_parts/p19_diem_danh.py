# p19_diem_danh — 📋 Điểm danh lớp học (owner, Dec 5 2026: "file điểm danh [Google Sheet 'Class Attendance_Cô Linh'] quá
# nhiều bước và cồng kềnh … làm 1 trang riêng ngoại lệ thêm vào web … link hoàn toàn riêng, lưu trữ dữ liệu để bạn gái tôi
# điểm danh nhanh hơn, gọn hơn, chi tiết hơn, bao quát hơn, chuyên nghiệp hơn").
#  · NOT part of the hotel app: own tables (dd_*), own page /diem-danh/<secret>, nothing of the hotel is read or shown.
#    The web has no login → the secret link IS the key (moi_settings 'dd_token'); "Đổi link" makes a new one.
#  · Same legend as her sheet: P = Có mặt · L = Đi muộn · A = Vắng · C = Hủy (a cancelled lesson = dd_sessions.state 'huy').
#  · A lesson (dd_sessions, one per class + day) is 'ok' (taught) or 'huy' (cancelled) and has a note (what was taught…).
#    A mark creates the 'ok' lesson; clearing the last mark of a lesson without a note removes it again.
#  · Excel export = the layout of her old sheet (+ totals, a summary sheet and a lesson log) for the language centre.
#  · Dec 5 (owner: "thêm 01 file riêng khác … cho những giáo viên dạy ngoài mà không để link kia biết được và xem được"):
#    SỔ (dd_books) — each book has its own secret link, classes, students, marks and teacher name; a link only ever
#    reads / writes the classes of ITS book (every write checks the class belongs to it). The owner lists / creates books
#    and their links at /so-diem-danh (behind the web's PIN lock, p20). Classes may name their own teacher (outside teachers).
import io
import secrets
from flask import Response
from datetime import date as _date

DD_READY = False
DD_MARKS = ('P', 'L', 'A')


def _dd_ensure(_xdb):
    global DD_READY
    if DD_READY:
        return
    for sql in (
        """CREATE TABLE IF NOT EXISTS dd_classes (id SERIAL PRIMARY KEY, name VARCHAR(80) NOT NULL,
           course VARCHAR(40) NOT NULL DEFAULT 'PTE', days VARCHAR(20) NOT NULL DEFAULT '', time_text VARCHAR(40) NOT NULL DEFAULT '',
           sort INTEGER NOT NULL DEFAULT 0, archived BOOLEAN NOT NULL DEFAULT FALSE, created_at TIMESTAMP DEFAULT NOW())""",
        """CREATE TABLE IF NOT EXISTS dd_students (id SERIAL PRIMARY KEY, class_id INTEGER NOT NULL, name VARCHAR(120) NOT NULL,
           note VARCHAR(200) NOT NULL DEFAULT '', sort INTEGER NOT NULL DEFAULT 0, archived BOOLEAN NOT NULL DEFAULT FALSE,
           created_at TIMESTAMP DEFAULT NOW())""",
        """CREATE TABLE IF NOT EXISTS dd_sessions (class_id INTEGER NOT NULL, day DATE NOT NULL,
           state VARCHAR(4) NOT NULL DEFAULT 'ok', note TEXT NOT NULL DEFAULT '', updated_at TIMESTAMP DEFAULT NOW(),
           PRIMARY KEY (class_id, day))""",
        """CREATE TABLE IF NOT EXISTS dd_marks (student_id INTEGER NOT NULL, day DATE NOT NULL, class_id INTEGER NOT NULL,
           v CHAR(1) NOT NULL, updated_at TIMESTAMP DEFAULT NOW(), PRIMARY KEY (student_id, day))""",
        """CREATE TABLE IF NOT EXISTS dd_books (id SERIAL PRIMARY KEY, name VARCHAR(80) NOT NULL,
           teacher VARCHAR(60) NOT NULL DEFAULT '', token VARCHAR(40) NOT NULL UNIQUE, archived BOOLEAN NOT NULL DEFAULT FALSE,
           created_at TIMESTAMP DEFAULT NOW())""",
        "ALTER TABLE dd_classes ADD COLUMN IF NOT EXISTS book_id INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE dd_classes ADD COLUMN IF NOT EXISTS teacher VARCHAR(60) NOT NULL DEFAULT ''",
    ):
        _xdb.session.execute(text(sql))
    _xdb.session.commit()
    # the first book = the one link of Dec 5 morning (moi_settings dd_token) → same link keeps working, its classes move in
    old = str(_zbot_get(_xdb, 'dd_token') or '')
    if old:
        teacher = (_zbot_get(_xdb, 'dd_settings') or {}).get('teacher') or 'Cô Linh'
        _xdb.session.execute(text("INSERT INTO dd_books (name, teacher, token) VALUES (:n, :t, :k) ON CONFLICT (token) DO NOTHING"),
                             {'n': teacher, 't': teacher, 'k': old})
        _xdb.session.execute(text("UPDATE dd_classes SET book_id = (SELECT id FROM dd_books WHERE token = :k) WHERE book_id = 0"),
                             {'k': old})
        _xdb.session.commit()
    DD_READY = True


def _dd_book_new(_xdb, name, teacher=''):
    """A new book with its own secret link → (id, token)."""
    _dd_ensure(_xdb)
    tok = secrets.token_urlsafe(12)
    bid = _xdb.session.execute(text("INSERT INTO dd_books (name, teacher, token) VALUES (:n, :t, :k) RETURNING id"),
                               {'n': (str(name or '').strip() or 'Sổ điểm danh')[:80], 't': str(teacher or '').strip()[:60],
                                'k': tok}).scalar()
    _xdb.session.commit()
    return bid, tok


def _dd_book(_xdb, tok):
    """The book of this secret link, or None."""
    tok = str(tok or '')
    if not tok or len(tok) > 40:
        return None
    r = _xdb.session.execute(text("SELECT id, name, teacher, token FROM dd_books WHERE token = :k AND NOT archived"),
                             {'k': tok}).fetchone()
    if not r or not secrets.compare_digest(r[3], tok):
        return None
    return {'id': r[0], 'name': r[1], 'teacher': r[2], 'token': r[3]}


def _dd_req():
    """(db, body, book, error response) — every API call carries its book's secret as `t` (JSON body or query)."""
    from core.models import db as _xdb
    d = request.get_json(silent=True) or {}
    _dd_ensure(_xdb)
    B = _dd_book(_xdb, d.get('t') or request.args.get('t'))
    if not B:
        return _xdb, d, None, (jsonify({'success': False, 'error': 'Link không còn dùng được'}), 404)
    return _xdb, d, B, None


def _dd_own(_xdb, B, cid):
    """True when the class belongs to this link's book — a link never touches another book's classes."""
    return bool(cid) and bool(_xdb.session.execute(text("SELECT 1 FROM dd_classes WHERE id = :c AND book_id = :b"),
                                                  {'c': int(cid), 'b': B['id']}).fetchone())


DD_NOT_MINE = ({'success': False, 'error': 'Không thấy lớp này'}, 400)


def _dd_day(v):
    try:
        return _date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def _dd_month(v):
    """'YYYY-MM' → (first day, first day of next month); default = this month in Vietnam."""
    try:
        y, m = (int(x) for x in str(v).split('-')[:2])
        first = _date(y, m, 1)
    except (ValueError, TypeError):
        n = _vn_now().date()
        first = _date(n.year, n.month, 1)
    nxt = _date(first.year + (first.month == 12), first.month % 12 + 1, 1)
    return first, nxt


def _dd_settings(B):
    return {'teacher': B['teacher'] or 'Giáo viên', 'title': B['name']}


def _dd_classes(_xdb, B):
    p = {'b': B['id']}
    cls = [{'id': r[0], 'name': r[1], 'course': r[2], 'days': [int(x) for x in (r[3] or '').split(',') if x.strip().isdigit()],
            'time': r[4], 'sort': r[5], 'archived': bool(r[6]), 'teacher': r[7] or '', 'students': []}
           for r in _xdb.session.execute(text(
               "SELECT id, name, course, days, time_text, sort, archived, teacher FROM dd_classes WHERE book_id = :b "
               "ORDER BY archived, sort, id"), p)]
    by = {c['id']: c for c in cls}
    tot = {}
    for sid, v, n in _xdb.session.execute(text(
            "SELECT m.student_id, m.v, COUNT(*) FROM dd_marks m JOIN dd_classes c ON c.id = m.class_id "
            "WHERE c.book_id = :b GROUP BY 1, 2"), p):
        tot.setdefault(sid, {'P': 0, 'L': 0, 'A': 0})[v] = n
    for r in _xdb.session.execute(text(
            "SELECT s.id, s.class_id, s.name, s.note, s.sort, s.archived FROM dd_students s JOIN dd_classes c ON c.id = s.class_id "
            "WHERE c.book_id = :b ORDER BY s.archived, s.sort, s.id"), p):
        if r[1] in by:
            by[r[1]]['students'].append({'id': r[0], 'name': r[2], 'note': r[3], 'sort': r[4], 'archived': bool(r[5]),
                                         'all': tot.get(r[0], {'P': 0, 'L': 0, 'A': 0})})
    return cls


def _dd_month_rows(_xdb, B, first, nxt):
    p = {'a': first, 'b': nxt, 'k': B['id']}
    sess = [{'c': r[0], 'd': r[1].isoformat(), 'state': r[2], 'note': r[3]} for r in _xdb.session.execute(text(
        "SELECT s.class_id, s.day, s.state, s.note FROM dd_sessions s JOIN dd_classes c ON c.id = s.class_id "
        "WHERE c.book_id = :k AND s.day >= :a AND s.day < :b ORDER BY s.day"), p)]
    marks = [{'c': r[0], 's': r[1], 'd': r[2].isoformat(), 'v': r[3]} for r in _xdb.session.execute(text(
        "SELECT m.class_id, m.student_id, m.day, m.v FROM dd_marks m JOIN dd_classes c ON c.id = m.class_id "
        "WHERE c.book_id = :k AND m.day >= :a AND m.day < :b"), p)]
    return sess, marks


# ── page ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
@app.route('/diem-danh/<tok>')
def dd_page(tok):
    from core.models import db as _xdb
    _dd_ensure(_xdb)
    B = _dd_book(_xdb, tok)
    if not B:
        return 'Link điểm danh này không còn dùng được — xin link mới.', 404
    return render_template('diem_danh.html', tok=tok, title=B['name'])


_DD_ICON = None


@app.route('/dd-icon.png')
def dd_icon():
    """Home-screen icon (iPhone 'Thêm vào MH chính'): a white tick on a dark square, drawn once."""
    global _DD_ICON
    if _DD_ICON is None:
        from PIL import Image, ImageDraw
        im = Image.new('RGB', (180, 180), '#15803d')
        dr = ImageDraw.Draw(im)
        dr.rounded_rectangle((40, 34, 140, 146), radius=12, outline='white', width=9)
        dr.rectangle((70, 26, 110, 44), fill='white')
        dr.line((62, 92, 84, 114, 120, 72), fill='white', width=12, joint='curve')
        buf = io.BytesIO()
        im.save(buf, 'PNG')
        _DD_ICON = buf.getvalue()
    return Response(_DD_ICON, mimetype='image/png', headers={'Cache-Control': 'public, max-age=86400'})


# ── read ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
@app.route('/api/dd/data')
def dd_data():
    """?m=YYYY-MM → classes (with students and all-time totals) + the month's lessons and marks."""
    _xdb, _d, B, err = _dd_req()
    if err:
        return err
    first, nxt = _dd_month(request.args.get('m'))
    sess, marks = _dd_month_rows(_xdb, B, first, nxt)
    return jsonify({'success': True, 'month': first.strftime('%Y-%m'), 'settings': _dd_settings(B),
                    'classes': _dd_classes(_xdb, B), 'sessions': sess, 'marks': marks})


# ── write ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _dd_tidy_session(_xdb, cid, day):
    """A lesson with no mark and no note left (marks cleared by mistake) is removed — classes with students only."""
    _xdb.session.execute(text("""
        DELETE FROM dd_sessions s WHERE s.class_id = :c AND s.day = :d AND s.state = 'ok' AND s.note = ''
          AND NOT EXISTS (SELECT 1 FROM dd_marks m WHERE m.class_id = :c AND m.day = :d)
          AND EXISTS (SELECT 1 FROM dd_students t WHERE t.class_id = :c)"""), {'c': cid, 'd': day})


@app.route('/api/dd/marks', methods=['POST'])
def dd_marks():
    """{c, d, items: [{s, v}]} — v = P / L / A, '' = clear. Marking makes the lesson 'ok' (a cancelled one too)."""
    _xdb, d, B, err = _dd_req()
    if err:
        return err
    day, cid = _dd_day(d.get('d')), int(d.get('c') or 0)
    items = [x for x in (d.get('items') or []) if isinstance(x, dict)][:200]
    if not day or not cid or not items:
        return jsonify({'success': False, 'error': 'Thiếu lớp / ngày'}), 400
    if not _dd_own(_xdb, B, cid):
        return jsonify(DD_NOT_MINE[0]), DD_NOT_MINE[1]
    own = {r[0] for r in _xdb.session.execute(text("SELECT id FROM dd_students WHERE class_id = :c"), {'c': cid})}
    put = False
    for it in items:
        sid, v = int(it.get('s') or 0), str(it.get('v') or '').upper()[:1]
        if sid not in own:
            continue
        if v in DD_MARKS:
            put = True
            _xdb.session.execute(text("""
                INSERT INTO dd_marks (student_id, day, class_id, v, updated_at) VALUES (:s, :d, :c, :v, NOW())
                ON CONFLICT (student_id, day) DO UPDATE SET v = EXCLUDED.v, class_id = EXCLUDED.class_id, updated_at = NOW()"""),
                {'s': sid, 'd': day, 'c': cid, 'v': v})
        else:
            _xdb.session.execute(text("DELETE FROM dd_marks WHERE student_id = :s AND day = :d"), {'s': sid, 'd': day})
    if put:
        _xdb.session.execute(text("""
            INSERT INTO dd_sessions (class_id, day, state, updated_at) VALUES (:c, :d, 'ok', NOW())
            ON CONFLICT (class_id, day) DO UPDATE SET state = 'ok', updated_at = NOW()"""), {'c': cid, 'd': day})
    else:
        _dd_tidy_session(_xdb, cid, day)
    _xdb.session.commit()
    return jsonify({'success': True})


@app.route('/api/dd/session', methods=['POST'])
def dd_session():
    """{c, d, state?: 'ok' | 'huy' | '' (remove), note?} — 'huy' (Hủy buổi) clears that day's marks of the class."""
    _xdb, d, B, err = _dd_req()
    if err:
        return err
    day, cid = _dd_day(d.get('d')), int(d.get('c') or 0)
    if not day or not cid:
        return jsonify({'success': False, 'error': 'Thiếu lớp / ngày'}), 400
    if not _dd_own(_xdb, B, cid):
        return jsonify(DD_NOT_MINE[0]), DD_NOT_MINE[1]
    p = {'c': cid, 'd': day}
    if 'state' in d:
        st = str(d.get('state') or '')
        if st in ('ok', 'huy'):
            _xdb.session.execute(text("""INSERT INTO dd_sessions (class_id, day, state, updated_at) VALUES (:c, :d, :s, NOW())
                ON CONFLICT (class_id, day) DO UPDATE SET state = EXCLUDED.state, updated_at = NOW()"""), {**p, 's': st})
            if st == 'huy':
                _xdb.session.execute(text("DELETE FROM dd_marks WHERE class_id = :c AND day = :d"), p)
        else:
            _xdb.session.execute(text("DELETE FROM dd_marks WHERE class_id = :c AND day = :d"), p)
            _xdb.session.execute(text("DELETE FROM dd_sessions WHERE class_id = :c AND day = :d"), p)
    if 'note' in d:
        note = str(d.get('note') or '').strip()[:2000]
        _xdb.session.execute(text("""INSERT INTO dd_sessions (class_id, day, state, note, updated_at) VALUES (:c, :d, 'ok', :n, NOW())
            ON CONFLICT (class_id, day) DO UPDATE SET note = EXCLUDED.note, updated_at = NOW()"""), {**p, 'n': note})
        if not note:
            _dd_tidy_session(_xdb, cid, day)
    _xdb.session.commit()
    return jsonify({'success': True})


def _dd_days_text(days):
    return ','.join(str(x) for x in sorted({int(x) for x in (days or []) if str(x).isdigit() and 0 <= int(x) <= 6}))


@app.route('/api/dd/class', methods=['POST'])
def dd_class():
    """Add / change a class: {id?, name, course, days: [0=Thứ 2 … 6=CN], time, archived?, delete?,
    students: [{id, name, archived}], add: ['tên', …]}."""
    _xdb, d, B, err = _dd_req()
    if err:
        return err
    cid = int(d.get('id') or 0)
    if cid and not _dd_own(_xdb, B, cid):
        return jsonify(DD_NOT_MINE[0]), DD_NOT_MINE[1]
    if cid and d.get('delete'):
        used = _xdb.session.execute(text("SELECT EXISTS (SELECT 1 FROM dd_sessions WHERE class_id = :c) "
                                         "OR EXISTS (SELECT 1 FROM dd_marks WHERE class_id = :c)"), {'c': cid}).scalar()
        if used:
            return jsonify({'success': False, 'error': 'Lớp đã có điểm danh — chọn "Kết thúc lớp" để cất đi'}), 400
        _xdb.session.execute(text("DELETE FROM dd_students WHERE class_id = :c"), {'c': cid})
        _xdb.session.execute(text("DELETE FROM dd_classes WHERE id = :c"), {'c': cid})
        _xdb.session.commit()
        return jsonify({'success': True, 'deleted': cid})
    name = str(d.get('name') or '').strip()[:80]
    if not name:
        return jsonify({'success': False, 'error': 'Chưa có tên lớp'}), 400
    vals = {'n': name, 'co': (str(d.get('course') or '').strip() or 'PTE')[:40], 'dy': _dd_days_text(d.get('days')),
            't': str(d.get('time') or '').strip()[:40], 'ar': bool(d.get('archived')),
            'gv': str(d.get('teacher') or '').strip()[:60], 'b': B['id']}
    if cid:
        _xdb.session.execute(text("UPDATE dd_classes SET name = :n, course = :co, days = :dy, time_text = :t, archived = :ar, "
                                  "teacher = :gv WHERE id = :c AND book_id = :b"), {**vals, 'c': cid})
    else:
        cid = _xdb.session.execute(text("""INSERT INTO dd_classes (name, course, days, time_text, archived, teacher, book_id, sort)
            VALUES (:n, :co, :dy, :t, :ar, :gv, :b, (SELECT COALESCE(MAX(sort), 0) + 1 FROM dd_classes WHERE book_id = :b))
            RETURNING id"""), vals).scalar()
    for s in (d.get('students') or []):
        if isinstance(s, dict) and int(s.get('id') or 0):
            sn = str(s.get('name') or '').strip()[:120]
            if sn:
                _xdb.session.execute(text("UPDATE dd_students SET name = :n, archived = :a WHERE id = :s AND class_id = :c"),
                                     {'n': sn, 'a': bool(s.get('archived')), 's': int(s['id']), 'c': cid})
    _dd_add_students(_xdb, cid, d.get('add'))
    _xdb.session.commit()
    return jsonify({'success': True, 'id': cid})


def _dd_add_students(_xdb, cid, names):
    """Add students at the end of the class; an archived ("Nghỉ") student of the same name comes back instead of a copy."""
    nxt = _xdb.session.execute(text("SELECT COALESCE(MAX(sort), 0) FROM dd_students WHERE class_id = :c"), {'c': cid}).scalar()
    out = []
    for n in (names or [])[:60]:
        n = re.sub(r'^\s*\d+[.)\-\s]+', '', str(n or '')).strip()[:120]       # "1. Kim Chi" → "Kim Chi"
        if not n:
            continue
        nxt += 1
        old = _xdb.session.execute(text("SELECT id FROM dd_students WHERE class_id = :c AND archived AND lower(name) = lower(:n) "
                                        "ORDER BY id LIMIT 1"), {'c': cid, 'n': n}).scalar()
        if old:
            _xdb.session.execute(text("UPDATE dd_students SET archived = FALSE, sort = :o WHERE id = :s"), {'o': nxt, 's': old})
            out.append((old, True))
        else:
            out.append((_xdb.session.execute(text("INSERT INTO dd_students (class_id, name, sort) VALUES (:c, :n, :o) RETURNING id"),
                                             {'c': cid, 'n': n, 'o': nxt}).scalar(), False))
    return out


@app.route('/api/dd/student', methods=['POST'])
def dd_student():
    """⚡ Quick add from a class card (owner Dec 5: "thêm học sinh mới … thao tác nhanh gọn nhất"): {c, add: ['tên', …]}
    → the students as the page shows them (with their all-time totals — a student who came back keeps the history)."""
    _xdb, d, B, err = _dd_req()
    if err:
        return err
    cid = int(d.get('c') or 0)
    if not _dd_own(_xdb, B, cid):
        return jsonify(DD_NOT_MINE[0]), DD_NOT_MINE[1]
    added = _dd_add_students(_xdb, cid, d.get('add'))
    if not added:
        return jsonify({'success': False, 'error': 'Chưa có tên học viên'}), 400
    _xdb.session.commit()
    back = {i for i, b in added if b}
    k = next(c for c in _dd_classes(_xdb, B) if c['id'] == cid)
    ids = [i for i, _b in added]
    return jsonify({'success': True, 'students': [{**s, 'back': s['id'] in back} for s in k['students'] if s['id'] in ids]})


@app.route('/api/dd/order', methods=['POST'])
def dd_order():
    """{ids: [class ids in the new order]} or {class: id, students: [student ids in order]}."""
    _xdb, d, B, err = _dd_req()
    if err:
        return err
    if d.get('class'):
        if not _dd_own(_xdb, B, d['class']):
            return jsonify(DD_NOT_MINE[0]), DD_NOT_MINE[1]
        for i, sid in enumerate(d.get('students') or [], 1):
            _xdb.session.execute(text("UPDATE dd_students SET sort = :o WHERE id = :s AND class_id = :c"),
                                 {'o': i, 's': int(sid), 'c': int(d['class'])})
    else:
        for i, cid in enumerate(d.get('ids') or [], 1):
            _xdb.session.execute(text("UPDATE dd_classes SET sort = :o WHERE id = :c AND book_id = :b"),
                                 {'o': i, 'c': int(cid), 'b': B['id']})
    _xdb.session.commit()
    return jsonify({'success': True})


@app.route('/api/dd/settings', methods=['POST'])
def dd_settings_save():
    """{teacher?, title?} · {new_link: true} → a new secret link (the old one stops working)."""
    _xdb, d, B, err = _dd_req()
    if err:
        return err
    if d.get('new_link'):
        tok = _dd_new_link(_xdb, B['id'])
        return jsonify({'success': True, 't': tok, 'url': request.host_url.rstrip('/') + f'/diem-danh/{tok}'})
    if str(d.get('teacher') or '').strip():
        _xdb.session.execute(text("UPDATE dd_books SET teacher = :t WHERE id = :b"),
                             {'t': str(d['teacher']).strip()[:60], 'b': B['id']})
    if str(d.get('title') or '').strip():
        _xdb.session.execute(text("UPDATE dd_books SET name = :t WHERE id = :b"), {'t': str(d['title']).strip()[:80], 'b': B['id']})
    _xdb.session.commit()
    return jsonify({'success': True, 'settings': _dd_settings(_dd_book(_xdb, B['token']))})


def _dd_new_link(_xdb, bid):
    tok = secrets.token_urlsafe(12)
    _xdb.session.execute(text("UPDATE dd_books SET token = :k WHERE id = :b"), {'k': tok, 'b': bid})
    _xdb.session.commit()
    return tok


# ── Excel (the layout of her old Google Sheet) ───────────────────────────────────────────────────────────────────────
DD_WD = ('Thứ 2', 'Thứ 3', 'Thứ 4', 'Thứ 5', 'Thứ 6', 'Thứ 7', 'CN')


def dd_excel_bytes(_xdb, B, first, nxt):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter as L
    st = _dd_settings(B)
    sess, marks = _dd_month_rows(_xdb, B, first, nxt)
    S = {(x['c'], x['d']): x for x in sess}
    M = {(x['s'], x['d']): x['v'] for x in marks}
    days = [first.fromordinal(o) for o in range(first.toordinal(), nxt.toordinal())]
    used = {x['c'] for x in sess}
    cls = [c for c in _dd_classes(_xdb, B) if not c['archived'] or c['id'] in used]
    courses = ', '.join(sorted({c['course'] for c in cls})) or 'PTE'
    fill = lambda h: PatternFill('solid', start_color=h, end_color=h)
    F = {'P': fill('D9EAD3'), 'L': fill('FFF2CC'), 'A': fill('F4CCCC'), 'C': fill('E0E0E0')}
    thin = Side(style='thin', color='999999')
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    mid = Alignment(horizontal='center', vertical='center')
    wb = Workbook()
    ws = wb.active
    ws.title = 'Điểm danh'
    d0, tcol = 4, 4 + len(days)                        # first day column (D), first total column
    ws.cell(1, 1, f'ĐIỂM DANH LỚP {courses.upper()} - Tháng {first.month}/{first.year}').font = Font(bold=True, size=14)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=tcol + 3)
    ws.cell(1, 1).alignment = mid
    ws.cell(3, 1, 'Giảng viên:').font = Font(bold=True)
    ws.cell(3, 3, st['teacher'])
    ws.cell(3, d0, 'Tháng/Năm:').font = Font(bold=True)
    ws.cell(3, d0 + 3, f'{first.month}/{first.year}')
    lg = ws.cell(3, d0 + 8, 'Quy ước: P = Có mặt | A = Vắng | L = Đi muộn | C = Hủy')
    lg.fill = fill('FFFF00')
    for col, h in ((1, 'Lớp'), (2, 'STT'), (3, 'Học viên')):
        c = ws.cell(5, col, h)
        c.font, c.fill, c.alignment, c.border = Font(bold=True, color='FFFFFF'), fill('6AA84F'), mid, box
    for i, dy in enumerate(days):
        a = ws.cell(4, d0 + i, DD_WD[dy.weekday()])
        a.alignment, a.font = mid, Font(size=9, bold=dy.weekday() == 6)
        b = ws.cell(5, d0 + i, dy.day)
        b.font, b.fill, b.alignment, b.border = Font(bold=True, color='FFFFFF'), fill('6AA84F'), mid, box
    for j, h in enumerate(('Có mặt', 'Muộn', 'Vắng', 'Tỉ lệ')):
        c = ws.cell(5, tcol + j, h)
        c.font, c.fill, c.alignment, c.border = Font(bold=True), fill('D9D9D9'), mid, box
    r = 6
    summary = []
    for c in cls:
        studs = [s for s in c['students'] if not s['archived']
                 or any((s['id'], dy.isoformat()) in M for dy in days)]
        taught = [dy for dy in days if S.get((c['id'], dy.isoformat()), {}).get('state') == 'ok']
        huy = [dy for dy in days if S.get((c['id'], dy.isoformat()), {}).get('state') == 'huy']
        rows = studs or [None]
        cp = cl = ca = 0
        for k, s in enumerate(rows):
            if k == 0:
                ws.cell(r, 1, c['name']).font = Font(bold=True)
            ws.cell(r, 2, k + 1 if s else '').alignment = mid
            ws.cell(r, 3, s['name'] if s else '(buổi học)')
            n = {'P': 0, 'L': 0, 'A': 0}
            for i, dy in enumerate(days):
                key = dy.isoformat()
                ses = S.get((c['id'], key), {})
                v = 'C' if ses.get('state') == 'huy' else (M.get((s['id'], key), '') if s else ('P' if ses.get('state') == 'ok' else ''))
                cell = ws.cell(r, d0 + i, v or None)
                cell.alignment, cell.border = mid, box
                if v:
                    cell.fill = F[v]
                if s and v in n:
                    n[v] += 1
            for col in (1, 2, 3):
                ws.cell(r, col).border = box
            if s:
                tot = n['P'] + n['L'] + n['A']
                for j, val in enumerate((n['P'], n['L'], n['A'], f"{round(100 * (n['P'] + n['L']) / tot)}%" if tot else '')):
                    cell = ws.cell(r, tcol + j, val)
                    cell.alignment, cell.border = mid, box
                cp, cl, ca = cp + n['P'], cl + n['L'], ca + n['A']
            r += 1
        for col in range(1, tcol + 4):                 # green line between classes, like the old sheet
            ws.cell(r, col).fill = fill('93C47D')
        ws.row_dimensions[r].height = 6
        r += 1
        tot = cp + cl + ca
        summary.append((c['name'], c['course'], c['teacher'] or st['teacher'], len(taught), len(huy), ', '.join(f'{x.day}/{x.month}' for x in taught),
                        f'{round(100 * (cp + cl) / tot)}%' if tot else '', ca, cl))
    ws.column_dimensions['A'].width, ws.column_dimensions['B'].width, ws.column_dimensions['C'].width = 13, 5, 24
    for i in range(len(days)):
        ws.column_dimensions[L(d0 + i)].width = 5.2
    for j in range(4):
        ws.column_dimensions[L(tcol + j)].width = 8
    ws.freeze_panes = ws.cell(6, d0)
    # sheet 2 — summary per class
    w2 = wb.create_sheet('Tổng kết')
    w2.append([f'TỔNG KẾT THÁNG {first.month}/{first.year} — {st["teacher"]}'])
    w2['A1'].font = Font(bold=True, size=13)
    w2.append([])
    w2.append(['Lớp', 'Khóa', 'Giáo viên', 'Buổi đã dạy', 'Buổi hủy', 'Ngày dạy', 'Tỉ lệ đi học', 'Lượt vắng', 'Lượt muộn'])
    for c in w2[3]:
        c.font, c.fill, c.border = Font(bold=True), fill('D9D9D9'), box
    for row in summary:
        w2.append(list(row))
    w2.append(['Tổng', '', '', sum(x[3] for x in summary), sum(x[4] for x in summary), '', '',
               sum(x[7] for x in summary), sum(x[8] for x in summary)])
    for c in w2[w2.max_row]:
        c.font = Font(bold=True)
    for col, w in zip('ABCDEFGHI', (16, 10, 14, 12, 10, 40, 12, 10, 10)):
        w2.column_dimensions[col].width = w
    # sheet 3 — lesson log (notes)
    w3 = wb.create_sheet('Nhật ký buổi học')
    w3.append(['Ngày', 'Thứ', 'Lớp', 'Trạng thái', 'Có mặt', 'Muộn', 'Vắng', 'Ghi chú'])
    for c in w3[1]:
        c.font, c.fill, c.border = Font(bold=True), fill('D9D9D9'), box
    names = {c['id']: c['name'] for c in cls}
    for x in sess:
        if x['c'] not in names:
            continue
        dy = _date.fromisoformat(x['d'])
        vs = [m['v'] for m in marks if m['c'] == x['c'] and m['d'] == x['d']]
        w3.append([dy.strftime('%d/%m/%Y'), DD_WD[dy.weekday()], names[x['c']], 'Hủy' if x['state'] == 'huy' else 'Đã dạy',
                   vs.count('P'), vs.count('L'), vs.count('A'), x['note']])
    for col, w in zip('ABCDEFGH', (12, 7, 14, 10, 8, 8, 8, 60)):
        w3.column_dimensions[col].width = w
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@app.route('/api/dd/excel')
def dd_excel():
    _xdb, _d, B, err = _dd_req()
    if err:
        return err
    first, nxt = _dd_month(request.args.get('m'))
    data = dd_excel_bytes(_xdb, B, first, nxt)
    return Response(data, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                    headers={'Content-Disposition': f'attachment; filename="Diem-danh-{first.strftime("%Y-%m")}.xlsx"'})


# ── 📚 Sổ điểm danh — the owner's list of books and their links (behind the web's PIN lock, p20) ─────────────────────
_DD_LABEL_TAIL = re.compile(r'^(PTE|GT|IELTS|TOEIC|VSTEP|KIDS|\d{1,3}\+?)$', re.I)


def _dd_split_label(line):
    """'Mr Nhựt 65+' → ('Mr Nhựt', '65+') · 'Phú PTE 42+' → ('Phú', 'PTE 42+') · 'Ms Dung GT' → ('Ms Dung', 'GT')."""
    words = re.sub(r'^\s*\d+[.)\-\s]+', '', str(line or '')).split()
    tail = []
    while len(words) > 1 and _DD_LABEL_TAIL.match(words[-1]):
        tail.insert(0, words.pop())
    return ' '.join(words), ' '.join(tail)


def dd_make_classes(_xdb, bid, lines, one_by_one=True, class_name=''):
    """Students typed one per line → one class each ('học 1 kèm 1', class = the line as typed, course = its tail)
    or all in one class."""
    lines = [l.strip() for l in (lines or []) if str(l or '').strip()][:60]
    made = []
    if one_by_one:
        for l in lines:
            who, course = _dd_split_label(l)
            cid = _xdb.session.execute(text("""INSERT INTO dd_classes (name, course, book_id, sort)
                VALUES (:n, :co, :b, (SELECT COALESCE(MAX(sort), 0) + 1 FROM dd_classes WHERE book_id = :b)) RETURNING id"""),
                {'n': re.sub(r'^\s*\d+[.)\-\s]+', '', l)[:80], 'co': course[:40] or '', 'b': bid}).scalar()
            _dd_add_students(_xdb, cid, [who])
            made.append(cid)
    elif lines:
        cid = _xdb.session.execute(text("""INSERT INTO dd_classes (name, course, book_id, sort)
            VALUES (:n, 'PTE', :b, (SELECT COALESCE(MAX(sort), 0) + 1 FROM dd_classes WHERE book_id = :b)) RETURNING id"""),
            {'n': (class_name or 'Lớp 1')[:80], 'b': bid}).scalar()
        _dd_add_students(_xdb, cid, lines)
        made.append(cid)
    _xdb.session.commit()
    return made


@app.route('/api/sodd', methods=['POST'])
def dd_books_api():
    """{action: list | create (name, teacher, students[], one_by_one) | rename (id, name, teacher) | newlink (id) |
    archive (id) | restore (id)}. Locked by the PIN (p20) on Railway — the links are only shown here."""
    from core.models import db as _xdb
    _moi_ensure()
    _dd_ensure(_xdb)
    d = request.get_json(silent=True) or {}
    act, bid = d.get('action'), int(d.get('id') or 0)
    if act == 'create':
        bid, _tok = _dd_book_new(_xdb, d.get('name'), d.get('teacher'))
        dd_make_classes(_xdb, bid, d.get('students') or [], bool(d.get('one_by_one', True)), d.get('class_name') or '')
    elif act == 'rename' and bid:
        _xdb.session.execute(text("UPDATE dd_books SET name = COALESCE(NULLIF(:n, ''), name), teacher = :t WHERE id = :b"),
                             {'n': str(d.get('name') or '').strip()[:80], 't': str(d.get('teacher') or '').strip()[:60], 'b': bid})
        _xdb.session.commit()
    elif act == 'newlink' and bid:
        _dd_new_link(_xdb, bid)
    elif act in ('archive', 'restore') and bid:
        _xdb.session.execute(text("UPDATE dd_books SET archived = :a WHERE id = :b"), {'a': act == 'archive', 'b': bid})
        _xdb.session.commit()
    host = request.host_url.rstrip('/')
    rows = _xdb.session.execute(text("""
        SELECT b.id, b.name, b.teacher, b.token, b.archived,
               (SELECT COUNT(*) FROM dd_classes c WHERE c.book_id = b.id AND NOT c.archived),
               (SELECT COUNT(*) FROM dd_students s JOIN dd_classes c ON c.id = s.class_id
                 WHERE c.book_id = b.id AND NOT s.archived AND NOT c.archived),
               (SELECT MAX(m.updated_at) FROM dd_marks m JOIN dd_classes c ON c.id = m.class_id WHERE c.book_id = b.id)
        FROM dd_books b ORDER BY b.archived, b.id""")).fetchall()
    return jsonify({'success': True, 'books': [
        {'id': r[0], 'name': r[1], 'teacher': r[2], 'url': f'{host}/diem-danh/{r[3]}', 'archived': bool(r[4]),
         'classes': r[5], 'students': r[6], 'last': (r[7] + timedelta(hours=7)).strftime('%H:%M %d/%m') if r[7] else ''}
        for r in rows]})


@app.route('/so-diem-danh')
def dd_books_page():
    return render_template('so_diem_danh.html')
