"""tools/cong_suat_doanh_thu.py — chỉ hàm thuần, không đụng database."""
import importlib.util
import os
from datetime import date

import pytest

_p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools', 'cong_suat_doanh_thu.py')
_s = importlib.util.spec_from_file_location('cong_suat', _p)
CS = importlib.util.module_from_spec(_s)
_s.loader.exec_module(CS)


def bk(i, ci, co, amount=0, got=0, st='confirmed', bs='confirmed', apt='1', **k):
    return dict(dict(booking_id=i, guest_name=i, checkin_date=ci, checkout_date=co, room_amount=amount, collected_amount=got, commission=0,
                     collector='', booking_status=bs, checkin_status=st, arrival_confirmed=False, actual_apartment=apt, room_no=1,
                     accommodation_name='', taxi_amount=0), **k)


def test_nights_and_money_per_month():
    rooms = [{'apt': '1', 'created': None}] * 2 + [{'apt': '877', 'created': None}]
    rows = [bk('qua thang', date(2026, 8, 30), date(2026, 9, 2), 900, 900),                    # 2 đêm T8, 1 đêm T9
            bk('huy', date(2026, 9, 5), date(2026, 9, 9), 900, st='cancelling'),
            bk('huy co tien', date(2026, 9, 5), date(2026, 9, 9), 900, 500, st='cancelling'),   # chỉ doanh thu
            bk('khong den', date(2026, 9, 5), date(2026, 9, 6), 700, st=None),                  # bỏ
            bk('dau nam', date(2026, 2, 5), date(2026, 2, 7), 800, st=None, apt=None),          # trước khi có nút xác nhận → tính
            bk('chua thu', date(2026, 9, 29), date(2026, 10, 3), 400)]                          # sau ngày chốt chỉ là đã đặt
    r = CS.compute(rows, rooms, 2026, date(2026, 9, 30), date(2026, 12, 1))
    M = r['month']
    assert (M[8]['dem'], M[8]['tien']) == (2, 600)
    assert (M[9]['dem'], M[9]['tien'], M[9]['phi_huy'], M[9]['chua_thu']) == (3, 300 + 500 + 200, 500, 200)
    assert (M[2]['dem'], M[2]['dau_nam']) == (2, 800)
    assert sum(r['booked'].values()) == 2 and M[10]['co_the'] == 0
    assert M[1]['co_the'] == 62 and M[8]['co_the'] == 62 + 26                                   # Thọ Nhuộm bán từ 6/8


def test_tax_by_quarter():
    b = 1_000_000_000
    assert CS.tax_by_quarter([b / 4] * 4) == [(0.0, 0.0)] * 4                                   # đúng 1 tỷ: không thuế
    t = CS.tax_by_quarter([0.4 * b, 0.4 * b, 0.4 * b, 0.8 * b])
    assert sum(x for x, _ in t) == pytest.approx(0.05 * 2 * b)
    assert [round(y) for _, y in t] == [0, 0, 2_800_000, 11_200_000]                            # 2% × phần vượt 1 tỷ × 70%


def test_gap_found():
    days = set(CS.days_between(date(2026, 7, 1), date(2026, 7, 31))) - set(CS.days_between(date(2026, 7, 10), date(2026, 7, 20)))
    assert CS.data_gaps(days, date(2026, 7, 1), date(2026, 7, 31)) == [(date(2026, 7, 10), date(2026, 7, 20))]
