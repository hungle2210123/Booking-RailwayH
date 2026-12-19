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
  const BAR_H = 38;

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
.hp-ov .none{color:#94A3B8;font-weight:500}
.hp-ov-box{margin:14px 0 18px;border-top:3px solid #0E1525;border-bottom:1px solid #CBD5E1;background:#fff}
.hp-ov-t{position:sticky;left:0;display:inline-flex;flex-direction:column;gap:2px;padding:10px 16px 8px;font:800 16px/1.3 system-ui,-apple-system,Segoe UI,sans-serif;color:#0E1525;max-width:100vw;box-sizing:border-box}
.hp-ov-t small{font:500 11.5px/1.3 system-ui,-apple-system,Segoe UI,sans-serif;color:#64748B}
.hp-ov-sum .hp-ov-l,.hp-ov-sum .hp-ov-c{background:#F8FAFC}
.hp-ov-rm>div{position:relative}
.hp-ov-rm .hp-ov-l{background:#fff;position:sticky;z-index:3;font-size:13px}
.hp-ov-rm .hp-ov-l .clash{color:#DC2626;font-weight:800}
.hp-ov-rm .hp-ov-c{min-height:0;align-items:flex-end;justify-content:flex-end;padding:0 6px 4px 0;font-size:11px;color:#15803D;font-weight:700}
.hp-ov-rm .hp-ov-c.td{background:#EEF4FF}
.hp-ov-pd .hp-ov-l{color:#92400E}
.hp-ov-bar{position:absolute;z-index:1;height:${BAR_H - 4}px;border-radius:9px;padding:0 7px;display:flex;flex-direction:column;justify-content:center;overflow:hidden;white-space:nowrap;box-sizing:border-box;font:inherit;cursor:default;line-height:1.15}
.hp-ov-bar b{font:800 12.5px/1.15 system-ui,-apple-system,Segoe UI,sans-serif;overflow:hidden;text-overflow:ellipsis}
.hp-ov-bar small{font:700 10.5px/1.15 system-ui,-apple-system,Segoe UI,sans-serif;opacity:.92;overflow:hidden;text-overflow:ellipsis}
.hp-ov-bar.unc{background:#FFFBEB !important;color:#92400E !important;box-shadow:inset 0 0 0 1.5px #F59E0B !important}
.hp-ov-bar.pd{background:#fff !important;color:#92400E !important;border:1.5px dashed #F59E0B;box-shadow:none !important}
.hp-ov-bar.past{background:#E5E7EB !important;color:#475569 !important;box-shadow:none !important}
.hp-ov-bar.clash{box-shadow:inset 0 0 0 2px #DC2626 !important}`;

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

  function sumCell(d, g, today) {
    const x = data && data.days ? data.days[d] : null;
    if (!x) return { cls: 'none', html: '·', title: 'App chưa có số ngày này' };
    let sell = 0, known = 0;
    Object.values(g).forEach((r) => { const y = r[d]; if (!y) return; known += 1; if (y.status === 'open') sell += y.to_sell || 0; });
    const nb = x.occ + x.pend, fr = x.total - nb, past = d < today;
    const top = fr > 0 ? `trống ${fr}` : fr < 0 ? `quá ${-fr}` : 'đầy';
    const mv = [x.arr ? `↓${x.arr}` : '', x.dep ? `↑${x.dep}` : ''].filter(Boolean).join(' ');
    let cls = fr > 0 ? 'ok' : fr < 0 ? 'bad' : 'full', flag = '';
    if (!past && known) {
      if (sell > Math.max(fr, 0)) { cls = 'bad'; flag = `Bk bán ${sell}!`; }
      else if (fr > 0 && allRooms() && known === blocks().length && sell === 0) { cls = 'warn'; flag = 'Bk đóng'; }
    }
    if (past) cls += ' past';
    const title = `App (${data.apt ? data.apt.name : ''}): ${x.occ}/${x.total} phòng có khách` + (x.pend ? ` + ${x.pend} khách chưa xếp phòng` : '')
      + ` → ${top}` + (x.arr ? ` · ${x.arr} khách đến` : '') + (x.dep ? ` · ${x.dep} khách trả` : '')
      + (known ? `\nBooking đang bán: ${sell} phòng` : '')
      + (flag && cls.startsWith('bad') ? '\n⚠️ Booking bán nhiều hơn số phòng trống trong app → có thể trùng khách. Đóng bớt trên Booking.' : '')
      + (cls.startsWith('warn') ? '\n🟡 App còn phòng trống nhưng Booking không bán → mở bán nếu muốn có khách.' : '');
    return { cls, html: `<b>${esc(flag || top)}</b>${flag ? `<small>${esc(top)}</small>` : mv ? `<small>${esc(mv)}</small>` : ''}`, title };
  }

  // ── 🛏️ the app's rooms as the web app draws them (static/js/bkcal.js r3Html): one line per room, a bar per guest from
  //    the check-in afternoon to the check-out morning, overlaps = "trùng khách", unplaced guests in "⏳ Chưa xếp"
  const dm = (d) => `${d.slice(8, 10)}/${d.slice(5, 7)}`;
  const kv = (n) => !n ? '' : n >= 1e6 ? (Math.round(n / 1e4) / 100).toString().replace('.', ',') + 'tr' : Math.round(n / 1000) + 'k';
  const gList = () => Object.entries((data && data.guests) || {}).map(([id, g]) => ({ id, ...g }));
  const roomOf = (g) => g.placed && g.no && (data.rooms || []).some((r) => r.no === g.no) ? g.no : 0;
  const sleeps = (g, d) => g.ci <= d && d < g.co && !g.du;
  function lanes(list) {
    const L = [];
    list.slice().sort((x, y) => (x.ci < y.ci ? -1 : x.ci > y.ci ? 1 : 0)).forEach((g) => {
      const end = g.du ? g.ci : g.co, l = L.find((e) => e.end <= g.ci);
      if (l) { l.gs.push(g); l.end = end; } else L.push({ end, gs: [g] });
    });
    return L;
  }
  function makeBox(c, g, today) {
    const d0 = c.days[0].d, last = c.days[c.days.length - 1].d, n = c.days.length;
    const ix = (d) => Math.round((Date.parse(d) - Date.parse(d0)) / 864e5);
    const col = (data.apt && data.apt.color) || '#475569';
    const gs = gList().filter((x) => x.co >= d0 && x.ci <= last && !(x.co === d0 && x.du));
    const box = document.createElement('div');
    box.className = 'hp-ov hp-ov-box';
    box.innerHTML = `<div class="hp-ov-t"><b>🛏️ Phòng trong app · ${esc(data.apt ? data.apt.name : '')}</b>`
      + `<small>thanh = 1 khách (chiều đến → sáng trả) · đỏ "Bk bán n!" = Booking bán nhiều hơn phòng trống · vàng "Bk đóng" = app trống mà Booking không bán · rê chuột = chi tiết</small></div>`;
    box.appendChild(makeRow(c, 'sum', '<span>Cả căn</span>', (d) => sumCell(d, g, today)));
    const bars = [];
    const line = (label, L, pend, free) => {
      const row = makeRow(c, 'rm' + (pend ? ' hp-ov-pd' : ''), label, (d) => {
        const f = free && d >= today && free(d);
        return { cls: (d === today ? 'td ' : '') + (f ? 'fr' : ''), html: f ? 'trống' : '' };
      });
      const gridEl = row.firstChild;
      gridEl.style.minHeight = gridEl.style.height = Math.max(L.length, 1) * BAR_H + 'px';
      L.forEach((l, i) => l.gs.forEach((x) => bars.push({ gridEl, g: x, ln: i, pend, clash: !pend && L.length > 1 && i > 0 })));
      box.appendChild(row);
    };
    (data.rooms || []).forEach((r) => {
      const mine = gs.filter((x) => roomOf(x) === r.no), L = lanes(mine);
      line(`<span>${esc(r.name)}</span>${L.length > 1 ? '<small class="clash">trùng khách!</small>' : ''}`, L, false, (d) => !mine.some((x) => sleeps(x, d)));
    });
    const rest = gs.filter((x) => !roomOf(x) && x.co > d0);
    if (rest.length) line('<span>⏳ Chưa xếp</span>', lanes(rest), true, null);
    // bars are placed after the box is on the page (their x = the day cells' real positions)
    box._place = () => bars.forEach(({ gridEl, g: x, ln, pend, clash }) => {
      const cells = [...gridEl.querySelectorAll('[data-hp-d]')];
      if (!cells.length) return;
      const R = gridEl.getBoundingClientRect(), rs = cells.map((e) => e.getBoundingClientRect());
      const xAt = (f) => { if (f <= 0) return rs[0].left - R.left; if (f >= n) return rs[n - 1].right - R.left; const i = Math.floor(f); return rs[i].left - R.left + (f - i) * rs[i].width; };
      const a = ix(x.ci), fa = x.du ? a + 0.1 : a + 0.5, fb = x.du ? a + 0.5 : ix(x.co) + 0.5;
      const L = xAt(Math.max(fa, 0)) + (fa <= 0 ? 0 : 1), Rt = xAt(Math.min(fb, n)) - (fb >= n ? 0 : 1);
      const span = Math.min(fb, n) - Math.max(fa, 0);
      if (Rt - L < 4) return;
      const kd = pend ? 'pd' : x.co <= today ? 'past' : x.ci <= today && !x.ok ? 'unc' : '';
      const st = x.ci <= today && x.ok ? `background:${col};color:#fff;` : `background:${col}1F;color:#0E1525;box-shadow:inset 0 0 0 1px ${col}70;`;
      const wide = span >= 1.9, pay = !x.total || x.du ? '' : x.paid ? (wide ? '✓ đã thu' : '✓') : x.ci <= today && x.co > today ? 'chưa thu' : '';
      const name = (x.du ? '☀ ' : '') + (span >= 0.9 ? x.name : String(x.name).split(/\s+/)[0]);
      const sub = span < 0.9 ? (x.du ? 'trong ngày' : fa <= 0 ? '↑ trả' : '↓ đến') : [x.du ? 'trong ngày' : x.nights + (wide ? ' đêm' : 'đ'),
        pay, x.per ? kv(x.per) + (wide ? '/đêm' : '') : '', !x.du && fb > n ? '→ ' + dm(x.co) : ''].filter(Boolean).join(' · ');
      const b = document.createElement('div');
      b.className = `hp-ov-bar ${kd} ${clash ? 'clash' : ''}`;
      b.setAttribute('style', `left:${L}px;width:${Rt - L}px;top:${ln * BAR_H + 2}px;${st}`);
      b.title = `${x.name} · ${dm(x.ci)} → ${dm(x.co)} · ${x.du ? 'trong ngày' : x.nights + ' đêm'}${x.per ? ' · ' + kv(x.per) + '/đêm' : ''}${x.room ? ' · ' + x.room : ''}`
        + `\n${x.ok ? 'đã xác nhận đến' : 'chưa xác nhận đến'}${x.total ? ' · ' + (x.paid ? 'đã thu' : x.got ? 'đã thu ' + vnd(x.got) : 'chưa thu') : ''}${pend ? '\n⏳ chưa xếp phòng trong app' : ''}`;
      b.innerHTML = `<b>${esc(name)}</b><small>${esc(sub)}</small>`;
      gridEl.appendChild(b);
    });
    return box;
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
    const box0 = document.querySelector('.hp-ov-box');
    if (!force && sig === lastSig && (!data.rooms || !data.rooms.length || (box0 && box0.isConnected)) && bs.every((b) => { const c = cols(b), a = b.querySelector('.hp-ov-pub'); return !c || (a && a.querySelectorAll('[data-hp-d]').length === c.days.length); })) return;
    lastSig = sig;
    if (obs) obs.disconnect();
    try {
      css();
      document.querySelectorAll('.hp-ov').forEach((e) => e.remove());
      const pubAt = Object.values(data.pub || {}).flatMap((r) => Object.values(r)).map((p) => p.read_at).sort().pop() || '';
      // 1.84.1 (owner Dec 19: "tách riêng ra, lấy 4 cái phòng ở trên web app tạo thành một cái ô riêng") — ONE box
      // above the first room type instead of a "Trống n/4" row under each of them
      const c0 = bs.length ? cols(bs[0]) : null;
      if (c0 && data.apt && (data.rooms || []).length) {
        const box = makeBox(c0, g, today);
        bs[0].before(box);
        box._place();
      }
      bs.forEach((b) => {
        const c = cols(b);
        if (!c) return;
        const rid = b.getAttribute('data-test-id').slice(5);
        const rates = b.querySelectorAll('[data-test-id="rate"]');
        const after = rates.length ? rates[rates.length - 1] : (b.querySelector('[data-test-id="net-booked-row"]') || b.querySelector('[data-test-id="status-row"]'));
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
    let rz = 0;
    window.addEventListener('resize', () => { clearTimeout(rz); rz = setTimeout(() => draw(true), 300); });
    document.addEventListener('visibilitychange', () => { if (!document.hidden && Date.now() - lastLoad > 60000) load(true); });
  }
  window.__hpOver = { start, draw, load, sumCell, pubCell, set: (j) => { data = j; }, k };
})();
