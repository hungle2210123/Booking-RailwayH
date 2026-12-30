---
paths:
  - "chrome_extension/**"
  - "app_parts/p02_*.py"
  - "core/booking_page_parser.py"
---
# Chrome extension + Booking.com data — read docs/extension.md for the full notes
- The extension is READ-ONLY on Booking: auto-clicks "Hiển thị số điện thoại" ONLY once per opened booking (owner decision 17/11/2026, popup switch, also during ▶ runs incl. 7:00 since 1.23, not partner bookings), never call Booking APIs,
  never send messages. ONE exception (owner, 17/11/2026, accepts the account risk): "▶ Mở từng khách" (content.js end)
  opens the guests of the visible list one by one at human speed after the owner presses it, saves each, returns.
  Also by itself at 7:00 daily (background.js alarm opens admin.booking.com, uses the owner's open session, never logs in). It only reads the page the owner opened and TYPES into Booking's chat box; the owner presses Gửi.
- 1.93 (owner Dec 29, "web nhảy lộn xộn"): a guest the OWNER opens is left alone — auto-reveal, phone save, picture, scrolling work
  ONLY inside a run (`runGet()`); an automatic run uses only its own tab (`hpAutoTab`), never the owner's tab.
- The extension never logs in to Booking or handles the owner's passwords. Re-login after a logout = separate Tampermonkey script
  `tools/tu-dong-dang-nhap/` (login pages only); keep the extension and that script apart.
- Booking "Yêu cầu xác minh bổ sung" (1.28, owner decision): `verify.js` clicks "Nhắn tin cho tôi", the Zalo booking bot asks
  the owner for the SMS code, the owner's reply is relayed once (nonce, 10 min) and typed. Never store / log the code.
- Group overview (several properties, ext 1.25): `groupProps` / `groupStep` in content.js chain the properties with arrivals;
  `guestLinks` returns nothing there (8-digit property IDs look like booking numbers).
- Cancelled on Booking → `checkin_status='cancelling'` (Báo hủy, undoable), never `booking_status='cancelled'`.
- Several rooms in one reservation → one booking per room: `<id>`, `<id>-2`, … (`_ext_save_rooms`, page order); rate-plan lines
  ("Standard Rate … Genius 15%") are never rooms (`_is_rate_line`).
- Partner bookings: the page phone (tail 035640799) is the partner's — never store it as the guest's.
- Bump `chrome_extension/manifest.json` version on every extension change; the owner reloads it in chrome://extensions
  (also on a second laptop by copying the folder).
- After changes: `python -m pytest tests/test_parsers.py tests/test_flows.py`.
- 1.36: new guests of the day (Booking mail → /api/ext/pending, 1-min alarm, this profile's hotels only) are opened + saved
  like a run; a sign-out loop during a run → the extension clears THIS profile's booking.com cookies once a day (owner's fix of Nov 18).
- 1.38: morning watchdog — `hpMorningGo` (set by content.js when the morning run really begins); background `pendingCheck`
  re-runs the morning (3 tries, ≤ 4 h after its time) before any new-guest fetch.
- 1.94 (owner Dec 30): `bkprice.js` = the one WRITE on a reservation: 💲 Giảm giá khách này, one guest per owner click, real discounted
  price only (never under what the app says was paid), read back after saving. Never bulk / scheduled.
