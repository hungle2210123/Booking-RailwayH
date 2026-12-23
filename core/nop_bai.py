"""📝 Nộp bài PTE (chủ web, 23/12/2026: "tạo chung với trang web booking luôn … giống như cái sổ điểm danh").
KHÔNG thuộc phần khách sạn: bảng riêng nb_*, trang riêng, không đọc hay ghi gì của booking. Xem docs/nop_bai.md."""
import csv
import io
import os
import re
import secrets
from datetime import date, datetime, timedelta, timezone
from functools import wraps

from flask import Blueprint, Response, g, jsonify, redirect, render_template, request
from sqlalchemy import Column, Float, ForeignKey, Integer, String, Text, UniqueConstraint, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, declarative_base

from core.nop_bai_doc import dau_vet, doc_file_cu, tach

bp = Blueprint("nop_bai", __name__)
VN = timezone(timedelta(hours=7))
LOAI = ("Homework", "Ở lớp", "Thi thử", "Làm lại")
Base = declarative_base()


def ma_moi():
    return secrets.token_urlsafe(12)


class Lop(Base):
    __tablename__ = "nb_lop"
    id = Column(Integer, primary_key=True)
    ten = Column(String(100), nullable=False)
    muc = Column(Integer, nullable=False, default=50)
    nhac = Column(Integer, nullable=False, default=3)


class HocVien(Base):
    __tablename__ = "nb_hoc_vien"
    id = Column(Integer, primary_key=True)
    lop_id = Column(ForeignKey("nb_lop.id"), nullable=False, index=True)
    ten = Column(String(80), nullable=False)
    ma = Column(String(40), nullable=False, unique=True, default=ma_moi)
    nghi = Column(Integer, nullable=False, default=0)
    ghi_chu = Column(Text, nullable=False, default="")


class Bai(Base):
    __tablename__ = "nb_bai"
    __table_args__ = (UniqueConstraint("hv_id", "dau_vet"),)
    id = Column(Integer, primary_key=True)
    hv_id = Column(ForeignKey("nb_hoc_vien.id"), nullable=False, index=True)
    ngay = Column(String(10), nullable=False)
    gio = Column(String(5), nullable=False, default="")
    loai = Column(String(20), nullable=False, default="")
    dang = Column(String(20), nullable=False)
    ma = Column(String(20), nullable=False, default="")
    diem = Column(Float)
    tong = Column(Float)
    link = Column(Text, nullable=False, default="")
    dau_vet = Column(String(300), nullable=False)
    cham = Column(String(5), nullable=False, default="")  # "" chờ chấm, ok, lai
    ngay_cham = Column(String(10), nullable=False, default="")
    nhan_xet = Column(Text, nullable=False, default="")
    uoc = Column(Integer, nullable=False, default=0)  # ngày suy ra khi nhập file cũ


class Giao(Base):
    __tablename__ = "nb_giao"
    id = Column(Integer, primary_key=True)
    lop_id = Column(ForeignKey("nb_lop.id"), nullable=False, index=True)
    ten = Column(String(200), nullable=False)
    giao = Column(String(10), nullable=False)
    han = Column(String(10), nullable=False)
    dang = Column(String(20), nullable=False, default="")
    so = Column(Integer, nullable=False)
    yeu_cau = Column(Text, nullable=False, default="")


class CauHinh(Base):
    __tablename__ = "nb_cau_hinh"
    khoa = Column(String(40), primary_key=True)
    gia_tri = Column(Text, nullable=False)


_san = False


def mo_db():
    """Phiên làm việc riêng trên cùng cơ sở dữ liệu; lần đầu tạo các bảng nb_* và link cô giáo."""
    global _san
    from core.models import db
    s = Session(db.engine)
    if not _san:
        try:
            Base.metadata.create_all(db.engine)
        except Exception:  # hai tiến trình cùng tạo một lúc
            Base.metadata.create_all(db.engine)
        if not s.get(CauHinh, "ma_co"):
            try:
                s.add(CauHinh(khoa="ma_co", gia_tri=ma_moi()))
                s.commit()
            except IntegrityError:
                s.rollback()
        _san = True
    return s


def ma_co(s):
    return s.get(CauHinh, "ma_co").gia_tri


class Loi(Exception):
    def __init__(self, tb, ma=400):
        self.tb, self.ma = tb, ma


@bp.errorhandler(Loi)
def _loi(e):
    return jsonify(loi=e.tb), e.ma


@bp.before_request
def _truoc():
    # Chỉ nhận lệnh ghi từ chính trang này (chống CSRF)
    if request.method not in ("GET", "HEAD") and request.headers.get("X-Nop-Bai") != "1":
        return jsonify(loi="Yêu cầu không hợp lệ."), 400
    if (request.content_length or 0) > 8 * 1024 * 1024:
        return jsonify(loi="File quá lớn (tối đa 8 MB)."), 413
    g.nb = mo_db()


@bp.teardown_request
def _sau(_):
    db = g.pop("nb", None)
    if db:
        db.close()


@bp.after_request
def _dau(r):
    r.headers["X-Robots-Tag"] = "noindex, nofollow"
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["X-Frame-Options"] = "DENY"
    r.headers["Referrer-Policy"] = "no-referrer"  # link riêng của học viên không lộ sang trang khác
    r.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data:; frame-ancestors 'none'; form-action 'self'; base-uri 'none'"
    r.headers["Cache-Control"] = "no-store"
    return r


def nay():
    return datetime.now(VN).strftime("%Y-%m-%d")


def chuoi(v, n):
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def so(v, a, b, md):
    try:
        return max(a, min(b, int(v)))
    except (TypeError, ValueError):
        return md


def ngay_dung(v):
    try:
        return date.fromisoformat(str(v)).isoformat()
    except ValueError:
        raise Loi("Ngày chưa đúng.")


def than():
    d = request.get_json(silent=True)
    if not isinstance(d, dict):
        raise Loi("Yêu cầu không hợp lệ.")
    return d


def j_bai(b):
    return dict(id=b.id, hv=b.hv_id, ngay=b.ngay, gio=b.gio, loai=b.loai, dang=b.dang, ma=b.ma, diem=b.diem, tong=b.tong,
                link=b.link, cham=b.cham, ngay_cham=b.ngay_cham, nhan_xet=b.nhan_xet, uoc=b.uoc)


def j_giao(x):
    return dict(id=x.id, ten=x.ten, giao=x.giao, han=x.han, dang=x.dang, so=x.so, yeu_cau=x.yeu_cau)


# ---------- Trang ----------
_ST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "nop_bai")
PHIEN_BAN = str(int(max(os.path.getmtime(os.path.join(_ST, f)) for f in os.listdir(_ST))))


@bp.get("/nop-bai")
def trang_chu():
    """Cửa của chủ web: nằm SAU mã PIN (p20 chỉ mở /nop-bai/…), đưa tới trang cô giáo."""
    return redirect("/nop-bai/co/" + ma_co(g.nb))


@bp.get("/nop-bai/<ma>")
def trang_hs(ma):
    return render_template("nop_bai.html", vai="hs", tieu_de="Nộp bài PTE", v=PHIEN_BAN)


@bp.get("/nop-bai/co/<ma>")
def trang_co(ma):
    if not dung_ma_co(ma):
        return "Link này không còn dùng được, xin link mới.", 404
    return render_template("nop_bai.html", vai="co", tieu_de="Cô giáo · Nộp bài PTE", v=PHIEN_BAN)


# ---------- Học viên ----------
def hoc_vien(ma):
    h = g.nb.scalar(select(HocVien).where(HocVien.ma == ma))
    if not h:
        raise Loi("Link không đúng hoặc đã được đổi. Em xin lại link từ cô nhé.", 404)
    if h.nghi:
        raise Loi("Trang nộp bài của em đang tạm dừng. Em liên hệ cô nhé.", 403)
    return h


def du_lieu_hs(h):
    lop = g.nb.get(Lop, h.lop_id)
    return dict(ten=h.ten, lop=lop.ten, muc=lop.muc, nay=nay(),
                giao=[j_giao(x) for x in g.nb.scalars(select(Giao).where(Giao.lop_id == lop.id).order_by(Giao.han, Giao.id))],
                bai=[j_bai(b) for b in g.nb.scalars(select(Bai).where(Bai.hv_id == h.id).order_by(Bai.id))])


@bp.get("/api/nb/hs/<ma>")
def hs_tai(ma):
    return jsonify(du_lieu_hs(hoc_vien(ma)))


def them_bai(h, ds, ngay=None, gio="", loai=""):
    """Thêm các bài chưa có. Trả về (số thêm, số trùng)."""
    co = set(g.nb.scalars(select(Bai.dau_vet).where(Bai.hv_id == h.id)))
    moi = trung = 0
    for b in ds:
        if b.get("loi"):
            continue
        n = b.get("ngay") or ngay
        v = dau_vet(b, n)
        if v in co:
            trung += 1
            continue
        co.add(v)
        moi += 1
        g.nb.add(Bai(hv_id=h.id, ngay=n, gio=gio, loai="Thi thử" if b["dang"] == "MOCK" else b.get("loai", loai), dang=b["dang"][:20], ma=b["ma"][:20],
                     diem=b["diem"], tong=b["tong"], link=b["link"], dau_vet=v, cham=b.get("cham", ""), ngay_cham=b.get("ngay_cham", ""),
                     nhan_xet=b.get("nhan_xet", ""), uoc=b.get("uoc", 0)))
    return moi, trung


@bp.post("/api/nb/hs/<ma>/nop")
def hs_nop(ma):
    h, d = hoc_vien(ma), than()
    loai = d.get("loai") if d.get("loai") in LOAI else LOAI[0]
    ds = tach(str(d.get("text") or "")[:100000])[:200]
    try:
        moi, trung = them_bai(h, ds, nay(), datetime.now(VN).strftime("%H:%M"), loai)
        g.nb.commit()
    except IntegrityError:  # bấm nộp hai lần cùng lúc
        g.nb.rollback()
        moi, trung = 0, len(ds)
    return jsonify(them=moi, trung=trung, d=du_lieu_hs(h))


@bp.delete("/api/nb/hs/<ma>/bai/<int:id>")
def hs_xoa(ma, id):
    h = hoc_vien(ma)
    b = g.nb.get(Bai, id)
    if not b or b.hv_id != h.id:
        raise Loi("Không tìm thấy bài này.", 404)
    if b.cham:
        raise Loi("Bài đã được cô chấm nên không xóa được.")
    g.nb.delete(b)
    g.nb.commit()
    return jsonify(du_lieu_hs(h))


# ---------- Cô giáo ----------
def dung_ma_co(ma):
    return secrets.compare_digest(str(ma or "").encode(), ma_co(g.nb).encode())


def can_co(f):
    """Mọi API của cô phải kèm mã trong link cô giáo (header X-Ma-Co)."""
    @wraps(f)
    def w(*a, **k):
        if not dung_ma_co(request.headers.get("X-Ma-Co")):
            raise Loi("Link cô giáo không còn dùng được, xin link mới.", 401)
        return f(*a, **k)
    return w


@bp.post("/api/nb/co/doi-link")
@can_co
def co_doi_link():
    g.nb.get(CauHinh, "ma_co").gia_tri = m = ma_moi()
    g.nb.commit()
    return jsonify(ma=m)


def lay(kieu, id):
    x = g.nb.get(kieu, id) if isinstance(id, int) else None
    if not x:
        raise Loi("Không tìm thấy dữ liệu này, tải lại trang giúp mình.", 404)
    return x


def du_lieu_co(lop_id=None):
    ds = list(g.nb.scalars(select(Lop).order_by(Lop.id)))
    lop = next((x for x in ds if x.id == lop_id), ds[-1] if ds else None)
    r = dict(nay=nay(), ds_lop=[dict(id=x.id, ten=x.ten) for x in ds], lop=None, hv=[], bai=[], giao=[])
    if lop:
        hv = list(g.nb.scalars(select(HocVien).where(HocVien.lop_id == lop.id).order_by(HocVien.id)))
        r.update(lop=dict(id=lop.id, ten=lop.ten, muc=lop.muc, nhac=lop.nhac),
                 hv=[dict(id=h.id, ten=h.ten, ma=h.ma, nghi=h.nghi, ghi_chu=h.ghi_chu) for h in hv],
                 bai=[j_bai(b) for b in g.nb.scalars(select(Bai).join(HocVien).where(HocVien.lop_id == lop.id).order_by(Bai.id))],
                 giao=[j_giao(x) for x in g.nb.scalars(select(Giao).where(Giao.lop_id == lop.id).order_by(Giao.han.desc(), Giao.id.desc()))])
    return jsonify(r)


@bp.get("/api/nb/co")
@can_co
def co_tai():
    return du_lieu_co(request.args.get("lop", type=int))


@bp.post("/api/nb/co/lop")
@can_co
def co_lop():
    d = than()
    ten = chuoi(d.get("ten"), 100)
    if not ten:
        raise Loi("Cần điền tên lớp.")
    x = lay(Lop, d["id"]) if d.get("id") else Lop()
    x.ten, x.muc, x.nhac = ten, so(d.get("muc"), 1, 100, 50), so(d.get("nhac"), 1, 60, 3)
    g.nb.add(x)
    g.nb.commit()
    return du_lieu_co(x.id)


@bp.post("/api/nb/co/hv")
@can_co
def co_them_hv():
    d = than()
    lop = lay(Lop, d.get("lop"))
    co = {t.lower() for t in g.nb.scalars(select(HocVien.ten).where(HocVien.lop_id == lop.id))}
    n = 0
    for t in re.split(r"[\n,;]+", str(d.get("ten") or "")):
        t = chuoi(t, 80)
        if t and t.lower() not in co:
            co.add(t.lower())
            g.nb.add(HocVien(lop_id=lop.id, ten=t))
            n += 1
    if not n:
        raise Loi("Chưa có tên mới, hoặc tên đã có trong lớp.")
    g.nb.commit()
    return du_lieu_co(lop.id)


@bp.post("/api/nb/co/hv/<int:id>")
@can_co
def co_sua_hv(id):
    h, d = lay(HocVien, id), than()
    if chuoi(d.get("ten"), 80):
        h.ten = chuoi(d["ten"], 80)
    if "ghi_chu" in d:
        h.ghi_chu = str(d["ghi_chu"] or "")[:3000]
    if "nghi" in d:
        h.nghi = 1 if d["nghi"] else 0
    if d.get("doi_link"):
        h.ma = ma_moi()
    g.nb.commit()
    return du_lieu_co(h.lop_id)


@bp.post("/api/nb/co/giao")
@can_co
def co_giao():
    d = than()
    x = lay(Giao, d["id"]) if d.get("id") else Giao(lop_id=lay(Lop, d.get("lop")).id)
    x.ten, x.dang, x.yeu_cau = chuoi(d.get("ten"), 200), chuoi(d.get("dang"), 20), str(d.get("yeu_cau") or "").strip()[:1000]
    x.giao, x.han, x.so = ngay_dung(d.get("giao")), ngay_dung(d.get("han")), so(d.get("so"), 0, 999, 0)
    if not x.ten or not x.so:
        raise Loi("Cần điền tên bài và số câu.")
    if x.han < x.giao:
        raise Loi("Hạn nộp phải sau ngày giao.")
    g.nb.add(x)
    g.nb.commit()
    return du_lieu_co(x.lop_id)


@bp.delete("/api/nb/co/giao/<int:id>")
@can_co
def co_xoa_giao(id):
    x = lay(Giao, id)
    lop = x.lop_id
    g.nb.delete(x)
    g.nb.commit()
    return du_lieu_co(lop)


@bp.post("/api/nb/co/cham")
@can_co
def co_cham():
    ds = than().get("ds")
    if not isinstance(ds, list) or len(ds) > 1000:
        raise Loi("Yêu cầu không hợp lệ.")
    for x in ds:
        b = lay(Bai, x.get("id") if isinstance(x, dict) else None)
        b.cham = x.get("cham") if x.get("cham") in ("ok", "lai") else ""
        b.ngay_cham = nay() if b.cham else ""
        b.nhan_xet = str(x.get("nhan_xet") or "").strip()[:1000]
    g.nb.commit()
    return jsonify(nay=nay())


@bp.post("/api/nb/co/nhap/<int:id>")
@can_co
def co_nhap(id):
    lop, f = lay(Lop, id), request.files.get("file")
    try:
        ds = doc_file_cu(io.BytesIO(f.read()), nay())
    except Exception:
        raise Loi("Không đọc được file. Hãy tải file cũ về dạng Excel (.xlsx) rồi chọn lại.")
    co = {h.ten.lower(): h for h in g.nb.scalars(select(HocVien).where(HocVien.lop_id == lop.id))}
    moi = trung = 0
    for ten, bai in ds:
        h = co.get(ten.lower())
        if not h:
            h = HocVien(lop_id=lop.id, ten=ten[:80])
            g.nb.add(h)
            g.nb.flush()
        a, b = them_bai(h, bai)
        moi, trung = moi + a, trung + b
    g.nb.commit()
    return jsonify(hv=len(ds), them=moi, trung=trung)


@bp.get("/api/nb/co/xuat/<int:id>")
@can_co
def co_xuat(id):
    lop, out = lay(Lop, id), io.StringIO()
    w = csv.writer(out)
    w.writerow(["Học viên", "Ngày nộp", "Giờ", "Loại", "Dạng bài", "Mã câu", "Điểm", "Thang điểm", "Trạng thái", "Ngày chấm", "Nhận xét", "Link"])
    an = lambda v: "'" + v if isinstance(v, str) and v[:1] in "=+-@\t\r" and v else v
    for b, ten in g.nb.execute(select(Bai, HocVien.ten).join(HocVien).where(HocVien.lop_id == lop.id).order_by(HocVien.id, Bai.ngay, Bai.id)):
        w.writerow([an(v) for v in (ten, b.ngay, b.gio, b.loai, b.dang, b.ma, b.diem, b.tong, {"ok": "Đã chấm", "lai": "Làm lại"}.get(b.cham, "Chờ chấm"), b.ngay_cham, b.nhan_xet, b.link)])
    return Response("\ufeff" + out.getvalue(), mimetype="text/csv", headers={"Content-Disposition": f"attachment; filename=nop-bai-lop-{lop.id}.csv"})
