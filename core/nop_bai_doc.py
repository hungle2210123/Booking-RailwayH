"""Đọc đoạn chia sẻ từ APEUni. Bản JavaScript tương ứng: hàm tach() trong static/nop_bai/chung.js (tests so hai bản)."""
import re
from datetime import datetime

_URL = re.compile(r"https?://[^\s]+")
_MA = re.compile(r"([A-Z][A-Z-]{1,7})\s?#\s?(\d+)|#\s?(\d+)\s+([A-Z][A-Z-]{1,7})\b", re.A)
_DIEM = re.compile(r"Score\s*:?\s*(\d+(?:\.\d+)?)\s*/\s*(\d+)", re.I | re.A)
_MOCK = re.compile(r"mock test", re.I)


def tach(text):
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    out, phan, p = [], [], 0
    for m in _URL.finditer(t):
        phan.append((t[p:m.start()], m[0][:600]))
        p = m.end()
    if p < len(t):
        phan.append((t[p:], ""))
    rong = dict(ma="", diem=None, tong=None)
    for s, url in phan:
        s = s.strip()
        h = list(_MA.finditer(s))
        mock = bool(_MOCK.search(s, h[-1].end() if h else 0))
        for i, a in enumerate(h):
            cuoi = i == len(h) - 1
            d = _DIEM.search(s, a.start(), len(s) if cuoi else h[i + 1].start())
            tong = float(d[2]) if d else 0
            out.append(dict(dang=a[1] or a[4], ma=a[2] or a[3], diem=float(d[1]) if tong else None, tong=tong or None, link=url if cuoi and not mock else ""))
        if mock or (not h and "/mock/" in url):
            out.append(dict(rong, dang="MOCK", link=url))
        elif not h and url:
            out.append(dict(rong, dang="Khác", link=url))
        elif not h and re.search(r"[A-Za-z0-9\u00c0-\u1ef9]", s):
            out.append(dict(loi=s[:80]))
    return out


def dau_vet(b, ngay):
    """Khóa nhận ra bài trùng: mã bài làm trong link, hoặc dạng + mã câu + ngày nếu không có link."""
    m = re.search(r"[?&](?:answer_id|sharing)=([^&]+)", b["link"])
    return (m[1] if m else b["link"] or f"{b['dang']}#{b['ma']}@{ngay}")[:300]


def _ngay(v, nam):
    if isinstance(v, datetime):
        return f"{nam}-{v.month:02d}-{v.day:02d}"
    m = re.search(r"(\d{1,2})/(\d{1,2})(?:/\d+)?\s*$", str(v or "").strip())
    return f"{nam}-{int(m[2]):02d}-{int(m[1]):02d}" if m and 1 <= int(m[2]) <= 12 and 1 <= int(m[1]) <= 31 else ""


def doc_file_cu(f, nay):
    """File Excel cũ: mỗi tab một học viên; cột Ngày, Dạng bài, Link, Nhận xét; dòng 'Checked! dd/mm' là mốc đã chấm."""
    import openpyxl
    nam, kq = nay[:4], []
    for ws in openpyxl.load_workbook(f, read_only=True, data_only=True):
        rows = [(list(r) + [None] * 4)[:4] for r in ws.iter_rows(min_row=2, max_col=4, values_only=True)]
        la_moc = lambda t: str(t or "").strip().startswith("Checked")
        dau = next((x for x in (_ngay(r[2], nam) for r in rows if la_moc(r[2])) if x), nay)
        ds, lo, hien, uoc, loai, truoc = [], [], "", 0, "", ""
        for a, b, t, nx in rows:
            d = _ngay(a, nam) or _ngay(b, nam)
            t, nx, nhan = str(t or "").strip(), str(nx or "").strip(), str(b or "").lower()
            if d:
                hien, uoc = d, 0
            if la_moc(t):
                m, diem = _ngay(t, nam), re.search(r"(\d+/\d+)\s+Date", t)
                for q in lo:
                    q.update(cham="ok", ngay_cham=m)
                if lo:
                    lo[-1]["nhan_xet"] = "; ".join(x for x in (lo[-1]["nhan_xet"], nx, f"Checked {diem[1]}" if diem else "") if x)
                if m > hien:
                    hien, uoc = m, 1
                lo, loai, truoc = [], "", ""
                continue
            for q in tach(t):
                if q.get("loi"):
                    continue
                if q["dang"] != truoc:
                    loai = ""
                truoc = q["dang"]
                if "lớp" in nhan or "o lop" in nhan:
                    loai = "Ở lớp"
                elif "homework" in nhan:
                    loai = "Homework"
                elif "re-do" in nhan:
                    loai = "Làm lại"
                q.update(ngay=hien or dau, uoc=1 if uoc or not hien else 0, loai=loai, nhan_xet=nx, cham="", ngay_cham="")
                ds.append(q)
                lo.append(q)
        kq.append((ws.title.strip(), ds))
    return kq
