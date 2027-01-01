# /may-tinh — the desktop app (owner, Oct 30 2026)

Built from the approved desktop mockup (https://claude.ai/artifact/NBoQrGqGwHiwF1TAe2amQ2). `templates/desk.html`, route in
`app_parts/p15_moi.py` (`desk_page`), nav "🖥 Bản máy tính" in base.html. Same data and actions as /moi (`/api/moi/data?ahead=60`,
`/api/moi/*`, journey.js send sheet / Tin nhanh, /api/pay/*, /api/set_*), revenue numbers ONLY from `/api/dashboard/overview`
(core/revenue.py — the calendar's per-day revenue and the Doanh thu tab use the dashboard payload, no new calculation).
Sidebar tabs: **Hôm nay** (14-day strip, 5 KPIs, Trả ↔ Đến per apartment, Việc cần nhắc, Chưa xếp căn, Đang ở) ·
**Chi tiết ngày** (the old calendar_details layout: Tình trạng căn hộ tiles + Check-in / Đang ở / Check-out cards) ·
**Lịch phòng** (overview tiles per apartment for one night, window KPIs, room timeline 7/14 days with half-day bars,
header = free chip + revenue (black real / blue expected) + "N 2PN trả", tap bar = pick → green "Xếp vào đây", double-tap =
card, tap room name = rename, tap day = day panel) · **Nhắn khách** (table grouped by arrival day, step squares, status
cycle, apartment filter) · **Thu tiền** (per-apartment, urgent alert, collector buttons per row, method toggle, paid list +
Hoàn tác) · **Doanh thu** (the /dashboard page: KPIs, mix bar, month heat calendar + day detail, 12-month chart, apartments,
collectors, how-it's-counted). Guest card = right drawer (edit dates / price / total, pay tile, steps, confirm, rooms,
reminders, Báo hủy). Test `test_desk_page`.

**Main page on a computer (owner, Oct 30: "làm thành bảng chính thức")**: `/` redirects computers (no iPhone/Android/Mobile
in the User-Agent) to /may-tinh; phones still land on today's calendar_details; `/hom-nay` always opens the old day page.
The sidebar also links every other page (bookings list, month calendar, old /messages, Mẫu câu · AI, Chi phí, Căn hộ &
phòng, /moi, old day page) — Setup Home and Tiền điện are left out on purpose. Test `test_app_opens_on_today`.

# /moi — the new phone-first app (owner, Oct 26 2026)

Built from the approved Design-canvas mockup (https://claude.ai/artifact/Pxax1hBddXkfy5P496eLU2). It runs NEXT TO the
old pages — nothing was removed (owner: "bản cũ thì khoan xóa, tạm thời cứ để đó"). Entry: nav "✨ Giao diện mới"
(base.html) and the "Bản cũ" button on /moi goes back to /hom-nay.

Files: `app_parts/p15_moi.py` (routes), `templates/moi.html` (one standalone page, vanilla JS, no base.html),
`static/js/journey.js` (the SAME send sheet / Tin nhanh as /messages), tests `tests/test_moi.py`.

## Data
`GET /api/moi/data` — apartments (id, name, short, colour = calendar palette by position among ALL apartments, rooms =
active room count), journey steps (prefs-hidden removed), collectors, and every booking touching
[today − PAY_DAYS_BACK, today + 21) without cancelled/deleted/Báo hủy/no-show (unconfirmed > 2 days past arrival = no-show,
skipped): money (total, per_night, collected, paid like /messages pay), placement (`apt` = actual_apartment, `room_no`),
`confirmed`, contact (`sent` steps, `manual`, `last`, `next` = recommended_step, `unreach`, `replied`, `eta` from
`arrival_times`, `no_wa`/`no_zalo`), payment marks (`asked` = payment step sent, `claimed`, `skipped`, `note`), `tb` (2PN).

## Rooms 1..N (new)
`bookings.room_no` INTEGER (added by `_moi_ensure`): room number INSIDE the placed apartment (owner: "chỉ cần ghi 1234").
`POST /api/moi/room {booking_id, apartment_id, room_no|null, force}` sets actual_apartment + room_no; 409 `clash` when
another guest has that room on one of the nights (the page asks, then sends force). `/api/set_actual_apartment` clears
room_no when the apartment changes (a number belongs to its apartment).

## Screens (all state client-side; data reloaded every 45 s, on return, and after every action;
`window.MsgLive.refresh` lets journey.js reload after its sheet closes)
- **Chi tiết ngày**: 7-day strip (free rooms per night, violet dot = 2PN turnover), free-rooms ring, Đến (N chờ), Trả
  (N 2PN), Chưa thu (unpaid money of guests in house that night). Unplaced guests → one-tap apartment chips
  (`/api/set_actual_apartment`). Trả ↔ Đến per apartment (cells = rooms used); arrivals coloured by contact status;
  Đang ở list. Free-room rule = core/occupancy: an unconfirmed guest whose arrival day came is not counted.
- **Lịch**: 3 / 7 / 14 days (14 default on ≥ 992px). "Theo phòng 1-2-3-4": rows Phòng 1..N per apartment, guests without
  a number in "Chưa có số" lanes, unplaced at the bottom (bars there carry a small × = Báo hủy, owner Nov 18); tap a guest bar → green "Xếp vào đây" / red "Trùng khách" over
  every room for those nights → tap green (`/api/moi/room`); compact pick bar (name, dates, free rooms, Thẻ, ✕).
  "Tự xếp phòng cho N khách đã có căn" fills the first free room of their apartment. "Theo căn (tự xếp)": lanes, no numbers.
  Header chips per apartment per day: Trống N (green, amber at 1) / Kín phòng / Thừa N.
- **Nhắn khách**: Sắp đến (Hôm nay / 3 / 7 ngày) / Đang ở; filters Tất cả / Chưa nhắn / Đã nhắn / Không liên lạc được;
  grouped by apartment, value order, VIP / Ưu tiên tiers; card = coloured top edge + status banner (tap: red → "đã nhắn
  ngoài app" = journey 'contacted'; amber → 'replied'), "Khách đã trả lời" / "Ghi giờ đến…" (`/api/arrival_times`),
  apartment chip (journey.js apartment picker), phone Sửa / Thêm (`/api/messages/phone`), Booking picture, steps grid
  3 columns (recommended = black "nên gửi bây giờ", sent = green "đã gửi") → `Journey.open(id, step)`; "Mẫu khác" →
  `'__more'`; ⚡ Tin nhanh (button + floating) → `Journey.quick()`; floating 🏠 apartment filter sheet. "Thêm đặt phòng
  từ ảnh" / "Cập nhật số từ ảnh chat" link to /messages#photo / #chatphone (messages.html opens that sheet).
- **Thu tiền**: like /messages?view=pay — overview per apartment (tap = filter), filters by status, red alert for
  check-out today / tomorrow not messaged, rows grouped by apartment (status chip cycles: chưa nhắn → payment step sent →
  /api/pay/mark claim → unclaim), "Nhắn thanh toán" (journey 'payment'), **"Đã thu…" = collector chosen PER GUEST**:
  Tiền mặt / Chuyển khoản + LOC LE / THAO LE big buttons (full amount left) or "thu số khác…" (`/api/pay/collect`,
  duplicate 409 asks first); paid list with Hoàn tác (undo).
- **Guest sheet** (tap any name): dates, per night, total, payment, phone/tel, sent steps bar, Xác nhận đến
  (`/api/set_checkin_status`), Thu tiền, Nhắn (next step), Gọi / Thêm số, Đổi căn chips, Phòng 1..N chips, Giờ đến,
  Không liên lạc được (journey 'unreachable'), Báo hủy ('cancelling', undoable on the calendar).

Contact-status colours: red chưa nhắn · amber đã nhắn, chờ trả lời · blue đã trả lời / hẹn giờ · green đã đến / đang ở ·
grey (dimmed) không liên lạc được.

## Oct 26 (later) — owner feedback
- ➕ opens "Thêm đặt phòng" INSIDE /moi (no jump to the old /add_booking): name, dates, room type (datalist of known
  listings), total, phone, apartment, booking number (empty = provisional id) → `/api/booking_from_photo/save`
  (+ `/api/set_actual_apartment`); link "Thêm từ ảnh chụp app Booking" → /messages#photo.
- Nhắn khách filters = one row of 4 equal boxes (count + label), range = small segment (the chip row was cut off).
- Guest sheet: phone row with Sửa số / Thêm số (`/api/messages/phone`).
- **Giờ đến / đến trễ** sheet (`M.eta`): quick times 12:00 … 01:00 + "Giờ khác", reminder Không nhắc / Đúng giờ / Trước 30
  phút / Trước 1 tiếng (remembered). "Lưu + đặt báo thức (Lịch iPhone)" is an `<a href="data:text/calendar…">` (.ics
  with VALARM, floating local time, 00:00–04:59 = the night after check-in day) — the tap saves `/api/arrival_times`
  and Safari offers "Thêm vào Lịch", so the alarm rings even with the web closed. ETA ≥ 18:00 (or after midnight) =
  "muộn". Chi tiết ngày shows a "Giờ khách hẹn đến" card (unconfirmed arrivals with a time, in time order).
- **⏰ Nhắc / báo trễ in one tap** (owner: opening the guest card each time was too slow): a ⏰ button on every Đến /
  Trả / Đang ở row of Chi tiết ngày (rows are now `div.g`, the bell stops the click) and two buttons on every Nhắn khách
  card (⏰ Báo đến trễ / giờ đến · 🔔 Nhắc việc). The sheet has two parts: **Khách báo đến trễ** (the Giờ đến sheet above)
  and **Nhắc việc**: quick notes (Phản hồi khách, Gọi lại, Nhắc thanh toán, Gửi mã cửa, Đón khách, Hỏi giờ đến) + free
  text, quick times (15/30 phút, 1/2 tiếng nữa, tối nay 19:00/21:00, sáng mai 8:00, trưa mai 12:00, giờ khác) →
  `POST /api/moi/reminder` (table `moi_reminders`: booking_id, remind_at = Vietnam local, note, done; `{id, done}` ticks,
  `{id, delete}` removes) + the iPhone Calendar alarm (.ics) whose text carries the guest's name, phone, apartment/room,
  dates, money, room type, booking number. Chi tiết ngày (today) starts with "🔔 Việc cần nhắc" (overdue red, Xong);
  the nav badge on Chi tiết ngày = overdue reminders; a due reminder toasts while the page is open.
- Calendar alarm fix (owner, Oct 26: "đã báo lưu nhưng Lịch không có gì"): iPhone ignores `data:text/calendar` links, so
  both alarm buttons now open `GET /api/moi/ics?b=<id>&at=YYYY-MM-DDTHH:MM&note=…&before=N` in a new tab — a real
  text/calendar file (VTIMEZONE Asia/Ho_Chi_Minh, VALARM, guest name / phone / apartment·room / dates·money / room type /
  booking number in the description); Safari shows the event → "Thêm vào Lịch". Test `test_moi_ics_for_iphone`.
- **📅 Kết nối Lịch iPhone (one time)** — the per-event .ics opened a blank page in the Home-Screen app (owner, Oct 26),
  so alarms now come from a SUBSCRIBED calendar: `GET /api/moi/feed` → `webcal://<host>/cal/<token>.ics` (token in table
  `moi_settings`, made once); `/cal/<token>.ics` lists open reminders (alarm at the time) + promised arrival times of
  guests not confirmed yet (alarm 30 min before), stable UIDs, REFRESH-INTERVAL 15 min, guest details in each event.
  Shown as a card on Chi tiết ngày until done (localStorage `moi.calOk`) and at the bottom of the Nhắc sheet; steps:
  Đăng ký → keep "Cảnh báo sự kiện" ON (older iOS: turn OFF "Xoá cảnh báo") → ✓. Wrong token = 404. Test `test_moi_calendar_subscription`.
- Oct 26 (owner): **ONE "🔔 Nhắc việc" button only, no arrival-time notes** — the "Khách báo đến trễ / Giờ đến" part, the
  "Giờ khách hẹn đến" card and the "Giờ đến … sửa" line are gone from /moi; the bell on every row and the guest-sheet
  button open Nhắc việc directly; the calendar feed lists reminders only (ETA events removed; `/api/moi/ics` and
  `arrival_times` stay for the old pages).
- Oct 29 (owner): **edit on the guest card** — the 4 tiles are buttons: "Ngày ở" → two date inputs (shows new nights;
  "Lưu · giữ giá / đêm" = total re-worked, "Lưu · giữ tổng tiền"), "Giá / đêm" → total = price × nights, "Tổng tiền" →
  price worked out (inputs take 988000 / 988k / 3,95tr) → `POST /api/moi/stay {booking_id, checkin_date?, checkout_date?,
  room_amount?, force?}` (booking history `moi_stay`; 409 when the new nights overlap another guest in the same room).
  "Thanh toán" tile opens the Thu tiền sheet (paid → Hoàn tác); the separate "Thu tiền" button under it is gone.
  Test `test_moi_edit_stay`.
- Oct 30 (owner: "Kim trả hôm nay, Michael chuyển vào 101 vẫn báo trùng"; "sửa ngày trả không lưu được"): **past nights are
  never a clash** — `fits()` in moi.html and `_moi_room_clash()` (used by /api/moi/room and /api/moi/stay) look only at
  nights from today on. /api/moi/stay asks (409) only for nights the edit ADDS, so shortening a stay / changing the price
  is never blocked by an overlap that already existed. Saving with nothing changed says so. Test `test_moi_past_nights_never_clash`.
- Oct 27 (owner): **room names** — tap "Phòng N ✏️" on the Lịch → prompt → `POST /api/moi/room_name {apartment_id, room_no, name}`
  (table `moi_room_names`, ≤ 40 chars, empty = back to "Phòng N"); `apartments[].room_names` in /api/moi/data; the name is
  used everywhere a room shows (calendar rows, guest sheet chips/header, rows, reminders, calendar feed / .ics text: `_moi_room_label`).
- Oct 30 (owner): **photo tools inside the new apps** — `static/js/photo_import.js` (`PhotoImport.booking({apartments, onSaved})`,
  `PhotoImport.phone({onSaved})`): the same OCR + /api/booking_from_photo/* and /api/phone_from_chat/parse as /messages, in
  the new look, plus "Xếp vào căn" on the booking form; /moi and /may-tinh no longer jump to /messages#photo. **Gia hạn**
  tile on the guest card (both apps): +N nights, price per extra night (default = current per night), extra money auto =
  nights × price or typed → /api/moi/stay (checkout + total; room clash asks). The guest card's "Tin đã nhắn" bars are gone;
  Nhắn khách opens on **Chưa nhắn**. Payment templates 71/120/158/224 (EN) say the QR code works only in a banking app
  (Vietnamese bank app or an international app that supports Vietnam QR).
- Oct 30 (owner approved mockup "ChiTietNgay.dc.html"): **/may-tinh Chi tiết ngày redesigned** — top: free rooms + "Việc cần
  làm" tiles (Chờ xác nhận đến · Chưa thu tiền · Dọn gấp = check-out and check-in in the same room that day · Phòng 2 ngủ ·
  Xem tất cả; tap = filter), "Chỉ khách cần làm" dims the rest; one block per apartment (room squares, Còn N trống / Kín,
  counts, unpaid money) with the same three columns Đến · Ở tiếp · Trả; compact cards (room chip, money tag, one main
  action Xác nhận đến → Thu tiền → Gửi bước tiếp, icons nhắn · gọi · nhắc · thẻ). **Khách đã báo hủy** at the bottom:
  `/api/moi/data` → `cancelled` (checkin_status 'cancelling', arrival ≥ today − 3), shown on the days of their stay until
  3 days after arrival, "Hoàn tác — khách vẫn đến" = /api/set_checkin_status ''. Test `test_moi_cancelled_list`.
- Nov 5 (owner): **✂ Tách phòng** on the guest card (both apps, stays ≥ 2 nights): pick "from night X", apartment + room
  (free / trùng shown) → `POST /api/moi/split {booking_id, at, apartment_id, room_no, force}` — the booking keeps
  [ci, at), new booking `<id>-pN` gets [at, co) (all columns copied, price + collected shared by nights, journey_log
  copied, 409 on room clash). `_ext_existing()['split']` makes the extension leave a split stay's dates / price alone;
  `/api/booking_screenshot/<id>-pN` falls back to the stay's picture. **Xác nhận đến** now also for guests past
  check-out / long past arrival never confirmed (the no-show skip in /api/moi/data is gone — they show "Chờ xác
  nhận" until confirmed); /may-tinh day cards offer it for staying / leaving guests too. The phone guest card shows the
  booking picture (?v=full, tap = zoom). Test `test_moi_split_stay`.
- Nov 5 (owner: "bấm xác nhận đến rồi mà lịch không đổi"): the click had never reached the server (DB still NULL) — `post()`
  in both apps swallowed network errors silently. Now `post()` returns {ok:false} on a network error, `confirm` updates the
  screen at once, retries once and shows "⚠️ CHƯA LƯU được…" if it still fails; /may-tinh Hôm nay arrival rows get a one-tap
  "✓ Đã đến". **🧹 Copy tin dọn phòng** (/may-tinh Hôm nay + Chi tiết ngày, /moi day page): rooms of the guests leaving that
  day per apartment, "⚡ Dọn gấp" where a new guest comes into the same room, arrivals per apartment — copied for Zalo.

## 🤖 Zalo bot — cleaning message at 8:00 (Nov 5)
iPhone Shortcuts + Zalo always asks "Hãy xác nhận" (Zalo's own action), so the web sends instead via **Zalo Bot Platform**
(`https://bot-api.zaloplatforms.com/bot<TOKEN>/sendMessage`, docs.zaloplatforms.com). Owner makes the bot in Zalo Bot
Creator and sets Railway Variable `ZALO_BOT_TOKEN`. /moi → 🧹 → "⏰ Tự gửi…" → tab 🤖 Bot Zalo: Kết nối (setWebhook to
`/zalo-bot/hook`, secret in moi_settings `zbot_secret`, header `X-Bot-Api-Secret-Token`) → the cleaners message the bot
once → listed in `zbot_chats` (on/off, rename, Gửi thử). `zbot_loop()` starts in gunicorn.conf.py post_fork; `zbot_tick()`
sends once per day between 8:00–10:00 (atomic claim on `zbot_sent`). Result in `zbot_last`. Groups are beta at Zalo.

## 👥 Nhân viên — nghỉ & làm thêm via the Zalo bot (Nov 6, app_parts/p16_staff.py)
Bot chats get a role in `zbot_chats[id].role`: `staff` (cleaner) / `owner` / ''. Table `staff_log` (kind leave|extra, day,
rooms, amount, status pending|approved|rejected|deleted, source bot|owner). The webhook passes every text to
`staff_handle_text`: cleaner "mai em xin nghỉ" / "nghỉ 10-12/11" → pending + owners told; owner "duyệt"/"không" decides
the newest pending; owner "hôm nay cô Dung dọn 2 phòng thêm 150" → approved extra (2 rooms, 150.000đ) + cleaner told.
Approved day off → `_zbot_send_clean` skips her that day and puts "⚠️ … nghỉ — dọn CẢ 2 BÊN" on the other's message.
Dates: `staff_parse_days` reads the FOLDED text, where "một" (one) and "mốt" (day after tomorrow) are both "mot" — Dec 7
cô Dung "Mai xin nghỉ một ngày" was booked for 9/12. `_staff_is_mot` decides on the accented text: "mốt" = +2 days,
"một" never; unaccented "mot" only without "mai" and not before ngày/buổi/hôm… (test `test_staff_mai_vs_mot_vs_mot`).
/moi Hôm nay → "👥 Nhân viên" sheet (/api/moi/staff): approve, 🎁 bồi dưỡng (money + note), month list, "Gửi tổng kết", roles.
Money (owner Nov 6): approved day off = −150k (`STAFF_DAY_RATE`) for her, +150k "dọn thay" for the other; + bồi dưỡng.
No salary. Every message to/from a cleaner is copied to the owner chat(s) (`_staff_say` copy, `staff_copy_owner`).


## Calendar: payment marks · overlaps · ☀ ở trong ngày (Nov 7)
- Every bar (phone + desktop) has a corner mark: ✓ green paid · ½ amber part · ₫ red unpaid once arrived (`ciO<0 || ciO==0 && confirmed`).
- Two guests on one room at once are stacked in lines (`laneUp`), room name says "2 khách 1 đêm" — nothing is hidden.
- ☀ Ở trong ngày (card button, 1-night guests): `moi_settings 'dayuse'` list, POST `/api/moi/dayuse` {booking_id, on};
  feed field `du`. Drawn in the LEFT (daytime) half of the arrival day; `counts()` / `fits()` skip it (no 'Thừa'); money unchanged.

## Cleaning message & staff fixes (Nov 11)
- 8:00 message / 🧹 copy (p15 `_moi_clean_text`, moi.html + desk.html `cleanText`): only guests marked arrived
  (`checkin_status='confirmed'`) — owner: not confirmed / no guest = the room is still clean (was "1 phòng chưa ghi số").
- 📤 "Gửi lại tin dọn cho các cô" (moi Việc hằng ngày, desk Trả ↔ Đến, today only): `/api/moi/zbot` action `resend` →
  `_zbot_send_clean(prefix='🔄 CẬP NHẬT …')` to every chat that is on.
- Deleting an approved bồi dưỡng / day off in 👥 Nhân viên → bot sends her `staff_recall_text` ("↩️ THU HỒI: … gửi nhầm").

## 🔧 Đổi định dạng proxy (Nov 11)
`static/js/proxy_tool.js` — `ProxyTool.open()` (sidebar link in /may-tinh ONLY — owner: not on the phone):
paste `curl -x http://USER:PASS@HOST:PORT …` (many lines ok) → `HOST:PORT:USER:PASS`, Copy. Browser only: nothing is
sent to the server or stored (passwords). `ProxyTool.convert` is tested with node (`test_proxy_tool_convert`, fake data).

## ➖ Trừ tiền (Nov 11)
👥 Nhân viên sheet: one form "Bồi dưỡng / Trừ tiền" with a 2-button switch (`S.stf.kind` 'extra' | 'fine'). A fine is
`staff_log.kind='fine'` (approved at once, source 'app'): bot tells her "➖ Trừ tiền …", `staff_month` gives
`fines` / `fine_total`, `net = plus − minus + extra_total − fine_total`, month summary lists "• Trừ tiền", deleting it
sends THU HỒI (`staff_recall_text`). Confirm dialog before a fine is saved.

## Auto-update of the home-screen apps (Nov 11)
`static/js/autoupdate.js` on /moi, /may-tinh AND /tin-nhanh (template sets `window.__BUILD`; Tin nhanh uses the first
`/api/version` answer). Checks on visibilitychange / pageshow / focus / every 60 s. Nothing open → reload; a sheet,
dialog or focused input open → bar "🔄 Có bản mới — chạm để cập nhật" (tap = reload) + reload as soon as it closes.
Before: silent 20 s retries while a sheet was open (owner looked for the new button inside the sheet → never updated).

## iPhone zoom lock (Nov 11)
Owner: "thanh tab xịt lên xịt xuống, trang trượt qua lại". Cause: a focused field with text < 16px makes iOS zoom the
page and stay zoomed (the 15px bồi dưỡng / trừ tiền inputs). Fix in moi.html + quick.html: viewport `maximum-scale=1`,
`html{touch-action:pan-x pan-y}`, `body{overflow-x:clip}`, and `input,textarea,select{font-size:16px!important}` under
900px. Never add a phone field under 16px (test `test_iphone_zoom_lock`).


## 🤝 Dọn giùm = số + chữ a (Dec 28)
Owner: "hôm nào mà cô này làm giùm cho cô khác thì cũng cần hướng dẫn và cho cô đó có quyền nhắn tin khi dọn phòng xong. Chỉ
cần nhập thêm chữ A". Before, covered rooms were numbered after her own (the same room was 9 for Hường, 5 for Tuyết).
- `clean_scope(day, chat)` = the ONE rule of who covers whom (never re-compute "covered" elsewhere); `clean_codes` = what she
  answers ('3' / '3a'), `clean_view` items carry c / g / who / off. Two sides covered at once → a and b (days off first).
- Who covers (owner Jan 1 2027: "chỉ chọn một cô, ưu tiên cô ở gần"): a cleaner on an approved day off → ONE cleaner: the one the
  owner named in Zalo ("mai cô Hường dọn giùm cô Dung", "cô Dung nghỉ mai, cô Hường dọn giùm" = leave + cover; the other is told
  she is free), else `cover_main` = nearest by `COVER_NEAR` (Hàng Muối ↔ Hàng Bè / Hàng Bạc · Thợ Nhuộm ↔ Hội Vũ). "Dọn sớm", 8:00
  list and reminders follow `clean_scope`, so they go to her. +150k only to her from `COVER_ONE_FROM`. Changes → `cover_tell`.
- Days off: `staff_leave_days` reads ALL days ("3 ngày mùng 1 2 3 tháng 1", "1, 2 và 3/1", "3 ngày từ mai"); count ≠ days → the bot
  says so. One message = one "duyệt" / "hủy" for all its days (`staff_decide_many`), one message per person. A cleaner says
  it herself on any day: "em dọn giùm cô Dung". Undo: "cô Hường không dọn giùm cô Dung nữa". Kept as `staff_log` kind 'help'
  (note = chat id of the one helped); `staff_month` skips the kind, and gives the +150k only to the named one when there is one.
- Answers (`_clean_words`): 1a · 1A · 1 A · a1 · "một a"; "1 ạ" is only polite; "1 a" with both rooms open → the bot asks. "xong
  hết" = her own rooms only, "xong hết a" = the covered ones. 1a works on a normal day too when only one other room has that
  number, else the bot asks whose. The old running numbers (9, 11…) are still understood.
- A room done by one → the other cleaners who have it on their list are told "không cần dọn nữa" (`_clean_tell_others`).
- Owner's status: one line per side, "Dung nghỉ → Hường + Tuyết dọn giùm: còn 3/4"; same in the /moi board (who / off / help).
- Tests `test_cover_*` run in memory (`_cover_world`). Do NOT run the older bot tests with a half in-memory store: they
  restore `zbot_ask` through `_zbot_put`, and a value of 2030 left in the DB stops every reminder.
- 📖 `clean_guide(codes)` = the how-to for the ones who cover (owner: "cần có một hướng dẫn"; small letters): in the 8:00 list,
  every "nhờ dọn giùm" message, and the answer to "hướng dẫn". "xong hết a" with both kinds open → the bot asks which.

## 🟩 Lịch: phòng đã dọn xong ngay ở ô hôm nay (Dec 28)
Owner: no other tab to check which empty rooms are ready; ready = "được cô đánh dấu dọn xong rồi".
- `clean_ready(day)` (p16) → payload `ready` in /api/moi/data and /api/moi/zbot: {"apt:room": {s}} for rooms with nobody inside:
  done (today) · ok (reported on / after the last check-out, earlier day) = green "✓ Sạch"; todo = amber "Chưa dọn"; ask = the
  last guest left earlier and nobody reported → "Chưa báo dọn", never green. `clean_state.last` = day of each room's last report.
- "Theo phòng" view only (rows = rooms). Tonight's guest not arrived covers the cell → the mark is a chip under the room name.
  Tap a cell / chip = mark or unmark, always asked first (`M.readyTap` → clean_done). Test `test_calendar_shows_cleaned_rooms`.

## 🧹 Dọn xong bằng số (Nov 11)
Owner: the cleaners' phones are slow → no link / page; they answer the bot with a NUMBER.
- **Fixed numbers per cleaner** (owner: "chia ra rõ 2 bên"): `CLEAN_SIDES` in p16 — cô Dung = Hàng Bạc 1-4, Hàng Bè 5-6 ·
  chị Hường = Thợ Nhuộm 1-4, Hội Vũ 5-8 (matched by first name; `chat['apts']` overrides). `clean_nums` = her numbers;
  a room she COVERS for another cleaner keeps that cleaner's number + the letter A (next section).
- `clean_rooms(day)` = rooms of the day (arrived guests leaving, with a room number); state `moi_settings 'clean_state'`
  {day, done, prio}. `clean_message(day, chat)` = the 8:00 text: a cleaner gets HER rooms + how to answer, the owner both lists.
- `staff_clean_reply`: "1" / "1 3" / "xong một" / "xong hết" / "bỏ 2" / a room number (101) → mark / unmark; the bot answers
  what is left; the owner gets the usual copy. Anything else falls through to xin nghỉ / làm thêm. The owner ticks in the app.
- `clean_ask` (from `zbot_tick`): 12:30 "dọn tới đâu rồi" + 13:00 and 13:30 reminders, each once (`zbot_ask`), each
  cleaner only her open rooms. /moi → Việc hằng ngày shows "Dọn xong hôm nay n/m" grouped by cleaner (`clean_board`);
  tapping a row toggles it (`/api/moi/zbot` action `clean_done`).
- Changes after 8:00 (owner, Nov 14 — a guest leaving today was extended, the cleaner was never told): the 8:00 send saves
  `clean_sent` {day, keys}; right after a save in the app (`CLEAN_WATCH_PATHS`: stay / room / split / dayuse /
  set_checkin_status / photo + extension save → `_clean_after_booking_change`) `clean_changes` compares the live list and
  tells the cleaner of that side "❌ KHÔNG cần dọn nữa: n. … — khách ở thêm đến dd/mm" or "➕ THÊM phòng cần dọn", the owner
  one line. No timer. Compare-and-swap on the row = told once. A room already marked cleaned is not announced.
- ⚡ Dọn sớm: the owner picks a room in that list (`clean_prio`) → saved in `clean_state.prio`, the bot tells the cleaner of
  that room at once. No automatic "khách vào hôm nay" (owner: the app cannot know).
- 🧽 Dọn phòng khách đang ở (owner Dec 2, its own button under "Gửi lại tin dọn"): `M.stayClean` lists the rooms whose guest
  slept here last night and stays tonight; "Yêu cầu dọn" → `/api/moi/zbot` action `clean_stay` → `clean_stay` (p16) adds the
  key to `clean_state.stay` → the room joins today's list (`clean_rooms`, item `stay`: her number, answer by number, 12:30
  reminders, "Dọn xong hôm nay" shows "🧽 khách đang ở") and that room's cleaner is told at once ("Bỏ yêu cầu" tells her too).
  `clean_sent.keys` is updated so `clean_changes` does not announce it again. Test `test_clean_room_of_staying_guest`.

## 💬 Tin nhắn bot (Nov 12)
Owner: the merged list in their Zalo was confusing; they want to manage every bot ↔ cleaner message.
- The owner's Zalo stays SHORT (owner, Nov 12: copies of every reminder were "rất rối"): room NAMES, never the cleaners'
  numbers. 8:00 → one "📋 Dọn phòng … bot đã gửi các cô" with a line per cleaner (`clean_status(every=True)`); 12:30 / 13:00 /
  13:30 → one "⏰ … bot đã nhắc các cô" + what is left per cleaner; a room report → "✅ Hường báo xong: … " + status
  (`staff_copy_owner`); free text → "💬 Hường: …". The full text of everything is in the app log below.
- The bot reads real messages: "5 / 7 / Đã song", "5 7 Hội vũ đã song" (`CLEAN_DONE`, `CLEAN_BLOCK` in `staff_clean_reply`);
  free text with a number but no "xong" is not a report. Unknown text → `STAFF_ACK` ("đã chuyển lời cho anh Lộc"), no menu.
- Log: table `zbot_msgs` (at VN time, chat_id, dir in/out, body) — written by `zbot_log` from `_zbot_call` (every sendMessage
  to a cleaner) and `zbot_hook` (her messages). `zbot_msg_kind` → don / nv / khac. Kept 60 days.
- /moi → 👥 Nhân viên → "💬 Tin nhắn bot ↔ các cô" (`M.logOpen`, `/api/moi/zbot_log`): filter by cleaner and kind, by day.

## 📧 Thư Booking → app (Nov 12) — `app_parts/p17_mail.py`, `static/js/mail_alerts.js`
Owner: new-booking mails get buried in Gmail; they want a notification on the iPhone + in the app, then open Booking themselves.
- A Google Apps Script in the owner's own Gmail (`MAIL_SCRIPT`, shown with a Copy button in `MailAlerts.setup()` — /moi "📧 Báo đặt
  phòng mới từ Gmail Booking", /may-tinh sidebar) checks every minute and POSTs new booking.com mails to `/api/mail-hook/<token>`.
- `mail_parse(subject)` → new / last (phút cuối) / cancel / change + booking number + arrival date; other mails are skipped.
  The listing → apartment comes from `bookings.property_name` (`_mail_property`). Table `mail_alerts` (one per booking + kind).
- Each alert → `_staff_tell_owners` (Zalo = iPhone notification) and a red bar on /moi + /may-tinh (`/api/moi/mail_alerts`) until
  "Đã xem" or, for a new booking, until the extension imports it. A cancel mail only notifies — no status change.
- `moi_settings 'mail_last'` = last mail received (proof the script runs). Never log in to / scrape Booking from here.
- **Separate booking bot** (owner: the first bot is for cleaning): a 2nd Zalo bot — token pasted in the setup sheet
  (`/api/moi/mail_bot` action `token` → getMe + setWebhook `/zalo-bot2/hook`, stored `moi_settings 'zbot2_token'`); whoever
  writes to it is a receiver (`zbot2_chats`). `mail_notify` sends through it only; without it, falls back to the cleaning
  bot's owner chats. Tests mock `_zbot2_call`.
- ⏱ "Đặt lúc HH:MM hôm nay" in the Zalo message and the app list = the mail's own time (`date` ms sent by the script; an
  older pasted script without it → the minute the mail reached the app, at most ~1 minute later).
- 📧 "Thư đặt phòng Booking" button (/moi Việc hằng ngày, /may-tinh sidebar → `MailAlerts.list()`, `/api/moi/mail_list`): every
  booking mail of 14 days by day — time booked, booking number (Copy mã), apartment, arrival, "đã vào app"; chips Phút chót
  (default) / Tất cả / Đặt mới / Hủy; ⚙ Cài đặt opens the setup sheet. The app cannot pull Gmail — the script pushes every minute.
- **Only today** (owner, Nov 12): a booking / cancel mail whose arrival day is not today is stored quiet (seen, no Zalo, not in
  the bar or the list). 💬 **Guest messages**: mails "Chúng tôi nhận được tin nhắn này từ <khách>" → `mail_guest_msg` (name, text,
  check-in/out, listing, booking number); only guests arriving TODAY → Zalo "💬 KHÁCH ĐẾN HÔM NAY NHẮN" (`mail_msg_text`), stored
  as kind `msg` (columns guest, body, co) and shown under the "💬 Tin khách" chip of the list — never in the red bar.
- Script function `guiLaiHomNay` (run by hand in script.google.com) re-sends every Booking mail since 0:00: known mails are
  dups, guest messages older than 30 min are saved quiet (list only). `moi_settings 'mail_recent'` = last 40 subjects received.

## 💳 One-tap WhatsApp payment messages (Nov 12)
Guest sheet in /moi, under the phone row: 4th button **💬 WhatsApp** (opens the guest's chat, `waNum`) and, while room money is
open, `payMsgBox`: **💳 Báo thu tiền** (journey 'payment' template of the apartment) · **⏰ Nhắc thu tiền** (template
`payment - Nhắc thanh toán hôm nay`, made once by `/api/moi/pay_msg`, EN + VI, editable in Mẫu Câu; `{tien}` = money left).
The buttons are real `<a href="wa.me/…?text=…">` (iPhone opens apps only from a direct tap) — texts are fetched when the
sheet opens (`M.payMsgLoad`); a tap also copies the text and logs journey `payment` / `pay_remind`. The owner presses Send.
- Each message has **🟢 Gửi WhatsApp** and **📋 Copy tin** (guest without a normal number → paste in Zalo / Booking / WeChat; the
  box shows even without a phone, `wa` = ''); Báo thu tiền also has **🖼 Gửi N ảnh** = the payment template's pictures through
  the iPhone share sheet (`M.payImgs`; files pre-fetched in `M.payMsgLoad`; falls back to the send sheet).

### ❌ Cancellation mails (owner, Nov 19 2026)
- Every **cancel** mail (any arrival date) and every **"Cập nhật về đặt phòng đã hủy … (đã đánh dấu vắng mặt)"** (kind `cupd`,
  p17 `mail_parse`, note = text in brackets) → Zalo booking bot, with the app's details (`mail_booking_line`: guest, stay,
  room, price) + "Mã …". `cupd` is NOT a duplicate of the cancel mail (different kind). `MAIL_ALWAYS = ('cancel', 'cupd')`.
- 📧 Thư đặt phòng sheet: other mails = today only; ❌ Hủy and ⚠️ Cập nhật hủy (its OWN chip, owner: "rất quan trọng") are
  kept the whole month until the 5th of the next month (`moi_mail_list` cleanup + query).

### Cleaning board follows every reload (Nov 23, 2026)
`/api/moi/data` also returns `clean` (= `clean_board` of today, `_moi_clean_now`); moi.html `load()` copies it into
`S.zbot.clean`. Before, "🧹 Dọn xong hôm nay" was read once at app open (`/api/moi/zbot`), so after "gia hạn" the
rooms Hội Vũ 101/102 stayed on it although the server list was already right.

## 💰 Money on the phone calendar (owner Nov 25)
- Every bar shows the guest's TOTAL ("Tổng 3,82tr · CHƯA THU / đã thu / còn …"; narrow bars just "Tổng …"; 7/14-day views `Σ`).
- Nov 26 (owner): /may-tinh Lịch phòng has no apartment tiles / KPI row any more; it opens with "💰 Tiền cần thu" (guests in
  the house + guests who left ≤ 10 days ago not marked paid, ☑ "khách báo đã trả" tick = pay claim, its own sum) then the
  calendar. The Thu tiền page (tab 'pay') is gone from the computer: sidebar item = "Nộp & Chi" (/chi-tieu); old 'pay' → 'cal'.
  Doanh thu: one card per apartment, "So sánh các căn" table, and the day calendar can show one apartment (`S.revApt`).

## 🛏 Empty rooms in "Trả" + iPhone bars fix (owner Nov 29)
- Chi tiết ngày › Trả ↔ Đến: a room nobody slept in the night before (`emptyPrev`) gets a grey dashed line in "Trả"
  ("101 · Trống đêm qua" + "→ đón <khách>" / "Sẵn sàng đón khách" / "Vẫn trống đêm nay"); header "Trả · 0 + 2 trống".
  Both columns sorted by room number. A guest without a room number last night → only "N phòng trống (chưa ghi số phòng)".
  Dec 1: /may-tinh Hôm nay › "Trả ↔ Đến theo căn" does the same (`emptyPrev` / `emptyRow` in desk.html viewToday).
- Bars jumping (Nov 29/30): the page never scrolls (`html,body{height:100%;overflow:hidden}`), `#app` is a fixed
  full-screen scroller → bars stuck to the real screen edge. `kbReset` scrolls the (unscrollable) page back to 0 after the
  keyboard / coming back. The Nov 29 measuring fix (`vfix`) pushed the bars below the screen — removed, don't bring back.
- ➕ Khách mới form (same day): only Tên + ngày + Tổng tiền required; quick "Đêm qua / Đêm nay / Đêm mai"; apartment
  chips then room chips (red = taken those nights, with the guest's first name); phone / booking code / loại phòng folded
  in "Thêm chi tiết". Empty loại phòng → "Khách trực tiếp · <căn>" (the server needs one). Room → `/api/moi/room`.

## ↩ Báo hủy guests who already arrived, in "Cần thu" (owner Dec 1)
A 1-night Hội Vũ guest (Tessa Wolters 29→30/11, no apartment, Báo hủy set by an automatic read; Booking sent no cancel
mail) vanished from the calendar and Cần thu → the owner could not tap her to ask for the money. Each apartment's Cần thu
box now ends with a folded line "↩ Khách báo hủy đã tới ngày ở · N" (`dueBox` → `cx`, from `data.cancelled`: arrival ≤
today, checkout ≥ 10 days ago, placed in the apartment OR its name — number stripped, accents folded — in the listing).
Open → each guest crossed-out price + "↩ Khôi phục" (`M.dueRestore`: clears Báo hủy, places the guest in that apartment
if unplaced, opens the card to message). Open state kept across reloads (`M.cxTog`, `S.cxOpen`). Folded because most
are real cancellations (Hàng Bè had 10).

- Việc hằng ngày (owner Dec 3 "lộn xộn, rối mắt"): settings-style list rows (icon · name · status dot · ›) for Tin dọn phòng / Bot Zalo / Nhân viên / Lịch iPhone / Thư Booking; 📤 Gửi lại tin dọn + 🧽 Dọn khách ở side by side; "Dọn phòng hôm nay" with x/y xong + progress bar, room rows with number/✓ circle and a small ⚡ Sớm button.
- 🏠 Chọn căn (owner Dec 20: "lướt quá dài … nút giống nút Tìm khách nhưng chọn căn, chọn Hội Vũ là nhảy đến Hội Vũ luôn"): Lịch tab floating button above 🔍 Tìm khách → `M.aptJump` sheet (each apartment: guests in, Cần thu, + Chưa xếp căn, ⬆ Lên đầu trang) → `M.aptGo(id)` scrolls to `#capt-<id>` (`.capt` scroll-margin-top 64px = below the red new-booking banner). Test `test_calendar_jump_to_apartment`.
- 💰 **Tiền — ONE way (owner Dec 25: "mỗi lần kiểm tra số tiền phải lướt dài … rất là rối … làm lại cả phần thu tiền, nộp tiền,
  check khách đã trả hay chưa"; mock-up `docs/mockups/tien-phong.html` approved first)** — replaces Cần thu box, Hộp tiền ↔ Nộp
  tiền card, Lịch sử đã thu, "✓ Đã thu cả", ☑ purple tick, 🔒 Chốt sổ (table `cash_closings` stays, unused). Server `p26_tien.py`.
  - States: **Chưa trả → 📦 Trong hộp → 🏦 Đã nộp**; a transfer (Thảo Lê) is done at once. /api/moi/data per guest: `due` (not paid),
    `box` (cash lying in the box = `payment_marks.claimed_at` + `claim_amount`; NULL amount = an old tick = everything left),
    `claimed` = box > 0 and due == 0; `box_old` = box money of guests who left before the list's window. Staying longer after
    paying → box stays, the extra nights show as due (`tien_box`).
  - Tab **Tiền** (`viewPay`, `S.tien` = T): segments *Chưa trả* (`dueView`: đã đi / trả hôm nay / đang ở / đến hôm nay — each guest: place, dates + nights, "Đã ở 2/5 đêm · còn 3 đêm" (Dec 26), chips per apartment, green
    "Đã trả" → sheet: Trả đủ / Giảm 50·100·200 → Tiền mặt | Chuyển khoản, 8 s "Hoàn tác" bar `undoBar`; folded "khách đã trả" with
    Sửa, and "Khách báo hủy đã tới ngày ở"; amber tags "Chưa xếp căn" / "Chưa xác nhận đến" on the guest + a "Chưa xếp căn" chip) · *Hộp tiền* (`boxView`: a card per apartment with money, amount prefilled, gap ≤ 300k =
    grey "giảm giá", more = amber + a question first; Dec 30 "cần nộp căn nào thì bấm căn đấy": NO ticks, each card has its own button "Nộp <căn> · số tiền" = one deposit, the view stays for the next one;
    "Xem N khách" → small "Để lại" per guest, never all of them; the server answers 409 to a deposit that takes no guest out of the box; "Tiền đếm được" box beside "App ghi",
    each past deposit shows app vs real + its guests' amounts; a count typed by hand survives unticking a guest) · *Đã nộp*
    (`nopView`: every trip, search by the amount on the bank statement, Hoàn tác for 3 days; other books linked below).
  - Lịch: ONE line per apartment (`dueLine`: "2 chưa trả · … | Hộp … ›") → tab Tiền of that apartment; bars ₫ red / ½ / ✓ green.
  - POST /api/moi/paid {booking_id, amount, how: cash|bank, disc} / {undo, last?}: disc lowers `room_amount` and keeps it in
    `payment_marks.disc` (undo restores it; the extension's `_ext_diff` never writes Booking's price back over it). `last` = undo only
    the payment just made. POST /api/moi/nop {key, lines: [{pot, amount, guests}]} = one trip (`cash_deposits.batch` = key, tapped
    twice = once) → its guests become collected (LOC LE); {undo: key}. Deleting such a deposit in Sổ nộp tiền also puts them back.
  - /may-tinh: same "Khách trả tiền" window (Tiền mặt / Chuyển khoản); depositing is on the phone.
  Tests: `test_money_tab_one_way`, `test_money_paid_box_bank_undo`, `test_money_deposit_trip`.
- 📒 Sổ nộp tiền sheet (owner Dec 3 "chán, lỗi thời → quy mô, bao quát"): ‹ month › header, dark `.dp-hero` (total, ▲▼% vs last month, split bar + legend), `.dp-list` pot rows (tap = filter `S.depF`, ＋ = `M.depOpen`), 4 KPIs (`.dp-stats`), `depLedger` (day strips), `depBars` 6-month stacked bars (tap = that month). Thu tiền tab `depCard` matches. /chi-tieu Nộp tab got 'Tổng quan' KPIs + 'Biểu đồ 6 tháng' (`.nbars`, tap = Chi.load(month)).
- 📒 "Tất cả tháng" (owner Dec 3 "hiển thị tất cả các tháng, nhìn bao quát nhất"): `/api/moi/deposits` returns `all` = every month since the first deposit (newest first, per pot amount + `n_<pot>` count). Phone sheet toggle Theo tháng | Tất cả tháng (`S.depAll`, `depAllView`: grand total, per pot, KPIs — lowest month only among FINISHED months —, all-month bars, table with ▲▼% + Tổng cộng; tap = `M.depGo(month)`). /chi-tieu: same toggle (`NALL`, `nopAllView`, `Chi.nopGo`); the 'Cả dự án' chip opens it.
- 📒 "Tất cả các lần nộp" (owner Dec 3 "thấy được các lần nộp riêng lẻ của từng căn"): API `all_rows` = every deposit (newest first, ≤3000). All-months view lists them by month (month strip = count + sum), chips Cả 2 sổ / per pot + tapping a pot row filters (phone `S.depAF`/`depEvery`, computer `NAF`/`nopEvery`). Computer table uses short amounts under 600px, ± column hidden on phones.
- (Dec 29: the "taken off 3 căn chung" part of the next line is removed — every transfer counts once.)
- 💳 Guests paid into Thảo Lê's account (collector THAO LE) ARE part of the deposit book (owner Dec 3, later the same day: "phải cộng vào sổ nộp tiền luôn"): `_dep_book` (p15) = cash deposits + one read-only row per guest (`ck: true`, id null, check-in date, pot 877 = tn else chung), counted from the month the book began; every total / chart / list comes from it. Thảo Lê holds only the 3 căn chung money, so a Thọ Nhuộm guest's transfer = + in tn AND − in chung (`off: true` row, not counted as a deposit; owner confirmed Dec 3, from Nov on). `transfer_months` = per-month table incl. older months. The hand-made "Chuyển sổ T12" pair (rows 126/127) stays in the table but is skipped (`DEP_MOVED_NOTE`), else those 2 guests count twice for Thọ Nhuộm — never move a transfer between pots by hand again.
- 💳 3rd toggle "Chuyển khoản" (owner Dec 3: "chỉ xem lịch sử chuyển khoản thôi"): `static/js/ck_history.js` (`CkHist.mount`, shared by /moi `S.depCkv` and /chi-tieu `NCKV`) ← `/api/moi/deposits?ck=1` (`_dep_ck_rows`, whole history): total, pot chips, months that open to guests.
- 💵 4th toggle "Nộp tiền" (owner Dec 4: "xem mỗi số tiền nộp thôi"): same `CkHist` view ← `/api/moi/deposits?nop=1` = deposits only, no transfers / minus rows; computer = one-line table Ngày · Giờ · Số tiền · Sổ (never rows side by side) (`S.depCkv` / `NCKV` = 'nop' or 'ck').
- 🖥️ /chi-tieu Nộp tiền on a computer (owner Dec 3: "không gian rất to mà hiển thị rất chán"): `nopStrip` = 5 big number tiles across the top (≥1000px only; dark total, one per pot with % bar, 💳 chuyển khoản, nộp + chuyển khoản / TB tháng), then `.nopG` columns: ≥1500px 3 columns (a = summary + KPIs · b = ledger / every deposit + transfers · c = chart + tables + edit log), 1000–1499px 2 columns (c under a). Phone unchanged (strip hidden, columns stacked). All-months transfer tile counts only months since the first deposit.

### Dec 13 — 🕑 Thêm vào app + khách đã hủy theo giờ hủy
- Nhắn khách card + guest card show `added` = bookings.created_at (UTC → VN) "🕑 Thêm vào app HH:MM dd/mm" (owner).
- ✕ Khách đã hủy (`M.cxList`) = latest CANCELLED first, "✕ Hủy lúc …": `bookings.cancel_at`, stamped by DB trigger
  `hp_stamp_cancel` (any road to checkin_status cancelling; made in `_moi_ensure`), old rows backfilled from the Booking
  cancel mail time, else updated_at. Test `test_added_time_and_cancelled_sorted_by_cancel_time`.

### Dec 14 — ✓ Đã thu cả N khách đã tích (Cần thu, per apartment)
- Owner: "một nút bấm thu tiền tất cả của riêng từng căn hộ ở những khách đã được tích là đã bỏ vào hộp".
- Under the purple row "☑ Khách báo đã trả · N" of each apartment's Cần thu box: green button → sheet `S.collectAll`
  (guests listed, tap to leave one out, Tiền mặt / Chuyển khoản, LOC LE / THAO LE = save).
- `POST /api/pay/collect_many` (p03) `{items:[{booking_id, amount}], collector, method}`: one transaction; each guest
  gets their remaining amount; a guest already paid or whose amount changed (> 1.000đ off) is skipped and named back.
  Log line in payment_marks ends with "· thu cả". Undo stays per guest (card → Thanh toán · hoàn tác).

### Dec 17 — 🧾 Lịch sử đã thu (under each apartment's Cần thu box)
- Owner: "mỗi lần bấm thu xong cần hiển thị một phần lịch sử … tổng thu những khách đã tích là bao nhiêu, để check lại thực tế".
- `moi_paylog` (p15) → `/api/moi/data` `paylog {apt: [{at, who, method, all, undo, total, items}]}` read from the
  payment_marks.log lines (7 days, newest first; one "✓ Thu cả" tap = one entry: same minute + collector + apartment).
- `plBox(a)` in moi.html: green block after "Cộng": "Hôm nay: LOC LE x · THAO LE y", the newest tap in full (each guest's
  room + amount, total), older taps folded ("Các lần thu trước", open state `S.plOpen`). Everything collected → the box
  stays with only today's history.
- Bug found on the way: p16 defined its own `_vnd` (shared namespace) → log lines read "1.020.000.0đđ" for a while; p16's is
  now `_staff_vnd`; the parser reads both formats (`moi_pl_amount`).

### Dec 18 — 🛏 Khách đông: 5 guests → one more mattress (Zalo bot → cleaner)
- Owner: "khi mà khách để là 5 người thì cần phải làm cho bot Zalo báo cho cái cô dọn dẹp là phải set up thêm một nệm nữa
  cho người thứ 5 và đồ cho người thứ 5".
- Guest count: the page parser already read "Total guests: 5 adults" (`parsed['guests']`) but nothing stored it. Now
  `ext_booking_parse` (p02, every reservation page the extension opens — 7:00 run, new guests, owner clicks) → p16
  `guestn_note` → table `booking_guest_n (booking_id, n)` (own table, no ALTER on bookings). Several-room reservations skipped.
- `EXTRA_BED_FROM = 5`; `extra_beds(day)` = arrivals of the day with ≥ 5 (one room). 8:00 `clean_message`: cleaner gets
  "🛏 KHÁCH ĐÔNG hôm nay — chuẩn bị thêm: • Hội Vũ 102: khách 5 người → kê thêm 1 nệm + đủ đồ cho người thứ 5 (…)" for her
  apartments (+ uncovered ones, same rule as clean_view); the owner's copy lists all with guest names (also "Chưa xếp căn").
- Learned AFTER today's 8:00 message (clean_sent day = today) → `_clean_send` tells that apartment's cleaner at once; no
  apartment yet → only the owner ("xếp căn để bot báo cô dọn").
- Dec 25 (owner: a family of 5 in Hàng Bè, "bot không tự gửi tin nhắn báo nhân viên setup thêm một nệm") — 3 holes closed:
  (1) `guest_total()` adds adults + children ("2 adults, 3 children (11, 14…)" was read as 2); (2) a group placed / moved to
  another room / learned after 8:00 → `extra_changes` tells the cleaner (after every saved change, every parsed page, each
  minute of `zbot_tick` 8–10h + 12–14h; `extra_told` = what was told: id|căn|phòng|số khách); (3) the later part of a split
  stay (<id>-p2) uses the count of the stay → the new room gets its mattress. The owner's 8:00 note lists the groups too.
- /moi: `guests` in /api/moi/data, badge `gx(b)` "👥 5 khách · +1 nệm" on the guest cards / sheet.

### Dec 18 — 📞 Phone in the guest sheet header (sticky)
Owner: tapping 'Gửi 2 ảnh' opens the iPhone share sheet over the lower half → the phone number was hidden, no way to
pick the right WhatsApp contact. The sheet header (name + phone + apartment chip) is now `.shhd` position:sticky inside
the scrolling `.sh`; phone under the name (`.shph`, tel: link) with the LAST 4 DIGITS boxed (match the share sheet's
contact list). Test `test_guest_sheet_phone_in_sticky_header`.

## Dec 19 — 👥 adding a new cleaner (cô Tuyết, Hàng Muối) + her apartments in the app
Owner: "thuê một nhân viên cho hàng muối là cô Tuyết, mà không có nút thêm ở đâu cả". A person exists only after she
messages the cleaners' Zalo bot once (zbot_chats). The 👥 sheet now shows "👥 Người trong bot · thêm cô mới" always open
(no <details>) with a "➕ Thêm cô mới" how-to (share the bot's card in Zalo → she writes "chào" → tap Nhân viên); each
staff row: ✏️ rename (act `rename`, the Zalo name may not be her real one — bot commands find cleaners by name), "Dọn căn:"
apartment chips (act `apts` → chat['apts'], overrides CLEAN_SIDES; [] = back to the name rule). CLEAN_SIDES gained
'tuyet': [878]. Staff API chats carry `apts` (effective clean_side) + `seen`; response has `apartments`.
Test `test_staff_new_cleaner_apartments_and_name` (adds / removes only chat 'zz-new').
- Same day: cô Tuyết wrote to the BOOKING bot ("Bot - Gmail Booking", zbot2_chats) instead of the cleaning bot ("Bot -
  cleanning message") → she never showed up. `staff_wrong_bot` (people of zbot2/zbot3 not in zbot_chats) → amber "Nhắn
  nhầm bot" box in the 👥 sheet; `staff_bot_name` (getMe once → moi_settings 'zbot_name') named in the how-to; the booking
  bot's every answer now adds "Nhân viên dọn phòng: hãy tìm và nhắn bot <name>". NB anyone writing to bot 2 becomes a
  booking-alert receiver (Nov 12 rule).


### 🔍 Tìm khách — the guest's facts + booking picture (owner Dec 31)
"ngoài nhắn mẫu ra thì cũng xem lại được thông tin của khách và cả hình đặt phòng": every result has "📄 Xem thông tin + ảnh đặt phòng"
(`M.findInfo`, opens inside the card, one at a time; the only result opens by itself) — also for cancelled and old guests, who have no
"Thẻ khách". `/api/moi/search` gives got / due / nights / property / shot / added. Picture: tap = zoom; none = "Lấy ảnh".
`_shot_of`: the 2nd room `-2` and a split part `-p2` show the reservation's picture. Test `test_search_shows_facts_and_picture`.

### ⏰ Giờ đến on the calendar (owner Dec 31 — replaces "no arrival-time notes" of Oct 26)
"những khách chưa được xếp sẽ có một cái số giờ … 19 giờ": over-full days, late guests have to be moved while there is time.
- Full-width band on the calendar bar until the guest is confirmed (`etaTag`): `19h` = owner's note (`eta`, `arrival_times`), `~19–20h` =
  the guest's own time on Booking (`eta_bk`), dashed `+ giờ đến` = unknown (unplaced guests + today's arrivals, 3-day view).
  Colour (`etaLv`, owner: "phải làm cho chú ý hơn"): dark · amber from 3 h before · red from 1 h before and past the time; "còn 2h30" /
  "quá giờ" beside it, refreshed every minute. No extra box / list of arrivals (owner: "không cần thêm cái khung").
- Tap the chip (or "⏰ Giờ khách đến" in the guest card) → `M.eta` sheet: a tap on 7h … 2h saves (`M.etaSet`), "Giờ lẻ" for 21:30,
  "✕ Xoá giờ" on top beside "Đang ghi: 19h" (owner: it was below the fold) = POST `clear`. `S.etaW`:
  the tap wins over a 45-s reload already on its way (the deleted time came back). All rooms of one reservation (`<id>-2`) get the time. Guests without a room / apartment are sorted by time.
- `eta_bk`: parser `arrival_window` ("Approximate arrival time" / "Thời gian đến dự kiến"), saved at every parsed page in
  `booking_eta_bk` (p15). Only some guests give one (4 of 22 on Dec 31). It never counts as "đã trả lời".
- 🔔 **Zalo before the guest arrives** (p28 `eta_remind`, every minute from `zbot_tick`, booking bot): one message per reservation 60 min
  before (name, people, apartment · room, phone, money not paid); no apartment / room chosen → 2 h before with ⚠️ CHƯA XẾP PHÒNG, then
  again at 60 min once it is chosen. Owner's note first, else the start of `eta_bk`. Sent once per time (`moi_settings` `eta_told:<id>`);
  a changed time is told again; confirmed / Báo hủy / no-show / ☀ day use = nothing. Test `test_zalo_before_the_guest_arrives`.
- /may-tinh: the time on the bar + a select in the guest drawer (`D.etaSet`). Tests `test_arrival_time_*`.
