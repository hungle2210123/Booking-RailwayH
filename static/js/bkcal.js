/* 🏷️ Giá & phòng Booking (owner Dec 13 2026). BkCal.button() = the one button (/moi day view, /may-tinh) · BkCal.open() =
 * the sheet. v2 (owner Dec 13 09:30: "thao tác nhanh gọn nhất, đừng rườm rà"): the last property opens by itself and shows
 * its Booking calendar as a small grid — room types × 14 days (price, còn n / Hết / Đóng, as last read from Booking).
 * Tap a day = that night; tap a 2nd day of the same room = the nights between. Then ONE button: Đóng · Mở · Đổi giá ·
 * Phòng trống → one confirm (a price far from the current one asks a 2nd time) → /api/moi/bkcal → the home PC's Chrome
 * extension does it on Booking's "Lịch" page, reads the calendar back, the Zalo bot reports. A property never read is read
 * by itself. Closed properties are hidden (server list bkcal_hidden; "Chỗ nghỉ đã đóng" at the bottom).
 * v3 (owner Dec 13 evening: "xem ngày mai căn Hội Vũ có bao nhiêu khách trả, trên app đã có mấy khách book … giám sát, bao
 * quát … mở trước những ngày hoặc giảm giá"): a row "🏠 Trong app" over the room types = the apartment behind this Booking
 * property as the APP knows it (every channel, the vacancy rules): rooms with guests / rooms, ↓ arrivals ↑ check-outs;
 * tap = that day's guests. Compared with Booking's own numbers: red = Booking sells more than the free rooms (double
 * booking risk → Đóng), amber = free rooms Booking does not sell (→ Mở / lower the price); "Cần chú ý" lists those days.
 * A calendar read more than 3 h old is read again when the sheet opens.
 * v4 (owner Dec 14: "thay vì hiển thị những cái chữ khó nhìn … hiển thị giống như cái phần lịch đặt phòng nhưng mà nhỏ thôi,
 * để tôi biết là phòng nào đã có khách nào và phòng nào chưa có khách … lấy luôn cái giá mà được hiện tại đang hiển thị
 * trên booking"): under the Booking rows, the app's ROOMS as a small booking calendar on the SAME day columns (guest bars
 * from check-in afternoon to check-out morning, like the room calendar of /may-tinh; tap = the guest); a day of the 🏠 row
 * = one line per room (who sleeps there / free); 💲 the price a GUEST pays on Booking's public page now (2 adults, after
 * Genius / Late Escape …) in small blue under each price, read by the PC (job 'pub', chrome_extension/bkpub.js).
 * v5 (owner Dec 14 morning: "trên điện thoại tôi không thấy … giao diện của điện thoại cũng cần phải rõ ràng đầy đủ hơn,
 * thay vì là nó bị che mất vì không đủ, và tập trung vào những cái thứ quan trọng"): phone-first — no name column any more
 * (each row's name on its own line above its cells → ~7 days on a phone, names never cut), each cell = giá đặt / giá
 * khách trả (blue, same size) / còn, a legend above; the apartment's name on the property buttons; tap a day (header or
 * 🏠) = a clear table (Loại phòng · Giá đặt · Khách trả · Còn, deals under) + every room; today's opens by itself; the
 * Đóng / Mở / Giá panel and a guest's card stay docked at the bottom of the screen.
 * v6 (owner Dec 15 07:24: "phần phòng trong app này hiển thị quá nhiều, chỉ cần hiển thị 3 ngày hiện tại thôi … để có thể
 * nhìn bao quát hơn … dễ nhìn hơn, dễ nhận biết hơn, dễ quản lý hơn, chi tiết hơn"): the app's rooms leave the 14-day grid
 * for their own 3-day block under it (Hôm nay / Ngày mai / Ngày kia — the first 3 days of the page shown): a column = a
 * third of the screen, the room's number on the left, each day's ↓ arrivals ↑ check-outs and free rooms in its header,
 * bars with the whole name + nights + price a night + paid, a free night says "trống".
 * v7 (owner Dec 23: "lịch đang full hết rồi, nhưng khách vô tình hủy thì lịch vẫn mở ra … khi app full hết rồi thì tạo cho
 * tôi một cái nút … đóng tất cả các phòng luôn … phần lịch phòng khá rối … làm lại gọn hơn"): 🔴 card "App đã đầy — Booking
 * vẫn còn bán" (server GET ?full=1, every property, the pills carry a red count) with ONE button 🔒 Đóng hết phòng (every room
 * type Đóng on those nights, POST close_all); the day panel has the same button for its night. Tidier: one "↻ Đọc lại"
 * (calendar + guests' prices), a one-line legend, no "giảm giá" hints, "Lệnh gần đây" folded. */
(() => {
  let ov = null, D = null, S = {}, days = {}, app = null, pub = {}, FULL = {}, timer = 0, busy = false, msg = '', err = false, manage = false, autoRead = {}, autoPub = {};
  let start = new Date(Date.now() + 7 * 36e5).toISOString().slice(0, 10);       // today in Hà Nội (the server's today wins)
  const N = 14;
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const vnd = (n) => n == null || n === '' ? '' : Number(n).toLocaleString('vi-VN').replace(/,/g, '.') + 'đ';
  const kvnd = (n) => !n ? '' : n >= 1e6 ? (Math.round(n / 1e4) / 100).toString().replace('.', ',') + 'tr' : Math.round(n / 1000) + 'k';
  const pd = (s) => { const [y, m, d] = s.split('-').map(Number); return new Date(Date.UTC(y, m - 1, d)); };
  const ymd = (t) => t.toISOString().slice(0, 10);
  const add = (s, n) => ymd(new Date(pd(s).getTime() + n * 864e5));
  const dm = (s) => s ? +s.slice(8) + '/' + +s.slice(5, 7) : '';
  const WDN = ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7'];
  const wd = (s) => WDN[pd(s).getUTCDay()];
  const nights = () => S.from && S.to ? Math.round((pd(S.to) - pd(S.from)) / 864e5) + 1 : 0;
  const LS = 'bkcal_last';
  function css() {
    if (document.getElementById('bc-css')) return;
    const s = document.createElement('style');
    s.id = 'bc-css';
    s.textContent = `
      .bc-ov{position:fixed;inset:0;z-index:99980;background:rgba(14,21,37,.48);display:flex;align-items:flex-end;justify-content:center}
      .bc{background:#fff;width:100%;max-width:680px;max-height:94vh;max-height:94dvh;overflow-y:auto;overscroll-behavior:contain;border-radius:24px 24px 0 0;
          padding:14px 14px calc(18px + env(safe-area-inset-bottom));color:#0E1525;box-shadow:0 -10px 40px rgba(14,21,37,.25);box-sizing:border-box}
      @media(min-width:720px){.bc-ov{align-items:center}.bc{border-radius:20px}}
      .bc-top{display:flex;align-items:center;gap:10px}.bc-top div{flex:1;min-width:0}
      .bc-t{font-size:19px;font-weight:800}
      .bc-x{width:42px;height:42px;border-radius:12px;border:1px solid #E2E5EB;background:#fff;font-size:18px;font-weight:800;color:#0E1525;cursor:pointer;flex-shrink:0}
      .bc-props{display:flex;gap:6px;overflow-x:auto;margin:10px -14px 0;padding:0 14px 2px;scrollbar-width:none}.bc-props::-webkit-scrollbar{display:none}
      .bc-p{flex-shrink:0;min-height:40px;border-radius:999px;border:1.5px solid #E2E5EB;background:#fff;color:#0E1525;font:inherit;font-size:13px;font-weight:700;padding:0 14px;cursor:pointer;white-space:nowrap}
      .bc-p.on{border-color:#0E1525;background:#0E1525;color:#fff}
      .bc-sub{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-top:10px;font-size:12px;color:#64748B}
      .bc-sub a{color:#1D4ED8;font-weight:700;cursor:pointer;white-space:nowrap}.bc-sub a.old{color:#B45309}
      .bc-nav{display:flex;gap:4px}.bc-nav button{width:34px;height:30px;border-radius:9px;border:1px solid #E2E5EB;background:#fff;font-size:15px;font-weight:800;cursor:pointer;color:#0E1525}
      .bc-gridw{overflow-x:auto;margin:6px -14px 0;padding:0 14px;-webkit-overflow-scrolling:touch}
      .bc-g{border-collapse:separate;border-spacing:3px;margin-left:-3px}
      .bc-g tr.lh td{padding:8px 0 1px}.bc-g tr.lh.sec td{padding-top:14px}
      .bc-lab{position:sticky;left:0;display:inline-block;max-width:min(640px,calc(100vw - 44px));overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:13px;font-weight:800;color:#0E1525;vertical-align:bottom}
      .bc-lab small{font-size:11.5px;font-weight:600;color:#64748B}.bc-lab small.cl{color:#B91C1C;font-weight:800}.bc-lab small.fr{color:#15803D;font-weight:700}
      tr.sec .bc-lab{font-size:13.5px;border-top:2px solid #0E1525;padding-top:6px}
      .bc-g th{cursor:pointer;border-radius:9px;padding:3px 0 !important}.bc-g th.on{background:#0E1525;color:#fff}
      .bc-g th{font-size:11px;font-weight:700;color:#64748B;text-align:center;line-height:1.2;padding:0 0 2px;min-width:52px}
      .bc-g th.we{color:#B45309}
      .bc-c{width:52px;height:46px;border-radius:9px;border:1px solid #E4E7ED;background:#fff;color:#0E1525;font:inherit;padding:0;cursor:pointer;display:flex;flex-direction:column;align-items:center;justify-content:center;line-height:1.15}
      .bc-c b{font-size:12.5px;font-weight:800}.bc-c small{font-size:10.5px;font-weight:700;color:#15803D}
      .bc-c.so{background:#FEF2F2;border-color:#FCA5A5}.bc-c.so small{color:#B91C1C}
      .bc-c.cl{background:#F1F5F9;border-color:#CBD5E1;color:#64748B}.bc-c.cl small{color:#475569}
      .bc-c.un small{color:#94A3B8}
      .bc-c.ap{background:#F8FAFC}.bc-c.ap small{color:#475569}
      .bc-c.full{background:#E2E8F0}.bc-c.full small{color:#334155}
      .bc-c.risk{border:2px solid #DC2626}.bc-c.gap{border:2px solid #F59E0B}
      .bc-c.sel{background:#0E1525;border-color:#0E1525;color:#fff}.bc-c.sel small{color:#CBD5E1}
      .bc-att{margin-top:8px;font-size:12.5px;line-height:1.5;border-radius:12px;background:#F8FAFC;padding:7px 10px}
      .bc-att div{display:flex;flex-wrap:nowrap;gap:4px;align-items:center;margin:3px 0;overflow-x:auto;scrollbar-width:none;white-space:nowrap}
      .bc-att div::-webkit-scrollbar{display:none}
      .bc-att button{flex-shrink:0;border:1px solid #E2E5EB;background:#fff;border-radius:999px;font:inherit;font-size:12px;font-weight:800;padding:2px 9px;cursor:pointer;color:#0E1525}
      .bc-att .r{border-color:#FCA5A5;color:#B91C1C}.bc-att .a{border-color:#FCD34D;color:#92400E}
      .bc-day{font-size:13px;line-height:1.5;margin-top:8px}.bc-day b{color:#0E1525}
      .bc-day .ln{border-top:1px solid #EEF0F3;padding:5px 0}.bc-day .ln:first-child{border-top:none}
      .bc-flag{margin-top:8px;font-size:12.5px;font-weight:700;border-radius:10px;padding:6px 9px;line-height:1.45}
      .bc-flag.r{background:#FEF2F2;color:#B91C1C}.bc-flag.a{background:#FFFBEB;color:#92400E}.bc-flag.b{background:#EFF6FF;color:#1D4ED8}
      .bc-hint{font-size:12.5px;color:#64748B;margin-top:8px;line-height:1.45}
      .bc-act{border:1.5px solid #0E1525;border-radius:16px;padding:10px 12px;margin-top:10px}
      .bc-act-h{display:flex;justify-content:space-between;align-items:flex-start;gap:8px;font-size:14px;line-height:1.4}
      .bc-act-h small{display:block;font-size:12px;color:#64748B;font-weight:600}
      .bc-act-h button{border:none;background:none;color:#64748B;font:inherit;font-size:12.5px;font-weight:700;cursor:pointer;text-decoration:underline;white-space:nowrap}
      .bc-row2{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:10px}
      .bc-b{min-height:48px;border-radius:12px;border:1.5px solid #E2E5EB;background:#fff;color:#0E1525;font:inherit;font-size:14px;font-weight:800;cursor:pointer;padding:0 10px}
      .bc-b.dark{background:#0E1525;border-color:#0E1525;color:#fff}.bc-b.red{border-color:#FCA5A5;color:#B91C1C}
      .bc-b:disabled{opacity:.45;cursor:default}
      .bc-line{display:flex;gap:8px;align-items:center;margin-top:8px}
      .bc-line label{font-size:12.5px;font-weight:700;color:#475569;width:78px;flex-shrink:0;line-height:1.2}
      .bc-line input{flex:1;min-width:0;min-height:48px;border-radius:12px;border:1.5px solid #E2E5EB;padding:0 10px;font:inherit;font-size:17px;font-weight:800;color:#0E1525}
      .bc-step{display:flex;align-items:center;gap:6px;flex:1}.bc-step button{width:44px;height:44px;border-radius:12px;border:1.5px solid #E2E5EB;background:#fff;font-size:20px;font-weight:800;cursor:pointer;color:#0E1525}
      .bc-step b{min-width:28px;text-align:center;font-size:18px}
      .bc-line .bc-b{flex-shrink:0;min-width:92px}
      .bc-msg{margin-top:10px;font-size:13px;font-weight:700;color:#15803D;line-height:1.45}.bc-msg.err{color:#B91C1C}
      .bc-run{margin-top:10px;font-size:12.5px;font-weight:700;color:#92400E;background:#FFFBEB;border:1px solid #FCD34D;border-radius:10px;padding:7px 10px;line-height:1.45}
      .bc-empty{font-size:13px;color:#64748B;background:#F8FAFC;border-radius:12px;padding:10px 12px;line-height:1.5;margin-top:10px}
      .bc-h{font-size:11px;font-weight:800;letter-spacing:1px;color:#64748B;margin:16px 0 4px;text-transform:uppercase}
      .bc-job{display:flex;gap:8px;align-items:flex-start;border-top:1px solid #EEF0F3;padding:7px 0;font-size:12.5px;line-height:1.45;color:#334155}
      .bc-job div{flex:1;min-width:0}.bc-job b{color:#0E1525}
      .bc-job button{min-height:34px;border-radius:10px;border:1px solid #E2E5EB;background:#fff;font:inherit;font-size:12.5px;font-weight:800;padding:0 10px;cursor:pointer}
      .bc-tag{display:inline-block;font-size:11px;font-weight:800;border-radius:999px;padding:1px 8px}
      .bc-tag.red{background:#FEF2F2;color:#B91C1C}.bc-tag.amb{background:#FFFBEB;color:#92400E}.bc-tag.grn{background:#F0FDF4;color:#15803D}.bc-tag.gry{background:#F1F5F9;color:#475569}
      .bc-more{display:block;margin-top:12px;font-size:12.5px;font-weight:700;color:#64748B;cursor:pointer;text-decoration:underline}
      .bc-g td{padding:0}
      .bc-c i{font-style:normal;font-size:12.5px;font-weight:800;color:#1D4ED8;line-height:1.15}.bc-c i.no{color:#B45309;font-size:9.5px}
      .bc-g.pubon .bc-c{height:58px}.bc-c.sel i{color:#BFDBFE}
      .bc-bar{position:absolute;height:24px;border-radius:7px;border:none;font:inherit;padding:0 5px;cursor:pointer;display:flex;flex-direction:column;justify-content:center;align-items:flex-start;overflow:hidden;text-align:left;line-height:1.1;white-space:nowrap;box-sizing:border-box}
      .bc-bar b{font-size:11px;font-weight:800;max-width:100%;overflow:hidden;text-overflow:ellipsis}
      .bc-bar small{font-size:9.5px;font-weight:700;opacity:.92;max-width:100%;overflow:hidden;text-overflow:ellipsis}
      .bc-bar.unc{background:#FFFBEB !important;color:#92400E !important;box-shadow:inset 0 0 0 1.5px #F59E0B !important}
      .bc-bar.pd{background:#fff !important;color:#92400E !important;box-shadow:inset 0 0 0 1.5px #F59E0B !important;border:1.5px dashed #F59E0B}
      .bc-bar.past{background:#E5E7EB !important;color:#475569 !important;box-shadow:none !important}
      .bc-bar.clash{box-shadow:inset 0 0 0 2px #DC2626 !important}
      .bc-bar.on{outline:2.5px solid #0E1525;outline-offset:1px;z-index:1}
      .bc-leg{display:flex;flex-wrap:wrap;gap:2px 10px;align-items:center;font-size:12px;font-weight:700;color:#334155;margin-top:8px;line-height:1.4}
      .bc-leg span{display:inline-flex;align-items:center;gap:4px}.bc-leg i{font-style:normal;color:#1D4ED8;font-weight:800}.bc-leg u{text-decoration:none;color:#15803D}
      .bc-leg small{flex-basis:100%;font-size:11.5px;font-weight:600;color:#64748B}
      .bc-pn{font-size:12px;color:#64748B;margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
      .bc-bt{width:100%;border-collapse:collapse;font-size:13px;margin-top:2px}
      .bc-bt th{font-size:11px;font-weight:700;color:#64748B;text-align:right;padding:4px 0 4px 6px;white-space:nowrap}.bc-bt th:first-child{text-align:left;padding-left:0}
      .bc-bt td{border-top:1px solid #EEF0F3;padding:7px 0 7px 6px;vertical-align:top;line-height:1.35}.bc-bt td:first-child{padding-left:0}
      .bc-bt td.n{text-align:right;white-space:nowrap;font-weight:800}.bc-bt td.n s{display:block;font-weight:600}
      .bc-bt td small{display:block;font-size:11.5px;font-weight:600;color:#64748B;margin-top:1px}
      .bc-bt tr.t{cursor:pointer}.bc-bt td.ok{color:#15803D}.bc-bt td.no{color:#B91C1C}.bc-bt td.cl{color:#64748B}
      .bc-dock{position:sticky;bottom:0;z-index:6;background:#fff;padding:6px 0 env(safe-area-inset-bottom);margin-top:4px}
      .bc-dock .bc-act{margin-top:0;box-shadow:0 -8px 22px rgba(14,21,37,.20);background:#fff}
      .bc-rl{display:grid;grid-template-columns:84px 1fr;gap:8px;align-items:baseline;border-top:1px solid #EEF0F3;padding:5px 0;font-size:12.5px;line-height:1.45}
      .bc-rl:first-child{border-top:none}
      .bc-rl>span:first-child{font-weight:800;font-size:12px;color:#334155;overflow:hidden;text-overflow:ellipsis}
      .bc-rl .f{color:#15803D;font-weight:700}.bc-rl .o{color:#64748B}.bc-rl .i{color:#1D4ED8}.bc-rl .m{color:#64748B;font-size:11.5px}
      .bc s{color:#94A3B8;font-size:11px}.bc .pb{color:#1D4ED8;font-weight:800}.bc .tg{color:#64748B;font-size:11.5px}
      .bc-sum{display:flex;flex-wrap:wrap;gap:4px 12px;font-size:12px;font-weight:700;color:#475569;margin-top:2px}
      .bc-box{border:1px solid #EEF0F3;border-radius:12px;padding:2px 10px;margin-top:8px}
      .bc-boxh{font-size:11px;font-weight:800;letter-spacing:.6px;color:#64748B;text-transform:uppercase;margin-top:10px}
      .bc-r3{margin-top:14px;border-top:2px solid #0E1525;padding-top:8px}
      .bc-r3h{font-size:14px;font-weight:800;line-height:1.35}.bc-r3h small{display:block;font-size:11.5px;font-weight:600;color:#64748B}
      .bc-r3r{display:flex;gap:6px;align-items:stretch;padding:3px 0}.bc-r3r.rm+.bc-r3r.rm,.bc-r3r.pd1{border-top:1px solid #EEF0F3}
      .bc-r3n{width:42px;flex-shrink:0;display:flex;flex-direction:column;justify-content:center;font-size:14px;font-weight:800;line-height:1.15;color:#0E1525;overflow-wrap:anywhere}
      .bc-r3n small{font-size:10.5px;font-weight:800;color:#B91C1C}.bc-r3n.pd{font-size:11.5px;color:#92400E}
      .bc-r3s{position:relative;flex:1;min-width:0}
      .bc-r3d{display:grid;grid-template-columns:repeat(3,1fr);gap:4px;flex:1;min-width:0}
      .bc-r3d button{border:1px solid #E4E7ED;background:#fff;border-radius:10px;padding:5px 2px;font:inherit;color:#0E1525;cursor:pointer;line-height:1.25;display:flex;flex-direction:column;align-items:center;min-width:0}
      .bc-r3d b{font-size:13.5px;font-weight:800}.bc-r3d span{font-size:11px;font-weight:700;color:#64748B}
      .bc-r3d small{font-size:11px;font-weight:800;white-space:nowrap}.bc-r3d small.r3f{color:#15803D}.bc-r3d small.r3o{color:#475569}.bc-r3d small.r3x{color:#B91C1C}
      .bc-r3d button.td{background:#EEF4FF;border-color:#BFDBFE}.bc-r3d button.we span{color:#B45309}
      .bc-r3d button.on{background:#0E1525;border-color:#0E1525;color:#fff}.bc-r3d button.on span,.bc-r3d button.on small{color:#E2E8F0}
      .bc-s3{position:absolute;top:1px;bottom:1px;border-radius:9px;background:#F8FAFC;display:flex;align-items:center;justify-content:flex-end;padding-right:7px;box-sizing:border-box;font-style:normal;font-size:11.5px;font-weight:700;color:#15803D}
      .bc-s3.we{background:#FDF8F1}.bc-s3.td{background:#EEF4FF}.bc-s3.sel{background:#DBEAFE}
      .bc-dot{display:inline-block;min-width:18px;height:18px;line-height:18px;border-radius:9px;background:#DC2626;color:#fff;font-size:11px;font-weight:800;text-align:center;margin-left:6px;padding:0 4px;vertical-align:1px}
      .bc-p.on .bc-dot{background:#F87171}
      .bc-full{margin-top:10px;border:2px solid #DC2626;border-radius:16px;padding:10px 12px;background:#FEF2F2}
      .bc-fh{font-size:14.5px;font-weight:800;color:#991B1B}
      .bc-fd{display:flex;gap:6px;overflow-x:auto;margin:8px 0 2px;scrollbar-width:none}.bc-fd::-webkit-scrollbar{display:none}
      .bc-fd button{flex-shrink:0;border:1.5px solid #FCA5A5;background:#fff;border-radius:10px;font:inherit;font-size:13px;font-weight:800;color:#991B1B;padding:4px 10px;cursor:pointer;line-height:1.25}
      .bc-fd button small{display:block;font-size:10.5px;font-weight:700;color:#B91C1C}
      .bc-b.bc-fb{display:block;width:100%;margin-top:8px;background:#DC2626;border-color:#DC2626;color:#fff;font-size:15px;min-height:50px}
      .bc-fs{font-size:12px;font-weight:600;color:#7F1D1D;margin-top:6px;line-height:1.4}
      .bc-flag.g{background:#F0FDF4;color:#166534}
      .bc-jobs summary{font-size:11px;font-weight:800;letter-spacing:1px;color:#64748B;margin:16px 0 4px;text-transform:uppercase;cursor:pointer}
      .bc-bar.b3{height:36px;border-radius:9px;padding:0 7px}.bc-bar.b3 b{font-size:12.5px}.bc-bar.b3 small{font-size:10.5px;margin-top:1px}.bc-bar.b3.hf{padding:0 4px}.bc-bar.b3.hf b{font-size:11.5px}`;
    document.head.appendChild(s);
  }
  const live = () => (D && D.props || []).filter((p) => !p.hidden);
  // 💲 v4: the public page as a guest saw it — {room_id: {day: {avail, price, was, left, name, rates: [...], read_at}}}
  const pubOf = (rid, d) => (pub[rid] || {})[d] || null;
  const pubTag = (r) => r.nonref ? 'không hoàn tiền' : r.free ? 'hủy miễn phí' : r.pay_at ? 'trả tại chỗ' : (r.plan || '');
  const dealsOf = (q) => [...new Set((q.rates || []).flatMap((r) => (r.deals || []).map((z) => String(z.n || '').replace(/ discount$/i, '').replace(/ Deal$/i, ''))))].filter(Boolean);
  function pubText(q) {                 // one room type, one night: every rate plan (cheapest first) + the deals
    if (!q) return '';
    if (!q.avail) return '<span class="o">khách không đặt được đêm này</span>';
    const rs = (q.rates || []).slice().sort((a, b) => a.now - b.now);
    const dl = dealsOf(q), off = rs.length && rs[0].off;
    return rs.map((r) => `<span class="pb">${kvnd(r.now)}</span>${r.was ? ` <s>${kvnd(r.was)}</s>` : ''} <span class="tg">${esc(pubTag(r))}</span>`).join(' · ')
      + (dl.length ? ` <span class="tg">(${off ? '−' + off + '%: ' : ''}${esc(dl.join(' + '))})</span>` : '');
  }
  const pubRead = (ds) => { let t = ''; Object.values(pub).forEach((m) => ds.forEach((d) => { const q = m[d]; if (q && q.read_iso > t) t = q.read_iso; })); return t; };
  const pubAt = (ds) => { let t = '', at = ''; Object.values(pub).forEach((m) => ds.forEach((d) => { const q = m[d]; if (q && q.read_iso > t) { t = q.read_iso; at = q.read_at; } })); return at; };
  const gList = () => app ? Object.entries(app.guests || {}).map(([id, g]) => ({ id, ...g })) : [];
  const roomOf = (g) => g.placed && g.no && (app.rooms || []).some((r) => r.no === g.no) ? g.no : 0;      // 0 = no room yet
  const sleeps = (g, d) => g.ci <= d && d < g.co && !g.du;
  const prop = () => live().find((p) => p.hotel_id === S.hid);
  const room = () => (prop() && prop().rooms || []).find((r) => r.room_id === S.rid);
  const short = (n) => String(n || '').length > 26 ? String(n).slice(0, 25) + '…' : String(n || '');
  const cell = (rid, d) => (days[rid] || {})[d] || null;
  const selDays = () => { const o = []; if (!S.from) return o; for (let s = S.from; s <= S.to; s = add(s, 1)) o.push(s); return o; };
  const cur = () => selDays().map((d) => cell(S.rid, d)).filter(Boolean);
  function nowOf() {
    const c = cur(), ps = c.map((x) => x.price).filter(Boolean);
    return { pmin: ps.length ? Math.min(...ps) : null, pmax: ps.length ? Math.max(...ps) : null,
      sells: [...new Set(c.map((x) => x.to_sell).filter((x) => x != null))], sts: [...new Set(c.map((x) => x.status).filter(Boolean))] };
  }
  const priceRange = (n) => n.pmin == null ? 'chưa biết' : n.pmin === n.pmax ? vnd(n.pmin) : vnd(n.pmin) + ' – ' + vnd(n.pmax);
  const STN = { open: 'Đặt được', soldout: 'Hết phòng', closed: 'Đóng' };
  const sellOf = (n) => S.sell != null ? S.sell : (n.sells.length === 1 ? n.sells[0] : 1);
  // Booking's rooms still for sale that day. "Phòng để bán" (to_sell) IS what is left: Booking lowers it by itself at each
  // booking ("Đã bán hết" = 0; the real page of 20/12: Bookable, to sell 1, net booked 1) — never minus booked again.
  // null = not read for every room
  function bkSell(p, d) {
    let n = 0;
    for (const r of p.rooms) {
      const x = cell(r.room_id, d);
      if (!x) return null;
      if (!x.status) { if (x.to_sell === 0) continue; return null; }    // no bar read (e.g. the first day): 0 to sell = none
      if (x.status === 'open') { if (x.to_sell == null) return null; n += Math.max(0, x.to_sell); }
    }
    return n;
  }
  // the app's day vs Booking's: 'risk' = Booking sells more rooms than are free · 'gap' = free rooms Booking does not sell
  // · 'low' = within a week, half the rooms or more still free (a lower price may help)
  // guests needing a room of this apartment that night = placed + waiting (unplaced guests of this property, unconfirmed
  // arrivals) — what the owner asks: "trên app đã có mấy khách book"
  const booked = (a) => a.occ + a.pend.length;
  function flag(p, d) {
    const a = app && app.days[d];
    if (!a) return null;
    const room = a.total - booked(a), bk = bkSell(p, d);
    if (bk == null) return null;
    if (bk > Math.max(room, 0)) return { k: 'risk', room, bk };
    if (room > 0 && bk === 0) return { k: 'gap', room, bk };
    if (room > 0 && room * 2 >= a.total && d <= add(D.today, 6)) return { k: 'low', room, bk };
    return { k: '', room, bk };
  }
  // v5: a row's name on its own line above its cells (sticky on the left while the days scroll) — never cut on a phone
  const lab = (n, html, cls) => `<tr class="lh ${cls || ''}"><td colspan="${n}"><span class="bc-lab">${html}</span></td></tr>`;
  function appRow(p, ds) {
    if (!app) return '';
    return lab(ds.length, `🏠 Trong app <small>khách / ${app.apt.total} phòng · ↓ đến ↑ trả · chạm = chi tiết</small>`, 'ap')
      + '<tr data-row="app">' + ds.map((d) => {
        const a = app.days[d];
        if (!a) return '<td><button type="button" class="bc-c ap un" disabled><b>—</b><small>·</small></button></td>';
        const f = flag(p, d), mv = [a.arr.length ? '↓' + a.arr.length : '', a.dep.length ? '↑' + a.dep.length : ''].filter(Boolean).join(' ');
        const n = booked(a), fr = Math.max(a.total - n, 0);
        const k = ['ap', fr === 0 ? 'full' : '', f && f.k !== 'low' ? f.k : '', S.day === d ? 'sel' : ''].join(' ');
        return `<td><button type="button" class="bc-c ${k}" onclick="BkCal.day('${d}')" aria-label="Trong app ${wd(d)} ${dm(d)}"><b>${n}/${a.total}</b><small>${mv || (fr ? 'trống ' + fr : n > a.total ? 'quá ' + (n - a.total) : 'đầy')}</small></button></td>`;
      }).join('') + '</tr>';
  }
  // 🔒 v7: nights where the app is full but Booking still sells (server _bkcal_full, every property) → ONE button
  const fullOf = (hid) => (FULL[hid] || []);
  const fullTodo = (hid) => fullOf(hid).filter((x) => !x.queued);
  function fullHtml(p) {
    const l = fullOf(p.hotel_id), todo = l.filter((x) => !x.queued), q = l.filter((x) => x.queued);
    if (!l.length) return '';
    const old = !p.read_iso || Date.now() - Date.parse(p.read_iso) > 3 * 36e5;
    let h = '<div class="bc-full"><div class="bc-fh">🔴 App đã đầy — Booking vẫn còn bán</div>';
    if (todo.length) h += `<div class="bc-fd">${todo.map((x) => `<button type="button" onclick="BkCal.go('${x.d}')">${wd(x.d)} ${dm(x.d)}<small>Booking bán ${x.bk}</small></button>`).join('')}</div>
      <button type="button" class="bc-b bc-fb" ${busy ? 'disabled' : ''} onclick="BkCal.closeAll('${todo.map((x) => x.d).join(',')}')">🔒 Đóng hết phòng · ${todo.length} ngày</button>
      <div class="bc-fs">Đóng mọi loại phòng của căn này trên Booking những ngày trên — không ai đặt thêm được.${old ? ` Số Booking đọc lúc ${esc(p.read_at || '?')}.` : ''}</div>`;
    if (q.length) h += `<div class="bc-fs">⏳ Máy tính đang đóng: ${q.map((x) => wd(x.d) + ' ' + dm(x.d)).join(', ')}</div>`;
    return h + '</div>';
  }
  function attHtml(p) {
    if (!app) return '';
    const fd = new Set(fullOf(p.hotel_id).map((x) => x.d));
    const ds = Object.keys(app.days).sort(), out = { risk: [], gap: [] };
    ds.forEach((d) => { const f = flag(p, d); if (f && out[f.k] && !(f.k === 'risk' && fd.has(d))) out[f.k].push(d); });
    const chips = (list, c) => list.slice(0, 8).map((d) => `<button type="button" class="${c}" onclick="BkCal.go('${d}')">${wd(d)} ${dm(d)}</button>`).join('') + (list.length > 8 ? ` +${list.length - 8}` : '');
    let h = '';
    if (out.risk.length) h += `<div>🔴 Booking còn bán nhiều hơn phòng trống: ${chips(out.risk, 'r')}</div>`;
    if (out.gap.length) h += `<div>🟡 Còn trống mà Booking không bán: ${chips(out.gap, 'a')}</div>`;
    const old = !p.read_iso || Date.now() - Date.parse(p.read_iso) > 3 * 36e5;
    return h ? `<div class="bc-att"><b>Cần chú ý</b>${old ? ` <span style="color:#B45309">(số Booking đọc lúc ${esc(p.read_at || '?')} — có thể đã khác)</span>` : ''}${h}</div>` : '';
  }
  function dayHtml(p) {
    const d = S.day, a = app && app.days[d];
    if (!a) return '';
    const fl = flag(p, d), gs = gList(), nb = booked(a);
    let h = `<div class="bc-act bc-dayc"><div class="bc-act-h"><div><b>🏠 ${esc(app.apt.name)} · ${wd(d)} ${dm(d)}</b>
        <small>${nb}/${a.total} phòng có khách · trống ${Math.max(a.total - nb, 0)}${a.arr.length ? ' · ↓ ' + a.arr.length + ' đến' : ''}${a.dep.length ? ' · ↑ Trả phòng: ' + a.dep.length : ''}</small></div>
        <button type="button" onclick="BkCal.clear()">Đóng</button></div>`;
    const bkn = bkSell(p, d), full = nb >= a.total;
    if (full && bkn !== 0 && d >= D.today) h += `<div class="bc-flag r">⚠️ App đã đầy${bkn ? ` mà Booking còn bán ${bkn} phòng` : ' (chưa đọc được số Booking đêm này)'} — dễ nhận trùng khách.
        <button type="button" class="bc-b bc-fb" ${busy ? 'disabled' : ''} onclick="BkCal.closeAll('${d}')">🔒 Đóng hết phòng đêm này</button></div>`;
    else if (full && bkn === 0) h += '<div class="bc-flag g">✓ App đầy · Booking không còn bán đêm này</div>';
    else if (fl && fl.k === 'risk') h += `<div class="bc-flag r">⚠️ Booking còn bán ${fl.bk} phòng nhưng app chỉ còn trống ${Math.max(fl.room, 0)} — dễ nhận trùng khách. Chạm 1 loại phòng ở bảng dưới → 🔒 Đóng.</div>`;
    else if (fl && fl.k === 'gap') h += `<div class="bc-flag a">💡 App còn trống ${fl.room} phòng mà Booking không bán — chạm 1 loại phòng ở bảng dưới → 🔓 Mở bán.</div>`;
    const nm = (g) => `<a onclick="BkCal.g('${esc(g.id)}')" style="cursor:pointer"><b>${esc(g.name)}</b></a>`;
    const line = (label, mine) => {
      const out = mine.filter((g) => g.co === d && !g.du), stay = mine.filter((g) => sleeps(g, d)), day = mine.filter((g) => g.du && g.ci === d);
      const ps = out.map((g) => `<span class="o">↑ ${nm(g)} trả sáng</span>`);
      stay.forEach((g) => ps.push(g.ci === d ? `<span class="i">↓ ${nm(g)} đến</span> <span class="m">${g.nights} đêm → ${dm(g.co)}</span>`
        : `🛏️ ${nm(g)} <span class="m">đêm ${Math.round((pd(d) - pd(g.ci)) / 864e5) + 1}/${g.nights} · trả ${dm(g.co)}</span>`));
      day.forEach((g) => ps.push(`☀ ${nm(g)} <span class="m">trong ngày</span>`));
      if (!stay.length) ps.push('<span class="f">○ trống đêm nay</span>');
      return `<div class="bc-rl"><span>${esc(label)}</span><span>${ps.join(' · ')}</span></div>`;
    };
    h += '<div class="bc-boxh">Từng phòng đêm này</div><div class="bc-box">' + (app.rooms || []).map((r) => line(r.name, gs.filter((g) => roomOf(g) === r.no))).join('');
    const wait = gs.filter((g) => !roomOf(g) && (sleeps(g, d) || g.ci === d));
    if (wait.length) h += `<div class="bc-rl"><span style="color:#92400E">⏳ Chưa xếp</span><span>${wait.map((g) => `${nm(g)} <span class="m">${esc(g.room || '')} · ${g.nights} đêm${g.placed ? '' : ' · chưa vào căn'}</span>`).join(' · ')}</span></div>`;
    h += '</div>';
    const bk = bkSell(p, d);
    h += `<div class="bc-boxh">Booking đêm này${bk != null ? ` — còn bán ${bk}, app trống ${Math.max(a.total - nb, 0)}` : ''}</div>`
      + '<table class="bc-bt"><tr><th>Loại phòng</th><th>Giá đặt</th><th>Khách trả</th><th>Còn</th></tr>' + p.rooms.map((r) => {
        const x = cell(r.room_id, d), left = x && x.to_sell != null ? Math.max(0, x.to_sell) : null;
        const [st, sc] = !x ? ['?', ''] : x.status === 'closed' ? ['Đóng', 'cl'] : x.status === 'soldout' || left === 0 ? ['Hết', 'no'] : [left == null ? '?' : String(left), 'ok'];
        const q = pubOf(r.room_id, d), rs = q && q.avail ? (q.rates || []).slice().sort((u, v) => u.now - v.now) : [], top = rs[0];
        const note = !q ? '' : !top ? 'khách không đặt được đêm này' : [top.off ? '−' + top.off + '% ' + dealsOf(q).join(' + ') : dealsOf(q).join(' + '), pubTag(top),
          ...rs.slice(1).map((z) => 'gói ' + kvnd(z.now) + ' ' + pubTag(z))].filter(Boolean).join(' · ');
        return `<tr class="t" onclick="BkCal.tap('${esc(r.room_id)}','${d}')"><td><b>${esc(r.name)}</b>${note ? `<small>${esc(note)}</small>` : ''}</td>
          <td class="n">${x && x.price ? kvnd(x.price) : '—'}</td><td class="n pb">${top ? kvnd(top.now) + (top.was ? `<s>${kvnd(top.was)}</s>` : '') : '—'}</td><td class="n ${sc}">${st}</td></tr>`;
      }).join('') + '</table>';
    h += p.rooms.some((r) => pubOf(r.room_id, d)) ? '<div class="bc-hint">Chạm 1 dòng → Đóng / Mở / Đổi giá / Phòng trống cho đêm này.</div>'
      : '<div class="bc-hint">💲 Chưa có giá khách trả cho đêm này — bấm "↻ Đọc giá khách" ở trên. Chạm 1 dòng → Đóng / Mở / Đổi giá.</div>';
    return h + '</div>';
  }
  function gridHtml(p) {
    const ds = Array.from({ length: N }, (_, i) => add(start, i)), n = ds.length;
    const pon = p.rooms.some((r) => ds.some((d) => pubOf(r.room_id, d)));
    let h = `<div class="bc-gridw"><table class="bc-g ${pon ? 'pubon' : ''}"><tr>` + ds.map((d) => `<th class="${/CN|T7/.test(wd(d)) ? 'we' : ''} ${S.day === d ? 'on' : ''}" onclick="BkCal.day('${d}')">${wd(d)}<br>${dm(d)}</th>`).join('') + '</tr>' + appRow(p, ds);
    p.rooms.forEach((r) => {
      h += lab(n, esc(r.name)) + `<tr data-rid="${esc(r.room_id)}">` + ds.map((d) => {
        const x = cell(r.room_id, d), sel = S.rid === r.room_id && S.from && d >= S.from && d <= S.to;
        const left = x && x.to_sell != null ? Math.max(0, x.to_sell) : null;          // to sell = what is left
        const k = !x ? 'un' : x.status === 'closed' ? 'cl' : x.status === 'soldout' || left === 0 ? 'so' : '';
        const sub = !x ? '·' : x.status === 'closed' ? 'Đóng' : x.status === 'soldout' || left === 0 ? 'Hết' : left != null ? 'còn ' + left : '';
        const q = pubOf(r.room_id, d), sells = x && x.status !== 'closed' && x.status !== 'soldout' && left !== 0;
        const gp = q && q.avail && q.price ? `<i>${kvnd(q.price)}</i>` : q && !q.avail && sells ? '<i class="no">không bán</i>' : '';
        return `<td><button type="button" class="bc-c ${k} ${sel ? 'sel' : ''}" onclick="BkCal.tap('${esc(r.room_id)}','${d}')" aria-label="${esc(r.name)} ${wd(d)} ${dm(d)}"><b>${x && x.price ? kvnd(x.price) : '—'}</b>${gp}<small>${sub}</small></button></td>`;
      }).join('') + '</tr>';
    });
    return h + '</table></div>' + r3Html();
  }
  // 🛏️ v6: the app's rooms as their own 3-day booking calendar under the grid (owner Dec 15: "chỉ cần hiển thị 3 ngày").
  // Columns = CSS grid of 3 with a 4 px gap; a bar's ends are fractions of the strip (exact at any width): check-in
  // afternoon (½) → check-out morning (½), a day-use guest = that day's morning.
  const R3 = 3, G3 = 4, H3 = 40;
  function r3Html() {
    if (!app || !(app.rooms || []).length) return '';
    const n = R3, ds = Array.from({ length: n }, (_, i) => add(start, i)), s0 = ds[0], last = ds[n - 1], today = D.today;
    const ix = (d) => Math.round((pd(d) - pd(s0)) / 864e5);
    const at = (f) => `calc((100% + ${G3}px) * ${(f / n).toFixed(5)} - ${G3 / 2}px)`;
    const selD = (d) => S.day === d || (S.from && d >= S.from && d <= S.to);
    const word = (d) => d === today ? 'Hôm nay' : d === add(today, 1) ? 'Ngày mai' : d === add(today, 2) ? 'Ngày kia' : '';
    const col = (app.apt && app.apt.color) || '#475569';
    const gs = gList().filter((g) => g.co >= s0 && g.ci <= last && !(g.co === s0 && g.du));
    const lanes = (list) => {
      const L = [];
      list.slice().sort((x, y) => (x.ci < y.ci ? -1 : x.ci > y.ci ? 1 : 0)).forEach((g) => {
        const end = g.du ? g.ci : g.co, l = L.find((e) => e.end <= g.ci);
        if (l) { l.gs.push(g); l.end = end; } else L.push({ end, gs: [g] });
      });
      return L;
    };
    const slots = (free) => ds.map((d, k) => `<i class="bc-s3 ${/CN|T7/.test(wd(d)) ? 'we' : ''} ${selD(d) ? 'sel' : ''} ${d === today ? 'td' : ''}" style="left:calc((100% + ${G3}px) * ${(k / n).toFixed(5)});width:calc((100% + ${G3}px) / ${n} - ${G3}px)">${free && free(d) ? 'trống' : ''}</i>`).join('');
    const bar = (g, ln, pend, clash) => {
      const a = ix(g.ci), fa = g.du ? a + 0.1 : a + 0.5, fb = g.du ? a + 0.5 : ix(g.co) + 0.5;
      const left = fa <= 0 ? '0px' : `calc(${at(fa)} + 1px)`, right = fb >= n ? '0px' : `calc(100% - ${at(fb)} + 1px)`;
      const span = Math.min(fb, n) - Math.max(fa, 0);
      const k = pend ? 'pd' : g.co <= today ? 'past' : g.ci <= today && !g.ok ? 'unc' : '';
      const st = g.ci <= today && g.ok ? `background:${col};color:#fff;` : `background:${col}1F;color:#0E1525;box-shadow:inset 0 0 0 1px ${col}70;`;
      const wide = span >= 1.9, pay = !g.total || g.du ? '' : g.paid ? (wide ? '✓ đã thu' : '✓') : g.ci <= today && g.co > today ? 'chưa thu' : '';
      const tip = `${g.name} · ${dm(g.ci)} → ${dm(g.co)} · ${g.du ? 'trong ngày' : g.nights + ' đêm'}${g.per ? ' · ' + kvnd(g.per) + '/đêm' : ''}${g.room ? ' · ' + g.room : ''}`;
      const name = (g.du ? '☀ ' : '') + (span >= 0.9 ? g.name : String(g.name).split(/\s+/)[0]);
      const sub = span < 0.9 ? (g.du ? 'trong ngày' : fa <= 0 ? '↑ trả' : '↓ đến') : [g.du ? 'trong ngày' : g.nights + (wide ? ' đêm' : 'đ'),
        pay, g.per ? kvnd(g.per) + (wide ? '/đêm' : '') : '', !g.du && fb > n ? '→ ' + dm(g.co) : ''].filter(Boolean).join(' · ');
      return `<button type="button" class="bc-bar b3 ${k}${span < 0.9 ? ' hf' : ''} ${clash ? 'clash' : ''} ${S.g === g.id ? 'on' : ''}" style="left:${left};right:${right};top:${ln * H3 + 2}px;${st}" onclick="BkCal.g('${esc(g.id)}')" title="${esc(tip)}" aria-label="${esc(tip)}">`
        + `<b>${esc(name)}</b><small>${esc(sub)}</small></button>`;
    };
    const strip = (L, pend, clash, free) => `<div class="bc-r3s" style="height:${Math.max(L.length, 1) * H3}px">${slots(free)}${L.map((l, i) => l.gs.map((g) => bar(g, i, pend, clash && i > 0)).join('')).join('')}</div>`;
    let h = `<div class="bc-r3"><div class="bc-r3h">🛏️ Phòng trong app · ${esc(app.apt.name)}<small>3 ngày · thanh = 1 khách (chiều đến → sáng trả) · chạm khách = xem · chạm ngày = chi tiết</small></div>`;
    h += '<div class="bc-r3r"><div class="bc-r3n"></div><div class="bc-r3d">' + ds.map((d) => {
      const a = app.days[d], w = word(d);
      let sm = '';
      if (a) {
        const nb = booked(a), fr = a.total - nb, mv = [a.arr.length ? '↓' + a.arr.length : '', a.dep.length ? '↑' + a.dep.length : ''].filter(Boolean).join(' ');
        sm = `<small class="${fr > 0 ? 'r3f' : fr < 0 ? 'r3x' : 'r3o'}">${mv ? mv + ' · ' : ''}${fr > 0 ? 'trống ' + fr : fr < 0 ? 'quá ' + -fr : 'đầy'}</small>`;
      }
      return `<button type="button" class="${d === today ? 'td' : ''} ${/CN|T7/.test(wd(d)) ? 'we' : ''} ${S.day === d ? 'on' : ''}" onclick="BkCal.day('${d}')" aria-label="Trong app ${wd(d)} ${dm(d)}"><b>${w || wd(d)}</b><span>${w ? wd(d) + ' ' : ''}${dm(d)}</span>${sm}</button>`;
    }).join('') + '</div></div>';
    app.rooms.forEach((r) => {
      const mine = gs.filter((g) => roomOf(g) === r.no), L = lanes(mine), clash = L.length > 1;
      h += `<div class="bc-r3r rm"><div class="bc-r3n">${esc(r.name)}${clash ? '<small>trùng khách!</small>' : ''}</div>${strip(L, false, clash, (d) => !mine.some((g) => sleeps(g, d)))}</div>`;
    });
    const rest = gs.filter((g) => !roomOf(g) && g.co > s0);
    lanes(rest).forEach((l, i) => { h += `<div class="bc-r3r pd ${i ? '' : 'pd1'}"><div class="bc-r3n pd">${i ? '' : '⏳ Chưa xếp'}</div>${strip([l], true, false, null)}</div>`; });
    return h + '</div>';
  }
  function guestHtml() {
    const g = app && app.guests && app.guests[S.g];
    if (!g) return '';
    const no = roomOf(g), rn = no ? (app.rooms.find((r) => r.no === no) || {}).name : '';
    const can = (window.M && typeof window.M.open === 'function') || (window.D && typeof window.D.open === 'function');
    return `<div class="bc-dock"><div class="bc-act"><div class="bc-act-h"><div><b>${esc(g.name)}</b>
        <small>${wd(g.ci)} ${dm(g.ci)} → ${wd(g.co)} ${dm(g.co)} · ${g.du ? 'ở trong ngày' : g.nights + ' đêm'}${g.room ? ' · ' + esc(g.room) : ''}</small></div>
        <button type="button" onclick="BkCal.g('')">Đóng</button></div><div class="bc-day">
      <div class="bc-rl"><span>Phòng</span><span>${no ? '<b>' + esc(rn) + '</b>' : g.placed ? '<span style="color:#B45309">đã vào căn, chưa có số phòng</span>' : '<span style="color:#B45309">chưa xếp căn</span>'} · ${g.ok ? 'đã xác nhận đến' : 'chưa xác nhận đến'}</span></div>
      <div class="bc-rl"><span>Tiền phòng</span><span>${g.total ? `${vnd(g.per)}/đêm · tổng <b>${vnd(g.total)}</b> · ${g.paid ? '<span class="f">✓ đã thu</span>' : g.got ? 'đã thu ' + vnd(g.got) : 'chưa thu'}` : 'chưa có'}</span></div></div>
      ${can ? `<div class="bc-row2" style="grid-template-columns:1fr"><button type="button" class="bc-b" onclick="BkCal.card('${esc(S.g)}')">Mở thẻ khách</button></div>` : ''}</div></div>`;
  }
  function actHtml() {
    const r = room(), n = nowOf(), dis = busy ? 'disabled' : '', sell = sellOf(n);
    return `<div class="bc-dock"><div class="bc-act"><div class="bc-act-h"><div><b>${esc(r.name)}</b> · ${wd(S.from)} ${dm(S.from)}${S.to !== S.from ? ' → ' + wd(S.to) + ' ' + dm(S.to) : ''} · ${nights()} đêm
        <small>Đang là: ${[n.sts.map((s) => STN[s] || s).join(' / '), 'giá ' + priceRange(n), n.sells.length ? 'để bán ' + n.sells.join('/') : ''].filter(Boolean).join(' · ')}</small>${guestPay()}</div>
        <button type="button" onclick="BkCal.clear()">Bỏ chọn</button></div>
      <div class="bc-row2"><button type="button" class="bc-b red" ${dis} onclick="BkCal.act('close')">🔒 Đóng phòng</button>
        <button type="button" class="bc-b" ${dis} onclick="BkCal.act('open')">🔓 Mở bán</button></div>
      <div class="bc-line"><label>Giá / đêm</label><input id="bcPrice" inputmode="numeric" placeholder="${n.pmin ? esc(vnd(n.pmin).replace('đ', '')) : 'VND'}" value="${esc(S.price ? vnd(+S.price).replace('đ', '') : '')}" oninput="BkCal.price(this)">
        <button type="button" class="bc-b dark" ${dis || !S.price ? 'disabled' : ''} onclick="BkCal.act('price')">Đổi giá</button></div>
      <div class="bc-line"><label>Phòng trống (để bán)</label><div class="bc-step"><button type="button" onclick="BkCal.sell(-1)" aria-label="Bớt">−</button><b>${sell}</b><button type="button" onclick="BkCal.sell(1)" aria-label="Thêm">+</button></div>
        <button type="button" class="bc-b" ${dis} onclick="BkCal.act('sell')">Đặt ${sell}</button></div></div></div>`;
  }
  function guestPay() {                // 💲 what a guest pays for the selected night(s)
    const qs = selDays().map((d) => pubOf(S.rid, d)).filter(Boolean);
    if (!qs.length) return '';
    if (qs.length === 1) return `<small style="color:#1D4ED8">💲 Khách đang trả: ${pubText(qs[0])}</small>`;
    const ps = qs.filter((q) => q.avail && q.price).map((q) => q.price);
    return ps.length ? `<small style="color:#1D4ED8">💲 Khách đang trả: ${kvnd(Math.min(...ps))}${Math.max(...ps) !== Math.min(...ps) ? ' – ' + kvnd(Math.max(...ps)) : ''}/đêm (rẻ nhất mỗi đêm)</small>` : '';
  }
  function jobLine(j) {
    const p = (D.props || []).find((x) => x.hotel_id === j.hotel_id);
    const tag = j.status === 'wait' ? ['⏳ Chờ máy tính', 'amb'] : j.status === 'taken' ? ['⏳ Đang làm', 'amb']
      : j.status === 'done' ? [j.kind !== 'set' ? '✅ Đã đọc' : j.result && j.result.checked ? '✅ Xong, đã kiểm tra' : '✅ Đã Lưu', 'grn']
      : j.status === 'cancel' ? ['Đã hủy', 'gry'] : ['⚠️ Chưa được', 'red'];
    const what = j.kind === 'read' ? `📖 Đọc lịch · ${esc(short(p ? p.name : j.hotel_id))}`
      : j.kind === 'pub' ? `💲 Đọc giá khách thấy · ${esc(short(p ? p.name : j.hotel_id))} · ${esc(j.range)}` : `<b>${esc(j.room)}</b> · ${esc(j.range)} · ${esc(j.changes)}`;
    return `<div class="bc-job"><div>${what} <span class="bc-tag ${tag[1]}">${tag[0]}</span> <span style="color:#94A3B8">${esc(j.at)}</span>
      ${j.note && (j.status === 'fail' || j.kind !== 'set') ? `<br><span style="color:${j.status === 'fail' ? '#B91C1C' : '#64748B'}">${esc(j.note)}</span>` : ''}</div>
      ${j.status === 'wait' ? `<button type="button" onclick="BkCal.cancel(${j.id})">Hủy</button>` : ''}</div>`;
  }
  function paint() {
    if (!ov) return;
    const box = ov.querySelector('.bc'), keep = box.scrollTop, gw = box.querySelector('.bc-gridw'), keepX = gw ? gw.scrollLeft : 0;
    if (!D) { box.innerHTML = '<div class="bc-empty">Đang tải…</div>'; return; }
    const p = prop();
    let h = `<div class="bc-top"><div><div class="bc-t">🏷️ Giá & phòng Booking</div></div>
      <button class="bc-x" type="button" onclick="BkCal.close()" aria-label="Đóng">✕</button></div>
      <div class="bc-props">${live().map((x) => { const n = fullTodo(x.hotel_id).length;
        return `<button type="button" class="bc-p ${x.hotel_id === S.hid ? 'on' : ''}" onclick="BkCal.hid('${esc(x.hotel_id)}')">${esc(x.apt && live().filter((y) => y.apt === x.apt).length === 1 ? x.apt : short(x.name))}${n ? `<b class="bc-dot" title="${n} ngày app đầy mà Booking còn bán">${n}</b>` : ''}</button>`; }).join('')}</div>`;
    const jobs = D.jobs || [];
    const run = jobs.filter((j) => (j.status === 'wait' || j.status === 'taken'));
    if (run.length) h += `<div class="bc-run">⏳ Máy tính ${run[0].status === 'taken' ? 'đang làm' : 'sắp làm'}: ${run.map((j) => j.kind === 'read' ? 'đọc lịch' : j.kind === 'pub' ? 'đọc giá khách thấy ' + esc(j.range) + (j.note ? ' (' + esc(j.note) + ')' : '') : esc(j.room + ' ' + j.range + ' — ' + j.changes)).join(' · ')}</div>`;
    if (!live().length) h += '<div class="bc-empty">Chưa biết chỗ nghỉ Booking nào đang kinh doanh — mở một đặt phòng trên máy tính trước.</div>';
    if (p) {
      const old = !p.read_iso || Date.now() - Date.parse(p.read_iso) > 6 * 36e5;
      const ds = Array.from({ length: N }, (_, i) => add(start, i)), pa = pubAt(ds), pr = pubRead(ds);
      const pold = !pr || Date.now() - Date.parse(pr) > 6 * 36e5;
      h += `<div class="bc-sub"><span>${esc(short(p.name))}<br>Booking đọc ${p.read_at ? esc(p.read_at) : '—'} · giá khách ${pa ? esc(pa) : '—'} · <a class="${old || pold ? 'old' : ''}" onclick="BkCal.read()">↻ Đọc lại</a></span>
        <span class="bc-nav"><button type="button" onclick="BkCal.page(-1)" aria-label="Trước" ${start <= D.today ? 'disabled' : ''}>‹</button><button type="button" onclick="BkCal.page(1)" aria-label="Sau">›</button></span></div>`;
      if (!p.rooms.length) h += '<div class="bc-empty">Máy tính đang mở trang Lịch Booking của chỗ nghỉ này để đọc các loại phòng (khoảng 1 phút). Bảng tự hiện khi xong.</div>';
      else {
        const pon = p.rooms.some((r) => ds.some((d) => pubOf(r.room_id, d)));
        h += fullHtml(p) + attHtml(p) + `<div class="bc-leg"><span>Mỗi ô: <b>giá đặt</b>${pon ? ' · <i>khách trả</i>' : ''} · <u>còn</u></span><span style="color:#64748B">chạm ngày = chi tiết</span></div>` + gridHtml(p);
        h += S.rid && S.from ? actHtml() : S.g ? guestHtml() : S.day ? dayHtml(p) : '<div class="bc-hint">Chạm 1 ngày = chi tiết đêm đó. Chạm 1 ô loại phòng (thêm 1 ô cùng hàng = nhiều đêm) → Đóng / Mở / Giá / Phòng trống.</div>';
      }
    }
    if (msg) h += `<div class="bc-msg ${err ? 'err' : ''}">${msg}</div>`;
    const done = jobs.filter((j) => !(j.status === 'wait' || j.status === 'taken') && (j.kind === 'set' || j.status === 'fail')).slice(0, 4);
    if (run.length || done.length) h += `<details class="bc-jobs"${S.jobsOpen || done.some((j) => j.status === 'fail') ? ' open' : ''} ontoggle="BkCal.jobsOpen(this.open)"><summary>Lệnh gần đây (${run.length + done.length})</summary>${[...run, ...done].map(jobLine).join('')}</details>`;
    const nh = (D.props || []).filter((x) => x.hidden).length;
    h += `<a class="bc-more" onclick="BkCal.manage()">${manage ? 'Xong' : nh ? `Chỗ nghỉ đã đóng (${nh}) — xem / hiện lại` : 'Ẩn chỗ nghỉ đã đóng'}</a>`;
    if (manage) {
      h += (D.props || []).map((x) => `<div class="bc-job"><div><b>${esc(x.name)}</b><br><span class="bc-tag ${x.hidden ? 'gry' : 'grn'}">${x.hidden ? 'Đã ẩn (đã đóng)' : 'Đang kinh doanh'}</span></div>
        <button type="button" onclick="BkCal.hide('${esc(x.hotel_id)}', ${!x.hidden})">${x.hidden ? 'Hiện lại' : 'Ẩn'}</button></div>`).join('');
    }
    box.innerHTML = h;
    box.scrollTop = keep;
    const g2 = box.querySelector('.bc-gridw');
    if (g2) g2.scrollLeft = keepX;
  }
  async function post(path, body) {
    return (await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })).json();
  }
  async function load(withDays) {
    try {
      const q = S.hid && withDays && start ? `?hotel_id=${encodeURIComponent(S.hid)}&from=${start}&to=${add(start, N + 31)}` : '';
      const j = await (await fetch('/api/moi/bkcal' + q, { cache: 'no-store' })).json();
      if (!j.success) throw 0;
      D = j;
      if (start < j.today) start = j.today;
      if (withDays) {
        days = j.days || {}; app = j.app || null; pub = j.pub || {}; loadFull();
        if (app && !S.seen) { S.seen = 1; if (!S.day && !S.rid && !S.g) S.day = start <= j.today ? j.today : start; }
      }
      if (!S.hid) {
        let last = '';
        try { last = localStorage.getItem(LS) || ''; } catch (e) {}
        const pick = live().find((p) => p.hotel_id === last) || (live().length === 1 ? live()[0] : null);
        if (pick) { S.hid = pick.hotel_id; paint(); return load(true); }
      }
      if (S.hid && !prop()) { S = {}; days = {}; app = null; pub = {}; }
      if (S.hid && !withDays && !Object.keys(days).length) return load(true);
      const p = prop();
      // never read, or read more than 3 h ago → read it now (no extra tap; once per opening of the sheet)
      const stale = p && (!p.rooms.length || !p.read_iso || Date.now() - Date.parse(p.read_iso) > 3 * 36e5);
      if (stale && !autoRead[p.hotel_id] && !(j.jobs || []).some((x) => x.kind === 'read' && x.hotel_id === p.hotel_id && (x.status === 'wait' || x.status === 'taken'))) {
        autoRead[p.hotel_id] = 1;
        post('/api/moi/bkcal', { hotel_id: p.hotel_id, read: true }).then(() => load(false)).catch(() => {});
      }
      // 💲 the guests' prices of the first 2 weeks: never read or older than 6 h → read (once per opening of the sheet)
      const ds = Array.from({ length: N }, (_, i) => add(start, i)), pr = withDays && p && p.rooms.length && start === j.today ? pubRead(ds.slice(0, 7)) : 'x';
      if (!pr || (pr !== 'x' && Date.now() - Date.parse(pr) > 6 * 36e5)) {
        if (!autoPub[p.hotel_id] && !(j.jobs || []).some((x) => x.kind === 'pub' && x.hotel_id === p.hotel_id && (x.status === 'wait' || x.status === 'taken'))) {
          autoPub[p.hotel_id] = 1;
          post('/api/moi/bkcal', { hotel_id: p.hotel_id, pub: true, from: start, to: add(start, N - 1) }).then(() => load(false)).catch(() => {});
        }
      }
    } catch (e) { msg = 'Không tải được — kiểm tra mạng rồi mở lại.'; err = true; }
    paint();
    clearTimeout(timer);
    const run = D && (D.jobs || []).some((x) => x.status === 'wait' || x.status === 'taken');
    if (ov && run) timer = setTimeout(async () => {
      const before = JSON.stringify((D.jobs || []).map((x) => x.status));
      await load(false);
      if (before !== JSON.stringify((D.jobs || []).map((x) => x.status)) && S.hid) load(true);   // a job finished → fresh numbers
    }, 6000);
  }
  async function loadFull() {           // 🔒 v7: never blocks the sheet (≈ 6 queries per property)
    try {
      const j = await (await fetch('/api/moi/bkcal?full=1', { cache: 'no-store' })).json();
      if (j && j.success && j.full) { FULL = j.full; paint(); }
    } catch (e) {}
  }
  async function send(body, text, done) {
    if (!confirm(text + '\n\nMáy tính ở nhà sẽ bấm Lưu trên Booking.')) return;
    busy = true; msg = ''; paint();
    let j = await post('/api/moi/bkcal', body).catch(() => null);
    if (j && j.need_sure && confirm('⚠️ ' + j.error)) j = await post('/api/moi/bkcal', { ...body, sure: true }).catch(() => null);
    busy = false;
    if (j && j.success) {
      msg = done ? done(j) : j.queued ? 'Lệnh này đã gửi rồi, đang chờ máy tính.' : '✅ Đã gửi — máy tính làm trong khoảng 1 phút, xong bot Zalo báo.';
      err = false; S.price = ''; S.sell = null;
    } else if (j && j.need_sure) { msg = ''; } else { msg = (j && j.error) || 'Chưa gửi được, bấm lại.'; err = true; }
    load(false);
    if (body.close_all) loadFull();
  }
  window.BkCal = {
    button: (style) => `<button type="button" onclick="BkCal.open()" style="width:100%;min-height:52px;border-radius:12px;border:1px solid #D5DAE1;background:#fff;color:#0E1525;font:inherit;font-size:15px;font-weight:800;cursor:pointer;line-height:1.25;${style || ''}">🏷️ Giá & phòng Booking<br><span style="font-size:12px;font-weight:600;color:#64748B">đổi giá · mở / đóng · phòng trống</span></button>`,
    open() {
      css();
      if (ov) ov.remove();
      ov = document.createElement('div');
      ov.className = 'bc-ov';
      ov.innerHTML = '<div class="bc" role="dialog" aria-label="Giá & phòng Booking"></div>';
      ov.addEventListener('click', (e) => { if (e.target === ov) BkCal.close(); });
      document.body.appendChild(ov);
      msg = ''; err = false; autoRead = {};
      paint();
      // owner Dec 19: every opening reads ALL properties again (calendar + guests' prices of the next 7 nights), not only
      // the one on screen — the server skips what is waiting or was read in the last 10 minutes
      post('/api/moi/bkcal', { all: true }).then((j) => {
        if (j && j.success && (j.read || j.pub)) { msg = `📖 Máy tính đang đọc lại lịch + giá khách 7 đêm tới của tất cả các căn (${j.read + j.pub} việc, vài phút) — số tự cập nhật.`; err = false; }
        load(!!S.hid);
      }).catch(() => load(!!S.hid));
    },
    close() { clearTimeout(timer); if (ov) ov.remove(); ov = null; },
    hid(h) {
      if (S.hid !== h) { S = { hid: h }; days = {}; app = null; pub = {}; }
      try { localStorage.setItem(LS, h); } catch (e) {}
      msg = ''; paint(); load(true);
    },
    tap(rid, d) {                                // 1st tap = one night; 2nd tap in the same row = the nights between
      if (S.rid === rid && S.from && S.from === S.to && d !== S.from) {
        const a = d < S.from ? d : S.from, b = d < S.from ? S.from : d;
        if (Math.round((pd(b) - pd(a)) / 864e5) + 1 > (D.limits.days || 31)) { msg = `Tối đa ${D.limits.days} đêm một lần`; err = true; }
        else { S.from = a; S.to = b; msg = ''; }
      } else if (S.rid === rid && S.from === d && S.to === d) { BkCal.clear(); return; }
      else { S.rid = rid; S.from = d; S.to = d; S.sell = null; msg = ''; }
      S.day = ''; S.g = '';
      paint();
    },
    g(id) { S.g = S.g === id ? '' : id; if (S.g) { S.rid = ''; S.from = ''; S.to = ''; S.day = ''; } msg = ''; paint(); },
    card(id) {                                   // the guest's own card on /moi or /may-tinh
      BkCal.close();
      if (window.M && typeof window.M.open === 'function') window.M.open(id);
      else if (window.D && typeof window.D.open === 'function') window.D.open(id);
    },
    async pubRead() {
      if (!S.hid) return;
      const j = await post('/api/moi/bkcal', { hotel_id: S.hid, pub: true, from: start, to: add(start, N - 1) }).catch(() => null);
      msg = j && j.success ? '💲 Máy tính sẽ mở trang Booking của chỗ nghỉ (như khách xem) từng đêm và đọc giá — khoảng 1–2 phút.' : (j && j.error) || 'Chưa gửi được, bấm lại.';
      err = !(j && j.success);
      load(false);
    },
    day(d) {                                     // the app's day: its guests (tap again = close)
      if (S.day === d) S.day = '';
      else { S.day = d; S.rid = ''; S.from = ''; S.to = ''; S.price = ''; S.sell = null; S.g = ''; }
      msg = ''; paint();
      const c = S.day && ov && ov.querySelector('.bc-dayc');
      if (c && c.scrollIntoView) setTimeout(() => c.scrollIntoView({ block: 'nearest', behavior: 'smooth' }), 30);
    },
    go(d) {                                      // from "Cần chú ý": show that day
      S.rid = ''; S.from = ''; S.to = ''; S.day = d; S.g = ''; msg = '';
      if (d < start || d >= add(start, N)) { start = d < D.today ? D.today : add(d, -1) < D.today ? D.today : add(d, -1); paint(); load(true); }
      else paint();
    },
    clear() { S.rid = ''; S.from = ''; S.to = ''; S.price = ''; S.sell = null; S.day = ''; S.g = ''; msg = ''; paint(); },
    page(k) { start = add(start, k * N); if (start < D.today) start = D.today; paint(); load(true); },
    price(el) {
      const v = el.value.replace(/[^\d]/g, '').slice(0, 9);
      const pos = el.value.length - el.selectionStart;
      S.price = v; paint();
      const i = document.getElementById('bcPrice');
      if (i) { i.focus(); const q = Math.max(0, i.value.length - pos); i.setSelectionRange(q, q); }
    },
    sell(k) { S.sell = Math.max(0, Math.min(10, sellOf(nowOf()) + k)); paint(); },
    act(kind) {
      const r = room(), n = nowOf();
      if (!r || !S.from) return;
      const base = { hotel_id: S.hid, room_id: S.rid, from: S.from, to: S.to };
      const head = `${prop().name}\n${r.name} · ${dm(S.from)}${S.to !== S.from ? ' → ' + dm(S.to) : ''} (${nights()} đêm)\n`;
      if (kind === 'close') return send({ ...base, open: false }, head + '🔒 ĐÓNG phòng (không ai đặt được)');
      if (kind === 'open') return send({ ...base, open: true }, head + '🔓 MỞ bán lại');
      if (kind === 'price') {
        const p = +String(S.price || '').replace(/[^\d]/g, '');
        if (!p) return;
        if (p < D.limits.min || p > D.limits.max) { msg = `Giá phải từ ${vnd(D.limits.min)} đến ${vnd(D.limits.max)}`; err = true; return paint(); }
        return send({ ...base, price: p }, head + `💰 Giá/đêm: ${priceRange(n)} → ${vnd(p)}`);
      }
      if (kind === 'sell') {
        const v = sellOf(n);
        return send({ ...base, to_sell: v }, head + `🛏️ Phòng trống (để bán): ${n.sells.join('/') || '?'} → ${v}`);
      }
    },
    async read() {                               // v7: one button = the calendar + the guests' prices
      if (!S.hid) return;
      const j = await post('/api/moi/bkcal', { hotel_id: S.hid, read: true }).catch(() => null);
      if (j && j.success) post('/api/moi/bkcal', { hotel_id: S.hid, pub: true, from: start, to: add(start, N - 1) }).catch(() => null);
      msg = j && j.success ? '📖 Máy tính sẽ đọc lại lịch Booking + giá khách trả (1–2 phút), số tự cập nhật.' : (j && j.error) || 'Chưa gửi được, bấm lại.';
      err = !(j && j.success);
      load(false);
    },
    manage() { manage = !manage; paint(); },
    jobsOpen(o) { S.jobsOpen = o; },
    closeAll(csv) {                              // 🔒 v7: every room type of this property → Đóng on those nights
      const p = prop();
      if (!p || busy) return;
      const ds = String(csv || '').split(',').filter(Boolean).slice(0, (D.limits && D.limits.days) || 31);
      if (!ds.length) return;
      return send({ hotel_id: S.hid, close_all: true, days: ds },
        `🔒 ĐÓNG HẾT PHÒNG — ${p.apt || p.name}\n${ds.map((d) => wd(d) + ' ' + dm(d)).join(', ')}\n\nĐóng cả ${p.rooms.length} loại phòng trên Booking những đêm này — không ai đặt thêm được.`,
        (j) => j.jobs && j.jobs.length ? `✅ Đã gửi ${j.jobs.length} lệnh đóng — máy tính làm lần lượt (mỗi lệnh ~1 phút), xong bot Zalo báo.`
          : 'Booking đã đóng sẵn những đêm này rồi (theo lần đọc gần nhất).');
    },
    async hide(h, yes) {
      const j = await post('/api/moi/bkcal/hide', { hotel_id: h, hide: yes }).catch(() => null);
      msg = j && j.success ? '' : 'Chưa lưu được, bấm lại.';
      err = !(j && j.success);
      load(false);
    },
    async cancel(id) {
      const j = await post('/api/moi/bkcal/cancel', { id }).catch(() => null);
      msg = j && j.success ? 'Đã hủy lệnh.' : (j && j.error) || 'Chưa hủy được.';
      err = !(j && j.success);
      load(false);
    },
  };
})();
