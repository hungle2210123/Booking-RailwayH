# 💼 Lãi lỗ & chia tiền — /so-tien (p22, owner Dec 6 2026), part of 📒 Sổ nộp tiền

Owner: "trong phần nộp tiền làm thêm phần trả tiền nhà … thu chi riêng Thọ Nhuộm, Hàng Muối, 3 căn chung … chia % lợi nhuận
sau khi trừ hết chi thu, chia 6 và 4 cho tôi và A Tí" + "mọi thứ bao quát hết ở phần nộp tiền về tiền bạc".
Owner's answers (Dec 6): **6/4 for Thọ Nhuộm + Hàng Muối**, 3 căn chung = his alone · **vốn paid back first, then split** ·
**income = only money really received** (no computed room revenue).

- Entry points (in the Sổ nộp tiền card of /moi Thu tiền tab): "🏠 Trả tiền nhà" → `/so-tien#nha` (opens the rent sheet),
  "💼 Lãi lỗ · chia tiền ›" → `/so-tien`. Also /may-tinh nav and the /chi-tieu Nộp tab hint (owner only, never on the shared link).
  Owner page → PIN-locked on Railway (p20).
- Places `ST_UNITS`: tn Thọ Nhuộm · chung 3 căn chung · hm Hàng Muối. Chips "Cả 3 nơi" (each place's month + rent status +
  "Phần Tôi / A Tí tháng này") and one place (month nav).
- Per month: **VÀO** = 💵 cash handed in + 💳 transfers to Thảo Lê (the Sổ nộp tiền pots, p15 `_dep_book`, incl. the ➖ rows)
  + ➕ thu entries · **RA** = 🏠 rent spread evenly over the months it pays for (`st_spread`, last month takes the rest)
  + ➖ chi entries → **LÃI**.
- Entries typed on the page = table `so_tien` (typ thu / chi / nha / von / rut, who me/ti for von + rut, cover_from/cover_n
  for nha). Delete = `deleted_at` (row kept = history). `ST_CATS` = hạng mục chips.
- The Thu chi book (p18 `chi_receipts`, not 🔒 riêng) is read in: căn → place (`st_unit_of_apt`: Thọ Nhuộm → tn; Hàng Bạc /
  Hàng Bè / Hội Vũ / 3 căn → chung; Hàng Muối / Chung / none → hm, because that book was the Hàng Muối project);
  hạng mục → type (`st_receipt_type`): Thuê nhà = rent; `_RC_VON` (vật tư, nhân công, mộc, nội thất, cọc nhà, môi giới) = vốn
  of its payer ('A tí' → A Tí, else the owner — rows with no payer are counted as the owner's and the page says how much);
  `_RC_SKIP_THU` (gia đình góp / cho mượn, vốn đầu tư / vay, góp vốn, cọc khách thuê) = not income. A Thu chi rent row
  gets its months in `so_tien_cover` ("Mấy tháng?" — the rent card lists rows not set yet, amber).
- Payback + split (`st_compute`, pure — tests feed it rows), per place month by month: cum. profit pays back cum. vốn first;
  only the profit above it is split (`so_tien_pct` in moi_settings, default `ST_PCT_DEFAULT` tn 60 / hm 60 / chung 100; the
  rest = A Tí). A loss month after payback gives a negative split. Payback goes to each person by their share of the vốn.
  Table "Từ đầu đến nay": Hoàn vốn · Lãi được chia · Đã rút (💸 rut entries) · Còn được nhận.
- Rent card status: red "Chưa trả tiền nhà Tn" (this month not covered) · amber "Sắp đến hạn" (next month not covered) ·
  green "Đã trả đến hết Tn" · grey nothing recorded. "Mỗi tháng" = last payment ÷ its months.
- Dec 6 state: Hàng Muối's 174 tr rent (Thu chi id 63, 20/11) has no months yet (174 ÷ 6 = 29 tr = its 29 tr deposit →
  probably 6 months from T11, owner to confirm with "Mấy tháng?"). Thọ Nhuộm / 3 căn chung have no rent or costs typed yet,
  so their lãi is only the money received until the owner types them.
- Tests: `tests/test_so_tien.py` (spread, places, a full month with payback + split + rent status, page + links, add / delete /
  cover / pct on the real DB with `ZZ TEST` rows), `tests/test_khoa.py` (locked).
