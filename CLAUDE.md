# Hotel Pro — homestay booking & guest-messaging app (Flask + PostgreSQL on Railway)

Owner: Vietnamese homestay owner (4 apartments in Hanoi Old Quarter), works mostly from an **iPhone**, not a developer.
Answer in Vietnamese, plain words. Repo hungle2210123/Booking-RailwayH, branch `main`, live at
https://web-production-8f671.up.railway.app — **push straight to main** ("git push luôn"); Railway deploys in ~3 min.

## Find code fast (read this first — keeps context small)
- **`docs/CODEMAP.md`** = every route / function / page-script with `file:line`. `grep` it first, then read only that range.
  Regenerate after adding / moving code: `python tools/codemap.py` (commit it).
- Python: `app.py` (≈600 lines: imports, config, DB setup, shared helpers) then **`app_parts/pNN_*.py`**, executed in order
  INSIDE app.py's namespace (one shared global namespace — same as one big file; endpoint names unchanged).
  New code goes in the part of its feature. A new part file must keep the `pNN_` prefix (load order) — Dockerfile copies `app_parts/`.
  **Nov 11: the OLD VERSION WAS REMOVED** (owner: "xóa toàn bộ phiên bản cũ" — only Tin nhanh kept): the only pages are
  **/moi** (phone) · **/may-tinh** (computer) · **/tin-nhanh** (+ /quick) · **/journey** (Tin & ảnh settings, linked from
  the send sheet). `/` → /moi on a phone, /may-tinh on a computer; old addresses (/calendar, /messages, /bookings,
  /dashboard, /hom-nay …) redirect there (p02). Never re-add old pages — build in moi.html / desk.html.
  Parts now hold mostly APIs: p01 health · p02 `/`, dashboard API, **Chrome extension** import/save, photo import ·
  p03 phone, AI reply, screenshots, journey, Thu tiền, /tin-nhanh · p04-p13 the APIs the new apps / extension still call
  (booking, placement, templates, rooms, translate …) · p15 **/moi** + **/may-tinh** (`docs/moi.md`) · p16 staff (Zalo bot) · p17 Booking mails → alerts (Gmail script) · p18 **/chi-tieu**: receipt pictures sent to a
  3rd Zalo bot "Chi tiêu" → Gemini reads amount/time/receiver → `chi_receipts` + monthly totals (`docs/messages.md`).
  p19 **/diem-danh/<secret>** = class attendance (Cô Linh's PTE classes + outside teachers) — NOT hotel: own `dd_*` tables,
  one secret link per book (`dd_books`), owner's list of books /so-diem-danh, Excel = her old sheet's layout (`docs/diem_danh.md`).
  p21 **/so-mua-do** = 🛒 Sổ mua đồ homestay (owner page; moved in Dec 6 from a claude.ai artifact — the web is its home now):
  `sm_docs` JSONB documents projects/items/sellers + `sm_pics` (`docs/so_mua_do.md`).
  p22 = 📒 the 3 books' money (1 Thọ Nhuộm · 2 Hàng Muối · 3 căn chung) — **the /so-tien page was REMOVED Dec 7** (owner: "không
  cần thiết, đã gộp") → it redirects to /chi-tieu#lai; only `/api/sotien` stays (Nộp & Chi 🤝 Lãi & chia + /moi card):
  per place money received − rent (when paid) − costs, vốn paid back first, then 60/40; Nộp & Chi (/chi-tieu) has the same
  3 books (place bar + 🤝 Lãi & chia tab); ONE ledger = Thu chi rows (chi_receipts), so_tien = vốn góp / rút only;
  owner / A Tí for Thọ Nhuộm + Hàng Muối (`so_tien`, `so_tien_cover`; `docs/so_tien.md`).
  p23 **/so/thao/** = 👩 Sổ riêng of chị Thảo (owner Dec 10): the SAME Nộp & Chi on its own Postgres schema `so_thao`
  (WSGI prefix → `search_path`), own PIN / cookie `hpk_thao`, nothing else of the app reachable; owner's button 👩 Chị Thảo
  makes her one-time PIN link. Owner lists go through `dep_pots` / `st_units` / `chi_page_cfg` … (`docs/so_rieng.md`).
  p24 **🏷️ Giá & phòng Booking** (owner Dec 13): phone order (price / Mở-Đóng / Phòng trống) → `bk_cal_jobs` → extension
  `chrome_extension/bkcal.js` fills Booking's "Ngày & giá" panel, Lưu, reads the grid back → Zalo (`docs/extension.md` 1.73);
  1.83 (Dec 14): Booking's NEW calendar (no "Ngày & giá" panel) → the room's "Chỉnh sửa đồng loạt" window, one form per change;
  `dry` jobs = fill + check + Hủy on the real page, never Lưu. 1.82: the app's rooms as a mini calendar under the grid + 💲 guest prices read from the PUBLIC page (`bkpub.js`, job 'pub').
- `core/`: `journey.py` (messaging steps), `revenue.py` (ALL revenue numbers), `occupancy.py` (vacancy), `booking_page_parser.py`
  (extension + screenshot parsing), `models.py`, `two_bedroom.py`. Front-end: `templates/*.html` (big, inline JS),
  `static/js/journey.js` (send sheet), `static/js/booking_card.js`, `chrome_extension/` (content.js, background.js).
- Feature notes (read only the one you need): **`docs/messages.md`** (journey, Zalo/VN, Thu tiền, /messages page, photo
  import, Tin nhanh, Mẫu Câu) · **`docs/extension.md`** (partner bookings, AI reply, screenshots, cancellations, multi-room,
  phone) · **`docs/calendar_revenue.md`** (vacancy, calm colours, sync, per-apartment view, 2PN, dashboard/revenue, rooms) ·
  `docs/history.md` (pre-Oct-2026 notes). Full old CLAUDE.md (local only, git-ignored): `BACKUP_BEFORE_CLEANUP/CLAUDE_full_2026-10-25.md`.
  When a feature changes, update its docs/*.md section (not this file) — keep this file short.
- `.claude/rules/*.md` load automatically when you open files of an area (messages, extension, calendar/revenue, Mẫu Câu,
  tests) — the key rules of that area. A Stop hook (`.claude/settings.json`) re-runs `tools/codemap.py` after every turn,
  so CODEMAP stays current. For BROAD searches ("every place that changes X") use the `code-locator` subagent (Haiku,
  read-only, answers file:line); for one known name just grep CODEMAP (faster: tested 6/6 correct, ~9 s per Haiku search).

## Verify before pushing
- **Tests: `python -m pytest`** (~100 tests, real DB; `-m "not db_write"` = read-only only). Pages + old-address redirects,
  route table, parsers, flows, /moi + staff bot, and `node --check` of every inline script of /moi and /may-tinh.
  Add a test for every bug the owner reports.
- Smoke test: `python tools/smoke.py` (main pages / APIs on the real DB, prints ALL OK).
- Test on real data with throwaway rows (booking ids like `9990001234`, template `ZZ TEST …`) and delete them after.
- Jinja templates are cached: restart the preview server (`.claude/launch.json` "flask-app") after template edits.
- UI changes: check at 375px (owner's iPhone) with the browser preview. Never leave test data or temp files in `static/`.
- Writing Python edit scripts: put them in the scratchpad and run them (heredocs with quotes break in this shell).

## Backup
- `python tools/backup.py` → `OneDrive\HotelPro-Backup\hotelpro-<date>.zip`: git bundle (whole history, restore without
  GitHub) + app settings from the DB (templates EN/VI + pictures, journey map/prefs, apartments, rooms) + Claude memory +
  KHOI-PHUC.txt. No .env / bot tokens / old bookings (owner: code & features matter, old data does not). Keeps 12.
  WEEKLY by Windows Task Scheduler task "HotelPro Backup" (Sunday 21:00, runs later if the PC was off), log
  `OneDrive\HotelPro-Backupackup-log.txt`.

## 🧰 Bộ công cụ máy tính = ONE bundle, auto-update, auto-backup (owner 17/11/2026: "một dự án thay vì nhiều tool riêng")
- `/bo-cong-cu.zip` (p02 `bo_cong_cu_zip`) = HotelPro/{chrome_extension/, dien-ten-sdt/, tools/cai-dat/*} + version.txt +
  server.txt. On a new PC: unzip → `CAI-DAT.bat` (`tools/cai-dat/cai-dat.ps1`) → copies to `%LOCALAPPDATA%\HotelPro`,
  Điền Tên shortcuts, Task Scheduler "HotelPro Cap Nhat" (hourly `cap-nhat.ps1`: `/api/tools/version` changed → re-download).
  Chrome loads the extension from that folder; background.js `selfUpdate` (every 5 min) reloads when the manifest on disk
  has a new version (not during a run). Tampermonkey script updates itself (@updateURL `/tu-dong-dang-nhap.user.js`).
  Owner guide: `tools/cai-dat/HUONG-DAN.txt` + /may-tinh sidebar "Bộ công cụ máy tính". Adding a tool = put it in
  `TOOL_PARTS` (p02) + Dockerfile COPY. PowerShell files with Vietnamese text: UTF-8 WITH BOM.
- THIS PC: Chrome loads the extension straight from the repo's `chrome_extension/` (so edits apply after selfUpdate).
  Profiles (owner swap, 19/11/2026): `Default` ("Lộc") = Booking account of **Thọ Nhuộm**; `Profile 27` ("NgoTri") =
  the account of the **other 3 apartments** (needs Tampermonkey). `Booking2` (old "new profile") also has the extension — no longer
  started by the tasks ("HotelPro Giu Chrome" / "Mo May 6h55" / "Thu Ngay" now `-ChromeProfile "Default,Profile 27"`).
- Morning wake (owner 17/11/2026): `tools/cai-dat/mo-may-buoi-sang.ps1 -CaiDat` → Task "HotelPro Mo May 6h55" (WakeToRun,
  wake timers on AC) runs the script: SetThreadExecutionState keeps the PC awake 45 min (a timer-woken PC sleeps again
  after ~2 min), opens Chrome `--profile-directory=Default`. From SLEEP only; installed on this PC from %LOCALAPPDATA%\HotelPro.
- Git hook `.githooks/post-commit` (enabled per clone: `git config core.hooksPath .githooks`): after every commit →
  `tools/backup.py --code` → OneDrive\HotelPro-Backup\code-moi-nhat.bundle, and on main a `git push` 20 s later.

## Windows tool "Điền Tên - SĐT" (`tools/dien-ten-sdt/`, not part of the web app)
- Small always-on-top window: copy a guest info page (Name/Phone), then Alt+1/2/3 = first name / last name / phone, Alt+V = all 3, Alt+C = auto-copy.
- `dien-ten-sdt.ps1` (PowerShell 5.1 + C# via Add-Type) **must stay UTF-8 WITH BOM**; `CHAY.bat` runs it hidden; `bookmarklet.html` = old fallback.
- Shortcuts "Dien Ten SDT" (Desktop + Start Menu) run `powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -WindowStyle Hidden -File "<repo>\tools\dien-ten-sdt\dien-ten-sdt.ps1"`, icon shell32.dll,43 — moving the repo breaks them.
- Compile check after edits: `powershell -NoProfile -ExecutionPolicy Bypass -File tools\dien-ten-sdt\dien-ten-sdt.ps1 -test` (exit 0).
- Download for another PC: `/dien-ten-sdt.zip` (p02, zips the folder; link "Tải tool Điền Tên - SĐT" in /may-tinh sidebar;
  Dockerfile COPYs `tools/dien-ten-sdt/`). On the new PC: unzip → `CAI-DAT.bat` (→ `cai-dat.ps1`) makes the shortcuts.

## Tampermonkey "Tự động đăng nhập" (`tools/tu-dong-dang-nhap/`, not part of the web app, owner decision 17/11/2026)
- Userscript the owner installs in Tampermonkey: when Booking's session expires it fills email → Kế tiếp → password → Tiếp theo
  on account./auth.booking.com. Credentials typed by the owner into Tampermonkey storage only (never in code / git / chat).
  Acts ONLY on login-page URLs (never on admin.booking.com) → no clash with the extension.
- Read `tools/tu-dong-dang-nhap/HUONG_DAN.md` before editing (Booking traps: hidden password field, "gặp trở ngại" link). Test on its `mock/`.
- Full morning chain (ext 1.25): 7:00 extension opens admin.booking.com → signed out? script signs in → group overview →
  extension opens each property with arrivals → "▶ Mở từng khách" per property → summary. Details: docs/extension.md.
- Booking asks for an SMS code (ext 1.28 `verify.js`): it picks "Nhắn tin cho tôi", the Zalo booking bot asks the owner,
  the owner answers the code in Zalo → `/api/ext/login_code` (p17, one use, 10 min, nonce) → typed + "Gửi".

## Data facts
- PostgreSQL on Railway (production, used for local testing too — `DATABASE_SOURCE=auto`):
  the URL is `RAILWAY_DATABASE_URL` in the local `.env` (git-ignored — never commit or paste it; Railway's own `DATABASE_URL`
  is set in its Variables). The old password was in git history → owner should rotate it (Railway security notice Oct 22).
- ⚡ Speed (Dec 15, "app cực kỳ lắc và chậm"): on Railway the app reaches Postgres over the **PRIVATE network** (app.py
  probes the railway.internal URL at start, falls back to the public proxy — the proxy cost ~0.3 s per statement on some
  workers). Every response has `Server-Timing` (app / db / N queries / pool); `/health?slow=1` = that worker's last 40
  requests ≥ 1.5 s + `net` (private/public). Slow again → check these first.
  Dec 17: 'ensure' ALTER TABLE … ADD COLUMN IF NOT EXISTS took ACCESS EXCLUSIVE locks in every new process (deploy, test run)
  → all workers stalled 5–7 s; p01 `ddl_rewrite` turns them into SELECT 1 when the column / index exists. Running
  pytest (real DB) while the owner works was the trigger — prefer short targeted test runs.
- Apartments: 1 = 118 Hang Bac Hostel · 2 = 18 Hang Be · 506 = 25 Hoi Vu · 877 = 19 Tho Nhuom · **878 = Hàng Muối** (10/2 Hàng Muối,
  Booking 17866134 The Bridgeview Loft, 4 rooms, Dec 15 2026). Placement = `bookings.actual_apartment`
  (apartment id as text) — the only reliable apartment link; listing names / `room_id` are NOT (room_id 1 is a placeholder).
- Booking state: `booking_status` (cancelled/deleted = gone) + `checkin_status` ('confirmed' / 'cancelling' = Báo hủy / 'no_show').
  Money: `room_amount`, `collected_amount`, `collector` (LOC LE / THAO LE), `taxi_amount`. Commission is no longer used anywhere.
- Pictures for guests are stored IN THE DB (`template_images.image_data`, `booking_screenshots`) — Railway's disk is wiped on deploy.
- Revenue: one rule set in `core/revenue.py` (`build_overview`, `day_figures`) used by dashboard, month calendar and day page.

## Hard rules (owner decisions + safety)
- Claude never logs in to Booking.com or types the owner's passwords (re-login = the owner's own Tampermonkey script above). The extension is **read-only on Booking**: auto-clicks
  "Hiển thị số điện thoại" only once per opened booking (owner 17/11/2026; popup switch; never in ▶ runs / partner), never call Booking APIs, never scrape. It only TYPES into Booking's chat box; the owner presses Gửi.
- No bulk WhatsApp sending from a personal account. Partner-company phone numbers (tail `035640799`) are never a guest's phone.
- The owner creates / rotates API keys and passwords themselves (Gemini key is `GOOGLE_API_KEY` on Railway). Never paste secrets into chat.
- `/debug/env`, `/debug/local_postgres`, `/debug/db-config` return 404 unless env `DEBUG_ROUTES=1` (they printed DB settings).
- 🔒 **The whole web is PIN-locked on Railway** (p20 `_hp_gate`, owner Dec 5 2026): pages/APIs need cookie `hp_key`, given at
  `/khoa` for the "Riêng tôi" PIN (`chi_pin`). Open without it: `HP_OPEN_PREFIX` / `HP_OPEN_EXACT` (extension /api/ext/*, Zalo
  hooks, mail hook, /cal, /don-phong, shared /chi/xem, /diem-danh + /api/dd, tool downloads, /chay-ngay, /health, /static).
  **A new route called by a machine / shared link must be added there**, or it gets 401. Off locally + in tests
  (`HP_LOCK_FORCE` in tests/test_khoa.py); emergency off on Railway: variable `HP_LOCK=0`. Blocked paths: moi_settings `hp_denied`.
- Cancelled on Booking → `checkin_status='cancelling'` (Báo hủy, undoable), never hide a booking for good.
- UI: calm colours (black/grey/white; red = act now, amber = soon, green = done), phone-first, Vietnamese labels, few big buttons.
- Owner likes always-on automation (no on/off toggles) and wants work pushed directly; explain results simply in Vietnamese.
- Deployment: Dockerfile build (`python3 -u run.py` → gunicorn `app:app`); it COPYs app.py, run.py, core/, app_parts/, templates/,
  static/ … — a new top-level file/folder must be added to the Dockerfile or it never reaches Railway.
