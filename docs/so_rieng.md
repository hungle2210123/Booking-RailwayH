# 👩 Sổ riêng — Nộp & Chi for someone else's place (p23, owner Dec 10 2026)

Owner: "thêm một phần riêng biệt chỉ có một căn của chị Thảo … căn mới chưa có dữ liệu … tách biệt hoàn toàn với 3 căn hiện
tại … link khác tách biệt … đừng liên quan tới app quản lý của tôi … tất cả tính năng giao diện đều phải y chang".
Owner's answers (Dec 10): **same server + its own link** (not a 2nd Railway service) · **chị Thảo uses it herself, own PIN** ·
lãi **100% chị Thảo for now** (đổi tỉ lệ on the page) · **no Zalo receipt bot yet**.

## What chị Thảo gets
- Link **`/so/thao/`** = the whole Nộp & Chi (chi.html, same code): overview (Tổng vào − Tổng ra = Còn lại, Gồm, detail panel),
  💸 Thu chi (➕ Thêm khoản, photo, 🏠 Tiền nhà / 🔨 Đầu tư phát sinh, filters, list, receipt), 📊 Thống kê, 📒 Nộp tiền
  (**＋ Ghi tiền nộp** button — only in a sổ riêng; ✏️ Sửa + Xóa a row with her PIN), 🤝 Lãi & chia (🏠 Trả tiền nhà,
  💼 Bỏ vốn, 💸 Đã rút, đổi tỉ lệ), 🔗 Chia sẻ (her own read-only link `/so/thao/chi/xem/<secret>`), 🔒 Riêng tôi.
- One place "Căn chị Thảo" (no place bar), one pot; no 💳 guests' transfers (they come from the hotel's bookings); no bot
  card; no ‹ back to the hotel app. Set-up hạng mục (vật tư, thợ, nội thất…) = vốn, paid back first (a new place, like
  Hàng Muối) — `st_von_units`.

## How it is kept apart (p23_so_rieng.py)
- **Own Postgres schema** `so_thao` (`SO_RIENG[slug]['schema']`): chi_receipts, cash_deposits (+log), so_tien, so_tien_cover,
  moi_settings (her PIN `chi_pin`, device keys `hp_keys`, share secret, tỉ lệ …). Made by the same `_ensure` functions on the
  first request of each process (`so_rieng_ready`: the owner's tables FIRST, then the schema's, flags reset around it).
- **`_SoRiengMW`** (WSGI): `/so/<slug>/…` → strips the prefix, SCRIPT_NAME = `/so/<slug>`, `_SR_CTX` = slug. Only
  `_SR_ALLOW` (Nộp & Chi page + its APIs + /khoa + /static); `/api/chi/bot` and every hotel page / API → 404.
- **`_sr_checkout`** (pool checkout event): `SET search_path TO <schema>` (the schema ALONE → a missing table is an error,
  never the owner's table) or `public`, committed (a rollback cannot undo it), cached per connection (`rec.info['hp_sp']`).
- **2nd lock `_sr_guard`** (first before_request): `SHOW search_path` must equal the schema, else session closed + checked
  again, else 503. `_sr_release` closes an outer session before / after (tests keep one app context → a reused session wrote
  a test row into the owner's book once, Dec 10 — found by the test, row deleted, both fixes added).
- Owner's lists read through functions: `dep_pots`, `st_units`, `st_people`, `st_pct_default`, `st_apt_map`, `st_legacy_end`,
  `st_von_units`, `chi_apts`, `chi_page_cfg` (chi.html `CFG`: places, pots, def, title, base). `_dep_ck_rows` / transfer
  months = none in a sổ riêng. `information_schema` column check filtered by `current_schema()`.
- chi.html: `CFG` + `BASE` — `window.fetch` prefixes every `/…` with the base; `<img src>` and share links too;
  localStorage key `chi_pl_<slug>`.

## Lock / PIN
- Cookie **`hpk_<slug>`**, path `/so/<slug>` (never the owner's `hp_key`); `_HP_CACHE` per sổ (`_hp_ck`, `_hp_cache`).
  Gate redirects to `/so/<slug>/khoa`; the page script's 401 redirect uses the base too.
- Her lock page `sr_khoa_page` / `sr_khoa_api` (not the owner's /khoa): open with PIN · **setup** with a one-time code ·
  lock this device. No "Quên mã" by Zalo (no bot) → the owner makes a new link.
- **Owner side**: button **👩 Chị Thảo** on his Nộp & Chi → `/api/so-rieng` (behind his PIN): link of the sổ, PIN set?,
  devices, rows; **🔑 Tạo link đặt mã PIN** → `/so/thao/khoa?ma=<code>` (sha256 in her `sr_setup`, 7 days, one use; using it
  sets her PIN and locks every other device = also the "quên mã" path). Claude never sets her PIN.

## Tests
`tests/test_so_rieng.py` on a throwaway sổ `zztest` (schema `so_zztest`, dropped after): routes + 404s, data never crosses
(both ways, rows really in the other schema, search_path back to public), own lock + cookie + one-time link, scripts parse.
Adding another sổ riêng = one more entry in `SO_RIENG` (slug, schema, title, who, places, people, pct) + the owner's button
list follows `/api/so-rieng`.
