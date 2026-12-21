# -*- coding: utf-8 -*-
"""Công suất phòng, doanh thu và ước tính thuế hộ kinh doanh — chạy lại mỗi quý.

    python tools/cong_suat_doanh_thu.py                       # năm nay, tính đến hết đêm hôm qua
    python tools/cong_suat_doanh_thu.py --nam 2026 --den 2026-09-30
    python tools/cong_suat_doanh_thu.py --chi-phi 1500000000  # so sánh thêm cách nộp 15% trên lãi

CHỈ ĐỌC: kết nối Postgres ở chế độ read-only, không sửa gì trong app.
Kết quả: bao_cao/cong-suat-doanh-thu-<năm>.xlsx + .csv (git bỏ qua cả hai — có tên khách).

Giá trị mỗi booking lấy từ core.revenue.classify (đúng con số app đang hiện: đã thu → tiền thật thu, chưa thu → giá phòng),
chia đều cho từng đêm. Khác app đúng 1 chỗ: khách đến TRƯỚC khi app có nút "Xác nhận đến" (CONFIRM_SINCE) mà không ghi thu
thì vẫn tính là có ở (app coi là không đến) — các đêm đó vừa khít số phòng còn trống.
"""
import argparse
import csv
import os
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from core import revenue as R                                                          # noqa: E402

# ── Sửa ở đây khi có thay đổi ───────────────────────────────────────────────
SO_PHONG_DUNG = 18
# Ngày bắt đầu bán của từng căn (theo khách đầu tiên). None = có từ trước. Căn mới không ghi ở đây → lấy ngày tạo phòng trong app.
MO_BAN = {'1': None, '2': None, '506': date(2026, 3, 16), '877': date(2026, 8, 6), '878': date(2026, 12, 15)}
# Phòng đóng (sửa chữa…): (căn, số phòng bị đóng, từ ngày, đến hết ngày). App chưa có chỗ ghi, điền tay ở đây.
PHONG_DONG = []
CONFIRM_SINCE = date(2026, 3, 30)     # ngày đầu tiên app có trạng thái "Xác nhận đến"
CAN_TU = date(2026, 6, 1)             # từ đây mọi khách đều được xếp căn
PHONG_TU = date(2026, 10, 26)         # từ đây mọi khách đều có số phòng
TEN_CAN = {'1': '118 Hàng Bạc', '2': '18 Hàng Bè', '506': '25 Hội Vũ', '877': '19 Thọ Nhuộm', '878': '10 Hàng Muối'}
# Thuế
GTGT, TNCN, NGUONG, GIAM = 0.05, 0.02, 1_000_000_000, 0.30
TNCN_LAI, NGUONG_LAI, NGUONG_GIAM = 0.15, 3_000_000_000, 10_000_000_000


# ── Tính toán (hàm thuần, có test) ──────────────────────────────────────────
def gone(b):
    return ((b.get('booking_status') or '').strip().lower() in ('cancelled', 'deleted')
            or b.get('checkin_status') in ('cancelling', 'no_show'))


def judge(b, today):
    """(booking đã phân loại hoặc None, nhóm). Nhóm: 'da_thu' / 'chua_ghi_thu' / 'dau_nam' / 'sap_toi' / 'cho' / 'bo' / 'huy' / 'huy_co_tien'."""
    if gone(b):
        return None, 'huy_co_tien' if R._f(b.get('collected_amount')) > 0 else 'huy'
    x = R.classify(b, today)
    if x is None:
        if b['checkin_date'] < CONFIRM_SINCE:
            return R.classify(dict(b, checkin_status='confirmed'), today), 'dau_nam'
        return None, 'bo'
    return x, {'pending': 'cho', 'upcoming': 'sap_toi'}.get(x['state']) or ('da_thu' if x['paid'] else 'chua_ghi_thu')


def open_rooms(rooms, d, apt=None):
    """Số phòng bán được đêm d. rooms: [{'apt', 'created'}]"""
    n = 0
    for r in rooms:
        since = MO_BAN[r['apt']] if r['apt'] in MO_BAN else r['created']
        if (apt is None or r['apt'] == apt) and (since is None or since <= d):
            n += 1
    return n - sum(k for a, k, f, t in PHONG_DONG if (apt is None or a == apt) and f <= d <= t)


def days_between(a, b):
    return [a + timedelta(days=i) for i in range((b - a).days + 1)]


def data_gaps(created, first, last, least=4):
    """Những đợt ≥ `least` ngày liền không ai nhập booking nào vào app."""
    out, run = [], []
    for d in days_between(first, last) + [None]:
        if d is not None and d not in created:
            run.append(d)
            continue
        if len(run) >= least:
            out.append((run[0], run[-1]))
        run = []
    return out


def tax_by_quarter(rev):
    """rev: 4 doanh thu quý → [(GTGT, TNCN)] × 4. 1 tỷ được trừ dần từ đầu năm; cả năm ≤ 1 tỷ thì bằng 0."""
    total = sum(rev)
    if total <= NGUONG:
        return [(0.0, 0.0)] * 4
    cut = 1 - (GIAM if total <= NGUONG_GIAM else 0)
    out, before = [], 0.0
    for v in rev:
        over = max(before + v - NGUONG, 0) - max(before - NGUONG, 0)
        out.append((v * GTGT, over * TNCN * cut))
        before += v
    return out


def compute(bookings, rooms, year, cutoff, today):
    first, last = date(year, 1, 1), date(year, 12, 31)
    zero = lambda: {'dem': 0, 'tien': 0.0, 'chua_thu': 0.0, 'dau_nam': 0.0, 'dem_dau_nam': 0, 'hh': 0.0, 'phi_huy': 0.0}
    month, apt, room, booked = defaultdict(zero), defaultdict(zero), defaultdict(zero), defaultdict(int)
    night, groups = defaultdict(int), defaultdict(list)
    for b in bookings:
        x, g = judge(b, today)
        ci, co = b['checkin_date'], b.get('checkout_date') or b['checkin_date']
        if co > first and ci <= last:
            groups[g].append((b, x))
        if g == 'huy_co_tien' and first <= ci <= min(cutoff, last):         # hủy nhưng vẫn thu tiền → có doanh thu, không có đêm
            month[ci.month]['phi_huy'] += R._f(b['collected_amount'])
            month[ci.month]['tien'] += R._f(b['collected_amount'])
        if not x or g == 'cho':
            continue
        com = R._f(b.get('commission'))
        com = com / x['nights'] if com > 1 else 0                            # 0 / 1đ = app không có số hoa hồng
        for d in R._nights_of(x):
            if not first <= d <= last:
                continue
            if d > cutoff:
                booked[d] += 1
                continue
            night[d] += 1
            slots = [month[d.month]]
            if d >= CAN_TU:
                slots.append(apt[x['apartment_id'] or ''])
            if d >= PHONG_TU:
                slots.append(room[(x['apartment_id'], b.get('room_no'))])
            for s in slots:
                s['dem'] += 1
                s['tien'] += x['per_night']
                s['hh'] += com
                if g != 'da_thu':
                    s['chua_thu'] += x['per_night']
                if g == 'dau_nam':
                    s['dau_nam'] += x['per_night']
                    s['dem_dau_nam'] += 1
    end = min(cutoff, last)
    for m in range(1, 13):
        month[m]['co_the'] = sum(open_rooms(rooms, d) for d in days_between(first, end) if d.month == m)
    for a in {r['apt'] for r in rooms}:
        apt[a]['co_the'] = sum(open_rooms(rooms, d, a) for d in days_between(max(first, CAN_TU), end))
        n = sum(1 for r in rooms if r['apt'] == a)
        for no in range(1, n + 1):
            since = MO_BAN.get(a) or first
            room[(a, no)]['co_the'] = max((end - max(first, PHONG_TU, since)).days + 1, 0)
    return {'month': month, 'apt': apt, 'room': room, 'booked': booked, 'night': night, 'groups': groups}


def estimate_rest(res, rooms, year, cutoff):
    """Các đêm chưa tới: phòng bán được × công suất và giá TB của tháng hiện tại (tháng chưa tới → tháng gần nhất đã xong)."""
    out = {}
    for d in days_between(cutoff + timedelta(days=1), date(year, 12, 31)):
        m = d.month if res['month'][d.month]['dem'] else cutoff.month
        k = res['month'][m]
        if not k['co_the'] or not k['dem']:
            continue
        n = open_rooms(rooms, d) * min(k['dem'] / k['co_the'], 1)
        o = out.setdefault(d.month, {'dem': 0.0, 'tien': 0.0, 'co_the': 0})
        o['dem'] += n
        o['tien'] += n * (k['tien'] - k['phi_huy']) / k['dem']
        o['co_the'] += open_rooms(rooms, d)
    return out


def estimate_gap(bookings, res, rooms, year, cutoff, today, gap):
    """Nếu đợt không ai nhập booking thật ra vẫn có khách: công suất + giá của 30 ngày trước và 30 ngày sau. Trừ phần đã ghi."""
    a, b = gap
    near = [d for d in days_between(a - timedelta(days=30), b + timedelta(days=30)) if not a <= d <= b and d.year == year and d <= cutoff]
    cap = sum(open_rooms(rooms, d) for d in near)
    nights = sum(res['night'][d] for d in near)
    money, inside = 0.0, defaultdict(float)
    near = set(near)
    for bk in bookings:
        x, g = judge(bk, today)
        if x and g != 'cho':
            for d in R._nights_of(x):
                if d in near:
                    money += x['per_night']
                elif a <= d <= b:
                    inside[d] += x['per_night']
    out = {}
    for d in days_between(a, b):
        n = open_rooms(rooms, d) * nights / cap
        o = out.setdefault(d.month, {'dem': 0.0, 'tien': 0.0})
        o['dem'] += max(n - res['night'][d], 0)
        o['tien'] += max(n * money / nights - inside[d], 0)
    return out


def suspects(res):
    """Cùng tên khách, ngày chồng nhau, và cùng số tiền hoặc là dòng nhập lại từ ảnh → có thể tính 2 lần."""
    live = [(b, x) for g in ('da_thu', 'chua_ghi_thu', 'dau_nam') for b, x in res['groups'][g]]
    by = defaultdict(list)
    for b, x in live:
        by[(b.get('guest_name') or '').strip().lower()].append((b, x))
    out = []
    for rows in by.values():
        for i, (b, x) in enumerate(rows):
            for c, y in rows[i + 1:]:
                if b.get('room_no') and c.get('room_no') and b['room_no'] != c['room_no']:
                    continue            # hai phòng khác nhau của một khách
                if x['checkin'] < y['checkout'] and y['checkin'] < x['checkout'] and abs(x['value'] - y['value']) < 1000:
                    out.append((b, x, c['booking_id']))
    return out


# ── Đọc dữ liệu ─────────────────────────────────────────────────────────────
def load(year):
    import psycopg2
    from dotenv import dotenv_values
    url = os.environ.get('RAILWAY_DATABASE_URL') or dotenv_values(os.path.join(ROOT, '.env')).get('RAILWAY_DATABASE_URL')
    if not url:
        sys.exit('Thiếu RAILWAY_DATABASE_URL trong file .env')
    con = psycopg2.connect(url)
    con.set_session(readonly=True, autocommit=True)
    cur = con.cursor()

    def rows(sql, *a):
        cur.execute(sql, a)
        names = [c[0] for c in cur.description]
        return [dict(zip(names, r)) for r in cur.fetchall()]
    try:
        bookings = rows("""SELECT booking_id, guest_name, checkin_date, checkout_date, room_amount, collected_amount, commission,
                                  collector, booking_status, checkin_status, arrival_confirmed, actual_apartment, room_no,
                                  accommodation_name, taxi_amount, created_at::date AS created
                             FROM bookings WHERE checkout_date > %s AND checkin_date <= %s""", date(year, 1, 1), date(year, 12, 31))
        rooms = rows("""SELECT r.apartment_id::text AS apt, r.created_at::date AS created, a.apartment_name AS name
                          FROM rooms r JOIN apartments a USING (apartment_id)
                         WHERE r.is_active AND a.is_active ORDER BY r.apartment_id, r.room_id""")
        created = {r['d'] for r in rows('SELECT DISTINCT created_at::date AS d FROM bookings WHERE created_at IS NOT NULL')}
        names = {(str(r['apartment_id']), r['room_no']): r['name'] for r in rows('SELECT apartment_id, room_no, name FROM moi_room_names')}
    finally:
        con.close()
    return bookings, rooms, created, names


# ── Xuất Excel ──────────────────────────────────────────────────────────────
def write_xlsx(path, D):
    import xlsxwriter
    wb = xlsxwriter.Workbook(path)
    base = {'font_name': 'Arial', 'font_size': 11, 'valign': 'vcenter'}
    F = lambda **k: wb.add_format(dict(base, **k))
    H = F(bold=True, bg_color='#1F2937', font_color='white', align='center', text_wrap=True, border=1)
    T, B, W = F(bold=True, font_size=15), F(bold=True), F(text_wrap=True, valign='top')
    grey, warn = F(font_color='#6B7280', text_wrap=True, valign='top'), F(bg_color='#FEF3C7', text_wrap=True, valign='top')
    kinds = {'t': {}, 'n': {'num_format': '#,##0;(#,##0);-'}, 'p': {'num_format': '0.0%'}, 'd': {'num_format': 'dd/mm/yyyy', 'align': 'center'}}
    fm = {(k, s): F(border=1, border_color='#D1D5DB', **v, **{'': {}, 'b': {'bold': True, 'bg_color': '#F3F4F6'},
                                                             'i': {'italic': True, 'font_color': '#6B7280'}}[s])
          for k, v in kinds.items() for s in ('', 'b', 'i')}
    INP = F(bg_color='#FFFF00', font_color='#0000FF', num_format='#,##0', border=1, bold=True)
    RATE = F(font_color='#0000FF', num_format='0%', border=1)
    LIM = F(font_color='#0000FF', num_format='#,##0', border=1)

    def sheet(name, title, sub, widths, landscape=True):
        ws = wb.add_worksheet(name)
        ws.hide_gridlines(2)
        for i, w in enumerate(widths):
            ws.set_column(i, i, w)
        ws.write(0, 0, title, T)
        if len(widths) > 1:
            ws.merge_range(1, 0, 1, len(widths) - 1, sub, grey)
        else:
            ws.write(1, 0, sub, grey)
        ws.set_row(1, 34)
        ws.set_paper(9)
        ws.fit_to_pages(1, 0 if name == 'Cần kiểm tra' else 1)
        if landscape:
            ws.set_landscape()
        return ws

    def cell(ws, r, c, v, k='n', s=''):
        """v = value, or (formula, cached value)"""
        if isinstance(v, tuple):
            ws.write_formula(r, c, v[0], fm[(k, s)], v[1])
        elif v is None or v == '':
            ws.write_blank(r, c, None, fm[(k, s)])
        elif k == 'd':
            ws.write_datetime(r, c, datetime(v.year, v.month, v.day), fm[(k, s)])
        else:
            ws.write(r, c, v, fm[(k, s)])

    def perf_row(ws, r, label, v, s='', sums=None, extra=()):
        """label | đêm bán | có thể bán | công suất | ADR | doanh thu | extra… ; sums = các dòng (0-based) cộng lại"""
        n = r + 1
        vals = [v['dem'], v['co_the'], v['tien']] + [v[e] for e in extra]
        cols = [1, 2, 5] + list(range(6, 6 + len(extra)))
        cell(ws, r, 0, label, 't', s)
        for c, val in zip(cols, vals):
            L = chr(65 + c)
            cell(ws, r, c, ('=' + '+'.join(f'{L}{i + 1}' for i in sums), val) if sums else round(val, 0 if c > 2 else 1), 'n', s)
        cell(ws, r, 3, (f'=IF(C{n}>0,B{n}/C{n},0)', v['dem'] / v['co_the'] if v['co_the'] else 0), 'p', s)
        fee = v.get('phi_huy', 0)                                             # tiền khách hủy không tính vào giá TB / đêm
        minus = f'-J{n}' if 'phi_huy' in extra else f'-J{sums[0] + 1}' if fee else ''
        cell(ws, r, 4, (f'=IF(B{n}>0,(F{n}{minus})/B{n},0)', (v['tien'] - fee) / v['dem'] if v['dem'] else 0), 'n', s)

    M, year, cut = D['res']['month'], D['year'], D['cutoff']
    add = lambda rows, keys: {k: sum(x.get(k, 0) for x in rows) for k in keys}
    KEYS = ('dem', 'co_the', 'tien', 'chua_thu', 'dau_nam', 'hh', 'phi_huy')
    EX = ('chua_thu', 'dau_nam', 'hh', 'phi_huy')
    head = ['', 'Đêm đã bán', 'Đêm có thể bán', 'Công suất', 'Giá TB / đêm', 'Doanh thu (đ)', 'Trong đó: chưa ghi "đã thu"',
            'Trong đó: đầu năm, app chưa có nút xác nhận', 'Hoa hồng Booking (app có ghi)', 'Trong đó: khách hủy vẫn thu tiền']

    # 1. Tóm tắt (viết sau cùng, đặt đầu tiên)
    s0 = sheet('Tóm tắt', f'Công suất & doanh thu {year}', f'Tính đến hết đêm {cut:%d/%m/%Y}. Lập ngày {D["today"]:%d/%m/%Y}.', [46, 22, 60], False)

    # 2. Tháng + quý
    ws = sheet('Tháng & Quý', f'Theo tháng và quý {year}', f'Số THẬT đến hết đêm {cut:%d/%m/%Y}. Dòng chữ nghiêng là ƯỚC TÍNH.',
               [30, 12, 13, 11, 14, 18, 18, 20, 18, 18])
    r = 3
    for c, h in enumerate(head):
        ws.write(r, c, h or 'Tháng', H)
    ws.set_row(r, 62)
    top = r + 1
    for m in range(1, 13):
        r += 1
        perf_row(ws, r, f'Tháng {m}' + (f' (đến {cut.day}/{m})' if m == cut.month and (cut + timedelta(days=1)).month == m else ''), M[m], extra=EX)
    r += 1
    tot = add([M[m] for m in range(1, 13)], KEYS)
    perf_row(ws, r, f'TỔNG {year} (thật)', tot, 'b', list(range(top, top + 12)), EX)
    rt = r
    rest = D['rest']
    est_rows = []
    for m, o in sorted(rest.items()):
        r += 1
        perf_row(ws, r, f'Ước tính phần còn lại tháng {m}', dict(o), 'i')
        est_rows.append(r)
    yr = add([tot] + list(rest.values()), ('dem', 'co_the', 'tien', 'phi_huy'))
    if rest:
        r += 1
        perf_row(ws, r, f'ƯỚC TÍNH CẢ NĂM {year}', yr, 'b', [rt] + est_rows)
    ry = r
    r += 2
    for c, h in enumerate(head):
        ws.write(r, c, h or 'Quý', H)
    ws.set_row(r, 62)
    qrow, Q = [], []
    for q in range(4):
        r += 1
        v = add([M[m] for m in range(q * 3 + 1, q * 3 + 4)], KEYS)
        perf_row(ws, r, f'Quý {q + 1}' + (' (đến ' + f'{cut:%d/%m})' if q == (cut.month - 1) // 3 and cut < date(year, 12, 31) else ''), v, '',
                 [top + q * 3 + i for i in range(3)], EX)
        qrow.append(r)
        Q.append(v)
    ws.freeze_panes(4, 1)
    ch = wb.add_chart({'type': 'column'})
    ch.add_series({'name': 'Doanh thu', 'categories': ['Tháng & Quý', top, 0, top + 11, 0], 'values': ['Tháng & Quý', top, 5, top + 11, 5],
                   'fill': {'color': '#4B5563'}, 'gap': 60})
    ln = wb.add_chart({'type': 'line'})
    ln.add_series({'name': 'Công suất', 'categories': ['Tháng & Quý', top, 0, top + 11, 0], 'values': ['Tháng & Quý', top, 3, top + 11, 3],
                   'y2_axis': True, 'line': {'color': '#16A34A', 'width': 2.5}, 'marker': {'type': 'circle', 'fill': {'color': '#16A34A'}}})
    ch.combine(ln)
    ch.set_title({'name': 'Doanh thu (triệu đồng) và công suất theo tháng', 'name_font': {'size': 12}, 'overlay': False})
    ch.set_y_axis({'num_format': '#,##0,,', 'major_gridlines': {'visible': True, 'line': {'color': '#E5E7EB'}}})
    ln.set_y2_axis({'num_format': '0%', 'min': 0, 'max': 1})
    ch.set_x_axis({'num_font': {'rotation': -45}})
    ch.set_legend({'position': 'bottom'})
    ch.set_size({'width': 1000, 'height': 320})
    ws.insert_chart(r + 2, 0, ch)

    # 3. Căn & phòng
    ws = sheet('Căn & Phòng', f'Theo căn hộ và theo phòng {year}',
               f'App chỉ ghi khách ở căn nào từ {CAN_TU:%d/%m/%Y}, và ở phòng số mấy từ {PHONG_TU:%d/%m/%Y}. Trước đó không ghi nên không chia được.',
               [38, 12, 13, 11, 14, 18])
    r = 3
    for c, h in enumerate(head[:6]):
        ws.write(r, c, h or f'CĂN HỘ (từ {max(CAN_TU, date(year, 1, 1)):%d/%m} đến {cut:%d/%m})', H)
    ws.set_row(r, 34)
    A, rows = D['res']['apt'], []
    zero = {'dem': 0, 'tien': 0, 'co_the': 0}
    for a in D['apts']:
        r += 1
        op = MO_BAN.get(a)
        perf_row(ws, r, D['ten'](a) + (f' (mở {op:%d/%m})' if op and op > CAN_TU else ''), dict(zero, **A.get(a, {})))
        rows.append(r)
    other = add([dict(zero, **v) for a, v in A.items() if a not in D['apts']], ('dem', 'tien', 'co_the'))
    if other['dem']:
        r += 1
        cell(ws, r, 0, 'Chưa xếp căn', 't')
        for c, v in ((1, other['dem']), (2, ''), (3, ''), (4, (f'=F{r + 1}/B{r + 1}', other['tien'] / other['dem'])), (5, round(other['tien']))):
            cell(ws, r, c, v)
        rows.append(r)
    r += 1
    tA = add([dict(zero, **v) for v in A.values()], ('dem', 'tien', 'co_the'))
    perf_row(ws, r, 'Cộng', tA, 'b', rows)
    r += 1
    cell(ws, r, 0, f'Trước {CAN_TU:%d/%m} (app không ghi căn) + tiền hủy', 't', 'i')
    for c, v in ((1, round(tot['dem'] - tA['dem'])), (2, ''), (3, ''), (4, ''), (5, round(tot['tien'] - tA['tien']))):
        cell(ws, r, c, v, 'n', 'i')
    r += 1
    cell(ws, r, 0, f'TỔNG {year} (khớp trang Tháng & Quý)', 't', 'b')
    cell(ws, r, 1, (f'=B{r - 1}+B{r}', tot['dem']), 'n', 'b')
    for c in (2, 3, 4):
        cell(ws, r, c, '', 'n', 'b')
    cell(ws, r, 5, (f'=F{r - 1}+F{r}', tot['tien']), 'n', 'b')
    r += 2
    for c, h in enumerate(head[:6]):
        ws.write(r, c, h or f'PHÒNG (từ {max(PHONG_TU, date(year, 1, 1)):%d/%m} đến {cut:%d/%m})', H)
    ws.set_row(r, 34)
    RM, rows = D['res']['room'], []
    for a in D['apts']:
        for no in sorted(n for (x, n) in RM if x == a and n):
            r += 1
            perf_row(ws, r, f"{D['ten'](a)} · {D['names'].get((a, no)) or 'phòng ' + str(no)}", dict(zero, **RM[(a, no)]))
            rows.append(r)
    lost = add([dict(zero, **v) for (a, n), v in RM.items() if not n or a not in D['apts']], ('dem', 'tien', 'co_the'))
    if lost['dem']:
        r += 1
        cell(ws, r, 0, 'Chưa ghi số phòng', 't')
        for c, v in ((1, lost['dem']), (2, ''), (3, ''), (4, ''), (5, round(lost['tien']))):
            cell(ws, r, c, v)
        rows.append(r)
    r += 1
    perf_row(ws, r, 'Cộng', add([dict(zero, **v) for v in RM.values()], ('dem', 'tien', 'co_the')), 'b', rows)

    # 4. Thuế
    ws = sheet('Thuế', f'Ước tính thuế hộ kinh doanh {year}', 'Theo quy tắc anh/chị đưa. Chỉ là ƯỚC TÍNH để để dành tiền, hỏi lại chi cục thuế / kế toán trước khi nộp.',
               [40, 20, 20, 20, 20, 21])
    for i, (lab, v, f) in enumerate([('Thuế GTGT', GTGT, RATE), ('Thuế TNCN trên doanh thu', TNCN, RATE), ('Phần doanh thu không tính thuế (đ)', NGUONG, LIM),
                                     ('Giảm TNCN 2026–2027 (doanh thu ≤ 10 tỷ)', GIAM, RATE), ('TNCN cách 2 (trên lãi)', TNCN_LAI, RATE),
                                     ('Mức phải chuyển sang tính trên lãi 17% (đ)', NGUONG_LAI, LIM)]):
        cell(ws, 3 + i, 0, lab, 't')
        ws.write(3 + i, 1, v, f)
    restq = [sum(o['tien'] for m, o in rest.items() if (m - 1) // 3 == q) for q in range(4)]
    gapq = [sum(o['tien'] for m, o in D['gap_est'].items() if (m - 1) // 3 == q) for q in range(4)]
    blocks, r = [], 10
    scen = [('A. THEO SỐ APP ĐANG CÓ (+ ước tính những ngày cuối năm)', [Q[q]['tien'] + restq[q] for q in range(4)], None)]
    if D['gaps']:
        scen.append(('B. NẾU ĐỢT KHÔNG NHẬP BOOKING ' + ', '.join(f'{a:%d/%m}–{b:%d/%m}' for a, b in D['gaps']) + ' VẪN CÓ KHÁCH NHƯ THƯỜNG',
                     [Q[q]['tien'] + restq[q] + gapq[q] for q in range(4)], gapq))
    for title, rev, gq in scen:
        ws.write(r, 0, title, B)
        r += 1
        for c, h in enumerate(['', 'Doanh thu (đ)', 'Thuế GTGT', 'Thuế TNCN', 'Tổng thuế để dành', 'Doanh thu cộng dồn']):
            ws.write(r, c, h or 'Quý', H)
        t = tax_by_quarter(rev)
        f0 = r + 1
        yt = f'$B${f0 + 5}'
        for q in range(4):
            r += 1
            n = r + 1
            part = [f"'Tháng & Quý'!F{qrow[q] + 1}"]
            part += [f"'Tháng & Quý'!F{e + 1}" for e, m in zip(est_rows, sorted(rest)) if (m - 1) // 3 == q]
            if gq and gq[q]:
                part.append(str(round(gq[q])))
            cell(ws, r, 0, f'Quý {q + 1}' + (' (có phần ước tính)' if restq[q] or (gq and gq[q]) else ''), 't')
            cell(ws, r, 1, ('=' + '+'.join(part), rev[q]))
            cell(ws, r, 5, (f'=SUM(B${f0 + 1}:B{n})', sum(rev[:q + 1])))
            cell(ws, r, 2, (f'=IF({yt}>$B$6,B{n}*$B$4,0)', t[q][0]))
            cell(ws, r, 3, (f'=IF({yt}>$B$6,(MAX(F{n}-$B$6,0)-MAX(F{n}-B{n}-$B$6,0))*$B$5*IF({yt}<={NGUONG_GIAM},1-$B$7,1),0)', t[q][1]))
            cell(ws, r, 4, (f'=C{n}+D{n}', sum(t[q])))
        r += 1
        cell(ws, r, 0, 'CẢ NĂM', 't', 'b')
        for c, v in ((1, sum(rev)), (2, sum(a for a, _ in t)), (3, sum(b for _, b in t)), (4, sum(map(sum, t)))):
            cell(ws, r, c, (f'=SUM({chr(65 + c)}{f0 + 1}:{chr(65 + c)}{r})', v), 'n', 'b')
        cell(ws, r, 5, '', 'n', 'b')
        blocks.append((title, r, rev, t))
        r += 2
    ws.write(r, 0, 'SO SÁNH: NỘP TNCN 15% TRÊN LÃI (doanh thu − chi phí)', B)
    r += 1
    ws.write(r, 0, 'Tổng chi phí cả năm (đ) ← gõ vào ô vàng', B)
    if D['cost']:
        ws.write_number(r, 1, D['cost'], INP)
    else:
        ws.write_blank(r, 1, None, INP)
    ws.merge_range(r, 2, r, 5, 'Tiền nhà + điện nước + nhân công + hoa hồng Booking + sửa chữa. Ví dụ: 1500000000. Phải có hóa đơn / chứng từ.', grey)
    ws.set_row(r, 32)
    ci = r + 1
    r += 1
    for c, h in enumerate(['', 'TNCN cách 1 (2% doanh thu)', 'TNCN cách 2 (15% lãi)', 'Cách rẻ hơn', 'Chi phí hòa vốn (đ)']):
        ws.write(r, c, h or 'Trường hợp', H)
    ws.set_row(r, 34)
    cmp_rows = []
    for (title, br, rev, t) in blocks:
        r += 1
        n, R1, p1 = r + 1, sum(rev), sum(b for _, b in t)
        con = 1 - (GIAM if R1 <= NGUONG_GIAM else 0)                            # giảm 30% cho cả hai cách (NĐ 398/2026, Điều 2 khoản 2)
        even = R1 - p1 / (TNCN_LAI * con)
        p2 = max(R1 - (D['cost'] or 0), 0) * TNCN_LAI * con
        CUT = f'IF(B{br + 1}<={NGUONG_GIAM},1-$B$7,1)'
        cell(ws, r, 0, title[:2] + ' ' + ('Số app đang có' if title[0] == 'A' else 'Thêm đợt không nhập'), 't')
        cell(ws, r, 1, (f'=D{br + 1}', p1))
        cell(ws, r, 2, (f'=IF($B${ci}="","chưa có chi phí",MAX(B{br + 1}-$B${ci},0)*$B$8*{CUT})', p2 if D['cost'] else 'chưa có chi phí'))
        cell(ws, r, 3, (f'=IF($B${ci}="","?",IF(C{n}<B{n},"Cách 2 (trên lãi)","Cách 1 (trên doanh thu)"))',
                        '?' if not D['cost'] else 'Cách 2 (trên lãi)' if p2 < p1 else 'Cách 1 (trên doanh thu)'), 't')
        cell(ws, r, 4, (f'=B{br + 1}-B{n}/($B$8*{CUT})', even))
        cmp_rows.append(even)
    r += 1
    ws.merge_range(r, 0, r, 5, 'Chi phí LỚN hơn cột "hòa vốn" thì cách 2 rẻ hơn. Thuế GTGT giống nhau ở cả hai cách.', grey)
    r += 2
    big = max(sum(b[2]) for b in blocks)
    msg = (f'⚠️ Doanh thu {big:,.0f}đ VƯỢT 3 tỷ: từ năm sau phải tính trên lãi, 17%.' if big > NGUONG_LAI else
           f'Doanh thu chưa vượt 3 tỷ (trường hợp cao nhất {big:,.0f}đ, còn cách {NGUONG_LAI - big:,.0f}đ).')
    ws.merge_range(r, 0, r, 5, msg.replace(',', '.'), warn)

    # 5. Cần kiểm tra
    ws = sheet('Cần kiểm tra', 'Các booking nên xem lại', 'Mỗi dòng: vì sao cần xem, và đang được tính thế nào. Có tên khách nên đừng gửi file này ra ngoài.',
               [34, 24, 24, 12, 12, 15, 15, 15, 40])
    r = 3
    for c, h in enumerate(['Vì sao', 'Khách', 'Mã booking', 'Đến', 'Đi', 'Giá phòng', 'Đã thu', 'Đang tính', 'Căn']):
        ws.write(r, c, h, H)
    f0 = r
    for why, b, val in D['check']:
        r += 1
        for c, (v, k) in enumerate([(why, 't'), ((b.get('guest_name') or '')[:40], 't'), (b['booking_id'], 't'), (b['checkin_date'], 'd'),
                                    (b['checkout_date'], 'd'), (R._f(b['room_amount']), 'n'), (R._f(b['collected_amount']), 'n'), (round(val), 'n'),
                                    (D['ten'](str(b.get('actual_apartment') or '')) if b.get('actual_apartment') else 'chưa xếp căn', 't')]):
            cell(ws, r, c, v, k)
    ws.autofilter(f0, 0, max(r, f0 + 1), 8)
    ws.freeze_panes(4, 0)

    # 6. Cách tính
    ws = sheet('Cách tính', 'Nguồn dữ liệu và cách tính', 'Muốn đổi: sửa phần đầu file tools/cong_suat_doanh_thu.py rồi chạy lại.', [120], False)
    for i, line in enumerate(D['notes']):
        ws.write(3 + i, 0, line, W)

    # Tóm tắt
    r = 3
    A_, t_ = blocks[0], blocks[0][3]
    lines = [('SỐ THẬT đến hết đêm ' + f'{cut:%d/%m/%Y}', None, None, ''),
             ('Doanh thu', (f"='Tháng & Quý'!F{rt + 1}", tot['tien']), 'n', 'Tiền phòng khách trả, chưa trừ hoa hồng'),
             ('Công suất phòng', (f"='Tháng & Quý'!D{rt + 1}", tot['dem'] / tot['co_the']), 'p', f"{tot['dem']:,.0f} đêm bán / {tot['co_the']:,.0f} đêm có thể bán".replace(',', '.')),
             ('Giá trung bình / đêm', (f"='Tháng & Quý'!E{rt + 1}", (tot['tien'] - tot['phi_huy']) / tot['dem']), 'n', ''),
             ('Trong đó chưa ghi "đã thu"', (f"='Tháng & Quý'!G{rt + 1}", tot['chua_thu']), 'n', 'Khách đã ở nhưng app không ghi ai thu tiền'),
             ('Hoa hồng Booking app có ghi', (f"='Tháng & Quý'!I{rt + 1}", tot['hh']), 'n', D['hh_note']),
             ('ƯỚC TÍNH CẢ NĂM', None, None, ''),
             ('Doanh thu cả năm', (f'=Thuế!B{A_[1] + 1}', sum(A_[2])), 'n', 'Số thật + ước tính các đêm còn lại' if rest else 'Năm đã xong, không có phần ước tính'),
             ('Thuế GTGT 5%', (f'=Thuế!C{A_[1] + 1}', sum(a for a, _ in t_)), 'n', ''),
             ('Thuế TNCN 2% sau khi giảm 30%', (f'=Thuế!D{A_[1] + 1}', sum(b for _, b in t_)), 'n', ''),
             ('Tổng thuế cả năm', (f'=Thuế!E{A_[1] + 1}', sum(map(sum, t_))), 'n', 'Chia theo quý ở trang Thuế')]
    if len(blocks) > 1:
        Bk = blocks[1]
        lines += [('NẾU ĐỢT KHÔNG NHẬP BOOKING VẪN CÓ KHÁCH', None, None, ''),
                  ('Doanh thu cả năm', (f'=Thuế!B{Bk[1] + 1}', sum(Bk[2])), 'n', 'Giả định công suất và giá như 30 ngày trước + sau đợt đó'),
                  ('Tổng thuế cả năm', (f'=Thuế!E{Bk[1] + 1}', sum(map(sum, Bk[3]))), 'n', '')]
    for lab, v, k, note in lines:
        if v is None:
            r += 1
            s0.write(r, 0, lab, B)
        else:
            cell(s0, r, 0, lab, 't')
            cell(s0, r, 1, v, k, 'b')
            s0.write(r, 2, note, grey)
        r += 1
    r += 1
    s0.write(r, 0, 'CẦN BIẾT KHI ĐỌC SỐ', B)
    for w in D['warn']:
        r += 1
        s0.merge_range(r, 0, r, 2, w, warn)
        s0.set_row(r, 50)
    wb.close()
    return {'tot': tot, 'year': yr, 'Q': Q, 'blocks': blocks, 'even': cmp_rows}


def main():
    ap = argparse.ArgumentParser(description='Công suất phòng, doanh thu, thuế hộ kinh doanh (chỉ đọc)')
    ap.add_argument('--nam', type=int)
    ap.add_argument('--den', help='tính số thật đến hết đêm này, YYYY-MM-DD (mặc định: hôm qua)')
    ap.add_argument('--chi-phi', type=float, help='tổng chi phí cả năm (đ)')
    ap.add_argument('--ra', default=os.path.join(ROOT, 'bao_cao'))
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    today = R.vn_today()
    year = a.nam or today.year
    cutoff = min(date.fromisoformat(a.den) if a.den else today - timedelta(days=1), today - timedelta(days=1), date(year, 12, 31))
    if cutoff < date(year, 1, 1):
        sys.exit(f'Năm {year} chưa có đêm nào xong.')
    bookings, rooms, created, names = load(year)
    if len(rooms) != SO_PHONG_DUNG:
        print(f'⚠️ App có {len(rooms)} phòng, không phải {SO_PHONG_DUNG}: kiểm tra lại danh sách phòng trước khi dùng số này.')
    res = compute(bookings, rooms, year, cutoff, today)
    rest = estimate_rest(res, rooms, year, cutoff)
    gaps = data_gaps(created, date(year, 1, 1), cutoff)
    gap_est = {}
    for g in gaps:
        for m, o in estimate_gap(bookings, res, rooms, year, cutoff, today, g).items():
            k = gap_est.setdefault(m, {'dem': 0.0, 'tien': 0.0})
            k['dem'] += o['dem']
            k['tien'] += o['tien']
    apts = list(dict.fromkeys(r['apt'] for r in rooms))
    raw = {r['apt']: r['name'] for r in rooms}
    ten = lambda x: TEN_CAN.get(x) or raw.get(x) or f'Căn {x}'

    G, check = res['groups'], []
    for b, x, other in suspects(res):
        check.append((f'Nghi nhập 2 lần (giống {other})', b, x['value']))
    diff = [(b, x) for b, x in G['da_thu'] if x['mismatch']]
    for b, x in sorted(diff, key=lambda p: -abs(p[1]['value'] - R._f(p[0]['room_amount']))):
        check.append(('Tiền thu khác giá phòng', b, x['value']))
    for b, _ in G['huy_co_tien']:
        check.append(('Đã hủy nhưng có thu tiền', b, R._f(b['collected_amount'])))
    done = lambda rows: [(b, x) for b, x in rows if b['checkin_date'] <= cutoff]
    for b, x in done(G['chua_ghi_thu']):
        check.append(('Khách đã đến, chưa ghi "đã thu"', b, x['value']))
    for b, x in G['dau_nam']:
        check.append(('Đầu năm: không ghi thu, vẫn tính là có ở', b, x['value']))
    for b, _ in done(G['bo']):
        check.append(('KHÔNG tính: không xác nhận đến, không thu', b, 0))

    counted = [(b, x) for g in ('da_thu', 'chua_ghi_thu', 'dau_nam') for b, x in G[g]]
    with_com = [b for b, _ in counted if R._f(b.get('commission')) > 1]
    com_rate = sum(R._f(b['commission']) for b in with_com) / (sum(R._f(b['room_amount']) for b in with_com) or 1)
    over = sorted(d for d, n in res['night'].items() if n > open_rooms(rooms, d))
    m = lambda v: f'{v:,.0f}đ'.replace(',', '.')
    bo_val = sum(R._f(b['room_amount']) for b, _ in done(G['bo']))
    less = sum(R._f(b['room_amount']) - x['value'] for b, x in diff if x['value'] < R._f(b['room_amount']))
    hh_note = f'THIẾU: chỉ {len(with_com)}/{len(counted)} booking có số này (trung bình {com_rate * 100:.0f}% giá phòng)'
    warn = [f'Từ {x:%d/%m} đến {y:%d/%m} ({(y - x).days + 1} ngày) không có booking nào được nhập vào app. Công suất và doanh thu tháng đó thấp hơn thật nếu lúc ấy vẫn có khách. '
            'Bổ sung bằng file CSV từ Booking Extranet.' for x, y in gaps]
    if G['dau_nam']:
        warn.append(f"{len(G['dau_nam'])} booking đầu năm ({m(sum(x['value'] for _, x in G['dau_nam']))}) không ghi thu tiền nhưng cũng không bị hủy. Lúc đó app chưa có nút "
                    'xác nhận đến. Các đêm này vừa khít số phòng còn trống nên vẫn tính là có ở.')
    late = done(G['chua_ghi_thu'])
    warn.append(f"{len(late)} khách đã xác nhận đến nhưng app không ghi đã thu ({m(sum(x['value'] for _, x in late))}). Đang tính theo giá phòng.")
    warn.append(f'{len(diff)} booking có tiền thu khác giá phòng, trong đó phần thu ít hơn là {m(less)}. Đang tính theo tiền thật thu.')
    notes = ['NGUỒN: database PostgreSQL của app (Railway), bảng bookings, rooms, apartments. Chỉ đọc, không sửa.',
             'TRƯỜNG CHÍNH: checkin_date, checkout_date, room_amount (giá phòng), collected_amount (tiền đã thu), collector (người thu), booking_status + checkin_status '
             '(hủy / báo hủy / xác nhận đến), actual_apartment (căn), room_no (số phòng), commission (hoa hồng). App không có trường kênh bán riêng.',
             'ĐÊM ĐÃ BÁN: từng đêm từ check-in đến trước check-out, tính vào đúng tháng của đêm đó. Một phòng 2 phòng ngủ tính là 1 phòng.',
             'DOANH THU: giá trị booking chia đều cho số đêm. Đã thu thì lấy tiền thật thu, chưa ghi thu thì lấy giá phòng. Không trừ hoa hồng, không gồm taxi.',
             f'KHÔNG TÍNH: booking hủy / báo hủy, và khách từ {CONFIRM_SINCE:%d/%m/%Y} không xác nhận đến + không thu tiền ({len(done(G["bo"]))} booking, giá {m(bo_val)}).',
             'HỦY NHƯNG CÓ THU TIỀN: tính doanh thu vào tháng check-in, không tính đêm.',
             'ĐÊM CÓ THỂ BÁN: ' + '; '.join(f"{ten(x)} {sum(1 for r in rooms if r['apt'] == x)} phòng, " + (f'từ {MO_BAN[x]:%d/%m/%Y}' if MO_BAN.get(x) else 'từ đầu năm') for x in apts)
             + '. Ngày mở lấy theo khách đầu tiên. App không ghi ngày đóng phòng sửa chữa nên chưa trừ.',
             f'ĐÊM BÁN NHIỀU HƠN SỐ PHÒNG: {len(over)} đêm ({", ".join(f"{d:%d/%m}" for d in over)}). Thường do khách đổi phòng hoặc nhập trùng, ảnh hưởng không đáng kể.',
             'ƯỚC TÍNH CUỐI NĂM: số phòng × số đêm còn lại × công suất và giá TB của tháng hiện tại.',
             'THUẾ: GTGT 5% × toàn bộ doanh thu; TNCN 2% × phần vượt 1 tỷ, giảm 30% (Nghị quyết 43/2026/QH16, áp dụng cho cả hai cách tính). Khoản 1 tỷ được trừ dần từ đầu năm, nên TNCN chỉ xuất hiện từ quý doanh thu cộng dồn qua 1 tỷ.']
    os.makedirs(a.ra, exist_ok=True)
    stem = os.path.join(a.ra, f'cong-suat-doanh-thu-{year}')
    D = dict(res=res, year=year, cutoff=cutoff, today=today, rest=rest, gaps=gaps, gap_est=gap_est, apts=apts, ten=ten, names=names,
             cost=a.chi_phi, check=check, notes=notes, warn=warn, hh_note=hh_note)
    out = write_xlsx(stem + '.xlsx', D)
    with open(stem + '.csv', 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['Kỳ', 'Đêm đã bán', 'Đêm có thể bán', 'Công suất %', 'Giá TB/đêm', 'Doanh thu', 'Chưa ghi thu', 'Hoa hồng app có ghi'])
        for lab, v in [(f'Tháng {i}', res['month'][i]) for i in range(1, 13)] + [(f'Quý {i + 1}', q) for i, q in enumerate(out['Q'])] + [(f'Tổng {year}', out['tot'])]:
            w.writerow([lab, v['dem'], v['co_the'], round(v['dem'] / v['co_the'] * 100, 1) if v['co_the'] else '',
                        round((v['tien'] - v['phi_huy']) / v['dem']) if v['dem'] else '', round(v['tien']), round(v['chua_thu']), round(v['hh'])])

    pct = lambda v: f"{v['dem'] / v['co_the'] * 100:5.1f}%" if v.get('co_the') else '    –'
    print(f'\nCÔNG SUẤT & DOANH THU {year} — số thật đến hết đêm {cutoff:%d/%m/%Y}')
    for lab, v in [(f'Tháng {i}', res['month'][i]) for i in range(1, 13)] + [(f'Quý {i + 1}', q) for i, q in enumerate(out['Q'])] + [('TỔNG', out['tot'])]:
        print(f"  {lab:9} {v['dem']:5.0f}/{v['co_the']:<5} {pct(v)}  {m((v['tien'] - v['phi_huy']) / v['dem']) if v['dem'] else '–':>12}  {m(v['tien']):>16}  chưa ghi thu {m(v['chua_thu'])}")
    for x in apts:
        v = dict(dict(dem=0, tien=0, co_the=0), **res['apt'].get(x, {}))
        print(f"  {ten(x):16} {v['dem']:4}/{v['co_the']:<4} {pct(v)}  {m(v['tien'] / v['dem']) if v['dem'] else '–':>12} {m(v['tien']):>16}")
    for title, _, rev, t in out['blocks']:
        print('\n' + title)
        for q in range(4):
            print(f'  Quý {q + 1}: doanh thu {m(rev[q])} → GTGT {m(t[q][0])} + TNCN {m(t[q][1])} = {m(sum(t[q]))}')
        print(f'  Cả năm: {m(sum(rev))} → thuế {m(sum(map(sum, t)))}')
    print('  Cách 2 (15% lãi) rẻ hơn khi chi phí cả năm trên: ' + ' / '.join(m(e) for e in out['even']))
    print('\n' + '\n'.join('⚠️ ' + w for w in warn) + '\n' + hh_note + f"\nHoa hồng ghi trong app: {m(out['tot']['hh'])}")
    print(f'\nĐã lưu: {stem}.xlsx và .csv')


if __name__ == '__main__':
    main()
