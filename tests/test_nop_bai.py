"""📝 Nộp bài PTE (p25 + core/nop_bai.py): own nb_* tables, teacher link + one secret link per student.
Flow test = a throwaway class 'ZZ TEST' in the real DB, removed afterwards."""
import json
import os
import subprocess

import pytest
from sqlalchemy import delete, select

from core.nop_bai_doc import tach

H = {'X-Nop-Bai': '1'}
DAN = """RS#3073 shared an answer from PTE APEUni
APEUni AI Score 55/90  https://www.apeuni.com/en/practice/answer_item?answer_id=999001&model=x
SST#40 APEUni  PTEA SST V3.0 AI Score 9.6/12 https://www.apeuni.com/practice/answer_item?answer_id=999002
#94 WFD
#284 WFD
linh nga's APEUni Mock Test Result: https://www.apeuni.com/en/pte/user_center/mock/result_share?sharing=ZZZ
chào cô"""


def test_parser_python_and_js_agree():
    d = tach(DAN)
    assert [(x.get('dang'), x.get('ma'), x.get('diem')) for x in d] == [
        ('RS', '3073', 55), ('SST', '40', 9.6), ('WFD', '94', None), ('WFD', '284', None), ('MOCK', '', None), (None, None, None)]
    assert d[3]['link'] == '' and 'ZZZ' in d[4]['link']
    mau = [DAN, '', 'RA#1 AI Score 0/0 https://a.b/c', 'xin chào', 'DI #75 Score: 44/90 RL#9 AI Score 50/90 https://x.y/?answer_id=5']
    js = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'static', 'nop_bai', 'chung.js')
    code = ('global.document={querySelector(){}};const{tach}=require(process.argv[1]);'
            'console.log(JSON.stringify(JSON.parse(process.argv[2]).map(tach)))')
    r = subprocess.run(['node', '-e', code, js, json.dumps(mau)], capture_output=True, text=True, encoding='utf8')
    assert json.loads(r.stdout) == [tach(x) for x in mau], r.stderr


@pytest.fixture()
def co(db):
    import core.nop_bai as N
    with N.mo_db() as s:
        m = N.ma_co(s)
    return {**H, 'X-Ma-Co': m}


def test_doors(client, app, co):
    app.config['HP_LOCK_FORCE'] = True
    try:
        assert client.get('/nop-bai').headers['Location'].startswith('/khoa')      # owner's door: behind the PIN
        assert client.get('/nop-bai/co/' + co['X-Ma-Co']).status_code == 200
        assert client.get('/nop-bai/co/sai').status_code == 404
        assert client.get('/nop-bai/abc').status_code == 200
        assert client.get('/api/nb/hs/abc').status_code == 404
        for u in ('/moi', '/may-tinh', '/so-diem-danh'):                            # a class link opens nothing of the hotel
            assert client.get(u).headers['Location'].startswith('/khoa')
    finally:
        app.config['HP_LOCK_FORCE'] = None
    assert client.get('/nop-bai').headers['Location'].endswith(co['X-Ma-Co'])


@pytest.mark.db_write
def test_flow(client, co):
    import core.nop_bai as N
    lop = client.post('/api/nb/co/lop', json={'ten': 'ZZ TEST lớp'}, headers=co).json['lop']['id']
    try:
        an, binh = client.post('/api/nb/co/hv', json={'lop': lop, 'ten': 'ZZ An\nZZ Bình\nzz an'}, headers=co).json['hv']
        U = '/api/nb/hs/' + an['ma']
        nop = lambda **k: client.post(U + '/nop', json={'text': DAN, **k}, headers=H).json
        r = nop()
        assert (r['them'], r['trung']) == (5, 0)
        r = nop()
        assert (r['them'], r['trung']) == (0, 5)
        assert client.post(U + '/nop', json={'text': DAN}).status_code == 400       # no header = another site
        client.post(f"/api/nb/co/hv/{an['id']}", json={'ghi_chu': 'BIMAT'}, headers=co)
        b = r['d']['bai']
        assert client.post('/api/nb/co/cham', json={'ds': [{'id': b[0]['id'], 'cham': 'ok', 'nhan_xet': '=1+1 <b>'}]}, headers=co).status_code == 200
        t = client.get(U).get_data(as_text=True)
        assert '=1+1' in t and not any(x in t for x in ('BIMAT', 'Bình', binh['ma'], co['X-Ma-Co']))
        assert client.delete(f"{U}/bai/{b[0]['id']}", headers=H).status_code == 400           # already marked
        assert client.delete(f"/api/nb/hs/{binh['ma']}/bai/{b[1]['id']}", headers=H).status_code == 404
        assert client.delete(f"{U}/bai/{b[1]['id']}", headers=H).status_code == 200
        for m, u in [('get', '/api/nb/co'), ('post', '/api/nb/co/cham'), ('post', '/api/nb/co/lop'), ('post', '/api/nb/co/hv'),
                     ('post', f"/api/nb/co/hv/{an['id']}"), ('post', '/api/nb/co/giao'), ('delete', '/api/nb/co/giao/1'),
                     ('post', f'/api/nb/co/nhap/{lop}'), ('get', f'/api/nb/co/xuat/{lop}'), ('post', '/api/nb/co/doi-link')]:
            assert getattr(client, m)(u, headers=H).status_code == 401, u                    # without the teacher's secret
        assert "'=1+1" in client.get(f'/api/nb/co/xuat/{lop}', headers=co).get_data(as_text=True)
        g = dict(lop=lop, ten='U1', dang='RS', so=3, giao='2026-12-01', han='2026-12-05')
        assert client.post('/api/nb/co/giao', json={**g, 'han': '2026-11-01'}, headers=co).status_code == 400
        gid = client.post('/api/nb/co/giao', json=g, headers=co).json['giao'][0]['id']
        assert client.delete(f'/api/nb/co/giao/{gid}', headers=co).json['giao'] == []
        m = client.post(f"/api/nb/co/hv/{an['id']}", json={'doi_link': 1}, headers=co).json['hv'][0]['ma']
        assert client.get(U).status_code == 404 and client.get('/api/nb/hs/' + m).status_code == 200
    finally:
        with N.mo_db() as s:
            hv = select(N.HocVien.id).where(N.HocVien.lop_id == lop)
            s.execute(delete(N.Bai).where(N.Bai.hv_id.in_(hv)).execution_options(synchronize_session=False))
            for K in (N.HocVien, N.Giao):
                s.execute(delete(K).where(K.lop_id == lop))
            s.execute(delete(N.Lop).where(N.Lop.id == lop))
            s.commit()
