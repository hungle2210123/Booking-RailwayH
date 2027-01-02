# Calendar, apartments, vacancy, dashboard & revenue

Detail notes moved out of CLAUDE.md (Oct 25) — read when working on this area. Find code with docs/CODEMAP.md.

### **🏠 Vacancy = placement-based (`core/occupancy.py`)**
Vacancy board (`/api/vacancy_preview`) + "Tình trạng căn hộ" bar (`/api/apartment_daily_summary`) only count a
booking against an apartment once it is placed there (`bookings.actual_apartment`). From its arrival day on it must
also be `checkin_status='confirmed'`. Everything else is returned as `pending` ("⏳ chờ") — never guessed from
listing name / room_id (listing names are sold across apartments; TN bookings carry Hội Vũ room_ids).
`over` = placed guests beyond the apartment's active room count → "VƯỢT" warning.
`/api/apartment_placement_check` warns before placing a guest into a full apartment.

### **🎨 Calm colours (owner, Oct 2026) — /messages + calendar_details**
Colour only for what needs attention: red = act now (⚡ Chưa thu, 🔴 Chưa nhắn, Báo hủy, VƯỢT), amber = soon / to do
(Trả hôm nay / ngày mai, chưa xếp căn, chưa có số, ⭐ VIP), green = done (small: Xác nhận đến, 💬 Đã nhắn); the
apartment colour only on the card's left edge + its name chip. Everything else black / grey / white. Calendar: one
override layer `<style id="calm-colours">` at the end of calendar_details.html (`body …` + !important); /messages: the
"Calm colours" block at the end of its <style>. /messages cards show "💰 total · N đêm · price/đêm".

### **🔄 /messages ⇄ calendar_details sync (arrival status)**
The server is the only source: calendar_details no longer pushes this browser's localStorage statuses to the DB on
load (old "STEP 0" brought back statuses cleared on another device / "Hoàn tác"). `cdSyncFromDB()` applies the DB
status (also a cleared one) on load, every 30 s and when the tab is shown again; a status tapped here is not
overwritten for 10 s (`window._cdRecent`). `/api/get_checkin_statuses` also returns `contact` (journey_log): the
calendar's "📞 Chưa liên hệ" button shows "💬 Đã nhắn · step · time" or "📵 Không liên lạc được · time".
With no arrival status that button is a toggle (`cdToggleContacted`): "📞 Chưa liên hệ" ⇄ "✅ Đã liên hệ · time" = the same
manual mark as /messages (journey_log 'contacted', label '✋ Đã liên hệ'); with confirmed / cancelling it still clears the
status (old behaviour). A guest already messaged from /messages just gets a toast.
Placements sync too: `/api/get_checkin_statuses` returns `apts` (actual_apartment) for every card on the page; the sync
moves a card placed / moved on /messages or another device (`cdApplyAptUI` = the picker's look, shared with `setApt`,
then data-apt + the per-apartment board/groups).
/messages shows "🙋 Khách đã xác nhận đến" for checkin_status 'confirmed' (counts as contacted). Owner reversed this
(Oct 15): every card has a ✅ Xác nhận đến chip (`MsgAct.confirm`, toggles to "🙋 Đã xác nhận · bỏ") = the calendar's
status via `/api/set_checkin_status` ('confirmed' / ''), so the calendar, vacancy board and apartment tiles follow.

### **🏠 Per-apartment view on calendar_details (`#aptOverview`)**
Above the 3 columns: one tile per apartment (colour = `apartments_list[i].color`, same as the apartment picker) with
🛬 Đến / 🏨 Đang ở / 🧳 Trả counted from the cards (`data-apt` = actual_apartment; 'cancelling' cards skipped), plus
tonight's free rooms from `/api/vacancy_preview` (same numbers as the Phòng trống board) and "⏳ N chờ xác nhận";
a "⏳ Chưa xếp căn" tile. Tap a tile = show only that apartment's cards (`.apt-filtered-out`). Cards get the apartment
colour (8px left edge, light tint, coloured watermark; unplaced = grey dashed edge); payment strip on top and the 2PN
purple edge are untouched. Updates on placement (`setApt` sets `data-apt`) and on status changes (MutationObserver).
Each column (Đến / Đang ở / Trả) is grouped by apartment (apartments' order, unplaced last) with a header
"🏠 name · N" (`.apt-group-h`); `cdSortByApt(id)` runs after the old sorts (groupSection: confirmed → none →
cancelling; staying: soonest checkout) so their order is kept inside each apartment group.
Guests marked 📵 on /messages are dimmed (`.cd-unreach`: opacity .42 + grey, full on hover/tap) and go last in their
apartment group; on /messages the 📵 group cards are dimmed the same way.
A 📵 mark only holds while nothing newer happened (`J.unreachable_at`): not once the guest is confirmed (✅ Xác nhận
đến also deletes the mark in `set_checkin_status`), not when a message was sent after it; confirmed cards are never dimmed.

### **🛏️ 2-bedroom bookings (`core/two_bedroom.py`)**
`bookings.two_bedroom` BOOLEAN: NULL = auto-detect from listing ("2 PN", "2 phòng ngủ", "Two-Bedroom", and since Oct 25
also "2 Giường" — owner: priced like 2PN, watch the same; "Giường đôi / cỡ King" are not), TRUE/FALSE = manual
(`/api/set_two_bedroom`). Shown as 🛏️ 2PN toggle on cards, a check-out watch panel in calendar_details (next 3 days)
and "🛏️ N trả 2PN" badges in the month calendar.
Phòng trống board (`/api/vacancy_preview` → `two_br_days` from `core.two_bedroom.watch_days`, 14 days; per day card
`two_br` = counts): purple "🛏️ 2PN: N trả · N đến (N đang ở)" line on each day card (calendar_details sidebar + month
calendar board) and, under the cards, the purple "🛏️ PHÒNG 2 NGỦ — 14 NGÀY TỚI" list: each day with a 2PN check-out
or arrival, names + nights + apartment (red "chưa xếp căn" when not placed); tap = that day's page.

### **📅 Mini month calendar on calendar_details ("Phòng trống tháng")**
Rebuilt Oct 25 (old one counted every guest touching the day from /api/daily_customer_breakdown — 17 on a 14-room
day, all yellow). Now `/api/month_vacancy?month=YYYY-MM`: per night `free` = board's `total_free` minus bookings not
placed yet ('unassigned'); guests whose arrival day came WITHOUT "Xác nhận đến" are NOT subtracted (owner, Oct 25:
guests not reached / not confirmed must not count) — same rule in the 2PN watch (`watch_days`: they go to today's
`waiting` list, shown grey "⏳ Chưa xác nhận đến (không tính)") and the day page's 2PN check-out panel. Red ≤ 0, amber 1–3, green more; 🛏️ purple bottom edge + "N T / N Đ" = 2PN
check-outs / arrivals; past days just the date (grey). Tap = open that day. Test: `test_month_vacancy_matches_board`.
The orange "Khách Đã Hủy – Cửa Sổ Phục Hồi" panel (+ its AI-suggestion JS) was removed from calendar_details (owner:
not needed; Báo hủy is handled on the cards). The month calendar page still has its own older panel.

### **🗑️ Delete apartment**
`DELETE /api/apartments/<id>` (body `move_bookings_to`: id or null) + `/api/apartments/<id>/delete_check`.
`bookings.apartment_id` FK is RESTRICT → bookings are moved first; rooms cascade.

### **📊 Dashboard (`core/revenue.py` + `/api/dashboard/overview`)**
`/dashboard` is a thin page; every number comes from `build_overview()` with ONE rule set: revenue is recognised
PER NIGHT (booking value ÷ nights), so the daily calendar sums to the month total. Excludes cancelled/deleted/
`cancelling`/`no_show`; paid → actual collected amount; statuses paid / due / expected / review (review = > 2 days
past arrival, unconfirmed, unpaid → not counted). Stats: occupancy, ADR, RevPAR (capacity = active rooms that existed
that day; shown "—" when nights sold exceed rooms on record). No debt lists on the dashboard (calendar handles them).
Expense tools live at `/expenses` (`templates/expenses.html`).
Removed unauthenticated debug routes incl. `/api/clear_imported_data` (wiped all bookings).
Commission is intentionally NOT shown on the dashboard (owner decision: most direct-pay guests cancel on Booking).
Oct 18: commission is no longer tracked ANYWHERE — hidden on calendar_details (card "HH" badge, "Sau trừ hoa hồng",
breakdown columns, edit field), the month calendar, /bookings (column + modals) and edit_booking; the column and old
values stay in the DB and forms keep the stored value. /api/collect_payment no longer resets commission to 0 when the
caller sends none (the calendar's Thu tiền never sent it).
Revenue = money collected for the ROOM: `collected − taxi_amount` (`room_paid`); a paid booking whose room money differs
from the room price by > 1,000đ is flagged on the dashboard day list ("⚠️ giá phòng X/đêm"). Double "Thu tiền" is
refused: /api/collect_payment (409 `duplicate`, unless `allow_duplicate`) and /api/pay/collect (unless `force`, sent
by the sheet after its over-total confirm) when the booking is already paid and the same full amount comes again.
ONE day figure everywhere (owner, Oct 23: same day showed 12.5M dashboard / 14.2M month calendar / 16.4M day page):
`core.revenue.day_figures(bookings, dates)` (dashboard rules: per night, paid → room money, Báo hủy / no-show out,
unconfirmed arrivals = pending, future = expected, guests leaving that day NOT counted) now feeds the month calendar cell
(+ "⏳ +Xđ · N chờ xác nhận" line) and the calendar_details headline / breakdown / `rev_pn` (per-night data-rev for the
page's JS recalculation; `stay_co_rev` = total minus confirmed arrivals). Old `get_daily_revenue_by_stay` only as fallback.
5 bookings counted exactly twice (Philippe 19.19M → 9.59M, Chiara Gelmi, Jorge Nava, Hong Tran, AIR8n) were corrected
(booking_history 'fix_double_collect', backup BACKUP_BEFORE_CLEANUP/double_collected_fix_2026-10-18.json).

### **🧾 Occupancy + revenue + household-business tax report (`tools/cong_suat_doanh_thu.py`, owner Dec 21)**
Read-only script, run each quarter (double-click `tools/BAO-CAO-THUE.bat`): `bao_cao/cong-suat-doanh-thu-<year>.xlsx` + .csv (git-ignored:
guest names). Values from `core.revenue.classify`; ONE difference from the app: guests before `CONFIRM_SINCE` (30/3/2026, no "Xác nhận đến"
button yet) who were never marked paid are counted (48 bookings, they fill exactly the free rooms of Feb–Mar), and a cancelled booking
with money collected = revenue without nights. Opening dates per apartment = `MO_BAN` (first guest), closed rooms = `PHONG_DONG` (by hand).
Per apartment only from 1/6/2026, per room from 26/10/2026 (not recorded before; never guessed from listing names).
Known hole: no booking entered 17/7–6/8/2026 → scenario B. Tax rules = the owner's (5% + 2% over 1 tỷ × 70%, threshold used up from Q1).
Test `tests/test_cong_suat.py` (no DB).

### **🗄️ Database — Room/Apartment Structure**
```
apartments:
  apt_id=1   → 118 Hang Bac Hostel  (4 rooms: ids 1,2,3,1793)
  apt_id=2   → 18 Hang Be           (2 rooms: ids 4,5)
  apt_id=506 → 25 Hoi Vu            (4 rooms: ids 1244-1247)

rooms:
  1=118 hang bac | 2=kitchen | 3=night market | 1793=ban cong  → apt1
  4=hang be 101  | 5=hang be 102                               → apt2
  1244=101-2PN   | 1245=102  | 1246=103 | 1247=104             → apt506

⚠️ QUAN TRỌNG: room_id=1 là DEFAULT PLACEHOLDER cho nhiều booking
   Không dùng room_id=1 để xác định apartment — dùng actual_apartment trước!
```

**accommodation_name inconsistency:** 30+ kiểu viết khác nhau trong DB
(ví dụ: "118 Hang Bac Hostel", "Ban Cong Hang Bac", "ban công", "Sofa Hàng Bạc"...)
→ Không dùng LIKE query trực tiếp — dùng `actual_apartment` (xem core/occupancy.py)

---


### **📃 Day page on the phone: list mode + 👁 Xem button (Oct 25)**
`cdModeBtn` cycles 📃 Danh sách → 📋 Gọn → 📄 Đủ (localStorage `hotelpro.cd.mode2`; phones start in Danh sách).
Danh sách = `body.cd-compact.cd-list`: each card shows only its `.cd-row` (built by `listRow()` from the card: ⏳/✅
status, name, 2PN tag, apartment chip, dates · nights · countdown, money with ⚡ unpaid / ✓ paid) — ~10 guests per
screen; tap = full card (the compact `cd-open` handler), "▴ Thu gọn" closes. Floating round **👁 Xem** button (right,
above the bottom; colour = chosen apartment; red dot = number of active filters) opens a sheet: Phần (Tất cả / Đến /
Ở / Trả — hides the other columns), Căn hộ (uses the aptOverview filter via `window.cdAptFilter`), Chỉ xem (2PN /
Chưa thu / Chưa xác nhận), Kiểu thẻ, ↺ Xem tất cả. Group headers show the count of guests shown. Filters reset on reload.
**🔄 Trả ↔ Đến** (👁 Xem → Phần, owner Oct 25: match leaving and arriving guests to place arrivals): `#cdPair` board
above the columns (`body.cdx-pair`, the Ở column is hidden). Top: arrivals not placed yet, each with one-tap
apartment chips "18HB còn 1" → `setApt()` (same call + "căn đã đủ" check as the card picker). Then one block per
apartment: header "đêm nay đã xếp X/Y" (arriving incl. ⏳ + staying; ⚠️ when over), left 🧳 Trả, right 🛬 Đến (⏳ grey =
not confirmed), purple 2PN tags so 2PN leaves / arrivals pair up. Tap a name = open its card below. Re-renders after
every placement (aptOverview render → `cdAfterFilter`).
Oct 25 (later): **Trả ↔ Đến is the default view** of the day page (`view.sec = 'pair'`; ✕ Thoát / ↺ Xem tất cả = all).
Each guest = 3 short lines: name (+2PN) · "N đêm · 762k/đêm ✓(paid)" (per night = card's đ/đêm line, else total ÷ nights)
· room type (grey, from `.room-type` without the countdown badge). **App opens on today**: `/` and `/hom-nay` redirect
to `/calendar_details/<Vietnam today>`; nav "Lịch Doanh Thu" → /hom-nay, the month calendar is the new nav item
"Lịch tháng"; the day page's "Hôm nay" button and Thu tiền's "← Lịch" use /hom-nay.
The day page **opens scrolled to the Trả ↔ Đến board** (`landOnPair`: no URL hash and pair view → scroll so the board
sits under the sticky toolbar; re-aligned at 0–3 s because the boards above load late; stops as soon as the owner
touches / scrolls; `history.scrollRestoration = 'manual'`).

## 🏷 Room type on every calendar bar (Nov 23 2026)
Owner: "không thấy được loại phòng … phải bấm vào thì mới check được". `roomKind(listing, aptId)` (moi.html) turns the
Booking listing into a short framed tag on every bar except the check-out sliver: the owner's own name in brackets
("Studio Tiêu Chuẩn (Sofa Hàng Bạc)" → "Sofa"), the row apartment's street dropped ("2 Giường Hội Vũ" in 25HV → "2 Giường",
kept when it is another apartment's listing), "Studio Deluxe Có Giường Cỡ King" → "Deluxe King", TN numbers keep the type
word ("Suite 104", "Studio 101–103"), rate plans (" + …") cut. No listing (photo import "photo") → "chưa rõ loại".

### Dec 15 — 5th apartment Hàng Muối (878) + guests placed by themselves
- Owner: new apartment "The Bridgeview Loft - HaNoi Old Quarter" (Booking 17866134, 10/2 Hàng Muối), "làm sao để cho nó
  tự lấy tự động". Created through POST /api/apartments: 878 "Hàng Muối", 4 rooms (short HM, next palette colour).
- Intake was already automatic: the extension's Booking account has the property (calendar read Dec 15 07:54).
- **Jan 2 2027 (owner: "khách lấy từ căn nào thì gán vào căn đó luôn … còn số phòng là để tôi xếp")**: `bkcal_apt` now holds
  EVERY property of the owner (also 16496275 → 1, 16332093 → 2, 16980252 → 506, 17144562 → 877), so each new guest lands in
  the apartment of its listing, without a room number. A guest taken out by hand (history 'set_apartment' → '(xóa)') is not put
  back. Phone calendar: the "Chưa xếp" group is the FIRST one (was the last). "Lấy khách" with 0 new says "đã có sẵn trong app".
- NEW `_auto_place_by_property` (p02, called from `_set_property` on every save): moi_settings `bkcal_apt`
  {hotel_id: apartment id} (owner-set; now {"17866134": 878}) → a guest of that property with no apartment yet is placed
  there (all rooms of the reservation; never moves a placed guest; history 'auto_place'). Same map feeds Giá & phòng.
- Lists with apartment ids extended with 878: MOI_STREET (p15), deposits place names (p15 `_dep_ck_rows`), p17
  `_mai_missing`, moi.html KIND_PLACE + STREET, desk.html STREET. Money book: "Hàng Muối" already = Sổ 2 (p18 / p22 by name).
- Not set yet (owner): cleaner side (CLEAN_SIDES p16 — "chưa có người"), Mẫu Câu check-in / payment templates for
  Hàng Muối (journey map at /journey), room names (✏️ on the calendar), Sổ nộp tiền pot (DEPOSIT_POTS = tn / chung only).
- Dec 15 afternoon (owner: farrell phoebe "hệ thống vẫn không lấy được"): the Booking MAIL of a new property got no listing
  (`_mail_property`, p17, knew only names of OLD placed guests) → `_pending_query` had no hotel_id → never opened. Now it
  also matches `booking_properties` names (first 30 letters) with the apartment from `bkcal_apt`. **A NEW property needs
  its row in `booking_properties`** (added by hand for 17866134; otherwise learned from its first saved guest page).
  Today's 4 stuck guests (farrell phoebe, Darren Thomas, Helena Ramcharan, Max Moen) then came in by themselves within
  ~10 min, phone + picture, in 878. `_auto_place_by_property` now runs AFTER the name is saved and falls back to the
  listing name when the booking has no property id (phone / photo / list saves).
- Same day (owner: "Ở phần nhắn khách … không thấy khách đó"): the guests WERE listed (Nhắn khách → Hàng Muối) but 👋 Chào
  and 🔑 Nhận phòng said "Chưa chọn mẫu tin … ở căn Hàng Muối" (journey_map had no 878 rows; welcome / checkin have no
  apartment-0 default). Made template 493 "WELCOME - 10 Hàng Muối" (address + Google Maps search link, same text as the
  others) → journey_map welcome/878. Check-in: template 496 "Check-in Instructions - 10 Hàng Muối" (owner's words: Homies Barbershop → inside → upstairs, key
  in the room, Wi-Fi, outside door code (codes only in the DB, never in git), at night close the glass door (self-locking) + pull the roller shutter down; EN + VI) →
  journey_map checkin/878 + DEFAULT_MAP. Luggage (Dec 17): template 498 → journey_map luggage/878 (into the
  shop, bags by the stairs, we message when the room is ready). Still the owner's: a picture of the shop front (/journey ⚙️ Tin & ảnh);
  payment uses the shared default (cash bag → box on the 1st floor) until a Hàng Muối one is chosen.
