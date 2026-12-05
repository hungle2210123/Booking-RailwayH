"""📋 Điểm danh lớp học (p19, owner Dec 5 2026): a page of its own at /diem-danh/<secret> for the owner's girlfriend's
PTE classes — classes, students, marks P/L/A, cancelled lessons (C), notes, Excel in the layout of her old sheet."""
import io
import pytest
from sqlalchemy import text


@pytest.fixture()
def tok(app_module, db):
    app_module._dd_ensure(db)
    return app_module._dd_token(db)


def test_page_needs_the_secret_link(client, tok):
    assert client.get('/diem-danh/sai-link').status_code == 404
    assert client.get('/api/dd/data?t=sai').status_code == 404
    assert client.post('/api/dd/marks', json={'t': 'sai', 'c': 1, 'd': '2026-12-01', 'items': [{'s': 1, 'v': 'P'}]}).status_code == 404
    r = client.get(f'/diem-danh/{tok}')
    assert r.status_code == 200 and 'Điểm danh' in r.get_data(as_text=True)
    assert 'noindex' in r.get_data(as_text=True)
    assert client.get('/dd-icon.png').mimetype == 'image/png'


def test_page_script_parses(client, tok):
    import re, shutil, subprocess, tempfile, os
    node = shutil.which('node')
    if not node:
        pytest.skip('node not installed')
    html = client.get(f'/diem-danh/{tok}').get_data(as_text=True)
    for i, js in enumerate(re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', html, re.S)):
        with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as f:
            f.write(js)
        try:
            r = subprocess.run([node, '--check', f.name], capture_output=True, text=True, encoding='utf-8')
            assert r.returncode == 0, f'script #{i}: {r.stderr[:400]}'
        finally:
            os.unlink(f.name)


@pytest.mark.db_write
def test_attendance_flow(client, db, tok):
    """Class + students → marks → 'cả lớp có mặt' → cancel / undo → note → month data → Excel."""
    P = lambda path, **b: client.post(path, json={'t': tok, **b}).get_json()
    cid = None
    try:
        r = P('/api/dd/class', name='ZZ TEST Com', course='PTE', days=[1, 3, 5], time='18:00',
              add=['1. ZZ An', '2) ZZ Bình', 'ZZ Chi'])
        assert r['success']
        cid = r['id']
        k = next(c for c in client.get(f'/api/dd/data?t={tok}&m=2026-12').get_json()['classes'] if c['id'] == cid)
        assert [s['name'] for s in k['students']] == ['ZZ An', 'ZZ Bình', 'ZZ Chi'] and k['days'] == [1, 3, 5]
        a, b, c = (s['id'] for s in k['students'])
        d = '2026-12-01'
        assert P('/api/dd/marks', c=cid, d=d, items=[{'s': a, 'v': 'A'}])['success']
        assert P('/api/dd/marks', c=cid, d=d, items=[{'s': b, 'v': 'P'}, {'s': c, 'v': 'L'}, {'s': 999999999, 'v': 'P'}])['success']
        m = client.get(f'/api/dd/data?t={tok}&m=2026-12').get_json()
        mine = {x['s']: x['v'] for x in m['marks'] if x['c'] == cid}
        assert mine == {a: 'A', b: 'P', c: 'L'}
        assert [x['state'] for x in m['sessions'] if x['c'] == cid] == ['ok']
        # clearing every mark of a lesson without a note removes the lesson again
        P('/api/dd/marks', c=cid, d=d, items=[{'s': a, 'v': ''}, {'s': b, 'v': ''}, {'s': c, 'v': ''}])
        assert not db.session.execute(text("SELECT 1 FROM dd_sessions WHERE class_id = :c"), {'c': cid}).fetchone()
        # cancel = no marks, state huy; a note stays
        P('/api/dd/marks', c=cid, d='2026-12-03', items=[{'s': a, 'v': 'P'}])
        assert P('/api/dd/session', c=cid, d='2026-12-03', state='huy', note='ZZ cô ốm')['success']
        row = db.session.execute(text("SELECT state, note FROM dd_sessions WHERE class_id = :c AND day = '2026-12-03'"), {'c': cid}).fetchone()
        assert tuple(row) == ('huy', 'ZZ cô ốm')
        assert not db.session.execute(text("SELECT 1 FROM dd_marks WHERE class_id = :c"), {'c': cid}).fetchone()
        P('/api/dd/marks', c=cid, d='2026-12-05', items=[{'s': a, 'v': 'P'}, {'s': b, 'v': 'A'}])
        # a class with data cannot be deleted, only archived
        assert not P('/api/dd/class', id=cid, delete=True)['success']
        # Excel = the old sheet's layout
        from openpyxl import load_workbook
        x = client.get(f'/api/dd/excel?t={tok}&m=2026-12')
        assert x.status_code == 200
        wb = load_workbook(io.BytesIO(x.data))
        assert wb.sheetnames == ['Điểm danh', 'Tổng kết', 'Nhật ký buổi học']
        ws = wb['Điểm danh']
        assert 'Tháng 12/2026' in ws['A1'].value and ws.cell(4, 4).value == 'Thứ 3' and ws.cell(5, 4).value == 1
        rows = {ws.cell(r, 3).value: r for r in range(6, ws.max_row + 1)}
        assert ws.cell(rows['ZZ An'], 4 + 2).value == 'C' and ws.cell(rows['ZZ An'], 4 + 4).value == 'P'
        assert ws.cell(rows['ZZ Bình'], 4 + 4).value == 'A'
        log = [r for r in wb['Nhật ký buổi học'].iter_rows(values_only=True) if r[2] == 'ZZ TEST Com']
        assert [(r[3], r[7] or '') for r in log] == [('Hủy', 'ZZ cô ốm'), ('Đã dạy', '')]
        # rename + archive a student, archive the class
        P('/api/dd/class', id=cid, name='ZZ TEST Com 2', days=[], students=[{'id': c, 'name': 'ZZ Chi 2', 'archived': True}], archived=True)
        k = next(c2 for c2 in client.get(f'/api/dd/data?t={tok}').get_json()['classes'] if c2['id'] == cid)
        assert k['archived'] and k['name'] == 'ZZ TEST Com 2' and k['students'][2]['archived'] and k['students'][2]['name'] == 'ZZ Chi 2'
        assert k['students'][0]['all'] == {'P': 1, 'L': 0, 'A': 0}
        # ⚡ quick add (owner Dec 5 "thêm học sinh mới … nhanh gọn nhất"): names at the end, numbering stripped,
        # a student who left ("Nghỉ") with the same name comes back with the history instead of a copy
        q = P('/api/dd/student', c=cid, add=['3. ZZ Dũng', 'zz chi 2'])
        assert q['success'] and sorted((x['name'], x['back']) for x in q['students']) == [('ZZ Chi 2', True), ('ZZ Dũng', False)]
        k = next(c2 for c2 in client.get(f'/api/dd/data?t={tok}').get_json()['classes'] if c2['id'] == cid)
        assert [s['name'] for s in k['students'] if not s['archived']] == ['ZZ An', 'ZZ Bình', 'ZZ Dũng', 'ZZ Chi 2']
        assert len(k['students']) == 4
        assert not P('/api/dd/student', c=cid, add=['  '])['success']
        assert not P('/api/dd/student', c=999999999, add=['ZZ X'])['success']
    finally:
        if cid:
            for t in ('dd_marks', 'dd_sessions', 'dd_students'):
                db.session.execute(text(f"DELETE FROM {t} WHERE class_id = :c"), {'c': cid})
            db.session.execute(text("DELETE FROM dd_classes WHERE id = :c"), {'c': cid})
            db.session.commit()


@pytest.mark.db_write
def test_new_link_stops_the_old_one(client, db, app_module, tok):
    try:
        j = client.post('/api/dd/settings', json={'t': tok, 'new_link': True}).get_json()
        assert j['success'] and j['t'] != tok and j['url'].endswith('/diem-danh/' + j['t'])
        assert client.get(f'/diem-danh/{tok}').status_code == 404
        assert client.get(f'/diem-danh/{j["t"]}').status_code == 200
    finally:
        app_module._zbot_put(db, 'dd_token', tok)
