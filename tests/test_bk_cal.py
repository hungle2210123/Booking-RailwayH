"""🏷️ Giá & phòng Booking (owner Dec 13 2026): phone order → bk_cal_jobs → the PC's extension takes it, reports → Zalo.
Throwaway Booking property 99900001 (never picked by the live extension: its hotels are real ids; Railway skips 9990…)."""
import os
import shutil
import subprocess
from datetime import timedelta

import pytest
from sqlalchemy import text

HID = '99900001'
ROOM = '9990000101'


def _clean(db):
    for t in ('bk_cal_days', 'bk_cal_rooms', 'bk_cal_jobs', 'bk_cal_snaps', 'bk_cal_pub', 'booking_properties'):
        db.session.execute(text(f"DELETE FROM {t} WHERE hotel_id = :h"), {'h': HID})
    db.session.commit()


@pytest.fixture()
def prop(app_module, db):
    app_module._bkcal_ensure(db)
    _clean(db)
    db.session.execute(text("INSERT INTO booking_properties (hotel_id, name) VALUES (:h, 'ZZ TEST Prop')"), {'h': HID})
    db.session.commit()
    yield
    _clean(db)


@pytest.mark.db_write
def test_bkcal_order_take_done(client, app_module, db, prop, monkeypatch):
    said = []
    monkeypatch.setattr(app_module, 'mail_notify', lambda _db, m: said.append(m))
    today = app_module._vn_now().date()
    d = [(today + timedelta(days=i)).isoformat() for i in range(5)]
    # the extension read the calendar page
    r = client.post('/api/ext/bkcal_grid', json={'hotel_id': HID, 'rooms': [{'room_id': ROOM, 'name': '104 TN', 'days': [
        {'d': x, 'status': 'Đặt được', 'to_sell': 1, 'booked': 0,
         'prices': {'Standard Rate': 1000000, 'Giá theo tuần': 850000}} for x in d]}]}).get_json()
    assert r['success'] and r['days'] == 5
    j = client.get(f'/api/moi/bkcal?hotel_id={HID}&from={d[0]}&to={d[4]}').get_json()
    p = next(x for x in j['props'] if x['hotel_id'] == HID)
    assert p['rooms'] == [{'room_id': ROOM, 'name': '104 TN'}]
    assert j['days'][ROOM][d[1]]['price'] == 1000000 and j['days'][ROOM][d[1]]['status'] == 'open'

    base = {'hotel_id': HID, 'room_id': ROOM, 'from': d[1], 'to': d[3]}
    post = lambda **k: client.post('/api/moi/bkcal', json={**base, **k}).get_json()
    # guards: absurd price, nothing to change, past day, too many days, unknown room, close + rooms
    assert not post(price=12000)['success']
    assert not post(price=90_000_000)['success']
    assert not post()['success']
    assert not post(price=1100000, **{'from': (today - timedelta(days=1)).isoformat()})['success']
    assert not post(price=1100000, to=(today + timedelta(days=40)).isoformat())['success']
    assert not post(price=1100000, room_id='123')['success']
    assert not post(open=False, to_sell=2)['success']
    # a big jump (+50 %) asks a 2nd time
    big = post(price=1500000)
    assert big.get('need_sure') and not big['success']
    ok = post(price=1500000, sure=True)
    assert ok['success']
    assert post(price=1500000, sure=True).get('queued')              # double tap → same job
    small = post(price=1100000, to_sell=1)                          # +10 % → no 2nd question
    assert small['success']

    # the extension of the RIGHT account takes one job at a time
    assert client.post('/api/ext/bkcal_jobs', json={'hotels': ['12345678']}).get_json()['jobs'] == []
    t = client.post('/api/ext/bkcal_jobs', json={'hotels': [HID], 'pid': 'test'}).get_json()['jobs'][0]
    assert t['job'] == ok['job'] and t['price'] == 1500000 and t['room'] == '104 TN' and t['from'] == d[1] and t['to'] == d[3]
    assert client.post('/api/ext/bkcal_done', json={'job': t['job'], 'ok': True, 'clicked': True, 'checked': 3}).get_json()['status'] == 'done'
    assert said and '104 TN' in said[-1] and '1.500.000đ' in said[-1] and 'khớp' in said[-1]

    # the 2nd job: not found on the page (Lưu never pressed) → offered again once, then failed + Zalo
    t2 = client.post('/api/ext/bkcal_jobs', json={'hotels': [HID]}).get_json()['jobs'][0]
    assert t2['job'] == small['job']
    assert client.post('/api/ext/bkcal_done', json={'job': t2['job'], 'ok': False, 'why': 'x'}).get_json()['status'] == 'wait'
    n = len(said)
    client.post('/api/ext/bkcal_jobs', json={'hotels': [HID]})
    st = client.post('/api/ext/bkcal_done', json={'job': t2['job'], 'ok': False, 'why': 'không thấy ô "Giá"', 'final': True}).get_json()
    assert st['status'] == 'fail' and len(said) == n + 1 and 'Chưa đổi được' in said[-1]
    jobs = client.get('/api/moi/bkcal').get_json()['jobs']
    assert {x['id']: x['status'] for x in jobs if x['hotel_id'] == HID} == {ok['job']: 'done', small['job']: 'fail'}


@pytest.mark.db_write
def test_bkcal_read_cancel_snap(client, app_module, db, prop):
    r1 = client.post('/api/moi/bkcal', json={'hotel_id': HID, 'read': True}).get_json()
    r2 = client.post('/api/moi/bkcal', json={'hotel_id': HID, 'read': True}).get_json()
    assert r1['success'] and r1['job'] == r2['job']                   # one read at a time
    assert client.post('/api/moi/bkcal/cancel', json={'id': r1['job']}).get_json()['success']
    assert not client.post('/api/moi/bkcal/cancel', json={'id': r1['job']}).get_json()['success']
    assert client.post('/api/ext/bkcal_snap', json={'hotel_id': HID, 'kind': 'fail', 'html': '<div>Lưu</div>',
                                                    'url': 'https://admin.booking.com/x?ses=SECRET&hotel_id=1'}).get_json()['success']
    u = db.session.execute(text("SELECT url FROM bk_cal_snaps WHERE hotel_id = :h"), {'h': HID}).scalar()
    assert 'SECRET' not in u


def test_bkcal_scripts_parse():
    node = shutil.which('node')
    if not node:
        pytest.skip('node not installed')
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for f in ('static/js/bkcal.js', 'chrome_extension/bkcal.js', 'chrome_extension/background.js'):
        r = subprocess.run([node, '--check', os.path.join(root, f)], capture_output=True, text=True)
        assert r.returncode == 0, f + r.stderr


@pytest.mark.db_write
def test_bkcal_hidden_closed_properties(client, app_module, db, prop):
    """Owner Dec 13: closed properties out of the sheet (and of the extension's calendar work); can be shown again."""
    keep = db.session.execute(text("SELECT value FROM moi_settings WHERE key = 'bkcal_hidden'")).scalar()
    try:
        # the owner's 4 closed ones are hidden by default
        db.session.execute(text("DELETE FROM moi_settings WHERE key = 'bkcal_hidden'"))
        db.session.commit()
        assert app_module._bkcal_hidden(db) == {'16993599', '16113561', '15428016', '17394751'}
        client.post('/api/ext/bkcal_grid', json={'hotel_id': HID, 'rooms': [{'room_id': ROOM, 'name': '104 TN', 'days': []}]})
        r = client.post('/api/moi/bkcal', json={'hotel_id': HID, 'read': True}).get_json()
        assert r['success']
        assert client.post('/api/moi/bkcal/hide', json={'hotel_id': HID, 'hide': True}).get_json()['success']
        props = {p['hotel_id']: p for p in client.get('/api/moi/bkcal').get_json()['props']}
        assert props[HID]['hidden'] and '17144562' not in app_module._bkcal_hidden(db)
        assert db.session.execute(text("SELECT status FROM bk_cal_jobs WHERE id = :i"), {'i': r['job']}).scalar() == 'cancel'
        assert not client.post('/api/moi/bkcal', json={'hotel_id': HID, 'read': True}).get_json()['success']
        assert client.post('/api/ext/bkcal_grid', json={'hotel_id': HID, 'rooms': []}).get_json().get('hidden')
        assert client.post('/api/ext/bkcal_jobs', json={'hotels': [HID]}).get_json()['jobs'] == []
        assert client.post('/api/moi/bkcal/hide', json={'hotel_id': HID, 'hide': False}).get_json()['success']
        props = {p['hotel_id']: p for p in client.get('/api/moi/bkcal').get_json()['props']}
        assert not props[HID]['hidden']
    finally:
        if keep is None:
            db.session.execute(text("DELETE FROM moi_settings WHERE key = 'bkcal_hidden'"))
        else:
            db.session.execute(text("UPDATE moi_settings SET value = :v WHERE key = 'bkcal_hidden'"), {'v': keep})
        db.session.commit()


def test_bkcal_reads_real_booking_page():
    """Owner Dec 13 08:46: 'Đọc lịch' failed on the REAL page — its grid is a Vue list with test ids and the cells were
    still empty. bkcal.js must read the room types (ids + names) from it, say `empty`, find every panel part the writer
    uses, and read per-day values once the cells are drawn (tests/bkcal_dom_check.js, jsdom)."""
    import json
    node = shutil.which('node')
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if not node or subprocess.run([node, '-e', "require('jsdom')"], cwd=root, capture_output=True).returncode:
        pytest.skip('node + jsdom not installed')
    r = subprocess.run([node, os.path.join(root, 'tests', 'bkcal_dom_check.js')], cwd=root, capture_output=True, text=True, encoding='utf-8')
    assert r.returncode == 0, r.stderr
    o = json.loads(r.stdout)
    assert o['empty']['empty'] is True
    assert o['empty']['rooms'] == [['1714456201', '102 Tho Nhuom', 0], ['1714456202', '101 - 103 TN', 0], ['1714456203', '104 TN', 0]]
    assert (o['empty']['from'], o['empty']['to']) == ('2026-12-13', '2027-01-12')
    p = o['panel']
    assert p['submit'] and p['roomBtn'] and p['open'] and p['closed'] and all(p['inv']) and all(p['price'])
    assert p['date'] == '13 tháng 12, 2026 – 12 tháng 1, 2027' and p['title'] == 'Tất cả các phòng'
    f = o['filled']
    assert f['empty'] is False and f['n'] == 31
    assert f['d13'] == {'d': '2026-12-13', 'status': 'open', 'to_sell': 1, 'booked': 0,
                        'prices': {'Standard Rate': 1000000, 'Non-refundable Rate-Family Room-1714456201': 900000, 'Giá theo tuần': 800000}}
    assert f['d14']['status'] == 'open' and f['d15']['status'] == 'soldout' and f['d15']['booked'] == 1
    assert f['d18']['prices']['Standard Rate'] == 1900000
    assert o['compare'] == {'checked': 2, 'bad': []}
    assert o['compareBad']['checked'] == 1 and o['compareBad']['bad']
    # 09:18 real page (owner: "không chọn được loại phòng Deluxe King Studio"): status / booked are bars over the cells;
    # only the room on screen has numbers (the others are scrolled to by readAll); the panel's room list = checkboxes
    # with the room ID (its name is the page-language one, not the job's "Deluxe King Studio")
    r2 = o['real2']
    assert r2['empty'] is False and r2['rooms'][0] == ['1698025201', 'Studio Deluxe Có Giường Cỡ King', 31]
    assert [x[0] for x in r2['rooms']] == ['1698025201', '1698025202', '1698025203', '1698025204']
    assert r2['days'][0] == ['12-13', 'open', 1, 1, 800000]
    assert r2['days'][6] == ['12-19', 'soldout', 0, 1, 1690000] and r2['days'][10][1] == 'soldout'
    assert r2['days'][7][1] == 'open'
    assert r2['rates'] == ['Standard Rate', 'Non-refundable Rate-Deluxe King Studio-1698025201', 'Weekly Rate-Deluxe King Studio-1698025201']
    assert r2['box'] == [True, 'Studio Deluxe Có Giường Cỡ King']


def test_bkcal_panel_dates_and_saved_toast():
    """Owner Dec 13: 21:21 'không chọn được ngày 2026-12-14' (the date field is a range picker; open it shows
    '2026-12-13 — 2027-01-12') and 13:42 'Booking báo lỗi khi Lưu: Đã lưu' (Booking's success toast is role=alert).
    Also the old check said a 13/12 job was fine on the default range 13/12 → 12/1 (a whole month)."""
    import json
    node = shutil.which('node')
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if not node or subprocess.run([node, '-e', "require('jsdom')"], cwd=root, capture_output=True).returncode:
        pytest.skip('node + jsdom not installed')
    r = subprocess.run([node, os.path.join(root, 'tests', 'bkcal_panel_check.js')], cwd=root, capture_output=True, text=True, encoding='utf-8')
    assert r.returncode == 0, r.stderr
    o = json.loads(r.stdout)
    assert o['before'] == '13 tháng 12, 2026 – 12 tháng 1, 2027'
    assert o['datesIn'] == [['2026-12-13', '2027-01-12'], ['2026-12-14', '2026-12-14'], ['2026-12-14', '2026-12-15'], ['2026-12-14']]
    assert o['falseOld'] is False and o['calStart'] == ['2026-12-13', '2027-01-12']
    assert o['one']['why'] == '' and o['one']['ok'] is True and o['one']['cal'] == ['2026-12-14', '2026-12-14']
    assert o['two']['why'] == '' and o['two']['cal'] == ['2026-12-20', '2027-01-03']
    assert o['saved'] == [True, True, True, False, True]


def test_bkcal_english_and_vietnamese_pages():
    """Owner Dec 13: 'lúc thì hiển thị tiếng Anh, lúc thì tiếng Việt — cần phải làm thật là chuẩn'. On the REAL English page
    (bk_cal_snaps 7, tests/mock_bkcal_en.html): the grid reads like the Vietnamese one; the panel's title over Mở / Đóng
    says 'Selected rooms' (never the room name → the room is checked on the room button's own text); the weekday box says
    'Sunday' for a one-day range (Booking narrows it → only the range's weekdays are required, in both languages)."""
    import json
    node = shutil.which('node')
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if not node or subprocess.run([node, '-e', "require('jsdom')"], cwd=root, capture_output=True).returncode:
        pytest.skip('node + jsdom not installed')
    r = subprocess.run([node, os.path.join(root, 'tests', 'bkcal_dom_check.js')], cwd=root, capture_output=True, text=True, encoding='utf-8')
    assert r.returncode == 0, r.stderr
    o = json.loads(r.stdout)
    en = o['en']
    assert en['lang'] == 'en' and en['empty'] is False
    assert en['rooms'] == [['1698025201', 'Deluxe King Studio', 31], ['1698025202', 'Phòng Thường Hội Vũ', 31],
                           ['1698025203', '2 Giường Hội Vũ', 31], ['1698025204', 'VIP', 31]]
    assert en['days'][0] == ['12-13', 'open', 1, 0, 800000]
    assert en['days'][6] == ['12-19', 'soldout', 0, 1, 1690000]          # same day as the Vietnamese page of 09:18
    assert en['date'] == ['2026-12-13', '2026-12-13']
    assert en['weekday'] == ['Sunday', [6], [6]]
    assert en['room'] == 'Phòng Thường Hội Vũ' and en['title'] == 'Selected rooms'
    assert en['radios'] == [True, True] and en['save'] == 'Save'
    A = [0, 1, 2, 3, 4, 5, 6]
    assert o['words'] == [A, A, A, [6], [6], [0, 2], [4, 5], [0, 4, 5, 6], A, None]
    assert o['status'] == ['open', 'soldout', 'open', 'open', 'soldout', 'closed', 'closed', 'closed', 'closed']
    # the real page of 09:18 is Vietnamese
    assert o['real2']['rooms'][0][1] == 'Studio Deluxe Có Giường Cỡ King'
    # a price / Phòng trống order ticks what the days ARE (closed stays closed); mixed or unknown → stop before Lưu
    assert o['keep'] == [False, True, True, 'why', 'why', False, 'why']


@pytest.mark.db_write
def test_bkcal_room_keeps_one_name(client, app_module, db, prop):
    """An English page and a Vietnamese page name the same room differently → the app keeps showing ONE name."""
    post = lambda lang, name: client.post('/api/ext/bkcal_grid', json={'hotel_id': HID, 'lang': lang,
                                                                       'rooms': [{'room_id': ROOM, 'name': name, 'days': []}]})
    shown = lambda: next(rm['name'] for p in client.get('/api/moi/bkcal?hotel_id=' + HID).get_json()['props']
                         if p['hotel_id'] == HID for rm in p['rooms'] if rm['room_id'] == ROOM)
    post('vi', 'Studio Deluxe Có Giường Cỡ King')
    assert shown() == 'Studio Deluxe Có Giường Cỡ King'
    post('en', 'Deluxe King Studio')
    assert shown() == 'Deluxe King Studio'
    post('vi', 'Studio Deluxe Có Giường Cỡ King')                      # flipping back does not change it
    assert shown() == 'Deluxe King Studio'
    post('', 'Deluxe King Studio')
    assert shown() == 'Deluxe King Studio'


@pytest.mark.db_write
def test_bkcal_price_on_mixed_open_closed_days_refused(client, app_module, db, prop):
    """Booking's panel always has Mở or Đóng ticked and Lưu sets it for the whole range → a price change over days that are
    partly closed would open them (or close the open ones): the phone says so at once; all-closed is fine (kept closed)."""
    today = app_module._vn_now().date()
    d = [(today + timedelta(days=i + 3)).isoformat() for i in range(4)]
    client.post('/api/ext/bkcal_grid', json={'hotel_id': HID, 'rooms': [{'room_id': ROOM, 'name': '104 TN', 'days': [
        {'d': x, 'status': 'Đã đóng' if i < 2 else 'Đặt được', 'to_sell': 1, 'booked': 0, 'prices': {'Standard Rate': 1000000}}
        for i, x in enumerate(d)]}]})
    r = client.post('/api/moi/bkcal', json={'hotel_id': HID, 'room_id': ROOM, 'from': d[1], 'to': d[2], 'price': 1100000}).get_json()
    assert not r['success'] and 'Đóng' in r['error']
    r = client.post('/api/moi/bkcal', json={'hotel_id': HID, 'room_id': ROOM, 'from': d[0], 'to': d[1], 'price': 1100000}).get_json()
    assert r['success'], r
    j = client.post('/api/ext/bkcal_jobs', json={'hotels': [HID], 'pid': 'test'}).get_json()['jobs'][0]
    assert j['open'] is None and j['before']['status'] == ['closed'] and j['before']['days'] == j['before']['of'] == 2


@pytest.mark.db_write
def test_bkcal_app_row_guests_of_the_apartment(client, app_module, db, prop, booking):
    """Owner Dec 13 evening: 'ngày mai căn Hội Vũ có bao nhiêu khách trả, trên app đã có mấy khách book' → the sheet's
    '🏠 Trong app' row: the apartment behind the Booking property (where its guests were placed), every channel, the
    vacancy rules (placed + confirmed, Báo hủy out); unplaced guests of the property are 'pend'."""
    def mk(ci, co, apt, status='confirmed', hid=HID, name='ZZ TEST'):
        bid = booking(checkin_date=ci, checkout_date=co, guest_name=name)
        db.session.execute(text("""UPDATE bookings SET hotel_id = :h, actual_apartment = :a, checkin_status = :s,
            booking_status = 'confirmed', accommodation_name = 'Studio (ZZ Room)' WHERE booking_id = :b"""),
                           {'h': hid, 'a': apt, 's': status, 'b': bid})
        db.session.commit()
        return bid
    a = mk('2031-03-10', '2031-03-12', '506', name='ZZ A')       # 2 nights
    b = mk('2031-03-11', '2031-03-13', '506', name='ZZ B')
    c = mk('2031-03-11', '2031-03-12', None, None, name='ZZ C')  # this property's guest, not placed yet
    x = mk('2031-03-11', '2031-03-14', '506', 'cancelling', name='ZZ X')   # Báo hủy → never counted
    j = client.get(f'/api/moi/bkcal?hotel_id={HID}&from=2031-03-10&to=2031-03-13').get_json()
    app = j['app']
    assert app['apt']['id'] == 506 and app['apt']['total'] >= 1
    d10, d11, d12, d13 = (app['days'][k] for k in ('2031-03-10', '2031-03-11', '2031-03-12', '2031-03-13'))
    assert a in d10['arr'] and a in d10['stay'] and a not in d10['dep']
    assert b in d11['arr'] and c in d11['arr'] and c in d11['pend'] and c not in d11['stay']
    assert a in d11['stay'] and b in d11['stay']
    assert a in d12['dep'] and a not in d12['stay'] and b in d12['stay']
    assert b in d13['dep']
    assert all(x not in d[k] for d in (d10, d11, d12, d13) for k in ('arr', 'dep', 'stay', 'pend'))
    assert app['guests'][a]['name'] == 'ZZ A' and app['guests'][a]['nights'] == 2 and app['guests'][a]['room'] == 'ZZ Room'
    assert app['guests'][c]['placed'] is False
    assert d11['occ'] >= 2 and d11['free'] == max(d11['total'] - d11['occ'], 0)


def test_bkcal_sheet_counts_and_flags():
    """The phone sheet (static/js/bkcal.js in jsdom): Booking's 'Phòng để bán' IS what is left (never minus booked — the
    real page of 20/12: Bookable, to sell 1, booked 1); the 🏠 row = guests needing a room / rooms; red when Booking sells
    more rooms than are free, amber when free rooms are not sold; tapping a day lists its guests."""
    import json
    node = shutil.which('node')
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if not node or subprocess.run([node, '-e', "require('jsdom')"], cwd=root, capture_output=True).returncode:
        pytest.skip('node + jsdom not installed')
    r = subprocess.run([node, os.path.join(root, 'tests', 'bkcal_sheet_check.js')], cwd=root, capture_output=True, text=True, encoding='utf-8')
    assert r.returncode == 0, r.stderr
    o = json.loads(r.stdout)
    assert o['cells'] == ['còn 1', 'Hết', 'Đóng', 'còn 1']          # 20/12-like day: open, to sell 1, booked 1 → còn 1
    assert o['app'] == [['2/2', '↓1 ↑1'], ['1/2', '↓1'], ['0/2', 'trống 2']]     # 1 placed + 1 unplaced on day 2
    assert o['cls'] == ['risk', '', 'gap']                          # day 1: 1 for sale, 0 free · day 3: 2 free, 0 for sale
    assert 'ZZ Khách A' in o['card'] and 'Trả phòng' in o['card'] and 'nhận trùng' in o['card']
    # 🔒 v7 (owner Dec 23): the app-full night is in the red card with ONE button (and a red count on the pill), not
    # repeated in "Cần chú ý"; the day panel has the button for its night
    assert o['att'].count('🔴') == 0 and o['att'].count('🟡') == 1
    assert 'App đã đầy — Booking vẫn còn bán' in o['full'] and 'Đóng hết phòng · 1 ngày' in o['full'] and o['dot'] == '1'
    assert 'Đóng hết phòng đêm này' in o['card']
    # v4 (owner Dec 14 "giống như cái phần lịch đặt phòng nhưng mà nhỏ thôi … phòng nào đã có khách nào"): one line per room
    assert o['lines'][0] == '101↑ ZZ Khách A trả sáng · ↓ ZZ Khách C đến 1 đêm → 11/3'
    assert o['lines'][1] == '102🛏️ ZZ Khách B đêm 2/2 · trả 11/3'
    # v6 (owner Dec 15 07:24 "phần phòng trong app này hiển thị quá nhiều, chỉ cần hiển thị 3 ngày hiện tại thôi … dễ nhìn
    # hơn, dễ nhận biết hơn … chi tiết hơn"): the rooms leave the 14-day grid for their own 3-day block (afternoon → morning)
    assert o['inGrid'] == 0
    assert o['tl'] == ['101', '102', '⏳ Chưa xếp']
    assert o['hd'] == ['Hôm nay|T2 10/3|↓1 ↑1 · đầy', 'Ngày mai|T3 11/3|↓1 · trống 1', 'Ngày kia|T4 12/3|trống 2']
    assert o['free'] == [['', 'trống', 'trống'], ['', 'trống', 'trống']]      # a free night says so
    bars = {b[0]: b[1:] for b in o['bars']}
    assert len(bars) == 4
    assert bars['ZZ Khách A'][2:5] == ['ZZ', '↑ trả', 'bc-bar b3 past hf']   # left this morning: ½ day, grey
    assert bars['ZZ Khách A'][0] == '0px' and '0.16667' in bars['ZZ Khách A'][1]          # from before day 1, out at its noon
    assert '0.16667' in bars['ZZ Khách C'][0] and '0.5 *' in bars['ZZ Khách C'][1]
    assert bars['ZZ Khách C'][2:4] == ['ZZ Khách C', '1đ']                  # whole name + nights
    assert bars['ZZ Khách B'][2:4] == ['ZZ Khách B', '2đ · chưa thu · 1tr']
    assert bars['ZZ Khách D'][2:5] == ['ZZ Khách D', '1đ', 'bc-bar b3 pd']  # not placed yet: dashed amber
    assert '0.5 *' in bars['ZZ Khách D'][0] and '0.83333' in bars['ZZ Khách D'][1]
    assert o['selSlots'] == 3 and o['selHead'] == ['Hôm nay']
    # 💲 what a guest pays (blue under the price; 'không bán' when Booking's grid sells it but the public page does not)
    assert o['gp'] == ['713k', 'không bán']
    # v5 (owner Dec 14 "trên điện thoại tôi không thấy … rõ ràng đầy đủ hơn"): names on their own line (never cut), a legend,
    # the property button = the apartment, today's details open by themselves, the day = a table, the panel docked
    assert o['labels'][:3] == ['🏠 Trong app khách / 2 phòng · ↓ đến ↑ trả · chạm = chi tiết', 'Room 1', 'Room 2']
    assert o['chips'] == ['ZZ Apt1'] and o['dayFirst'] == 'open' and o['docked'] is True
    assert o['bt'][0] == ['Room 1−28% Late Escape + Genius · không hoàn tiền · gói 792k trả tại chỗ', '1tr', '713k990k', '1']
    assert o['bt'][1] == ['Room 2', '1tr', '—', 'Hết']
    assert 'Khách đang trả: 713k' in o['act'] and 'Tiền phòng1.000.000đ/đêm · tổng 2.000.000đ · chưa thu' in o['guest']


def test_bkcal_click_the_rooms_day_cell():
    """Owner Dec 14 00:25: "nhấp thẳng vào cái giá tiền của ngày hôm đó của phòng đó … nhiều ngày thì … nút màu xanh … kéo
    sang" — 1.81 selects the room + days by clicking that room's day cell on the grid and dragging the selection's grip,
    on the REAL English page (tests/bkcal_cell_check.js plays Booking's answer). Lưu only when the panel works on THAT room
    only (its own boxes) and the field shows exactly the days."""
    import json
    node = shutil.which('node')
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if not node or subprocess.run([node, '-e', "require('jsdom')"], cwd=root, capture_output=True).returncode:
        pytest.skip('node + jsdom not installed')
    r = subprocess.run([node, os.path.join(root, 'tests', 'bkcal_cell_check.js')], cwd=root, capture_output=True, text=True, encoding='utf-8')
    assert r.returncode == 0, r.stderr
    o = json.loads(r.stdout)
    c1 = o['close1']
    assert c1['ok'] and c1['saved'] == 1 and c1['why'] == ''
    assert c1['field'] == '14 Dec 2026 – 14 Dec 2026' and c1['rooms'] == ['1698025203'] and c1['closed'] is True
    p3 = o['price3']
    assert p3['ok'] and p3['saved'] == 1 and p3['field'] == '15 Dec 2026 – 17 Dec 2026'
    assert p3['rooms'] == ['1698025201'] and p3['price'] == '1500000' and p3['closed'] is False
    assert any('nút xanh' in t for t in p3['trace'])                       # the blue grip was dragged
    assert o['far']['saved'] == 0 and o['far']['why']                      # last day off screen + no typing → stop
    w = o['wrong']
    assert w['saved'] == 0 and 'không chỉ còn phòng này' in ' '.join(w['trace'])   # Booking on another room → no Lưu



def test_bkcal_new_calendar_popover():
    """Owner Dec 14 22:01, job 165 'không mở được khung "Ngày & giá"' ("vẫn ko thể nào lấy đc … đảm bảo ko xảy ra bất kì lỗi
    nào nữa"): Booking's NEW calendar has no side panel — a click / drag on the room's row opens a popover over the grid.
    1.83 on the REAL failure page (bk_cal_snaps 56, Vietnamese) + the REAL popover (snap 53), Booking's answer played by
    tests/bkcal_pop_check.js: the base rate row (the one that can be typed), the popover checked for room + rate + exact
    days before anything is typed, every field read back, Save once per screenful of days; anything else → Cancel."""
    import json
    node = shutil.which('node')
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if not node or subprocess.run([node, '-e', "require('jsdom')"], cwd=root, capture_output=True).returncode:
        pytest.skip('node + jsdom not installed')
    r = subprocess.run([node, os.path.join(root, 'tests', 'bkcal_pop_check.js')], cwd=root, capture_output=True, text=True, encoding='utf-8')
    assert r.returncode == 0, r.stderr
    o = json.loads(r.stdout)
    assert o['oldUiOld'] is True and o['oldUiNew'] is False                 # the old page keeps the panel way
    assert o['rows'] == {'name': 'Ban Công Hàng Bạc', 'base': 'Fully flexible', 'status': True, 'sell': True,
                         'rates': ['Fully flexible:31', 'Hoàn toàn linh động:0', 'Weekly rate:0', 'Early booker rate plan (15+ days):0']}
    assert o['grid'] == [['1649627501', 'Ban Công Hàng Bạc', 31], ['1649627502', 'Sofa Hàng Bạc', 31]]
    assert o['dates'] == ['2026-12-15|2026-12-19'] * 5 + ['2026-12-15']       # EN, VI "tháng", VI "thg", d/m/y, US
    assert o['name'] == 'One-Bedroom Apartment'                              # real 17866134 title + its buttons
    p1 = o['price1']                                                         # job 165 exactly
    assert p1['ok'] and p1['why'] == '' and p1['before'] == 1 and len(p1['saved']) == 1
    assert p1['saved'][0] == {'room': 'Ban Công Hàng Bạc', 'rate': 'Fully flexible', 'range': '15 tháng 12, 2026 – 15 tháng 12, 2026',
                              'price': '650000', 'sell': '', 'open': True, 'closed': False}
    p3 = o['price3']
    assert p3['ok'] and [x['range'] for x in p3['saved']] == ['15 Dec 2026 – 17 Dec 2026'] and p3['saved'][0]['price'] == '820000'
    assert o['sell']['ok'] and o['sell']['saved'][0]['room'] == 'Sofa Hàng Bạc' and o['sell']['saved'][0]['sell'] == '2'
    assert o['sell']['saved'][0]['price'] == '1150000'                       # the price box left as Booking had it
    d = o['dry']
    assert d['ok'] and d['saved'] == [] and d['cancels'] == 1 and not d['left']   # dry run: checked, Cancel, never Save
    for k, why in (('wrongRoom', 'không ghi phòng'), ('wrongDays', 'đang là ngày'), ('keepClosed', 'không Lưu để khỏi đổi Mở/Đóng'),
                   ('noPop', 'không hiện khung sửa'), ('openGuard', 'chưa được kiểm tra xong')):
        assert o[k]['saved'] == [] and why in o[k]['why'] and not o[k]['left'], k
    lg = o['long']                                                           # 17 days on a narrow screen: 2 screenfuls
    assert lg['ok'] and lg['parts'] == ['2026-12-15→2026-12-30', '2026-12-31→2026-12-31']
    assert all(x['price'] == '700000' for x in lg['saved']) and len(lg['saved']) == 2



def test_bkcal_new_calendar_bulk_edit_window():
    """1.83, dry runs 173 + 178 on the real pages (Dec 14 23:17): on the new calendar a CLICK on a day only opens Booking's
    in-cell editor; the room's "Chỉnh sửa đồng loạt" window works for any days. On the real failure page + the real window
    (tests/bkcal_modal_check.js plays Booking): this room's tab, Từ / Đến, all 7 weekdays, then ONE form per change (Giá /
    Phòng để bán / Trạng thái phòng = Mở phòng · Đóng phòng) with its own "Thay đổi sẽ được thực hiện cho khoảng thời gian"
    line checked = exactly the days; a price never touches Mở/Đóng; anything else → the window closed, nothing saved;
    dates that do not take → a drag's popover for 2+ days."""
    import json
    node = shutil.which('node')
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if not node or subprocess.run([node, '-e', "require('jsdom')"], cwd=root, capture_output=True).returncode:
        pytest.skip('node + jsdom not installed')
    r = subprocess.run([node, os.path.join(root, 'tests', 'bkcal_modal_check.js')], cwd=root, capture_output=True, text=True, encoding='utf-8')
    assert r.returncode == 0, r.stderr
    o = json.loads(r.stdout)
    line = 'Thay đổi sẽ được thực hiện cho khoảng thời gian: '
    p1 = o['price1']                                                         # job 165 exactly
    assert p1['ok'] and p1['before'] == 1 and p1['closed'] == 1 and not p1['left']
    assert p1['saved'] == [{'form': 'price-input-0', 'value': '650000', 'rate': '66857711|0', 'from': '2026-12-15', 'until': '2026-12-15',
                            'copy': line + '15 tháng 12, 2026 – 15 tháng 12, 2026', 'tab': 'Ban Công Hàng Bạc', 'days': 7}]
    c3 = o['close3']['saved']
    assert o['close3']['ok'] and len(c3) == 1 and c3[0]['form'] == 'status' and c3[0]['value'] == 'false'
    assert c3[0]['copy'] == line + '20 tháng 12, 2026 – 22 tháng 12, 2026'
    o1 = o['open1']['saved']                                                 # a day after the window's own end (13/1)
    assert o['open1']['ok'] and o1[0]['value'] == 'true' and o1[0]['tab'] == 'Sofa Hàng Bạc' and o1[0]['from'] == o1[0]['until'] == '2027-01-20'
    assert o['sell']['ok'] and o['sell']['saved'][0]['form'] == 'single-rts-input' and o['sell']['saved'][0]['value'] == '2'
    d = o['dry']
    assert d['ok'] and d['saved'] == [] and d['resets'] == 3 and d['parts'] == ['status', 'sell', 'price'] and not d['left']
    assert o['altName']['ok'] and o['altName']['saved'][0]['tab'] == 'Balcony Hang Bac'
    for k, why in (('wrongRoom', 'không có thẻ phòng'), ('otherName', 'không có thẻ phòng'), ('copyOff', 'dòng ngày'),
                   ('stuck1', 'không đặt được ngày'), ('noModalClose', 'không mở ra')):
        assert o[k]['saved'] == [] and o[k]['pops'] == [] and why in o[k]['why'] and not o[k]['left'], k
    s3 = o['stuck3']                                                         # dates stuck, 3 days → a drag's popover
    assert s3['ok'] and s3['saved'] == [] and s3['pops'] == [{'range': '15 tháng 12, 2026 – 17 tháng 12, 2026', 'price': '650000'}]


@pytest.mark.db_write
def test_bkcal_guest_prices_job_and_save(client, app_module, db, prop, monkeypatch):
    """Owner Dec 14: 'có cách nào để lấy luôn cái giá mà được hiện tại đang hiển thị trên booking' — POST {pub} = ONE job
    (≤ 14 nights, from today), the extension's night of the public page → bk_cal_pub (room types not offered → avail
    false), the page address kept, GET returns it; owner orders are taken before guest-price reads."""
    monkeypatch.setattr(app_module, 'mail_notify', lambda _db, m: None)     # never a real Zalo line from a test
    today = app_module._vn_now().date()
    db.session.execute(text("""INSERT INTO bk_cal_rooms (hotel_id, room_id, name, pos, seen_at) VALUES
        (:h, :r1, 'ZZ R1', 0, NOW()), (:h, :r2, 'ZZ R2', 1, NOW())"""), {'h': HID, 'r1': ROOM, 'r2': HID + '02'})
    db.session.commit()
    try:
        j = client.post('/api/moi/bkcal', json={'hotel_id': HID, 'pub': True, 'from': str(today - timedelta(days=3)),
                                                'to': str(today + timedelta(days=40))}).get_json()
        assert j['success']
        again = client.post('/api/moi/bkcal', json={'hotel_id': HID, 'pub': True}).get_json()
        assert again['job'] == j['job']                                  # one waiting job per property
        r = db.session.execute(text("SELECT kind, d_from, d_to FROM bk_cal_jobs WHERE id = :i"), {'i': j['job']}).fetchone()
        assert r[0] == 'pub' and r[1] == today and r[2] == today + timedelta(days=13)
        d = str(today + timedelta(days=1))
        rates = [{'plan': 'Saver', 'now': 712800, 'was': 990000, 'off': 28, 'nonref': True,
                  'deals': [{'t': 'Promotions', 'n': 'Late Escape Deal', 'v': 178200}, {'t': 'Genius', 'n': 'Genius discount', 'v': 99000}]},
                 {'plan': 'Pay at Property', 'now': 792000, 'was': 1100000, 'pay_at': True}]
        body = {'job': j['job'], 'hotel_id': HID, 'day': d, 'path': '/hotel/vn/zz-test.html',
                'rooms': [{'room_id': ROOM, 'name': 'Suite with Terrace', 'left': 1, 'rates': rates},
                          {'room_id': '1234567801', 'name': 'other property', 'rates': rates}]}
        assert client.post('/api/ext/bkcal_pub', json=body).get_json() == {'success': True, 'rooms': 1, 'none': 1}
        g = client.get(f'/api/moi/bkcal?hotel_id={HID}&from={today}&to={today + timedelta(days=13)}').get_json()
        p1, p2 = g['pub'][ROOM][d], g['pub'][HID + '02'][d]
        assert p1['avail'] and p1['price'] == 712800 and p1['was'] == 990000 and p1['left'] == 1 and len(p1['rates']) == 2
        assert p1['rates'][0]['deals'][1]['n'] == 'Genius discount' and p1['rates'][0]['nonref'] is True
        assert p2['avail'] is False and p2['price'] is None
        assert app_module._bkcal_pub_path(db, HID) == '/hotel/vn/zz-test.html'
        # no room at all that night (#no_availability_msg)
        assert client.post('/api/ext/bkcal_pub', json={'job': j['job'], 'hotel_id': HID, 'day': d, 'none': True}).get_json()['none'] == 2
        assert app_module._bkcal_pub(db, HID, today, today + timedelta(days=2))[ROOM][d]['avail'] is False
        # an owner order waiting → given to the PC before the guest-price read
        db.session.execute(text("""INSERT INTO bk_cal_jobs (kind, hotel_id, room_id, d_from, d_to, set_open, created_at)
            VALUES ('set', :h, :r, :a, :a, false, :now)"""), {'h': HID, 'r': ROOM, 'a': today + timedelta(days=2), 'now': app_module._vn_now()})
        db.session.commit()
        t = client.post('/api/ext/bkcal_jobs', json={'hotels': [HID], 'take': False}).get_json()['jobs'][0]
        assert t['kind'] == 'set'
        db.session.execute(text("DELETE FROM bk_cal_jobs WHERE hotel_id = :h AND kind = 'set'"), {'h': HID})
        db.session.commit()
        t = client.post('/api/ext/bkcal_jobs', json={'hotels': [HID]}).get_json()['jobs'][0]
        assert t['kind'] == 'pub' and t['pub_path'] == '/hotel/vn/zz-test.html' and t['from'] == str(today)
    finally:
        db.session.execute(text("DELETE FROM bk_cal_pub WHERE hotel_id = :h"), {'h': HID})
        v = app_module._zbot_get(db, 'bkcal_pub_path', {}) or {}
        if HID in v:
            v.pop(HID)
            app_module._zbot_put(db, 'bkcal_pub_path', v)
        db.session.commit()


def test_bkcal_reads_the_public_page():
    """1.82 chrome_extension/bkpub.js on the trimmed REAL public page (17144562, night 15→16 Dec, 2 adults): per room type
    (Booking's room id = the extranet's) every rate plan — the guest's price now, the struck price, the deals, non-refundable
    / pay at the property; a night with no room says so; the property's page is found by searching its id."""
    import json
    node = shutil.which('node')
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if not node or subprocess.run([node, '-e', "require('jsdom')"], cwd=root, capture_output=True).returncode:
        pytest.skip('node + jsdom not installed')
    r = subprocess.run([node, os.path.join(root, 'tests', 'bkpub_check.js')], cwd=root, capture_output=True, text=True, encoding='utf-8')
    assert r.returncode == 0, r.stderr
    o = json.loads(r.stdout)
    assert [x['room_id'] for x in o['rooms']] == ['1714456203', '1714456201'] and o['hotel'] == '17144562' and not o['none']
    s1, s2 = o['rooms'][0]['rates']
    assert o['rooms'][0]['name'] == 'Suite with Terrace' and o['rooms'][0]['left'] == 1
    assert (s1['now'], s1['was'], s1['off'], s1['nonref'], s1['plan'], s1['member']) == (712800, 990000, 28, True, 'Saver', True)
    assert [d['n'] for d in s1['deals']] == ['Late Escape Deal', 'Genius discount'] and s1['deals'][0]['v'] == 178200
    assert (s2['now'], s2['was'], s2['nonref'], s2['pay_at']) == (792000, 1100000, False, True)
    assert o['rooms'][1]['rates'][0]['occ'] == 4 and o['rooms'][1]['rates'][0]['member'] is False
    assert o['soldout'] == {'rooms': 0, 'none': True, 'hotel': '17144562'}
    assert o['urls'][0].startswith('https://www.booking.com/searchresults.html?dest_id=17144562&dest_type=hotel&checkin=2026-12-31&checkout=2027-01-01&group_adults=2')
    assert o['urls'][1].startswith('https://www.booking.com/hotel/vn/x.html?checkin=2026-12-31&checkout=2027-01-01')
    assert o['nights'] == ['2026-12-30', '2026-12-31', '2027-01-01', '2027-01-02']


def test_bkcal_view_for_rows_on_booking_page(client, app_module, db, prop):
    """1.84 owner Dec 19: 'làm những cái dòng … tình trạng phòng so với app thực tế … và cái giá hiển thị của khách lên
    cái trang Booking này luôn' — /api/ext/bkcal_view gives the extension the app's free rooms per day + guest prices and
    queues ONE guest-price read when they are missing (never again within 2 h unless the owner taps ↻)."""
    today = app_module._vn_now().date()
    db.session.execute(text("""INSERT INTO bk_cal_pub (hotel_id, room_id, day, avail, price, was, read_at)
        VALUES (:h, :r, :d, TRUE, 612000, 765000, NOW())"""), {'h': HID, 'r': ROOM, 'd': today})
    db.session.commit()
    body = {'hotel_id': HID, 'from': str(today), 'to': str(today + timedelta(days=20))}
    j = client.post('/api/ext/bkcal_view', json=body).get_json()
    assert j['success'] and j['pub'][ROOM][str(today)]['price'] == 612000
    assert j['pub_job']                                              # 13 nights never read → one read queued
    assert client.post('/api/ext/bkcal_view', json=body).get_json()['pub_job'] == j['pub_job']
    r = db.session.execute(text("SELECT kind, d_from, d_to FROM bk_cal_jobs WHERE id = :i"), {'i': j['pub_job']}).fetchone()
    assert r[0] == 'pub' and r[1] == today and r[2] == today + timedelta(days=13)
    db.session.execute(text("UPDATE bk_cal_jobs SET status = 'fail' WHERE id = :i"), {'i': j['pub_job']})
    db.session.commit()
    assert client.post('/api/ext/bkcal_view', json=body).get_json()['pub_job'] is None   # just tried → not every poll
    again = client.post('/api/ext/bkcal_view', json={**body, 'pub': True}).get_json()['pub_job']
    assert again and again != j['pub_job']                           # the owner's ↻
    past = client.post('/api/ext/bkcal_view', json={'hotel_id': HID, 'from': '2020-01-01', 'to': '2020-01-05'}).get_json()
    assert past['success'] and past['pub_job'] is None               # old days: nothing to read


def test_bkover_rows_on_real_booking_calendar():
    """1.84: chrome_extension/bkover.js draws 🏠 App thực tế + 💲 Khách thấy under every room type of the REAL English
    calendar page, one cell per Booking day, red when Booking sells more than the app has free, amber when the app has
    free rooms and Booking sells none; bkcal.js still reads the same grid (tests/bkover_check.js, jsdom)."""
    import json
    node = shutil.which('node')
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if not node or subprocess.run([node, '-e', "require('jsdom')"], cwd=root, capture_output=True).returncode:
        pytest.skip('node + jsdom not installed')
    r = subprocess.run([node, os.path.join(root, 'tests', 'bkover_check.js')], cwd=root, capture_output=True, text=True, encoding='utf-8')
    assert r.returncode == 0, r.stderr
    o = json.loads(r.stdout)
    # 1.84.1 owner: 'tách riêng ra, lấy 4 cái phòng ở trên web app tạo thành một cái ô riêng' → ONE box above the room types
    assert o['boxes'] == 1 and o['boxFirst'] and o['title'] == '🛏️ Phòng trong app · 25 Hội Vũ'
    assert o['lines'][:4] == ['P.101', 'P.102trùng khách!', 'P.201', 'P.202'] and o['lines'][4].endswith('Chưa xếp')
    assert o['cells'] == o['bookingDays'] == 31
    assert o['sell13'] == 1 and 'bad' in o['d13'] and o['d13t'] == 'Bk bán 1!đầy'      # 3 placed + 1 unplaced = full
    assert ' ok' in o['d14'] and o['d14t'] == 'trống 9↑1' and o['d15'][0] and o['d15'][2]
    assert [b[:3] for b in o['bars']] == [['P.101', 'Anna Smith', 'hp-ov-bar'], ['P.102', 'Tom Lee', 'hp-ov-bar'],
                                          ['P.102', 'Kim Park', 'hp-ov-bar clash'], [o['lines'][4], 'Wait Guest', 'hp-ov-bar pd']]
    assert o['bars'][0][3] == '3 đêm · chưa thu · 900k/đêm' and o['free101'] == ['2026-12-15', '2026-12-16']
    assert o['anna'] and o['anna'][1] != '0px'
    assert o['perType'] == [[1, 0]] * 4                                  # 💲 under each room type, no app row there
    assert o['pub13'] == '612k765k' and o['pub14'] == 'Khách: hết' and o['pubOther'] == '—'
    assert o['sticky'] and o['noTestIds'] == 0 and o['sameRead'] and o['twice'] == [1, 4]
    man = open(os.path.join(root, 'chrome_extension', 'manifest.json'), encoding='utf-8').read()
    assert '"bkover.js"' in man


def test_bkcal_open_reads_all_properties(client, app_module, db, prop, monkeypatch):
    """Owner Dec 19: 'mỗi lần mà tôi bấm vào giá booking … cần phải đọc lại tất cả các trang một lần luôn … cho từng nhiều
    căn … và cần phải đọc ít nhất là 7 ngày gần nhất' — POST {all} queues, for every open property, one calendar read + one
    guest-price read of the next 7 nights; nothing twice while waiting, nothing for a hidden property.
    Only the throwaway property is offered (a test must never make the real PC read real properties)."""
    hidden = {'hotel_id': '99900002', 'name': 'ZZ hidden', 'rooms': [], 'hidden': True}
    monkeypatch.setattr(app_module, '_bkcal_props', lambda _db: [{'hotel_id': HID, 'name': 'ZZ TEST Prop', 'rooms': []}, hidden])
    today = app_module._vn_now().date()
    j = client.post('/api/moi/bkcal', json={'all': True}).get_json()
    assert j['success'] and (j['read'], j['pub']) == (1, 1)
    rows = db.session.execute(text("SELECT kind, d_from, d_to FROM bk_cal_jobs WHERE hotel_id = :h ORDER BY kind"), {'h': HID}).fetchall()
    assert [r[0] for r in rows] == ['pub', 'read']
    assert rows[0][1] == today and (rows[0][2] - rows[0][1]).days + 1 == app_module.BKCAL_ALL_NIGHTS >= 7
    again = client.post('/api/moi/bkcal', json={'all': True}).get_json()
    assert (again['read'], again['pub']) == (0, 0)                   # already waiting → not twice
    assert not db.session.execute(text("SELECT 1 FROM bk_cal_jobs WHERE hotel_id = '99900002'")).fetchone()
    js = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'static', 'js', 'bkcal.js'), encoding='utf-8').read()
    assert "post('/api/moi/bkcal', { all: true })" in js


@pytest.mark.db_write
def test_bkcal_close_all_rooms_when_app_full(client, app_module, db, prop):
    """🔒 owner Dec 23 ("lịch đang full hết rồi, nhưng khách vô tình hủy thì lịch vẫn mở ra … khi app full hết rồi thì tạo
    cho tôi một cái nút … đóng tất cả các phòng luôn"): one tap → every room type Đóng on the nights given, consecutive
    nights = one order per room type, a room type already Đóng on all of them is left; tapped twice = the same orders."""
    today = app_module._vn_now().date()
    d = [(today + timedelta(days=i + 2)).isoformat() for i in range(5)]
    R2 = '9990000102'
    client.post('/api/ext/bkcal_grid', json={'hotel_id': HID, 'rooms': [
        {'room_id': ROOM, 'name': 'ZZ Room A', 'days': [{'d': x, 'status': 'Đặt được', 'to_sell': 1, 'booked': 0,
                                                         'prices': {'Standard Rate': 900000}} for x in d]},
        {'room_id': R2, 'name': 'ZZ Room B', 'days': [{'d': x, 'status': 'Đã đóng' if i in (1, 2) else 'Đặt được', 'to_sell': 1,
                                                       'booked': 0, 'prices': {'Standard Rate': 900000}} for i, x in enumerate(d)]}]})
    r = client.post('/api/moi/bkcal', json={'hotel_id': HID, 'close_all': True, 'days': [d[4], d[1], d[2]]}).get_json()
    assert r['success'] and len(r['jobs']) == 3 and r['already'] == 1 and r['ranges'] == 2, r
    rows = db.session.execute(text("""SELECT room_id, d_from, d_to, set_open FROM bk_cal_jobs WHERE hotel_id = :h AND kind = 'set'
        ORDER BY room_id, d_from"""), {'h': HID}).fetchall()
    got = [(x[0], x[1].isoformat(), x[2].isoformat(), x[3]) for x in rows]
    assert got == [(ROOM, d[1], d[2], False), (ROOM, d[4], d[4], False), (R2, d[4], d[4], False)]
    again = client.post('/api/moi/bkcal', json={'hotel_id': HID, 'close_all': True, 'days': [d[1], d[2], d[4]]}).get_json()
    assert sorted(again['jobs']) == sorted(r['jobs'])
    assert not client.post('/api/moi/bkcal', json={'hotel_id': HID, 'close_all': True, 'days': []}).get_json()['success']
    assert not client.post('/api/moi/bkcal', json={'hotel_id': HID, 'close_all': True,
                                                   'days': [(today - timedelta(days=1)).isoformat()]}).get_json()['success']
    assert isinstance(client.get('/api/moi/bkcal?full=1').get_json()['full'], dict)
    # Booking's rooms still for sale (same rule as the sheet): unknown room → None, closed / sold out → 0
    rooms = [{'room_id': 'a'}, {'room_id': 'b'}]
    sell = app_module._bkcal_sell
    assert sell(rooms, {'a': {'x': {'status': 'open', 'to_sell': 2}}, 'b': {'x': {'status': 'closed', 'to_sell': 1}}}, 'x') == 2
    assert sell(rooms, {'a': {'x': {'status': 'open', 'to_sell': 2}}}, 'x') is None
    assert sell(rooms, {'a': {'x': {'status': None, 'to_sell': 0}}, 'b': {'x': {'status': 'soldout', 'to_sell': 0}}}, 'x') == 0


def test_closed_properties_are_read_too_and_each_account_has_its_turn(app_module):
    """Owner Dec 27: "căn hộ đã đóng nhưng vẫn còn khách … cũng phải check lại lượng khách tới" — Hội Vũ was closed on Booking
    on 23/12 and its list was not read for 4 days; and the 3rd Booking account answered "Lấy khách" in the main one's place."""
    node = shutil.which('node')
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if node:
        r = subprocess.run([node, os.path.join(root, 'tests', 'month_closed_check.js')], cwd=root, capture_output=True, text=True, encoding='utf-8')
        assert r.returncode == 0 and 'ALL OK' in r.stdout, r.stderr
    assert [app_module._mai_acc(None, h) for h in (['17144562'], ['16980252', '17866134'], ['17868176', '17948224'])] == ['tn', 'chung', '25hv']
