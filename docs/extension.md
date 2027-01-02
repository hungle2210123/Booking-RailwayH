# Chrome extension + Booking data — partner bookings, AI reply, screenshots, cancellations, multi-room, phone

Detail notes moved out of CLAUDE.md (Oct 25) — read when working on this area. Find code with docs/CODEMAP.md.

### **🤝 Partner bookings (`bookings.via_partner`)**
Reservations with the "Đối tác Booking.com" box were made through a partner company: the phone on the page is the
partner's (`+<guest country> 203 5640 799` — same last 9 digits for every guest). Extension detects the box and posts
`partner: true` → server sets `via_partner = TRUE` and never stores that number (`_ensure_partner_column()`).
Server also rejects a phone whose last 9 digits (`_phone_tail`) are on another guest, or that is a slice of the
booking number. Calendar shows "🤝 Đối tác"; /messages lists them separately.
A number the owner types in for a partner booking (the guest sent it in the Booking chat) is the guest's own:
`_real_guest_phone(phone, partner)` keeps any number whose last 9 digits are not in `PARTNER_PHONE_TAILS`
({'035640799'}) → shown and usable on /messages (normal list, "🤝 qua đối tác, số khách gửi"), in the send sheet and on
the calendar chips. Saving never drops a typed number (the extension only clears a stored number equal to the partner's). Extension "💬 Điền tin" types a chosen
template into Booking's own chat box (`POST /api/ext/auto_messages`; partner → `AUTO_MSG_PARTNER_NAME`); the owner
presses Gửi — never auto-sent.
Chinese guests (country code cn/hk/mo/tw after the name or on its own line under it, `_is_chinese_guest`) get
`AUTO_MSG_ZH_NAME` 'Xin WeChat + giờ đến (中文)' (template 216, owner WeChat ID Itr_ong1022 / +84 365 773 410) as the
preselected message — even when booked via a partner. Also pinned as 🇨🇳 WeChat in ⚡ Tin nhanh.
💬 Điền tin (Booking chat) only shows the 3 "ask for a number + arrival time" messages (owner: with a number we message
directly): 'Xin số WhatsApp + giờ đến (EN)' (217), 'Xin số Zalo/WhatsApp + giờ đến (VI)' (214), 'Xin WeChat + giờ đến (中文)'
(216) — names start with `ASK_PREFIX` 'Xin '. Preselected: cn/hk/mo/tw → WeChat, vn → VI, everyone else → EN.
'Hỏi giờ đến (EN/VI)' (213/215) stay for the calendar's WhatsApp/Zalo chips and the /messages 🕐 step; `_auto_msg_for`
never picks an 'Xin …' message.

### **🤖 Trả lời AI in Booking's chat (ext 1.18, `POST /api/ext/ai_reply`)**
Extension button "🤖 Trả lời AI" (shown whenever Booking's message box is on the page — inbox or reservation page):
reads ONLY the conversation column already on screen (`chatThread()`: ancestors of the box narrower than 75% of the
window) + the booking number on the page (`pageBookingNumber()`), server adds what the web knows (`_ai_guest_context`:
dates, nights, room, placed apartment + address, money left, the journey confirm/welcome/luggage/payment templates of
that apartment — never the check-in guide: door codes / Wi-Fi stay out) and asks Gemini (`_gemini_json`, REST,
`GEMINI_MODEL` default 'gemini-3.8-flash' — 1.5/2.5 refuse new keys; free tier = few requests/minute per model, so a 429
falls through `GEMINI_FALLBACK_MODELS` (3.7-flash, 3.5-flash, 3.5-flash-lite, 3.1-flash-lite); every key is tried (`_gemini_keys`); key env GEMINI_API_KEY or GOOGLE_API_KEY, the
owner put it in Railway as GOOGLE_API_KEY on Oct 20). Returns {en, vi}: editable English text + Vietnamese meaning.
"🗣️ Ý của bạn": type or 🎤 speak Vietnamese (Chrome webkitSpeechRecognition vi-VN, mic permission on admin.booking.com)
→ "🇬🇧 Viết thành tiếng Anh" (mode 'translate': keeps the owner's meaning). "✍️ Điền vào khung chat" only types it into
Booking's box (same `putInChat` as 💬 Điền tin) — the owner presses Gửi; nothing is ever sent automatically.
The old Gemini routes (image extraction etc.) still use the dead 'gemini-1.5-flash' via the genai SDK.

### **📸 Booking.com screenshot for guests (`booking_screenshots` table)**
Extension captures the reservation box + room block (`chrome.tabs.captureVisibleTab`; needs `activeTab`, so it is
started from the toolbar popup, the right-click menu or Alt+Shift+S — an in-page button cannot capture). Saves
`full_img` (owner) and `guest_img` (commission / IATA / internal note / Booking notices / partner box HIDDEN on the page
for a 2nd picture since 1.71, plus painted white)
via `POST /api/ext/booking/screenshot`; served by `GET /api/booking_screenshot/<bid>?v=guest|full`.
**Dec 7 (Doanh Ly 6939686583, "lại xảy ra lỗi không lấy được ảnh đặt phòng"):** the picture WAS saved (07:01:26, 2 s after
the guest row) but the phone had asked in between → 404 → the card hid it for good ("Tải lại" reloads data, not pictures).
`/api/moi/data` rows now carry `shot` (p15 `moi_shot_times`, seconds of updated_at; split parts use their stay's) and /moi +
/may-tinh draw the picture only when it exists, with `&s=<shot>` in the address (new picture = new address); `shotErr`
retries a failed load 3× (2/6/15 s) then says "Ảnh chưa tải được"; no picture = "Chưa có ảnh đặt phòng" (never a hidden box).
`static/js/booking_card.js` (`HotelCard.open`) shows the guest version and shares it via the phone share sheet
(wa.me cannot carry images); falls back to a drawn confirmation card when no screenshot exists.
Auto mode is ALWAYS ON (owner decision, Oct 2026): `<all_urls>` is a required host permission so the capture can run
without activeTab — after the phone is saved (`auto-shot` message → `shoot(tab, true)`); checks the tab is still
active, restores scroll. No on/off toggle in the popup (only a status line).
Captures ONLY right after the owner clicked Booking's "Hiển thị số điện thoại" on that page (`revealAt`, 20 s) and the
number showed (`shotAfterReveal`, once per page, skipped if the tab is hidden / not focused) — never on page open or
tab switch (ext 1.17, owner: background-tab captures came out wrong). A number already on the page is still saved. If the booking is not
on the web yet, `/api/ext/booking/phone` adds it from the same page (`_create_from_page`, status `created`).
The owner's bracket note in the room title ("(Ban Công Hàng Bạc)") is NOT covered in the picture any more (ext 1.15,
owner: needed to recognise the room); /messages cards show the FULL picture (zoom opens it, toggle to the guest one).
`_room_label()` still strips the note from message text (`keep_note=True` on owner screens). Sending on phones = 2 steps: text via wa.me/Zalo/SMS, then 📷 (`HotelCard.quickShare`) shares the prefetched
image (`HotelCard.prefetch` on step 1) — share must run inside the tap, so it is fetched ahead.
Room names shown to guests go through `_room_label()` / `looks_like_room()` (a Booking notice was once stored as a room).

### **🚫 "Đã hủy trên Booking" = Báo hủy, never hidden (ext 1.18.2, owner Oct 20)**
A reservation the extension sees as cancelled (detail page tick "Khách đã HỦY trên Booking.com" or the list page status)
sets `checkin_status = 'cancelling'` (the calendar's "Báo hủy", undo / confirm there) in `_ext_diff` — it no longer sets
`booking_status = 'cancelled'`, which hid the guest from /messages and the calendar with no way back (Sandrine Cadiou
6879991448 was ticked by mistake and restored, history 'owner_restore'). New bookings already cancelled are still skipped.

### **🛏️ Several rooms in one reservation = one booking per room (ext 1.19, owner Oct 21)**
`room_blocks()` (core/booking_page_parser.py) reads every room box of the detail page: title (number box "1 " and the
"Hủy bởi khách" badge stripped), price, dates, `cancelled`; rate-plan lines ("Standard Rate … Genius 15%") are never rooms
(`_is_rate_line`, also in `_room_block`). 2+ rooms → `parsed['rooms']`; the panel lists them and sends them on save.
`_ext_save_one` → `_ext_save_rooms`: room 1 keeps the reservation number, the next rooms get `<id>-2`, `<id>-3`
(`_room_ids`, page order → stable when a room is cancelled later); each its own listing / price / dates; a cancelled room
→ Báo hủy (a new cancelled extra room is not added; a new cancelled room 1 is created then Báo hủy, so the number stays);
rooms 2+ take room 1's guest_id (phone / e-mail). Once `<id>-2` exists, a save without room boxes (list row, phone,
photo) no longer writes the whole reservation's room names / total onto room 1; a whole-reservation cancellation
reaches every room. Fixed: Tien Pham 6180825357 (Queen = Báo hủy, Deluxe = 6180825357-2); Tien Nguyen 6129929264 listing
(rate line removed).

### **📞 Chrome extension — phone handling**
`POST /api/ext/booking/phone`: when the owner clicks Booking's own "Hiển thị số điện thoại", the extension reads the
number ONLY from the guest block (next to `@guest.booking.com` / the reveal button) and saves it to the booking;
duplicate-guard rejects a number already on another guest. **Auto-click (ext 1.22, owner decision 17/11/2026, owner accepts
the account risk):** `autoRevealTry` (MutationObserver) clicks the reveal ONCE per `res_id` on an opened booking, after a
random 1–2 s; the `el.click()` goes through the normal click listener → `checkPhone` + `shotAfterReveal`. Since 1.23 (owner:
"tự động hoàn toàn") ALSO on each guest of "▶ Mở từng khách" incl. the 7:00 run — `runStep` calls `autoRevealTry` and
waits until the number + picture are saved (`phoneSaved` / `shotSavedFor`, 1.23.3; max 12 s) before the next guest.
`guestLinks` takes only links of the SAME list as the first one (`listOf`, 1.23.2 — hidden "Khách đi" tab was counted).
**Group overview → every property with arrivals (1.25, owner 17/11/2026):** after sign-in the owner's account lands on the
group page (table "ID | Chỗ nghỉ | … | Đến trong 48 giờ tới …"). `groupTable` finds it by that header, `groupProps` reads
each row (ID, name, arrivals count, the row's `hotel_id=` link; no link → builds `extranet_ng/manage/home.html?hotel_id=`),
`groupPick` keeps rows with count > 0 (column unreadable → all). Queue in sessionStorage `hp_group_queue`; `groupStep` on
each property home waits ≤ 21 s for the "Khách đến" links → `startRun` (marks `started`); `finishRun` adds the result to the
group totals and returns to the property home → `groupStep` moves to the next property → back to the overview →
`showGroupDone` summary toast. 7:00 run starts it by itself (`autoMorning`); by hand: button "▶ Các căn có khách đến (n)"
on the overview; ⏹ stops the whole chain. `guestLinks` returns [] on the overview (property IDs look like booking numbers).
Tested on a mock overview (3 properties, one with 0 → skipped).
**1.27 fixes (owner 17/11/2026: "lấy khách đến rất lâu, vào cả căn không có khách, cả căn đóng"):** counts are read by
POSITION (`numUnder`: the leaf number in the row horizontally under the "Đến trong 48 giờ tới" header) — cell index gave
nothing on the real page; overview re-read 2.5 s later (counts load after rows); `groupPick` = count > 0, or count
unknown AND not closed ("Đóng / Không thể đặt phòng"); a toast shows "Vào: … · Bỏ qua: …" before leaving. On each
property home only TODAY's arrivals: `arrivalsToday()` = links inside the "Khách đến" tab's panel of the "Đặt phòng ·
Hôm nay" box (aria-controls, else the card with "Xem tất cả đặt phòng"); badge "Khách đến 0" → next property at once
(48 h count can be a guest arriving tomorrow). `guestLinks` uses it too on a home page (the old code took links from
another box → opened a guest arriving 21/10). Mock (scratch) had: closed row, 0 rows, tomorrow-only property,
late-loading counts, an "Đặt phòng mới nhất" list and a hidden "Khách đi" panel — all handled. Re-login = Tampermonkey script `tools/tu-dong-dang-nhap/`;
background.js now waits 2 more minutes for it before the Zalo "Booking đã đăng xuất" message.
**👥 Two Booking accounts (1.31, owner 17/11/2026):** one Chrome profile per Booking account (an extranet session is
one account per profile). Popup "Tài khoản Booking của hồ sơ Chrome này": `hpAccount` (name) + `hpMorningAt` (run time) in
chrome.storage.LOCAL (per profile) → background `morningTime` / `scheduleMorning`; the name is sent as `account` with
/api/ext/morning, /api/ext/login_code (ask), /api/ext/login_needed and shown as "[name]" in the Zalo messages.
Different times (07:00 / 07:30) keep the two runs — and their SMS-code questions — apart.
**🖥 Morning report on Zalo (1.30, owner 17/11/2026 "7 giờ sáng làm sao tôi biết máy đã mở chưa"):** content.js
`startGroup` (auto) → POST `/api/ext/morning` {stage:'start', go, skip} and `stopGroup` (auto) → {stage:'done', ok, total,
bad}; no arrivals → 'start' with a note. p17 `ext_morning` → `mail_notify` (booking bot) + moi_settings `morning_status`.
p15 `zbot_tick` 7:20–7:59 VN → p17 `morning_watch`: no 'start' today → ONE warning (claim key `morning_warned`)
"Máy tính chưa chạy sáng nay". **Short messages (owner 17/11 "quá nhiều thông tin"):** ONE message per account, at the
end only — `✅ <account> · 7:05 / Đã lưu đủ N khách`, `⚠️ … Đã lưu x/y + Cần xem tay: <bid>`, `☑️ … Hôm nay không có
khách đến`; 'start' with `go` is silent (kept in `morning_status.open`); a run open ≥ 30 min → ONE "chạy chưa xong"
warning (claim key `morning_hang_warned`). No account name → "Booking". Test: `test_morning_report_and_watch`.
**Rename fix (Nov 17, 5938586704):** `_rename_booking` drops the provisional row of booking_screenshots / journey_log when
the real number already has one (duplicate key made the whole save fail). Test: `test_rename_keeps_real_numbers_picture`.
**🔄 Self-reload (1.29):** background.js alarm `hp-selfupdate` (5 min) fetches its own manifest.json from disk; new version
→ `chrome.runtime.reload()` unless `hpAutoRunUntil` is active or `hpRunBusy` (set by runStep / groupStep) < 3 min old.
Files on disk change by git (main PC) or by the hourly "HotelPro Cap Nhat" task (other PCs, see CLAUDE.md "Bộ công cụ").
**🔐 Verification code via Zalo (1.28, owner 17/11/2026):** `chrome_extension/verify.js` (content script on
`*.booking.com`, on admin.booking.com only for sign-in/verif URLs). Page "Yêu cầu xác minh bổ sung" → clicks
"Nhắn tin cho tôi" (never "Gọi cho tôi"; at most once per 3 min, `hpSmsAt`) → code box appears → POST
`/api/ext/login_code` {action:'ask', nonce (random 32 hex)} → p17 `ext_login_code` stores moi_settings
`booking_login_code` {nonce, asked_at, code} and `mail_notify` asks the owner (booking bot; cleaning bot owners if it is
not set up) → the owner answers the 6 digits in Zalo → `zbot2_hook` / `zbot_hook` (owner role) → `login_code_take`
keeps it (not logged) → verify.js polls 'get' every 4 s with the SAME nonce, gets it ONCE (row deleted), types it
(never over a code the owner typed), clicks "Gửi". Valid 10 min (`LOGIN_CODE_TTL`). background.js: the 2-min
"still signed out" Zalo alert is now an alarm (`hp-signout`) and is skipped while a code was asked < 10 min ago
(`hpCodeAskAt`). Test: tests/test_flows.py `test_login_code_relay`; mock page tested (SMS click → ask → fill → submit).
**⛔ Sign-in made safe (1.97 + sign-in script 3.0, owner Jan 2 2027: the account got locked, "đảm bảo không bao giờ xảy ra nữa"):**
Before: the script pressed the password 4 times per 5 min without end, per profile; the extension reopened Booking up to 4× a day on
top; the two profiles had swapped accounts. Now verify.js reads "wrong password" (45 s on the page) / "account is locked" → background
`loginBad` → `hpLoginStop` (24 h or until an extranet page with `ses=` loads) → `loginRetry` stays still. `/api/ext/login_needed`
{pid, hotels, why: out | wrong | locked | in} (p02 `LOGIN_SAY`, `login_acc_name`, `ext_login_<pid8>`): names the apartments, same thing
once per 3 h, 'in' = one ✅ line. Code page: "code from your authenticator or Pulse app" → "Try another way" → "Use phone number" →
"Text me" (25 s first when the owner is on the page; back on the same page within 3 min → the bot asks for the Pulse code instead,
`kind: 'app'`); button "Submit and sign in"; a refused code is asked again once; 5 SMS a day at most; two profiles at once → `hold` /
`{busy}`, one question at a time. `hpMfaAt` < 6 h → no cookie clearing (it makes the PC a stranger → code again).
Tests: tests/login_check.js, `test_login_code_relay`, `test_login_needed_says_it_once`; mock pages of the 5 screens were run by hand.
**Signed out at 7:00 (1.24):** background.js `checkSignedOut` (25 s after opening) sees the sign-in page → POST
`/api/ext/login_needed` → Zalo bot tells the owner(s) (`_staff_tell_owners`); `hpWaitLogin` (8 h) → the first
admin.booking.com page that loads after the owner signs in starts the run. The extension NEVER types the password. Never on partner bookings (`isPartnerBooking`). Popup switch
`hpAutoReveal` (chrome.storage.sync, default on). Never calls Booking APIs, never scrapes. Extension also imports the reservation list/detail
(new/changed/cancelled, multi-room ⚠️, new-listing 🆕). Current ext version: see `chrome_extension/manifest.json`.



## Download from the web (owner, Oct 30)
`GET /extension.zip` zips `chrome_extension/` at request time (Dockerfile now COPYs `chrome_extension/`), named
`hotel_pro_tien_ich_<version>.zip`; `GET /api/extension/info` = manifest version. /may-tinh sidebar "Tải tiện ích Chrome"
opens the steps (unzip → chrome://extensions → Developer mode → Load unpacked; update = unzip over the old folder → ↻).
No secrets in the folder (the token field is empty by default). Test `test_extension_download`.

## 1.36 (owner 18/11/2026) — new guests of the day + Booking sign-out loop
- **📥 Khách đặt trong ngày:** Booking mail → p17 `mail_hook` → `mail_alerts` (kind last/new, day = today). background.js
  alarm `hp-pending` (every 1 min, only after today's morning run, no run busy) → POST `/api/ext/pending` {hotels: hpHotels,
  take} → today's new guests of THIS profile's properties (`booking_properties` name → hotel_id; `fetch_tries` < 3; not
  cancelled; no phone yet). Opens GROUP_URL in a background tab (hpFetch); content.js `fetchJob` builds
  `booking.html?hotel_id&res_id&ses` and runs the normal run (save + reveal phone); `/api/ext/booking/save` → `mail_fetched`;
  back on the first page → `{action:'report'}` = ONE Zalo line ("✅ acc · khách mới / name · có SĐT") and the tab closes.
  `hpHotels` is learned from every admin page with a hotel_id + the overview (`learnHotels`, never 403 pages).
  No extra PC wake-ups (owner: "Zalo tự báo mà") — works while the PC is awake with Chrome open.
- **🔑 Sign-out during a run (Nov 18 incident: this profile's cookies went bad, every reservation → `?logout=1`):**
  `runStep` on a non-reservation page (Tampermonkey signed in again → overview) → same guest again with the new `ses`
  (`withSes`); same guest twice → skipped; 3 times in a run → `logoutLoop` → background `logoutLoop` (once a day,
  `hpCookieReset`) clears booking.com cookies/storage of this profile (`browsingData`, = the manual fix) after 30 s, then
  re-runs the morning chain (or the 1-min check re-opens new guests). The stop note goes into the Zalo report.
- **1.37 Chrome always running (owner 18/11/2026, desktop PC on 24/7):** manifest `background` permission (Chrome keeps the
  profile alive with no window), `openTab()` opens a minimized window when none exists. Task "HotelPro Giu Chrome"
  (`mo-may-buoi-sang.ps1 -GiuChrome`, registered by `-CaiDat`: at sign-in + every 15 min) runs
  `chrome --profile-directory=X --no-startup-window` per profile — tested: no new window when Chrome already runs.
- **1.38 morning watchdog (Nov 19: no run).** Booking2 had no window at 7:00 → `openTab` gave no tab but the day was marked
  done; at 7:10 the new-guest check used the session and only that guest was saved. Now: `openTab` tries tabs.create →
  minimized window → normal window; content.js sets `hpMorningGo`=today when the morning really begins (auto group run /
  no-guest result); `pendingCheck` (every min) re-runs `morningRun(true)` while it is unset, 3 tries (`hpMorningTry`), until
  morning time + 4 h, BEFORE new-guest fetches. Same morning in profile Lộc: Booking signed out overnight and the
  Tampermonkey script did not fill the sign-in page in the background tab (cause unknown) → waited for the owner.
- 1.42 (owner, Nov 19: two new guests saved WITHOUT phone at 16:09/16:13, Zalo "chưa thấy SĐT", nothing visible on the PC):
  the fetch tab runs hidden (1.37) — Booking may not draw the revealed number there. Now a fetch saved without a phone is
  NOT reported: `/api/ext/pending` report clears `fetched_at`, `_pending_rows` retries it 10 min × tries later (3 tries),
  `items[].retry` → background opens a VISIBLE focused window. Zalo only when the phone is there or after the 3rd try.
- 1.43 (owner, Nov 19: "profile mới không hiển thị được số điện thoại — chỉ profile cũ"): each Chrome profile sends its
  own id (`hpPid`, background.js) to `/api/ext/pending`; a guest saved WITHOUT a phone is offered at once to ANOTHER
  profile OF THE SAME BOOKING ACCOUNT (hotel in its hpHotels — owner: Thọ Nhuộm is a separate account, a profile never switches accounts), the same profile only 30 min later
  (`_pending_rows` p17, columns `fetch_pids`, `fetch_at`). Copying Booking cookies between profiles = refused (login).
- 1.44 (owner, Nov 19: swapped accounts — profile NgoTri ("Profile 27") = the 3 apartments, profile Lộc ("Default") = Thọ
  Nhuộm; both profiles were used long with those accounts, so Booking shows phones): `hpHotels` is cleared once
  (`hpHotelsReset`) and relearnt; the group overview REPLACES the list (`hotels` message `full`). Tampermonkey credentials
  + popup "Tên tài khoản" are per profile — the owner changes them.
- 1.45 (owner, Nov 20: guest booked 9:01, fetched 9:03 → "Chưa lấy được … Thiếu: ngày nhận, ngày trả, giá, loại phòng"):
  the booking number shows before the rest of the reservation is drawn → `runStep` parses again every 1.5 s (≤ 15 s) until
  both dates are there. Server: a `bad` item of a new guest is retried silently (same profile 10 min later, was 30);
  Zalo "Chưa lấy được … đã thử 3 lần" only after the 3rd try.
- 1.46 (owner, Nov 21): "💬 Hỏi thăm khách" ONLY sends booking numbers (`/api/ext/out_list`) — it used to save new +
  changed rows from Booking's list and overwrote prices/dates/room names of ~40 guests. A new guest of the day is done
  only with phone AND booking picture (`_pending_query`); saved-but-incomplete → fetched again (≤ 3) even without the
  run's report. `add_new_booking`: the same Booking number saved twice at once → no `PHOTO_` twin.
- 1.47 (owner, Nov 21: Krizza Ceniza 6923930862 saved twice in the same millisecond → `PHOTO_2F7624C3` twin, no picture):
  run / group / fetch state lives in sessionStorage, and a tab opened FROM the run tab gets a copy → two tabs ran the same
  run. Each tab now keeps its own id (`hp_tab`, background `tab-id`); a tab holding another tab's id drops the copied state.

### 1.48 (Nov 22 2026) — pictures without the screen (`domshot.js`)
Owner: "cần giữ hiển thị màn hình Chrome, cần hiển thị khách đó thì mới chụp được". `chrome.tabs.captureVisibleTab` only
sees the tab ON the screen (tab behind another, minimized window, locked PC at 7:00 → no picture; the pending re-fetch
filled them minutes later, or never). Now `autoShot`: tab on screen + focused → the real capture as before; otherwise, or
when it fails (not 'busy') → `domAutoShot`: `prepareShot` (same area + masks) → `window.hpDomShot(area, host)` draws the
box from the page (boxes/backgrounds/borders, every word at its Range rect with its computed font, inline SVG icons;
skips fixed/sticky bars, hidden parts, our own host, cross-origin images) → `finishShot(null)` crops/masks/saves as usual.
Not limited to the viewport (a long box is never cut). `shotAfterReveal` no longer stops on a hidden tab. `runStep`: no
picture after the wait (number did not show / capture failed) → `autoShot('run')` before the next guest (≤ 10 s).
Visual check page: `tests/mock_domshot.html` via launch.json "shot-mock" (port 8769) → run `hpDomShot` on `#card`.

### 1.85 (Dec 26 2026) — a failed picture is no longer silent
Owner: "khi hiển thị số điện thoại phải tự chụp hình luôn chứ" (a same-day guest opened 3 times: saved, no number, no
picture). `shoot` said success before `finishShot` had saved → a failure at the last step was never retried. Now the
'shot-image' message answers after the save; failure → `domAutoShot`; run step tries twice; still no number / picture →
`shotNote` → `/api/ext/shot_note` → moi_settings `ext_shot_notes` (reason, button seen / clicked, masked text).
**Real cause (owner, same day): "bấm số điện thoại là bị lock out ra"** — a bad session: the CLICK on "Hiển thị số điện
thoại" signs out, the page is gone before number + picture. Per try 2 clicks = 2 sign-ins, 3 tries = 6 → "đăng nhập quá nhiều
lần"; a one-guest run never reached the 3 bounces of `logoutLoop`. Now `revealSignedOut`: thrown out once after the click →
the guest is opened once more WITHOUT the click (picture), then `logoutLoop` at once (full clear once a day, else 6 h pause).

### 1.86 (Dec 26 2026) — 🧹 button: full clear by hand
Owner: "mỗi khi bị lỗi thì có một nút clear toàn bộ cookie all time". Popup (options.html `#clean`) + Booking's sign-in pages
(verify.js `#hp-clean`), two taps → 'clean-now' → background `cleanNow`: closes this profile's Booking tabs, `clearWeb()`
(all time, every website of the profile; the hotel web's PIN cookie and extension storage are kept), lifts the 6 h pause,
opens the overview → Tampermonkey signs in → the guest opened last (`hpLastGuest`, < 2 h) is opened again ONCE
(`hpCleanBack`). Counts as the day's automatic clear (the next loop pauses 6 h). Refused while a 🏷️ price job runs.

### 1.91–1.92 (Dec 28 2026) — the WHOLE box is in the picture, always with the room type
Owner: "không có hiện được thông tin phòng là phòng loại nào … không thiếu thông tin nào". Cause: a picture only held what fits in
the Chrome window; a long box (guest's note) or a low window lost the room box under it (most cdp pictures were cut a bit).
- background `cdpBox`: `Emulation.setDeviceMetricsOverride` (same width, height = the box, 2x pixels) → box measured again → 2
  pictures → saved → override cleared. (1.91 used `clip` + `captureBeyondViewport`: Chrome drops the scroll bar while doing it,
  the page gets 15 px wider → refused on the real page; headless Chromium hides scroll bars so the test did not see it.) `captureVisibleTab` only when the whole box fits (`prep.cut` false).
- content.js `roomsOf`: every room box (name, price, dates; as many as "Total rooms"); `roomReady` waits ≤ 8 s for it; missing / cut →
  refused and taken again; only the very last drawn try is saved without it, then `shot_note {again}` → "Lấy lại" (once in 12 h).
- `python tests/shot_place_check.py` has the long box, low window, 2 rooms, no-room cases.

### 1.88 (Dec 26 2026) — a wrong picture is never saved, always taken again
Owner (the guest picture was a 750×150 strip of the chat; "chắc chắn 100% … khi lỗi cũng phải có cách fix").
Cause: owner's + guest's pictures were BOTH cut with the position measured before the 2nd one; the page scrolled in between
(negative canvas height = 150 px). 145 pictures of 9 days looked at: 10 wrong → `booking_screenshots.method = 'bad'` (kept,
never shown, replaced by any new one).
- content.js: `spot` of the box must be the same before / after each picture (`shotStill`); booking number inside the picture;
  `shotMatch` compares the picture with the page drawn by domshot.js (≥ 0.62); `overBox` hides / refuses help bubbles;
  3 tries → drawn from the page (domshot.js now respects scroll boxes: the chat was drawn over the box) → again after 5/12/30 s
  → `shot_note {again}` → server `redo_queue` (once in 12 h).
- Server `shot_wrong`: too small / flat / two different boxes → `{wrong}`, not stored. A fetch report without picture = tried again.
- Phone: picture → "Ảnh sai? Chụp lại từ Booking"; no picture → "Lấy ảnh" (`Journey.reshot` → `/api/moi/redo`, follows `pic_at`).
- English partner text "via a company partnering with Booking.com" = partner only when the number shown is the partner's.
- Also: "14 - 15 Tháng 12" (search-box dates) had become the NAME of property 17144562 → `is_date_line`.
Check: `python tests/shot_place_check.py` (real picture code, throwaway Chromium). Not tried on the real Booking page by hand.

### 1.87 (Dec 26 2026) — 🧹 from the phone
Owner: "bấm trên app". Card Lấy khách (/moi Hôm nay + /may-tinh) → `static/js/clean.js` sheet, one row per Chrome profile (named by its
apartments), two taps → `POST /api/moi/clean` → `cleanTick` (every 30 s, also signed out / paused) → `cleanNow(id)` → report done → in
(signed in again). p17: `ext_seen_<pid8>`, `ext_clean_<pid8>`; handed out once, ≤ 10 min after the tap. 'done' ends `ext_pause_until` and
gives today's guests with 3 used tries ONE more. PC on + Chrome open needed.

### 1.49 (Nov 22 2026) — REAL pictures without the screen (permission "debugger")
Owner: "tôi vẫn tin vào hình ảnh hơn" (wants real pixels, not the 1.48 drawing). background `shoot`: (1) tab in front of
the focused window → captureVisibleTab ('screen'); (2) else `cdpShot` = chrome.debugger attach → `Page.captureScreenshot`
→ detach ('cdp') — Chrome renders the tab itself: works when the window is not focused, behind other apps, off-screen
(= occluded, like a locked PC); (3) still nothing (window MINIMIZED, or a tab behind another tab) → window state normal
WITHOUT focus / tab to front for 0.6 s → cdpShot ('cdp-front') → everything put back; (4) last resort content.js
`domAutoShot` (1.48 drawing, 'dom'). Experiments Nov 22, Chrome 157, throwaway profile (scratchpad exp/): CDP capture
ok 3/3 for: front tab of an unfocused/covered/off-screen window, restored-unfocused minimized window, a tab brought to
front; FAILS (timeout) for a minimized window; flaky for a never-shown background tab. Extensions cannot put a window
off-screen ("Bounds must be at least 50% within visible screen space"; Browser.setWindowBounds not allowed via
chrome.debugger). So `openTab` (morning run / new guests / cookie reset) now opens its OWN normal window without focus
(was a background tab / minimized window). Server: `booking_screenshots.method`; a 'dom' picture never replaces a real
one; a guest whose only picture is 'dom' is fetched again by /api/ext/pending (≤ 3 tries).

### 1.50 (Nov 22 2026) — self-update really works (1.48 + 1.49 never loaded)
Owner noon Nov 22: "rất nhiều hình ảnh vẫn không thể lấy được". Cause: both profiles still ran **1.47** (Secure
Preferences `service_worker_registration_info.version`; last load = Chrome start 0:17). `chrome.alarms.create(name,
{periodInMinutes})` at the top of background.js runs at EVERY service-worker wake and RESTARTS that alarm; the worker
sleeps after ~30 s and 'hp-pending' wakes it each minute → the 5-minute 'hp-selfupdate' never fired (proved in a
throwaway Chrome: a 3-min alarm created that way fired 0 times in 8 min). Since 1.29 updates only arrived when Chrome
restarted. Fix: `ensureAlarm` (create only when missing) + `selfUpdate()` before every 1-minute `pendingCheck`; no reload
while a run / new-guest fetch is open. Tested in a throwaway Chrome with developer mode ON (like the owner's; OFF →
Chrome disables a reloaded unpacked extension, `unsupportedDeveloperExtension`): disk 1.50.0 → 1.50.1 loaded within
1 min, alarms keep running; adding the "debugger" permission on reload keeps the extension ENABLED. The extension now
sends `ver` with /api/ext/pending → moi_settings `ext_versions` {pid: {ver, acc, at}} shows what each profile runs.
An old version (≤ 1.49) can only pick this up by a Chrome restart or the reload button in chrome://extensions.

### 1.51 (Nov 22 2026) — opening the options page reloads a stale background
After a Chrome restart (12:31) the owner's profiles had the 1.50 manifest (permission "debugger" active) but Chrome kept
running the CACHED 1.47 background script (`Service Worker/ScriptCache` had no 1.49/1.50 code; prefs
`service_worker_registration_info` 1.47) — a restart is NOT enough, only a reload replaces it. Fix: background answers
`{type:'bg-ver'}` with `BG_VER` written in the script (test: equals manifest version); options.js (always served from
disk) compares it with the disk manifest → different / no answer → `chrome.runtime.reload()` once per version.
Tested (throwaway Chrome, dev mode on): 1.47 running + 1.51 files on disk → open options.html → 5 s later 1.51 ENABLED.
To push an update onto a stuck profile: `chrome --profile-directory="<p>" chrome-extension://gfhdcjniielimcbiiblplndioapghjik/options.html`.

### 1.52 (Nov 22 2026) — number already on the page (no "Hiển thị số" button) is read
Sanka Silva 6437146610 (booked 31/5, arriving today): Booking showed the US number directly, no button → no
click → only the 2.5 s / 6 s reads after load, both before the page (unfocused run window) was drawn → saved without a
phone although the picture shows it. Now `phoneWatch()` reads every 1.5 s for 40 s after a reservation opens (stops
once saved), and a run waits up to 10 s for the number when there is no button.

### Guest-message mail also triggers the fetch (Nov 22 2026, server only)
Sanka Silva 6437146610 (arriving today) was never saved: Gmail sent the app only the guest's message mail
("Chúng tôi nhận được tin nhắn này từ …", 10:09), no "Đặt phòng mới" mail (not among the last 40 subjects in
`mail_recent`). `_pending_query` now also takes `kind='msg'` rows (they carry booking number, listing and check-in
day) → the 1-min pending check opens + saves the guest like a new booking. Test: test_flows `test_pending_new_guests`.

### Room "photo" (Nov 23, 2026)
Morning runs on the English Booking page saved 7 guests with the room name "photo" (the room picture's label was read
as the room) → calendar "chưa rõ loại". Fix: `looks_like_room` rejects picture words (`_PICTURE_WORD`), so the room box
title is read (`_room_block`, then `_room_title_line`: a short line naming a room kind, with the owner's note in
brackets or the price / dates right after it — "Deluxe King Studio"). The save also drops such a name
(`_ext_listing_text`), so it never overwrites a real one. Also fixed: `_RATE_LINE` and the VND column check held
backspace bytes instead of `\b` (a broken edit), so "rate" / "deal" lines were not recognised. The 7 bookings were set
from their saved Booking pictures. Test: `test_room_picture_label_is_not_a_room`.

### 1.53 (Nov 24 2026) — Booking blocks reservation pages → pause, no sign-in/out loop
Chrome history (Profile 27): until 07:00:09 reservations opened fine; from 07:00:23 EVERY `booking.html?res_id=…` →
`/?logout=1` in the same second (server-side, before any script), even right after a fresh sign-in and after the owner
cleared all booking.com cookies; overview / home / calendar pages kept working. So it is Booking's own block on
reservation details for this account / PC (likely after many automatic reservation opens + phone reveals), not cookies.
The 10-min new-guest retries signed in and out all day (11:29, 11:42, 11:55, 20:41, 21:07 …). Now `logoutLoop` the 2nd
time in a day sets `hpBlockUntil` = +6 h: `pendingCheck` and `morningRun` do nothing until then (then one try; another
loop → 6 h more). Zalo/report note "⛔ … TẠM DỪNG tự mở khách 6 tiếng".

### 1.54 (Nov 25 2026) — the sign-out fix clears the WHOLE profile's web data
Profile NgoTri stayed signed out on every reservation page even with all other extensions off and booking.com's
cookies cleared; clearing ALL browsing data (all time) fixed it (owner: "cứ xóa toàn bộ cookie là tốt nhất").
`cookieReset` now runs `browsingData.remove({since: 0, originTypes: {unprotectedWeb: true}})` (cookies, storage,
cache, service workers …) — extensions keep their storage (Tampermonkey's saved account). Still once a day; the 2nd
loop pauses automatic opening 6 h (1.53).

### 1.55–1.56 (Nov 25 2026) — 📅 Lấy cả tháng (the whole month's list, not only today's arrivals)
Owner: "lấy khách ở phần Đặt phòng … Nhận phòng, từ ngày hiện tại đến cuối tháng, tình trạng OK, lấy toàn bộ" (the app had
only 6 future guests). Booking's reservation LIST (`search_reservations.html?date_type=arrival&date_from&date_to&
reservation_status=ok`) is read page by page ("Tiếp theo", 50 a page; `readAllPages`, `nextPageBtn`) — no reservation
opened, no phone revealed. `/api/ext/month_sync` (p17) ADDS only guests the web lacks (`_ext_save_one` on list rows);
existing guests are never changed (list rows overwrote ~40 guests on Nov 21); rows outside the date range are ignored;
"gone" = guests of that property in the app not OK on the list — reported only, and only when every page was read and the
page applied the date filter. `/api/ext/month_report` → one Zalo line (new guests · gone) when something changed.
- Auto: background `monthCheck` in `pendingCheck` after the morning run, once a day (`hpMonthDay`, 3 tries, 15 min each):
  opens GROUP_URL → content `monthJob`: first the group overview → `month-hotels` keeps only properties NOT "Đóng /
  Không thể đặt phòng" (owner: "đang lấy lịch của những căn hộ đã đóng cửa"; `hpClosed` remembered; one-property
  accounts have no overview → kept) → each property's list → `month-step` → next → `finishMonth` → `month-done` closes.
  Range `monthRange()`: today → end of month (end of NEXT month when < 7 days are left).
- Manual: button "📅 Lưu cả danh sách vào lịch" on any reservation list (own button, next to 💬 Hỏi thăm).
- Calendar: guests with no phone (not partner, not arrived) = 📋 "Mới lấy từ danh sách (chưa SĐT)" — dotted grey bar on
  /moi and /may-tinh (legend + count); the morning run opens them on their arrival day. /may-tinh Lịch has 30 ngày;
  /moi loads 45 days ahead (`?ahead=45`) and pages up to day 45.
- 1.57 (owner Nov 26: "đừng lấy tất cả khách tới cuối tháng … xếp sai rất nhiều … chỉ lấy khách 1 tới 2 ngày"): the daily
  list job (`monthRange`) reads arrivals TODAY + TOMORROW only (was: to the end of the month). The 57 guests already taken
  for 29/11–31/12 were kept (owner chose "Giữ lại"). Manual "📅 Lưu cả danh sách vào lịch" still saves whatever range is shown.

- **1.89 (owner Dec 27: "căn hộ đã đóng nhưng vẫn còn khách … cũng phải check lại lượng khách tới"):** the Nov 25 rule above is
  REVERSED: closed properties are read too (open first, then closed), in the daily list and in "Lấy khách hôm nay / ngày
  mai". `hpClosed` is gone; `DROPPED` (background.js) = properties the owner gave up. Hội Vũ was closed on 23/12 and its list
  was not read from 24/12 to 27/12. A property whose list does not open is left after 2 goes (`hp_month_go_…`).

### 1.58 (owner Nov 27) — 📩 Hỏi WhatsApp từ điện thoại
Owner: guests with no number / booked via a partner could only be asked for WhatsApp from the PC. Now /moi (guest card
phone row, 🔍 Tìm khách, Hỏi thăm list) has "📩 Hỏi WhatsApp qua Booking" (`M.askWa`) → POST `/api/moi/ask_wa` (p17) →
one row in `ext_chat_jobs` with the ready text (same 'Xin số …' message 💬 Điền tin preselects: cn → WeChat, vn → VI,
others → EN; tokens filled server-side) + hotel_id (bookings.property_name → booking_properties). A second tap while
waiting = same job; after 'sent' the phone asks before sending again. background `chatCheck` (inside pendingCheck, every
minute, BEFORE the morning-done gate) → `/api/ext/chat_jobs` {hotels} (only this profile's account) → visible window on
GROUP_URL → content `chatJob`: navigates to the reservation with `ses`, `chatBoxStrict` (placeholder/label says message,
never a note field; opens "Trò chuyện với khách" if needed), types, `chatSendBtn` clicks Booking's **Gửi** (owner asked
for it to be SENT — one guest per tap, never bulk), sent = box emptied → `/api/ext/chat_done` {ok, clicked, final}
→ Zalo line; tab closes. Not finished in 10 min → offered again (2 tries); once Gửi was clicked it is never re-sent.
Test `test_ask_whatsapp_from_phone` (Zalo stubbed).
**Dec 11 fix** (Kim Dung 6373767596, 2 rooms Thọ Nhuộm → "Chưa biết chỗ nghỉ Booking"): a rate-plan line
("Non-refundable Rate-Family Room-01, Country Rate …") was read as the listing name and OVERWROTE property 17144562's name
→ every Thọ Nhuộm guest lost its property. Now: rate lines are never a name (`_property_ok`, `_prop_bad`); the page URL's
property id is kept on the booking (`bookings.hotel_id`, `_set_property(.., hotel_id)`); names match when one is the start
of the other (`_prop_eq`: mail-cut "… 'Le", page "… UJ"); last resort = the property of the same room type
(`_hotel_by_room`); a Vietnamese name (no 'vn' tag) gets the VI message. Test `test_ask_wa_rate_line_never_a_property`.
Nov 27 (owner: "nút đấy nằm ở đâu" — a Không liên lạc được guest WITH a number had none): the button also shows on the
Nhắn khách cards (`msgCard`) and the guest card when the guest has no number, OR is Không liên lạc được, OR Không dùng WhatsApp.
Nov 27 (owner: the button's message is for guests we could not reach): `_ask_wa_text` uses its OWN templates
'Hỏi WhatsApp qua Booking (EN)' / '(VI)' (category 'Hỏi WhatsApp qua Booking', DB only — they hold the owner's WhatsApp
number + wa.me link, editable in Mẫu Câu); Chinese guests keep WeChat; 'Xin số …' only as a fallback.

**Dec 27 (ext 1.90) — 💚 Chinese guests are asked for WeChat** (owner: "khách Trung Quốc phải ưu tiên hỏi WeChat"):
`_zh_guest(name, phone, page_text)` (p03) = True / False / None (no country code — most guests without a number). True → the
button reads "Hỏi WeChat qua Booking" and sends 'Xin WeChat + giờ đến (中文)'; None → "Hỏi WhatsApp" + a small 💚 WeChat
(POST ask_wa {zh:true}, also turns a waiting job into WeChat). Just before typing, `chatJob` sends the page to
`/api/ext/chat_text`: cn/hk/mo/tw there → the WeChat text instead. Tests `test_chinese_guest_signs`, `test_ask_wechat_chinese_guest`.

**Dec 12 (ext 1.72) — 🚫 Nhắn báo hủy phút chót** (owner: "thêm một nút nữa … bấm một cái là máy tính ở nhà tự bấm gửi"):
on every Booking guest (numeric id) the /moi Nhắn khách card (beside 📩 Hỏi WhatsApp, under the phone row) and the guest
card have `M.askHuy` → confirm (name + mã) → POST `/api/moi/ask_wa` {kind:'huy'} → `ext_chat_jobs.kind='huy'` with the
Mẫu Câu template `HUY_PHUT_CHOT` 'Room Unavailable - HỦY PHÒNG PHÚT CHÓT' (`_huy_template`; any name with 'PHÚT CHÓT' as
fallback) → same PC road (types + Gửi) → Zalo "✅ Đã nhắn báo hủy phút chót qua Booking". Jobs of the 2 kinds never block
each other ("already sent" asked per kind). It does NOT mark the booking Báo hủy. Test `test_last_minute_cancel_message_from_phone`.

### 1.59 (owner Nov 28) — 💬 Chọn khách để nhắn bằng cách bấm vào khách
On a Booking reservations list, every guest the owner OPENS (click / Ctrl+click / middle click on the name or booking
number — capture-phase listeners, `pickBid`: res_id of the link, else the 10-digit number of its row) → POST
`/api/ext/out_list` {ids:[bid], add:true} → ADDED to the /moi Nhắn khách › Đã trả phòng list (click order). A new list
starts with the first click after 3 h, after a whole-table "💬 Hỏi thăm khách" list, or after "Danh sách mới" in the
note (`fresh`). Reads the page only. Test in `test_after_stay_booking_list`.
1.60 (owner Nov 28): (a) the list belongs to ONE list page (`pickPage` = this tab's id in sessionStorage + path +
hotel_id, sent as `page`): the first click on another page REPLACES the list (`fresh` in the answer → note "Danh sách
nhắn MỚI"); `at` now has seconds. (b) /moi did not show new clicks until the app was closed: `load()` (Tải lại, back to
the app, every 45 s) now also reloads the list (`M.outLoad`), the Đã trả phòng tab checks every 15 s and draws again only
when something changed (+ toast "Danh sách nhắn vừa cập nhật").

### Dec 2 — English page made guests "Báo hủy" / "vắng mặt" (server parser, no extension change)
`parse_reservation_page` status looked for cancel / no-show words ANYWHERE in the top 40 lines → the English page's
"Mark as a no-show" button and "If cancelled or modified … no fee" policy made 8 guests (Dec 1–2) Báo hủy, and
`_create_from_page` refused new guests as "vắng mặt". `page_status(lines)`: only a short status line counts (skips
buttons / policy / questions: `_STATUS_SKIP`, `_STATUS_NOISE`). Test `test_english_page_buttons_and_policy_are_not_a_cancellation`.

### 1.70 (owner Dec 6) — Booking's English "Further verification required" page at another address
Screenshot: "Further verification required · We'll text or call you with a code at: XXXXXXXX7322 · Text me · Call me ·
Try another way" — not at /mfa-phone-challenge and its title was not in the word list → verify.js did nothing, the
profile stayed signed out. verify.js now knows the pick page by its words ("text or call you") or by its two buttons
(text me + call me) whatever the address, and the verification page by "further verification / verification required".
A page WITH a code box is always the code step (its "Text me again / Call me" links never make it the pick page); the
masked phone box is never the code box (placeholder XXX too). Tests run verify.js on fake pages
(`test_verify_english_page_at_another_address`, `test_verify_code_page_is_not_taken_for_the_pick_page`).

### 1.71 (owner Dec 7) — the GUEST picture = a 2nd picture with the private parts HIDDEN (no more misplaced white boxes)
"Tại sao hoa hồng được tính vào hình ảnh gửi cho khách" (elena bosio 5747723373, sent 08:05 from the 7:00 run's cdp
picture; also Khan Azam 6191332834, a screen picture taken while the page scrolled ~240 px): the boxes were measured in
prepareShot and painted on a picture taken later → the page had moved → "Estimated commission" / "Hoa hồng ước tính" /
IATA readable, white boxes over other lines, the crop cut. Now (background `shoot`): picture 1 = owner's (full) →
`shot-guest` → content `shotHide` measures AGAIN (area, masks, `hide` = label + value leaves + their small label/value
box ≤ 90 chars / 80 px, sold-out row, partner box) and sets `visibility:hidden !important` (layout unchanged) → picture 2
= guest's (screen: 650 ms later, Chrome allows 2/s; cdp: same attach, `cdpShot(tabId, between)` → {full, guest}).
`finishShot(dataUrl, method, guestUrl)` uses picture 2 only if it differs from picture 1 and `shotSafe` (every hidden
element still on the page + hidden, no visible mask label in the area — Booking redrew a part); else it draws the guest
picture from the page (`hpDomShot`, skips hidden parts). White boxes still painted as a 2nd layer. Unhidden in finish /
error / cancel and by a 15 s timer (after it a late guest picture is refused). Visual check: `tests/mock_shot_mask.html`
(launch.json "shot-mock", runs the real code cut out of content.js; also simulates a page move + a redraw).
Stored pictures of Dec 6-9 guests checked by contact sheet: only 6191332834 leaked → its guest picture painted white
there by hand (full kept). Test `test_guest_picture_is_a_second_picture_with_private_parts_hidden`.

### Dec 23 (server + sheet only) — 🔒 Đóng hết phòng when the app is full + a tidier sheet (bkcal.js v7)
- Owner: "lịch đang full hết rồi, nhưng khách vô tình hủy thì lịch vẫn mở ra … khi app full hết rồi thì tạo cho tôi một cái
  nút … bấm được là đóng tất cả các phòng luôn, không mở phòng nào hết … phần lịch phòng khá rối … làm lại gọn hơn".
- OWNER DECISION: one confirmed tap may now queue SEVERAL close orders (every room type × each run of consecutive nights)
  — still never automatic / scheduled, still one tap the owner confirms.
- Server p24: `GET /api/moi/bkcal?full=1` → `_bkcal_full`: per live property, nights today … +45 (`BKCAL_FULL_DAYS`)
  where the app is full (placed + waiting guests ≥ rooms, the sheet's `booked` rule) and Booking as last read still sells
  (`_bkcal_sell` = bkSell) → {d, bk, free, total, queued (a close order covers it)}. Own request (~6 queries per property;
  the sheet asks it in the background after painting). `POST {close_all, hotel_id, days}` → `_bkcal_close_all`: room types
  already Đóng on all nights of a run are left; each order goes through `_bkcal_check` + `_bkcal_insert` (dedupe).
- Sheet: pills carry a red count; red card "App đã đầy — Booking vẫn còn bán" (day chips → that day, button "🔒 Đóng hết
  phòng · n ngày", the read time when old); the day panel of a full night: "🔒 Đóng hết phòng đêm này" (also when Booking's
  numbers are unknown), "✓ App đầy · Booking không còn bán" when 0. Tidier: one "↻ Đọc lại" (calendar + guests' prices),
  one-line legend, the blue "giảm giá" hints gone, "Lệnh gần đây" folded (open when one failed).
- Tests: `test_bkcal_close_all_rooms_when_app_full`, sheet check (`full` in the fake answer → card + pill count).

### Dec 19 — opening "Giá & phòng Booking" reads ALL properties (≥ 7 nights)
- Owner: "mỗi lần mà tôi bấm vào giá booking … đọc lại tất cả các trang một lần luôn … cho từng nhiều căn, chứ không phải
  mỗi lần chỉ đọc một căn, và cần phải đọc ít nhất là 7 ngày gần nhất".
- static/js/bkcal.js `open()` → POST /api/moi/bkcal {all: true} → for every non-hidden property of `_bkcal_props`: one
  'read' job (calendar) unless one is waiting or bk_cal_rooms.seen_at < 10 min old, one 'pub' job today … +BKCAL_ALL_NIGHTS−1
  (7) unless waiting or all 7 nights read < 10 min ago. Each PC profile takes its own hotels' jobs one by one; the sheet's
  6-s poll reloads numbers as jobs finish. Test `test_bkcal_open_reads_all_properties` (props monkeypatched — a test must
  never queue jobs for real properties).

### 1.84 (owner Dec 19) — 🏠 App thực tế + 💲 Khách thấy rows ON Booking's own calendar page
- Owner: "làm những cái dòng giá nhỏ … tình trạng phòng so với app thực tế … và cái giá hiển thị của khách lên cái trang
  Booking này luôn. Hai cái đối chiếu với nhau và hiển thị trực tiếp mỗi khi tôi dùng máy tính" (screenshot: the new
  list calendar of 17866134 + its public page).
- `chrome_extension/bkover.js` (content script after bkcal.js; started by bkcal.js only when the tab is NOT a job tab):
  under each room block two rows of ours (`.hp-ov`, Booking's own grid classes copied → same columns, sticky label, they
  scroll with the grid; NO data-test-id → bkcal.js never reads them; `ours()` skips `.hp-ov`):
  🏠 after net-booked-row = app free rooms of the apartment (Trống n/total · ↓ arrivals ↑ departures ⏳ unplaced, tooltip
  = guests' first names); RED "Bk bán n!" when Booking's open to_sell (all room types summed) > app free (double-booking
  risk), AMBER "Bk đóng" when app has free rooms, all room types shown ("Tất cả phòng") and Booking sells 0; past = faded.
  💲 after the last rate = guest price of the public page (`k` format 612k, struck-out "was", or −n% vs the grid's
  Standard Rate), "hết" = guests see no room (AMBER "Khách: hết" when the grid says open + to_sell > 0 → restriction),
  "—" not read; label "đọc HH:MM · ↻ đọc lại" (↻ = POST pub:true).
- `/api/ext/bkcal_view` (p24, ext auth) {hotel_id, from, to, pub?} → {apt, days {free,total,occ,arr,dep,pend,who},
  pub, pub_job}; a pub job is queued by itself when the first 14 nights are not all read or older than 6 h — at most once
  per 2 h per property (a waiting one is returned). `_bkcal_queue_pub` shared with /api/moi/bkcal {pub}.
- 1.84.1 (owner Dec 19, screenshot: "app thực tế thì hơi khó nhìn … làm đúng cái giao diện của trên web app … tách riêng
  ra, lấy 4 cái phòng … tạo thành một cái ô riêng"): the 🏠 row under each room type is GONE → ONE box `.hp-ov-box` above
  the first room type: title "🛏️ Phòng trong app · <apt>", row "Cả căn" (web app rule free = total − (placed + unplaced):
  trống n / đầy / quá n, ↓↑; red "Bk bán n!", amber "Bk đóng"), one row per app room (moi_room_names) with guest bars like
  static/js/bkcal.js r3Html (afternoon → morning, apartment colour when arrived + confirmed, tint coming, amber not
  confirmed, grey past, red outline + "trùng khách!" on overlap, "trống" in free future nights), "⏳ Chưa xếp" lanes.
  Bars are absolutely placed from our own day cells' boxes after insertion (redrawn on resize). bkcal_view now returns
  `rooms` + `guests` (same fields as the phone sheet) and days {total, occ, arr, dep, pend}.
- Refresh: on start (2.5 s), every 2 min while visible, on tab return; MutationObserver on scroll-sync (Booking redraws,
  other dates) → re-ask when the range changed, redraw only when grid / data changed (signature).
- Tests: `tests/bkover_check.js` (mock_bkcal_en.html, boxes from data-hp-r) ← `test_bkover_rows_on_real_booking_calendar`;
  `test_bkcal_view_for_rows_on_booking_page` (throwaway property 99900001).

### 1.83 (owner Dec 14 22:01, job 165 'không mở được khung "Ngày & giá"') — Booking's NEW calendar: popover on the grid
- Owner: "vẫn ko thể nào lấy đc — cần phải ultrathink để xem lại tất cả và đảm bảo ko xảy ra bất kì lỗi nào nữa".
- bk_cal_snaps: up to snap 48 (Dec 14 11:53) the sidebar had `rna-sidebar-icon-tab-MANAGE_AV` + the "Ngày & giá" panel;
  from snap 49 (17:30) on (16980252, 16496275, 16332093, 17866134) only AV_SETTINGS / ADVICE ("Tùy chọn", "Đề xuất").
- New page (snap 53 = the owner's own selection, `tests/mock_bkcal_pop.html`; snap 56 = the failure page,
  `tests/mock_bkcal_new.html`): a click / drag on a room's row opens `[data-test-id="bulk-popover"]`: room name, `rate-name`,
  `dates-range` ("15 Dec 2026 – 19 Dec 2026" / "15 tháng 12, 2026 – …"), `is-closed-input` radios OPEN / CLOSED,
  `price-input` (#bulk-price-input), `rooms-to-sell-input`, `submit-cta` (Save / Lưu), `close-cta` (Cancel); its fieldset
  is disabled while it loads. Each room has a "Bulk edit" button (`general-modal-cta`, a bigger window).
- Rate rows: the BASE rate = the row whose cells can be typed (`js-grid-input`; "Fully flexible" at 16496275); the derived
  plans (Hoàn toàn linh động, Weekly rate, Early booker …) are greyed — their price follows the base.
- Dry runs on the real pages (jobs 173 / 178, Dec 14 23:17, both accounts, Thọ Nhuộm too): a CLICK on a day only opens
  Booking's in-cell editor (no popover; Esc leaves it); the Room status row has no popover; a DRAG opens the popover. The
  room's "Chỉnh sửa đồng loạt" window (snap 60, `tests/mock_bkcal_modal.html`): #date-from / #date-until ("2026-12-16"),
  7 weekday boxes, tab SINGLE = this room's name, accordions with ONE form each — Phòng để bán (#single-rts-input), Giá
  (#price-select-0 "<rate id>|<n>" + #price-input-0), Trạng thái phòng (radio-open / radio-close = "Mở phòng" / "Đóng
  phòng" = the ROOM), Giới hạn — each with its own "Lưu thay đổi" / "Hủy" and a `date-copy` line ("Thay đổi sẽ được thực
  hiện cho khoảng thời gian: 16 tháng 12, 2026 – 17 tháng 12, 2026", one day: "… cho ngày: 16 tháng 12, 2026").
- 🟢 THE WAY (jobs 182 / 183 dry, 23:25: dates taken by the setter, every form filled + read back, "Lưu thay đổi" usable,
  Hủy, grid unchanged): `applyNew` = one change per window (`applyModal`): the room's Bulk edit button → this room's tab →
  dates → 7 weekdays → the form → value → read back (tab, dates, weekdays, the form's own date line, value, Save usable,
  Booking's error texts) → "Lưu thay đổi" → Booking's answer → window closed → reload + grid compare. A price never
  touches Mở/Đóng (another form). Window not usable before any Lưu → a price / Phòng trống of 2+ days goes through the
  popover of a drag (`applyPop`).
- bkcal.js popover way: `oldUi()` (MANAGE_AV tab / av-management) → the old `applyPanel`; else `applyPop`: base rate row → drag
  the days → `popWait` (shown + fieldset enabled) → the popover must name THIS room (`popHas`), THIS rate and
  EXACTLY the days (`datesIn`, now also "thg" and d/m/y) → fill → read everything back (+ Booking's own error texts) → Save
  → popover gone + cells' loaders gone. Days off screen → one Save per screenful (`lastShown`), the report names the parts.
  A price / Phòng trống alone never touches Mở/Đóng: the popover's radio must already show what the days are (`keep`).
  Not matching → `popClose` (Cancel, else Esc — allowed in background `cal-dbg` now —, else a click on the room title).
- Mở/Đóng never through the popover (`POP_OPEN_OK` false: its OPEN / CLOSED = the rate plan's); always the window's
  "Trạng thái phòng" = the room.
- `already()`: the grid already shows what the order asks → done without Lưu (job 159 "Không có thay đổi nào cần lưu");
  that answer also counts as saved now. `compare` checks the base rate's price. Room names: `cutId` (snap 54's title was
  "One-Bedroom Apartment (Room ID: 1786613401)Sync calendarBulk edit").
- 🧪 Job kind `dry` (inserted by Claude only — `INSERT … kind 'dry'` with price / to_sell / set_open; hidden from the sheet's
  job list; no Zalo): `dryRun` = the window with EVERY change of the row (each form filled, read back, snapshot `probe`, its
  Hủy — never "Lưu thay đổi"), then for 2+ days the popover of a drag (Cancel); the grid read again must be identical.
  Result in `bk_cal_jobs.result.seen`. Snapshots kept: 30. Use it after every Booking page change before telling the owner.
- Dry runs 184 / 185 found 2 things, fixed in 1.83.3 and proven by 193 / 194 / 195 (all 4 properties, both accounts, 1 to 16
  days, Mở + Đóng + Phòng để bán + Giá, window AND drag popover: all right, grid unchanged): the window names a room the
  app's way ("Deluxe King Studio") while the grid says "Studio Deluxe Có Giường Cỡ King" → the tab may carry any name of
  the room (title, page room list, app name) but must be the SINGLE tab; a number box that ignores the setter → `fillNum`
  types it (real click + select all + Input.insertText — background `cal-dbg` 'text' now takes 1-9 digits too).
- 1.83.4: a price / Phòng trống on the new calendar no longer needs the days' Mở/Đóng read first (its own form); the
  popover fallback refuses without it. After "Lưu thay đổi": Booking's answer, or the form's Lưu greyed after ≥ 5 s with
  nothing loading, + 1.5 s, before the window closes / the page reloads. background `selfUpdate` never reloads the
  extension while a calendar job runs (`hpCal` < 12 min).
- Tests `test_bkcal_new_calendar_bulk_edit_window` (tests/bkcal_modal_check.js) + `test_bkcal_new_calendar_popover`
  (tests/bkcal_pop_check.js): Booking's answer played on the real page + the real window / popover.

### 1.82 (owner Dec 14 07:49) — 🛏️ rooms of the app under the grid + 💲 the price a guest sees
- Owner: "thay vì hiển thị những cái chữ khó nhìn … giống như cái phần lịch đặt phòng nhưng mà nhỏ thôi, để tôi biết là phòng
  nào đã có khách nào và phòng nào chưa có khách … có cách nào để lấy luôn cái giá mà được hiện tại đang hiển thị trên
  booking không?" (screenshot: the property's public page, Availability table).
- Sheet (static/js/bkcal.js v4): under the Booking rows, "🛏️ Phòng trong app" = the apartment's rooms (`app.rooms`, names of
  moi_room_names) as a small booking calendar on the SAME day columns (`tlHtml`: bar = check-in afternoon → check-out
  morning, positions = fractions of the strip `calc((100% + 3px) * f/N − 1.5px)`, lanes when two guests overlap = red
  "trùng khách", unplaced guests in "⏳ Chưa xếp phòng", colours like /may-tinh: here + confirmed = apartment colour,
  arrived not confirmed = amber, coming = tint). Tap a bar = guest card (`guestHtml`, "Mở thẻ khách" → M.open / D.open).
  Tap a 🏠 day = one line per room (who sleeps there, ↓ arrives, ↑ leaves, ○ free) + Booking's rooms for sale + guest prices.
- `_bkcal_app` now returns `rooms` + every guest of the range (money: total, per, got, paid; `du`) + `apt.color`.
- 💲 Job kind `pub` (POST /api/moi/bkcal {pub, from, to}; ≤ 14 nights from today; one waiting per property; the sheet asks
  by itself for the first 2 weeks when none / older than 6 h, once per opening; "↻ Đọc giá khách"). The PC (background
  `calCheck2`) opens a MINIMIZED window: the property's public page `/hotel/vn/<name>.html?checkin=d&checkout=d+1&
  group_adults=2&no_rooms=1&selected_currency=VND&lang=en-us` (address unknown → `searchresults.html?dest_id=<hotel id>&
  dest_type=hotel` → first card's link; checked on the page's `input[name=hotel_id]`; kept in moi_settings
  `bkcal_pub_path`). `chrome_extension/bkpub.js` (content script of www.booking.com/hotel/* + /searchresults*, acts only
  in the hpCal tab of a pub job) reads `tr[data-block-id]` (`<room id>_<rate id>_<persons>_…` — room id = the extranet's),
  `data-hotel-rounded-price` (guest pays now), `[data-strikethrough-value]`, `data-deals` (Genius / Late Escape … amounts),
  `data-deals-other` ("28% off"), conditions (Non-refundable / free cancellation / no prepayment), `.only_x_left`;
  `#no_availability_msg` = no room that night. Nothing clicked. Night after night at a person's pace (1.2–2.8 s), each
  → /api/ext/bkcal_pub → `bk_cal_pub` (hotel, room, day: avail, price = cheapest, was, left_n, name, rates JSONB); room
  types of the property not on the page → avail false. Owner orders are taken before reads (`ORDER BY kind`).
- Real pages Dec 14: 17144562 15/12 Suite 1,100,000 (Standard Rate on the grid) → Saver 712,800 (990,000 −Late Escape
  −Genius 10 %), Pay at Property 792,000; 16980252 16/12 Deluxe King grid 900k → guest 612,000 (765,000 −20 %).
- Tests: `tests/bkpub_check.js` + `tests/mock_bkpub_en.html` (trimmed real page), `test_bkcal_guest_prices_job_and_save`,
  sheet test (room lines, bars, blue prices, "không bán").
- v5 (owner Dec 14 morning: "trên điện thoại tôi không thấy … rõ ràng đầy đủ hơn, thay vì là nó bị che mất vì không đủ, và
  tập trung vào những cái thứ quan trọng" — the PC had read all 4 properties 08:31–08:45, the phone's 10 px blue line was
  not seen): no name column any more — each row's name on its own line above its cells (`lab`, sticky left) → ~7 days on a
  phone, names never cut; cell = giá đặt (black) / giá khách trả (blue, same size) / còn, legend above; property buttons =
  the apartment (`_bkcal_props` `apt`); today's details open by themselves; tap a day header = that day; the day =
  table Loại phòng · Giá đặt · Khách trả · Còn (deals + other plans under, tap a row = its Đóng / Mở / Giá); the action
  panel and a guest's card are docked at the bottom (`.bc-dock`, sticky); "Lệnh gần đây" = owner orders + failures only.
- v6 (owner Dec 15 07:24: "phần phòng trong app này hiển thị quá nhiều, chỉ cần hiển thị 3 ngày hiện tại thôi … dễ nhìn
  hơn, dễ nhận biết hơn, dễ quản lý hơn, chi tiết hơn"): "🛏️ Phòng trong app" left the 14-day grid → its own 3-day block
  under it (`r3Html`; Hôm nay / Ngày mai / Ngày kia = the first 3 days of the page shown): CSS grid of 3 day headers (↓ đến
  ↑ trả · trống n / đầy / quá n, tap = that day), the room's number in a 42 px column on the left, bars = check-in afternoon
  → check-out morning (`calc((100% + 4px) * f/3 − 2px)`), whole name + "2đ · chưa thu · 605k · → 19/12" (wide bars: "đêm",
  "/đêm", "✓ đã thu"), a guest leaving that morning = ½ day "↑ trả", a free night says "trống" (right half of its day).
  Class names `b3` / `r3f` / `r3x` because /moi has global `.big` (width 100 %) and `.x` (44 px box).

### 1.81 (owner Dec 14 00:25 "nhấp thẳng vào cái giá tiền … nút màu xanh … kéo sang") — click the room's day cell
- 1.80 trace (snapshot 34, 00:19): picking days in the panel's calendar + click beside / Enter never took; TYPING the range
  took ("14 tháng 12, 2026 – 14 tháng 12, 2026"); then the room list failed (after "Xóa" no room ticked → "Chọn phòng").
- Now as a person does it (owner's screenshot): `pickByCell` scrolls the grid to the room's day cell (first rate's price
  cell, else Phòng để bán) and REAL-clicks it → Booking selects that room + day: the panel shows only that room's boxes
  (`roomOnly(rid)`: inventory `av-management-inventory-input-<id>` / price `<id>-…` ids, no other room's — real English
  page 09:05) and the field = that day. Several days: drag the selection's `grip-right` (or the cell) to the last day when
  it is on screen (`gridDrag`, DevTools `drag` op), else type the range (proven). Each step checked; fallback = the old
  panel way (typing first now). Every order checks `roomOnly` before Lưu (language-free).
- `onGrid` = on screen, right of the sticky room-name column, left of the panel; `bringCell` centres the cell, then moves
  it left when the grid's scroller is known.
- Test: `tests/bkcal_cell_check.js` on the real English page with Booking's answer played (one day close, 3 days by the
  grip, last day off screen → stop, Booking on another room → no Lưu).

### 1.80 (owner Dec 13 23:52, job 88 "không chọn được ngày … (khung đang là 2026-12-14 → 2026-12-14)") — close = click beside
- 1.79's real clicks OPENED the calendar and ticked 14 → 14 (snapshot 30), but the field went back to "13/12 – 12/1": the
  calendar was closed with Esc, which on Booking = CANCEL. The field takes the range when the calendar is closed by a
  click beside it (the panel's title).
- `pickDates` = three ways, each checked on the FIELD with the calendar shut: (1) click start + end, click beside;
  (2) again + a real Enter; (3) select the field's text (real Ctrl+A), type "YYYY-MM-DD — YYYY-MM-DD" (Input.insertText),
  Enter, click beside. `trace` (what each way saw) goes into the failure snapshot's note. No Esc anywhere (room list too).
- background `cal-dbg` ops `key` (Enter / Tab / SelectAll only) + `text` (digits and dashes only) for the job's tab.
- Mock + `tests/bkcal_panel_check.js`: the field commits on a click beside, Esc cancels — the old way fails there.

### 1.79 (owner Dec 13 23:19, job 72 "không thấy ngày 2026-12-14 trong lịch chọn ngày") — REAL mouse clicks
- The failure snapshot (bk_cal_snaps 26): the panel's range calendar was in the page but CLOSED (every day cell 0×0). A
  script `el.click()` does not focus the field, and Booking's picker opens on focus. (1.76's jsdom test drew the cells as
  always visible, so it never saw this.) Pick-up of that job took 29 s (1.78's 30-s alarm works).
- Now, while `applyPanel` runs, background.js keeps DevTools attached to the job's tab (`cal-dbg` on/off; only the hpCal
  tab) and every `press` is a real left click at the element's centre (`Input.dispatchMouseEvent`), the same as a hand.
  The page may be zoomed (the owner's Chrome shows the zoom icon) → `calibrate()` moves the mouse (no click) and reads the
  page's own coordinates → factor kx/ky; each real click is checked (trusted mousedown inside the element) — a miss turns
  real clicks off. Not possible / covered / off screen → the old script click + focus; still shut → blur+focus+ArrowDown,
  then "lịch chọn ngày … không mở ra" (stops before Lưu). `cdpShot` never detaches the job's DevTools.
- Mock `tools/bk-lich/mock/lich.html`: the date field now opens on FOCUS like the real page (the old click does not open it).

### 1.78 (owner Dec 13 evening) — faster reads + "🏠 Trong app" row (the app's guests next to Booking's numbers)
- Owner: "tốc độ đọc khá là chậm" + "xem ngày mai căn Hội Vũ có bao nhiêu khách trả, trên app đã có mấy khách book … giám
  sát, bao quát … mở trước những ngày hoặc giảm giá". Measured: the read itself 15–27 s; the WAIT for the PC 21 s … 3 min
  (1-minute check, behind a new-guest tab of up to 12 min) → own 30-s alarm `hp-cal` (`calTick`, held back only by sign-out
  / block / the 7:00 run / cookie reset), `calBusy` lock + server take is atomic (`UPDATE … WHERE status='wait'`), the tab
  opens the property's calendar page directly (no group page first), a read tab is given up after 3 min (server: 4 min).
  The sheet reads by itself when the last read is older than 3 h (once per opening).
- p24 `_bkcal_apt_of` (moi_settings `bkcal_apt` {hotel_id: apt} else where most of the property's guests were placed) +
  `_bkcal_app` → GET /api/moi/bkcal `app` = per day {occ, total, free, arr, dep, stay, pend} + guests, with
  core/occupancy's rules (placed + confirmed from the arrival day, Báo hủy / no-show out; pend = unconfirmed here +
  unplaced guests of this property).
- Sheet: row "🏠 Trong app" = (placed + pend) / rooms, ↓ arrivals ↑ check-outs; tap = that day's guests (Đến / Trả phòng /
  Đang ở / Chờ xếp) + Booking's numbers. Red border = Booking sells more rooms than are free (double booking risk → Đóng),
  amber = free rooms Booking does not sell (→ Mở); "Cần chú ý" chips (also 🔵 = this week half free → lower the price).
- FIX: Booking's "Phòng để bán" IS what is left (Booking lowers it at each booking; real page 20/12: Bookable, to sell 1,
  net booked 1) — the sheet showed "Hết" by subtracting booked again. A day without a status bar but 0 to sell = none.
- Tests: `test_bkcal_app_row_guests_of_the_apartment` (throwaway 2031 bookings), `tests/bkcal_sheet_check.js` (jsdom).

### 1.77 (owner Dec 13 "lúc thì tiếng Anh, lúc thì tiếng Việt — làm thật chuẩn") — both languages, same result
- Real ENGLISH page saved (bk_cal_snaps 7 → `tests/mock_bkcal_en.html`): "Bookable / Sold out", "(Room ID: …)", panel "Dates &
  rates": title over Open / Close = **"Selected rooms"** (never the room name) → the room is checked on the room button's own
  chosen text (`selText`, `aria-labelledby` span) = the ticked box's label (same language, both by Booking).
- Weekday box: Booking narrows it to the days of the range (one Sunday → "Sunday" / "Chủ Nhật"; a week+ → "Thứ 2 – Chủ
  Nhật"). Old check wanted "Thứ 2 – Chủ Nhật" → every order shorter than a week would have stopped. Now `weekdaysIn` reads
  VI/EN names, short forms, ranges, lists; required = `weekdaysOf(from, to)`.
- Status words both languages + "Bị nhiều giới hạn"/"Restricted" (= open), "Không đặt được"/"Not bookable" (= closed), also
  on the server (`_bkcal_status`).
- EVERY order picks its room by ID (Booking keeps the last room choice: after "Đóng 104 TN" a price for 102 had no box).
- Price / Phòng trống keep Mở/Đóng: the panel always has Mở ticked (all real snapshots) and Lưu applies it to the range →
  `keepStatus` ticks what the days are (fresh grid, else `job.before` from the phone); mixed open+closed → the phone refuses
  at once ("chọn riêng từng đoạn"), unknown → stop before Lưu; the read-back checks the status too.
- Date picker goes BACK a month when it opens on a later month; a range already right in the field ends the clicking.
- Room names: `bk_cal_rooms.name_en` (English page) + `name` (Vietnamese) — the app shows the English one when known, so a
  room keeps ONE name (`pageLang()` sent with the grid).
- Mock `tools/bk-lich/mock/lich.html?lang=en` = English panel (Selected rooms, narrowed weekdays, Clear/Done, Save):
  close 104 one day / price 102 three days / open + 2 rooms 101-103 across the month → all saved + compare OK.

### 1.76 (owner Dec 13 21:21 + 13:42) — exact date range, "Đã lưu" = success
- The "Ngày & giá" date field is a RANGE picker (`#list-av-management-date-selector__calendar`, day cells
  `role=checkbox data-date`, `aria-checked` = inside the range). Its text is "13 tháng 12, 2026 – 12 tháng 1, 2027" closed
  but "2026-12-13 — 2027-01-12" while open → `datesIn` reads VI / ISO / EN; `dateOk` = first AND last date equal (the old
  "contains the day" passed a 13/12 job on the default 13/12 → 12/1 month!); `calRange` checks the ticked cells.
- `pickDates`: open the picker, click start then end (same day twice = one day), verify on the cells, Esc / click beside.
  The old fallback that TYPED the range into the field is gone (it reset the clicked range).
- After Lưu: Booking's toast `<div role="alert">Đã lưu</div>` = success (`saidSaved`), not "Booking báo lỗi".
- Test: `tests/bkcal_panel_check.js` on `tests/mock_bkcal_panel.html` (real panel, bk_cal_snaps 15).

### 1.75 (owner Dec 13 09:18 + "thao tác nhanh gọn nhất") — room by ID, bars, every room, a faster sheet
- "Đóng phòng" failed: "không chọn được loại phòng 'Deluxe King Studio'". Room NAMES follow the page language (English page
  "Deluxe King Studio", Vietnamese page "Studio Deluxe Có Giường Cỡ King") → everything goes by Số ID phòng. The panel's room
  list (`list-av-management-room-selector`) = checkboxes `input[type=checkbox][value=<room id>]` (all ticked = Tất cả các
  phòng) + "Xóa" / "Xong" → `pickRoom`: Xóa, tick this ID, check no other is ticked, Xong, then the title
  `av-management-status-title` must be that checkbox's label (never "Tất cả các phòng") or no Lưu. Panel elements are found
  again after each redraw.
- Status "Đặt được / Đã bán hết" and the booked numbers are bars `[data-test-id="sausages"] > div` over the cells → a day
  takes the bar covering the middle of its cell. Rate name = the `expand-toggle` text (not "× 2 Chỉnh sửa").
- Booking draws a room's numbers only while it is ON SCREEN → `readAll` scrolls to each room block and reads it.
- Dates on an English page ("13 Dec 2026") accepted too.
- Sheet v2 (`static/js/bkcal.js`): opens the last property by itself (localStorage `bkcal_last`) with a grid room types ×
  14 days (price short "800k / 1,49tr", "còn n" / Hết red / Đóng grey; ‹ › = 14 days earlier / later). Tap a day = that night,
  tap a 2nd day in the same row = the nights between (tap the same day again = unselect). Then ONE button: 🔒 Đóng phòng ·
  🔓 Mở bán · Đổi giá (price box shows the current price) · Phòng trống − n + Đặt → one confirm (+ the 2nd one only for a
  > 30 % price jump). A property never read is read by itself on open. Server props carry `read_iso`.
- Test: `tests/mock_bkcal_real2.html` (the 09:18 page, trimmed) in `tests/bkcal_dom_check.js` (boxes from data-hp-r).

### 1.74 (owner Dec 13 08:46, "Bị lỗi rồi") — the REAL calendar page
- First real "📖 Đọc lịch" (Cozy Homestay 17144562) failed: the page DID load (right account, list view, panel open), but every
  grid cell was EMPTY (`<!---->`) after 30 s — Booking draws the cells only while Chrome draws the tab (PC unattended /
  locked). The old reader needed cell texts → "không đọc được lịch". Real room ids: 1714456201/02/03 (not …4362…).
- Real page = Vue with test ids → `readTest()` reads them first: room block `[data-test-id="room-<id>"]`, rows `status-row`,
  `rooms-to-sell-row`, `net-booked-row`, `rate` → `main-occupancy` (name `.av-cal-list-rate-name`), cells
  `[data-test-id="cell-YYYY-MM-DD"]`; names from `#room-selector-control` options. Screen-position reader = fallback.
- Cells still empty → the job still saves the ROOM TYPES (the sheet can be used) and reports "Booking chưa hiện số trong
  lưới"; while waiting (45 s) it scrolls a pixel and asks background.js `cal-render` → one DevTools picture of the tab
  (forces Chrome to draw it, as for reservation pictures). Snapshot note carries `vis=… focus=…`.
- Panel (real): date input `#list-av-management-date-selector` ("13 tháng 12, 2026 – 12 tháng 1, 2027"), picker cells
  `[data-date]` + "Tháng sau"; weekday + room selectors are listbox BUTTONS (`list-av-management-weekday-selector` /
  `list-av-management-room-selector`) → `pickRoom` picks the option and checks the title
  `av-management-status-title` = the room (else no Lưu); radios `room-status-open|closed`; inputs
  `#av-management-inventory-input-<room id>` and `input[data-test-id="price-input"][id^="<room id>-"]`; Lưu =
  `list-av-management-submit`.
- Test: `tests/mock_bkcal_real.html` (the real page, trimmed: no owner details / menus) + `tests/bkcal_dom_check.js` (jsdom)
  ← `test_bkcal_reads_real_booking_page`.

### 1.73 (owner Dec 13) — 🏷️ Giá & phòng Booking (price / Mở-Đóng / Phòng trống from the phone)
- Owner: one tidy all-round button to change the price, open/close a room type and set "phòng trống" (rooms to sell) per
  room type and days. Owner accepts the account risk of this NEW kind of write on Booking (one confirmed tap = one job, never
  bulk, never scheduled). A wrong price costs money → guards + read-back + Zalo report.
- Page: `static/js/bkcal.js` (`BkCal.button()` / `BkCal.open()`) — /moi day view (own card under "Lấy khách") and /may-tinh
  (own card under "Lấy khách từ Booking"). Sheet: chỗ nghỉ (booking_properties) → loại phòng (read from the calendar) → days
  (Hôm nay / Ngày mai / Cuối tuần / 7 ngày + from–to) → table "Đang là trên Booking" → Mở/Đóng · Phòng trống 0…n · Giá/đêm →
  "trước → sau" → confirm with read-back; "↻ Đọc lại lịch" / "📖 Đọc lịch Booking" = a read-only job.
- Server `app_parts/p24_bk_cal.py`: `bk_cal_jobs` (kind set/read), `bk_cal_rooms` + `bk_cal_days` (grid as last read),
  `bk_cal_snaps` (12 newest trimmed copies of the real page). `/api/moi/bkcal` GET/POST (+ `/cancel` while waiting);
  extension: `/api/ext/bkcal_jobs` (this profile's hotels, one at a time; taken > 12 min → again, 2nd time fail; waiting
  > 6 h → fail, an old price order never runs by surprise), `/api/ext/bkcal_done` (→ `mail_notify` one Zalo line),
  `/api/ext/bkcal_grid`, `/api/ext/bkcal_snap`. Guards: price 300.000–8.000.000 đ, ≤ 31 days, today … +1 year, Đóng + phòng
  trống refused, a price > 30 % away from the read price (or unknown) needs `sure` (the sheet asks a 2nd time).
- Extension `chrome_extension/bkcal.js` (content script before content.js) + background `calCheck` (hpCal, 9-min tab,
  messages cal-job / cal-done). It opens `…/extranet_ng/manage/calendar/index.html?hotel_id=…` (2nd try: the page's own
  "Lịch" link). READ = by screen position: date header columns ("CN 13"… + "tháng 12/2026"), room blocks
  "<name> (Số ID phòng: …)", row labels Trạng thái phòng / Phòng để bán / Số phòng được đặt thực tế / rate plans (VND).
  WRITE = the "Ngày & giá" panel (opened from the right rail): date picker (`data-date` / aria-label cells, month arrows;
  typed text as last try), "Thứ 2 – Chủ Nhật", room select (never "Tất cả các phòng" for Mở/Đóng), first Mở/Đóng radio pair,
  the "Phòng trống" / "Giá" input under that room's "ID phòng: …". Every field is checked again before Lưu; anything missing
  → stop WITHOUT Lưu + snapshot 'fail'. After Lưu: reload → grid read again → compare (status / to_sell / any rate = price).
  The price typed is the panel's "Giá" (base = Standard Rate); Booking derives the other rate plans itself.
- Closed properties (owner Dec 13: "chỉ lấy những căn hộ hiện tại"): moi_settings `bkcal_hidden` = Booking property ids
  hidden from the sheet; their orders / reads refused, `bkcal_jobs` skips them, `bkcal_grid` keeps nothing. Hidden: 2 Double
  Beds Heart of Hanoi (16993599), Ha Noi Apartment Thao (16113561), Ha Noi Old Quarter Apartment L'Thao (15428016), Hanoi
  Vintage Studio (17394751). booking_properties rows stay. Sheet link "Hiện chỗ nghỉ đã đóng (n)" → Ẩn / Hiện lại
  (`/api/moi/bkcal/hide`).
- NOT yet seen on the real page (Claude cannot sign in to Booking): the selectors were written from the owner's screenshot
  and tested on `tools/bk-lich/mock/lich.html` (launch.json "shot-mock" → http://127.0.0.1:8769/tools/bk-lich/mock/lich.html;
  `window.__hpCal.readGrid()` / `applyPanel(job, names, beforeSave)` in the console). When the owner opens the calendar on the
  PC the extension saves copies (`bk_cal_snaps` kind grid / panel / fail, with `data-hp-r` = screen boxes) → fix the rules
  from there: `SELECT id, kind, at, length(html) FROM bk_cal_snaps ORDER BY id DESC`.

### 1.69 (owner Dec 6) — the sign-out data clear keeps the hotel web's own data
The web is PIN-locked since Dec 5 (p20): each browser keeps a device cookie `hp_key`. `cookieReset` (1.54, clears ALL
website data of the profile after a Booking sign-out loop) now passes `excludeOrigins: [server origin]`, so that Chrome
profile is not asked for the PIN again after each reset. Booking's data is still cleared completely.

### Dec 12 (server + page only, no extension change) — 🔁 Lấy lại đặt phòng (mã / ảnh Zalo)
Owner: "có lúc không lấy được đặt phòng mới — chụp màn hình tin Zalo bot báo, hệ thống lấy lại chính xác". Button under the
two 📥 buttons (`static/js/redo.js`, `Redo.open()`): list = Booking mails (3 days) of guests ARRIVING TODAY that are NOT in
the app (owner: already in the app → not listed; later days → not listed; `_redo_candidates`, count on the button `redo_n`) + 📷 screenshots of the bot's messages (`/api/moi/redo/read`,
RapidOCR `chi_ocr_lines` → `redo_numbers`: "Mã 6373767596" first, else 9–11 digits not starting with 0) + typed numbers.
"Lấy lại" → `/api/moi/redo` POST → one `mail_alerts` row kind **'redo'** (prop = the Booking property; unknown property →
the owner picks it in an amber select) → `_pending_query` hands it to the profile of that property for 24 h (`REDO_HOURS`),
ANY arrival day, even when the app already has phone + picture, 3 tries → saved = `mail_fetched` → done (the usual Zalo
line). 'redo' rows never show in the mail list / alert bar. Test: `test_redo_refetch_by_hand`.

### 1.68 (owner Dec 5) — 📥 + Khách hôm nay (by hand when the automatic fetch did not get it)
Two buttons "Khách hôm nay" / "Khách ngày mai" (`Mai.html`, slots `mai_req0` / `mai_req1`); amber line = mails of bookings for today not
in the app (`_mai_missing`). The buttons also work while `hpWaitLogin` / `hpBlockUntil` stop the automatic fetching.

### 1.67 (owner Dec 4) — 📥 Lấy khách ngày mai (one button, one day)
Button on /moi (Hôm nay + Ngày mai) and /may-tinh (Hôm nay, "Trả ↔ Đến" card), `static/js/mai.js` → `/api/moi/mai` (`mai_req`) → offered to each Booking
account with `/api/ext/chat_jobs` (`mai`) → background `maiCheck`: the month-list job with from = to = tomorrow (`hpMonth.one`) →
`/api/ext/mai` `list` → guests of that day without phone / picture are opened (`hpFetch.mai`) → `done`. Never by itself.

### 1.66 (owner Dec 4) — signed out = tries again by itself
`hpWaitLogin` stopped all fetching until somebody opened Booking (15:33 → 21:14). `loginRetry` (background.js, from the 1-minute
`pendingCheck`) opens Booking afresh 15 min after the sign-out, then 30 / 60 / 120 min later (4 a day, 6:00–23:00, not while the bot
waits for the SMS code); the Tampermonkey script signs in, the normal run then fetches every missing guest. Still out → Zalo again.

### 1.65 (owner Dec 4) — new guests not fetched: English verification page
Profile NgoTri signed out at 15:33; `auth.booking.com/u/mfa-phone-challenge` was in English, `verify.js` only knew the
Vietnamese words → no SMS asked, `hpWaitLogin` (8 h) stopped every new-guest fetch. Now the page is known by its ADDRESS
(any language), the text-message button by many wordings (never call / WhatsApp); not found → button words saved in
moi_settings `ext_reveal_miss` (booking_id 'mfa'). The "signed out" alert goes to the booking bot.

### 1.64 (owner Dec 2) — commission visible in the GUEST picture (English page)
"Estimated commission:" / "Notepad (internal only)" did not start with a `MASK_LABELS` entry → not covered. `isMaskLabel`:
starts with a label, or a short text (< 50) containing commission / hoa hong / iata / internal only / noi bo.
Test `test_guest_picture_masks_english_commission`.

### 1.63 (owner Dec 2) — Booking renamed "Mã số đặt phòng" → "Số đặt chỗ"
The list was no longer recognised (`LIST_KEYS`) → clicked guests were not added to Nhắn khách › Đã trả phòng, 💬 Hỏi thăm
and 💰 Hoa hồng vanished. LIST_KEYS + server `LIST_COLUMNS` now know "Số đặt chỗ" / "Đã đặt vào"; `pickBid` also
accepts any `search_reservations` page. Test `test_list_with_so_dat_cho_header`.

### 1.61 (owner Nov 28) — 💰 Hoa hồng (Booking's list hides it: "N/A · Net Rate")
- Server `_ext_diff`: every read WITH a commission updates the stored one (was: only when the booking was created → guests
  first saved from the list kept 0). None (list read) never clears it; ignored when ≥ the room price or on split bookings.
- `POST /api/ext/commissions` {ids} → {bid: name, ci, co, price, commission} (p15). content.js `commRefresh` (every 3 s on
  a reservations list): purple "HH 224.921đ" label after each booking number ("HH chưa có" = reservation page never read;
  asked again after 1 min); button "💰 Hoa hồng (known/total)" → panel with the same list + totals. Display only.
- Test `test_commission_from_reservation_page_and_list_labels`.
Nov 28 (owner: "vẫn không thấy khách nào" — the 2 clicked guests were Báo hủy): `/api/moi/after_stay?list=1` shows the
listed guests WHATEVER their state (only 'deleted' left out), with `state` (Báo hủy / Đã hủy / Không đến) as a red tag.

## 1.62 — "Show phone number" on an ENGLISH Booking page (owner Dec 1)
Both guests of Dec 1 (Rose Marie Turla 5966719097, Imad Kouzaz 6805617623, account NgoTri) got no number: since that
morning Booking showed the reservation page in English ("Reservation details" — up to Nov 30 it was Vietnamese, likely
reset by the profile-data clear of 1.54), and `autoRevealTry` only searched `button, a, [role=button]` → no click; the
7:00 run fell back to the picture without the number. Now `findRevealEl()`: any visible small element (button, a,
role=button/link, span, div, p, u, label) whose text has the reveal words, the innermost, then its nearest clickable
parent ([tabindex] too) or itself. Not found although the words are on the page → `revealMissNote` sends the HTML
around them once (emails masked) → `/api/ext/reveal_miss` (p02) keeps the last 10 in moi_settings `ext_reveal_miss`.
If numbers are still missing: read that key, it shows the exact button.

### Dec 26 — 3rd Booking account (Chrome "Profile 30" = 25HV)
Properties 17868176 Hang Muoi Homestay → 878, 17948224 Phin & Rail → 506 (`booking_properties` + `bkcal_apt`); 17941312 = same
name, dropped by the owner. Hidden in Giá & phòng (`bkcal_hidden`) until that profile's extension reports. Tasks "Giu Chrome" and
"Mo May 6h55" now `Default,Profile 27,Profile 30`. Mail "Thay đổi người liên hệ về Đặt phòng" is skipped by `mail_parse`.

### 1.93 (owner Dec 29) — a guest the owner opens by hand is left alone
"Không cần lấy những cái đặt phòng nữa, vì mỗi lần tôi bấm vào web nhảy lộn xộn quá" → chosen: only when HE clicks; runs go on.
- content.js `checkPhone`, the click listener and `autoRevealTry` return at once unless `runGet()` (morning, new guests, Lấy lại,
  "▶ Mở từng khách"). By hand: 📥 (reads the number on the page too) and 📸. This replaces the Dec 26 "hiện số là tự chụp" by hand.
- `hpAutoTab` = the tab opened for the run; `autoMorning` starts in that tab only. Signing in by hand in another tab used to send
  that tab to the overview and run in it → now the run gets its own tab / window behind.
- Test `test_owner_clicks_are_left_alone`.

### 1.94 (owner Dec 30) — 💲 Giảm giá khách này (bkprice.js)
Owner: guests he gave a discount need 3 manual steps on Booking → "một cái nút để tôi bấm những khách nào mà tôi giảm giá thôi".
- One button under Booking's "Change reservation dates & prices" on one reservation page: he types the NEW price (filled in with what
  the app says was paid; empty when the app knows no lower price) → "Đổi thành …" walks the window: open → check availability → price → Next → Save.
  Only his click; never in runs, never several guests. Dates untouched; one-room reservations only.
- Checked before saving: one unit ticked, dates equal, price in the box = price on the page, box took the new number. Otherwise
  Cancel. The LAST window was never seen (screenshots stop at "Next"): one known save word + the new price on it → pressed; else it
  stays open for the owner and its buttons go to `moi_settings.bk_price_last` → add the word to `SAVE`.
- After saving: page reloaded, price read back → `/api/ext/price_done` → the app's room_amount follows (history `giam_gia_booking`).
- The price sent must be the real one (commission is counted on it; a flat 100.000đ for everyone was refused): never under
  `collected_amount`; more than half off only with a recorded payment. Did not come → Booking's "Mark as a no show" instead.
- Tests: `tests/test_bk_price.py`, `tests/bkprice_check.js` (jsdom, made-up last window).
- Dec 31 (owner: "nút này … vẫn không dùng được", Anna Banasik: 1 room on Booking, "Đơn này có nhiều phòng"): `/api/ext/price` counted
  every row of the reservation; a stay split in the app (`<id>-p2`, ~25 guests) is still ONE room → `_ext_price_rows` counts only
  `<id>-2` … as rooms and leaves out a cancelled part nobody paid; `price_done` shares the new price over the parts (never under a
  part's money). 1.95.1: Báo hủy / no-show with nothing paid → the button says "Mark as a no show" (was hidden by "giảm quá nửa giá").
- Owner asked again (Dec 31) for a fixed 100.000đ whatever the price: declined again, the price sent stays the one really paid.
- 1.95.2 (Dec 31, owner: "không thể nhập được cái giá nữa, bất kể giá nào"): Báo hủy / no-show with nothing paid locked EVERY price; now
  only more than half off without a recorded payment is locked, whatever the app's state.
- 1.95.3 (Dec 31, owner: guests cancelled in the app, a cancellation on Booking hurts their account → 100.000đ; "không cần phải check
  với app, đây là một cái phần mà tôi muốn làm riêng"): the button no longer asks the app anything; every price ≥ 1.000đ and under
  Booking's goes through (replaces the paid / half-price rules above). Booking's window checks stay.
- 1.95.4 (Dec 31, owner: "để cho giá mặc định là 100"): the box starts with 100.000 (selected, typing replaces it); still one guest per click.
- 1.96 (Dec 31, owner: "bấm xong rồi qua một cái tab khác luôn mà vẫn chạy"): Chrome draws no frame in a tab behind another → Booking's
  window never opened. `price-awake` → background `priceAwake`: DevTools focus emulation on that tab only while it works (≤ 4 min, yellow
  "đang gỡ lỗi" bar), result in the tab's title (⏳ / ✅ / ⚠️). After Save: up to 30 s for the window to close, its text kept (`said`), an
  unchanged price is looked at twice before it is called unchanged. 1.96.1 (Jan 2): Enter in the price box = the button.

### Dec 31 — a guest of today / tomorrow never stays without a picture (server only, no new extension version)
Owner: "Tại sao rất nhiều khách vẫn không có hình ảnh?" Not cookies: the daily list (7:05) ADDS tomorrow's guests but opens nobody,
so they had no picture until their own arrival morning (25HV profile: about 8:00). Now `/api/ext/pending` (take, on Railway only) first calls
`pic_queue` (p17): guests arriving today / tomorrow, not cancelled, picture missing or 'bad' → a 'redo' row with subject `PIC_WHY`,
8 per round, only the profile that has the property, 3 tries, a new round after 6 h. Opened for the picture and it is there → no
Zalo line, no second opening for a missing phone. Test: `test_missing_picture_is_fetched_by_itself`.

### 1.95 (owner Dec 31) — "nếu mà bị lỗi cookie thì phải xử lý được"
- Full clear (`clearWeb`) by itself: 3 times a day at most, 5 h apart (`hpCleanLog`, was once a day); a sign-out loop sooner than that →
  this profile stops 6 h (`hpBlockUntil`), then clears again. Every automatic clear reports 'done' (used-up tries get one more).
- A run of 1–2 guests never reached 3 bounces → never cleared. Now 2 bounces of one guest, nobody saved, and Booking's sign-in page /
  `logout=1` really seen in the last 5 min (`hpSawSignIn`) → `logoutLoop`.
- Stuck on the sign-in: the 2nd fresh try of `loginRetry` (~50 min) clears first (`loginClean`), not while the owner is on that page.
- Server: the 6 h pause is per Chrome profile (`ext_pause_<pid8>`; `ext_pause_until` = old extensions only) — one account signed out no
  longer stops the others; a try lost to a sign-out is given back.
- Picture 'busy' (2 of 10 guests): the run now waits for the picture already being taken (≤ 45 s) instead of leaving the page.
