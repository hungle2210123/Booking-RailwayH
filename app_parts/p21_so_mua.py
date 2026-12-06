# p21_so_mua — 🛒 Sổ mua đồ homestay (owner Dec 6 2026: "thêm cái sổ này vào web luôn"). First built on Dec 5 as a claude.ai
# artifact for the new 4-floor house (Studio_HaNoiXua project); now an owner page of the web: /so-mua-do, behind the PIN
# lock (p20) like every hotel page. The artifact's 80 items + its 1 đợt were copied in on Dec 6 (the artifact stays as it was).
#  · Same data shape as the artifact, so its page script stayed almost the same — documents in 3 collections:
#    projects (ten, soPhong, tao) = "đợt mua" · items (pid, khu, ten, quyCach, slPhong, slChung, dvt, gia,
#    st can|xem|dat|mua|bo, muc bb|nc|sau, sellerId, link, ngay, note, anh[picture ids], sua) · sellers (ten, kenh, sdt,
#    diaChi, link, note, anh). Quantity = slPhong × soPhong + slChung; money = quantity × gia.
#  · Table sm_docs (col, id, data JSONB); pictures in sm_pics (bytes in the DB — Railway's disk is wiped on deploy).
#  · Other Claude sessions add items with `sm_put(db, 'items', '', {...})` (see docs/so_mua_do.md).
import json as _sm_json
import secrets as _sm_secrets
from flask import Response

SM_COLS = ('projects', 'items', 'sellers')
SM_READY = False
SM_MAX_DOC = 20000          # characters of JSON per document
SM_MAX_PIC = 6 * 1024 * 1024


def _sm_ensure(_xdb):
    global SM_READY
    if SM_READY:
        return
    for sql in (
        """CREATE TABLE IF NOT EXISTS sm_docs (col VARCHAR(12) NOT NULL, id VARCHAR(40) NOT NULL,
           data JSONB NOT NULL DEFAULT '{}'::jsonb, updated_at TIMESTAMP DEFAULT NOW(), PRIMARY KEY (col, id))""",
        """CREATE TABLE IF NOT EXISTS sm_pics (id VARCHAR(40) PRIMARY KEY, mime VARCHAR(40) NOT NULL DEFAULT 'image/jpeg',
           data BYTEA NOT NULL, created_at TIMESTAMP DEFAULT NOW())""",
    ):
        _xdb.session.execute(text(sql))
    _xdb.session.commit()
    SM_READY = True


def sm_all(_xdb):
    """{'projects': [...], 'items': [...], 'sellers': [...]} — each document = {id, **data}."""
    _sm_ensure(_xdb)
    out = {c: [] for c in SM_COLS}
    for col, did, data in _xdb.session.execute(text("SELECT col, id, data FROM sm_docs ORDER BY col, id")):
        if col in out:
            d = dict(data or {})
            d['id'] = did
            out[col].append(d)
    return out


def sm_put(_xdb, col, did, data, merge=False, commit=True):
    """Save one document (new id when `did` is empty) → its id. merge=True keeps the fields not given."""
    if col not in SM_COLS or not isinstance(data, dict):
        raise ValueError('Sai loại dữ liệu')
    _sm_ensure(_xdb)
    did = str(did or '').strip()[:40] or _sm_secrets.token_urlsafe(9)
    body = {k: v for k, v in data.items() if k != 'id'}
    raw = _sm_json.dumps(body, ensure_ascii=False)
    if len(raw) > SM_MAX_DOC:
        raise ValueError('Ghi chú quá dài')
    upd = 'sm_docs.data || EXCLUDED.data' if merge else 'EXCLUDED.data'
    _xdb.session.execute(text(f"""INSERT INTO sm_docs (col, id, data) VALUES (:c, :i, CAST(:d AS JSONB))
        ON CONFLICT (col, id) DO UPDATE SET data = {upd}, updated_at = NOW()"""), {'c': col, 'i': did, 'd': raw})
    if commit:
        _xdb.session.commit()
    return did


def sm_del(_xdb, col, did):
    """Delete one document + its pictures that no other document uses (a copied đợt shares picture ids)."""
    _sm_ensure(_xdb)
    row = _xdb.session.execute(text("SELECT data FROM sm_docs WHERE col = :c AND id = :i"), {'c': col, 'i': did}).first()
    if not row:
        return False
    _xdb.session.execute(text("DELETE FROM sm_docs WHERE col = :c AND id = :i"), {'c': col, 'i': did})
    if col == 'sellers':        # its items keep their text, only lose the link to the seller
        _xdb.session.execute(text("""UPDATE sm_docs SET data = data || '{"sellerId": ""}'::jsonb
            WHERE col = 'items' AND data->>'sellerId' = :i"""), {'i': did})
    for pid in (row[0] or {}).get('anh') or []:
        used = _xdb.session.execute(text("SELECT 1 FROM sm_docs WHERE data->'anh' ? :p LIMIT 1"), {'p': str(pid)}).first()
        if not used:
            _xdb.session.execute(text("DELETE FROM sm_pics WHERE id = :p"), {'p': str(pid)})
    _xdb.session.commit()
    return True


@app.route('/so-mua-do')
def so_mua_page():
    return render_template('so_mua_do.html')


@app.route('/api/somua', methods=['GET', 'POST'])
def so_mua_api():
    """GET → every document. POST {action: put (col, id, data, merge) | many (col, list) | del (col, id)}."""
    from core.models import db as _xdb
    try:
        if request.method == 'GET':
            return jsonify({'success': True, **sm_all(_xdb)})
        d = request.get_json(silent=True) or {}
        act, col = d.get('action'), d.get('col')
        if col not in SM_COLS:
            return jsonify({'success': False, 'error': 'Sai loại dữ liệu'}), 400
        if act == 'put':
            return jsonify({'success': True, 'id': sm_put(_xdb, col, d.get('id'), d.get('data'), bool(d.get('merge')))})
        if act == 'many':                       # "+ Đợt mới" that copies the whole list of the current đợt
            ids = [sm_put(_xdb, col, '', x, commit=False) for x in (d.get('list') or [])[:1000]]
            _xdb.session.commit()
            return jsonify({'success': True, 'n': len(ids)})
        if act == 'del':
            return jsonify({'success': sm_del(_xdb, col, str(d.get('id') or ''))})
        return jsonify({'success': False, 'error': 'Không rõ việc cần làm'}), 400
    except ValueError as e:
        _xdb.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        _xdb.session.rollback()
        print(f'❌ so_mua_api: {e}')
        return jsonify({'success': False, 'error': 'Chưa lưu được, thử lại sau ít phút'}), 500


@app.route('/api/somua/pic', methods=['POST'])
def so_mua_pic_up():
    """A picture (product, bill, warranty, business card) — the page shrinks it to ≤1600px JPEG first."""
    from core.models import db as _xdb
    f = request.files.get('file')
    if not f or not (f.mimetype or '').startswith('image/'):
        return jsonify({'success': False, 'error': 'Không phải ảnh'}), 400
    raw = f.read()
    if not raw or len(raw) > SM_MAX_PIC:
        return jsonify({'success': False, 'error': 'Ảnh quá lớn'}), 400
    _sm_ensure(_xdb)
    pid = 'p' + _sm_secrets.token_urlsafe(9)
    _xdb.session.execute(text("INSERT INTO sm_pics (id, mime, data) VALUES (:i, :m, :d)"),
                         {'i': pid, 'm': f.mimetype[:40], 'd': raw})
    _xdb.session.commit()
    return jsonify({'success': True, 'id': pid})


@app.route('/api/somua/pic/<pid>')
def so_mua_pic(pid):
    from core.models import db as _xdb
    _sm_ensure(_xdb)
    row = _xdb.session.execute(text("SELECT mime, data FROM sm_pics WHERE id = :i"), {'i': pid[:40]}).first()
    if not row:
        return 'Không có ảnh', 404
    return Response(bytes(row[1]), mimetype=row[0], headers={'Cache-Control': 'private, max-age=31536000, immutable'})
