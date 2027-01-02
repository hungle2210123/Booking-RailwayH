"""/moi — the new phone-first app (owner, Oct 26). Old pages stay; data and actions are shared with them."""
import pathlib
import pytest
from sqlalchemy import text


def test_desk_page(client):
    """/may-tinh (desktop app) renders, and /api/moi/data looks further ahead with ?ahead=."""
    r = client.get('/may-tinh')
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and 'Hotel Pro — máy tính' in html and 'journey.js' in html and 'photo_import.js' in html and 'viewRev' in html
    assert 'photo_import.js' in client.get('/moi').get_data(as_text=True) and client.get('/static/js/photo_import.js').status_code == 200
    d = client.get('/api/moi/data?ahead=60').get_json()
    assert d['success'] and all(b['ci'] < (__import__('datetime').date.fromisoformat(d['today']) + __import__('datetime').timedelta(days=60)).isoformat()
                                for b in d['bookings'])


def test_moi_page_and_data(client):
    assert client.get('/moi').status_code == 200
    d = client.get('/api/moi/data').get_json()
    assert d['success'] and d['apartments'] and d['steps'] and d['collectors'] == ['LOC LE', 'THAO LE']
    assert sum(a['rooms'] for a in d['apartments']) >= 10
    for b in d['bookings'][:20]:
        assert {'id', 'ci', 'co', 'nights', 'total', 'per_night', 'apt', 'room_no', 'confirmed', 'sent', 'next',
                'unreach', 'replied', 'eta', 'paid', 'claimed', 'tb'} <= set(b)


@pytest.mark.db_write
def test_moi_room_numbers(client, db, booking):
    """Room N of an apartment: saved with the apartment, a second guest on the same nights is refused (409) unless
    forced, another room is fine, and changing the apartment elsewhere clears the room number."""
    a = booking(guest_name='ZZ Room A', checkin_date='2030-02-01', checkout_date='2030-02-03')
    b = booking(guest_name='ZZ Room B', checkin_date='2030-02-02', checkout_date='2030-02-04')
    apt = client.get('/api/moi/data').get_json()['apartments'][0]['id']
    assert client.post('/api/moi/room', json={'booking_id': a, 'apartment_id': apt, 'room_no': 1}).get_json()['success']
    r = client.post('/api/moi/room', json={'booking_id': b, 'apartment_id': apt, 'room_no': 1})
    assert r.status_code == 409 and 'ZZ Room A' in r.get_json()['error']
    assert client.post('/api/moi/room', json={'booking_id': b, 'apartment_id': apt, 'room_no': 2}).get_json()['success']
    row = db.session.execute(text("SELECT actual_apartment, room_no FROM bookings WHERE booking_id = :b"), {'b': b}).fetchone()
    assert row == (str(apt), 2)
    assert client.post('/api/moi/room', json={'booking_id': b, 'apartment_id': apt, 'room_no': 99}).status_code == 400
    other = [x['id'] for x in client.get('/api/moi/data').get_json()['apartments'] if x['id'] != apt][0]
    client.post('/api/set_actual_apartment', json={'booking_id': b, 'actual_apartment': str(other)})
    db.session.expire_all()
    assert db.session.execute(text("SELECT room_no FROM bookings WHERE booking_id = :b"), {'b': b}).scalar() is None
    # owner, Nov 20: "↩ Bỏ xếp căn" → back to "Chưa xếp căn" (apartment AND room cleared)
    assert client.post('/api/set_actual_apartment', json={'booking_id': a, 'actual_apartment': ''}).get_json()['success']
    db.session.expire_all()
    assert db.session.execute(text("SELECT actual_apartment, room_no FROM bookings WHERE booking_id = :b"), {'b': a}).fetchone() == (None, None)


@pytest.mark.db_write
def test_moi_replied_mark(client, booking):
    """"Khách đã trả lời" is a journey_log mark (not a message): accepted and shown as replied."""
    bid = booking(checkin_date='2030-02-10', checkout_date='2030-02-12')
    assert client.post('/api/journey/sent', json={'booking_id': bid, 'step': 'replied', 'sent': True}).get_json()['success']
    from core import journey as J
    assert 'replied' in J.NOT_A_MESSAGE


@pytest.mark.db_write
def test_moi_add_booking_and_eta(client, db, throwaway):
    """➕ on /moi saves through /api/booking_from_photo/save (+ apartment), and the arrival time shows in /api/moi/data."""
    bid = throwaway()
    r = client.post('/api/booking_from_photo/save', json={'booking_id': bid, 'guest_name': 'ZZ Moi Add', 'checkin_date': '2030-03-01',
                                                          'checkout_date': '2030-03-03', 'listing': 'Studio Test', 'room_amount': '1200000'}).get_json()
    assert r['success'] and r['booking_id'] == bid
    apt = client.get('/api/moi/data').get_json()['apartments'][0]['id']
    assert client.post('/api/set_actual_apartment', json={'booking_id': bid, 'actual_apartment': str(apt)}).get_json()['success']
    assert client.post('/api/arrival_times', json={'booking_id': bid, 'estimated_arrival': '20:30'}).get_json()['success']
    row = db.session.execute(text("SELECT actual_apartment, room_amount FROM bookings WHERE booking_id = :b"), {'b': bid}).fetchone()
    assert row[0] == str(apt) and float(row[1]) == 1200000
    db.session.execute(text("DELETE FROM arrival_times WHERE booking_id = :b"), {'b': bid}); db.session.commit()


@pytest.mark.db_write
def test_moi_reminders(client, db, booking):
    """⏰ Nhắc việc on a guest: saved (Vietnam time), listed in /api/moi/data, ticked done, deleted."""
    bid = booking(checkin_date='2030-04-01', checkout_date='2030-04-03')
    r = client.post('/api/moi/reminder', json={'booking_id': bid, 'at': '2030-04-01T19:00', 'note': 'ZZ Phản hồi khách'}).get_json()
    assert r['success'] and r['id']
    try:
        rem = [x for x in client.get('/api/moi/data').get_json()['reminders'] if x['id'] == r['id']]
        assert rem and rem[0]['at'] == '2030-04-01T19:00' and not rem[0]['done']
        assert client.post('/api/moi/reminder', json={'id': r['id'], 'done': True}).get_json()['success']
        assert db.session.execute(text("SELECT done FROM moi_reminders WHERE id = :i"), {'i': r['id']}).scalar() is True
        assert client.post('/api/moi/reminder', json={'booking_id': bid, 'at': 'sai giờ'}).status_code == 400
    finally:
        client.post('/api/moi/reminder', json={'id': r['id'], 'delete': True})
    assert db.session.execute(text("SELECT count(*) FROM moi_reminders WHERE id = :i"), {'i': r['id']}).scalar() == 0


def test_moi_ics_for_iphone(client):
    """The alarm is a real text/calendar file from the server (iPhone ignores data: links): Vietnam time zone, an alarm,
    and the guest's details."""
    bid = client.get('/api/moi/data').get_json()['bookings'][0]['id']
    r = client.get(f'/api/moi/ics?b={bid}&at=2030-01-01T19:30&note=Ph%E1%BA%A3n%20h%E1%BB%93i%20kh%C3%A1ch&before=30')
    body = r.get_data(as_text=True)
    assert r.status_code == 200 and r.headers['Content-Type'].startswith('text/calendar')
    assert 'DTSTART;TZID=Asia/Ho_Chi_Minh:20300101T193000' in body and 'TRIGGER:-PT30M' in body and 'BEGIN:VALARM' in body
    assert f'Mã {bid}' in body and 'Phản hồi khách' in body
    assert client.get('/api/moi/ics?b=nope&at=2030-01-01T19:30').status_code == 404


@pytest.mark.db_write
def test_moi_calendar_subscription(client, booking):
    """📅 Kết nối Lịch iPhone: one webcal:// link; the feed lists open reminders (alarm at the time) with the guest's
    details, and refuses a wrong token."""
    f = client.get('/api/moi/feed').get_json()
    assert f['success'] and f['webcal'].startswith('webcal://') and f['webcal'].endswith('.ics')
    path = '/' + f['https'].split('/', 3)[3]
    bid = booking(guest_name='ZZ Feed Guest', checkin_date='2030-05-01', checkout_date='2030-05-03')
    rid = client.post('/api/moi/reminder', json={'booking_id': bid, 'at': '2030-05-01T21:15', 'note': 'ZZ Gọi lại khách'}).get_json()['id']
    try:
        body = client.get(path).get_data(as_text=True)
        assert 'BEGIN:VCALENDAR' in body and f'UID:moi-rem-{rid}@hotelpro' in body
        assert 'DTSTART;TZID=Asia/Ho_Chi_Minh:20300501T211500' in body and 'ZZ Gọi lại khách' in body and f'Mã {bid}' in body
    finally:
        client.post('/api/moi/reminder', json={'id': rid, 'delete': True})
    assert client.get('/cal/sai-token.ics').status_code == 404


@pytest.mark.db_write
def test_moi_edit_stay(client, db, booking):
    """Guest card: tap Ngày ở / Giá đêm / Tổng tiền → /api/moi/stay saves dates + total; checkout before check-in is
    refused, and new dates that overlap another guest in the same room need force."""
    a = booking(guest_name='ZZ Stay A', checkin_date='2030-06-01', checkout_date='2030-06-03')
    b = booking(guest_name='ZZ Stay B', checkin_date='2030-06-05', checkout_date='2030-06-07')
    r = client.post('/api/moi/stay', json={'booking_id': a, 'checkin_date': '2030-06-01', 'checkout_date': '2030-06-04', 'room_amount': 2964000}).get_json()
    assert r['success'] and r['nights'] == 3
    row = db.session.execute(text("SELECT checkout_date, room_amount FROM bookings WHERE booking_id = :b"), {'b': a}).fetchone()
    assert str(row[0])[:10] == '2030-06-04' and float(row[1]) == 2964000
    assert client.post('/api/moi/stay', json={'booking_id': a, 'room_amount': 3000000}).get_json()['success']   # total only
    assert client.post('/api/moi/stay', json={'booking_id': a, 'checkin_date': '2030-06-04', 'checkout_date': '2030-06-02'}).status_code == 400
    apt = client.get('/api/moi/data').get_json()['apartments'][0]['id']
    for bid in (a, b):
        assert client.post('/api/moi/room', json={'booking_id': bid, 'apartment_id': apt, 'room_no': 1}).get_json()['success']
    r = client.post('/api/moi/stay', json={'booking_id': a, 'checkout_date': '2030-06-06'})
    assert r.status_code == 409 and 'ZZ Stay B' in r.get_json()['error']
    assert client.post('/api/moi/stay', json={'booking_id': a, 'checkout_date': '2030-06-06', 'force': True}).get_json()['success']


@pytest.mark.db_write
def test_moi_past_nights_never_clash(client, booking):
    """Owner, Oct 30: Kim left today, Michael (arrived 2 days ago) was moved into the same room — the shared PAST night
    is history, not "Trùng khách"; shortening a stay that already overlaps someone is never blocked either."""
    from datetime import datetime, timedelta
    t = (datetime.utcnow() + timedelta(hours=7)).date()
    iso = lambda n: (t + timedelta(days=n)).isoformat()
    kim = booking(guest_name='ZZ Kim', checkin_date=iso(-4), checkout_date=iso(0))
    mike = booking(guest_name='ZZ Michael', checkin_date=iso(-2), checkout_date=iso(5))
    nxt = booking(guest_name='ZZ Next', checkin_date=iso(3), checkout_date=iso(6))
    d = client.get('/api/moi/data').get_json()
    busy = {(b['apt'], b['room_no']) for b in d['bookings'] if b['room_no'] and b['co'] > iso(0) and b['ci'] < iso(6)}
    free = [(a['id'], n) for a in d['apartments'] for n in range(1, a['rooms'] + 1) if (a['id'], n) not in busy]   # a room real guests don't use
    if not free:
        pytest.skip('every room has a real guest this week — nothing free to test on')
    apt, no = free[0]
    assert client.post('/api/moi/room', json={'booking_id': kim, 'apartment_id': apt, 'room_no': no}).get_json()['success']
    assert client.post('/api/moi/room', json={'booking_id': mike, 'apartment_id': apt, 'room_no': no}).get_json()['success']
    assert client.post('/api/moi/room', json={'booking_id': nxt, 'apartment_id': apt, 'room_no': no, 'force': True}).get_json()['success']
    # Michael overlaps "Next" from day 3 on; checking him out at day 3 removes nights — saved without asking
    assert client.post('/api/moi/stay', json={'booking_id': mike, 'checkout_date': iso(3)}).get_json()['success']
    # adding nights into "Next"'s stay asks
    assert client.post('/api/moi/stay', json={'booking_id': mike, 'checkout_date': iso(4)}).status_code == 409


@pytest.mark.db_write
def test_moi_cancelled_list(client, booking):
    """Owner, Oct 30: Báo hủy guests are listed on the day page (data['cancelled']) until 3 days after arrival, never in
    the normal list; undo (status '') puts them back."""
    from datetime import datetime, timedelta
    t = (datetime.utcnow() + timedelta(hours=7)).date()
    iso = lambda n: (t + timedelta(days=n)).isoformat()
    recent = booking(guest_name='ZZ Huy Gan', checkin_date=iso(-2), checkout_date=iso(1))
    old = booking(guest_name='ZZ Huy Cu', checkin_date=iso(-5), checkout_date=iso(-3))
    for bid in (recent, old):
        assert client.post('/api/set_checkin_status', json={'booking_id': bid, 'status': 'cancelling'}).get_json()['success']
    d = client.get('/api/moi/data').get_json()
    ids = [c['id'] for c in d['cancelled']]
    assert recent in ids and old not in ids and recent not in [b['id'] for b in d['bookings']]
    assert client.post('/api/set_checkin_status', json={'booking_id': recent, 'status': ''}).get_json()['success']
    d = client.get('/api/moi/data').get_json()
    assert recent not in [c['id'] for c in d['cancelled']] and recent in [b['id'] for b in d['bookings']]


@pytest.mark.db_write
def test_moi_room_names(client, db):
    """Rooms 1..N of an apartment can carry the owner's own name; empty = back to "Phòng N"; out-of-range refused."""
    apt = client.get('/api/moi/data').get_json()['apartments'][0]
    no = apt['rooms']
    old = apt['room_names'].get(str(no))
    try:
        r = client.post('/api/moi/room_name', json={'apartment_id': apt['id'], 'room_no': no, 'name': '  ZZ  Ban công  '}).get_json()
        assert r['success'] and r['name'] == 'ZZ Ban công'
        a2 = [a for a in client.get('/api/moi/data').get_json()['apartments'] if a['id'] == apt['id']][0]
        assert a2['room_names'][str(no)] == 'ZZ Ban công'
        assert client.post('/api/moi/room_name', json={'apartment_id': apt['id'], 'room_no': no + 1, 'name': 'x'}).status_code == 400
        assert client.post('/api/moi/room_name', json={'apartment_id': apt['id'], 'room_no': no, 'name': ''}).get_json()['name'] == f'Phòng {no}'
    finally:
        client.post('/api/moi/room_name', json={'apartment_id': apt['id'], 'room_no': no, 'name': old or ''})


@pytest.mark.db_write
def test_quick_custom_group(client):
    """Owner, Oct 30: Tin nhanh can get the owner's own groups — add, put a template in, rename, delete (templates stay)."""
    r = client.post('/api/quick/group', json={'action': 'add', 'title': 'ZZ Thuê xe'}).get_json()
    key = r['key']
    try:
        assert r['success'] and key.startswith('c')
        tid = client.get('/api/journey/templates').get_json()['templates'][0]['id']
        assert client.post('/api/quick/extra', json={'group': key, 'id': tid, 'on': True}).get_json()['success']
        html = client.get('/tin-nhanh').get_data(as_text=True)
        assert 'ZZ Thuê xe' in html and 'Mục mới' in html and 'Xóa mục' in html
        assert client.post('/api/quick/group', json={'action': 'rename', 'key': key, 'title': 'ZZ Xe máy'}).get_json()['success']
        assert 'ZZ Xe máy' in client.get('/tin-nhanh').get_data(as_text=True)
        assert client.post('/api/quick/group', json={'action': 'add', 'title': ''}).status_code == 400
    finally:
        assert client.post('/api/quick/group', json={'action': 'delete', 'key': key}).get_json()['success']
    assert 'ZZ Xe máy' not in client.get('/tin-nhanh').get_data(as_text=True)


@pytest.mark.db_write
def test_moi_split_stay(client, db, booking):
    """Owner, Nov 5: a guest moves rooms mid-stay → ✂ Tách phòng: [ci, at) stays, "<id>-p2" gets [at, co) in the new
    room; price and collected money shared by nights (totals unchanged); Booking re-imports don't undo it."""
    a = booking(guest_name='ZZ Tach', checkin_date='2030-07-01', checkout_date='2030-07-04', room_amount=3000000)
    apt = client.get('/api/moi/data').get_json()['apartments'][0]['id']
    nid = a + '-p2'
    try:
        r = client.post('/api/moi/split', json={'booking_id': a, 'at': '2030-07-02', 'apartment_id': apt, 'room_no': 2}).get_json()
        assert r['success'] and r['new_id'] == nid and r['nights'] == [1, 2] and r['amounts'] == [1000000, 2000000]
        rows = {x[0]: x[1:] for x in db.session.execute(text("""SELECT booking_id, checkin_date, checkout_date, room_amount, actual_apartment, room_no
            FROM bookings WHERE booking_id IN (:a, :n)"""), {'a': a, 'n': nid}).fetchall()}
        assert str(rows[a][1]) == '2030-07-02' and float(rows[a][2]) == 1000000
        assert str(rows[nid][0]) == '2030-07-02' and str(rows[nid][1]) == '2030-07-04' and float(rows[nid][2]) == 2000000
        assert rows[nid][3] == str(apt) and rows[nid][4] == 2
        assert client.post('/api/moi/split', json={'booking_id': a, 'at': '2030-07-05'}).status_code == 400
        # the extension's whole-stay dates no longer touch a split stay
        ex = app_module_existing(a)
        assert ex['split'] is True
    finally:
        db.session.execute(text("DELETE FROM journey_log WHERE booking_id = :n"), {'n': nid})
        db.session.execute(text("DELETE FROM bookings WHERE booking_id = :n"), {'n': nid})
        db.session.commit()


def app_module_existing(bid):
    import app as _app
    with _app.app.app_context():
        return _app._ext_existing(bid)


def test_clean_message_link(client):
    """Owner, Nov 5: the cleaners' message is short ("Dọn phòng thứ năm 5/11" / "Hàng Bạc: 102, 201") and has a secret
    plain-text link for an iPhone Shortcut that sends it at 8:00; a wrong token is refused."""
    f = client.get('/api/moi/feed').get_json()
    path = '/' + f['clean'].split('/', 3)[3]
    r = client.get(path)
    body = r.get_data(as_text=True)
    assert r.status_code == 200 and r.mimetype == 'text/plain' and body.startswith('Dọn phòng ')
    assert 'Khách đến' not in body and 'Hostel' not in body
    assert client.get(path + '?d=1').get_data(as_text=True).startswith('Dọn phòng ')
    assert client.get('/don-phong/sai.txt').status_code == 404


def test_zalo_bot_hook_and_send(client, monkeypatch):
    """Owner, Nov 5: the web sends the cleaning message into Zalo itself (Zalo Bot). The webhook refuses a wrong secret,
    remembers who messaged the bot, and 'Gửi thử' sends the cleaning text to that chat (Zalo API mocked)."""
    import app as appmod
    from core.models import db
    sent = []
    monkeypatch.setenv('ZALO_BOT_TOKEN', 'test-token')
    monkeypatch.setattr(appmod, '_zbot_call', lambda m, body=None, timeout=15: (sent.append((m, body)) or {'ok': True, 'result': {}}))
    with appmod.app.app_context():
        old = appmod._zbot_get(db, 'zbot_chats', {})
        last = appmod._zbot_get(db, 'zbot_last')
        sec = appmod._zbot_secret(db)
    try:
        ev = {'event_name': 'message.text.received', 'message': {'from': {'id': 'zz', 'display_name': 'ZZ TEST Cô'}, 'chat': {'id': 'zz-test-chat', 'chat_type': 'PRIVATE'}, 'text': 'hi'}}
        assert client.post('/zalo-bot/hook', json=ev, headers={'X-Bot-Api-Secret-Token': 'wrong'}).status_code == 403
        assert client.post('/zalo-bot/hook', json=ev, headers={'X-Bot-Api-Secret-Token': sec}).status_code == 200
        j = client.get('/api/moi/zbot').get_json()
        c = [x for x in j['chats'] if x['id'] == 'zz-test-chat']
        assert c and c[0]['on'] and c[0]['name'] == 'ZZ TEST Cô'
        sent.clear()
        assert client.post('/api/moi/zbot', json={'action': 'test', 'id': 'zz-test-chat'}).get_json()['success']
        assert sent[0][0] == 'sendMessage' and sent[0][1]['chat_id'] == 'zz-test-chat' and sent[0][1]['text'].startswith(('Dọn phòng', 'Hôm nay'))
    finally:
        with appmod.app.app_context():
            appmod._zbot_put(db, 'zbot_chats', old)
            if last is not None:
                appmod._zbot_put(db, 'zbot_last', last)
            else:
                db.session.execute(appmod.text("DELETE FROM moi_settings WHERE key = 'zbot_last'")); db.session.commit()


def test_zalo_bot_tick_reads_db_token(monkeypatch):
    """The 8:00 sender runs in a background thread (no app context): it must still find the token pasted in /moi."""
    import app as appmod
    from datetime import datetime as _dt
    calls = []

    class FakeDT(_dt):
        @classmethod
        def utcnow(cls):
            return _dt(2026, 11, 5, 1, 30)   # 8:30 in Vietnam
    monkeypatch.setattr(appmod, 'datetime', FakeDT)
    monkeypatch.delenv('ZALO_BOT_TOKEN', raising=False)
    real = appmod._zbot_token

    def tok():
        calls.append(1)
        return ''          # no token → no send, but it was asked inside the app context without crashing
    monkeypatch.setattr(appmod, '_zbot_token', tok)
    assert appmod.zbot_tick() is False and calls
    monkeypatch.setattr(appmod, '_zbot_token', real)
    with appmod.app.app_context():
        real()   # works inside the context


def test_staff_leave_and_extra_via_bot(client, monkeypatch):
    """Owner, Nov 6: a cleaner writes "mai em xin nghỉ" to the Zalo bot → waits → the owner answers "duyệt" → she is
    told, the other cleaner is asked to cover (numbers + letter A), and on that day the 8:00 message skips her and warns the other.
    The owner writing "hôm nay cô Dung dọn 2 phòng thêm 150" records 2 rooms / 150.000đ at once."""
    import app as appmod
    from datetime import timedelta
    from core.models import db
    sent = []
    monkeypatch.setenv('ZALO_BOT_TOKEN', 'test-token')
    monkeypatch.setattr(appmod, '_zbot_call', lambda m, body=None, timeout=15: (sent.append((m, body)) or {'ok': True, 'result': {}}))
    with appmod.app.app_context():
        old = appmod._zbot_get(db, 'zbot_chats', {})
        last = appmod._zbot_get(db, 'zbot_last')
        sec = appmod._zbot_secret(db)
        appmod._zbot_put(db, 'zbot_chats', {'zz-a': {'name': 'ZZTEST Dung Trần', 'on': False, 'role': 'staff'},
                                            'zz-b': {'name': 'ZZTEST Hường Nguyễn', 'on': False, 'role': 'staff'},
                                            'zz-o': {'name': 'ZZTEST Chủ', 'on': False, 'role': 'owner'}})
    H = {'X-Bot-Api-Secret-Token': sec}
    say = lambda cid, t: client.post('/zalo-bot/hook', json={'message': {'from': {'display_name': 'x'}, 'chat': {'id': cid, 'chat_type': 'PRIVATE'}, 'text': t}}, headers=H)
    to = lambda cid: [b['text'] for m, b in sent if m == 'sendMessage' and b['chat_id'] == cid]
    try:
        say('zz-a', 'mai em xin nghỉ ạ')
        assert 'chờ duyệt' in to('zz-a')[-1] and 'mai em xin nghỉ' in to('zz-o')[-1] and 'duyệt' in to('zz-o')[-1]
        j = client.get('/api/moi/staff').get_json()
        assert any(p['who'] == 'ZZTEST Dung Trần' and p['kind'] == 'leave' for p in j['pending'])
        say('zz-o', 'duyệt')
        assert 'Đã duyệt' in to('zz-a')[-1] and 'nhờ dọn giùm phòng của ZZTEST Dung' in to('zz-b')[-1] and '1a' in to('zz-b')[-1]
        assert any('Bot → ZZTEST Hường' in x for x in to('zz-o'))       # the owner sees what the cleaners got
        with appmod.app.app_context():
            tomorrow = appmod._vn_now().date() + timedelta(days=1)
            assert {c for c in appmod.staff_off_on(db, tomorrow) if c.startswith('zz-')} == {'zz-a'}   # real cleaners may be off too
            sent.clear()
            chats = appmod._zbot_get(db, 'zbot_chats', {})
            for k in chats: chats[k]['on'] = True
            appmod._zbot_put(db, 'zbot_chats', chats)
            appmod._zbot_send_clean(db, tomorrow)
            assert not to('zz-a') and to('zz-b')[0].startswith('⚠️ Hôm nay ZZTEST Dung Trần nghỉ')
        say('zz-o', 'hôm nay cô Dung dọn 2 phòng. Thêm 150')
        assert '2 phòng — 150.000đ' in to('zz-a')[-1] and '🎁' in to('zz-a')[-1]
        ppl = {x['id']: x for x in client.get('/api/moi/staff').get_json()['people']}
        assert ppl['zz-a']['extra_total'] >= 150000
        # money rule: a day off = −150k for her, +150k for the other (if in this month)
        import datetime as _dt
        tm = appmod._vn_now().date() + _dt.timedelta(days=1)
        if tm.month == appmod._vn_now().month:
            assert ppl['zz-a']['minus'] >= 150000 and any(c['day'] == tm.isoformat() for c in ppl['zz-b']['covers'])
        say('zz-o', 'Chị Hường xin nghỉ 6/11 nhé')            # the owner records a day off → approved at once
        assert 'Đã ghi' in to('zz-o')[-1] and 'Đã duyệt' in to('zz-b')[-1]
        with appmod.app.app_context():
            from datetime import date as _d
            assert 'zz-b' in appmod.staff_off_on(db, _d(appmod._vn_now().year, 11, 6))
        # both write the same day off → counted once (owner, Nov 6)
        say('zz-b', 'em xin nghỉ 6/11 ạ')
        assert 'duyệt rồi' in to('zz-b')[-1]
        say('zz-o', 'chị Hường nghỉ 6/11')
        assert 'đã có trong sổ' in to('zz-o')[-1]
        with appmod.app.app_context():
            n = db.session.execute(appmod.text("SELECT COUNT(*) FROM staff_log WHERE chat_id = 'zz-b' AND kind = 'leave' AND status = 'approved'")).scalar()
            assert n == 1
        say('zz-a', 'em nghỉ 20/11')                      # she asks, then the owner writes it → her request approved, one row
        say('zz-o', 'cô Dung nghỉ 20/11')
        with appmod.app.app_context():
            rows = db.session.execute(appmod.text("SELECT status FROM staff_log WHERE chat_id = 'zz-a' AND kind = 'leave' AND EXTRACT(DAY FROM day) = 20")).fetchall()
            assert [r[0] for r in rows] == ['approved']
        say('zz-b', 'abc xyz')
        assert 'chuyển lời' in to('zz-b')[-1] and 'Xin nghỉ' not in to('zz-b')[-1]     # no long menu (owner, Nov 12)
    finally:
        with appmod.app.app_context():
            db.session.execute(appmod.text("DELETE FROM staff_log WHERE chat_id LIKE 'zz-%'")); db.session.commit()
            appmod._zbot_put(db, 'zbot_chats', old)
            if last is not None:
                appmod._zbot_put(db, 'zbot_last', last)


def test_staff_parse_voice_dates():
    """Owner, Nov 6: "sáu tháng 11 chị Hương làm thêm 150" (voice typing) → 6/11, 150.000đ."""
    from datetime import date
    import app as appmod
    T = date(2026, 11, 6)
    for s, d, money in [('6/11 chị Hương làm thêm 150', date(2026, 11, 6), 150000),
                        ('sáu tháng 11 chị Hường làm thêm 150', date(2026, 11, 6), 150000),
                        ('chị Hường làm thêm 150 ngày 5 tháng 11', date(2026, 11, 5), 150000),
                        ('hôm qua cô Dung dọn 3 phòng thêm 200k', date(2026, 11, 5), 200000)]:
        assert appmod.staff_parse_days(s, T) == [d] and appmod.staff_parse_money(s) == money, s


def test_staff_mai_vs_mot_vs_mot():
    """Owner Dec 7: cô Dung "Mai xin nghỉ một ngày" (Mon 7/12) → the bot said "thứ tư 9/12": 'một' (one) folded to
    'mot' = 'mốt' (day after tomorrow). 'mai' = 8/12; only 'mốt' / 'ngày kia' = 9/12."""
    from datetime import date
    import app as appmod
    T = date(2026, 12, 7)
    for s, d in [('Mai xin nghỉ một ngày', date(2026, 12, 8)), ('mai em xin nghỉ', date(2026, 12, 8)),
                 ('mai nghi mot ngay', date(2026, 12, 8)), ('Em xin nghỉ một ngày mai', date(2026, 12, 8)),
                 ('mốt em xin nghỉ', date(2026, 12, 9)), ('nghỉ mốt nhé', date(2026, 12, 9)),
                 ('nghi mot', date(2026, 12, 9)), ('ngày kia em nghỉ', date(2026, 12, 9)),
                 ('Mốt xin nghỉ một ngày', date(2026, 12, 9)), ('em nghỉ một ngày thứ 4', date(2026, 12, 9)),
                 ('nghỉ một buổi hôm nay', date(2026, 12, 7))]:
        assert appmod.staff_parse_days(s, T) == [d], s
    assert appmod.staff_parse_days('em xin nghỉ một ngày', T) == []      # no day said → the bot asks which day


def test_quick_new_sentence_and_rename(client):
    """Owner, Nov 7: Tin nhanh — ✍️ write a new sentence right in a group, and 🏷 rename a sentence."""
    from sqlalchemy import text as _t
    from core.models import db
    import app as appmod
    a = client.post('/api/templates/add', json={'name': 'ZZ TEST câu mới', 'content': 'Hello ZZ', 'category': 'Tin nhanh'}).get_json()
    tid = a['template']['id']
    try:
        assert client.post('/api/quick/extra', json={'group': 'passport', 'id': tid, 'on': True, 'builtin': False}).get_json()['success']
        assert client.post('/api/quick/label', json={'id': tid, 'label': 'ZZ TEST tên mới'}).get_json()['success']
        page = client.get('/tin-nhanh').get_data(as_text=True)
        assert 'ZZ TEST tên mới' in page and '✍️ Viết câu mới' in page and '🏷 Tên' in page
    finally:
        client.post('/api/quick/extra', json={'group': 'passport', 'id': tid, 'on': False, 'builtin': False})
        with appmod.app.app_context():
            labels = appmod._quick_labels(db); labels.pop(str(tid), None)
            db.session.execute(_t("UPDATE journey_prefs SET value = :v WHERE key = 'quick_labels'"), {'v': appmod.json.dumps(labels)})
            db.session.execute(_t("DELETE FROM message_templates WHERE template_id = :i"), {'i': tid}); db.session.commit()


@pytest.mark.db_write
def test_dayuse_flag(client, booking):
    """☀ Ở trong ngày (owner, Nov 7: 104 Hội Vũ — Sho left the same day, Agustina slept there): the flag reaches the
    calendar data and can be undone; the calendars draw it in the daytime half and do not count the night."""
    from datetime import date, timedelta
    d0 = date.today() + timedelta(days=3)
    bid = booking(guest_name='ZZ Dayuse', checkin_date=d0.isoformat(), checkout_date=(d0 + timedelta(days=1)).isoformat())
    try:
        assert client.post('/api/moi/dayuse', json={'booking_id': bid, 'on': True}).get_json()['on'] is True
        b = [x for x in client.get('/api/moi/data').get_json()['bookings'] if x['id'] == bid][0]
        assert b['du'] is True
    finally:
        assert client.post('/api/moi/dayuse', json={'booking_id': bid, 'on': False}).get_json()['on'] is False
    assert client.post('/api/moi/dayuse', json={}).status_code == 400
    for page in ('/moi', '/may-tinh'):
        assert 'dayuse' in client.get(page).get_data(as_text=True)


def test_clean_message_only_arrived_guests(app, db, booking):
    """Owner, Nov 11: a guest never marked arrived (or no guest) = the room is still clean → not in the 8:00 message
    (it showed '1 phòng chưa ghi số')."""
    import app as appmod
    from datetime import date
    bid = booking(checkin_date='2030-01-10', checkout_date='2030-01-12')
    db.session.execute(appmod.text("UPDATE bookings SET actual_apartment = '877', room_no = NULL WHERE booking_id = :b"), {'b': bid})
    db.session.commit()
    with app.app_context():
        t = appmod._moi_clean_text(db, date(2030, 1, 12))
        assert 'Thợ Nhuộm' not in t and 'chưa ghi số' not in t
        db.session.execute(appmod.text("UPDATE bookings SET checkin_status = 'confirmed' WHERE booking_id = :b"), {'b': bid})
        db.session.commit()
        assert 'Thợ Nhuộm: 1 phòng chưa ghi số' in appmod._moi_clean_text(db, date(2030, 1, 12))


def test_staff_delete_recalls_and_resend(client, monkeypatch):
    """Owner, Nov 11: deleting a bồi dưỡng given to the wrong cleaner → the bot tells her 'THU HỒI'; the 📤 button
    resends today's newest cleaning message to everyone (marked CẬP NHẬT)."""
    import app as appmod
    from core.models import db
    sent = []
    monkeypatch.setenv('ZALO_BOT_TOKEN', 'test-token')
    monkeypatch.setattr(appmod, '_zbot_call', lambda m, body=None, timeout=15: (sent.append((m, body)) or {'ok': True, 'result': {}}))
    with appmod.app.app_context():
        old = appmod._zbot_get(db, 'zbot_chats', {})
        last = appmod._zbot_get(db, 'zbot_last')
        appmod._zbot_put(db, 'zbot_chats', {'zz-a': {'name': 'ZZTEST Dung', 'on': True, 'role': 'staff'}})
    to = lambda cid: [b['text'] for m, b in sent if m == 'sendMessage' and b['chat_id'] == cid]
    try:
        j = client.post('/api/moi/staff', json={'action': 'add', 'chat_id': 'zz-a', 'kind': 'extra', 'amount': '150000', 'note': 'Làm thêm chiều 1p'}).get_json()
        assert j['success'] and '🎁' in to('zz-a')[-1]
        rid = [e for p in j['people'] if p['id'] == 'zz-a' for e in p['extras']][0]['id']
        assert client.post('/api/moi/staff', json={'action': 'delete', 'id': rid}).get_json()['success']
        assert to('zz-a')[-1].startswith('↩️ THU HỒI: tin bồi dưỡng 150.000đ — Làm thêm chiều 1p')
        sent.clear()
        assert client.post('/api/moi/zbot', json={'action': 'resend'}).get_json()['success']
        assert to('zz-a')[0].startswith('🔄 CẬP NHẬT') and 'Dọn phòng' in to('zz-a')[0]
    finally:
        with appmod.app.app_context():
            db.session.execute(appmod.text("DELETE FROM staff_log WHERE chat_id LIKE 'zz-%'")); db.session.commit()
            appmod._zbot_put(db, 'zbot_chats', old)
            if last is not None:
                appmod._zbot_put(db, 'zbot_last', last)


@pytest.mark.parametrize('url', ['/may-tinh', '/moi', '/tin-nhanh'])
def test_page_scripts_parse(client, url):
    """Nov 11: a raw newline inside a JS string broke /may-tinh ('Đang tải dữ liệu…' forever) while the page still
    returned 200. Every inline <script> of the big pages must pass `node --check`."""
    import re, shutil, subprocess, tempfile, os
    node = shutil.which('node')
    if not node:
        pytest.skip('node not installed')
    html = client.get(url).get_data(as_text=True)
    for i, js in enumerate(re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', html, re.S)):
        if not js.strip() or 'application/json' in js[:0]:
            continue
        with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as f:
            f.write(js)
        try:
            r = subprocess.run([node, '--check', f.name], capture_output=True, text=True, encoding='utf-8')
            assert r.returncode == 0, f'{url} script #{i}: {r.stderr[:400]}'
        finally:
            os.unlink(f.name)


def test_proxy_tool_convert():
    """Owner, Nov 11: 🔧 paste 'curl -x http://USER:PASS@HOST:PORT …' → 'HOST:PORT:USER:PASS' (browser only, fake data here)."""
    import json, shutil, subprocess, os
    node = shutil.which('node')
    if not node:
        pytest.skip('node not installed')
    js = os.path.join(os.path.dirname(__file__), '..', 'static', 'js', 'proxy_tool.js').replace(os.sep, '/')
    text_in = '\n'.join(['$ curl -v -x http://uSer123:pA55_country-fr_session-ab12_lifetime-72h@geo.example.com:12321 -L https://ipv4.icanhazip.com',
                         'socks5://bob:p:w@1.2.3.4:1080', 'geo.example.com:12321:u:p', 'hello'])
    code = f"const P=require({json.dumps(js)});console.log(JSON.stringify(P.convert({json.dumps(text_in)})))"
    r = json.loads(subprocess.run([node, '-e', code], capture_output=True, text=True, encoding='utf-8').stdout)
    assert r['out'] == ['geo.example.com:12321:uSer123:pA55_country-fr_session-ab12_lifetime-72h',
                        '1.2.3.4:1080:bob:p:w', 'geo.example.com:12321:u:p'] and r['bad'] == ['hello']


def test_staff_fine(client, monkeypatch):
    """Owner, Nov 11: ➖ Trừ tiền works like bồi dưỡng (who / amount / reason): the bot tells her, the month subtracts it,
    the summary lists it, deleting it sends THU HỒI."""
    import app as appmod
    from core.models import db
    sent = []
    monkeypatch.setenv('ZALO_BOT_TOKEN', 'test-token')
    monkeypatch.setattr(appmod, '_zbot_call', lambda m, body=None, timeout=15: (sent.append((m, body)) or {'ok': True, 'result': {}}))
    with appmod.app.app_context():
        old = appmod._zbot_get(db, 'zbot_chats', {})
        appmod._zbot_put(db, 'zbot_chats', {'zz-a': {'name': 'ZZTEST Dung', 'on': False, 'role': 'staff'}})
    to = lambda cid: [b['text'] for m, b in sent if m == 'sendMessage' and b['chat_id'] == cid]
    try:
        j = client.post('/api/moi/staff', json={'action': 'add', 'chat_id': 'zz-a', 'kind': 'fine', 'amount': '50000', 'note': 'Làm vỡ cốc'}).get_json()
        assert j['success'] and to('zz-a')[-1].startswith('➖ Trừ tiền 50.000đ — Làm vỡ cốc')
        p = [x for x in j['people'] if x['id'] == 'zz-a'][0]
        assert p['fine_total'] == 50000 and not p['extras']
        assert p['net'] == p['plus'] - p['minus'] + p['extra_total'] - 50000      # real days off this month may add 'dọn thay'
        with appmod.app.app_context():
            assert '• Trừ tiền: −50.000đ' in appmod.staff_month_text(p, j['month'])
        assert client.post('/api/moi/staff', json={'action': 'delete', 'id': p['fines'][0]['id']}).get_json()['success']
        assert to('zz-a')[-1].startswith('↩️ THU HỒI: tin trừ tiền 50.000đ')
    finally:
        with appmod.app.app_context():
            db.session.execute(appmod.text("DELETE FROM staff_log WHERE chat_id LIKE 'zz-%'")); db.session.commit()
            appmod._zbot_put(db, 'zbot_chats', old)


@pytest.mark.parametrize('url', ['/may-tinh', '/moi', '/tin-nhanh'])
def test_auto_update_on_every_app_page(client, url):
    """Owner, Nov 11: the iPhone home-screen icons must update by themselves — every app page loads autoupdate.js
    (Tin nhanh had none; /moi waited silently while a sheet was open → now a 'Có bản mới' bar)."""
    import shutil, subprocess, os
    html = client.get(url).get_data(as_text=True)
    assert 'js/autoupdate.js' in html
    assert client.get('/api/version').get_json()['build']
    node = shutil.which('node')
    if node:
        js = os.path.join(os.path.dirname(__file__), '..', 'static', 'js', 'autoupdate.js')
        assert subprocess.run([node, '--check', js]).returncode == 0


@pytest.mark.parametrize('url', ['/moi', '/tin-nhanh'])
def test_iphone_zoom_lock(client, url):
    """Owner, Nov 11: focusing a field with text under 16px made the iPhone zoom the page and keep it zoomed → the page
    slid sideways and the bottom tab bar drifted. Phone pages lock the zoom and force 16px fields."""
    html = client.get(url).get_data(as_text=True)
    assert 'maximum-scale=1' in html and 'input,textarea,select{font-size:16px!important}' in html
    assert 'touch-action:pan-x pan-y' in html


def test_clean_done_by_number(app, db, booking, monkeypatch):
    """Owner, Nov 11: the cleaners' phones are slow → no link. Each cleaner has her own FIXED numbers (cô Dung 1-4 Hàng Bạc,
    5-6 Hàng Bè · chị Hường 1-4 Thợ Nhuộm, 5-8 Hội Vũ); she answers the number ('xong ba', '3') and the room is marked
    cleaned; 'bỏ 3' undoes; 12:30 the bot asks about HER rooms still open, 13:00 / 13:30 it reminds (each once). No
    automatic 'khách vào hôm nay' — the owner picks ⚡ Dọn sớm. Other messages ('mai em xin nghỉ', 'ok') are not touched."""
    import app as appmod
    from datetime import date, datetime
    bid = booking(checkin_date='2030-01-10', checkout_date='2030-01-12')
    db.session.execute(appmod.text("UPDATE bookings SET actual_apartment = '877', room_no = 3, checkin_status = 'confirmed' "
                                   "WHERE booking_id = :b"), {'b': bid})
    db.session.commit()
    sent = []
    monkeypatch.setattr(appmod, '_zbot_call', lambda m, body=None, timeout=15: (sent.append((m, body)) or {'ok': True, 'result': {}}))
    monkeypatch.setattr(appmod, '_vn_now', lambda: datetime(2030, 1, 12, 12, 5))
    D = date(2030, 1, 12)
    dung, huong, boss = ({'name': 'ZZTEST Dung', 'role': 'staff', 'on': True}, {'name': 'ZZTEST Hường', 'role': 'staff', 'on': True},
                         {'name': 'ZZTEST Chủ', 'role': 'owner', 'on': True})
    to = lambda cid: [b['text'] for m, b in sent if m == 'sendMessage' and b['chat_id'] == cid]
    with app.app_context():
        keep = {k: appmod._zbot_get(db, k) for k in ('clean_state', 'zbot_ask', 'zbot_chats')}
        try:
            appmod._zbot_put(db, 'zbot_chats', {'zz-a': dung, 'zz-b': huong, 'zz-o': boss})
            apts = appmod._moi_apartments(db)
            nd, nh = appmod.clean_nums(apts, dung), appmod.clean_nums(apts, huong)
            assert [nd['1:1'], nd['1:4'], nd['2:1'], nd['2:2']] == [1, 4, 5, 6]                 # cô Dung: 6 numbers
            assert [nh['877:1'], nh['877:4'], nh['506:1'], nh['506:4']] == [1, 4, 5, 8]         # chị Hường: 8 numbers
            msg = appmod.clean_message(db, D, huong)
            assert msg.startswith('Dọn phòng') and '3. Thợ Nhuộm' in msg and 'nhắn SỐ' in msg and 'khách vào hôm nay' not in msg
            assert 'Thợ Nhuộm' not in appmod.clean_message(db, D, dung)                         # not her side
            assert '— ZZTEST Hường —\n3. Thợ Nhuộm' in appmod.clean_message(db, D, boss)         # the owner sees both sides
            assert appmod.staff_clean_reply(db, huong, 'mai em xin nghỉ') is None
            assert appmod.staff_clean_reply(db, huong, 'ok') is None
            assert appmod.staff_clean_reply(db, boss, '3') is None                             # the owner ticks in the app
            assert 'hôm nay phòng này không có trong danh sách' in appmod.staff_clean_reply(db, huong, '7')
            assert 'Không có phòng số 40' in appmod.staff_clean_reply(db, huong, '40')
            assert appmod.clean_ask(db, datetime(2030, 1, 12, 12, 5)) is False                 # first question at 12:30
            assert appmod.clean_ask(db, datetime(2030, 1, 12, 12, 31)) is True
            assert '12:30' in to('zz-b')[-1] and '3. Thợ Nhuộm' in to('zz-b')[-1] and to('zz-o') and not to('zz-a')
            assert appmod.clean_ask(db, datetime(2030, 1, 12, 12, 32)) is False                # once
            assert appmod.clean_ask(db, datetime(2030, 1, 12, 13, 1)) is True and '13:00' in to('zz-b')[-1]
            k = appmod.clean_rooms(db, D)[0][0]['key']                                         # ⚡ owner picks 'dọn sớm'
            assert appmod.clean_prio(db, k, True)[0]['prio'] and 'ƯU TIÊN dọn sớm: 3. Thợ Nhuộm' in to('zz-b')[-1]
            assert '⚡ ƯU TIÊN' in appmod.clean_message(db, D, huong) and not to('zz-a')
            r = appmod.staff_clean_reply(db, huong, 'Xong ba')
            assert '✅ Đã ghi dọn xong: Thợ Nhuộm' in r and 'xong hết' in r
            b = appmod.clean_board(db, D)
            assert b[0]['done']['by'] == 'ZZTEST Hường' and b[0]['n'] == 3 and b[0]['who'] == 'ZZTEST Hường'
            n = len(sent)
            assert appmod.clean_ask(db, datetime(2030, 1, 12, 13, 31)) is False and len(sent) == n   # all done → no reminder
            r = appmod.staff_clean_reply(db, huong, 'bỏ 3')
            assert r.startswith('↩️') and 'Còn lại' in r and not appmod.clean_board(db, D)[0]['done']
            # chị Hường off → cô Dung covers: the room keeps chị Hường's number + the letter a (owner, Dec 28)
            monkeypatch.setattr(appmod, 'staff_off_on', lambda _x, _d: {'zz-b'})
            assert '3a. Thợ Nhuộm' in appmod.clean_message(db, D, dung)
        finally:
            for k, v in keep.items():
                if v is None:
                    db.session.execute(appmod.text("DELETE FROM moi_settings WHERE key = :k"), {'k': k}); db.session.commit()
                else:
                    appmod._zbot_put(db, k, v)


def test_bot_copies_per_cleaner_and_log(app, db, client, monkeypatch):
    """Owner, Nov 12 (screenshot: one merged list 'Dung Trần / Hường Nguyễn' in the owner's Zalo was confusing): the owner
    gets ONE short note (a line per cleaner, room names), never a merged numbered list; and /api/moi/zbot_log lists the bot ↔ cleaner
    messages with a kind (dọn phòng / nghỉ & tiền / khác)."""
    import app as appmod
    from datetime import date
    sent = []
    monkeypatch.setattr(appmod, '_zbot_call', lambda m, body=None, timeout=15: (sent.append((m, body)) or {'ok': True, 'result': {}}))
    to = lambda cid: [b['text'] for m, b in sent if m == 'sendMessage' and b['chat_id'] == cid]
    with app.app_context():
        keep = {k: appmod._zbot_get(db, k) for k in ('zbot_chats', 'zbot_last', 'clean_state')}
        try:
            appmod._zbot_put(db, 'zbot_chats', {'zz-a': {'name': 'ZZTEST Dung', 'role': 'staff', 'on': True},
                                                'zz-b': {'name': 'ZZTEST Hường', 'role': 'staff', 'on': True},
                                                'zz-o': {'name': 'ZZTEST Chủ', 'role': 'owner', 'on': True}})
            appmod._zbot_send_clean(db, date(2030, 1, 12))
            assert len(to('zz-a')) == 1 and len(to('zz-b')) == 1
            mine = to('zz-o')
            assert len(mine) == 1 and mine[0].startswith('📋 Dọn phòng') and '• ZZTEST' in mine[0]   # ONE short note
            assert not any('— ZZTEST' in x or '📨' in x for x in mine)       # no merged numbered list, no copies
            assert appmod.zbot_msg_kind('out', 'Dọn phòng thứ năm 12/11\n4. Hàng Bạc 202') == 'don'
            assert appmod.zbot_msg_kind('in', '1 4') == 'don' and appmod.zbot_msg_kind('in', 'xong hết') == 'don'
            assert appmod.zbot_msg_kind('in', 'mai em xin nghỉ') == 'nv' and appmod.zbot_msg_kind('out', '🎁 Bồi dưỡng 50.000đ') == 'nv'
            assert appmod.zbot_msg_kind('in', 'em chào anh') == 'khac'
        finally:
            for k, v in keep.items():
                if v is None:
                    db.session.execute(appmod.text("DELETE FROM moi_settings WHERE key = :k"), {'k': k}); db.session.commit()
                else:
                    appmod._zbot_put(db, k, v)
    j = client.get('/api/moi/zbot_log').get_json()
    assert j['success'] and isinstance(j['msgs'], list) and 'people' in j
    assert 'Tin nhắn bot ↔ các cô' in client.get('/moi').get_data(as_text=True)


def test_bot_understands_real_cleaner_messages(app, db, booking, monkeypatch):
    """Owner's screenshots, Nov 12: chị Hường wrote "5 / 7 / Đã song" and "5 / 7 / Hội vũ / Đã song" → the bot answered
    'Bot chưa hiểu' + a long menu, and "Chưa dọn đc phòng nào còn chờ khách chả phòng" got the same menu. Now the numbers
    are understood, free text gets a short 'đã chuyển lời', and the owner gets one short status line with room names."""
    import app as appmod
    from datetime import date, datetime
    for no in (1, 3):
        bid = booking(checkin_date='2030-01-10', checkout_date='2030-01-12')
        db.session.execute(appmod.text("UPDATE bookings SET actual_apartment = '506', room_no = :n, checkin_status = 'confirmed' "
                                       "WHERE booking_id = :b"), {'b': bid, 'n': no})
    db.session.commit()
    sent = []
    monkeypatch.setattr(appmod, '_zbot_call', lambda m, body=None, timeout=15: (sent.append((m, body)) or {'ok': True, 'result': {}}))
    monkeypatch.setattr(appmod, '_vn_now', lambda: datetime(2030, 1, 12, 13, 35))
    huong = {'name': 'Hường ZZTEST', 'role': 'staff', 'on': True}
    to = lambda cid: [b['text'] for m, b in sent if m == 'sendMessage' and b['chat_id'] == cid]
    with app.app_context():
        keep = {k: appmod._zbot_get(db, k) for k in ('clean_state', 'zbot_chats')}
        try:
            appmod._zbot_put(db, 'zbot_chats', {'zz-b': huong, 'zz-o': {'name': 'ZZTEST Chủ', 'role': 'owner', 'on': True}})
            assert appmod.staff_clean_reply(db, huong, 'phòng 5 hết giấy vệ sinh') is None        # not a report
            assert appmod.staff_clean_reply(db, huong, 'Chưa dọn đc phòng nào còn chờ khách chả phòng') is None
            assert appmod.staff_handle_text(db, 'zz-b', huong, 'Chưa dọn đc phòng nào còn chờ khách chả phòng') == appmod.STAFF_ACK
            assert appmod.staff_clean_reply(db, huong, 'mai em nghỉ 5') is None
            r = appmod.staff_handle_text(db, 'zz-b', huong, '5\n7\nHội vũ\nĐã song')
            assert r.startswith('✅ Đã ghi dọn xong: Hội Vũ') and 'xong hết' in r
            assert all(x['done'] for x in appmod.clean_view(db, date(2030, 1, 12), huong))
            appmod.staff_copy_owner(db, huong, '5\n7\nĐã song', r)
            assert to('zz-o')[-1].startswith('✅ Hường báo xong: Hội Vũ') and '• Hường: xong hết 2/2 ✅' in to('zz-o')[-1]
            appmod.staff_copy_owner(db, huong, 'Chưa dọn đc\nphòng nào', appmod.STAFF_ACK)
            assert to('zz-o')[-1] == '💬 Hường: Chưa dọn đc phòng nào'
            assert appmod.staff_clean_reply(db, huong, 'bỏ 5').startswith('↩️')
            assert '• Hường: còn 1/2 — Hội Vũ' in appmod.clean_status(db, date(2030, 1, 12))
        finally:
            for k, v in keep.items():
                if v is None:
                    db.session.execute(appmod.text("DELETE FROM moi_settings WHERE key = :k"), {'k': k}); db.session.commit()
                else:
                    appmod._zbot_put(db, k, v)


def test_booking_mail_alert(app, db, client, monkeypatch):
    """Owner, Nov 12 (Gmail screenshot "Booking.com - Đặt phòng mới vào phút cuối (5052369462, Thứ Năm, 12 tháng 11, 2026)"):
    the Gmail script posts the mail → the owner gets a Zalo message, the app shows the alert until 'Đã xem'; the same mail
    twice = one alert; other Booking mails are ignored; a wrong token is refused."""
    import app as appmod
    from datetime import date
    sent = []
    monkeypatch.setattr(appmod, '_zbot_call', lambda m, body=None, timeout=15: (sent.append((m, body)) or {'ok': True, 'result': {}}))
    # never the owner's REAL booking bot from a test (Nov 12: a test alert reached their Zalo once the 2nd bot was set up)
    monkeypatch.setattr(appmod, '_zbot2_call', lambda *_a, **_k: {'ok': False, 'description': 'test'})
    monkeypatch.setattr(appmod, '_zbot2_token', lambda _x: '')
    p = appmod.mail_parse('Booking.com - Đặt phòng mới vào phút cuối (5052369462, Thứ Năm, 12 tháng 11, 2026)')
    assert p == {'kind': 'last', 'booking_id': '5052369462', 'day': date(2026, 11, 12), 'note': ''}
    q = appmod.mail_parse('Cập nhật về đặt phòng đã hủy 5295269423 (đã đánh dấu vắng mặt)')   # owner, Nov 19
    assert q['kind'] == 'cupd' and q['booking_id'] == '5295269423' and q['note'] == 'đã đánh dấu vắng mặt'
    assert appmod.mail_parse('Booking.com - Đặt phòng mới! (5052369999, Thứ Sáu, 13 tháng 11, 2026)')['kind'] == 'new'
    assert appmod.mail_parse('Booking.com - New booking! (5052369999, Friday, 13 November 2026)')['day'] == date(2026, 11, 13)
    assert appmod.mail_parse('Booking.com - Đặt phòng bị hủy (5052369999, Thứ Sáu, 13 tháng 11, 2026)')['kind'] == 'cancel'
    assert appmod.mail_parse('Hóa đơn hoa hồng tháng 10 của Quý vị') is None
    assert appmod.mail_parse('Thay đổi người liên hệ về Đặt phòng') is None        # Dec 26: contact change, not a guest
    assert appmod.mail_parse('Booking.com - Đặt phòng đã được thay đổi! (5052369999, Thứ Sáu, 13 tháng 11, 2026)')['kind'] == 'change'
    with app.app_context():
        keep = {k: appmod._zbot_get(db, k) for k in ('zbot_chats', 'mail_last')}
        tok = appmod._mail_token(db)
        appmod._zbot_put(db, 'zbot_chats', {'zz-o': {'name': 'ZZTEST Chủ', 'role': 'owner', 'on': True}})
    t0 = appmod._vn_now().date()
    mail = {'id': 'zz-mail-1', 'subject': f'Booking.com - Đặt phòng mới vào phút cuối (9990077001, Thứ Năm, {t0.day} tháng {t0.month}, {t0.year})',
            'body': 'Studio Hanoi Old Quarter - Steps to Everything\nBooking confirmation — 9990077001'}
    try:
        assert client.post('/api/mail-hook/wrong', json=mail).status_code == 403
        assert client.post('/api/mail-hook/' + tok, json=mail).get_json()['kind'] == 'last'
        assert client.post('/api/mail-hook/' + tok, json=mail).get_json().get('dup')                       # once
        assert client.post('/api/mail-hook/' + tok, json=dict(mail, id='zz-mail-2')).get_json().get('dup')  # 2nd mail, same booking
        assert client.post('/api/mail-hook/' + tok, json={'id': 'zz-mail-3', 'subject': 'Tin nhắn mới từ khách'}).get_json().get('skipped')
        zalo = [b['text'] for m, b in sent if b['chat_id'] == 'zz-o']
        assert len(zalo) == 1 and zalo[0].startswith('🆕 ĐẶT PHÒNG MỚI — PHÚT CUỐI') and 'Mã 9990077001' in zalo[0]
        assert 'Studio Hanoi Old Quarter - Steps to Everything' in zalo[0]
        assert '⏱ Đặt lúc ' in zalo[0] and ' hôm nay' in zalo[0]              # owner: show WHEN the booking was made
        mine = [a for a in client.get('/api/moi/mail_alerts').get_json()['alerts'] if 'Mã 9990077001' in a['lines']]
        assert len(mine) == 1 and mine[0]['kind'] == 'last' and mine[0]['lines'][0].startswith('⏱ Đặt lúc ')
        row = [m for m in client.get('/api/moi/mail_list').get_json()['mails'] if m['booking_id'] == '9990077001']   # 📧 list button
        assert len(row) == 1 and row[0]['kind'] == 'last' and row[0]['label'] == 'Phút chót' and row[0]['group'] == 'Hôm nay'
        assert len(row[0]['time']) == 5 and row[0]['place'] == 'Hàng Bạc' and not row[0]['in_app']
        left = client.post('/api/moi/mail_alerts', json={'id': mine[0]['id']}).get_json()['alerts']
        assert not any('Mã 9990077001' in a['lines'] for a in left)
        assert [m['seen'] for m in client.get('/api/moi/mail_list').get_json()['mails'] if m['booking_id'] == '9990077001'] == [True]   # still listed
        s = client.get('/api/moi/mail_setup').get_json()
        assert '/api/mail-hook/' + tok in s['script'] and 'booking.com' in s['script'] and 'guiLaiHomNay' in s['script'] and s['last']
        for url in ('/moi', '/may-tinh'):
            assert 'js/mail_alerts.js' in client.get(url).get_data(as_text=True)
    finally:
        with app.app_context():
            db.session.execute(appmod.text("DELETE FROM mail_alerts WHERE mail_id LIKE 'zz-mail-%'")); db.session.commit()
            for k, v in keep.items():
                if v is None:
                    db.session.execute(appmod.text("DELETE FROM moi_settings WHERE key = :k"), {'k': k}); db.session.commit()
                else:
                    appmod._zbot_put(db, k, v)


def test_cancel_mails_always_to_zalo_and_kept(app, db, client, monkeypatch):
    """Owner, Nov 19: cancellations of PAST arrivals were silent, and "Cập nhật về đặt phòng đã hủy … (đã đánh dấu vắng mặt)"
    was taken for a duplicate → every cancel / cancel-update mail goes to Zalo with the booking's details, and stays in
    the app's ❌ Hủy list (whole month, until the 5th of next month)."""
    import app as appmod
    sent = []
    monkeypatch.setattr(appmod, 'mail_notify', lambda _x, msg: sent.append(msg))
    with app.app_context():
        tok = appmod._mail_token(db)
    try:
        r = client.post('/api/mail-hook/' + tok, json={'id': 'zz-mail-c1', 'subject': 'Booking.com - Đặt phòng đã hủy! (9990077002, Thứ Ba, 3 tháng 11, 2026)'}).get_json()
        assert r['kind'] == 'cancel' and not r.get('quiet')
        r = client.post('/api/mail-hook/' + tok, json={'id': 'zz-mail-c2', 'subject': 'Cập nhật về đặt phòng đã hủy 9990077002 (đã đánh dấu vắng mặt)'}).get_json()
        assert r['kind'] == 'cupd' and not r.get('dup')
        assert len(sent) == 2 and sent[0].startswith('❌ KHÁCH HỦY') and 'Mã 9990077002' in sent[1] and '📌 đã đánh dấu vắng mặt' in sent[1]
        with app.app_context():     # pretend both arrived 4 days ago: still listed (other kinds go after 3 days)
            db.session.execute(appmod.text("UPDATE mail_alerts SET at = at - interval '4 days' WHERE mail_id LIKE 'zz-mail-c%'")); db.session.commit()
        if appmod._vn_now().day > 9:
            mine = [m for m in client.get('/api/moi/mail_list').get_json()['mails'] if m['booking_id'] == '9990077002']
            assert sorted(m['kind'] for m in mine) == ['cancel', 'cupd'] and [m['note'] for m in mine if m['kind'] == 'cupd'] == ['đã đánh dấu vắng mặt']
    finally:
        with app.app_context():
            db.session.execute(appmod.text("DELETE FROM mail_alerts WHERE mail_id LIKE 'zz-mail-c%'")); db.session.commit()


def test_cancel_mail_marks_upcoming_booking_cancelling(app, db, client, booking, monkeypatch):
    """Owner, Nov 21: Krizza Ceniza booked 6:11, Booking mailed "Đặt phòng đã hủy" 6:51, still on the calendar →
    a cancel mail makes an upcoming / today's booking Báo hủy; a PAST stay (owner's own no-show mark) is not touched."""
    import app as appmod
    from datetime import timedelta
    sent = []
    monkeypatch.setattr(appmod, 'mail_notify', lambda _x, msg: sent.append(msg))
    today = appmod._vn_now().date()
    fut = booking(guest_name='ZZ Cancelmail', checkin_date=today.isoformat(), checkout_date=(today + timedelta(days=1)).isoformat())
    old = booking(guest_name='ZZ Pastmail', checkin_date=(today - timedelta(days=9)).isoformat(), checkout_date=(today - timedelta(days=7)).isoformat())
    with app.app_context():
        tok = appmod._mail_token(db)
    try:
        for i, b in enumerate((fut, old)):
            client.post('/api/mail-hook/' + tok, json={'id': f'zz-mail-k{i}', 'subject': f'Booking.com - Đặt phòng đã hủy! ({b}, Thứ Bảy, 21 tháng 11, 2026)'})
        st = lambda b: db.session.execute(appmod.text("SELECT checkin_status FROM bookings WHERE booking_id = :b"), {'b': b}).scalar()
        db.session.expire_all()
        assert st(fut) == 'cancelling' and st(old) != 'cancelling'
        # owner, Nov 25: no Zalo for a cancel whose check-out is already past
        assert any(f'Mã {fut}' in m for m in sent) and not any(f'Mã {old}' in m for m in sent)
    finally:
        with app.app_context():
            db.session.execute(appmod.text("DELETE FROM mail_alerts WHERE mail_id LIKE 'zz-mail-k%'"))
            db.session.execute(appmod.text("DELETE FROM booking_history WHERE booking_id IN (:a, :b)"), {'a': fut, 'b': old})
            db.session.commit()


def test_booking_bot_is_separate(app, db, client, monkeypatch):
    """Owner, Nov 12: "cần lấy con bot khác — con này dùng cho dọn vệ sinh". A second bot (own token, pasted in the app):
    whoever writes to it becomes a receiver; booking alerts go ONLY through it, nothing through the cleaning bot."""
    import app as appmod
    one, two = [], []
    monkeypatch.setattr(appmod, '_zbot_call', lambda m, body=None, timeout=15: (one.append((m, body)) or {'ok': True, 'result': {}}))
    monkeypatch.setattr(appmod, '_zbot2_call', lambda _x, m, body=None, token=None: (two.append((m, body, token)) or {'ok': True, 'result': {'account_name': 'ZZ Bot'}}))
    KEYS = ('zbot_chats', 'zbot2_token', 'zbot2_chats', 'zbot2_name', 'mail_last')
    with app.app_context():
        keep = {k: appmod._zbot_get(db, k) for k in KEYS}
        tok, sec = appmod._mail_token(db), appmod._zbot_secret(db)
        appmod._zbot_put(db, 'zbot_chats', {'zz-o': {'name': 'ZZTEST Chủ', 'role': 'owner', 'on': True}})
        for k in ('zbot2_token', 'zbot2_chats'):
            db.session.execute(appmod.text("DELETE FROM moi_settings WHERE key = :k"), {'k': k})
        db.session.commit()
    try:
        assert not client.post('/api/moi/mail_bot', json={'action': 'token', 'token': 'abc'}).get_json()['success']
        j = client.post('/api/moi/mail_bot', json={'action': 'token', 'token': 'zz-second-bot-token-123'}).get_json()
        assert j['success'] and j['bot2'] and j['bot2_name'] == 'ZZ Bot' and not j['bot2_chats']
        assert any(m == 'setWebhook' and b['url'].endswith('/zalo-bot2/hook') for m, b, _t in two)
        assert not client.post('/api/moi/mail_bot', json={'action': 'test'}).get_json()['success']       # nobody wrote to it yet
        hook = {'message': {'chat': {'id': 'zz-me'}, 'from': {'display_name': 'ZZTEST Chủ'}, 'text': 'alo'}}
        assert client.post('/zalo-bot2/hook', json=hook).status_code == 403
        assert client.post('/zalo-bot2/hook', json=hook, headers={'X-Bot-Api-Secret-Token': sec + '2'}).status_code == 200
        assert client.get('/api/moi/mail_setup').get_json()['bot2_chats'] == [{'id': 'zz-me', 'name': 'ZZTEST Chủ'}]
        one.clear(); two.clear()
        t0 = appmod._vn_now().date()
        mail = {'id': 'zz-mail-9', 'subject': f'Booking.com - Đặt phòng mới! (9990077009, Thứ Sáu, {t0.day} tháng {t0.month}, {t0.year})'}
        assert client.post('/api/mail-hook/' + tok, json=mail).get_json()['kind'] == 'new'
        assert [b['chat_id'] for m, b, _t in two if m == 'sendMessage'] == ['zz-me'] and 'Mã 9990077009' in two[0][1]['text']
        assert not one                                                   # nothing through the cleaning bot
    finally:
        with app.app_context():
            db.session.execute(appmod.text("DELETE FROM mail_alerts WHERE mail_id LIKE 'zz-mail-%'")); db.session.commit()
            for k, v in keep.items():
                if v is None:
                    db.session.execute(appmod.text("DELETE FROM moi_settings WHERE key = :k"), {'k': k}); db.session.commit()
                else:
                    appmod._zbot_put(db, k, v)


def test_guest_message_mail_today_only(app, db, client, monkeypatch):
    """Owner's Gmail screenshot, Nov 12 ("Chúng tôi nhận được tin nhắn này từ Elva Dahlgaard" — "But we are standing on the road
    and can't find it"): a message of a guest ARRIVING TODAY → the bot tells the owner name · text · dates · listing; guests of
    other days are not reported. Booking mails for another arrival day are kept quiet too ("chỉ cần những cái trong ngày")."""
    import app as appmod
    from datetime import date, timedelta
    sent = []
    monkeypatch.setattr(appmod, '_zbot_call', lambda m, body=None, timeout=15: (sent.append((m, body)) or {'ok': True, 'result': {}}))
    monkeypatch.setattr(appmod, '_zbot2_call', lambda *_a, **_k: {'ok': False, 'description': 'test'})
    monkeypatch.setattr(appmod, '_zbot2_token', lambda _x: '')
    body = """##- Vui lòng nhập phản hồi phía trên dòng này -##
Mã xác nhận: 9990088001

Quý vị có tin nhắn mới từ khách

Elva ZZTest đã nhắn:

But we are standing on the road and can’t find it

Trả lời --> https://admin.booking.com/hotel/hoteladmin/extranet_ng/manage/messaging/inbox.html?res_id=9990088001

Chi tiết đặt phòng
Tên khách:
Elva ZZTest
Nhận phòng:
T5, 12 tháng 11 2026
Trả phòng:
T7, 14 tháng 11 2026
Tên chỗ nghỉ:
Suite Apartment Hanoi Old Quarter - Lee's
"""
    g = appmod.mail_guest_msg('Chúng tôi nhận được tin nhắn này từ Elva ZZTest', body)
    assert g == {'guest': 'Elva ZZTest', 'text': 'But we are standing on the road and can’t find it', 'ci': date(2026, 11, 12),
                 'co': date(2026, 11, 14), 'prop': "Suite Apartment Hanoi Old Quarter - Lee's", 'booking_id': '9990088001'}
    short = 'We will come later today 😊 Trả lời --> https://admin.booking.com/x?res_id=9990088001\nNhận phòng: 12 November 2026'
    g2 = appmod.mail_guest_msg('We received this message from Elva ZZTest', short)
    assert g2['text'] == 'We will come later today 😊' and g2['ci'] == date(2026, 11, 12) and g2['booking_id'] == '9990088001'
    assert appmod.mail_guest_msg('Booking.com - Đặt phòng mới! (5052369999)', '') is None
    with app.app_context():
        keep = {k: appmod._zbot_get(db, k) for k in ('zbot_chats', 'mail_last')}
        tok = appmod._mail_token(db)
        appmod._zbot_put(db, 'zbot_chats', {'zz-o': {'name': 'ZZTEST Chủ', 'role': 'owner', 'on': True}})
        today = appmod._vn_now().date()
    vn = lambda d: f'T5, {d.day} tháng {d.month} {d.year}'
    zalo = lambda: [b['text'] for m, b in sent if b['chat_id'] == 'zz-o']
    try:
        now = body.replace('T5, 12 tháng 11 2026', vn(today)).replace('T7, 14 tháng 11 2026', vn(today + timedelta(days=2)))
        later = body.replace('T5, 12 tháng 11 2026', vn(today + timedelta(days=3)))
        sub = 'Chúng tôi nhận được tin nhắn này từ Elva ZZTest'
        assert client.post('/api/mail-hook/' + tok, json={'id': 'zz-mail-m1', 'subject': sub, 'body': later}).get_json().get('skipped')
        assert not zalo()                                                     # arrives in 3 days → silent
        assert client.post('/api/mail-hook/' + tok, json={'id': 'zz-mail-m2', 'subject': sub, 'body': now}).get_json()['kind'] == 'msg'
        assert client.post('/api/mail-hook/' + tok, json={'id': 'zz-mail-m2', 'subject': sub, 'body': now}).get_json().get('dup')
        import time
        old = {'id': 'zz-mail-m4', 'subject': sub, 'body': now, 'date': (time.time() - 40 * 60) * 1000}     # re-sent old mail (40 min: > 30 min quiet rule, still today after 00:40)
        assert client.post('/api/mail-hook/' + tok, json=old).get_json().get('quiet')                         # saved, no Zalo
        z = zalo()
        assert len(z) == 1 and z[0].startswith('💬 KHÁCH ĐẾN HÔM NAY NHẮN') and '👤 Elva ZZTest' in z[0]
        assert 'standing on the road' in z[0] and "🏠 Suite Apartment Hanoi Old Quarter - Lee's" in z[0]
        assert f'{today.day}/{today.month} → ' in z[0] and 'Mã 9990088001' in z[0]
        row = [m for m in client.get('/api/moi/mail_list').get_json()['mails'] if m['booking_id'] == '9990088001']
        assert len(row) == 2 and row[0]['kind'] == 'msg' and row[0]['guest'] == 'Elva ZZTest' and 'standing' in row[0]['text']
        assert not any('9990088001' in ' '.join(a['lines']) for a in client.get('/api/moi/mail_alerts').get_json()['alerts'])   # no red bar
        # a new booking for ANOTHER day: kept quiet — no Zalo, not in the bar, not in the list
        far = today + timedelta(days=30)
        j = client.post('/api/mail-hook/' + tok, json={'id': 'zz-mail-m3', 'subject': f'Booking.com - Đặt phòng mới! (9990088002, Thứ Sáu, {far.day} tháng {far.month}, {far.year})'}).get_json()
        assert j.get('quiet') and len(zalo()) == 1
        assert not any(m['booking_id'] == '9990088002' for m in client.get('/api/moi/mail_list').get_json()['mails'])
        assert not any('9990088002' in ' '.join(a['lines']) for a in client.get('/api/moi/mail_alerts').get_json()['alerts'])
    finally:
        with app.app_context():
            db.session.execute(appmod.text("DELETE FROM mail_alerts WHERE mail_id LIKE 'zz-mail-%'")); db.session.commit()
            for k, v in keep.items():
                if v is None:
                    db.session.execute(appmod.text("DELETE FROM moi_settings WHERE key = :k"), {'k': k}); db.session.commit()
                else:
                    appmod._zbot_put(db, k, v)


def test_one_tap_payment_messages(app, db, client, booking):
    """Owner, Nov 12: on the guest sheet, next to the phone → 💬 WhatsApp, and two one-tap messages while money is open:
    💳 Báo thu tiền (the apartment's payment template) and ⏰ Nhắc thu tiền ("pay today… rule: on the check-in day")."""
    import app as appmod
    bid = booking(guest_name='ZZ Pay Test', checkin_date='2030-01-10', checkout_date='2030-01-12')
    j = client.get(f'/api/moi/pay_msg/{bid}').get_json()
    if not j['wa']:                            # the throwaway guest has no phone yet → the texts can still be copied
        assert j['success'] and j['remind'] and isinstance(j['images'], list)
        with app.app_context():
            db.session.execute(appmod.text("UPDATE guests SET phone = '+46700000001' WHERE guest_id = (SELECT guest_id FROM bookings WHERE booking_id = :b)"), {'b': bid})
            db.session.execute(appmod.text("UPDATE bookings SET actual_apartment = '1', room_amount = 1500000, collected_amount = 500000 WHERE booking_id = :b"), {'b': bid})
            db.session.commit()
        j = client.get(f'/api/moi/pay_msg/{bid}').get_json()
    assert j['success'] and j['wa'] == '46700000001' and j['left'] == 1000000
    assert 'ZZ Pay Test' in j['remind'] and 'payment with us today' in j['remind'] and 'company' in j['remind']   # owner Nov 24: pay today, hand in to the company
    assert 'VND' not in j['remind'] and len(j['remind']) < 340            # owner: friendly, no amount / dates (Nov 24 wording ~305)
    assert j['ask'] and '{' not in j['remind'] and not j['remind_sent']
    assert client.post(f'/api/moi/pay_msg/{bid}', json={'kind': 'remind'}).get_json()['success']
    assert client.get(f'/api/moi/pay_msg/{bid}').get_json()['remind_sent']
    # owner Nov 21: money messages are for foreign guests only → English even when the name looks Vietnamese
    with app.app_context():
        db.session.execute(appmod.text("UPDATE guests SET full_name = 'ZZ Quay lại Nguyễn' WHERE guest_id = (SELECT guest_id FROM bookings WHERE booking_id = :b)"), {'b': bid}); db.session.commit()
    j = client.get(f'/api/moi/pay_msg/{bid}').get_json()
    assert 'payment with us today' in j['remind'] and 'Chào' not in j['remind']
    from core.booking_page_parser import strip_name_badges
    assert strip_name_badges('Quay lại Atawhai Thomas') == 'Atawhai Thomas' and strip_name_badges('Lại Văn Quay') == 'Lại Văn Quay'
    with app.app_context():
        db.session.execute(appmod.text("DELETE FROM journey_log WHERE booking_id = :b"), {'b': bid}); db.session.commit()
    html = client.get('/moi').get_data(as_text=True)
    assert 'payMsgBox' in html and '💬 WhatsApp' in html and 'Nhắc thu tiền' in html
    assert '📋 Copy tin' in html and 'M.payImgs' in html and '🟢 Gửi WhatsApp' in html       # send · copy · pictures


def test_send_sheet_arrived_guest_only_money_messages(app, db, client, booking):
    """Owner, Nov 12: once a guest is marked arrived, the send sheet shows only 💳 Thanh toán and ⏰ Nhắc thanh toán (no
    welcome / passport / check-in …); '⋯ Hiện tất cả tin' (?all=1) brings the rest back. Not arrived = everything as before."""
    import app as appmod
    bid = booking(guest_name='ZZ Arrived Test', checkin_date='2030-01-10', checkout_date='2030-01-12')
    with app.app_context():
        db.session.execute(appmod.text("UPDATE bookings SET actual_apartment = '1', room_amount = 900000 WHERE booking_id = :b"), {'b': bid})
        db.session.commit()
    before = client.get(f'/api/journey/guest/{bid}').get_json()
    assert not before['arrived_only'] and {'welcome', 'checkin', 'payment'} <= {s['key'] for s in before['steps']}
    with app.app_context():
        db.session.execute(appmod.text("UPDATE bookings SET checkin_status = 'confirmed' WHERE booking_id = :b"), {'b': bid})
        db.session.commit()
    j = client.get(f'/api/journey/guest/{bid}').get_json()
    assert j['arrived_only'] and [s['key'] for s in j['steps']] == ['payment', 'pay_remind']
    # owner Dec 11: only the pinned "4 · Tiện ích khi ở" templates (💈 Barbershop voucher) stay with the money buttons
    with app.app_context():
        stay = {r[0] for r in db.session.execute(appmod.text(
            "SELECT template_id FROM message_templates WHERE category LIKE '4 ·%'")).fetchall()}
    assert all(f.get('id') in stay for f in j['favorites']), j['favorites']
    pinned = {f.get('id') for f in client.get(f'/api/journey/guest/{bid}?all=1').get_json()['favorites']}
    assert {f['id'] for f in j['favorites']} == pinned & stay
    rem = j['steps'][1]
    assert 'payment with us today' in rem['text'] and '{' not in rem['text'] and j['recommended'] == 'payment'
    assert client.post('/api/journey/sent', json={'booking_id': bid, 'step': 'pay_remind'}).get_json()['success']
    assert client.get(f'/api/journey/guest/{bid}').get_json()['steps'][1]['sent_at']
    full = client.get(f'/api/journey/guest/{bid}?all=1').get_json()
    assert not full['arrived_only'] and 'welcome' in {s['key'] for s in full['steps']}
    with app.app_context():
        db.session.execute(appmod.text("DELETE FROM journey_log WHERE booking_id = :b"), {'b': bid}); db.session.commit()


def test_quick_viet_button_in_every_group(client):
    """Owner, Nov 13: in Tin nhanh the luggage group (and every other one) needs the 🇻🇳 Việt copy like Nhận phòng —
    it was only shown in the check-in group. Any template with a Vietnamese text gets the button."""
    import re
    from core.models import db
    import app as appmod
    html = client.get('/tin-nhanh').get_data(as_text=True)
    on_page = {int(x) for x in re.findall(r'DATA\[(\d+)\]', html)}
    with appmod.app.app_context():
        with_vi = {r[0] for r in db.session.execute(appmod.text(
            "SELECT template_id FROM message_templates WHERE template_id = ANY(:i) AND COALESCE(TRIM(template_content_vi), '') <> ''"),
            {'i': list(on_page)}).fetchall()}
    buttons = {int(x) for x in re.findall(r'class="b-vi" data-id="(\d+)"', html)}
    assert with_vi and with_vi == buttons


@pytest.mark.db_write
def test_clean_changes_extension_tells_cleaner(app_module, db, monkeypatch):
    """Owner, Nov 14: a guest leaving today was extended 2 nights in the app → the cleaner must be told at once that the
    room no longer needs cleaning. Nothing is really sent: _clean_send is replaced; the real 'clean_sent' row is restored."""
    from datetime import datetime
    from sqlalchemy import text
    A = app_module
    now = datetime(2026, 11, 14, 10, 0)
    a = {'id': 1, 'name': '118 Hang Bac Hostel', 'rooms': 4}
    state = {'rooms': [{'key': '1:3', 'apt': 1, 'no': 3, 'label': 'Hàng Bạc 201', 'prio': False, 'done': None}]}
    monkeypatch.setattr(A, 'clean_rooms', lambda _x, _d: (state['rooms'], {'done': {}, 'prio': []}, [a]))
    monkeypatch.setattr(A, '_clean_gone_why', lambda *_: 'khách ở thêm đến 16/11')
    monkeypatch.setattr(A, 'staff_off_on', lambda *_: set())
    monkeypatch.setattr(A, '_staff_people', lambda _x: {'c1': {'role': 'staff', 'apts': [1], 'name': 'Co Test'}})
    sent = []
    monkeypatch.setattr(A, '_clean_send', lambda _x, _d, make, note: sent.append((make({'role': 'staff', 'apts': [1]}), note())) or 1)
    old = db.session.execute(text("SELECT value FROM moi_settings WHERE key = 'clean_sent'")).scalar()
    try:
        A.clean_sent_save(db, now.date())                       # 8:00: she was told Hàng Bạc 201
        assert A.clean_changes(db, now) is False                # nothing changed → nothing sent
        state['rooms'] = []                                     # owner taps ➕ Gia hạn → the room leaves today's list
        assert A.clean_changes(db, now) is True
        msg, note = sent[-1]
        assert 'KHÔNG cần dọn' in msg and '3. Hàng Bạc' in msg and '16/11' in msg
        assert 'Hàng Bạc' in note and '16/11' in note
        assert A.clean_changes(db, now) is False                # told once only
    finally:
        if old is None:
            db.session.execute(text("DELETE FROM moi_settings WHERE key = 'clean_sent'"))
        else:
            db.session.execute(text("UPDATE moi_settings SET value = :v WHERE key = 'clean_sent'"), {'v': old})
        db.session.commit()


def test_cash_deposit_book(app, db, client):
    """Owner, Nov 21: 📒 Sổ nộp tiền — tap "Nộp Thọ Nhuộm" / "Nộp 3 căn chung", the date-time + amount are kept and the
    month adds up per pot (month-end look back)."""
    import app as appmod
    ids = []
    try:
        j0 = client.get('/api/moi/deposits').get_json()
        assert j0['success'] and [p['key'] for p in j0['pots']] == ['tn', 'hm', 'hb', 'hbe', 'hv', 'chung']   # Dec 17: one per căn
        base = {p['key']: p['total'] for p in j0['pots']}
        for pot, amt in (('tn', 10_000_000), ('hv', 5_000_000), ('hv', 1_500_000)):
            r = client.post('/api/moi/deposits', json={'pot': pot, 'amount': amt, 'note': 'ZZ TEST'}).get_json()
            assert r['success']; ids.append(r['id'])
        assert not client.post('/api/moi/deposits', json={'pot': 'xx', 'amount': 5}).get_json()['success']
        assert not client.post('/api/moi/deposits', json={'pot': 'tn', 'amount': 0}).get_json()['success']
        j = client.get('/api/moi/deposits').get_json()
        tot = {p['key']: p['total'] for p in j['pots']}
        assert tot['tn'] - base['tn'] == 10_000_000 and tot['hv'] - base['hv'] == 6_500_000
        assert any(r['id'] == ids[0] and r['at'] for r in j['rows']) and len(j['months']) == 6
        assert j['months'][0]['month'] == j['month']
        gone = ids.pop()
        assert client.post('/api/moi/deposits', json={'delete': gone}).get_json()['success']
        ids.append(-gone)   # (negative = only its log rows to clean)
        # ✏️ Sửa a mistyped row only with the 🔒 PIN (owner Nov 27) — the PIN check is stubbed so the real fail counter is untouched
        real = appmod.chi_pin_check
        try:
            appmod.chi_pin_check = lambda _db, pin: None if pin == '1234' else 'Sai mã PIN'
            r = client.post('/api/moi/deposits', json={'edit': ids[0], 'pin': '9999', 'amount': 1})
            assert r.status_code == 403 and not r.get_json()['success']
            assert client.post('/api/moi/deposits', json={'edit': ids[0], 'pin': '1234', 'amount': '7.000.000', 'pot': 'hb', 'note': 'ZZ TEST sửa'}).get_json()['success']
        finally:
            appmod.chi_pin_check = real
        row = next(r for r in client.get('/api/moi/deposits').get_json()['rows'] if r['id'] == ids[0])
        assert row['amount'] == 7_000_000 and row['pot'] == 'hb' and row['note'] == 'ZZ TEST sửa'
        # 📝 history kept: the edit (old → new) and the delete
        log = client.get('/api/moi/deposits').get_json()['log']
        e = [l for l in log if l['deposit_id'] == ids[0]]
        assert len(e) == 1 and e[0]['action'] == 'sua' and e[0]['old_amount'] == 10_000_000 and e[0]['new_amount'] == 7_000_000
        assert e[0]['old_pot'] == 'Thọ Nhuộm' and e[0]['new_pot'] == 'Hàng Bạc' and e[0]['new_note'] == 'ZZ TEST sửa'
        assert any(l['deposit_id'] == gone and l['action'] == 'xoa' and l['old_amount'] == 1_500_000 for l in log)
    finally:
        with app.app_context():
            for i in ids:
                db.session.execute(appmod.text("DELETE FROM cash_deposits WHERE id = :i"), {'i': abs(i)})
                db.session.execute(appmod.text("DELETE FROM cash_deposit_log WHERE deposit_id = :i"), {'i': abs(i)})
            db.session.commit()


def test_chinese_guest_signs(app_module):
    """Owner Dec 27: Chinese guests are asked for WeChat. True / False (another country) / None (not known)."""
    z = app_module._zh_guest
    assert z('yanni jiang cn') and z('YICHI TSAI tw') and z('王伟') and z('Huang Hui', '+86 203 5640 799')
    assert z('Lucas de Kok nl') is False and z('Nguyễn Văn An') is False and z('Jing Cao sg', '+86 139 0000 0000') is False
    assert z('Huang Hui') is None and z('wei li') is None and z('さくら 田中') is None
    assert z('Huang Hui', '', 'Đặt phòng\nHuang Hui cn\n2 người lớn') and z('Huang Hui', '', 'Huang Hui\ncn\n')
    assert z('Huang Hui', '', 'Huang Hui\nkr\n') is None


@pytest.mark.db_write
def test_ask_wechat_chinese_guest(client, db, booking, app_module):
    """Owner Dec 27: no number + Chinese → 'Xin WeChat …' is sent; country only on the Booking page → chat_text swaps it."""
    A = app_module
    hid = db.session.execute(text("SELECT hotel_id, name FROM booking_properties ORDER BY hotel_id LIMIT 1")).fetchone()
    told, real = [], A.mail_notify
    A.mail_notify = lambda _db, msg: told.append(msg)
    ask = lambda bid, **k: client.post('/api/moi/ask_wa', json={'booking_id': bid, **k}).get_json()
    body = lambda i: db.session.execute(text("SELECT body FROM ext_chat_jobs WHERE id = :i"), {'i': i}).scalar()
    try:
        a = ask(booking(guest_name='Zed Tester cn', property_name=hid[1]))['job']
        assert a['tpl'] == A.AUTO_MSG_ZH_NAME and '微信号' in body(a['id']) and '{' not in body(a['id'])
        db.session.execute(text("UPDATE ext_chat_jobs SET status = 'sent' WHERE id = :i"), {'i': a['id']})
        db.session.commit()
        b2 = booking(guest_name='Zed Unknown', property_name=hid[1])                    # country not known
        b = ask(b2)['job']
        assert b['tpl'] == A.ASK_WA_EN
        assert ask(b2, zh=True)['job']['tpl'] == A.AUTO_MSG_ZH_NAME and '微信号' in body(b['id'])  # 💚 WeChat while waiting
        db.session.execute(text("UPDATE ext_chat_jobs SET status = 'sent' WHERE id = :i"), {'i': b['id']})
        db.session.commit()
        c = ask(booking(guest_name='Zed Page', property_name=hid[1]))['job']
        j = client.post('/api/ext/chat_jobs', json={'hotels': [hid[0]], 'pid': 'zz-test'}).get_json()['jobs'][0]
        assert j['job'] == c['id']
        t = client.post('/api/ext/chat_text', json={'job': c['id'], 'text': 'Zed Page\nfr\n'}).get_json()
        assert not t['zh'] and 'WhatsApp' in t['text']
        t = client.post('/api/ext/chat_text', json={'job': c['id'], 'text': 'Zed Page\ncn\n'}).get_json()
        assert t['zh'] and '微信号' in t['text'] and 'Zed Page' in t['text']
        client.post('/api/ext/chat_done', json={'job': c['id'], 'ok': True})
        assert 'hỏi WeChat' in told[-1]
    finally:
        A.mail_notify = real
        db.session.execute(text("DELETE FROM ext_chat_jobs WHERE booking_id LIKE '9990%'"))
        db.session.commit()


@pytest.mark.db_write
def test_ask_whatsapp_from_phone(client, db, booking, app_module):
    """📩 Hỏi WhatsApp từ điện thoại (owner Nov 27): /moi tap → job → the extension of the right Booking account takes it
    (text = the 'Xin số WhatsApp' message with the guest's name) → chat_done → Zalo line (stubbed here)."""
    A = app_module
    hid = db.session.execute(text("SELECT hotel_id, name FROM booking_properties ORDER BY hotel_id LIMIT 1")).fetchone()
    assert hid, 'no Booking property known'
    bid = booking(guest_name='Zed Tester', property_name=hid[1])
    told, real = [], A.mail_notify
    A.mail_notify = lambda _db, msg: told.append(msg)
    try:
        r = client.post('/api/moi/ask_wa', json={'booking_id': bid}).get_json()
        assert r['success'] and r['job']['status'] == 'wait' and 'WhatsApp' in r['job']['tpl']
        assert client.post('/api/moi/ask_wa', json={'booking_id': bid}).get_json()['queued']        # no double job
        assert client.post('/api/ext/chat_jobs', json={'hotels': ['1']}).get_json()['jobs'] == []   # other account
        jobs = [j for j in client.post('/api/ext/chat_jobs', json={'hotels': [hid[0]], 'take': False}).get_json()['jobs']]
        assert jobs and jobs[0]['bid'] == bid and 'Zed' in jobs[0]['text'] and '{ten}' not in jobs[0]['text']
        # the button's own message (owner Nov 27): 'Hỏi WhatsApp qua Booking (EN)' = the owner's WhatsApp link
        assert r['job']['tpl'] == A.ASK_WA_EN and 'wa.me/' in jobs[0]['text'] and '{cho}' not in jobs[0]['text']
        j = client.post('/api/ext/chat_jobs', json={'hotels': [hid[0]], 'pid': 'zz-test'}).get_json()['jobs'][0]
        assert client.post('/api/ext/chat_jobs', json={'hotels': [hid[0]]}).get_json()['jobs'] == []   # taken
        assert client.post('/api/ext/chat_done', json={'job': j['job'], 'ok': True}).get_json()['status'] == 'sent'
        assert told and '✅' in told[-1] and bid in told[-1]
        again = client.post('/api/moi/ask_wa', json={'booking_id': bid}).get_json()
        assert not again['success'] and again['already']                                           # asks first
        j2 = client.post('/api/moi/ask_wa', json={'booking_id': bid, 'again': True}).get_json()['job']
        client.post('/api/ext/chat_jobs', json={'hotels': [hid[0]]})
        # not sent and Gửi never clicked → waits for another try; clicked but not sent → fail + Zalo, never re-sent
        assert client.post('/api/ext/chat_done', json={'job': j2['id'], 'ok': False, 'why': 'x'}).get_json()['status'] == 'wait'
        client.post('/api/ext/chat_jobs', json={'hotels': [hid[0]]})
        assert client.post('/api/ext/chat_done', json={'job': j2['id'], 'ok': False, 'clicked': True, 'why': 'x'}).get_json()['status'] == 'fail'
        assert '⚠️' in told[-1]
        assert not client.post('/api/moi/ask_wa', json={'booking_id': 'PHOTO_X'}).get_json()['success']
        # owner Dec 5 (Guia Gill): saved WITHOUT the listing name → "Chưa biết chỗ nghỉ Booking"; the Booking mail names it
        bid2 = booking(guest_name='Zed Nolisting')
        A._mail_ensure(db)
        db.session.execute(text("INSERT INTO mail_alerts (at, kind, booking_id, prop, day, subject) "
                                "VALUES (NOW(), 'last', :b, :p, CURRENT_DATE, 'ZZ TEST')"), {'b': bid2, 'p': hid[1]})
        db.session.commit()
        r2 = client.post('/api/moi/ask_wa', json={'booking_id': bid2}).get_json()
        assert r2['success'], r2
        assert db.session.execute(text("SELECT property_name FROM bookings WHERE booking_id = :b"), {'b': bid2}).scalar() == hid[1]
    finally:
        A.mail_notify = real
        db.session.execute(text("DELETE FROM ext_chat_jobs WHERE booking_id LIKE '9990%'"))
        db.session.execute(text("DELETE FROM mail_alerts WHERE booking_id LIKE '9990%' AND subject = 'ZZ TEST'"))
        db.session.commit()


@pytest.mark.db_write
def test_last_minute_cancel_message_from_phone(client, db, booking, app_module):
    """Owner Dec 12: besides 📩 Hỏi WhatsApp, a 🚫 Nhắn báo hủy phút chót button → job kind 'huy' with the Mẫu Câu template
    'Room Unavailable - HỦY PHÒNG PHÚT CHÓT' → the PC types it into Booking's chat and presses Gửi → Zalo line.
    Its own job: a waiting / sent WhatsApp job of the same guest does not block it, and the reverse."""
    import pathlib
    A = app_module
    src = (pathlib.Path(__file__).resolve().parents[1] / 'templates' / 'moi.html').read_text(encoding='utf-8')
    assert src.count("M.askHuy('${b.id}')") == 2 and "kind: 'huy'" in src and 'confirm(' in src.split('M.askHuy = ')[1][:400]
    tpl = A._huy_template(db)
    assert tpl and 'PHÚT CHÓT' in tpl['name'] and tpl['content'].strip()
    hid = db.session.execute(text("SELECT hotel_id, name FROM booking_properties ORDER BY hotel_id LIMIT 1")).fetchone()
    bid = booking(guest_name='Zed Huy', property_name=hid[1])
    told, real = [], A.mail_notify
    A.mail_notify = lambda _db, msg: told.append(msg)
    try:
        wa = client.post('/api/moi/ask_wa', json={'booking_id': bid}).get_json()
        assert wa['success'] and wa['job']['status'] == 'wait'
        r = client.post('/api/moi/ask_wa', json={'booking_id': bid, 'kind': 'huy'}).get_json()
        assert r['success'] and not r.get('queued') and r['job']['id'] != wa['job']['id'], r   # not the WA job
        assert r['job']['tpl'] == tpl['name']
        assert client.post('/api/moi/ask_wa', json={'booking_id': bid, 'kind': 'huy'}).get_json()['queued']
        body = db.session.execute(text("SELECT body, kind FROM ext_chat_jobs WHERE id = :i"), {'i': r['job']['id']}).fetchone()
        assert body[1] == 'huy' and body[0].strip() and '{ten}' not in body[0]
        db.session.execute(text("UPDATE ext_chat_jobs SET status = 'sent', done_at = NOW() WHERE id = :i"), {'i': wa['job']['id']})
        db.session.commit()
        jobs = client.post('/api/ext/chat_jobs', json={'hotels': [hid[0]], 'pid': 'zz-test'}).get_json()['jobs']
        assert jobs and jobs[0]['job'] == r['job']['id'] and jobs[0]['text'] == body[0]
        assert client.post('/api/ext/chat_done', json={'job': jobs[0]['job'], 'ok': True}).get_json()['status'] == 'sent'
        assert 'báo hủy phút chót' in told[-1] and bid in told[-1]
        again = client.post('/api/moi/ask_wa', json={'booking_id': bid, 'kind': 'huy'}).get_json()
        assert not again['success'] and again['already']                                             # asks first
        assert client.post('/api/moi/ask_wa', json={'booking_id': bid}).get_json()['already']         # WA kept apart
    finally:
        A.mail_notify = real
        db.session.execute(text("DELETE FROM ext_chat_jobs WHERE booking_id LIKE '9990%'"))
        db.session.commit()


@pytest.mark.db_write
def test_added_time_and_cancelled_sorted_by_cancel_time(client, db, booking):
    """Owner Dec 13: the Nhắn khách card shows when the guest came into the app ('added', Vietnam time); ✕ Khách đã hủy
    lists the LATEST CANCELLED first — bookings.cancel_at is stamped by a DB trigger on every road to Báo hủy."""
    import pathlib
    from datetime import date, timedelta
    d = date.today() + timedelta(days=2)
    ci, co = d.isoformat(), (d + timedelta(days=1)).isoformat()
    b1 = booking(guest_name='Zed First', checkin_date=ci, checkout_date=co)
    b2 = booking(guest_name='Zed Second', checkin_date=ci, checkout_date=co)
    data = client.get('/api/moi/data').get_json()
    mine = {b['id']: b for b in data['bookings'] if b['id'] in (b1, b2)}
    assert set(mine) == {b1, b2} and all(len(b['added']) == 11 for b in mine.values()), mine   # 'HH:MM dd/mm'
    try:
        for bid in (b2, b1):                                   # b1 cancelled LAST
            assert client.post('/api/set_checkin_status', json={'booking_id': bid, 'status': 'cancelling'}).status_code == 200
            db.session.execute(text("UPDATE bookings SET cancel_at = cancel_at - INTERVAL '1 minute' WHERE booking_id = :b"), {'b': b2})
            db.session.commit()
        at = dict(db.session.execute(text("SELECT booking_id, cancel_at FROM bookings WHERE booking_id = ANY(:b)"),
                                     {'b': [b1, b2]}).fetchall())
        assert at[b1] and at[b2] and at[b1] > at[b2], at
        cx = {c['id']: c for c in client.get('/api/moi/data').get_json()['cancelled'] if c['id'] in (b1, b2)}
        assert cx[b1]['cx_at'] > cx[b2]['cx_at'], cx
        src = (pathlib.Path(__file__).resolve().parents[1] / 'templates' / 'moi.html').read_text(encoding='utf-8')
        assert 'cx_at' in src.split('M.cxList = () =>')[1][:300] and 'Thêm vào app' in src
    finally:
        db.session.execute(text("UPDATE bookings SET checkin_status = NULL WHERE booking_id = ANY(:b)"), {'b': [b1, b2]})
        db.session.commit()


@pytest.mark.db_write
def test_ask_wa_rate_line_never_a_property(client, db, booking, app_module):
    """Owner Dec 11 (Nguyễn Thị Kim Dung 6373767596, 2 rooms Thọ Nhuộm → "Chưa biết chỗ nghỉ Booking"): the rate plan
    "Non-refundable Rate-Family Room-01, Country Rate …" was read as the listing name and overwrote property 17144562.
    A rate line is never learned as a name; the saved property id / a cut name / the room type still find the property;
    a Vietnamese name gets the VI message."""
    A = app_module
    from core.booking_page_parser import _property_ok
    rate = 'Non-refundable Rate-Family Room-01, Country Rate: International(20%), Giảm giá Genius 11%'
    assert _property_ok(rate) is None and _property_ok('Cozy Homestay in Hanoi Center') == 'Cozy Homestay in Hanoi Center'
    hid = db.session.execute(text("SELECT hotel_id, name FROM booking_properties WHERE length(name) >= 20 ORDER BY hotel_id LIMIT 1")).fetchone()
    assert A._property_for(hid[0], rate) == hid[1]                     # not learned, the real name is kept
    assert db.session.execute(text("SELECT name FROM booking_properties WHERE hotel_id = :h"), {'h': hid[0]}).scalar() == hid[1]
    try:
        b1 = booking(guest_name='Nguyễn Thị Zed', property_name=rate)
        A._set_property(b1, rate, hid[0])                                # the page URL's property id is kept on the booking
        j, err = A._ask_wa_text(db, b1)
        assert not err and j['hotel_id'] == hid[0], err
        assert 'VI' in j['tpl'] or 'vi' in j['tpl'].lower(), j['tpl']
        b2 = booking(guest_name='Zed Cut', property_name=hid[1][:-4] + '...')   # Booking mail cuts the name
        assert A._ask_wa_text(db, b2)[0]['hotel_id'] == hid[0]
    finally:
        db.session.execute(text("DELETE FROM ext_chat_jobs WHERE booking_id LIKE '9990%'"))
        db.session.commit()


def test_day_view_empty_rooms_and_iphone_bar_fix():
    """Owner Nov 29: (1) a room nobody slept in the night before still gets a line in "Trả" ("101 · Trống đêm qua") so
    Trả and Đến can be matched room by room; (2) the bottom bar / Tải lại / Tìm khách floated half-way up the iPhone
    screen → vfix measures the gap and moves them back down (home-screen app only, never while typing)."""
    import pathlib
    src = (pathlib.Path(__file__).resolve().parents[1] / 'templates' / 'moi.html').read_text(encoding='utf-8')
    assert 'const emptyPrev = (a) =>' in src and "Trống ${prevN}" in src and 'trống</span>' in src
    # Nov 30: the measuring fix pushed the bars BELOW the screen → replaced: the page never scrolls, #app does
    assert 'vfix' not in src and 'html,body{height:100%;overflow:hidden' in src
    assert '#app{position:fixed;top:0;left:0;right:0;bottom:0' in src and 'window.scrollTo(0, 0); };' in src



def test_desk_today_shows_empty_rooms_like_phone():
    """Owner Dec 1: the computer's "Trả ↔ Đến theo căn" must show the rooms empty the night before, same as the phone."""
    import pathlib
    src = (pathlib.Path(__file__).resolve().parents[1] / 'templates' / 'desk.html').read_text(encoding='utf-8')
    assert 'const emptyPrev = (a) =>' in src and "Trống ${prevN}" in src and '${oRows ||' in src
    assert '.gr>.main{' in src

@pytest.mark.db_write
def test_add_direct_guest_without_room_type(client, throwaway):
    """Owner Nov 29: a guest booked directly (not Booking) stayed in 25HV room 103 but could not be added — "Loại phòng"
    was missing. The phone form now sends "Khách trực tiếp · <căn>" when it is empty, then puts the guest in the room
    tapped (/api/moi/room)."""
    bid = throwaway()
    r = client.post('/api/booking_from_photo/save', json={
        'booking_id': bid, 'guest_name': 'ZZ Test Direct', 'checkin_date': '2030-02-10', 'checkout_date': '2030-02-11',
        'listing': 'Khách trực tiếp · 25HV', 'room_amount': '500000', 'phone': ''})
    assert r.status_code == 200 and r.get_json()['success'], r.get_json()
    q = client.post('/api/moi/room', json={'booking_id': bid, 'apartment_id': 506, 'room_no': 3})
    assert q.status_code == 200, q.get_json()
    from core.models import db
    got = db.session.execute(text("SELECT actual_apartment, room_no FROM bookings WHERE booking_id = :b"), {'b': bid}).fetchone()
    assert got[0] == '506' and got[1] == 3
    src = (pathlib.Path(__file__).resolve().parents[1] / 'templates' / 'moi.html').read_text(encoding='utf-8')
    assert "'Khách trực tiếp'" in src and 'M.addRooms = () =>' in src


@pytest.mark.db_write
def test_cancelled_guest_who_arrived_shows_in_due_box(client, throwaway):
    """Owner Dec 1: a 1-night Hội Vũ guest (Tessa Wolters) marked Báo hủy vanished from the calendar and "Cần thu", so the
    owner could not tap her to ask for the money. Báo hủy guests whose stay began are listed (folded) in the apartment's
    Cần thu box — by placement or by the apartment's name in the listing — with ↩ Khôi phục (placed there + card opens)."""
    from datetime import date, timedelta
    bid = throwaway()
    d0 = date.today() - timedelta(days=2)
    r = client.post('/api/booking_from_photo/save', json={
        'booking_id': bid, 'guest_name': 'ZZ Test Cancelled', 'checkin_date': d0.isoformat(),
        'checkout_date': (d0 + timedelta(days=1)).isoformat(), 'listing': 'Studio Queen (Phòng Thường Hội Vũ)',
        'room_amount': '700000', 'phone': ''})
    assert r.status_code == 200 and r.get_json()['success'], r.get_json()
    assert client.post('/api/set_checkin_status', json={'booking_id': bid, 'status': 'cancelling'}).status_code == 200
    cx = [c for c in client.get('/api/moi/data').get_json()['cancelled'] if c['id'] == bid]
    assert cx and cx[0]['apt'] is None and 'Hội Vũ' in cx[0]['listing']
    src = (pathlib.Path(__file__).resolve().parents[1] / 'templates' / 'moi.html').read_text(encoding='utf-8')
    assert 'M.dueRestore = async (id, aid)' in src and 'Khách báo hủy đã tới ngày ở' in src and 'foldS(c.listing).includes(k)' in src


@pytest.mark.db_write
def test_clean_room_of_staying_guest(app, db, booking, monkeypatch):
    """Owner Dec 2: "thêm một nút nữa để yêu cầu dọn phòng cho những khách đang ở" — the room of a guest who stays on joins
    today's cleaning list (her number, answer by number), the cleaner is told at once; taking it off tells her too."""
    import app as appmod
    from datetime import date, datetime
    bid = booking(checkin_date='2030-01-10', checkout_date='2030-01-14')
    db.session.execute(appmod.text("UPDATE bookings SET actual_apartment = '506', room_no = 3, checkin_status = 'confirmed' "
                                   "WHERE booking_id = :b"), {'b': bid})
    db.session.commit()
    sent = []
    monkeypatch.setattr(appmod, '_zbot_call', lambda m, body=None, timeout=15: (sent.append((m, body)) or {'ok': True, 'result': {}}))
    monkeypatch.setattr(appmod, '_vn_now', lambda: datetime(2030, 1, 12, 10, 5))
    D = date(2030, 1, 12)
    huong, boss = {'name': 'ZZTEST Hường', 'role': 'staff', 'on': True}, {'name': 'ZZTEST Chủ', 'role': 'owner', 'on': True}
    to = lambda cid: [b['text'] for m, b in sent if m == 'sendMessage' and b['chat_id'] == cid]
    with app.app_context():
        keep = {k: appmod._zbot_get(db, k) for k in ('clean_state', 'zbot_chats')}
        try:
            appmod._zbot_put(db, 'zbot_chats', {'zz-b': huong, 'zz-o': boss})
            appmod._zbot_put(db, 'clean_state', {'day': D.isoformat(), 'done': {}, 'prio': [], 'stay': []})
            assert not any(x['key'] == '506:3' for x in appmod.clean_rooms(db, D)[0])
            b = appmod.clean_stay(db, '506:3', True)
            x = next(x for x in b if x['key'] == '506:3')
            assert x['stay'] and x['n'] == 7 and x['who'] == 'ZZTEST Hường'
            assert 'KHÁCH ĐANG Ở: 7. Hội Vũ' in to('zz-b')[-1] and 'Xong nhắn số 7' in to('zz-b')[-1]
            assert 'dọn phòng khách đang ở' in to('zz-o')[-1]
            assert '(khách đang ở)' in appmod.clean_message(db, D, huong)
            assert '✅ Đã ghi dọn xong: Hội Vũ' in appmod.staff_clean_reply(db, huong, '7')
            appmod.clean_stay(db, '506:3', False)
            assert 'KHÔNG cần dọn nữa' in to('zz-b')[-1]
            assert not any(x['key'] == '506:3' for x in appmod.clean_rooms(db, D)[0])
            n = len(sent)
            appmod.clean_stay(db, '506:9', True)                      # no such room → nothing
            assert len(sent) == n
        finally:
            for k, v in keep.items():
                if v is None:
                    db.session.execute(appmod.text("DELETE FROM moi_settings WHERE key = :k"), {'k': k}); db.session.commit()
                else:
                    appmod._zbot_put(db, k, v)


def test_chi_nop_pot_detail(client):
    """Owner Dec 3: Nộp tiền tab "chung quá" — tapping a pot (Thọ Nhuộm / 3 căn chung) shows that pot ALONE: its figures
    vs last month, its own list and 6 months. The page's scripts must still parse."""
    h = client.get('/chi-tieu').get_data(as_text=True)
    assert 'nopPot' in h and 'Xem riêng' in h and 'chi tiết' in h and 'So với tháng trước' in h
    test_page_scripts_parse(client, '/chi-tieu')


def test_deposit_book_redesign(client):
    """Owner Dec 3: Sổ nộp tiền "chán, lỗi thời" → hero + pot list (filter, ＋ nộp) + KPIs + ledger + 6-month bars,
    phone (/moi) and computer (/chi-tieu)."""
    m = client.get('/moi').get_data(as_text=True)
    assert all(k in m for k in ('dp-hero', 'depLedger', 'depBars', 'M.depF', 'Lần lớn nhất'))
    c = client.get('/chi-tieu').get_data(as_text=True)
    # Dec 7 (owner: "quá nhiều thông tin … phần ngoài lề gọn lại"): the "Tổng quan …" figure cards became folded "Số liệu …"
    assert 'Biểu đồ 6 tháng' in c and '📊 Số liệu' in c and 'nbars' in c and 'details class="card more"' in c


def test_deposit_book_all_months(client):
    """Owner Dec 3: Sổ nộp tiền needs a view of ALL months (whole history) on the phone and the computer."""
    j = client.get('/api/moi/deposits').get_json()
    assert j['success'] and isinstance(j['all'], list)
    if j['all']:
        ms = [m['month'] for m in j['all']]
        assert ms == sorted(ms, reverse=True) and ms[0] >= j['today'][:7]
        assert all(('n_' + p['key']) in j['all'][0] for p in j['pots'])
    assert 'depAllView' in client.get('/moi').get_data(as_text=True)
    assert 'nopAllView' in client.get('/chi-tieu').get_data(as_text=True)


def test_deposit_book_every_deposit(client):
    """Owner Dec 3: the all-months view must list EVERY single deposit, filterable per pot."""
    j = client.get('/api/moi/deposits').get_json()
    assert isinstance(j['all_rows'], list)
    if j['all_rows']:
        r = j['all_rows'][0]
        assert {'id', 'pot', 'amount', 'month', 'day', 'at'} <= set(r)
        assert sum(x['amount'] for x in j['all_rows']) == sum(m[p['key']] for m in j['all'] for p in j['pots'])
    assert 'depEvery' in client.get('/moi').get_data(as_text=True)
    assert 'nopEvery' in client.get('/chi-tieu').get_data(as_text=True)


def test_only_money_handed_in_view(client):
    """Owner Dec 4: "tách nộp tiền với ck ra để xem mỗi số tiền nộp thôi" — the deposits alone, no transfer and no minus row."""
    nop = client.get('/api/moi/deposits?nop=1').get_json()['ck_rows']
    book = [r for r in client.get('/api/moi/deposits').get_json()['all_rows'] if not r['ck']]
    assert nop and sum(r['amount'] for r in nop) == sum(r['amount'] for r in book) and len(nop) == len(book)
    assert all('💳' not in r['place'] and '➖' not in r['place'] for r in nop)
    assert "M.depAll('nop')" in client.get('/moi').get_data(as_text=True)
    assert "Chi.nopCk('nop')" in client.get('/chi-tieu').get_data(as_text=True)


def test_transfer_history_view(client):
    """Owner Dec 3: a view with ONLY the transfers (whole history), phone + computer, same totals as the month table."""
    ck = client.get('/api/moi/deposits?ck=1').get_json()['ck_rows']
    tm = client.get('/api/moi/deposits').get_json()['transfer_months']
    assert ck and sum(r['amount'] for r in ck) == sum(v for m in tm.values() for k, v in m.items() if k != 'n' and not k.startswith('n_'))   # one pot per apartment since Dec 17
    assert [r['day'] for r in ck] == sorted((r['day'] for r in ck), reverse=True)
    for page in ('/moi', '/chi-tieu'):
        h = client.get(page).get_data(as_text=True)
        assert 'js/ck_history.js' in h and 'CkHist.mount(' in h


def test_deposit_book_transfers(client):
    """💳 owner Dec 3: guests paid into Thảo Lê's account are ADDED to the deposit book (pot of their apartment), once."""
    d = client.get('/api/moi/deposits?month=2026-11').get_json()
    ck = [r for r in d['rows'] if r['ck'] and not r.get('off')]
    assert ck and all(r['id'] is None and r['pot'] in ('tn', 'chung') and r['amount'] > 0 for r in ck)
    for p in d['pots']:
        assert p['total'] == sum(r['amount'] for r in d['rows'] if r['pot'] == p['key'])
        assert d['transfer_months']['2026-11'][p['key']] == sum(r['amount'] for r in ck if r['pot'] == p['key'])
    # Dec 29: every transfer counts once, nothing is taken off 3 căn chung any more (30 tr of real money was missing)
    assert not any(r.get('off') or (r['ck'] and r['amount'] < 0) for r in d['all_rows'])
    # the hand-made "Chuyển sổ T12" pair must not count those 2 guests twice
    assert not any(r['note'].startswith('Chuyển sổ T12') for r in d['all_rows'])


def test_booking_picture_time_in_the_address(client, db, app_module):
    """Owner Dec 7 (Doanh Ly 6939686583, "lại xảy ra lỗi không lấy được ảnh đặt phòng"): the guest row came 2 s before its
    picture, the phone asked in between (404) and hid the picture for good. /api/moi/data now says when each picture was
    saved (`shot`); the pages draw it only then, with that time in its address, and a failed load is retried, then said."""
    from sqlalchemy import text
    A = app_module
    bid = db.session.execute(text("SELECT booking_id FROM booking_screenshots ORDER BY created_at DESC LIMIT 1")).scalar()
    if bid:
        assert A.moi_shot_times(db, [bid, 'zz-none'])[bid] > 0 and 'zz-none' not in A.moi_shot_times(db, [bid, 'zz-none'])
        assert A.moi_shot_times(db, [bid + '-p2']).get(bid)          # a split part finds its stay's picture
    d = client.get('/api/moi/data?ahead=60').get_json()
    assert all('shot' in b for b in d['bookings'])
    for page in ('/moi', '/may-tinh'):
        html = client.get(page).get_data(as_text=True)
        assert "onerror=\"this.style.visibility='hidden'\"" not in html and 'shotErr' in html and '&s=${b.shot}' in html



@pytest.mark.db_write
def test_new_property_guests_placed_by_themselves(client, db, booking, app_module):
    """Owner Dec 15 (new apartment Hàng Muối = Booking 17866134, "làm sao để cho nó tự lấy tự động"): a Booking property
    mapped to an apartment (moi_settings 'bkcal_apt') → its new guests land in that apartment; other properties stay
    unplaced; a guest the owner already placed is never moved."""
    A = app_module
    m = A._zbot_get(db, 'bkcal_apt', {}) or {}
    assert str(m.get('17866134')) == '878'
    b1 = booking(guest_name='Zed Muoi', hotel_id='17866134', property_name='The Bridgeview Loft - HaNoi Old Quarter')
    b2 = booking(guest_name='Zed Other', hotel_id='99999999')
    apt = dict(db.session.execute(text("SELECT booking_id, actual_apartment FROM bookings WHERE booking_id = ANY(:b)"),
                                  {'b': [b1, b2]}).fetchall())
    assert apt[b1] == '878' and not apt[b2], apt
    db.session.execute(text("UPDATE bookings SET actual_apartment = '877' WHERE booking_id = :b"), {'b': b1})
    db.session.commit()
    assert A._auto_place_by_property(db, b1) == 0
    assert db.session.execute(text("SELECT actual_apartment FROM bookings WHERE booking_id = :b"), {'b': b1}).scalar() == '877'
    # Dec 15: no property id on the booking (phone / photo / list save) → its listing name decides
    b3 = booking(guest_name='Zed Name Only', property_name='The Bridgeview Loft - HaNoi Old Quarter')
    A._set_property(b3, 'The Bridgeview Loft - HaNoi Old Quarter')
    assert db.session.execute(text("SELECT actual_apartment FROM bookings WHERE booking_id = :b"), {'b': b3}).scalar() == '878'
    # Jan 2 2027 (Symons Dean of Hàng Bè stayed "Chưa xếp", at the bottom of the calendar): every property of the owner
    assert {h: str(m.get(h)) for h in ('16496275', '16332093', '16980252', '17144562')} == {
        '16496275': '1', '16332093': '2', '16980252': '506', '17144562': '877'}
    b4 = booking(guest_name='Zed Be', hotel_id='16332093')
    apt_of = lambda b: db.session.execute(text("SELECT COALESCE(actual_apartment, ''), room_no FROM bookings WHERE booking_id = :b"), {'b': b}).first()
    assert tuple(apt_of(b4)) == ('2', None)                 # the apartment only, the room is the owner's
    client.post('/api/set_actual_apartment', json={'booking_id': b4, 'actual_apartment': ''})
    A._set_property(b4, None, '16332093')
    assert apt_of(b4)[0] == ''                              # taken out by hand → stays out
    d = client.get('/api/moi/data').get_json()
    hm = [a for a in d['apartments'] if a['id'] == 878]
    assert hm and hm[0]['rooms'] == 4 and hm[0]['short'] == 'HM'


def test_new_property_mail_gets_its_listing(db, app_module):
    """Owner Dec 15 (farrell phoebe 5078817873, "căn hộ mới này hệ thống vẫn không lấy được"): the Booking mail of a NEW
    property (no old guest) got no listing → no hotel_id → the extension never opened the guest. Now the listing comes
    from booking_properties too (even cut by the mail), apartment from the owner's map."""
    A = app_module
    hm = ('The Bridgeview Loft - HaNoi Old Quarter', '878')
    assert A._mail_property(db, 'New last-minute booking\nThe Bridgeview Loft - HaNoi Old Quarter\nCheck-in Tue') == hm
    assert A._mail_property(db, "Đặt phòng mới! The Bridgeview Loft - HaNoi Old Qu...") == hm
    # an old property still comes from its guests (name + the apartment its guests are placed in)
    p, apt = A._mail_property(db, 'Booking.com - Đặt phòng mới! Studio Hanoi Old Quarter - Steps to Everything')
    assert p.startswith('Studio Hanoi Old Quarter') and apt == '1'
    assert A._mail_property(db, 'nothing known here') == ('', '')


def test_calendar_jump_to_apartment(client):
    """🏠 owner Dec 20: "lướt quá dài … nút giống nút Tìm khách nhưng chọn căn, chọn Hội Vũ là nhảy đến Hội Vũ luôn" —
    a floating "Chọn căn" button on the calendar opens the apartments (with what is left to collect) and scrolls there."""
    html = client.get('/moi').get_data(as_text=True)
    assert 'onclick="M.aptJump()"' in html and 'id="capt-${a.id}"' in html and "M.aptGo('top')" in html
    assert 'rows = `<div class="cg capt cnone" id="capt-none"' in html      # Jan 2: guests without an apartment come first
    assert '.capt{scroll-margin-top:64px' in html          # lands under the red "đặt phòng mới" banner, not behind it


def test_money_tab_one_way(client):
    """💰 owner Dec 25 ("mỗi lần kiểm tra số tiền phải lướt dài … rất là rối"): one tab Tiền = Chưa trả / Hộp tiền / Đã nộp, ONE
    money line per apartment in the calendar; "Đã thu cả", "Chốt sổ" and the purple tick are gone."""
    import app as A
    assert A.tien_box(1_000_000, 0, None, None) == (0, 1_000_000)
    assert A.tien_box(1_000_000, 0, True, None) == (1_000_000, 0)            # an old tick = everything
    assert A.tien_box(1_500_000, 0, True, 1_000_000) == (1_000_000, 500_000)  # stayed longer after paying → owes the rest
    assert A.tien_box(1_000_000, 1_000_000, True, 1_000_000) == (0, 0)
    d = client.get('/api/moi/data').get_json()
    assert 'paylog' not in d and 'depcheck' not in d and isinstance(d['box_old'], list)
    for b in d['bookings']:
        left = max(b['total'] - b['collected'], 0)
        assert b['box'] >= 0 and b['due'] >= 0 and abs(b['box'] + b['due'] - left) <= 1001, b['id']
    t = client.get('/api/moi/nop').get_json()['trips']
    for x in t:
        assert x['total'] == sum(l['amount'] for l in x['lines']) and x['day'] and x['at']
    html, src = client.get('/moi').get_data(as_text=True), client.get('/may-tinh').get_data(as_text=True)
    for k in ("rows += dueLine(a);", "'Hộp tiền'", "'Đã nộp'", "post('/api/moi/paid'", "post('/api/moi/nop'", 'Giảm ', 'shotErr = (img)',
              "M.cxRestore('", 'Ghi khoản nộp khác', 'M.depBookOpen()'):
        assert k in html, k
    assert "!b.apt && 'Chưa xếp căn', !b.confirmed && 'Chưa xác nhận đến'" in html      # status tags on every guest who owes
    assert "Đã ở ${-b.ciO}/${nt(b)} đêm" in html and "'Đến hôm nay', (b) => b.coO > 0 && b.ciO >= 0" in html   # Dec 26: stay so far
    # Dec 30: the counted amount next to what the app has, before and after the deposit; a count typed by hand is never reset
    for k in ('Tiền đếm được', 'App ghi ', "gapT(x.amount - tSum(x.guests, 'amount'))"):
        assert k in html, k
    # Dec 30 "cần nộp căn nào thì bấm căn đấy": one Nộp button per apartment, nothing ticked beforehand
    assert 'onclick="M.nopSave(${a.id})"' in html and 'M.tSkip' not in html and 'id="tNop"' not in html
    for k in ('dcCard', 'plBox', 'dueBox', 'collectAll', 'Chốt sổ', 'Đã thu cả', '#7C3AED">☑'):
        assert k not in html, k
    assert "post('/api/moi/paid'" in src and 'D.claim(' not in src and 'D.collect(' not in src


@pytest.mark.db_write
def test_money_paid_box_bank_undo(client, db, booking):
    """Tiền mặt → box; discount lowers the price; transfer = done; undo gives everything back; a second tap is refused."""
    P = lambda **k: client.post('/api/moi/paid', json=k)
    row = lambda b: db.session.execute(text("""SELECT b.room_amount, b.collected_amount, COALESCE(b.collector, ''), p.claimed_at IS NOT NULL,
        p.claim_amount, p.disc FROM bookings b LEFT JOIN payment_marks p ON p.booking_id = b.booking_id WHERE b.booking_id = :b"""), {'b': b}).fetchone()
    b1 = booking(room_amount=1_000_000)
    assert P(booking_id=b1, amount=1_000_000, how='cash').status_code == 400          # not placed → which box?
    db.session.execute(text("UPDATE bookings SET actual_apartment = '1' WHERE booking_id = :b"), {'b': b1}); db.session.commit()
    j = P(booking_id=b1, amount=900_000, how='cash', disc=True).get_json()
    r = row(b1)
    assert j['success'] and [float(r[0]), float(r[1] or 0), r[3], float(r[4]), float(r[5])] == [900_000, 0, True, 900_000, 100_000]
    assert P(booking_id=b1, amount=900_000, how='cash').status_code == 409
    from app import _ext_existing, _ext_diff, _ext_fields                              # Booking's price never undoes the discount
    up, _ = _ext_diff(_ext_existing(b1), _ext_fields({'booking_id': b1, 'room_amount': 1_000_000}))
    assert 'room_amount' not in up
    assert P(booking_id=b1, undo=True, last=j['last']).status_code == 200
    r = row(b1)
    assert float(r[0]) == 1_000_000 and not r[3] and not r[5]
    assert P(booking_id=b1, amount=400_000, how='cash').status_code == 200             # paid a part, still owes 600k
    j = P(booking_id=b1, amount=600_000, how='bank').get_json()
    r = row(b1)
    assert float(r[1]) == 600_000 and r[2] == 'THAO LE' and r[3] and float(r[4]) == 400_000
    assert P(booking_id=b1, undo=True, last=j['last']).status_code == 200              # only the transfer goes away
    r = row(b1)
    assert float(r[1] or 0) == 0 and r[3] and float(r[4]) == 400_000
    assert P(booking_id=b1, amount=700_000, how='bank').status_code == 400             # more than what is owed


@pytest.mark.db_write
def test_money_deposit_trip(client, db, booking):
    """One tap deposits several boxes = one trip; the guests become collected; tapped twice = once; undo puts all back."""
    ids = [booking(room_amount=1_000_000), booking(room_amount=700_000), booking(room_amount=500_000)]
    for b, a in zip(ids, ('1', '1', '506')):
        db.session.execute(text("UPDATE bookings SET actual_apartment = :a WHERE booking_id = :b"), {'a': a, 'b': b}); db.session.commit()
        assert client.post('/api/moi/paid', json={'booking_id': b, 'amount': 10_000_000, 'how': 'cash'}).status_code == 400
        amt = {ids[0]: 1_000_000, ids[1]: 700_000, ids[2]: 500_000}[b]
        assert client.post('/api/moi/paid', json={'booking_id': b, 'amount': amt, 'how': 'cash'}).status_code == 200
    key = 'zztest' + ids[0]
    assert client.post('/api/moi/nop', json={'key': key, 'lines': [{'pot': 'zz', 'amount': 5, 'guests': []}]}).status_code == 400
    body = {'key': key, 'lines': [{'pot': 'hb', 'amount': 950_000, 'guests': [ids[0], ids[2]]}, {'pot': 'hv', 'amount': 500_000, 'guests': [ids[2]]}]}
    got = lambda: [float(x or 0) for x in db.session.execute(text("SELECT collected_amount FROM bookings WHERE booking_id = ANY(:b) ORDER BY booking_id"), {'b': ids}).scalars()]
    want = lambda *v: [x for _, x in sorted(zip(ids, v))]
    try:
        # Dec 30 (Hàng Bạc 2.150.000 saved, its guest still in the box): a deposit that takes no guest out of the box is refused, all of it
        for g in ([], [ids[2]]):
            assert client.post('/api/moi/nop', json={'key': key, 'lines': [{'pot': 'hv', 'amount': 1, 'guests': [ids[2]]}, {'pot': 'hb', 'amount': 5, 'guests': g}]}).status_code == 409
        assert not db.session.execute(text("SELECT 1 FROM cash_deposits WHERE batch = :k"), {'k': key}).fetchone()
        assert got() == [0, 0, 0]
        j = client.post('/api/moi/nop', json=body).get_json()
        assert j['success'] and j['guests'] == 2 and j['total'] == 1_450_000, j        # a guest of another apartment is left alone
        assert client.post('/api/moi/nop', json=body).get_json().get('dup')
        assert got() == want(1_000_000, 0, 500_000)                                    # ids[1] was left in the box
        t = [x for x in client.get('/api/moi/nop').get_json()['trips'] if x['key'] == key]
        assert len(t) == 1 and t[0]['total'] == 1_450_000 and sorted(len(l['guests']) for l in t[0]['lines']) == [1, 1]
    finally:
        assert client.post('/api/moi/nop', json={'undo': key}).status_code == 200
    assert got() == [0, 0, 0]
    n = db.session.execute(text("SELECT COUNT(*) FROM payment_marks WHERE booking_id = ANY(:b) AND claimed_at IS NOT NULL"), {'b': ids}).scalar()
    assert n == 3 and not db.session.execute(text("SELECT 1 FROM cash_deposits WHERE batch = :k"), {'k': key}).fetchone()


@pytest.mark.db_write
def test_extra_bed_for_five_guests(client, db, booking):
    """🛏 owner Dec 18 (screenshot "Total guests: 5 adults"): the parsed page stores the guest count; an arrival with 5
    guests is in the cleaner's 8:00 message ("kê thêm 1 nệm + đồ cho người thứ 5") and on the guest card."""
    import app as A
    from datetime import date
    bid = booking(checkin_date='2030-01-10', checkout_date='2030-01-12', listing='Standard Family Room (2 Giường Hội Vũ)')
    try:
        db.session.execute(text("UPDATE bookings SET actual_apartment = '506' WHERE booking_id = :b"), {'b': bid})
        db.session.commit()
        page = {'text': f'Reservation details\nCheck-in\nThu 10 Jan 2030\nCheck-out\nSat 12 Jan 2030\nTotal guests:\n5 adults\n'
                        f'Total rooms\n1\nTotal price\nVND 1,000,000\nGuest name:\nTest Guest\nBooking number:\n{bid}',
                'url': f'https://admin.booking.com/hotel/hoteladmin/extranet_ng/manage/booking.html?res_id={bid}&hotel_id=16980252'}
        assert client.post('/api/ext/booking/parse', json=page).get_json()['parsed']['guests'] == 5
        assert A.guestn_of(db, [bid]) == {bid: 5}
        rows = [x for x in A.extra_beds(db, date(2030, 1, 10)) if x['id'] == bid]
        assert rows and rows[0]['apt'] == 506 and rows[0]['label'] == 'Hội Vũ (chưa xếp phòng)'
        her = A.clean_message(db, date(2030, 1, 10), {'role': 'staff', 'name': 'ZZ Hường', 'apts': [506]})
        assert '🛏 KHÁCH ĐÔNG' in her and 'kê thêm 1 nệm' in her and 'người thứ 5' in her
        assert 'Test Guest' in A.clean_message(db, date(2030, 1, 10), {'name': 'owner'})
        assert 'thêm 2 nệm' in A.extra_bed_text(6) and 'người thứ 5, 6' in A.extra_bed_text(6)
        A.guestn_save(db, bid, 4)
        assert not [x for x in A.extra_beds(db, date(2030, 1, 10)) if x['id'] == bid]
        assert 'const gx = (b, big)' in client.get('/moi').get_data(as_text=True)
    finally:
        db.session.execute(text("DELETE FROM booking_guest_n WHERE booking_id = :b"), {'b': bid})
        db.session.commit()


def test_guest_total_counts_children():
    """Owner Dec 25: "2 adults, 3 children (11, 14 and 16 years old)" was stored as 2 guests."""
    from core.booking_page_parser import guest_total as g, parse_reservation_page
    assert g('2 adults, 3 children (11, 14 and 16 years old)') == 5
    assert g('2 người lớn, 3 trẻ em (11, 14 và 16 tuổi)') == 5
    assert g('5 adults') == 5 and g('1 adult, 1 child (3 years old)') == 2 and g('4 khách') == 4 and g('') is None
    page = {'text': 'Reservation details\nCheck-in\nThu 10 Jan 2030\nCheck-out\nSat 12 Jan 2030\nTotal guests:\n'
                    '2 adults, 3 children (11, 14 and 16 years old)\nTotal rooms\n1\nTotal price\nVND 1,000,000\n'
                    'Guest name:\nTest Guest\nBooking number:\n9990001234',
            'url': 'https://admin.booking.com/hotel/hoteladmin/extranet_ng/manage/booking.html?res_id=9990001234&hotel_id=16332093'}
    assert parse_reservation_page(page)['guests'] == 5


@pytest.mark.db_write
def test_extra_bed_told_after_eight(db, booking, app_module, monkeypatch):
    """Owner Dec 25: the guest was placed at 8:05 and moved to another room the next day → the cleaner was never told. A far
    day is used and every send is replaced; the real 'clean_sent' / 'extra_told' rows are restored."""
    from datetime import datetime
    A = app_module
    now = datetime(2030, 1, 10, 9, 0)
    bid = booking(checkin_date='2030-01-10', checkout_date='2030-01-12', listing='2 PN Hàng Bè')
    girl, sent = {'role': 'staff', 'name': 'ZZ', 'apts': [2]}, []
    monkeypatch.setattr(A, '_staff_people', lambda _x: {'c1': girl})
    monkeypatch.setattr(A, '_staff_chats', lambda _x: {'own': {'on': True, 'name': 'owner'}})
    monkeypatch.setattr(A, 'staff_off_on', lambda *_: set())
    monkeypatch.setattr(A, '_zbot_call', lambda m, b=None, **k: sent.append(('owner', b['text'])) or {'ok': True})
    monkeypatch.setattr(A, '_clean_send', lambda _x, _d, make, note=None: sent.append(('girl', make(girl))) or 1)
    keys = ('clean_sent', 'extra_told')
    old = {k: db.session.execute(text("SELECT value FROM moi_settings WHERE key = :k"), {'k': k}).scalar() for k in keys}
    q = lambda s, **p: (db.session.execute(text(s), {'b': bid, **p}), db.session.commit())
    try:
        A.guestn_save(db, bid, 5)
        assert A.extra_changes(db, now) is False and not sent                       # today's 8:00 message is still to come
        A.clean_sent_save(db, now.date(), [])
        A.extra_told_save(db, now.date(), [])
        q("UPDATE bookings SET actual_apartment = NULL, room_no = NULL WHERE booking_id = :b")
        assert A.extra_changes(db, now) and sent[-1][0] == 'owner' and 'xếp căn' in sent[-1][1]
        q("UPDATE bookings SET actual_apartment = '2', room_no = 1 WHERE booking_id = :b")
        assert A.extra_changes(db, now) and sent[-1][0] == 'girl' and '101' in sent[-1][1] and 'kê thêm 1 nệm' in sent[-1][1]
        n = len(sent)
        assert A.extra_changes(db, now) is False and len(sent) == n                 # told once only
        q("UPDATE bookings SET checkout_date = '2030-01-11' WHERE booking_id = :b")  # moves to 102 on the 11th
        q("""INSERT INTO bookings (booking_id, guest_id, checkin_date, checkout_date, room_amount, booking_status, checkin_status, actual_apartment, room_no)
             SELECT booking_id || '-p2', guest_id, '2030-01-11', '2030-01-12', 1, booking_status, 'confirmed', '2', 2 FROM bookings WHERE booking_id = :b""")
        assert A.guestn_of(db, [bid + '-p2']) == {bid + '-p2': 5}
        nxt = datetime(2030, 1, 11, 9, 0)
        A.clean_sent_save(db, nxt.date(), [])
        assert A.extra_changes(db, nxt) and '102' in sent[-1][1]
        q("UPDATE bookings SET room_no = 1 WHERE booking_id = :b || '-p2'")          # same room → the mattress is there already
        assert not [x for x in A.extra_beds(db, nxt.date()) if x['id'].startswith(bid)]
    finally:
        db.session.rollback()
        q("DELETE FROM bookings WHERE booking_id = :b || '-p2'")
        q("DELETE FROM booking_guest_n WHERE booking_id = :b")
        for k, v in old.items():
            if v is None:
                q("DELETE FROM moi_settings WHERE key = :k", k=k)
            else:
                q("UPDATE moi_settings SET value = :v WHERE key = :k", k=k, v=v)


def test_ask_whatsapp_in_send_sheet():
    """Owner Dec 18: WhatsApp 'Không gửi được' → the 📩 Hỏi WhatsApp qua Booking button right there (no leaving the sheet)."""
    import pathlib, subprocess
    js = pathlib.Path(__file__).resolve().parent.parent / 'static' / 'js' / 'journey.js'
    s = js.read_text(encoding='utf-8')
    assert 'class="askwa"' in s and 'askWaHere' in s and "'/api/moi/ask_wa'" in s and 'j.already' in s
    assert subprocess.run(['node', '--check', str(js)]).returncode == 0


def test_guest_sheet_phone_in_sticky_header():
    """Owner Dec 18: the iPhone share sheet ('Gửi 2 ảnh') covers the lower half — the guest's phone must sit in the
    sheet's header (sticky, under the name) so the right WhatsApp contact can be picked."""
    import pathlib
    s = (pathlib.Path(__file__).resolve().parent.parent / 'templates' / 'moi.html').read_text(encoding='utf-8')
    assert '.shhd{position:sticky' in s and 'class="shhd"' in s and 'class="shph num"' in s and 'ph.slice(-4)' in s


def test_staff_new_cleaner_apartments_and_name(client):
    """Owner Dec 19: 'Tôi muốn thuê một nhân viên cho hàng muối là cô Tuyết, mà không có nút thêm ở đâu cả' — the 👥 sheet
    explains how a new cleaner joins (she messages the bot once), and each cleaner row picks her apartments (chat['apts'],
    her 8:00 rooms) and fixes her name. 'Tuyết' alone already means Hàng Muối (878). Only the throwaway chat is touched."""
    import os
    import app as appmod
    from core.models import db
    assert appmod.clean_side({'name': 'Tuyết', 'role': 'staff'}) == [878]
    assert appmod.clean_side({'name': 'Tuyết', 'role': ''}) == []
    with appmod.app.app_context():
        chats = appmod._zbot_get(db, 'zbot_chats', {}) or {}
        chats['zz-new'] = {'name': 'ZZTEST Snow', 'on': False}
        appmod._zbot_put(db, 'zbot_chats', chats)
        c2 = appmod._zbot_get(db, 'zbot2_chats', {}) or {}
        c2['zz-wrong'] = {'name': 'ZZTEST Nham Bot'}                        # wrote to the booking bot by mistake
        appmod._zbot_put(db, 'zbot2_chats', c2)
    try:
        j0 = client.get('/api/moi/staff').get_json()
        assert {'name': 'ZZTEST Nham Bot', 'bot': 'Bot đặt phòng (Gmail Booking)'} in j0['wrong_bot'] and 'bot_name' in j0
        assert not any(w['name'] == 'ZZTEST Snow' for w in j0['wrong_bot'])
        post = lambda **b: client.post('/api/moi/staff', json=b).get_json()
        j = post(action='role', id='zz-new', role='staff')
        c = next(x for x in j['chats'] if x['id'] == 'zz-new')
        assert c['apts'] == [] and any(a['id'] == 878 for a in j['apartments'])
        j = post(action='apts', id='zz-new', apts=[878, 999999])            # unknown apartment dropped
        assert next(x for x in j['chats'] if x['id'] == 'zz-new')['apts'] == [878]
        j = post(action='rename', id='zz-new', name='  ZZTEST   Tuyết ')
        assert next(x for x in j['chats'] if x['id'] == 'zz-new')['name'] == 'ZZTEST Tuyết'
        assert any(p['name'] == 'ZZTEST Tuyết' for p in j['staff'])
        j = post(action='apts', id='zz-new', apts=[])                        # back to the name rule → Tuyết = 878
        assert next(x for x in j['chats'] if x['id'] == 'zz-new')['apts'] == [878]
    finally:
        with appmod.app.app_context():
            chats = appmod._zbot_get(db, 'zbot_chats', {}) or {}
            chats.pop('zz-new', None)
            appmod._zbot_put(db, 'zbot_chats', chats)
            c2 = appmod._zbot_get(db, 'zbot2_chats', {}) or {}
            c2.pop('zz-wrong', None)
            appmod._zbot_put(db, 'zbot2_chats', c2)
    html = open(os.path.join(os.path.dirname(__file__), '..', 'templates', 'moi.html'), encoding='utf-8').read()
    assert 'Nhắn nhầm bot' in html and 'Không phải</b> bot "Gmail Booking"' in html
    mail = open(os.path.join(os.path.dirname(__file__), '..', 'app_parts', 'p17_mail.py'), encoding='utf-8').read()
    assert 'Nhân viên dọn phòng: hãy tìm và nhắn bot' in mail
    assert '➕ Thêm cô mới' in html and 'M.staffApt(' in html and 'M.staffRename(' in html and 'Dọn căn:' in html


def test_ticked_leaving_guest_says_paid(client):
    """💵 owner Dec 23 (screenshot: ticked guests under TRẢ showed red "Chưa thu" → "nhìn rất hiểu lầm tưởng là khách chưa
    trả tiền … làm lại cái trạng thái là đã trả hay chưa thôi, còn việc thu là việc của tôi"): a ☑ guest = "✓ Đã trả"."""
    html = client.get('/moi').get_data(as_text=True)
    assert "const guestPaid = (b) => b.paid || b.claimed ? '<div class=\"g4\" style=\"color:#15803D\">✓ Đã trả</div>'" in html
    assert 'Chưa trả</div>' in html and "<div class=\"g4\" style=\"color:#DC2626\">Chưa thu</div>" not in html


def _cover_world(A, monkeypatch, off=(), helps=()):
    """Three cleaners, 6 rooms of today, all in memory: nothing is written to the real settings, nothing is sent."""
    from datetime import datetime
    D = datetime(2030, 1, 12, 12, 5)
    chats = {'zz-a': {'name': 'Dung', 'role': 'staff', 'on': True, 'apts': [1, 2]},
             'zz-b': {'name': 'Hường', 'role': 'staff', 'on': True, 'apts': [877, 506]},
             'zz-c': {'name': 'Tuyết', 'role': 'staff', 'on': True, 'apts': [878]},
             'zz-o': {'name': 'Chủ', 'role': 'owner', 'on': True}}
    apts = [{'id': 1, 'rooms': 4, 'name': 'HB'}, {'id': 2, 'rooms': 2, 'name': 'HBe'}, {'id': 877, 'rooms': 4, 'name': 'TN'},
            {'id': 506, 'rooms': 4, 'name': 'HV'}, {'id': 878, 'rooms': 4, 'name': 'HM'}]
    box = {'zbot_chats': chats, 'clean_state': {'day': '2030-01-12', 'done': {}, 'prio': [], 'stay': []}}
    keys, sent = ['1:1', '1:3', '2:2', '877:1', '506:2', '878:1'], []
    W = {'box': box, 'sent': sent, 'off': set(off), 'helps': list(helps), 'chats': chats, 'day': D.date(), 'keys': keys}

    def rooms(_x, _d):
        st = box['clean_state']
        return ([{'key': k, 'apt': int(k.split(':')[0]), 'no': int(k.split(':')[1]), 'prio': False, 'done': st['done'].get(k), 'stay': False,
                  'label': A.clean_label(next(a for a in apts if a['id'] == int(k.split(':')[0])), int(k.split(':')[1]))} for k in W['keys']], st, apts)
    monkeypatch.setattr(A, '_vn_now', lambda: D)
    monkeypatch.setattr(A, '_zbot_get', lambda _x, k, d=None: box.get(k, d))
    monkeypatch.setattr(A, '_zbot_put', lambda _x, k, v: box.__setitem__(k, v))
    monkeypatch.setattr(A, '_zbot_call', lambda m, b=None, timeout=15: (sent.append((b['chat_id'], b['text'])) or {'ok': True}))
    monkeypatch.setattr(A, '_moi_apartments', lambda _x: apts)
    monkeypatch.setattr(A, 'clean_rooms', rooms)
    monkeypatch.setattr(A, 'extra_beds', lambda *_: [])
    monkeypatch.setattr(A, 'staff_off_on', lambda *_: W['off'])
    monkeypatch.setattr(A, 'staff_helps', lambda *_: W['helps'])
    return W


def test_cover_letter_a(app_module, db, monkeypatch):
    """Owner, Dec 28: a cleaner who cleans for another one answers that cleaner's number + the letter a (before, the same
    room was 9 for Hường and 5 for Tuyết)."""
    A = app_module
    W = _cover_world(A, monkeypatch, off={'zz-a'}, helps=[('zz-b', 'zz-a', True), ('zz-c', 'zz-a', True)])     # the owner named both
    c, D = W['chats'], W['day']
    say = lambda who, m: A.staff_clean_reply(db, c[who], m)
    done = lambda: set(W['box']['clean_state']['done'])
    codes = lambda who: [x['c'] for x in A.clean_view(db, D, c[who])]
    assert codes('zz-b') == ['1', '6', '1a', '3a', '6a'] and codes('zz-c') == ['1', '1a', '3a', '6a']     # same code for both
    m = A.clean_message(db, D, c['zz-b'])
    assert 'DỌN GIÙM Dung (nghỉ)' in m and '1a. ' in m and '📖 CÁCH NHẮN PHÒNG DỌN GIÙM' in m
    r = say('zz-b', '1a')
    assert done() == {'1:1'} and '(giùm Dung)' in r
    assert [t for k, t in W['sent'] if k == 'zz-c'][-1].startswith('✅ Hường đã dọn xong: 1a.') and not [1 for k, _ in W['sent'] if k == 'zz-a']
    say('zz-b', '1')
    assert done() == {'1:1', '877:1'}                                   # her own 1 is another room
    say('zz-c', 'xong 3 a, 6a ạ')
    assert done() == {'1:1', '877:1', '1:3', '2:2'}
    say('zz-c', 'bỏ 3a 6a')
    assert done() == {'1:1', '877:1'}
    say('zz-b', 'xong hết')                                             # "all" = her own rooms only
    assert done() == {'1:1', '877:1', '506:2'}
    say('zz-b', 'xong hết a')
    assert done() == {'1:1', '877:1', '506:2', '1:3', '2:2'}
    W['box']['clean_state']['done'] = {}
    say('zz-c', '1 ạ')                                                  # the polite word is not the letter
    assert done() == {'878:1'}
    W['box']['clean_state']['done'] = {}
    assert 'phòng nào' in say('zz-c', '1 a') and not done()             # typed without accents, both open → asks
    assert 'nhắn 3a' in say('zz-b', '3') and not done()                 # forgot the letter → told
    say('zz-b', '9')                                                    # the number used before Dec 28 still works
    assert done() == {'1:1'}
    say('zz-b', 'xong một A ba A')
    assert done() == {'1:1', '1:3'}
    W['box']['clean_state']['done'] = {}
    assert 'Xong hết phòng nào' in say('zz-b', 'xong hết a') and not done()                # typed small, both open → asks
    g = A.staff_handle_text(db, 'zz-b', c['zz-b'], 'hướng dẫn')
    assert '• Xong 2 phòng → nhắn: 1a 3a' in g and '• Nhắn nhầm → nhắn: bỏ 1a' in g and 'Xin nghỉ' in g
    s = A.clean_status(db, D)
    assert 'Dung nghỉ → Hường + Tuyết dọn giùm: còn 3/3' in s and s.count('Hàng Bè') == 1


def test_cover_without_day_off_and_named(app_module, db, monkeypatch):
    """Helping on a normal day: 1a works by itself when only one other room has that number, else the bot asks whose;
    'em dọn giùm cô Dung' says it; the owner naming one cleaner for a day off → only she covers."""
    A = app_module
    W = _cover_world(A, monkeypatch)
    c, D, P = W['chats'], W['day'], A.staff_help_parse
    say = lambda who, m: A.staff_clean_reply(db, c[who], m)
    done = lambda: set(W['box']['clean_state']['done'])
    assert [x['c'] for x in A.clean_view(db, D, c['zz-b'])] == ['1', '6']
    say('zz-b', '3a')
    assert done() == {'1:3'}
    assert 'của ai' in say('zz-b', '1a') and done() == {'1:3'}          # Dung's 1 or Tuyết's 1
    assert P(db, 'em dọn giùm cô Dung', 'zz-b') == ('zz-b', 'zz-a', True)
    assert P(db, 'Hôm nay em làm hộ chị Tuyết', 'zz-b') == ('zz-b', 'zz-c', True)
    assert P(db, 'nhờ cô Dung dọn giùm em', 'zz-b') == ('zz-a', 'zz-b', True)
    assert P(db, 'mai cô Hường dọn thay cô Dung') == ('zz-b', 'zz-a', True)
    assert P(db, 'cô Hường không dọn giùm cô Dung nữa') == ('zz-b', 'zz-a', False)
    assert P(db, 'chị dọn giúp em phòng 3', 'zz-b') is None and P(db, 'em dọn xong đúng giờ', 'zz-b') is None
    assert A.staff_leave_cover(db, 'cô Dung nghỉ mai, cô Hường dọn giùm') == ('zz-b', 'zz-a', True)
    W['helps'] = [('zz-b', 'zz-a', False)]
    say('zz-b', '1a')
    assert done() == {'1:3', '1:1'}
    W['off'], W['helps'] = {'zz-a'}, [('zz-b', 'zz-a', True)]           # the owner named Hường
    assert [x['c'] for x in A.clean_view(db, D, c['zz-c'])] == ['1'] and '6a' in [x['c'] for x in A.clean_view(db, D, c['zz-b'])]
    W['off'], W['helps'] = {'zz-a', 'zz-c'}, []                         # two off → a and b
    assert [x['c'] for x in A.clean_view(db, D, c['zz-b'])] == ['1', '6', '1a', '3a', '6a', '1b']      # the only one left covers both
    W['box']['clean_state']['done'] = {}
    say('zz-b', '1b 6a')
    assert done() == {'878:1', '2:2'}


def test_cover_one_nearest_and_early_clean(app_module, db, monkeypatch):
    """Owner, Jan 1 2027: "một cô nghỉ thì chỉ chọn một cô để làm thôi, ưu tiên cái cô ở gần" + the "dọn sớm" goes to the one
    who covers, not to the one who is off."""
    A = app_module
    W = _cover_world(A, monkeypatch, off={'zz-c'})
    c, D, P = W['chats'], W['day'], A._staff_people(db)
    view = lambda who: [x['c'] for x in A.clean_view(db, D, c[who])]
    assert view('zz-a') == ['1', '3', '6', '1a'] and view('zz-b') == ['1', '6']                       # Hàng Muối → Dung, never Hường
    A.clean_prio(db, '878:1', True)
    to = lambda k: [t for i, t in W['sent'] if i == k]
    assert 'ƯU TIÊN dọn sớm: 1a. Hàng Muối' in to('zz-a')[-1] and not to('zz-b') and not to('zz-c') and 'Đã báo Dung dọn sớm' in to('zz-o')[-1]
    assert 'Tuyết nghỉ → Dung dọn giùm' in A.clean_status(db, D)
    assert A.cover_main(P, {'zz-b'}, 'zz-b') == 'zz-a' and A.cover_main(P, {'zz-a'}, 'zz-a') == 'zz-c'
    assert A.cover_main(P, {'zz-a', 'zz-c'}, 'zz-c') == 'zz-b' and A.cover_main(P, set(P), 'zz-c') is None
    W['off'], before = {'zz-c', 'zz-a'}, {D: A.cover_map(db, D)}                                        # now Dung is off too → all on Hường
    A.cover_tell(db, before, 'zz-a')
    assert sum('nhờ dọn giùm phòng của' in t for t in to('zz-b')) == 2 and len(to('zz-a')) == 1


def test_leave_days_all_of_them(app_module):
    """Owner, Jan 1 2027: cô Tuyết "xin nghỉ 3 ngày mùng 1 2 3 tháng 1" was booked for 3/1 only → on 1/1 the rooms still went to her."""
    from datetime import date, timedelta
    A, T = app_module, date(2026, 12, 31)
    d = lambda *x: [date(2027, 1, v) for v in x]
    for s, want in [('Cô xin nghỉ 3 ngày mùng 1 2 3 tháng 1', d(1, 2, 3)), ('nghỉ 1, 2 và 3/1', d(1, 2, 3)), ('em nghỉ 1/1, 2/1', d(1, 2)),
                    ('xin nghỉ từ mùng 1 đến mùng 3 tháng 1', d(1, 2, 3)), ('nghỉ 1-3/1', d(1, 2, 3)), ('nghỉ mùng một mùng hai tháng một', d(1, 2)),
                    ('em xin nghỉ 3 ngày từ mai', d(1, 2, 3)), ('xin nghỉ 2 ngày 5 tháng 1', d(5, 6)), ('nghỉ thứ 7 và chủ nhật', d(2, 3)),
                    ('em nghỉ mai với mốt', d(1, 2)), ('Mai xin nghỉ 1 ngày', d(1)), ('em nghỉ một ngày mùng 5 tháng 1', d(5)),
                    ('Chủ nhật ngày 3/1 nghỉ', d(3)), ('mai em xin nghỉ ạ', d(1)), ('nghỉ thứ 7', d(2)), ('mốt em nghỉ', d(2)),
                    ('em xin nghỉ một ngày', []), ('hôm nay em xin phép mai nghỉ', d(1))]:
        assert A.staff_leave_days(s, T) == want, s
    for s in ('Chị Hường xin nghỉ 6/11 nhé', 'em nghỉ 20/11'):
        assert A.staff_leave_days(s, date(2026, 11, 1)) == A.staff_parse_days(s, date(2026, 11, 1)), s


@pytest.mark.db_write
def test_three_days_off_one_approval(app_module, db, monkeypatch):
    """One message = three waiting days → one "duyệt" approves them all, each person gets ONE message, one cleaner covers and
    gets the +150k; the owner may name another one → the first is told she is free."""
    from sqlalchemy import text
    A = app_module
    real_off, real_helps = A.staff_off_on, A.staff_helps
    W = _cover_world(A, monkeypatch)
    monkeypatch.setattr(A, 'staff_off_on', real_off); monkeypatch.setattr(A, 'staff_helps', real_helps)
    c = W['chats']
    to = lambda k: [t for i, t in W['sent'] if i == k]
    left = "SELECT COUNT(*) FROM staff_log WHERE chat_id = 'zz-c' AND kind = 'leave' AND status = 'pending'"
    try:
        if db.session.execute(text("SELECT COUNT(*) FROM staff_log WHERE status = 'pending' AND chat_id NOT LIKE 'zz-%'")).scalar():
            pytest.skip('a real request is waiting')
        r = A.staff_handle_text(db, 'zz-c', c['zz-c'], 'Cô xin nghỉ 3 ngày mùng 13 14 15 tháng 1')
        assert '13/1' in r and '14/1' in r and '15/1' in r and 'chỉ hiểu' not in r
        r = A.staff_handle_text(db, 'zz-o', c['zz-o'], 'duyệt')
        assert all(x in r for x in ('13/1', '14/1', '15/1')) and not db.session.execute(text(left)).scalar()
        assert len(to('zz-c')) == 1 and len(to('zz-a')) == 1 and not to('zz-b') and '15/1' in to('zz-a')[0]
        m = {p['id']: p for p in A.staff_month(db, '2030-01')}
        assert len(m['zz-a']['covers']) == 3 and not m['zz-b']['covers'] and m['zz-c']['minus'] == 450000
        A.staff_handle_text(db, 'zz-o', c['zz-o'], 'mai cô Hường dọn giùm cô Tuyết')
        assert 'nhờ dọn giùm' in to('zz-b')[-1] and 'Hường dọn giùm Tuyết rồi' in to('zz-a')[-1]
        A.staff_handle_text(db, 'zz-c', c['zz-c'], 'em xin nghỉ 20, 21/1')
        assert 'Đã hủy' in A.staff_handle_text(db, 'zz-c', c['zz-c'], 'hủy') and not db.session.execute(text(left)).scalar()
        W['sent'].clear()
        r = A.staff_handle_text(db, 'zz-o', c['zz-o'], 'hôm nay cô Tuyết nghỉ, cô Dung dọn giùm')
        assert 'Tuyết nghỉ, Dung dọn giùm' in r and 'nhờ dọn giùm phòng của Tuyết' in to('zz-a')[-1]
    finally:
        db.session.rollback()
        db.session.execute(text("DELETE FROM staff_log WHERE chat_id LIKE 'zz-%'")); db.session.commit()


@pytest.mark.db_write
def test_cover_said_in_zalo(app_module, db, monkeypatch):
    """The words of the owner / a cleaner reach the book (staff_log 'help'), the right one is told, and only the cleaner
    the owner named gets the +150k."""
    from sqlalchemy import text
    A = app_module
    real_off, real_helps = A.staff_off_on, A.staff_helps
    W = _cover_world(A, monkeypatch)
    monkeypatch.setattr(A, 'staff_off_on', real_off); monkeypatch.setattr(A, 'staff_helps', real_helps)
    c = W['chats']
    to = lambda k: [t for i, t in W['sent'] if i == k]
    try:
        r = A.staff_handle_text(db, 'zz-b', c['zz-b'], 'em dọn giùm cô Dung')
        assert 'Đã ghi' in r and '1a' in r and A.staff_helps(db, W['day']) == [('zz-b', 'zz-a', False)]
        r = A.staff_handle_text(db, 'zz-o', c['zz-o'], 'mai cô Dung nghỉ, cô Hường dọn giùm')
        assert 'Dung nghỉ, Hường dọn giùm' in r and 'nhờ dọn giùm phòng của Dung' in to('zz-b')[-1] and not to('zz-c')
        m = {p['id']: p for p in A.staff_month(db, '2030-01')}
        assert len(m['zz-b']['covers']) == 1 and not m['zz-c']['covers'] and not m['zz-b']['extras']
        A.staff_handle_text(db, 'zz-o', c['zz-o'], 'mai cô Tuyết dọn giùm cô Dung')
        assert 'nhờ dọn giùm phòng của Dung' in to('zz-c')[-1]
    finally:
        db.session.rollback()
        db.session.execute(text("DELETE FROM staff_log WHERE chat_id LIKE 'zz-%'")); db.session.commit()


@pytest.mark.db_write
def test_calendar_shows_cleaned_rooms(app_module, db, booking, monkeypatch):
    """Owner, Dec 28: today's cell of an empty room = green only when the cleaner reported it cleaned (or the owner ticked)."""
    from datetime import date, datetime
    from sqlalchemy import text
    A, box = app_module, {}
    real = A._zbot_get
    monkeypatch.setattr(A, '_zbot_get', lambda x, k, d=None: box.get(k, d) if k == 'clean_state' else real(x, k, d))
    monkeypatch.setattr(A, '_zbot_put', lambda x, k, v: box.__setitem__(k, v))
    monkeypatch.setattr(A, '_vn_now', lambda: datetime(2030, 1, 12, 14, 0))
    bid = booking(checkin_date='2030-01-10', checkout_date='2030-01-12')
    db.session.execute(text("UPDATE bookings SET actual_apartment = '877', room_no = 3, checkin_status = 'confirmed' WHERE booking_id = :b"), {'b': bid})
    db.session.commit()
    see = lambda d: A.clean_ready(db, date(2030, 1, d)).get('877:3')
    assert see(11) is None                                      # the guest is inside
    assert see(12) == {'s': 'todo'} and see(13) == {'s': 'ask', 'out': '2030-01-12'}
    A.clean_mark(db, '877:3', True, 'app')
    assert see(12)['s'] == 'done' and see(12)['at'] == '14:00'
    assert see(13) == {'s': 'ok', 'at': '2030-01-12'}           # reported yesterday → still ready today
    A.clean_mark(db, '877:3', False)
    assert see(13)['s'] == 'ask'
    monkeypatch.setattr(A, '_vn_now', lambda: datetime(2030, 1, 13, 9, 0))
    A.clean_mark(db, '877:3', True, 'app')                      # the owner ticks it the next day
    assert see(13)['s'] == 'ok'


@pytest.mark.db_write
def test_search_shows_facts_and_picture(client, db, booking):
    """Owner Dec 31: Tìm khách "ngoài nhắn mẫu ra thì cũng xem lại được thông tin của khách và cả hình đặt phòng" — also for a
    cancelled guest; the 2nd room of a reservation shows the reservation's picture."""
    bid = booking(guest_name='Zed Infosearch')
    try:
        db.session.execute(text("INSERT INTO booking_screenshots (booking_id, full_img, guest_img, mime, method) VALUES (:b, :i, :i, 'image/jpeg', 'cdp')"), {'b': bid, 'i': b'zz'})
        db.session.execute(text("UPDATE bookings SET checkin_status = 'cancelling', property_name = 'ZZ TEST place' WHERE booking_id = :b"), {'b': bid})
        db.session.commit()
        g = next(g for g in client.get('/api/moi/search?q=infosearch').get_json()['guests'] if g['id'] == bid)
        assert g['shot'] and g['state'] == 'Báo hủy' and g['nights'] == 2 and g['property'] == 'ZZ TEST place' and g['added']
        assert (g['total'], g['got'], g['due']) == (1_000_000, 0, 1_000_000)
        assert client.get(f'/api/booking_screenshot/{bid}-2?v=full').data == b'zz'
    finally:
        db.session.rollback()
        db.session.execute(text("DELETE FROM booking_screenshots WHERE booking_id = :b"), {'b': bid}); db.session.commit()
    html = client.get('/moi').get_data(as_text=True)
    assert 'M.findInfo = ' in html and 'Xem thông tin + ảnh đặt phòng' in html


@pytest.mark.db_write
def test_arrival_time_note_and_booking_time(client, db, booking):
    """⏰ Owner Dec 31: note the arrival time, see it on the calendar bar. Own note = eta, the guest's Booking time = eta_bk."""
    from datetime import datetime, timedelta
    import app as A
    day = (datetime.utcnow() + timedelta(hours=7)).date() + timedelta(days=5)
    bid = booking(guest_name='ZZ TEST eta')
    try:
        db.session.execute(text("UPDATE bookings SET checkin_date = :a, checkout_date = :z WHERE booking_id = :b"), {'a': day, 'z': day + timedelta(days=1), 'b': bid})
        db.session.commit()
        A.eta_bk_save(db, bid, '19:00-20:00')
        assert A.eta_bk_of(db, [bid, bid + '-2']) == {bid: '19:00-20:00', bid + '-2': '19:00-20:00'}
        see = lambda: next(b for b in client.get('/api/moi/data').get_json()['bookings'] if b['id'] == bid)
        assert (see()['eta'], see()['eta_bk'], see()['replied']) == ('', '19:00-20:00', False)
        for t in ('19:00', '21:30'):
            assert client.post('/api/arrival_times', json={'booking_id': bid, 'estimated_arrival': t}).get_json()['success']
            assert see()['eta'] == t
        assert client.post('/api/arrival_times', json={'booking_id': bid, 'clear': True}).get_json()['success'] and see()['eta'] == ''
    finally:
        db.session.rollback()
        db.session.execute(text("DELETE FROM arrival_times WHERE booking_id = :b"), {'b': bid})
        db.session.execute(text("DELETE FROM booking_eta_bk WHERE booking_id = :b"), {'b': bid}); db.session.commit()
    for page in ('/moi', '/may-tinh'):
        assert 'etaSet = async' in client.get(page).get_data(as_text=True)


def test_zalo_before_the_guest_arrives(client, db, booking, monkeypatch):
    """🔔 Owner Dec 31: a Zalo message shortly before the arrival time, with the apartment and the room; no room yet → 2 h before."""
    from datetime import datetime, timedelta
    import app as A
    said = []
    monkeypatch.setattr(A, 'mail_notify', lambda _x, m: said.append(m))
    day = (datetime.utcnow() + timedelta(hours=7)).date() + timedelta(days=400)
    at = lambda h, m=0, d=0: datetime(day.year, day.month, day.day, h, m) + timedelta(days=d)
    bid = booking(guest_name='ZZ TEST zalo eta')
    run = lambda now: (said.clear(), A.eta_remind(now), [m for m in said if 'ZZ TEST zalo eta' in m])[2]
    put = lambda sql, **k: (db.session.execute(text(sql), {'b': bid, **k}), db.session.commit())
    try:
        put("UPDATE bookings SET checkin_date = :a, checkout_date = :z, actual_apartment = NULL, room_no = NULL WHERE booking_id = :b",
            a=day, z=day + timedelta(days=2))
        assert run(at(18)) == []                                             # no time known → nothing
        A.eta_bk_save(db, bid, '19:00-20:00')
        assert run(at(16, 50)) == []
        m = run(at(17, 1))
        assert len(m) == 1 and 'CHƯA XẾP PHÒNG' in m[0] and '19h' in m[0] and 'Booking' in m[0]
        assert run(at(17, 2)) == [] and run(at(18, 5)) == []                 # once
        put("UPDATE bookings SET actual_apartment = '2', room_no = 1 WHERE booking_id = :b")
        m = run(at(18, 6))
        assert len(m) == 1 and 'Hàng Bè' in m[0] and 'CHƯA' not in m[0] and run(at(18, 7)) == []
        assert client.post('/api/arrival_times', json={'booking_id': bid, 'estimated_arrival': '01:00'}).get_json()['success']
        assert run(at(18, 8)) == [] and run(at(23, 30)) == []                # the owner's note wins; 1h = the night after
        assert len(run(at(0, 5, 1))) == 1
        assert client.post('/api/arrival_times', json={'booking_id': bid, 'estimated_arrival': '21:00'}).get_json()['success']
        put("UPDATE bookings SET checkin_status = 'confirmed' WHERE booking_id = :b")
        assert run(at(20, 30)) == []                                         # already here
    finally:
        db.session.rollback()
        for q in ("DELETE FROM arrival_times WHERE booking_id = :b", "DELETE FROM booking_eta_bk WHERE booking_id = :b",
                  "DELETE FROM moi_settings WHERE key = 'eta_told:' || :b"):
            put(q)


def test_inline_handlers_can_use_dollar(client):
    """Dec 31: `$` lived only inside the page's script → onclick="…$('#etaT').value" (giờ lẻ) and the split-room select did nothing."""
    import re
    html = client.get('/moi').get_data(as_text=True)
    assert re.search(r'on(click|change)="[^"]*\$\(', html) and 'const $ = window.$ = ' in html
