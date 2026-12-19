// 1.84 (owner Dec 19: "làm những cái dòng giá nhỏ … tình trạng phòng so với app thực tế … và cái giá hiển thị của khách
// lên cái trang Booking này luôn. Hai cái đối chiếu với nhau và hiển thị trực tiếp mỗi khi tôi dùng máy tính") —
// on Booking's own "Lịch" page, under each room type, two rows of ours on the SAME day columns:
//   🏠 App thực tế  = rooms free in the app's apartment that night (every channel) vs what Booking still sells
//                     red   = Booking sells more rooms than the app has free (double-booking risk)
//                     amber = the app has free rooms but Booking sells none (closed / sold out)
//   💲 Khách thấy   = the price a guest sees on the public page (read by the PC, 1.82) — "hết" = guests see no room
// Only DRAWS on the page (our own rows, class hp-ov, no data-test-id → bkcal.js never reads them); never clicks Booking.
(() => {
  if (window.__hpOver) return;
  const EXT = typeof chrome !== 'undefined' && !!chrome.runtime?.id;
  const api = (path, body) => EXT ? chrome.runtime.sendMessage({ type: 'api', path, body }) : Promise.resolve({ success: false });
  const isCal = () => /calendar/i.test(location.pathname);
  const hotelId = () => new URL(location.href).searchParams.get('hotel_id') || '';
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const CELL_RE = /^cell-(\d{4}-\d\d-\d\d)$/;
  const k = (v) => { v = Math.round(+v || 0); return v >= 1000 ? Math.round(v / 1000).toLocaleString('vi-VN') + 'k' : String(v); };
  const vnd = (v) => Math.round(+v || 0).toLocaleString('vi-VN') + 'đ';
  const vnToday = () => new Date(Date.now() + 7 * 3600000).toISOString().slice(0, 10);

  let data = null, dataKey = '', loading = false, lastLoad = 0, note = '';

  const CSS = `
.hp-ov .hp-ov-c{font:600 11px/1.25 system-ui,-apple-system,Segoe UI,sans-serif;text-align:center;padding:3px 1px;display:flex;flex-direction:column;justify-content:center;align-items:center;min-height:30px;box-sizing:border-box;cursor:default;overflow:hidden}
.hp-ov .hp-ov-l{font:700 12px/1.25 system-ui,-apple-system,Segoe UI,sans-serif;padding:4px 8px;display:flex;flex-direction:column;justify-content:center;gap:1px;box-sizing:border-box}
.hp-ov .hp-ov-l small{font-weight:500;font-size:11px;color:#64748B}
.hp-ov .hp-ov-l a{color:#1D4ED8;cursor:pointer;text-decoration:underline}
.hp-ov-app .hp-ov-l,.hp-ov-app .hp-ov-c{background:#F8FAFC}
.hp-ov-pub .hp-ov-l,.hp-ov-pub .hp-ov-c{background:#F5F9FF}
.hp-ov .hp-ov-c small{font-weight:500;font-size:10px;color:#64748B}
.hp-ov .ok{color:#166534}
.hp-ov .full{color:#475569}
.hp-ov .bad{background:#FEE2E2 !important;color:#B91C1C;box-shadow:inset 0 0 0 2px #EF4444}
.hp-ov .warn{background:#FEF3C7 !important;color:#92400E;box-shadow:inset 0 0 0 1px #F59E0B}
.hp-ov .past{opacity:.45}
.hp-ov .pr{color:#1D4ED8;font-weight:800;font-size:12px}
.hp-ov .was{text-decoration:line-through;color:#94A3B8;font-weight:500;font-size:10px}
.hp-ov .none{color:#94A3B8;font-weight:500}`;

  function css() {
    if (document.getElementById('hp-ov-css')) return;
    const s = document.createElement('style');
    s.id = 'hp-ov-css';
    s.textContent = CSS;
    document.documentElement.appendChild(s);
  }

  const blocks = () => [...document.querySelectorAll('[data-test-id^="room-"]')]
    .filter((b) => /^room-\d{6,12}$/.test(b.getAttribute('data-test-id')) && b.querySelector('[data-test-id="status-row"], [data-test-id="net-booked-row"]'));
  // the day columns of a block, as Booking draws them (one cell per day of the shown range)
  function cols(b) {
    const row = b.querySelector('[data-test-id="net-booked-row"] [data-test-id="row"], [data-test-id="status-row"] [data-test-id="row"]');
    if (!row) return null;
    const first = row.querySelector('[data-test-id="first-cell"]');
    const days = [...row.children].map((c) => [CELL_RE.exec(c.getAttribute('data-test-id') || ''), c]).filter(([m]) => m).map(([m, c]) => ({ d: m[1], cls: c.className }));
    return days.length ? { row, first, days } : null;
  }
  function range() {
    let a = '', z = '';
    blocks().forEach((b) => { const c = cols(b); if (c) { const x = c.days[0].d, y = c.days[c.days.length - 1].d; a = a && a < x ? a : x; z = z > y ? z : y; } });
    return a ? [a, z] : null;
  }

  // what Booking itself shows per room type and day (status, still for sale, base price) — bkcal.js's reader
  function grid() {
    const C = window.__hpCal;
    const g = C && C.readTest ? C.readTest() : null;
    const out = {};
    (g ? g.rooms : []).forEach((r) => { out[r.room_id] = {}; r.days.forEach((x) => { out[r.room_id][x.d] = x; }); });
    return out;
  }
  const baseOf = (x) => { if (!x || !x.prices) return 0; const ks = Object.keys(x.prices); const s = ks.find((n) => /standard|tieu chuan|tiêu chuẩn/i.test(n)); return x.prices[s || ks[0]] || 0; };
  const allRooms = () => { const s = document.getElementById('room-selector-control'); return !s || !s.value; };

  function appCell(d, g, today) {
    const x = data && data.days ? data.days[d] : null;
    if (!x) return { cls: 'none', html: '·', title: 'App chưa có số ngày này' };
    let sell = 0, known = 0, open = 0;
    Object.values(g).forEach((r) => { const y = r[d]; if (!y) return; known += 1; if (y.status === 'open') { open += 1; sell += y.to_sell || 0; } });
    const free = x.free, past = d < today;
    const top = free <= 0 ? 'Đầy' : `Trống ${free}/${x.total}`;
    const sub = [x.arr ? `↓${x.arr}` : '', x.dep ? `↑${x.dep}` : '', x.pend ? `⏳${x.pend}` : ''].filter(Boolean).join(' ');
    let cls = free <= 0 ? 'full' : 'ok', flag = '';
    if (!past && known) {
      if (sell > free) { cls = 'bad'; flag = `Bk bán ${sell}!`; }
      else if (free > 0 && allRooms() && known === blocks().length && sell === 0) { cls = 'warn'; flag = 'Bk đóng'; }
    }
    if (past) cls += ' past';
    const title = `App (căn ${data.apt ? data.apt.name : ''}): ${x.occ}/${x.total} phòng có khách${x.who && x.who.length ? ' — ' + x.who.join(', ') : ''}`
      + ` · trống ${free}` + (x.arr ? ` · ${x.arr} khách đến` : '') + (x.dep ? ` · ${x.dep} khách trả` : '') + (x.pend ? ` · ${x.pend} khách chưa xếp phòng` : '')
      + (known ? `\nBooking đang bán: ${sell} phòng` : '')
      + (cls.startsWith('bad') ? '\n⚠️ Booking bán nhiều hơn số phòng trống trong app → có thể trùng khách. Đóng bớt trên Booking.' : '')
      + (cls.startsWith('warn') ? '\n🟡 App còn phòng trống nhưng Booking không bán → mở bán nếu muốn có khách.' : '');
    return { cls, html: `<b>${esc(flag || top)}</b>${flag ? `<small>${esc(top)}</small>` : sub ? `<small>${esc(sub)}</small>` : ''}`, title };
  }

  function pubCell(rid, d, g, today) {
    const p = data && data.pub && data.pub[rid] ? data.pub[rid][d] : null;
    const y = g[rid] ? g[rid][d] : null;
    if (d < today) return { cls: 'none past', html: '', title: '' };
    if (!p) return { cls: 'none', html: '—', title: 'Chưa đọc giá khách ngày này (máy tính đọc 14 đêm tới)' };
    const rates = (p.rates || []).map((r) => `${r.plan || ''}: ${vnd(r.now)}${r.was ? ' (gốc ' + vnd(r.was) + ')' : ''}`).join('\n');
    if (!p.avail || !p.price) {
      const sells = y && y.status === 'open' && (y.to_sell || 0) > 0;
      return { cls: sells ? 'warn' : 'none', html: sells ? '<b>Khách: hết</b>' : 'hết',
        title: `Trang khách (đọc ${p.read_at}): không có phòng này đêm đó` + (sells ? '\n🟡 Lịch đang "Đặt được" nhưng khách không thấy phòng — xem giới hạn (số đêm tối thiểu…)' : '') };
    }
    const base = baseOf(y), off = base && p.price < base ? Math.round((1 - p.price / base) * 100) : 0;
    return { cls: '', html: `<span class="pr">${k(p.price)}</span>${p.was && p.was > p.price ? `<span class="was">${k(p.was)}</span>` : off >= 3 ? `<small>−${off}%</small>` : ''}`,
      title: `Khách thấy (1 đêm, 2 người, đọc ${p.read_at}): ${vnd(p.price)}` + (base ? `\nGiá trên lịch: ${vnd(base)}` + (off ? ` → khách trả ít hơn ${off}%` : '') : '')
        + (p.left ? `\nBooking ghi "chỉ còn ${p.left} phòng"` : '') + (rates ? '\n' + rates : '') };
  }

  // one row of ours, copying Booking's own grid classes so the columns line up and scroll with the page
  function makeRow(c, kind, label, cell) {
    const row = document.createElement('div');
    row.className = `av-cal-list-row hp-ov hp-ov-${kind}`;
    const gridEl = document.createElement('div');
    gridEl.className = c.row.className;
    if (c.row.getAttribute('style')) gridEl.setAttribute('style', c.row.getAttribute('style'));
    const f = document.createElement('div');
    f.className = (c.first ? c.first.className : 'av-cal-list-grid__cell av-cal-list-grid__cell--sticky') + ' hp-ov-l';
    f.innerHTML = label;
    gridEl.appendChild(f);
    c.days.forEach((x) => {
      const r = cell(x.d);
      const e = document.createElement('div');
      e.className = x.cls.replace(/\S*clickable\S*/g, '') + ' hp-ov-c ' + r.cls;
      e.setAttribute('data-hp-d', x.d);
      if (r.title) e.title = r.title;
      e.innerHTML = r.html;
      gridEl.appendChild(e);
    });
    row.appendChild(gridEl);
    return row;
  }

  let obs = null, timer = 0, lastSig = '';
  function draw(force) {
    if (!isCal() || !data) return;
    const g = grid(), today = data.today || vnToday();
    // nothing changed (Booking only redrew a tooltip …) → leave our rows as they are
    const sig = `${lastLoad}|${note}|${JSON.stringify(g)}`;
    const bs = blocks();
    if (!force && sig === lastSig && bs.every((b) => { const c = cols(b), a = b.querySelector('.hp-ov-app'); return !c || (a && b.querySelector('.hp-ov-pub') && a.querySelectorAll('[data-hp-d]').length === c.days.length); })) return;
    lastSig = sig;
    if (obs) obs.disconnect();
    try {
      css();
      document.querySelectorAll('.hp-ov').forEach((e) => e.remove());
      const apt = data.apt;
      const pubAt = Object.values(data.pub || {}).flatMap((r) => Object.values(r)).map((p) => p.read_at).sort().pop() || '';
      bs.forEach((b) => {
        const c = cols(b);
        if (!c) return;
        const rid = b.getAttribute('data-test-id').slice(5);
        const nb = b.querySelector('[data-test-id="net-booked-row"]') || b.querySelector('[data-test-id="status-row"]');
        const appLabel = `<span>🏠 App thực tế</span><small>${apt ? 'căn ' + esc(apt.abbr || apt.name) : 'chưa gắn căn'}</small>`;
        nb.after(makeRow(c, 'app', appLabel, (d) => appCell(d, g, today)));
        const rates = b.querySelectorAll('[data-test-id="rate"]');
        const after = rates.length ? rates[rates.length - 1] : b.querySelector('.hp-ov-app');
        const pubLabel = `<span>💲 Khách thấy</span><small>${note ? esc(note) : pubAt ? 'đọc ' + esc(pubAt.split(' ')[0]) + ' · ' : ''}<a data-hp-ov="pub">↻ đọc lại</a></small>`;
        after.after(makeRow(c, 'pub', pubLabel, (d) => pubCell(rid, d, g, today)));
      });
    } finally {
      watch();
    }
  }

  async function load(force) {
    const r = range(), h = hotelId();
    if (!r || !h || loading) return;
    const key = `${h}|${r[0]}|${r[1]}`;
    if (!force && key === dataKey && Date.now() - lastLoad < 110000) return draw();
    loading = true;
    try {
      const j = await api('/api/ext/bkcal_view', { hotel_id: h, from: r[0], to: r[1], pub: force === 'pub' || undefined });
      if (j && j.success) {
        data = j; dataKey = key; lastLoad = Date.now();
        if (j.pub_job) note = '⏳ máy tính đang đọc giá khách… ';
        else note = '';
      } else if (j && j.hidden) { data = null; document.querySelectorAll('.hp-ov').forEach((e) => e.remove()); return; }
    } catch (e) {} finally { loading = false; }
    draw();
  }

  // Booking redraws its grid (other dates, room filter, after a change) → our rows are put back, data asked again
  // when the shown days changed
  function watch() {
    const root = document.querySelector('[data-test-id="scroll-sync"]') || document.querySelector('[data-deeplink="availability-calendar"]');
    if (!root) return;
    if (!obs) {
      obs = new MutationObserver((ms) => {
        const mine = (n) => { const e = n.nodeType === 1 ? n : n.parentElement; return !e || !!(e.closest && e.closest('.hp-ov')) || (n.nodeType === 1 && n.classList.contains('hp-ov')); };
        if (ms.every((m) => m.type === 'characterData' ? mine(m.target) : [...m.addedNodes, ...m.removedNodes].every(mine))) return;
        clearTimeout(timer);
        timer = setTimeout(() => load(false), 700);
      });
    }
    obs.observe(root, { childList: true, subtree: true, characterData: true });
  }

  document.addEventListener('click', (e) => {
    const a = e.target.closest && e.target.closest('a[data-hp-ov="pub"]');
    if (!a) return;
    e.preventDefault(); e.stopPropagation();
    note = '⏳ đã nhờ máy tính đọc giá khách (1–2 phút)… ';
    draw(true);
    load('pub');
  }, true);

  function start() {
    if (!EXT || !isCal() || window.__hpOverOn) return;
    window.__hpOverOn = true;
    const tick = () => { if (!document.hidden) load(true); };
    setTimeout(() => load(true), 2500);
    setInterval(tick, 120000);
    document.addEventListener('visibilitychange', () => { if (!document.hidden && Date.now() - lastLoad > 60000) load(true); });
  }
  window.__hpOver = { start, draw, load, appCell, pubCell, set: (j) => { data = j; }, k };
})();
