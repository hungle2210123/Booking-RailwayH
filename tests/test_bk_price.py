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
    finally:
        db.session.rollback()
        if keep is None:
            db.session.execute(text("DELETE FROM moi_settings WHERE key = 'bk_price_last'"))
        else:
            db.session.execute(text("UPDATE moi_settings SET value = :v WHERE key = 'bk_price_last'"), {'v': keep})
        db.session.commit()
