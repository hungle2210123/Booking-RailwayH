"""💲 Giảm giá khách này (ext 1.94, owner Dec 30 2026)."""
import os
import shutil
import subprocess

import pytest
from sqlalchemy import text


def test_price_window_walk():
    if not shutil.which('node'):
        pytest.skip('node not installed')
    f = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'bkprice_check.js')
    r = subprocess.run(['node', f], capture_output=True, text=True, encoding='utf-8')
    if 'Cannot find module' in r.stderr:
        pytest.skip('jsdom not installed')
    assert r.returncode == 0, r.stderr


@pytest.mark.db_write
def test_price_api(client, db, booking):
    """The app's price follows the price saved on Booking, never under what the guest paid."""
    BID = booking(room_amount=500000)
    q = lambda: float(db.session.execute(text("SELECT room_amount FROM bookings WHERE booking_id = :b"), {'b': BID}).scalar())
    keep = db.session.execute(text("SELECT value FROM moi_settings WHERE key = 'bk_price_last'")).scalar()
    try:
        j = client.post('/api/ext/price', json={'booking_id': BID}).get_json()
        assert (j['rooms'], j['price'], j['collected'], j['gone']) == (1, 500000, 0, False)
        done = lambda **k: client.post('/api/ext/price_done', json={'booking_id': BID, 'old': 500000, 'new': 400000, **k}).get_json()
        assert done(ok=False, why='zz')['changed'] is False and q() == 500000
        db.session.rollback()
        assert done(ok=True)['changed'] and q() == 400000
        db.session.execute(text("UPDATE bookings SET collected_amount = 400000 WHERE booking_id = :b"), {'b': BID})
        db.session.commit()
        assert done(ok=True, new=300000)['changed'] is False and q() == 400000
        assert client.post('/api/ext/price', json={'booking_id': '9990001299'}).get_json()['rooms'] == 0
        # owner Dec 31 (Anna Banasik, 1 room on Booking, "Đơn này có nhiều phòng"): a stay split in the app ('-p2') is ONE room
        db.session.execute(text("""INSERT INTO bookings (booking_id, guest_id, room_id, guest_name, checkin_date, checkout_date, room_amount, collected_amount, booking_status, checkin_status)
            SELECT booking_id || '-p2', guest_id, room_id, guest_name, checkout_date, checkout_date + 1, 600000, 0, 'confirmed', 'cancelling' FROM bookings WHERE booking_id = :b"""), {'b': BID})
        db.session.commit()
        ask = lambda: client.post('/api/ext/price', json={'booking_id': BID}).get_json()
        j = ask()
        assert (j['rooms'], j['price'], j['collected'], j['gone']) == (1, 400000, 400000, False)      # the cancelled part is left out
        p2 = lambda: float(db.session.execute(text("SELECT room_amount FROM bookings WHERE booking_id = :b"), {'b': BID + '-p2'}).scalar())
        assert done(ok=True, new=400000)['changed'] is False and (q(), p2()) == (400000, 600000)
        db.session.execute(text("UPDATE bookings SET checkin_status = 'confirmed' WHERE booking_id = :b"), {'b': BID + '-p2'})
        db.session.commit()
        assert (ask()['price'], ask()['collected']) == (1000000, 400000)
        assert done(ok=True, new=700000)['changed'] and (q(), p2()) == (400000, 300000)                # only the unpaid part comes down
        # '-2' = a real 2nd room: still by hand, the app's prices are not touched
        db.session.execute(text("UPDATE bookings SET booking_id = :n WHERE booking_id = :b"), {'n': BID + '-2', 'b': BID + '-p2'})
        db.session.commit()
        assert ask()['rooms'] == 2 and done(ok=True, new=500000)['changed'] is False and q() == 400000
    finally:
        db.session.rollback()
        db.session.execute(text("DELETE FROM bookings WHERE booking_id IN (:a, :b)"), {'a': BID + '-p2', 'b': BID + '-2'})
        if keep is None:
            db.session.execute(text("DELETE FROM moi_settings WHERE key = 'bk_price_last'"))
        else:
            db.session.execute(text("UPDATE moi_settings SET value = :v WHERE key = 'bk_price_last'"), {'v': keep})
        db.session.commit()
