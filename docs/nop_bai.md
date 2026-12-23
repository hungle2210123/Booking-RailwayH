# 📝 Nộp bài PTE (`core/nop_bai.py`, p25)
Owner, Dec 23 2026: "Có thể tạo chung với trang web booking luôn … giống như cái sổ điểm danh". Replaces the class Google Sheet.
- NOT hotel: own tables `nb_*` (own SQLAlchemy Base, created on first use), blueprint, `/api/nb/*`; reads/writes nothing of booking.
- Doors: `/nop-bai` = owner (behind the PIN) → `/nop-bai/co/<secret>` teacher · `/nop-bai/<secret>` one per student. `/nop-bai/`
  and `/api/nb/` are open in p20. Teacher secret = `nb_cau_hinh.ma_co`, sent as header `X-Ma-Co`; every write needs `X-Nop-Bai: 1`.
- Student data never contains the teacher's private note (`ghi_chu`), other students or other links.
- `tach()` (APEUni share text) exists twice and must stay the same: `core/nop_bai_doc.py` and `static/nop_bai/chung.js` (tested).
- `doc_file_cu` imports the old sheet (.xlsx, one tab per student, "Checked! dd/mm" rows); same answers are never added twice.
- Pages: `templates/nop_bai.html` + `static/nop_bai/` (chung, hs = student, co = teacher). CSP forbids inline scripts / styles.
- Links to it: /may-tinh sidebar, /moi Thu tiền tab, /so-diem-danh. Tests: `tests/test_nop_bai.py`.
