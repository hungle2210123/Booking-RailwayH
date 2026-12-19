// 🏷️ Giá & phòng Booking (1.73, owner Dec 13 2026) — runs on admin.booking.com pages, next to content.js.
// 1) READ (whenever Booking's "Lịch" calendar page is open, by the owner or by a job): the grid — per room type
//    (Số ID phòng) and day: Trạng thái phòng, Phòng để bán, Số phòng được đặt thực tế, the VND price of each rate plan —
//    → /api/ext/bkcal_grid (what the phone sheet shows as "đang là"). The grid is read by POSITION of the texts on the
//    screen (date header columns × row labels), not by Booking's class names, so a restyle does not break it.
//    A trimmed copy of the page (no scripts/styles/pictures, session id removed) → /api/ext/bkcal_snap now and then, and
//    always when a job fails, so the reading rules can be fixed from the real page.
// 2) WRITE — only a job the owner confirmed on /moi or /may-tinh (one tap = one job, never bulk, never scheduled):
//    the right-hand "Ngày & giá" panel: dates, room, Mở/Đóng, Phòng trống, Giá → every field is READ BACK before "Lưu";
//    anything not found / not matching → stop WITHOUT pressing Lưu (Booking unchanged). After Lưu the page is reloaded and
//    the grid read again to compare → /api/ext/bkcal_done → one Zalo line. Never Booking APIs: the page's own UI only.
(function () {
  if (window.__hpCal) return;
  const EXT = typeof chrome !== 'undefined' && !!chrome.runtime?.id;
  const fold = (t) => String(t || '').normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd').replace(/Đ/g, 'D')
    .toLowerCase().replace(/\s+/g, ' ').trim();
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const ours = (el) => !!(el.closest && el.closest('#hotel-pro-ext, #hp-cal-banner, .hp-ov'));
  const own = (el) => [...el.childNodes].filter((n) => n.nodeType === 3).map((n) => n.nodeValue).join(' ').replace(/\s+/g, ' ').trim();
  const shown = (el) => {
    if (!el || !el.getClientRects().length) return false;
    const s = getComputedStyle(el);
    return s.visibility !== 'hidden' && s.display !== 'none' && +s.opacity !== 0;
  };
  const pad = (n) => String(n).padStart(2, '0');
  const iso = (y, m, d) => `${y}-${pad(m)}-${pad(d)}`;
  const isCal = () => /calendar/i.test(location.pathname);
  const hotelId = () => new URL(location.href).searchParams.get('hotel_id') || '';
  const api = (path, body) => EXT ? chrome.runtime.sendMessage({ type: 'api', path, body }) : Promise.resolve({ success: false });
  const digits = (s) => String(s || '').replace(/[^\d]/g, '');
  // 1.77: the page's language ("en" / "vi" / …) — sent with the grid so a room keeps ONE name in the app (Booking writes
  // "Deluxe King Studio" on an English page, "Studio Deluxe Có Giường Cỡ King" on a Vietnamese one)
  const pageLang = () => {
    const t = document.body ? document.body.textContent : '';
    if (/\(Room ID:/.test(t)) return 'en';
    if (/\((Số )?ID phòng/.test(t)) return 'vi';
    return ((document.documentElement.lang || new URL(location.href).searchParams.get('lang') || '').toLowerCase().split(/[-_]/)[0]) || '';
  };

  // ── reading the grid ──────────────────────────────────────────────────────────────────────────────────────────
  // small text boxes of the page: elements with little inside (a cell, a label, a pill), with their screen box
  function boxes() {
    const out = [];
    for (const el of document.body.querySelectorAll('*')) {
      if (el.childElementCount > 4 || /^(SCRIPT|STYLE|NOSCRIPT|SVG|PATH|OPTION|SELECT|TEMPLATE)$/i.test(el.tagName) || ours(el)) continue;
      const t = (el.textContent || '').replace(/\s+/g, ' ').trim();
      if (!t || t.length > 140) continue;
      const r = el.getBoundingClientRect();
      if (r.width < 1 || r.height < 1) continue;
      out.push({ el, t, f: fold(t), r, x: r.left + r.width / 2, y: r.top + r.height / 2 });
    }
    return out;
  }
  const WD = /^(cn|t ?[2-7]|th ?[2-7]|thu ?[2-7]|chu nhat|mon|tue|wed|thu|fri|sat|sun)\.? ?(\d{1,2})$/;
  const MONTH_VI = /^thang (\d{1,2})[/ ,.-]+(\d{4})$/;
  const MONTH_EN = /^(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]* (\d{4})$/;
  const EN_M = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'];
  // the date header: the row with the most "CN 13", "T2 14" … boxes; months from "tháng 12/2026" labels
  function columns(bx) {
    const hits = bx.filter((b) => WD.test(b.f) && b.r.width < 120);
    if (hits.length < 5) return null;
    const rows = {};
    hits.forEach((b) => { const k = Math.round(b.y / 8); (rows[k] = rows[k] || []).push(b); });
    let best = Object.values(rows).sort((a, b) => b.length - a.length)[0];
    const seen = new Set();
    best = best.sort((a, b) => a.x - b.x).filter((b) => { const k = Math.round(b.x / 4); if (seen.has(k)) return false; seen.add(k); return true; });
    if (best.length < 5) return null;
    const hy = best[0].r.top;
    const months = bx.map((b) => { const m = MONTH_VI.exec(b.f) || MONTH_EN.exec(b.f); if (!m) return null;
      const mo = /^\d/.test(m[1]) ? +m[1] : EN_M.indexOf(m[1].slice(0, 3)) + 1;
      return mo >= 1 && mo <= 12 && b.r.top < hy + 4 && b.r.top > hy - 120 ? { mo, y: +m[2], left: b.r.left } : null; })
      .filter(Boolean).sort((a, b) => a.left - b.left);
    if (!months.length) return null;
    const w = (best[best.length - 1].x - best[0].x) / Math.max(1, best.length - 1);
    let mo = months[0].mo, y = months[0].y;
    if (months[0].left > best[0].x + w / 2) { mo -= 1; if (!mo) { mo = 12; y -= 1; } }   // the first label is over a later column
    let prev = 0;
    return best.map((b) => {
      const d = +WD.exec(b.f)[2];
      if (prev && d < prev) { mo += 1; if (mo > 12) { mo = 1; y += 1; } }
      prev = d;
      return { x: b.x, w, iso: iso(y, mo, d) };
    });
  }
  const ROOM_RE = /^(.{1,90}?)\s*\(\s*(?:so )?id phong\s*:?\s*(\d{6,12})\s*\)$|^(.{1,90}?)\s*\(\s*room id\s*:?\s*(\d{6,12})\s*\)$/;
  function roomHeads(bx, left) {
    const hs = bx.filter((b) => b.r.left < left && ROOM_RE.test(b.f));
    const deep = hs.filter((b) => !hs.some((o) => o !== b && b.el.contains(o.el)));
    const seen = new Set();
    return deep.sort((a, b) => a.r.top - b.r.top).map((b) => {
      const m = ROOM_RE.exec(b.f), id = m[2] || m[4];
      const name = b.t.replace(/\s*\([^()]*\)\s*$/, '').trim();
      if (seen.has(id)) return null;
      seen.add(id);
      return { id, name, top: b.r.top, bottom: b.r.bottom };
    }).filter(Boolean);
  }
  const ROW = [['status', /^trang thai phong$|^room status$/], ['to_sell', /^phong de ban$|^rooms to sell$/],
    ['booked', /^so phong duoc dat( thuc te)?$|^net booked$|^rooms booked$/]];
  // 1.77 (owner Dec 13 "lúc tiếng Anh lúc tiếng Việt"): every word in BOTH languages — real pages: VI "Đặt được / Đã bán hết /
  // Bị nhiều giới hạn", EN "Bookable / Sold out" (+ Booking's "Closed / Not bookable / Restricted")
  const STATUS_RE = /^(dat duoc|da ban het|ban het|da dong|dong|khong (the )?dat duoc|bi (nhieu )?gioi han|bookable|sold out|closed|not bookable|unbookable|restricted|(multiple|several) restrictions)\b/;
  const statusOf = (f) => /ban het|sold out/.test(f) ? 'soldout'
    : /khong (the )?dat duoc|not bookable|unbookable|\bdong\b|closed/.test(f) ? 'closed'
      : /dat duoc|bookable|gioi han|restrict/.test(f) ? 'open' : null;
  // the widest box of a status text (Booking draws one bar for several days; the text sits at its start)
  function bar(b) {
    let el = b.el, r = b.r;
    for (let i = 0; i < 4 && el.parentElement; i++) {
      const p = el.parentElement, pr = p.getBoundingClientRect();
      if (pr.height > Math.max(40, r.height * 2.2) || fold(p.textContent) !== b.f) break;
      el = p; if (pr.width > r.width) r = pr;
    }
    return r;
  }
  function readGeo() {
    const bx = boxes();
    const cols = columns(bx);
    if (!cols) return null;
    const left = cols[0].x - cols[0].w / 2;
    const heads = roomHeads(bx, left);
    if (!heads.length) return null;
    const rooms = heads.map((h, i) => {
      const end = i + 1 < heads.length ? heads[i + 1].top : Infinity;
      const inBlock = bx.filter((b) => b.y > h.bottom - 1 && b.y < end);
      const labels = inBlock.filter((b) => b.r.right <= left + 6 && b.r.left < left && !/chinh sua|^\+|^\d+$/.test(b.f) && b.f.length >= 3)
        .filter((b, _, all) => !all.some((o) => o !== b && o.el.contains(b.el) && o.f === b.f))     // one box per label
        .sort((a, b) => a.r.top - b.r.top);
      const rows = [];
      labels.forEach((b) => {
        if (rows.length && Math.abs(rows[rows.length - 1].top - b.r.top) < 6) return;              // same line
        const k = ROW.find(([, re]) => re.test(b.f));
        rows.push({ kind: k ? k[0] : 'rate', name: b.t.replace(/…$/, ''), top: b.r.top - 3 });
      });
      rows.forEach((r, j) => { r.bottom = j + 1 < rows.length ? rows[j + 1].top : end; });
      const days = cols.map((c) => ({ d: c.iso, prices: {} }));
      rows.forEach((row) => {
        const band = inBlock.filter((b) => b.y >= row.top && b.y < row.bottom && b.r.right > left + 6);
        cols.forEach((c, ci) => {
          const day = days[ci];
          if (row.kind === 'status') {
            const s = band.filter((b) => STATUS_RE.test(b.f)).map((b) => ({ b, r: bar(b) }))
              .filter(({ r }) => r.left - 2 <= c.x && c.x <= r.right + 2).sort((a, b) => a.r.width - b.r.width)[0];
            if (s) day.status = statusOf(s.b.f);
            return;
          }
          const inCol = band.filter((b) => Math.abs(b.x - c.x) < c.w / 2 && b.r.width < c.w * 1.6).sort((a, b) => a.r.width - b.r.width);
          if (row.kind === 'rate') {
            const p = inCol.map((b) => b.f.replace(/vnd|₫/g, '').replace(/\s/g, '')).find((v) => /^[\d.,]+$/.test(v) && +digits(v) >= 1000);
            if (p) day.prices[row.name] = +digits(p);
          } else {
            const n = inCol.find((b) => /^\d{1,3}$/.test(b.f));
            if (n) day[row.kind] = +n.f;
          }
        });
      });
      return { room_id: h.id, name: h.name, days: days.filter((d) => d.status || d.to_sell != null || d.booked != null || Object.keys(d.prices).length) };
    });
    return { rooms, from: cols[0].iso, to: cols[cols.length - 1].iso, cols: cols.length };
  }
  // 1.74 (real page Dec 13, bk_cal_snaps 5): Booking's grid is a Vue list with test ids — a room block
  // [data-test-id="room-<Số ID phòng>"] holding status-row / rooms-to-sell-row / net-booked-row / rate (main-occupancy),
  // each with one [data-test-id="cell-YYYY-MM-DD"] per day. Read straight from them; the screen-position reader is the
  // fallback. The cells can be EMPTY for a while (drawn only when Chrome draws the page) → `empty`, rooms still known.
  const CELL_RE = /^cell-(\d{4}-\d\d-\d\d)$/;
  const cellsOf = (row) => row ? [...row.querySelectorAll('[data-test-id^="cell-"]')]
    .map((c) => [CELL_RE.exec(c.getAttribute('data-test-id') || ''), c]).filter(([m]) => m).map(([m, c]) => ({ d: m[1], el: c, t: (c.textContent || '').replace(/\s+/g, ' ').trim() })) : [];
  function readTest(doc = document) {
    const blocks = [...doc.querySelectorAll('[data-test-id^="room-"]')].filter((b) => /^room-\d{6,12}$/.test(b.getAttribute('data-test-id'))
      && b.querySelector('[data-test-id="status-row"], [data-test-id="rooms-to-sell-row"], [data-test-id="rate"]'));
    if (!blocks.length) return null;
    const names = {};
    doc.querySelectorAll('#room-selector-control option, select[aria-label] option').forEach((o) => { if (/^\d{6,12}$/.test(o.value)) names[o.value] = o.textContent.trim(); });
    let loaded = false, from = '', to = '';
    const rooms = blocks.map((b) => {
      const id = b.getAttribute('data-test-id').slice(5);
      const name = names[id] || nameOfBlock(b) || id;     // 1.83: never the buttons after "(Room ID: …)"
      const byDay = {};
      const day = (d) => (byDay[d] = byDay[d] || { d, prices: {} });
      // 1.75 (real page 09:18): "Đặt được / Đã bán hết" and the booked numbers are BARS ("sausages") drawn over the day
      // cells, outside them → a day takes the bar whose box covers the middle of its cell
      const midX = (c) => { const r = c.el.getBoundingClientRect(); return r.width ? r.left + r.width / 2 : null; };
      const sausages = (row) => row ? [...row.querySelectorAll('[data-test-id="sausages"] > *')]
        .map((e) => ({ t: (e.textContent || '').replace(/\s+/g, ' ').trim(), r: e.getBoundingClientRect() })).filter((x) => x.t && x.r.width) : [];
      const over = (ss, x) => x == null ? null : ss.find((k) => k.r.left - 2 <= x && x <= k.r.right + 2) || null;
      const stRow = b.querySelector('[data-test-id="status-row"]');
      const st = cellsOf(stRow), stBars = sausages(stRow);
      let prev = null;
      const bars = st.filter((c) => STATUS_RE.test(fold(c.t)));
      st.forEach((c) => {
        let v = c.t ? statusOf(fold(c.t)) : null;
        if (!v && stBars.length) { const k = over(stBars, midX(c)); if (k) v = statusOf(fold(k.t)); }
        else if (!v && bars.length) {                  // a bar inside one cell, wider than it
          const r = c.el.getBoundingClientRect(), x = r.left + r.width / 2;
          const wide = (k) => [k.el, ...k.el.querySelectorAll('*')].map((e) => e.getBoundingClientRect()).reduce((a, q) => q.width > a.width ? q : a);
          const cov = r.width ? bars.find((k) => { const q = wide(k); return q.width && q.left - 2 <= x && x <= q.right + 2; }) : null;
          v = cov ? statusOf(fold(cov.t)) : prev;
        }
        if (v) { day(c.d).status = v; prev = v; loaded = true; }
      });
      const nums = (tid, key) => {
        const row = b.querySelector(`[data-test-id="${tid}"]`), cs = cellsOf(row), ss = sausages(row), any = cs.some((c) => c.t) || ss.length > 0;
        cs.forEach((c) => {
          const k = ss.length ? over(ss, midX(c)) : null, m = /\d{1,3}/.exec(k ? k.t : c.t);
          if (m) day(c.d)[key] = +m[0]; else if (any && key === 'booked') day(c.d)[key] = 0;
        });
        if (any) loaded = true;
      };
      nums('rooms-to-sell-row', 'to_sell');
      nums('net-booked-row', 'booked');
      b.querySelectorAll('[data-test-id="rate"]').forEach((rt) => {
        const nm = rateNameOf(rt);
        const row = rt.querySelector('[data-test-id="main-occupancy"]') || rt.querySelector('[data-test-id="row"]');
        cellsOf(row).forEach((c) => {
          const v = c.t.replace(/vnd|₫|đ/gi, '').replace(/\s/g, '');
          if (nm && /^[\d.,]+$/.test(v) && +digits(v) >= 1000) { day(c.d).prices[nm] = +digits(v); loaded = true; }
        });
      });
      const all = cellsOf(b.querySelector('[data-test-id="status-row"]') || b.querySelector('[data-test-id="row"]'));
      if (all.length) { from = from && from < all[0].d ? from : all[0].d; to = to > all[all.length - 1].d ? to : all[all.length - 1].d; }
      const days = Object.values(byDay).filter((d) => d.status || d.to_sell != null || d.booked != null || Object.keys(d.prices).length).sort((a, b) => a.d < b.d ? -1 : 1);
      return { room_id: id, name, days };
    });
    return { rooms, from, to, cols: 0, empty: !loaded };
  }
  function readGrid() {
    const t = readTest();
    if (t && !t.empty) return t;
    const g = readGeo();
    if (g && g.rooms.some((r) => r.days.length)) return g;
    return t || g;
  }
  const hasData = (g) => !!g && !g.empty && g.rooms.some((r) => r.days.length);
  // the grid draws its cells only while Chrome draws the page: scroll a little, and ask background.js for one real
  // picture of the tab (DevTools protocol, like the reservation pictures) — that makes Chrome draw it even unattended
  async function waitGrid(ms) {
    let g = null, asked = 0;
    for (let t = 0; t < ms; t += 1500) {
      g = readGrid();
      if (hasData(g)) return g;
      const sc = document.querySelector('[data-test-id="scroll-sync"]');
      if (sc) { sc.scrollLeft += 1; sc.scrollLeft -= 1; sc.dispatchEvent(new Event('scroll')); }
      window.scrollBy(0, 1); window.scrollBy(0, -1); window.dispatchEvent(new Event('resize'));
      if (EXT && t >= 6000 && t % 6000 < 1500 && asked < 4) { asked += 1; try { await chrome.runtime.sendMessage({ type: 'cal-render' }); } catch (e) {} }
      await wait(1500);
    }
    return g;
  }

  // 1.75 (real page 09:18): Booking draws a room's numbers only while that room is ON SCREEN (the rooms below were
  // empty) → scroll to each room block in turn, wait for its numbers, keep the best read of each room
  async function readAll(ms) {
    let g = await waitGrid(ms);
    if (!g || !g.rooms.length || !document.querySelector('[data-test-id^="room-"]')) return g;
    const best = {};
    const keep = (x) => (x ? x.rooms : []).forEach((r) => { if (!best[r.room_id] || r.days.length > best[r.room_id].days.length) best[r.room_id] = r; });
    keep(g);
    for (const r of g.rooms) {
      if (best[r.room_id].days.length) continue;
      const b = document.querySelector(`[data-test-id="room-${r.room_id}"]`);
      if (!b) continue;
      b.scrollIntoView({ block: 'start' });
      for (let i = 0; i < 8 && !best[r.room_id].days.length; i++) {
        await wait(700);
        if (i === 3 && EXT) { try { await chrome.runtime.sendMessage({ type: 'cal-render' }); } catch (e) {} }
        keep(readTest());
      }
    }
    window.scrollTo(0, 0);
    const rooms = g.rooms.map((r) => best[r.room_id] || r);
    return { ...g, rooms, empty: !rooms.some((r) => r.days.length) };
  }

  // ── a trimmed copy of the page (for fixing the reading rules from the REAL page) ───────────────────────────────
  const KEEP = /^(id|class|role|type|name|value|placeholder|for|title|disabled|checked|selected|href|tabindex|data-[\w-]+|aria-[\w-]+)$/;
  function snapshot(kind, note) {
    try {
      const src = [document.body, ...document.body.querySelectorAll('*')];
      const c = document.body.cloneNode(true), dst = [c, ...c.querySelectorAll('*')];
      src.forEach((el, i) => {
        const d = dst[i];
        if (!d) return;
        if (own(el)) { const r = el.getBoundingClientRect(); d.setAttribute('data-hp-r', [r.left, r.top, r.width, r.height].map(Math.round).join(',')); }
        if (/^(INPUT|TEXTAREA)$/.test(el.tagName)) {
          if (/^(checkbox|radio)$/i.test(el.type)) { if (el.checked) d.setAttribute('checked', ''); } else d.setAttribute('value', el.value);
        }
        if (el.tagName === 'SELECT' && d.options[el.selectedIndex]) d.options[el.selectedIndex].setAttribute('selected', '');
      });
      c.querySelectorAll('script, style, noscript, iframe, link, meta, template, #hotel-pro-ext, #hp-cal-banner').forEach((e) => e.remove());
      c.querySelectorAll('svg').forEach((s) => { s.innerHTML = ''; });
      for (const el of [c, ...c.querySelectorAll('*')]) {
        for (const a of [...el.attributes]) {
          if (a.name === 'data-hp-r') continue;
          if (!KEEP.test(a.name)) el.removeAttribute(a.name);
          else if (a.name === 'href') el.setAttribute('href', a.value.replace(/([?&]ses=)[^&]*/, '$1x'));
        }
      }
      let html = c.outerHTML;
      if (html.length > 880000) html = html.slice(0, 880000);
      return api('/api/ext/bkcal_snap', { hotel_id: hotelId(), kind, url: location.href,
        html: `<!-- ${String(note || '').replace(/--/g, '—')} | ${innerWidth}x${innerHeight} -->` + html }).catch(() => null);
    } catch (e) { return Promise.resolve(null); }
  }

  // ── the "Ngày & giá" panel ────────────────────────────────────────────────────────────────────────────────────
  const clickables = (root = document) => [...root.querySelectorAll('button, a, [role="button"], [role="tab"], label')].filter((e) => !ours(e) && shown(e));
  function saveBtn() {
    return clickables().filter((b) => /^(luu|save)$/.test(fold(b.textContent)) && !b.disabled && b.getAttribute('aria-disabled') !== 'true');
  }
  function findPanel() {
    const sub = document.querySelector('[data-test-id="list-av-management-submit"]');
    const am = sub && (sub.closest('[data-test-id="av-management"], [data-test-id="sidebar-content"]'));
    if (am && shown(sub)) return { root: am, save: sub.disabled ? null : sub };
    for (const b of saveBtn()) {
      let p = b.parentElement;
      for (let i = 0; i < 14 && p; i++, p = p.parentElement) {
        const f = fold(p.textContent);
        if (/phong trong|availability|rooms to sell/.test(f) && /\bgia\b|price|rate/.test(f)) return { root: p, save: b };
      }
    }
    return null;
  }
  async function openPanel() {
    let pn = findPanel();
    if (pn) return pn;
    const tab = clickables().find((e) => /^(ngay (&|va) gia|dates (&|and) (rates|prices))$/.test(fold(e.textContent || e.getAttribute('aria-label'))))
      || [...document.querySelectorAll('[aria-label]')].find((e) => shown(e) && /ngay (&|va) gia|dates (&|and) (rates|prices)/.test(fold(e.getAttribute('aria-label'))));
    if (tab) tab.click();
    for (let i = 0; i < 16 && !pn; i++) { await wait(700); pn = findPanel(); }
    return pn;
  }
  // React keeps its own copy of a field's value: set it through the native setter, then tell React (input + change)
  function setVal(el, v) {
    const proto = el.tagName === 'SELECT' ? HTMLSelectElement.prototype : el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    el.focus();
    Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, v);
    el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new Event('change', { bubbles: true }));
    el.blur();
  }
  // 1.79 (owner Dec 13 23:19, job 72 "không thấy ngày 2026-12-14 trong lịch chọn ngày"): the date field's calendar never
  // opened — the failure snapshot has every day cell 0×0. A script's el.click() does not FOCUS the field, and Booking's
  // range picker opens on focus. While a job fills the panel, background.js keeps DevTools attached to this tab and every
  // press is a REAL mouse click at the element's centre (Input.dispatchMouseEvent — the same as the owner's hand).
  // Not possible (no DevTools, element covered / off screen) → the old script click + focus.
  let dbg = false, kx = 1, ky = 1;
  const dbgSend = (m) => chrome.runtime.sendMessage({ type: 'cal-dbg', ...m }).catch(() => null);
  // the page may be zoomed (owner's Chrome shows the zoom icon): move the mouse (no click) to two points, read where the
  // page got it → the factor between DevTools points and the page's own coordinates
  async function calibrate() {
    let got = null;
    const h = (e) => { if (e.isTrusted) got = [e.clientX, e.clientY]; };
    document.addEventListener('mousemove', h, true);
    let sx = 0, sy = 0;
    for (const [fx, fy] of [[0.5, 0.5], [0.45, 0.55]]) {
      sx = Math.round(innerWidth * fx); sy = Math.round(innerHeight * fy); got = null;
      await dbgSend({ op: 'move', x: sx, y: sy });
      for (let k = 0; k < 6 && !got; k++) await wait(60);
      if (got) break;
    }
    document.removeEventListener('mousemove', h, true);
    kx = ky = 1;
    if (got && got[0] > 0 && got[1] > 0) { kx = sx / got[0]; ky = sy / got[1]; }
    if (!(kx > 0.25 && kx < 4 && ky > 0.25 && ky < 4)) kx = ky = 1;
    return !!got;
  }
  async function dbgOn() {
    if (!EXT) return false;
    const r = await dbgSend({ op: 'on' });
    dbg = !!(r && r.ok);
    if (dbg) { await wait(800); if (!await calibrate()) { await dbgOff(); } }   // the "debugging" bar settles first
    return dbg;
  }
  async function dbgOff() {
    if (!dbg) return;
    dbg = false;
    try { await chrome.runtime.sendMessage({ type: 'cal-dbg', op: 'off' }); } catch (e) {}
  }
  async function realClick(el) {
    if (!dbg) return false;
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) return false;
    const x = Math.round(r.left + r.width / 2), y = Math.round(r.top + r.height / 2);
    if (x < 1 || y < 1 || x > innerWidth - 1 || y > innerHeight - 1) return false;
    const hit = document.elementFromPoint(x, y);
    const lab = hit && hit.closest && hit.closest('label');
    if (hit && !(hit === el || el.contains(hit) || (lab && (lab === el || lab.control === el)) || (el.labels && [...el.labels].some((l) => l.contains(hit))))) return false;   // something lies over it
    let down = null;
    const h = (e) => { if (e.isTrusted) down = e.target; };
    document.addEventListener('mousedown', h, true);
    const res = await dbgSend({ op: 'click', x: Math.round(x * kx), y: Math.round(y * ky) });
    for (let k = 0; k < 10 && !down; k++) await wait(40);
    document.removeEventListener('mousedown', h, true);
    if (!(res && res.ok)) return false;
    const ok = !!down && (down === el || el.contains(down) || (down.closest && down.closest('label') && down.closest('label').control === el));
    if (!ok) dbg = false;                       // the real click landed elsewhere → script clicks from now on
    return ok;
  }
  async function press(el) {
    el.scrollIntoView({ block: 'center' });
    if (await realClick(el)) return 'real';
    if (/^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName)) { try { el.focus(); } catch (e) {} el.dispatchEvent(new FocusEvent('focusin', { bubbles: true })); }
    for (const t of ['pointerdown', 'mousedown', 'pointerup', 'mouseup']) el.dispatchEvent(new MouseEvent(t, { bubbles: true, cancelable: true, view: window }));
    el.click();
    return 'script';
  }
  // 1.76 (owner Dec 13 21:21 "không chọn được ngày 14/12"): the date field is a RANGE picker
  // (#list-av-management-date-selector__calendar, day cells role=checkbox data-date, aria-checked = inside the range).
  // Its text is "13 tháng 12, 2026 – 12 tháng 1, 2027" when closed but "2026-12-13 — 2027-01-12" while open/focused.
  // The range is now READ exactly (first + last date), never "contains the day" (13/12 used to match the default
  // range 13/12 → 12/1, i.e. a whole month), and checked on the calendar cells too. No more typing into the field.
  const VI_DATE = (s) => { const [y, m, d] = s.split('-').map(Number); return `${d} tháng ${m}, ${y}`; };
  function datesIn(text) {                    // every date written in the field, in order → ['2026-12-14', …]
    const f = fold(text), out = [];
    // 1.83: also "15 thg 12, 2026" (Booking's short Vietnamese month) and "15/12/2026"
    const re = /(\d{4})-(\d{1,2})-(\d{1,2})|(\d{1,2}) th(?:an)?g (\d{1,2}),? (\d{4})|(\d{1,2}) ([a-z]{3})[a-z]*\.?,? (\d{4})|([a-z]{3})[a-z]*\.? (\d{1,2}),? (\d{4})|(\d{1,2})\/(\d{1,2})\/(\d{4})/g;
    let m;
    while ((m = re.exec(f))) {
      let y, mo, d;
      if (m[1]) [y, mo, d] = [m[1], m[2], m[3]];
      else if (m[4]) [d, mo, y] = [m[4], m[5], m[6]];
      else if (m[7]) [d, mo, y] = [m[7], EN_M.indexOf(m[8]) + 1, m[9]];
      else if (m[10]) [mo, d, y] = [EN_M.indexOf(m[10]) + 1, m[11], m[12]];
      else [d, mo, y] = [m[13], m[14], m[15]];
      if (+mo >= 1 && +mo <= 12 && +d >= 1 && +d <= 31) out.push(iso(+y, +mo, +d));
    }
    return out;
  }
  // 1.77 the "Thứ" (weekday) box. Real pages: VI "Thứ 2 – Chủ Nhật", EN "Sunday" (Booking narrows it to the days of a short
  // range: one Sunday → "Sunday"). Read in both languages → the set of weekdays (0 = Monday … 6 = Sunday), or null.
  const WDAYS = [[/^(thu (2|hai)|t2|monday|mon)$/, 0], [/^(thu (3|ba)|t3|tuesday|tues?)$/, 1], [/^(thu (4|tu)|t4|wednesday|wed)$/, 2],
    [/^(thu (5|nam)|t5|thursday|thurs?|thu)$/, 3], [/^(thu (6|sau)|t6|friday|fri)$/, 4], [/^(thu (7|bay)|t7|saturday|sat)$/, 5],
    [/^(chu nhat|cn|sunday|sun)$/, 6]];
  function weekdaysIn(text) {
    const f = fold(text).replace(/\./g, '');
    if (!f) return null;
    if (/^(tat ca|moi ngay|hang ngay|ca tuan|all|all days|every day|everyday|daily)( (cac )?ngay)?$/.test(f)) return [0, 1, 2, 3, 4, 5, 6];
    const toks = f.match(/thu (2|3|4|5|6|7|hai|ba|tu|nam|sau|bay)|chu nhat|\bt[2-7]\b|\bcn\b|[a-z]+|[-–—]|\bden\b|\bto\b/g) || [];
    const seq = [];
    for (const t of toks) {
      if (/^([-–—]|den|to)$/.test(t)) { seq.push('-'); continue; }
      const w = WDAYS.find(([re]) => re.test(t));
      if (w) seq.push(w[1]);
      else if (!/^(and|va|thu|chu|nhat|ngay|and)$/.test(t)) return null;     // a word we do not know → do not guess
    }
    const out = new Set();
    for (let i = 0; i < seq.length; i++) {
      if (seq[i] === '-') continue;
      if (seq[i + 1] === '-' && typeof seq[i + 2] === 'number') {
        for (let k = seq[i]; ; k = (k + 1) % 7) { out.add(k); if (k === seq[i + 2]) break; }
        i += 2;
      } else out.add(seq[i]);
    }
    return out.size ? [...out].sort() : null;
  }
  // the weekdays a range really has (a week or more = all 7)
  function weekdaysOf(a, b) {
    const out = new Set();
    const t0 = Date.UTC(...a.split('-').map((x, i) => +x - (i === 1 ? 1 : 0)));
    const t1 = Date.UTC(...b.split('-').map((x, i) => +x - (i === 1 ? 1 : 0)));
    for (let t = t0; t <= t1 && out.size < 7; t += 86400000) out.add((new Date(t).getUTCDay() + 6) % 7);
    return [...out].sort();
  }
  const selText = (btn) => {                  // a Booking listbox button's chosen text ("Sunday", "Phòng Thường Hội Vũ")
    if (!btn) return '';
    const sp = (btn.getAttribute('aria-labelledby') || '').split(/\s+/).map((i) => i && document.getElementById(i)).find((e) => e && btn.contains(e));
    return (sp || btn).textContent.replace(/\s+/g, ' ').trim();
  };
  const rangeOf = (inp) => { const ds = datesIn(inp ? (inp.value || inp.textContent) : ''); return ds.length ? [ds[0], ds[ds.length - 1]] : null; };
  const calBox = () => document.getElementById('list-av-management-date-selector__calendar');
  // the range the open calendar shows: first and last ticked day, and every day between ticked (one block)
  function calRange() {
    const box = calBox();
    if (!box) return null;
    const on = [...box.querySelectorAll('[role="checkbox"][data-date]')].filter((c) => c.getAttribute('aria-checked') === 'true').map((c) => c.getAttribute('data-date')).sort();
    return on.length ? [on[0], on[on.length - 1]] : null;
  }
  const dateOk = (inp, a, b) => {
    const r = rangeOf(inp);
    if (r) return r[0] === a && r[1] === b;
    const c = calRange();                     // field text not readable → trust the calendar
    return !!c && c[0] === a && c[1] === b;
  };
  function dayCell(s) {
    const [y, m, d] = s.split('-').map(Number);
    const box = calBox();
    const inBox = box && [...box.querySelectorAll(`[data-date="${s}"]`)].find((e) => !ours(e) && shown(e));
    if (inBox) return inBox;
    const el = [...document.querySelectorAll(`[data-date="${s}"], [data-day="${s}"], [data-value="${s}"]`)].find((e) => shown(e) && !ours(e));
    if (el) return el;
    const pats = [`${d} thang ${m} ${y}`, `${d} thang ${m}, ${y}`, `ngay ${d} thang ${m} nam ${y}`, `${d} ${EN_M[m - 1]}`, `${EN_M[m - 1]}[a-z]* ${d},? ${y}`];
    return [...document.querySelectorAll('[aria-label]')].find((e) => shown(e) && !ours(e) &&
      pats.some((p) => new RegExp('(^|\\D)' + p + '(\\D|$)').test(fold(e.getAttribute('aria-label'))))) || null;
  }
  const calOpen = () => { const b = calBox(); return !!b && shown(b) && !!b.querySelector('[data-date]'); };
  async function showMonth(s) {               // move the open calendar until the day is on screen
    let cell = dayCell(s);
    const NX = /thang sau|thang tiep|next month|^next$|tiep theo/, PV = /thang truoc|previous month|prev month|^previous$|^prev$/;
    for (let i = 0; i < 14 && !cell; i++) {
      const box = calBox() || document;
      // 1.77: the calendar may show a LATER month (it opens where the last range was) → go back first
      const seen = [...box.querySelectorAll('[data-date]')].filter((e) => !ours(e) && shown(e)).map((e) => e.getAttribute('data-date')).sort();
      const re = seen.length && s < seen[0] ? PV : NX;
      const nx = [...box.querySelectorAll('button, [role="button"]')].find((e) => shown(e) && re.test(fold(e.getAttribute('aria-label') || e.textContent)))
        || clickables().find((e) => re.test(fold(e.getAttribute('aria-label') || e.textContent)));
      if (!nx) break;
      await press(nx); await wait(450); cell = dayCell(s);
    }
    return cell;
  }
  // ── 1.81 (owner Dec 14 00:25: "nhấp thẳng vào cái giá tiền của ngày hôm đó của phòng đó … bảng bên này sẽ hiện ra …
  // nhiều ngày thì có cái nút màu xanh … kéo sang"): the way a person does it on the real page. A click on a room's day
  // cell in the grid selects THAT room and THAT day — the "Ngày & giá" panel then shows only that room's boxes (real
  // English page 09:05: "Selected rooms", one inventory box av-management-inventory-input-<id>, one price box <id>-…);
  // more days = drag the selection's blue grip (grip-right) to the last day, or — the last day off screen — type the
  // range into the date field (that typing is proven on the real page: 1.80 trace 00:19). No room list, no calendar.
  const invIds = () => [...document.querySelectorAll('[id^="av-management-inventory-input-"]')].filter((e) => !ours(e)).map((e) => e.id.slice(30));
  const priceIds = () => [...document.querySelectorAll('input[data-test-id="price-input"]')].map((e) => String(e.id || '').split('-')[0]).filter(Boolean);
  // the panel works on THIS room only: its own boxes and no other room's
  const roomOnly = (rid) => { const a = [...new Set([...invIds(), ...priceIds()])]; return a.length > 0 && a.every((x) => x === String(rid)); };
  const panelRooms = () => [...new Set([...invIds(), ...priceIds()])].join(',') || 'không ô nào';
  function gridCell(rid, d) {
    const b = document.querySelector(`[data-test-id="room-${rid}"]`);
    if (!b) return null;
    return b.querySelector(`[data-test-id="rate"] [data-test-id="main-occupancy"] [data-test-id="cell-${d}"]`)
      || b.querySelector(`[data-test-id="rooms-to-sell-row"] [data-test-id="cell-${d}"]`);
  }
  const stickyW = () => { const f = document.querySelector('[data-test-id="room-"] [data-test-id="first-cell"], [data-test-id="first-cell"]'); return f ? f.getBoundingClientRect().width : 0; };
  const gridRect = () => { const sc = document.querySelector('[data-test-id="scroll-sync"]'); return sc ? sc.getBoundingClientRect() : { left: 0, right: innerWidth }; };
  function onGrid(el) {                        // on screen, right of the sticky room-name column, left of the panel
    const r = el.getBoundingClientRect(), g = gridRect(), sc = hScroller(el);
    const side = document.querySelector('[data-test-id="sidebar"], [data-test-id="sidebar-wrapper"]');
    const sl = side ? side.getBoundingClientRect().left : 0;
    const right = Math.min(innerWidth, g.right, sc ? sc.getBoundingClientRect().right : innerWidth, sl > 0 ? sl : innerWidth);
    const left = Math.max(g.left, sc ? sc.getBoundingClientRect().left : 0) + stickyW();
    return r.width > 0 && r.height > 0 && r.left >= left - 2 && r.right <= right + 2 && r.top >= 0 && r.bottom <= innerHeight;
  }
  function hScroller(el) {
    for (let p = el.parentElement; p; p = p.parentElement) {
      const cs = getComputedStyle(p);
      if (p.scrollWidth > p.clientWidth + 4 && /(auto|scroll)/.test(cs.overflowX || '')) return p;
    }
    return null;
  }
  async function bringCell(c) {                // the day just right of the room-name column, the row mid-screen
    // centre first (never under the sticky room-name column, whatever scrolls the grid), then — when the grid's own
    // scroller is known — move it left so more of the following days are on screen for a drag
    try { c.scrollIntoView({ block: 'center', inline: 'center' }); } catch (e) { c.scrollIntoView(); }
    await wait(250);
    const sc = hScroller(c);
    if (sc) {
      const want = Math.max(gridRect().left, sc.getBoundingClientRect().left) + stickyW() + 6, r = c.getBoundingClientRect();
      if (Math.abs(r.left - want) > 4) { sc.scrollLeft += Math.round(r.left - want); await wait(300); }
      if (!onGrid(c)) { try { c.scrollIntoView({ block: 'center', inline: 'center' }); } catch (e) {} await wait(250); }   // back to the centre
    }
  }
  const mid = (el) => { const r = el.getBoundingClientRect(); return { x: Math.round(r.left + r.width / 2), y: Math.round(r.top + r.height / 2) }; };
  // a click ON THE GRID: a real click at the cell's centre (whatever layer of Booking's grid lies on top takes it, as for
  // a hand); without DevTools a script mouse sequence with the same coordinates
  async function gridClick(el) {
    const p = mid(el);
    if (dbg) {
      const r = await dbgSend({ op: 'click', x: Math.round(p.x * kx), y: Math.round(p.y * ky) });
      if (r && r.ok) return 'real';
    }
    const o = { bubbles: true, cancelable: true, view: window, clientX: p.x, clientY: p.y, button: 0, buttons: 1 };
    const t = document.elementFromPoint(p.x, p.y) || el;
    for (const k of ['pointerdown', 'mousedown']) t.dispatchEvent(new MouseEvent(k, o));
    for (const k of ['pointerup', 'mouseup', 'click']) t.dispatchEvent(new MouseEvent(k, { ...o, buttons: 0 }));
    return 'script';
  }
  async function gridDrag(from, to) {          // press on `from`, move to `to` (several steps), release
    const a = mid(from), b = mid(to);
    if (dbg) {
      const r = await dbgSend({ op: 'drag', x1: Math.round(a.x * kx), y1: Math.round(a.y * ky), x2: Math.round(b.x * kx), y2: Math.round(a.y * ky) });
      if (r && r.ok) return 'real';
    }
    const o = (x, y, buttons) => ({ bubbles: true, cancelable: true, view: window, clientX: x, clientY: y, button: 0, buttons });
    const t0 = document.elementFromPoint(a.x, a.y) || from;
    t0.dispatchEvent(new MouseEvent('pointerdown', o(a.x, a.y, 1))); t0.dispatchEvent(new MouseEvent('mousedown', o(a.x, a.y, 1)));
    for (let i = 1; i <= 6; i++) {
      const x = Math.round(a.x + (b.x - a.x) * i / 6), t = document.elementFromPoint(x, a.y) || document;
      t.dispatchEvent(new MouseEvent('pointermove', o(x, a.y, 1))); t.dispatchEvent(new MouseEvent('mousemove', o(x, a.y, 1)));
      await wait(60);
    }
    const t1 = document.elementFromPoint(b.x, a.y) || to;
    t1.dispatchEvent(new MouseEvent('pointerup', o(b.x, a.y, 0))); t1.dispatchEvent(new MouseEvent('mouseup', o(b.x, a.y, 0)));
    return 'script';
  }
  async function pickByCell(root, job) {
    const a = job.from, b = job.to, rid = String(job.room_id);
    let c = gridCell(rid, a);
    if (!c) return `không thấy ô ngày ${a} của phòng này trên lưới lịch`;
    await bringCell(c);
    c = gridCell(rid, a) || c;
    if (!onGrid(c)) return `ô ngày ${a} không lên được màn hình`;
    const good1 = () => roomOnly(rid) && dateOk(fieldNow(null), a, a);
    // the price text itself (what the owner clicks); then the cell's "VND" corner if that did not select it
    const tries = [c.querySelector('[data-test-id="placeholder"]'), c.querySelector('.av-cal-list-cell__caption'), c].filter(Boolean);
    for (const t of tries) {
      const how = await gridClick(t);
      for (let k = 0; k < 12 && !good1(); k++) await wait(300);
      trace.push(`ô ${a} (${how}): "${fieldTxt(null)}" · phòng ${panelRooms()}`);
      if (good1()) break;
    }
    if (!roomOnly(rid)) return `bấm ô ${a} nhưng khung bên phải không chỉ còn phòng này (đang: ${panelRooms()})`;
    if (!dateOk(fieldNow(null), a, a)) return `bấm ô ${a} nhưng ô ngày đang là "${fieldTxt(null)}"`;
    if (b === a) return '';
    // several days: drag the blue grip of the selection (or the cell itself) to the last day — when it is on screen
    const last = gridCell(rid, b);
    if (last && onGrid(last)) {
      const cy = mid(c).y;
      const grips = [...document.querySelectorAll('[data-test-id="grip-right"]')].filter((g) => { const r = g.getBoundingClientRect(); return r.width > 0 || r.height > 0; });
      const grip = grips.sort((p, q) => Math.abs(mid(p).y - cy) - Math.abs(mid(q).y - cy))[0];
      const how = await gridDrag(grip && onGrid(grip) ? grip : c, last);
      for (let k = 0; k < 10 && !dateOk(fieldNow(null), a, b); k++) await wait(300);
      trace.push(`kéo → ${b} (${how}${grip ? ', nút xanh' : ''}): "${fieldTxt(null)}" · phòng ${panelRooms()}`);
      if (dateOk(fieldNow(null), a, b) && roomOnly(rid)) return '';
    }
    // the last day off screen / the drag did not take: type the range into the date field
    const t = await typeDates(root, a, b);
    trace.push(`gõ ${a} — ${b}: "${fieldTxt(null)}" · phòng ${panelRooms()}${t ? ' · ' + t : ''}`);
    if (!dateOk(fieldNow(null), a, b)) return `không đặt được ngày ${a} → ${b} (ô ngày đang là "${fieldTxt(null)}")`;
    if (!roomOnly(rid)) return `sau khi đặt ngày, khung không còn chỉ phòng này (đang: ${panelRooms()})`;
    return '';
  }
  // type "YYYY-MM-DD — YYYY-MM-DD" into the date field (real select-all + typing + Enter), then close it beside
  async function typeDates(root, a, b) {
    if (!dbg) return 'không gõ được (không có chuột / phím thật)';
    const f = fieldNow(null);
    if (!f) return 'không thấy ô ngày';
    await press(f); await wait(400);
    if (!await realKey('SelectAll')) return 'không chọn được chữ trong ô ngày';
    await dbgSend({ op: 'text', text: `${a} — ${b}` }); await wait(400);
    await realKey('Enter'); await wait(600);
    await closeCal((findPanel() || {}).root || root); await wait(400);
    return '';
  }

  // 1.80 (owner Dec 13 23:52, job 88: the calendar opened with REAL clicks and showed 14 → 14 ticked, but the field went
  // back to "13/12 – 12/1": the calendar was closed with Esc = Booking's CANCEL). A person closes it by clicking beside
  // it. Three ways, each checked on the FIELD itself (never Lưu on a wrong range): (1) click start, end, click beside ·
  // (2) the same + a real Enter · (3) type the range the way the field shows it while open ("2026-12-14 — 2026-12-14")
  // + Enter. `trace` = what each way saw (kept in the failure snapshot).
  let trace = [];
  const fieldNow = (inp) => document.getElementById('list-av-management-date-selector') || inp;
  const fieldTxt = (inp) => { const f = fieldNow(inp); return f ? String(f.value || f.textContent || '').trim().slice(0, 60) : ''; };
  async function openCal(inp) {
    if (calOpen()) return true;
    await press(inp); for (let k = 0; k < 8 && !calOpen(); k++) await wait(300);
    if (calOpen()) return true;
    try { inp.blur(); inp.focus(); } catch (e) {}   // blur first: an already focused field gets no new focus
    inp.dispatchEvent(new FocusEvent('focus')); inp.dispatchEvent(new FocusEvent('focusin', { bubbles: true }));
    inp.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowDown', code: 'ArrowDown', bubbles: true }));
    for (let k = 0; k < 6 && !calOpen(); k++) await wait(300);
    if (!calOpen()) { await press(inp); for (let k = 0; k < 8 && !calOpen(); k++) await wait(300); }
    return calOpen();
  }
  // close the calendar like a hand: a click on the panel's own title beside it (never Esc = cancel)
  async function closeCal(root) {
    for (let k = 0; k < 2 && calOpen(); k++) {
      const t = root.querySelector('[data-test-id="av-management-status-title"]') || document.querySelector('[data-test-id="av-management-status-title"]')
        || root.querySelector('h3, h2') || root;
      await press(t); await wait(500);
    }
    if (calOpen()) {                          // a click elsewhere did not close it: Tab moves on like a person would
      if (!await realKey('Tab')) fieldNow(null)?.blur();
      await wait(500);
    }
  }
  async function realKey(key) {
    if (!dbg) return false;
    const r = await dbgSend({ op: 'key', key });
    return !!(r && r.ok);
  }
  async function clickRange(inp, a, b) {
    if (!await openCal(inp)) return `lịch chọn ngày không mở ra (${dbg ? 'đã bấm chuột thật' : 'không bấm chuột thật được'})`;
    const ca = await showMonth(a);
    if (!ca) return `không thấy ngày ${a} trong lịch chọn ngày`;
    await press(ca); await wait(450);
    const cb = await showMonth(b);
    if (!cb) return `không thấy ngày ${b} trong lịch chọn ngày`;
    await press(cb); await wait(600);
    return '';
  }
  async function pickDates(root, a, b) {
    const inp = [root.querySelector('#list-av-management-date-selector'), document.getElementById('list-av-management-date-selector')].find((e) => e && shown(e))
      || [...root.querySelectorAll('input, [role="combobox"], button')].find((e) => shown(e) && datesIn(e.value || e.textContent).length);
    if (!inp) return { why: 'không thấy ô chọn ngày trong khung "Ngày & giá"' };
    trace.push(`ô ngày lúc đầu: "${fieldTxt(inp)}"`);
    if (dateOk(inp, a, b)) return { inp };
    const ok = () => !calOpen() && dateOk(fieldNow(inp), a, b);
    let why = '';
    // 1.81: typing first — the only way that took on the real page (1.80 trace 00:19)
    if (dbg) {
      const t = await typeDates(root, a, b);
      trace.push(`gõ: "${fieldTxt(inp)}"${t ? ' · ' + t : ''}`);
      if (ok()) return { inp: fieldNow(inp) };
    }
    // (1) click the days, then click beside
    why = await clickRange(inp, a, b);
    trace.push(`1: ${why || 'lịch ' + (calRange() || ['?']).join('→')}`);
    if (!why) {
      const ap = [...(calBox() || document).querySelectorAll('button')].find((e) => shown(e) && /^(ap dung|xong|chon|apply|done|ok)$/.test(fold(e.textContent)));
      if (ap) { await press(ap); await wait(500); }
      await closeCal(root); await wait(300);
      trace.push(`1 đóng: "${fieldTxt(inp)}"`);
      if (ok()) return { inp: fieldNow(inp) };
    }
    // (2) again + a real Enter on the end day, then beside
    if (dbg) {
      why = await clickRange(fieldNow(inp), a, b);
      if (!why) {
        await realKey('Enter'); await wait(500);
        trace.push(`2 Enter: "${fieldTxt(inp)}" ${calOpen() ? 'lịch mở' : 'lịch đóng'}`);
        await closeCal(root); await wait(300);
        trace.push(`2 đóng: "${fieldTxt(inp)}"`);
        if (ok()) return { inp: fieldNow(inp) };
      } else trace.push('2: ' + why);
      // (3) type it: select the field's text, write "a — b", Enter, then beside
      const f = fieldNow(inp);
      await press(f); await wait(400);
      if (await realKey('SelectAll')) {
        await dbgSend({ op: 'text', text: `${a} — ${b}` }); await wait(400);
        await realKey('Enter'); await wait(600);
        trace.push(`3 gõ: "${fieldTxt(inp)}"`);
        await closeCal(root); await wait(400);
        trace.push(`3 đóng: "${fieldTxt(inp)}"`);
        if (ok()) return { inp: fieldNow(inp) };
      }
    }
    if (calOpen()) await closeCal(root);
    const r = rangeOf(fieldNow(inp));
    return { why: `không chọn được ngày ${a} → ${b} trong khung "Ngày & giá" (ô ngày đang là ${r ? r.join(' → ') : fieldTxt(inp) || '?'})` };
  }
  // the inputs of one section (Phòng trống / Giá) of one room: walk the panel in page order
  function sectionInput(root, sec, job, names) {
    const want = fold(job.room), others = names.map(fold).filter((n) => n !== want);
    let cur = '', curId = '', found = null;
    const w = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT);
    for (let el = w.currentNode; el && !found; el = w.nextNode()) {
      const t = fold(own(el));
      if (t) {
        if (/^phong trong$|^availability$|^rooms to sell$/.test(t)) { cur = 'avail'; curId = ''; }
        else if (/^gia$|^price$|^rates?$/.test(t)) { cur = 'price'; curId = ''; }
        const id = /(?:id phong|room id)\s*:?\s*(\d{6,12})/.exec(t);
        if (id) curId = id[1];
        else if (t === want || (t.startsWith(want) && t.length < want.length + 4)) curId = curId === job.room_id ? curId : 'name:' + want;
        else if (others.includes(t)) curId = 'name:' + t;
      }
      if (el.tagName === 'INPUT' && cur === sec && shown(el) && !/^(radio|checkbox|hidden)$/i.test(el.type)
          && (curId === String(job.room_id) || curId === 'name:' + want)) found = el;
    }
    return found;
  }
  // Mở / Đóng: the first radio pair of the panel (the room-level one, above the rate plans)
  function openRadios(root) {
    const ins = [...root.querySelectorAll('input[type="radio"]')];
    const lab = (i) => fold((i.labels && i.labels[0] ? i.labels[0].textContent : '') || i.getAttribute('aria-label') || i.parentElement?.textContent || '');
    const byName = {};
    ins.forEach((i) => { (byName[i.name || '_'] = byName[i.name || '_'] || []).push(i); });
    for (const g of Object.values(byName)) {
      const mo = g.find((i) => /^(mo|open)\b/.test(lab(i))), dong = g.find((i) => /^(dong|close)/.test(lab(i)));
      if (mo && dong) return { mo, dong };
    }
    return null;
  }
  async function pickRadio(r) {
    const tgt = r.labels && r.labels[0] && shown(r.labels[0]) ? r.labels[0] : r;
    await press(tgt);
    await wait(250);
    if (!r.checked) { r.checked = true; r.dispatchEvent(new Event('change', { bubbles: true })); r.dispatchEvent(new Event('click', { bubbles: true })); }
  }
  const roomTitle = (root) => fold(((root.isConnected ? root : document).querySelector('[data-test-id="av-management-status-title"]') || {}).textContent || '');
  const roomBtn = () => document.querySelector('[data-test-id="list-av-management-room-selector"]');
  // the panel's "Tất cả các phòng" listbox button → this room only; checked by the title above Mở / Đóng
  // 1.75 (real page 09:18): the panel's room list = checkboxes value="<Số ID phòng>" (all ticked) + "Xóa" / "Xong" —
  // the room is found by its ID (its NAME changes with the page language: "Deluxe King Studio" / "Studio Deluxe Có …")
  const roomBox = (id) => [...document.querySelectorAll(`input[type="checkbox"][value="${id}"]`)].find((i) => !ours(i) && (shown(i) || (i.labels && i.labels[0] && shown(i.labels[0])))) || null;
  const boxName = (i) => fold(i && i.labels && i.labels[0] ? i.labels[0].textContent : '');
  async function pickRoom(root, btn, job) {
    const id = String(job.room_id);
    let want = '';
    // chosen = the room button's own chosen text equals the ticked box's name (both written by Booking in the SAME
    // language). The title above Mở / Đóng is NOT used: on an English page it says "Selected rooms", not the name.
    const done = () => { const t = roomTitle(root), sel = fold(selText(roomBtn() || btn)); return !!want && (sel === want || t === want); };
    const tick = async (i, on) => { if (i.checked !== on) { await press(i.labels && i.labels[0] && shown(i.labels[0]) ? i.labels[0] : i); await wait(350); } };
    for (let attempt = 0; attempt < 2; attempt++) {
      if (!roomBox(id)) { await press(roomBtn() || btn); for (let k = 0; k < 10 && !roomBox(id); k++) await wait(300); }
      const me = roomBox(id);
      if (!me) return false;
      want = boxName(me);
      const box = me.closest('fieldset') || me.parentElement.parentElement;
      const pop = box.parentElement && box.closest('div[id]') || document;
      const clear = [...pop.querySelectorAll('button')].find((x) => /^(xoa|xoa het|xoa tat ca|bo chon|bo chon tat ca|clear|clear all|deselect all|unselect all|reset)$/.test(fold(x.textContent)) && shown(x));
      if (clear) { await press(clear); await wait(400); }
      const list = () => { const m = roomBox(id); const f = m && (m.closest('fieldset') || m.parentElement.parentElement); return f ? [...f.querySelectorAll('input[type="checkbox"]')] : []; };
      for (const i of list()) if (i.value !== id) await tick(i, false);
      await tick(roomBox(id) || me, true);
      const others = list().filter((i) => i.value !== id && i.checked);
      if (!(roomBox(id) || me).checked || others.length) return false;
      const ok = [...pop.querySelectorAll('button')].find((x) => /^(xong|done|ap dung|apply|ok|xac nhan|confirm|chon|select)$/.test(fold(x.textContent)) && shown(x));
      if (ok) await press(ok);                  // (no Esc: on Booking Esc = cancel)
      for (let k = 0; k < 6 && !done(); k++) await wait(400);
      if (!done() && roomBox(id)) { await press(roomBtn() || btn); for (let k = 0; k < 6 && !done(); k++) await wait(400); }   // the button again closes the list
      if (done()) return want;
    }
    return false;
  }
  // Booking's answer after Lưu: "Đã lưu" / "Đã cập nhật" / "Saved" … = done (not an error)
  // 1.83 (job 159 "Không có thay đổi nào cần lưu"): Booking already had it → nothing to save, not an error (the grid read
  // again after the reload still decides)
  const saidSaved = (t) => /^(da luu|da cap nhat|luu thanh cong|cap nhat thanh cong|thanh cong|saved|changes saved|your changes (have been|were) saved|updated|success|khong co thay doi( nao)?( can luu)?|no changes( to save)?)\b/.test(fold(t))
    && fold(t).length < 80;
  async function applyPanel(job, names, beforeSave) {
    const pn = await openPanel();
    if (!pn) return { why: 'không mở được khung "Ngày & giá" bên phải lịch' };
    let root = pn.root;
    trace = [`đầu: "${fieldTxt(null)}" · phòng ${panelRooms()}`, dbg ? 'chuột thật' : 'chuột script'];
    const cellWhy = await pickByCell(root, job);
    trace.push('ô lưới: ' + (cellWhy || 'được'));
    const viaCell = !cellWhy;
    root = (findPanel() || {}).root || root;
    let d = { inp: fieldNow(null) };
    if (!viaCell) {                                  // fallback: the panel's own date field + room list
      d = await pickDates(root, job.from, job.to);
      if (d.why) return { why: `${cellWhy}; ${d.why}` };
    }
    await wait(500);
    // the weekday box must hold every weekday the range has (a narrower choice would skip days). Booking narrows it by
    // itself to the days of a short range (one Sunday → "Sunday" / "Chủ Nhật"); a week or more → "Thứ 2 – Chủ Nhật".
    const need = weekdaysOf(job.from, job.to);
    const wkOk = (have) => !!have && need.every((k) => have.includes(k));
    const wk = [...root.querySelectorAll('select')].find((s) => [...s.options].some((o) => weekdaysIn(o.text) && weekdaysIn(o.text).length === 1));
    const wkb = document.querySelector('[data-test-id="list-av-management-weekday-selector"]');
    if (wkb) {
      for (let k = 0; k < 6 && !wkOk(weekdaysIn(selText(wkb))); k++) await wait(400);
      if (!wkOk(weekdaysIn(selText(wkb)))) return { why: `ô chọn thứ đang là "${selText(wkb)}" — không đủ các thứ của ${job.from} → ${job.to}` };
    } else if (wk) {
      const all = [...wk.options].find((o) => wkOk(weekdaysIn(o.text)) && weekdaysIn(o.text).length === 7) || [...wk.options].find((o) => wkOk(weekdaysIn(o.text)));
      if (all && wk.value !== all.value) setVal(wk, all.value);
      if (!all || wk.value !== all.value) return { why: 'không chọn được đủ các thứ trong tuần cho khoảng ngày này' };
    } else return { why: 'không thấy ô chọn thứ trong khung "Ngày & giá"' };
    // the room selector: this room type only (Mở/Đóng of "Tất cả các phòng" would close every room)
    const rs = [...root.querySelectorAll('select')].find((s) => [...s.options].some((o) => /tat ca cac phong|all rooms/.test(fold(o.text))));
    const rbtn = root.querySelector('[data-test-id="list-av-management-room-selector"]');
    let picked = '';
    // 1.77: EVERY order picks its room (Booking keeps the last choice: after "Đóng 104 TN" the panel shows only 104 TN's
    // boxes, so a price for 102 had no box) — and a price / Phòng trống then touches that one room only
    if (viaCell) {
      picked = 'cell';                               // the grid click chose the room: checked below by its own boxes
    } else if (!rs && rbtn) {
      picked = await pickRoom(root, rbtn, job);
      if (!picked) return { why: `không chọn được loại phòng "${job.room}" (ID ${job.room_id}) trong khung "Ngày & giá"` };
      root = (findPanel() || {}).root || root;       // the panel may be drawn again after the room choice
    } else if (rs) {
      const o = [...rs.options].find((x) => fold(x.text) === fold(job.room)) || [...rs.options].find((x) => fold(x.text).startsWith(fold(job.room)));
      if (!o) return { why: `không thấy loại phòng "${job.room}" trong khung "Ngày & giá"` };
      if (rs.value !== o.value) { setVal(rs, o.value); await wait(1200); }
      if (rs.value !== o.value) return { why: `không chọn được loại phòng "${job.room}"` };
    } else if (!rbtn && job.open !== null && job.open !== undefined) return { why: 'không thấy ô chọn loại phòng — không Mở/Đóng để tránh đổi cả chỗ nghỉ' };
    const checks = [];
    if (job.open !== null && job.open !== undefined) {
      const ro = root.querySelector('input[data-test-id="room-status-open"]'), rc = root.querySelector('input[data-test-id="room-status-closed"]');
      const r = ro && rc ? { mo: ro, dong: rc } : openRadios(root);
      if (!r) return { why: 'không thấy nút Mở / Đóng' };
      await pickRadio(job.open ? r.mo : r.dong);
      await wait(400);
      checks.push(() => (job.open ? r.mo : r.dong).checked || 'Mở/Đóng chưa đúng');
    }
    // the panel must work on THIS room only (its own boxes, no other room's) — language-free, for every way
    checks.push(() => roomOnly(job.room_id) || `khung bên phải không chỉ còn phòng ${job.room} (đang: ${panelRooms()})`);
    if (!viaCell && rbtn && !rs) checks.push(() => { const t = fold(selText(roomBtn() || rbtn)); return (!!picked && t === picked) || 'ô chọn phòng đang là "' + selText(roomBtn() || rbtn) + '", không phải ' + job.room; });
    for (const [sec, v, label] of [['avail', job.to_sell, 'Phòng trống'], ['price', job.price, 'Giá']]) {
      if (v === null || v === undefined) continue;
      const inp = (sec === 'avail' ? document.getElementById('av-management-inventory-input-' + job.room_id)
        : [...root.querySelectorAll('input[data-test-id="price-input"]')].find((i) => i.id.startsWith(job.room_id + '-')))
        || sectionInput(root, sec, job, names);
      if (!inp) return { why: `không thấy ô "${label}" của ${job.room}` };
      setVal(inp, String(v));
      await wait(400);
      if (digits(inp.value) !== String(v)) { setVal(inp, String(v)); await wait(400); }
      checks.push(() => digits(inp.value) === String(v) || `ô ${label} đang là "${inp.value}", không phải ${v}`);
    }
    await wait(800);
    checks.push(() => dateOk(fieldNow(d.inp), job.from, job.to) || `ngày trong khung bị đổi ("${fieldTxt(d.inp)}")`);
    for (const c of checks) { const r = c(); if (r !== true) return { why: r }; }
    const sv = findPanel()?.save;
    if (!sv) return { why: 'nút "Lưu" bị khóa sau khi điền — Booking không nhận số này' };
    const alerts = () => [...document.querySelectorAll('[role="alert"], [class*="error" i], [class*="critical" i]')]
      .filter((e) => shown(e) && !ours(e) && e.textContent.trim()).map((e) => e.textContent.trim().replace(/\s+/g, ' '));
    const was = new Set(alerts());
    await beforeSave();
    await press(sv);
    // Booking's answer: a NEW error box → stop; else wait at least 5 s (the save request must finish before the reload)
    for (let i = 0; i < 20; i++) {
      await wait(700);
      const fresh = alerts().filter((t) => !was.has(t));
      // 1.76 (owner Dec 13 13:42 "Booking báo lỗi khi Lưu: Đã lưu"): Booking's success toast is a role=alert too
      if (fresh.some(saidSaved)) break;
      const bad = fresh.find((t) => !saidSaved(t));
      if (bad) return { why: 'Booking báo lỗi khi Lưu: ' + bad.slice(0, 140), saved: true };
      if (i >= 7 && (!root.isConnected || !findPanel() || /da luu|da cap nhat|thanh cong/.test(fold(root.textContent)))) break;
    }
    return { saved: true };
  }
  // Mở / Đóng of the job's days as they are now: from the fresh grid, else the phone's last read (job.before)
  function keepStatus(job, g) {
    const n = Math.round((Date.parse(job.to) - Date.parse(job.from)) / 86400000) + 1;
    const room = g && g.rooms.find((r) => r.room_id === String(job.room_id));
    const ds = room ? room.days.filter((x) => x.d >= job.from && x.d <= job.to && x.status) : [];
    let st = null;
    if (ds.length >= n) st = [...new Set(ds.map((x) => x.status))];
    else if (job.before && job.before.days >= job.before.of && (job.before.status || []).length) st = job.before.status;
    if (!st) return { why: 'chưa đọc được Mở/Đóng hiện tại của những ngày này (Booking chưa hiện lưới — máy tính khóa màn hình?), không đổi để khỏi mở nhầm ngày đang đóng' };
    const cl = st.includes('closed');
    if (cl && st.length > 1) return { why: 'trong những ngày này có ngày đang Đóng và ngày đang mở — gửi riêng từng đoạn' };
    return { open: !cl };
  }
  // after Lưu + reload: the grid of that room on those days must show the new values
  function compare(job, g) {
    const room = g && g.rooms.find((r) => r.room_id === String(job.room_id));
    if (!room) return { checked: 0, bad: [] };
    const bad = [];
    let checked = 0;
    const R = rowsOf(job.room_id), base = R && R.base ? R.base.name : '';      // 1.83: the base rate's price, when known
    room.days.filter((x) => x.d >= job.from && x.d <= job.to).forEach((x) => {
      checked += 1;
      const dd = x.d.slice(8) + '/' + x.d.slice(5, 7);
      if (job.open === true && x.status === 'closed') bad.push(`${dd} vẫn đóng`);
      if (job.open === false && x.status && x.status !== 'closed') bad.push(`${dd} chưa đóng`);
      if (job.to_sell != null && x.to_sell != null && x.to_sell !== job.to_sell) bad.push(`${dd} phòng trống ${x.to_sell}`);
      const ps = Object.values(x.prices || {});
      const bp = base && x.prices && x.prices[base] != null ? x.prices[base] : null;
      if (job.price != null && (bp != null ? bp !== job.price : ps.length && !ps.includes(job.price))) bad.push(`${dd} giá ${(bp != null ? bp : ps[0]).toLocaleString('vi-VN')}`);
    });
    return { checked, bad };
  }

  // ── 1.83 Booking's NEW calendar (owner Dec 14 22:01, job 165 'không mở được khung "Ngày & giá"') ───────────────────
  // From Dec 14 ~17:30 the right-hand "Ngày & giá" panel is gone (the sidebar = Preferences / Advice only). A selection ON
  // THE GRID opens Booking's popover over it ([data-test-id="bulk-popover"], real page bk_cal_snaps 53): the room's name,
  // rate-name, dates-range ("15 Dec 2026 – 19 Dec 2026"), Open / Close radios (is-closed-input OPEN / CLOSED), price-input,
  // rooms-to-sell-input, submit-cta (Save) / close-cta (Cancel); its fieldset is disabled while it loads. The way a person
  // does it: click the day (drag for several days) on the room's row, wait for the popover, check room + rate + the exact
  // days, fill, read every field back, Save. Anything not matching → Cancel, Booking unchanged. The old panel is still
  // used when a page has it (the change may come account by account).
  const oldUi = () => !!document.querySelector('#rna-sidebar-icon-tab-MANAGE_AV, [data-test-id="list-av-management-submit"], [data-test-id="av-management"]');
  const roomBlock = (rid) => document.querySelector(`[data-test-id="room-${rid}"]`);
  // a room's name as the page writes it: the title without "(Room ID: …)" and whatever follows it (real page of 17866134:
  // "One-Bedroom Apartment (Room ID: 1786613401)Sync calendarBulk edit")
  const cutId = (t) => String(t || '').replace(/\s*\([^()]*\d{6,12}\s*\)[\s\S]*$/, '').replace(/\s+/g, ' ').trim();
  function nameOfBlock(b) {
    if (!b) return '';
    const t = b.querySelector('.av-cal-list-room__title')
      || [...b.querySelectorAll('span, div, h2, h3')].find((e) => /\(\s*(so )?id phong|room id/.test(fold(e.textContent)) && e.textContent.length < 200);
    return t ? cutId(t.textContent) : '';
  }
  const rateNameOf = (rt) => {
    const ne = rt.querySelector('.av-cal-list-rate-name') || rt.querySelector('[data-test-id="expand-toggle"]') || rt.querySelector('[data-test-id="first-cell"]');
    return ((ne || {}).textContent || '').replace(/\s+/g, ' ').trim().replace(/…$/, '').replace(/\s*×.*$/, '');
  };
  // the rows of one room: Room status, Rooms to sell, every rate plan — the BASE rate = the one whose day cells can be
  // typed (js-grid-input; the derived plans "Weekly rate", "Early booker" … are greyed: their price follows the base)
  function rowsOf(rid) {
    const b = roomBlock(rid);
    if (!b) return null;
    const rates = [...b.querySelectorAll('[data-test-id="rate"]')].map((rt) => {
      const row = rt.querySelector('[data-test-id="main-occupancy"]') || rt.querySelector('[data-test-id="row"]');
      const ph = row ? [...row.querySelectorAll('[data-test-id="placeholder"]')] : [];
      return { row, name: rateNameOf(rt), edit: ph.filter((s) => /(^|\s)js-grid-input(\s|$)/.test(s.className || '')).length };
    }).filter((r) => r.row);
    const base = rates.filter((r) => r.edit > 0).sort((p, q) => q.edit - p.edit)[0] || null;
    return { b, name: nameOfBlock(b), base, rates, status: b.querySelector('[data-test-id="status-row"]'), sell: b.querySelector('[data-test-id="rooms-to-sell-row"]') };
  }
  const popEl = () => { const p = document.querySelector('[data-test-id="bulk-popover"]') || document.getElementById('bulk-popover'); return p && !ours(p) && shown(p) ? p : null; };
  function popInfo(p = popEl()) {
    if (!p) return null;
    const q = (s) => p.querySelector(s);
    const fs = q('fieldset');
    const rn = q('[data-test-id="rate-name"]');
    const dr = q('[data-test-id="dates-range"]');
    const rangeTxt = dr ? dr.textContent.replace(/\s+/g, ' ').trim() : '';
    const ds = datesIn(rangeTxt);
    const rs = [...p.querySelectorAll('input[type="radio"]')];
    const lab = (i) => fold((i.labels && i.labels[0] ? i.labels[0].textContent : '') || i.getAttribute('aria-label') || '');
    const btn = (re) => [...p.querySelectorAll('button')].find((x) => re.test(fold(x.textContent)));
    return { el: p, busy: !!(fs && fs.disabled), rate: rn ? rn.textContent.replace(/\s+/g, ' ').trim() : '', rangeTxt,
      range: ds.length ? [ds[0], ds[ds.length - 1]] : null,
      open: rs.find((i) => String(i.value).toUpperCase() === 'OPEN') || rs.find((i) => /^(mo|open)\b/.test(lab(i))) || null,
      closed: rs.find((i) => String(i.value).toUpperCase() === 'CLOSED') || rs.find((i) => /^(dong|close)/.test(lab(i))) || null,
      price: q('input[data-test-id="price-input"]'), sell: q('input[data-test-id="rooms-to-sell-input"]'),
      save: q('[data-test-id="submit-cta"]') || btn(/^(luu|save)$/) || null,
      cancel: q('[data-test-id="close-cta"]') || btn(/^(huy|huy bo|cancel)$/) || null };
  }
  // the popover is about this room: one of its texts is exactly the room's name (same page, same language)
  const popHas = (p, name) => !!name && [...p.querySelectorAll('div, span, p, h2, h3, h4, strong')].some((e) => e.childElementCount === 0 && fold(e.textContent) === fold(name));
  const isOff = (e) => !!e && (e.disabled || e.getAttribute('aria-disabled') === 'true' || (e.matches && e.matches(':disabled')));
  // what a popover / window holds (for the dry run's report and the failure trace)
  function popSum(p) {
    if (!p) return null;
    const tx = (e) => (e ? e.textContent : '').replace(/\s+/g, ' ').trim().slice(0, 50);
    return { text: p.textContent.replace(/\s+/g, ' ').trim().slice(0, 500),
      inputs: [...p.querySelectorAll('input, select, textarea')].slice(0, 30).map((i) => ({ tid: i.getAttribute('data-test-id') || '', id: i.id, type: i.type, name: i.name,
        value: String(i.value).slice(0, 40), checked: !!i.checked, off: isOff(i), lab: tx(i.labels && i.labels[0]) || i.getAttribute('aria-label') || '' })),
      buttons: [...p.querySelectorAll('button, [role="button"]')].slice(0, 30).map((b) => ({ tid: b.getAttribute('data-test-id') || '', t: tx(b), off: isOff(b) })) };
  }
  async function popWait(ms) {
    let p = null;
    for (let t = 0; t < ms && !(p = popEl()); t += 250) await wait(250);
    if (!p) return null;
    for (let t = 0; t < 15000 && popEl() && popInfo().busy; t += 300) await wait(300);    // loading the days' values
    await wait(350);
    return popEl() ? popInfo() : null;
  }
  // close Booking's popover WITHOUT saving: its Cancel, else Esc (= cancel on Booking), else a click on the room's title
  async function popClose(rid) {
    for (let k = 0; k < 4 && popEl(); k++) {
      const i = popInfo();
      if (i.busy) { await wait(1500); continue; }
      if (k === 0 && i.cancel && !isOff(i.cancel)) await press(i.cancel);
      else if (k <= 1) { if (!await realKey('Escape')) document.activeElement?.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', code: 'Escape', keyCode: 27, bubbles: true })); }
      else { const t = (roomBlock(rid) || document).querySelector('.av-cal-list-room__title') || document.querySelector('h1'); if (t) await gridClick(t); }
      for (let t = 0; t < 10 && popEl(); t++) await wait(250);
    }
    return !popEl();
  }
  const modalEl = () => { const c = document.querySelector('[data-test-id="general-modal"] [data-test-id="container"]'); return c && c.childElementCount && shown(c) ? c : null; };
  async function modalClose() {
    for (let k = 0; k < 3 && modalEl(); k++) {
      const m = modalEl();
      const x = m.querySelector('[data-test-id="close-button"]') || [...m.querySelectorAll('button')].find((b) => /^(dong|close)$/.test(fold(b.textContent || b.getAttribute('aria-label'))) && !isOff(b));
      if (k === 0 && x) await press(x); else if (!await realKey('Escape')) document.activeElement?.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', code: 'Escape', keyCode: 27, bubbles: true }));
      for (let t = 0; t < 10 && modalEl(); t++) await wait(250);
    }
    return !modalEl();
  }
  // a number box (price / rooms): the setter, then — not taken (dry run 184: the popover's "Phòng để bán" stayed empty) —
  // a real click + select all + typing, like a hand
  async function fillNum(get, v) {
    const want = String(v);
    let el = get();
    if (!el) return false;
    setVal(el, want); await wait(400);
    if (digits((get() || {}).value) === want) return true;
    if (dbg && (el = get())) {
      await press(el); await wait(250);
      if (await realKey('SelectAll')) { await dbgSend({ op: 'text', text: want }); await wait(450); }
      trace.push(`gõ số ${want}: "${(get() || {}).value}"`);
    }
    return digits((get() || {}).value) === want;
  }
  const cellOf = (row, d) => row && row.querySelector(`[data-test-id="cell-${d}"]`);
  const hitOf = (c) => c.querySelector('[data-test-id="placeholder"]') || c;
  const nextDay = (s) => new Date(Date.parse(s + 'T00:00:00Z') + 864e5).toISOString().slice(0, 10);
  // the last day of a..b whose cell is on screen (a is brought just right of the room-name column first)
  function lastShown(row, a, b) {
    let last = '';
    for (let d = a; d <= b; d = nextDay(d)) { const c = cellOf(row, d); if (c && onGrid(c)) last = d; else if (last) break; }
    return last;
  }
  // select the days a..b on ONE row of the room: a click (one day) or a drag (several) — the way a hand does it
  async function popSelect(row, a, b, label, rid) {
    if (popEl() && !await popClose(rid)) return { why: 'khung nhỏ của Booking đang mở và không đóng lại được' };
    let ca = cellOf(row, a);
    if (!ca) return { why: `không thấy ô ngày ${a} (${label}) trên lịch` };
    await bringCell(ca);
    ca = cellOf(row, a) || ca;
    if (!onGrid(ca)) return { why: `ô ngày ${a} (${label}) không lên được màn hình` };
    const cb = b === a ? ca : cellOf(row, b);
    if (b !== a && !(cb && onGrid(cb))) return { far: true };
    for (let k = 0; k < 2; k++) {
      const how = b === a ? await gridClick(hitOf(ca)) : await gridDrag(hitOf(ca), hitOf(cb));
      const pi = await popWait(7000);
      trace.push(`${label} ${a}${b !== a ? '→' + b : ''} (${how}): ${pi ? `"${pi.rangeTxt}"${pi.rate ? ' · ' + pi.rate : ''}` : 'không hiện khung'}`);
      if (pi) return { pi };
    }
    return { why: `bấm ô ${a} (${label}) nhưng Booking không hiện khung sửa` };
  }
  // which row gets which change: the base rate's popover has Open / Close + Price + Rooms to sell (real page)
  const POP_ROW = { price: 'base', open: 'base', sell: 'base' };
  let POP_OPEN_OK = false;          // Mở/Đóng through the popover: only once the dry run on the real page proved which row closes the ROOM
  // opt: { dry: fill + check, then Cancel (never Save) · beforeSave · keep: the Open/Close the days have now (price /
  // Rooms to sell only: the popover must show that, so Save cannot open a closed day) }
  async function applyPop(job, opt = {}) {
    const R = rowsOf(job.room_id);
    trace = [`lịch mới (khung nhỏ trên lưới) · ${dbg ? 'chuột thật' : 'chuột script'}`];
    if (!R) return { why: `không thấy phòng ${job.room} (ID ${job.room_id}) trên lịch Booking` };
    if (job.open !== null && job.open !== undefined && !POP_OPEN_OK && !opt.dry) return { why: 'Mở/Đóng trên lịch mới của Booking chưa được kiểm tra xong — chưa làm' };
    const pick = POP_ROW.price === 'base' || POP_ROW.open === 'base' || POP_ROW.sell === 'base' ? R.base : null;
    const row = pick ? pick.row : null;
    if (!row) return { why: `không thấy hàng giá sửa được của ${job.room} trên lịch Booking` };
    const label = `hàng ${pick.name || 'giá'}`;
    let cur = job.from, saved = 0;
    const parts = [];
    while (cur <= job.to) {
      let end = job.to;
      let s = await popSelect(row, cur, end, label, job.room_id);
      if (s.far) {                                  // the last day is off screen → the days on screen now, then the rest
        end = lastShown(row, cur, job.to);
        if (!end || end >= job.to) return { why: `không đưa được các ngày ${cur} → ${job.to} lên màn hình`, saved: saved > 0, parts };
        trace.push(`dài quá màn hình → phần ${cur} → ${end}`);
        s = await popSelect(row, cur, end, label, job.room_id);
      }
      if (s.far) return { why: `không chọn được ${cur} → ${end} trên lưới`, saved: saved > 0, parts };
      if (s.why) return { why: s.why, saved: saved > 0, parts };
      const stop = async (why) => { if (opt.dry) await snapshot('probe', `dry ${job.job || ''}: khung kéo — ${why}`); await popClose(job.room_id); return { why, saved: saved > 0, parts }; };
      let pi = s.pi;
      // the popover must be about THIS room, THIS rate and EXACTLY these days
      if (!popHas(pi.el, R.name)) return stop(`khung của Booking không ghi phòng "${R.name}"`);
      if (pi.rate && pick.name && fold(pi.rate) !== fold(pick.name)) return stop(`khung của Booking là giá "${pi.rate}", không phải "${pick.name}"`);
      if (!pi.range || pi.range[0] !== cur || pi.range[1] !== end) return stop(`khung của Booking đang là ngày "${pi.rangeTxt || '?'}", không phải ${cur} → ${end}`);
      // Open / Close as it is now: a price / Rooms to sell alone must not open or close anything
      const st0 = pi.open && pi.open.checked ? 'open' : pi.closed && pi.closed.checked ? 'closed' : '';
      trace.push(`khung: Mở/Đóng ${st0 || 'chưa chọn'} · giá "${pi.price ? pi.price.value : '-'}" · phòng để bán "${pi.sell ? pi.sell.value : '-'}"`);
      if (job.open === null || job.open === undefined) {
        if (st0 && opt.keep === undefined && !opt.dry) return stop('chưa đọc được Mở/Đóng hiện tại của những ngày này — khung kéo chọn không Lưu để khỏi đổi Mở/Đóng');
        if (st0 && opt.keep !== undefined && (st0 === 'open') !== !!opt.keep) return stop(`khung của Booking đang chọn ${st0 === 'open' ? 'Mở' : 'Đóng'} nhưng những ngày này đang ${opt.keep ? 'mở' : 'Đóng'} — không Lưu để khỏi đổi Mở/Đóng`);
      } else {
        const r = job.open ? pi.open : pi.closed;
        if (!r) return stop('không thấy nút Mở / Đóng trong khung của Booking');
        if (!r.checked) await pickRadio(r);
      }
      if (job.to_sell !== null && job.to_sell !== undefined) {
        if (!pi.sell) return stop('không thấy ô "Phòng để bán" trong khung của Booking');
        await fillNum(() => popInfo()?.sell, job.to_sell);
      }
      if (job.price !== null && job.price !== undefined) {
        if (!pi.price) return stop('không thấy ô "Giá" trong khung của Booking');
        await fillNum(() => popInfo()?.price, job.price);
      }
      await wait(700);
      // read EVERYTHING back from the popover as it is now
      pi = popInfo();
      if (!pi) return { why: 'khung của Booking tự đóng khi đang điền — chưa Lưu', saved: saved > 0, parts };
      const bad = [];
      if (!popHas(pi.el, R.name)) bad.push('tên phòng');
      if (!pi.range || pi.range[0] !== cur || pi.range[1] !== end) bad.push(`ngày "${pi.rangeTxt}"`);
      if (job.open !== null && job.open !== undefined && !(job.open ? pi.open : pi.closed)?.checked) bad.push('Mở/Đóng');
      if (job.to_sell !== null && job.to_sell !== undefined && digits(pi.sell?.value) !== String(job.to_sell)) bad.push(`phòng để bán "${pi.sell?.value}"`);
      if (job.price !== null && job.price !== undefined && digits(pi.price?.value) !== String(job.price)) bad.push(`giá "${pi.price?.value}"`);
      const err = [...pi.el.querySelectorAll('[role="alert"], [class*="error" i], [class*="critical" i], [aria-invalid="true"]')]
        .filter((e) => shown(e) && /loi|khong hop le|phai|error|invalid|must|between|maximum|minimum/.test(fold(e.textContent))).map((e) => e.textContent.trim().replace(/\s+/g, ' '));
      if (err.length) bad.push('Booking báo: ' + err[0].slice(0, 100));
      if (bad.length) return stop('điền vào khung của Booking chưa đúng: ' + bad.join(', '));
      trace.push(`điền xong ${cur} → ${end}: kiểm tra đủ`);
      if (opt.dry) {                                // the dry run: everything checked → Cancel, never Save
        parts.push(`${cur}→${end}`);
        if (!await popClose(job.room_id)) return { why: 'chạy thử: điền đúng nhưng khung không đóng lại được', parts, dryOk: false };
        cur = nextDay(end);
        continue;
      }
      if (!pi.save || isOff(pi.save)) return stop('nút "Lưu" trong khung của Booking bị khóa — Booking không nhận số này');
      const said = () => [...document.querySelectorAll('[role="alert"], [role="status"], [class*="toast" i]')].filter((e) => shown(e) && !ours(e) && e.textContent.trim())
        .map((e) => e.textContent.trim().replace(/\s+/g, ' '));
      const was = new Set(said());
      if (opt.beforeSave) await opt.beforeSave();
      await press(pi.save);
      saved += 1;
      // Booking's answer: the popover closes (or says something) and the days' cells stop loading
      let gone = false, why = '';
      for (let t = 0; t < 30; t++) {
        await wait(600);
        const fresh = said().filter((x) => !was.has(x));
        const p = popEl();
        if (p && !popInfo(p).busy) {
          const e = [...p.querySelectorAll('[role="alert"]')].map((x) => x.textContent.trim().replace(/\s+/g, ' ')).find((x) => x && !was.has(x) && !/to make this room bookable|add rooms to sell|de phong nay|them phong/.test(fold(x)));
          if (e && t >= 2) { why = 'Booking báo khi Lưu: ' + e.slice(0, 140); break; }
        }
        const bad2 = fresh.find((x) => !saidSaved(x) && /loi|khong|error|failed|could not|unable/.test(fold(x)) && !/khong co thay doi|no changes/.test(fold(x)));
        if (bad2) { why = 'Booking báo lỗi khi Lưu: ' + bad2.slice(0, 140); break; }
        if (!p && !row.querySelector('.av-cal-list-cell__loader')) { gone = true; break; }
      }
      if (why) { await popClose(job.room_id); return { why, saved: true, parts }; }
      if (!gone) { await popClose(job.room_id); return { why: 'đã bấm Lưu nhưng Booking chưa trả lời sau 18 giây', saved: true, parts }; }
      parts.push(`${cur}→${end}`);
      trace.push(`đã Lưu ${cur} → ${end}`);
      cur = nextDay(end);
    }
    return opt.dry ? { dryOk: true, parts } : { saved: saved > 0, parts };
  }
  // ── 1.83 the room's "Chỉnh sửa đồng loạt" / "Bulk edit" window (dry runs 173 + 178 on the real pages, Dec 14 23:17):
  // on the new calendar a CLICK on a day only opens Booking's in-cell editor (no popover), a drag opens the popover. The
  // room's Bulk edit window works for ANY days: Từ / Đến và bao gồm (#date-from / #date-until, "2026-12-16"), the weekdays
  // (all ticked), the tab of THIS room (SINGLE, its name), then one form per thing — Phòng để bán (#single-rts-input),
  // Giá (#price-select-0 = the rate plan, #price-input-0), Trạng thái phòng (radio-open / radio-close = "Mở phòng" /
  // "Đóng phòng": the ROOM itself) — each with its own "Lưu thay đổi" and a line "Thay đổi sẽ được thực hiện cho khoảng
  // thời gian: 16 tháng 12, 2026 – 17 tháng 12, 2026" (date-copy) = the exact days that form will change. A price never
  // touches Mở/Đóng (another form). Before each "Lưu thay đổi": the tab = this room, the dates, the weekdays, the form's
  // own date line and the value are read back.
  const mq = (s) => { const m = modalEl(); return m ? m.querySelector(s) : null; };
  const mDate = (which) => mq(which === 'from' ? '#date-from, [data-test-id="date-from"]' : '#date-until, [data-test-id="date-until"]');
  const isoOf = (inp) => (inp ? datesIn(inp.value)[0] : '') || '';
  const modalBlank = async () => { const t = mq('[data-test-id="header"] span') || mq('[data-test-id="header"]'); if (t) { await press(t); await wait(300); } };
  // put one date into the window's field: React/Vue setter first, then a real click + select all + typing + Tab
  async function mSetDate(which, v) {
    let f = mDate(which);
    if (!f) return false;
    if (isoOf(f) === v) return true;
    setVal(f, v); await wait(500);
    if (isoOf(mDate(which)) === v) { trace.push(`ngày ${which}: gán ${v}`); return true; }
    if (dbg) {
      f = mDate(which);
      await press(f); await wait(350);
      if (await realKey('SelectAll')) { await dbgSend({ op: 'text', text: v }); await wait(350); await realKey('Tab'); await wait(600); }
      await modalBlank();
      if (isoOf(mDate(which)) === v) { trace.push(`ngày ${which}: gõ ${v}`); return true; }
    }
    trace.push(`ngày ${which}: vẫn là "${(mDate(which) || {}).value}"`);
    return false;
  }
  // one form of the window (sell / price / status): its accordion opened, its input, its own date line, its buttons
  const SEC = { sell: '#single-rts-input', price: '#price-input-0', status: '[data-test-id="radio-open"], #single-room-status-input-open' };
  function mSec(k) {
    const i = mq(SEC[k]);
    const form = i && i.closest('form');
    const reg = i && i.closest('[role="region"]');
    const acc = reg && reg.getAttribute('aria-labelledby') ? document.getElementById(reg.getAttribute('aria-labelledby')) : null;
    const dc = form && form.querySelector('[data-test-id="date-copy"]');
    const ds = dc ? datesIn(dc.textContent) : [];
    return { i, form, acc, copy: dc ? dc.textContent.replace(/\s+/g, ' ').trim() : '', range: ds.length ? [ds[0], ds[ds.length - 1]] : null,
      save: form && form.querySelector('button[type="submit"]'), reset: form && form.querySelector('button[type="reset"]') };
  }
  async function mOpenSec(k) {
    let s = mSec(k);
    if (!s.i) return s;
    if (s.acc && s.acc.getAttribute('aria-expanded') !== 'true') { await press(s.acc); for (let t = 0; t < 10 && mSec(k).acc?.getAttribute('aria-expanded') !== 'true'; t++) await wait(250); }
    await wait(300);
    return mSec(k);
  }
  // the price form's rate plan: the base rate's name (when several options share it: the largest occupancy "<id>|<n>")
  function mRate(name) {
    const sel = mq('#price-select-0');
    if (!sel) return null;
    const os = [...sel.options].filter((o) => !o.disabled && o.value && fold(o.text) === fold(name));
    return os.sort((p, q) => (+(q.value.split('|')[1]) || 0) - (+(p.value.split('|')[1]) || 0))[0] || null;
  }
  async function applyModal(job, opt = {}) {
    const R = rowsOf(job.room_id);
    trace = [`lịch mới · cửa sổ "Chỉnh sửa đồng loạt" · ${dbg ? 'chuột thật' : 'chuột script'}`];
    let saved = 0;
    const parts = [];
    if (!R) return { why: `không thấy phòng ${job.room} (ID ${job.room_id}) trên lịch Booking`, early: true };
    if (popEl()) await popClose(job.room_id);
    if (modalEl()) await modalClose();
    const btn = R.b.querySelector('.av-cal-list-room-name-row [data-test-id="general-modal-cta"], #av-calendar-general-modal-cta') || R.b.querySelector('[data-test-id="general-modal-cta"]');
    if (!btn) return { why: `không thấy nút "Chỉnh sửa đồng loạt" của ${job.room}`, early: true };
    await press(btn);
    for (let t = 0; t < 30 && !(modalEl() && mDate('from')); t++) await wait(300);
    if (!modalEl() || !mDate('from')) return { why: 'cửa sổ "Chỉnh sửa đồng loạt" không mở ra', early: true };
    await wait(800);
    const fail = async (why) => { if (opt.dry) await snapshot('probe', `dry ${job.job || ''}: cửa sổ — ${why}`); await modalClose(); return { why, early: !saved, saved: saved > 0, parts }; };
    // the tab of THIS room: one of the names Booking gives it (dry run 184: the block says "Studio Deluxe Có Giường Cỡ
    // King", the window "Deluxe King Studio") — the page's title, the room list of the page, the app's name
    const opt1 = document.querySelector(`#room-selector-control option[value="${job.room_id}"]`);
    const names = [...new Set([R.name, job.room, opt1 ? opt1.textContent.trim() : ''].filter(Boolean).map(fold))];
    const isMe = (x) => { const t = fold(x.textContent).replace(/…$/, '').trim(); return !!t && names.some((n) => n === t || (/…$/.test(x.textContent.trim()) && t.length >= 6 && n.startsWith(t))); };
    const tabs = () => [...modalEl().querySelectorAll('[role="tab"]')];
    const single = () => tabs().find((x) => /^SINGLE/.test(x.id || '') || x.getAttribute('aria-controls') === 'SINGLE') || null;
    let tab = tabs().find(isMe) || null;
    if (!tab) return fail(`cửa sổ "Chỉnh sửa đồng loạt" không có thẻ phòng ${names.map((n) => `"${n}"`).join(' / ')} (thẻ: ${tabs().map((x) => x.textContent.trim()).join(' / ')})`);
    if (single() && tab !== single()) return fail(`thẻ "${tab.textContent.trim()}" không phải thẻ một phòng của cửa sổ`);
    if (tab.getAttribute('aria-selected') !== 'true') { await press(tab); await wait(600); tab = tabs().find(isMe); }
    if (!tab || tab.getAttribute('aria-selected') !== 'true') return fail(`không chọn được thẻ phòng "${R.name}" trong cửa sổ`);
    // the days: the end first when it moves later (the start may not pass the end), else the start first
    const first = job.to > isoOf(mDate('until')) ? ['until', 'from'] : ['from', 'until'];
    for (let k = 0; k < 2 && !(isoOf(mDate('from')) === job.from && isoOf(mDate('until')) === job.to); k++) {
      for (const w of first) await mSetDate(w, w === 'from' ? job.from : job.to);
    }
    if (isoOf(mDate('from')) !== job.from || isoOf(mDate('until')) !== job.to) return fail(`không đặt được ngày ${job.from} → ${job.to} trong cửa sổ (đang ${(mDate('from') || {}).value} → ${(mDate('until') || {}).value})`);
    // every weekday ticked (a narrower choice would skip days of the range)
    const wk = () => [...(mq('[data-test-id="weekdays-selector"]') || modalEl()).querySelectorAll('input[type="checkbox"][data-test-id^="weekday-selector-weekday-"]')];
    for (const c of wk()) if (!c.checked) { await pickRadio(c); await wait(200); }
    if (wk().length !== 7 || wk().some((c) => !c.checked)) return fail(`ô chọn thứ trong tuần chưa đủ 7 ngày (${wk().filter((c) => c.checked).length}/7)`);
    const todo = [];
    if (job.open !== null && job.open !== undefined) todo.push('status');
    if (job.to_sell !== null && job.to_sell !== undefined) todo.push('sell');
    if (job.price !== null && job.price !== undefined) todo.push('price');
    for (const k of todo) {
      const label = { status: job.open ? 'Mở phòng' : 'Đóng phòng', sell: 'Phòng để bán', price: 'Giá' }[k];
      let s = await mOpenSec(k);
      if (!s.i || !s.form) return fail(`cửa sổ không có phần "${label}"`);
      if (k === 'status') {
        const r = mq(job.open ? '[data-test-id="radio-open"], #single-room-status-input-open' : '[data-test-id="radio-close"], #single-room-status-input-closed');
        if (!r) return fail('không thấy nút "Mở phòng / Đóng phòng"');
        if (!r.checked) await pickRadio(r);
      } else if (k === 'sell') {
        await fillNum(() => mSec('sell').i, job.to_sell);
      } else {
        const o = mRate(R.base ? R.base.name : '');
        if (!o) return fail(`phần "Giá" không có loại giá "${R.base ? R.base.name : '?'}"`);
        const sel = mq('#price-select-0');
        if (sel.value !== o.value) { setVal(sel, o.value); await wait(600); }
        if (mq('#price-select-0').value !== o.value) return fail(`không chọn được loại giá "${o.text}"`);
        await fillNum(() => mSec('price').i, job.price);
      }
      await wait(700);
      // read EVERYTHING back: this room's tab, the days, the weekdays, the form's own date line, the value, Save usable
      s = mSec(k);
      const bad = [];
      const tb = [...modalEl().querySelectorAll('[role="tab"]')].find((x) => x.getAttribute('aria-selected') === 'true');
      if (!tb || !isMe(tb)) bad.push('thẻ phòng');
      if (isoOf(mDate('from')) !== job.from || isoOf(mDate('until')) !== job.to) bad.push('ô ngày');
      if (wk().some((c) => !c.checked)) bad.push('thứ trong tuần');
      if (!s.range || s.range[0] !== job.from || s.range[1] !== job.to) bad.push(`dòng ngày "${s.copy || '?'}"`);
      if (k === 'status' && !mq(job.open ? '[data-test-id="radio-open"], #single-room-status-input-open' : '[data-test-id="radio-close"], #single-room-status-input-closed')?.checked) bad.push('Mở/Đóng');
      if (k === 'sell' && digits(s.i.value) !== String(job.to_sell)) bad.push(`phòng để bán "${s.i.value}"`);
      if (k === 'price' && (digits(s.i.value) !== String(job.price) || mq('#price-select-0').value !== (mRate(R.base.name) || {}).value)) bad.push(`giá "${s.i.value}"`);
      const err = [...s.form.querySelectorAll('[role="alert"], [class*="error" i], [aria-invalid="true"]')].filter((e) => shown(e) && e.textContent.trim()).map((e) => e.textContent.trim().replace(/\s+/g, ' '));
      if (err.length) bad.push('Booking báo: ' + err[0].slice(0, 100));
      if (!s.save || isOff(s.save)) bad.push('nút "Lưu thay đổi" chưa bấm được');
      trace.push(`${label}: dòng ngày "${s.copy}" · ô "${k === 'status' ? '' : s.i.value}"${bad.length ? ' · SAI: ' + bad.join(', ') : ' · đủ'}`);
      if (bad.length) return fail(`điền "${label}" chưa đúng: ${bad.join(', ')}`);
      if (opt.dry) {                                   // the dry run: everything checked → this form's Hủy, never Lưu
        parts.push(k);
        await snapshot('probe', `dry ${job.job || ''}: cửa sổ, ${label} điền xong (không Lưu)`);
        if (s.reset && !isOff(s.reset)) { await press(s.reset); await wait(500); }
        continue;
      }
      const said = () => [...document.querySelectorAll('[role="alert"], [role="status"], [class*="toast" i]')].filter((e) => shown(e) && !ours(e) && e.textContent.trim())
        .map((e) => e.textContent.trim().replace(/\s+/g, ' '));
      const was = new Set(said());
      if (opt.beforeSave) await opt.beforeSave();
      await press(s.save);
      saved += 1;
      // Booking's answer: a new message (saved / error), the form's Lưu greyed again, or the window closed
      let why = '', okd = false;
      for (let t = 0; t < 30; t++) {
        await wait(600);
        const fresh = said().filter((x) => !was.has(x));
        const bad2 = fresh.find((x) => !saidSaved(x) && /loi|khong the|that bai|error|failed|could not|unable|invalid/.test(fold(x)));
        if (bad2) { why = 'Booking báo khi Lưu: ' + bad2.slice(0, 140); break; }
        if (fresh.some(saidSaved)) { okd = true; break; }
        // the form's Lưu greyed again only counts after ~5 s with nothing loading (the request must be done before the
        // window is closed and the page reloaded)
        const now = modalEl() ? mSec(k) : null;
        const busy = now && now.form && [...now.form.querySelectorAll('[role="progressbar"]')].some(shown);
        if (!now || (t >= 8 && !busy && now.save && isOff(now.save))) { okd = true; break; }
      }
      await wait(1500);
      trace.push(`${label}: đã bấm Lưu thay đổi${why ? ' · ' + why : okd ? '' : ' · chưa thấy Booking trả lời'}`);
      if (why) { await modalClose(); return { why, saved: true, parts }; }
      parts.push(k);
      if (!modalEl() && todo.indexOf(k) < todo.length - 1) return { why: `cửa sổ tự đóng sau "${label}" — phần sau chưa làm`, saved: true, parts };
    }
    await modalClose();
    return opt.dry ? { dryOk: true, parts } : { saved: saved > 0, parts };
  }
  // the new calendar: the Bulk edit window; if it cannot be used before anything was saved, a price / Phòng trống goes
  // through the popover of a drag on the base rate row (2 days or more)
  // one change per window (Mở/Đóng, then Phòng để bán, then Giá): Booking may close the window after a "Lưu thay đổi"
  async function applyNew(job, opt = {}) {
    const one = [];
    if (job.open !== null && job.open !== undefined) one.push({ ...job, to_sell: null, price: null });
    if (job.to_sell !== null && job.to_sell !== undefined) one.push({ ...job, open: null, price: null });
    if (job.price !== null && job.price !== undefined) one.push({ ...job, open: null, to_sell: null });
    let saved = false;
    const parts = [], tr = [];
    for (const j of one) {
      const r = await applyNew1(j, opt);
      tr.push(...trace);
      saved = saved || !!r.saved;
      parts.push(...(r.parts || []));
      if (r.why) { trace = tr; return { ...r, saved, parts }; }
    }
    trace = tr;
    return opt.dry ? { dryOk: true, parts } : { saved, parts };
  }
  async function applyNew1(job, opt = {}) {
    const m = await applyModal(job, opt).catch((e) => ({ why: 'lỗi: ' + e.message, early: true }));
    if (!m.why || m.saved || !m.early) return m;
    const mt = trace.slice();
    if ((job.open === null || job.open === undefined) && job.from !== job.to) {
      const p = await applyPop(job, opt).catch((e) => ({ why: 'lỗi: ' + e.message }));
      trace = mt.concat(['— cửa sổ không được: ' + m.why], trace);
      if (!p.why) return p;
      return { ...p, why: `${m.why}; khung kéo chọn: ${p.why}` };
    }
    return m;
  }
  // Booking already shows what the order asks (job 159: "Không có thay đổi nào cần lưu") → nothing to press
  function already(job, g) {
    const n = Math.round((Date.parse(job.to) - Date.parse(job.from)) / 86400000) + 1;
    const room = g && g.rooms.find((r) => r.room_id === String(job.room_id));
    const R = rowsOf(job.room_id), base = R && R.base ? R.base.name : '';
    const ds = room ? room.days.filter((x) => x.d >= job.from && x.d <= job.to) : [];
    if (ds.length < n) return false;
    return ds.every((x) => (job.open === null || job.open === undefined || (job.open ? x.status === 'open' : x.status === 'closed'))
      && (job.to_sell === null || job.to_sell === undefined || x.to_sell === job.to_sell)
      && (job.price === null || job.price === undefined || (!!base && x.prices && x.prices[base] === job.price)));
  }
  // 🧪 the dry run (kind 'dry', never from the phone): every row's popover of the room for the first day — opened, copied,
  // closed with Cancel — the room's "Bulk edit" window looked at and closed, then the real filling of the order with
  // Cancel instead of Save; the grid read again must be exactly as before. Booking is never changed.
  async function dryRun(job, g, done) {
    const out = { ui: oldUi() ? 'old' : 'new', tabs: [...document.querySelectorAll('[id^="rna-sidebar-icon-tab-"]')].map((e) => e.id.slice(21)),
      lang: pageLang(), size: `${innerWidth}x${innerHeight}` };
    const before = JSON.stringify(((g && g.rooms.find((r) => r.room_id === String(job.room_id))) || {}).days || []);
    await dbgOn();
    out.dbg = dbg;
    const R = rowsOf(job.room_id);
    if (!R) { await dbgOff(); return done(false, `chạy thử: không thấy phòng ${job.room_id}`, { final: true, seen: out }); }
    out.room = R.name; out.base = R.base ? R.base.name : ''; out.rates = R.rates.map((r) => `${r.name}:${r.edit}`);
    // 1) the Bulk edit window with every change of the order (each form: filled, read back, its Hủy — never Lưu)
    const m = await applyModal(job, { dry: true }).catch((e) => ({ why: 'lỗi: ' + e.message }));
    out.modal = { ok: !!m.dryOk, why: m.why || '', parts: m.parts || [], trace: trace.slice(0, 20) };
    // 2) a price / Phòng trống of 2+ days: the popover of a drag too (Cancel)
    if (!popEl() && !modalEl() && job.from !== job.to && (job.price != null || job.to_sell != null)) {
      const r = await applyPop({ ...job, open: null }, { dry: true }).catch((e) => ({ why: 'lỗi: ' + e.message }));
      out.pop = { ok: !!r.dryOk, why: r.why || '', parts: r.parts || [], trace: trace.slice(0, 14) };
    }
    if (popEl()) await popClose(job.room_id);
    if (modalEl()) await modalClose();
    await dbgOff();
    const g2 = await readAll(20000);
    const after = JSON.stringify(((g2 && g2.rooms.find((r) => r.room_id === String(job.room_id))) || {}).days || []);
    out.same = before === after;
    const ok = out.same && out.modal.ok && (!out.pop || out.pop.ok);
    return done(!!ok, `chạy thử (không Lưu): ${out.ui === 'new' ? 'lịch mới' : 'lịch cũ'} · cửa sổ ${out.modal.ok ? 'đúng ' + out.modal.parts.join('+') : 'lỗi: ' + out.modal.why}`
      + (out.pop ? ` · khung kéo ${out.pop.ok ? 'đúng' : 'lỗi: ' + out.pop.why}` : '') + ` · lịch ${out.same ? 'không đổi' : 'KHÁC trước'}`, { final: true, seen: out });
  }

  // ── a small banner while a job runs (the owner may be looking at this PC) ──────────────────────────────────────
  function banner(msg, tone) {
    let b = document.getElementById('hp-cal-banner');
    if (!b) {
      b = document.createElement('div');
      b.id = 'hp-cal-banner';
      b.style.cssText = 'position:fixed;left:50%;top:12px;transform:translateX(-50%);z-index:2147483647;max-width:560px;padding:10px 16px;border-radius:12px;font:700 14px/1.4 system-ui,sans-serif;color:#fff;box-shadow:0 8px 24px rgba(0,0,0,.3)';
      document.documentElement.appendChild(b);
    }
    b.style.background = tone === 'err' ? '#B91C1C' : tone === 'ok' ? '#166534' : '#0F172A';
    b.textContent = msg;
  }

  // ── the job (background.js opened this tab for ONE confirmed order) ─────────────────────────────────────────────
  const calUrl = (h, ses) => `https://admin.booking.com/hotel/hoteladmin/extranet_ng/manage/calendar/index.html?hotel_id=${h}&lang=vi` + (ses ? '&ses=' + encodeURIComponent(ses) : '');
  async function calJob() {
    if (!EXT) return false;
    let job = null;
    try { job = await chrome.runtime.sendMessage({ type: 'cal-job' }); } catch (e) {}
    if (!job) return false;
    const key = 'hp_cal_' + job.job;
    let st = {};
    try { st = JSON.parse(sessionStorage.getItem(key) || '{}'); } catch (e) {}
    const save = () => { try { sessionStorage.setItem(key, JSON.stringify(st)); } catch (e) {} };
    const done = async (ok, why, extra = {}) => {
      banner(ok ? '✅ Xong: ' + (why || 'đã đổi trên Booking') : '⚠️ ' + why, ok ? 'ok' : 'err');
      await Promise.race([api('/api/ext/bkcal_done', { job: job.job, ok, why, ...extra }).catch(() => {}), wait(8000)]);
      try { sessionStorage.removeItem(key); } catch (e) {}
      chrome.runtime.sendMessage({ type: 'cal-done' }).catch(() => {});
      return true;
    };
    if (!isCal() || hotelId() !== String(job.hotel_id)) {
      const n = st.nav || 0;
      if (n >= 3) return done(false, 'Booking không mở được trang Lịch' + (st.saved ? ' sau khi Lưu — mở Booking xem giúp' : ' — Booking chưa đổi gì'), { final: true, clicked: !!st.saved });
      await wait(2500);                          // the overview after the sign-in redirects carries `ses`
      if (isCal() && hotelId() === String(job.hotel_id)) return calJob();
      const ses = new URL(location.href).searchParams.get('ses') || '';
      st.nav = n + 1; save();
      // a 2nd try: Booking's own "Lịch" link of this property, if the address above is not the calendar any more
      const link = n >= 1 && hotelId() === String(job.hotel_id) &&
        [...document.querySelectorAll('a[href*="calendar"]')].find((a) => /^(lich|calendar)$/.test(fold(a.textContent)));
      location.href = link ? link.href : calUrl(job.hotel_id, ses);
      return true;
    }
    banner(job.kind === 'read' ? '🏷️ Đang đọc lịch Booking cho điện thoại…' : job.kind === 'dry' ? '🧪 Chạy thử (không Lưu gì) — đừng bấm gì…'
      : `🏷️ Lệnh từ điện thoại: ${job.room} · ${job.from} → ${job.to} — đang làm, đừng bấm gì…`);
    const g = await readAll(45000);
    if (g && g.rooms.length) await api('/api/ext/bkcal_grid', { hotel_id: hotelId(), lang: pageLang(), rooms: g.rooms }).catch(() => {});
    const diag = `vis=${document.visibilityState} focus=${document.hasFocus()}`;
    if (job.kind === 'read') {
      if (!g || !g.rooms.length) {
        await snapshot('fail', 'read: grid not found | ' + diag);
        return done(false, 'không thấy lưới lịch trên trang Booking — đã lưu ảnh trang để sửa', { final: true });
      }
      if (!hasData(g)) {
        await snapshot('fail', 'read: cells empty | ' + diag);
        return done(true, `đọc được ${g.rooms.length} loại phòng; Booking chưa hiện số trong lưới (máy tính khóa màn hình?) — giá / phòng trống hiện tại chưa có`, { final: true, checked: 0 });
      }
      snapshot('grid', 'read job | ' + diag);
      return done(true, `đọc ${g.rooms.length} loại phòng`, { final: true, checked: g.rooms.length });
    }
    if (st.saved) {                                   // back after Lưu + reload → compare (+ Mở/Đóng kept as it was)
      const c = compare(st.keep === undefined ? job : { ...job, open: st.keep }, g);
      if (c.bad.length) return done(false, 'đã bấm Lưu nhưng lịch đọc lại chưa khớp: ' + c.bad.slice(0, 4).join(', ') + ' — mở Booking xem giúp', { clicked: true, checked: c.checked, seen: { bad: c.bad } });
      return done(true, c.checked ? `đã kiểm tra ${c.checked} ngày trên lịch` : '', { clicked: true, checked: c.checked });
    }
    if (st.busy) return true;
    st.busy = 1; save();
    if (job.kind === 'dry') return dryRun(job, g, done);
    const names = g ? g.rooms.map((r) => r.name) : [];
    const n = Math.round((Date.parse(job.to) - Date.parse(job.from)) / 86400000) + 1;
    if (already(job, g)) return done(true, 'Booking đã đúng như lệnh — không cần Lưu', { final: true, checked: n });
    // a price / Phòng trống only: Booking's panel always has Mở or Đóng ticked (Mở by default) and Lưu applies it to every
    // day → tick what those days ARE now, so a closed day is never opened by a price change
    // 1.83: on the NEW calendar a price / Phòng trống goes through its own form of the Bulk edit window and never touches
    // Mở/Đóng → the days' Mở/Đóng is needed only by the old panel (and by the popover fallback, which then refuses)
    const isOld = oldUi();
    let eff = job, keep;
    if (job.open === null || job.open === undefined) {
      const k = keepStatus(job, g);
      if (k.why && isOld) { await snapshot('fail', k.why); return done(false, k.why + ' — chưa bấm Lưu, Booking không đổi gì', { final: true }); }
      if (!k.why) {
        eff = { ...job, open: k.open };
        keep = k.open;
        st.keep = k.open; save();
      }
    }
    await dbgOn();                                    // 1.79: real mouse clicks while the panel is filled
    const beforeSave = async () => { st.saved = 1; save(); };
    const r = await (isOld ? applyPanel(eff, names, beforeSave) : applyNew(job, { keep, beforeSave })).catch((e) => ({ why: 'lỗi: ' + e.message }));
    await dbgOff();
    if (!r.saved) {
      await snapshot('fail', r.why + ' | ' + trace.join(' | '));
      return done(false, r.why + ' — chưa bấm Lưu, Booking không đổi gì', { final: true });
    }
    if (r.why) {
      await snapshot('fail', r.why + ' | ' + trace.join(' | '));
      return done(false, r.why + (r.parts && r.parts.length ? ` (đã Lưu ${r.parts.join(', ')}, phần sau chưa đổi)` : ''), { clicked: true });
    }
    banner('🏷️ Đã bấm Lưu — đang tải lại lịch để kiểm tra…');
    await wait(2500);
    location.reload();
    return true;
  }

  // ── reading while the owner looks at the calendar (every 2 minutes, only what changed) ──────────────────────────
  let lastSent = '';
  async function passive() {
    if (!isCal() || !hotelId() || document.hidden) return;
    const g = readGrid();
    if (!g || !g.rooms.length) return;
    const sig = JSON.stringify(g.rooms);
    if (g.empty && !g.rooms.length) return;
    if (sig !== lastSent) { lastSent = sig; api('/api/ext/bkcal_grid', { hotel_id: hotelId(), lang: pageLang(), rooms: g.rooms }).catch(() => {}); }
    // a copy of the page now and then (grid: every 6 h per property; the open panel: once a day)
    // 1.83: Booking's popover open (the owner's own selection on the new calendar) → a copy every 2 h
    const k = (popEl() ? 'pop' : findPanel() ? 'panel' : 'grid') + ':' + hotelId();
    const { hpCalSnap } = await chrome.storage.local.get('hpCalSnap');
    const m = hpCalSnap || {};
    if (Date.now() - (m[k] || 0) > (k.startsWith('panel') ? 24 : k.startsWith('pop') ? 2 : 6) * 3600000) {
      m[k] = Date.now();
      await chrome.storage.local.set({ hpCalSnap: m });
      snapshot(k.split(':')[0], 'passive');
    }
  }
  window.__hpCal = { trace: () => trace, oldUi, rowsOf, cutId, applyPop, applyModal, applyNew, popInfo, already, roomOnly, gridCell, pickByCell, press, keepStatus, readGrid, readAll, readTest, readGeo, applyPanel, compare, findPanel, snapshot, fold, datesIn, rangeOf, calRange, dateOk, pickDates, saidSaved, weekdaysIn, weekdaysOf, selText, pageLang, statusOf };
  if (EXT && /admin\.booking\.com$/.test(location.hostname)) {
    setTimeout(async () => {
      if (await calJob()) return;
      if (isCal()) { setTimeout(passive, 6000); setInterval(passive, 120000); if (window.__hpOver) window.__hpOver.start(); }   // 1.84 our rows on the page
    }, 2200);
  }
})();
