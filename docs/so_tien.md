# 📒 Sổ thu chi · 3 nơi (+ chia tiền) — p22 (owner Dec 6 2026), part of 📒 Sổ nộp tiền

- **Dec 17 (owner: "Làm lại phần nộp tiền … mỗi căn là một phần nộp tiền riêng để giám sát cực kỳ chặt chẽ, chứ không phải là
  làm 3 căn chung nữa"; asked: old money → "Giữ sổ cũ riêng", split → "Giữ như cũ")**: ONE POT + ONE BOOK PER APARTMENT from
  `DEP_SPLIT_DAY` = 2026-12-17 (p15): tn Thọ Nhuộm · hm Hàng Muối · hb Hàng Bạc · hbe Hàng Bè · hv Hội Vũ, then
  `chung` = "3 căn chung (cũ)" = everything before that day, closed (`DEP_OLD_POTS`: POST deposit / /api/sotien add with a day
  ≥ split → 400 "đã khóa"; /moi card shows it only when it has money, no ＋). `dep_pot_of(apt, day)` = the pot of a guest's
  transfer (877 tn, 878 hm always; before the split 1/2/506/none → chung; after → hb/hbe/hv, no apartment → chung "Chưa xếp
  căn"). The Thọ Nhuộm-transfer offset (− chung) only before the split. `st_unit_of_apt(apt, day)` is date-aware the same way;
  "3 căn chung" said / chosen after the split = chưa rõ sổ (removed from CHI_APTS / bot words; bot asks for the apartment).
  `ST_PCT_DEFAULT` hb/hbe/hv = 100 (owner's alone, as the shared book was). Page config `chi_page_cfg` builds the 6 places
  from ST_UNITS + `ST_COLORS` (p23); place bar 4 per row on the phone, 8 on a computer. Phone tables: per-pot columns
  replaced by one wrapping line per month (`potLine`, moi.html). Test `test_each_apartment_its_own_book`.

- **Dec 7 evening, owner: "phần Sổ thu chi này không cần thiết, xóa đi vì đã gộp chung với Sổ nộp tiền" + "thống kê tôi đã
  chia ra tiền nhà riêng, đầu tư phát sinh riêng … đã bị mất"** →
  - `/so-tien` page + `templates/so_tien.html` REMOVED; the route redirects (`?u=tn` → `/chi-tieu?pl=tn#lai`). /may-tinh nav
    link gone. `/api/sotien` stays (data + POST add / del / cover / pct).
  - Its buttons now live in Nộp & Chi → 🤝 Lãi & chia (chi.html `laiSheet` / `coverSheet` / `pctSheet` / `vonList`):
    🏠 Trả tiền nhà (amount, from month, n months → a Thu chi row in the 🏠 Tiền nhà book + so_tien_cover) · 💼 Bỏ vốn ·
    💸 Đã rút (who + hạng mục) · "Ghi mấy tháng" on an unset rent row · "đổi tỉ lệ" · folded "Vốn bỏ vào · tiền đã rút" list
    with ✕. "Xem các khoản ›" = that book in the Thu chi tab. Thu / chi = the page's ➕ Thêm khoản.
  - 📚 Thu chi theo sổ tiles are BACK under the overview (`bookTiles()` in `drawBooks`, the 9be7df2 cleanup had removed them):
    🏠 Tiền nhà · 🔨 Đầu tư phát sinh (Ra / Vào / Vào − ra or "Còn phải bù") · 🔒 Riêng tôi — the books ticked + period;
    tap = only that book (list + 📊 Thống kê follow), "↩ Xem cả 2 sổ". These are raw Thu chi rows by `book`, so they include
    vốn / loans; the 3 big numbers above are the lãi view (pots + `mt` rule).
  Everything below about the page itself is history.
- **Dec 7 later (owner: "Tiền vào 16 triệu đây là gì? tìm không thấy … cần khoản thu trừ cho phần chi … khó bao quát tổng
  tiền vào, tổng tiền ra, còn lại bao nhiêu")** — the 16 tr was the lãi rule (14 tr Cọc hủy + 2 tr) while the tiles below
  counted everything → TWO ways of counting on one screen. Now the top of /chi-tieu (`drawBooks` + `cashOf(keys)`) has ONE:
  **Tổng tiền vào − Tổng tiền ra = Còn lại** = every đồng of the books ticked (pots nop + ck, every Thu chi row incl. loans /
  góp / cọc / vốn; never 🔒). Several books → a row each (tap = that book). "Gồm những gì": 💵 Tiền phòng khách trả (pots, tap
  = Nộp tiền tab) · 🏠 Tiền nhà · 🔨 Đầu tư phát sinh (tap = only that book) + Tổng — the rows add up to the totals. Folded
  "Từng hạng mục": every hạng mục in / out, tap = `Chi.catGo(kind, cat)` → exactly those items in the Thu chi list.
  🔒 Riêng tôi = one line under it (not counted). The book tiles are gone again (the table replaces them).
  The business LÃI (no vốn / loans, `pfig` + /api/sotien) is only in 🤝 Lãi & chia, labelled "Lãi kinh doanh từ đầu" + a
  line saying what is not counted. Test `test_overview_cash_adds_up`. Hàng Muối all: 435.000.000 − 425.010.000 = 9.990.000.
- **Dec 8 (owner: "phần đầu tư phát sinh và tiền nhà hiện ở bên trái … chi tiết hơn … ở giữa dư thừa, bận quá")** — Thu chi
  tab left column (`#led` = `bookPanel()`): one card per book (🏠 Tiền nhà · 🔨 Đầu tư phát sinh · 🔒 when open): Vào / Ra /
  Còn lại ("Còn phải bù"), then every hạng mục ⬆️ Ra and ⬇️ Vào with a bar; tap a line = `Chi.bc(book, kind, cat)` (only those
  items, tap again = all), "Chỉ xem sổ này" = that book. Open on the computer, folded on the phone (`BKO` remembers a toggle).
  The counts card and the folded ledger / book chips are gone; ai trả · căn stay folded ("🔎 Lọc thêm"). Middle list calmer:
  no "Chi theo ngày" ribbon (Thống kê has the day chart), one-line "⚠️ N khoản thiếu thông tin", the dark total only when a
  filter is on (else once at the bottom), amber "+ …" chips only while "Chỉ xem khoản thiếu". Side column 330 px; the top
  overview is max 820 px wide on a big screen (the right of it = the detail below).
- **Dec 8 later (owner: "bấm vào đầu tư phát sinh thì tất cả hạng mục vào và ra hiển thị ở bảng bên phải trống này, chi tiết
  nhất, phân loại kỹ càng, bao quát nhất")** — `#sum` = `.ovw` grid: left the overview, right `detailPanel(C, keys)`:
  the "Gồm" row chosen (🏠 / 🔨 = `BOOK`, 💵 = `GSEL='pot'` via `Chi.gsel`) or, with nothing chosen (computer only),
  📚 everything with the same totals as the left (the pots' tiền phòng = one line that opens `potDetail`). Content: Vào / Ra /
  Còn lại · ⬆️ Tiền ra and ⬇️ Tiền vào tables per hạng mục (số khoản · tổng · % · bar; the book under it when all) — open a
  row = "Trả cho ai / mua gì" (grouped receivers, n lần, top 12), Ai trả chips, Sổ chips (several books), "Xem N khoản này" =
  `Chi.catGo(kind, cat, book)` · 👤 Ai bỏ tiền ra / Tiền vào từ ai · Theo tháng (cả dự án). `potDetail`: tiền mặt / CK / tổng
  by sổ and by month + link to the Nộp tiền tab. Phone: the panel opens under the table only when a row is chosen. On the
  computer the left "Từng hạng mục" fold is hidden (the panel has it). Classes `.dcn` / `.dsh` (NOT `.dn` / `.dh`: taken by
  the donut and the day header).
- **🛡 Never the same money twice (Dec 21, owner: "đừng bao giờ để trường hợp trùng này xảy ra, phải được kiểm tra thật là kỹ, nếu
  không số liệu sẽ bị sai")** — he sent 2 November receipts again from TPBank's "Đã gửi thành công" screen: the parser took the SENDER as
  receiver and the first copies had no code → saved twice. Now p18 `chi_find_dup` / `_chi_pair` = ONE check for the bot's pictures, spoken
  items, ➕ web add and Lãi & chia. 'dup' (same code, also half a code / O↔0 I↔1 · same picture · same minute + receiver · same words within
  10 min) → not saved. 'suspect' (same amount within 24 h + same receiver, voice + receipt, same minute with other names) → bot saves with
  "⚠️ NGHI TRÙNG", web asks first (`force=1`). Two different bank codes = two real transfers. Page top `#dups` = ⚠️ N cặp nghi trùng
  (`chi_suspects`, all months): Xóa cái này / Không trùng (`/api/chi/notdup`, moi_settings `chi_notdup`). Advisory lock + `zbot3_seen` =
  a Zalo copy on another worker is ignored. Cash deposits: same căn + amount within 2 min = one. Test `test_never_the_same_money_twice`.
- **Dec 21 (owner: "chọn nhiều căn thì phải kéo qua kéo lại, rất khó nhìn, trong khi bảng bên phải quá nhiều chỗ trống … bao
  quát nhất")** — computer + 2 or more places (`MTB`, `.ovw.mt`): ONE wide table — a column per place + Tổng + Tỉ lệ, every hạng
  mục as a sub row (`cats()`), never scrolls sideways. Right side = only what the table does not say: 👤 ai trả / ai đưa, months,
  🔝 Trả cho ai nhiều nhất (per PERSON, all transfers added — `byWho`, 18 + "Còn N người khác" so it sums to Tiền ra), or the detail of the row tapped (`CSEL` / `Chi.csel`: căn, ai
  trả, trả cho ai). < 1500 px: the right side goes under the table. One place = the Dec 8 / 10 layout (≥1250 px panel: people in a
  3rd column). Phone + 3 or more places (`NAR`): places as LINES (Doanh thu · Vốn góp · Tiền ra · Còn lại), then "Gồm" with Tổng only.
  A name (or a big item) opens IN PLACE (`drow` / `each`, open names kept in `XO`): every transfer = receipt picture (tap = big),
  day + time, what for, bank, ai trả · căn (tap = change), ✏️ Sửa — owner: "tại cái bảng này luôn, không mở trang khác".
  One month shown → the name also says "+ N lần tháng khác" and lists them (amber, read-only, not added; `ALLI` = month=all fetched
  in the background) + a "Tất cả các tháng" total — owner thought the November transfers were lost.
  The 🏠 / 🔨 detail now counts the same rows as the table (before: it also added the "Chưa rõ sổ" items).
  **Căn buttons in the panel** (owner Dec 21: "hiển thị hai phần có thể chọn riêng được của hai căn"): 2 or more books shown → `.dpts` on
  top of the detail panel: Cả hai căn / each căn with its own money for the row chosen (`DP`, `Chi.dp`). Only the panel changes
  (`detailPanel` picks the books → `detailBody`). Tap a number in a căn's column = that row + that căn (`Chi.dpc`, cell `.pk`).
  "Xem N khoản" then opens the list of that căn alone. Also on the phone (under the table when a row is chosen).
  Same evening: one written-out column per căn side by side was tried (3a56a09) and rejected ("cách này dài quá, khó nhìn") → keep the buttons.
- **👤 One person = one name (Dec 21, owner: "vừa thêm vào của Pham Luong Thang … không hiển thị … a tí với phạm lương thắng là 1")** — money in was
  grouped by its WORDS, so the new item sat inside "A tí đầu tư thêm hàng muối · 2 lần". Now `moi_settings.chi_people` = [{name, full, alias}]
  (names not in the code): p18 `chi_person` / `chi_person_in` (words of a money-in item with no name) inside `chi_payer` = every way in saves
  the one name; list API `full` → `pn()` shows "A tí (Phạm …)"; `acc` = the account it came into. Money in is titled / grouped by person
  everywhere; nobody written = its words + amber "chưa ghi từ ai". Rows 984 + 329 were set to 'A tí' that day.
- **💰 Ai đầu tư bao nhiêu (Dec 21, owner: "rất khó nhìn được tổng tiền A Tí bỏ ra đầu tư, cần 1 mục bấm vào để hiển thị tất cả")** — `investCards`: a
  tile per person on top of the panel (phone: under the 3 big numbers) = Vốn đầu tư / vay + Góp vốn + Gia đình góp (`INV`, not tenants' deposits); tap
  (`PSEL`, `Chi.psel`, also the people lines) = total + every time with receipt; costs he paid by hand listed apart, NOT added.
  Later that day ("tiền vào tách ra nhiều phần quá … bao quát chung hết và có cả tách ra … chia theo người"): tiles + hạng mục list + "Tiền vào từ ai"
  → ONE table `inTree`: 💰 Vốn góp (`INV`) · 🔑 Phải trả lại (`LOAN`: cọc khách thuê, new hạng mục `CHI_LOAN` "Tiền mượn (phải trả)", never income) ·
  💵 Kiếm được (tiền phòng + the rest); people inside each group with what it was for; the 3 groups = Tổng tiền vào.
  Thống kê groups: ✏️ Sửa on every line + tap 'Từ ai / Ai trả' (owner Dec 21); the edit sheet also has người + căn; an open group stays open.
  Open: 🤝 Lãi & chia still counts vốn per person from who PAID the costs, not from the money put in (asked the owner).
- **Dec 10 (owner: "bảng bên phải ok nhưng quá dài, giao diện rất khó nhìn")** — compact panel: one line per hạng mục
  (the book = a small 🏠/🔨 icon before the name, `.dbk`; names cut with …), ⬆️ Ra | ⬇️ Vào SIDE BY SIDE (`.dtwo`, container
  query ≥ 600 px of the panel), Ai bỏ tiền · Tiền vào từ ai · Theo tháng (T12/26, short numbers) in 3 columns, the panel
  sticky and never taller than the screen (scrolls inside); left column 600 px. Hàng Muối all: ~1500 px → 660 px.

Owner: "trong phần nộp tiền làm thêm phần trả tiền nhà … thu chi riêng Thọ Nhuộm, Hàng Muối, 3 căn chung … chia % lợi nhuận
sau khi trừ hết chi thu, chia 6 và 4 cho tôi và A Tí" + "mọi thứ bao quát hết ở phần nộp tiền về tiền bạc".
Owner's answers (Dec 6): **6/4 for Thọ Nhuộm + Hàng Muối**, 3 căn chung = his alone · **vốn paid back first, then split** ·
**income = only money really received** (no computed room revenue).

- Dec 6 later (owner: "các phần thu chi riêng thành 3 căn đâu — 1 Thọ Nhuộm, 2 Hàng Muối, 3 3 căn chung — gộp sổ chia tiền vào
  chung luôn"): the page is **📒 Sổ thu chi · 3 nơi** — one book per place in that order (`ST_UNITS`), the split is the end of
  each book. The Sổ nộp tiền card on /moi shows 3 numbered rows (`stbRows`, data `/api/sotien?brief=1`: this month's lãi +
  rent state) → `/so-tien?u=<place>`; "Cả 3 nơi ›" → `/so-tien`. Place book order: lãi + quick buttons (💵 Nộp tiền /
  ➕ Thu · ➖ Chi · 🏠 Tiền nhà) → Tiền vào / Tiền ra → 🏠 Tiền nhà → 🤝 Chia tiền (hoàn vốn first) → 📒 Sổ thu chi of the month
  (EVERY movement: each cash deposit + transfer from the pots (src 'nop', ✕ on cash rows = the p15 delete, logged),
  typed rows, Chi tiêu rows; by day; filter Tất cả / Thu / Chi; Thu chi vốn rows folded) → Các tháng.
  "＋ Ghi khoản" has 💵 Nộp tiền mặt (Thọ Nhuộm / 3 căn chung) = the same row as ＋ Nộp tiền of the card (POST /api/moi/deposits). Also /may-tinh nav and the /chi-tieu Nộp tab hint (owner only, never on the shared link).
  Owner page → PIN-locked on Railway (p20).
- 🎤 Zalo bot "Chi tiêu" picks the book (owner Dec 6: "voice vào Zalo là tiền nhà Hàng Muối hoặc tiền mua đồ Thọ Nhuộm thì tự
  phân loại căn luôn"): p18 `CHI_APT_WORDS` (thợ/thọ nhuộm, hàng muối, 3/ba căn chung, the 3 apartments, short names) →
  `chi_apt`; two apartments of the 3 căn chung → '3 căn chung'; `chi_book_of_apt` = the book. `CHI_VOICE_PROMPT` names the
  3 books. `chi_guess_cat` strips place names first (bug: "Thọ Nhuộm" folded to "tho" = a worker → every TN cost was
  Nhân công). New hạng mục **Đồ dùng** ("mua đồ", khăn, giấy vệ sinh…). Words sent after a receipt picture also set its căn
  (+ hạng mục when empty). The reply says "📒 Sổ <book> · <hạng mục>", or "⚠️ Chưa rõ sổ nào". Rent months in the words:
  `st_rent_words` ("3 tháng" → spread over 3 months from the month paid, "tháng 1" → that month) unless "Mấy tháng?" was set.
- Thu chi rows with no căn: before `ST_LEGACY_END` (Dec 7) = Hàng Muối (the old project book); after it → **"chưa rõ sổ"**
  (`unplaced`, amber card in "Cả 3 nơi" + a line under the /moi rows), counted in no book until a căn is chosen on /chi-tieu.
  'Chung' = chưa rõ too. Set-up hạng mục (vật tư, nội thất…) are vốn only for Hàng Muối; for Thọ Nhuộm / 3 căn chung they are
  a cost of the month (cọc nhà / môi giới stay vốn).
- **Dec 6–7, owner: "gộp chung vào Nộp & Chi … ở Nộp và Chi cũng phải có 3 phần tách riêng · thu chi hiện tại là toàn bộ của
  Hàng Muối"** → /chi-tieu (chi.html) has the place bar `#places` (Cả 3 sổ · 1 Thọ Nhuộm · 2 Hàng Muối · 3 căn chung · ⚠️ Chưa rõ
  sổ when some), state `PL` (?pl= / localStorage `chi_pl`, default hm), `inPL` filters Thu chi / Thống kê / the book tiles
  (🔒 Riêng tôi is never filtered); the Nộp tiền tab shows only that place's pot (Hàng Muối: a note — no pot); a 4th tab
  **🤝 Lãi & chia** (owner only, `drawLai`, data `/api/sotien`): the month (or "📊 Cả dự án" = every month added up),
  "Từ đầu đến nay" line, rent state, payback, split table, buttons to /so-tien?u=…#ghi / #nha / #rut. ➕ Thêm khoản preselects
  the căn of the place. `/api/chi/list` items carry `place` (no căn + made before `ST_LEGACY_END` = hm). /moi rows → `/chi-tieu?pl=<k>#lai`.
- **Dec 7 cleanup (owner: "số tiền nộp tiền của từng trang cũng phải tách ra · bấm Cả 3 sổ mới gộp · rối, lặp, chưa logic")**
  /chi-tieu order: place bar (`#places`, "Lãi X" of the period for everyone) → period chips (a month / 📊 Cả dự án = the ONE
  "all") → **overview** `#sum` (`drawBooks` = the book's Tiền vào / Tiền ra / Lãi + Vào: tiền mặt · CK · thu khác, Ra: tiền nhà ·
  chi khác; Cả 3 sổ = a 3-row table, tap = that book; "Vốn" line = bỏ vốn / nhận góp-vay, not in lãi) → tabs. `pfig(k)` = pot
  money (D.rows / D.all_rows) + Thu chi rows by `mt` (server rule `st_item_type`, each /api/chi/list item) — test
  `test_overview_and_books_agree` proves it equals /api/sotien for every place. Thu chi tab: book chips (Tất cả · 🏠 Tiền nhà ·
  🔨 Phát sinh · 🔒 Riêng tôi) + one figures line (the old book tiles and the 📒 Sổ nộp tiền tile are gone). Nộp tiền tab:
  `drawNop` swaps `D` for `potView(D, PL)` while drawing (every total, table, chart, list = that pot; per-pot columns only
  with 2 pots); seg = 📒 period · 💵 Chỉ tiền mặt · 💳 Chỉ chuyển khoản (`?pot=` on /api/moi/deposits ck/nop, transfer
  counts `n_tn`/`n_chung`); tapping a pot in Cả 3 = choosing that book. 🤝 Lãi & chia: no second copy of vào/ra.
- **☑ Several books at once (owner Dec 7: "tích chọn … chỉ xem Thọ Nhuộm, hoặc Thọ Nhuộm với căn chung")**: `PS` = the books
  ticked, `PX` = chưa rõ; `PL` = '' (all 3) / one key / 'multi' / 'x' (`plCalc`), `plKeys()` in order, `?pl=tn,chung` +
  localStorage `chi_pl` (`plStr`). Tap from "Cả 3" = only that book; then tap = tick / untick (one always stays); all 3 ticked
  = Cả 3; tick box on each tile + `#plhint`. Overview / Lãi & chia = the ticked books (several → table + their total);
  Nộp tiền = the pots of the ticked books (both → as Cả 3, one → `potView`, only Hàng Muối → the note).
- **Lean page (owner Dec 7: "quá nhiều thông tin … tập trung cái quan trọng nhất, phần ngoài lề gọn lại")**: always shown =
  book chips (tick, no number line) · period · 3 big numbers (+ the books table when several; a row = `Chi.only`) · the list.
  Folded (`details.more` / `.ovd`, ▾): chi tiết vào/ra/vốn; Thu chi "Lọc & phân loại" (book chips, hạng mục ledger, ai trả,
  căn — opens by itself while one of its filters is on); Nộp tiền "Số liệu …" cards, charts / month tables / transfers,
  6 tháng + lịch sử sửa. Gone: the Nộp tiền number strip, the Thu chi title + its own vào/ra (raw rows incl. vốn ≠ overview).
- **ONE ledger**: thu / chi / tiền nhà typed in /so-tien are written as Thu chi rows (`st_add_receipt`: căn = the place,
  sender 'Sổ thu chi', rent months in `so_tien_cover`) so Nộp & Chi, the bot's rows and the books always agree; `so_tien`
  keeps only vốn góp + rút. Older so_tien thu/chi/nha rows were moved once by `_st_ensure` (claimed with an UPDATE first —
  4 gunicorn workers). /so-tien ✕ on a Thu chi row = `/api/chi/delete`.
- **Rent is counted in the month it was PAID** (cash; owner Dec 7: "tổng nộp Thọ Nhuộm là 56 tr … cần xem xét và làm đúng"):
  spreading 44 tr over T12 + T1 showed 34,6 tr "to share" while only 56,6 − 44 = 12,6 tr was really there. The months a
  payment is for only give "đã trả đến hết …" and "… /tháng". Thọ Nhuộm Dec 7: in 56.648.080 − rent 44.000.000 = 12.648.080
  → 60/40 = 7.588.848 / 5.059.232.
- Places `ST_UNITS` (owner's order): tn Thọ Nhuộm · hm Hàng Muối · chung 3 căn chung. Chips "Cả 3 nơi" (each place's month + rent status +
  "Phần Tôi / A Tí tháng này") and one place (month nav).
- Per month: **VÀO** = 💵 cash handed in + 💳 transfers to Thảo Lê (the Sổ nộp tiền pots, p15 `_dep_book`, incl. the ➖ rows)
  + ➕ thu entries · **RA** = 🏠 rent in the month paid (`st_spread` only for paid-until) + ➖ chi entries → **LÃI**.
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

### Dec 11 — doanh thu ≠ vốn góp (owner: "Hàng Muối 464tr, Thọ Nhuộm 65tr … ghi rõ tiền doanh thu riêng và tiền đầu tư riêng")
- Overview "Gồm những gì" = ONE table, a column per book ticked (+ Tổng; book name = only that book):
  ⬇️ Tiền vào: 💵 Doanh thu (tiền phòng: cash + transfers) · 🏠 Góp vào tiền nhà · 🔨 Vốn góp đầu tư → Cộng tiền vào;
  ⬆️ Tiền ra: 🏠 Trả tiền nhà · 🔨 Chi đầu tư phát sinh → Cộng tiền ra; = Còn lại. The old per-book table is gone.
  "Tổng tiền vào" box shows "Doanh thu … · Vốn góp …" under it.
- Data: the 78 Thu chi rows on/before 4/12 with no căn (books nha / ps) were set to apt 'Hàng Muối' (owner asked);
  the 'rieng' rows and the 6/12 thu 2tr were left as they were.

### Dec 17 (evening) — Doanh thu split in the overview table
- Owner: "doanh thu … chưa thấy số tiền được tách ra từ khoản chuyển khoản". /chi-tieu "Gồm những gì": under 💵 Doanh thu two
  sub rows per book — └ Tiền mặt (N lần nộp · %) and └ Chuyển khoản (N khoản khách CK · %), from `pfig` nop / ck (+ nNop / nCk);
  tap = 📒 Nộp tiền tab. The top card says "Doanh thu X (tiền mặt a · CK b)".

### Dec 29 — 🤝 Chốt sổ với công ty (card under "Gồm những gì", /chi-tieu; owner only, not on the share page / sổ riêng)
- Owner: one button to confirm the money handed to the company, then the page says how much is still to settle after new deposits.
- Công ty = Thọ Nhuộm + Hàng Muối (`CHOT_KEYS`). **Cần chốt = Còn lại từ đầu (every đồng in − out, same as the overview) − all chốt
  before** → a late or corrected row fixes the next amount by itself; never by month, whatever period chip is on.
- Table `so_chot`: amount, parts {tn, hm}, snap (the books at that moment → "từ lần chốt trước"), at. `chot_compute` is pure (tests).
  A smaller amount leaves the rest as "↪ Lần trước còn lại"; ↩ Bỏ = only the last one. `expect` + advisory lock = no double tap.
- Tap 💵 Doanh thu mới / 💰 Góp thêm / ⬆️ Đã chi (a place's number = that place) → its items since the last chốt, with 🧾 Biên lai
  (`chot_items`: saved after the chốt, whatever day they carry; the lists always add up to the row).
- A chốt is NOT a Thu chi row. The first one (21/12, 49.030.792) had been typed as "vốn góp" of Hàng Muối (`rid` = that row): it
  is in the books twice, so the chốt takes it off; if that row is ever deleted the chốt stops counting by itself (`chot_state`).

### Dec 29 (evening) — 👛 Tiền đang ở đâu (p27, top of /chi-tieu when 2+ places are ticked; owner only)
- Owner: "nhìn vào những cái bảng này tôi cũng chả biết là tiền bạc như thế nào". "Còn lại (vào − ra)" is not money in hand: it holds
  the transfers (chị Thảo has them) and what was already settled. The card says WHO HOLDS it: **Tôi** = cash deposits + money put in −
  every cost (also 🔒 riêng, total only, and "chưa rõ căn") − 🤝 chốt ± Thảo; **Chị Thảo** = all transfers − given back; + who paid into Hàng Muối.
- `GET/POST /api/vi`, table `so_vi` (file header of `p27_vi_tien.py` = the rules). ↔ Chuyển tiền: Thảo ↔ me, or an own place →
  Hàng Muối / Thọ Nhuộm (writes the "vốn góp" row there AND takes it off the giving place: row "↔ Đưa sang căn khác").
  🔢 Đếm lại tiền = the real money; from then only later items count, so missing old rows stop mattering.
- The two 49.030.792 of 21/12 are DIFFERENT money (owner): vốn row #985 = taken from 3 căn chung into Hàng Muối; so_chot 1 = the
  revenue of Thọ Nhuộm + Hàng Muối handed to A Tí.
- The Dec 3 rule "a Thọ Nhuộm transfer is taken off 3 căn chung" is GONE (p15 `_dep_book`): it hid 30.021.256 of real money.
- **Per person** (owner, Dec 29 night: "phải tính toán đc số tiền còn lại của chị thảo và cả của tôi … khoản đầu tư của tôi 2 bên kia
  cũng phải trừ qua thành 1 mục riêng"): 🙋 Tôi còn (`mine`) = cash of the 3 căn I took − what I put into Hàng Muối / Thọ Nhuộm −
  costs − riêng ∓ cấn với chị Thảo · 👩 Chị Thảo còn (`thao.rows`) = transfers − what she paid · 👛 in my hands = mine + still to
  settle with A Tí (always equal, tested). A cost whose payer is "Chị Thảo" (`VI_THAO`) comes off hers, never off mine; for
  Hàng Muối / Thọ Nhuộm it is an advance (their books already count it as spent → the chốt amount does not change).
  so_vi kind 'mo' = cash of the 3 căn of Nov 1–21, before the deposit book. Is the cash of the 3 căn mine or hers in the end? Not settled.
- **Hàng Muối ↔ 3 căn chung rule** (owner, last word Dec 29: "chỉ những cái khoản đã đc lưu vào thu chi và để tên chị Thảo hoặc tôi
  cho căn hàng muối thì sẽ đc ghi vào 3 căn chung"): `vi_hm()` = Thu chi rows of Hàng Muối with that name (money put in, not a
  tenant's cọc; and costs chị Thảo paid herself). They leave the 3 căn chung column: row "↔ Bỏ vào Hàng Muối" └ Tôi └ Chị Thảo, and
  each person's own list. A cost under the owner's name is NOT counted (paid from everybody's vốn → would count twice).
  Costs chị Thảo paid straight have no vốn row → Hàng Muối gets "↔ Chị Thảo trả thẳng" in (`direct`); the chốt with A Tí is unchanged,
  so in my hands = mine + chốt + direct. Changing the payer name in Thu chi is all it takes.
