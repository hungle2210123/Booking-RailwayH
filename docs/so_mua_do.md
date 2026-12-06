# 🛒 Sổ mua đồ homestay — /so-mua-do (p21, owner Dec 6 2026)

Owner: "thêm cái sổ này vào web luôn". The shopping ledger was built on Dec 5 as a claude.ai artifact
(https://claude.ai/artifact/AW5H1ztQzfvLQurEfwdUEe, Studio_HaNoiXua project, source `Studio_HaNoiXua/so_mua_do/index.html`)
for the new 4-floor house. Dec 6 it moved into the web; **the web is now the place it lives** (the artifact was left as it was,
not updated any more).

- Page `templates/so_mua_do.html` = the artifact page with its storage swapped: `api()` / `put()` / `upPic()` / `load()` call
  `/api/somua` instead of claude.ai's db/assets/downloads. Owner page → PIN-locked on Railway (p20), not in HP_OPEN lists.
  Links: /moi Thu tiền tab card "🛒 Sổ mua đồ homestay", /may-tinh nav "🛒 Sổ mua đồ". "‹ Web quản lý" goes back to `/`.
- Data = documents (same shape as the artifact): table `sm_docs (col, id, data JSONB)`, col = `projects` (ten, soPhong, tao)
  · `items` (pid, khu, ten, quyCach, slPhong, slChung, dvt, gia, st can|xem|dat|mua|bo, muc bb|nc|sau, sellerId, link, ngay,
  note, anh[], sua) · `sellers` (ten, kenh, sdt, diaChi, link, note, anh[]). Quantity = slPhong × soPhong + slChung.
  Pictures in `sm_pics` (bytes in the DB), served at `/api/somua/pic/<id>`; deleting a document deletes its pictures that no
  other document uses (a copied đợt shares picture ids); deleting a seller empties `sellerId` of its items.
- API: GET `/api/somua` → all · POST {action: put (col, id, data, merge) | many (col, list) | del (col, id)}.
- Moved data: 1 đợt `nha-moi-4-tang` "Nhà mới 4 tầng (T2–T5)", 4 rooms, 80 items (9 bought), no sellers / pictures.
- Bugs fixed on the way (both were in the artifact): the price field showed "100.000" and read it back as 100 → every save
  of a priced item divided the price by 1000 (now `money()` = digits only; amounts accept "1,5" via `dec()`); the toast's
  "Hoàn tác" button was white on white.
- Adding items from another Claude session (e.g. after a price search): in this repo, inside `app.app_context()`:
  `A.sm_put(db, 'items', '', {'pid': 'nha-moi-4-tang', 'khu': …, 'ten': …, 'slPhong': 1, 'slChung': 0, 'dvt': 'cái',
  'gia': 0, 'st': 'can', 'muc': 'bb', 'anh': []})` (filter the app's startup output — it prints the DB URL).
- Tests: `tests/test_so_mua.py` (page + script, price parsing, links, full flow on a `zztest-…` đợt), `tests/test_khoa.py` (locked).
