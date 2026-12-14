// node tests/bkcal_pop_check.js — 1.83 Booking's NEW calendar (owner Dec 14 22:01, job 165 'không mở được khung "Ngày &
// giá"'): no side panel any more; a click / drag on a room's row opens Booking's popover over the grid. The page is the REAL
// failure page (tests/mock_bkcal_new.html = bk_cal_snaps 56, Vietnamese) and the popover is the REAL one
// (tests/mock_bkcal_pop.html = bk_cal_snaps 53, the owner's own selection). Booking's answer is played here: the selection
// (room, row, days) → the popover with that room's name, the row's rate name, the days, the values; its fieldset is
// disabled while it "loads"; Cancel / Esc close it; Save records what was sent and closes it. No layout in jsdom → boxes
// from the saved data-hp-r; the grid scrolls (scrollIntoView puts a day at the left). Run by tests/test_bk_cal.py.
const fs = require('fs');
const path = require('path');
const { JSDOM } = require('jsdom');
const page = fs.readFileSync(path.join(__dirname, 'mock_bkcal_new.html'), 'utf8');
const popHtml = fs.readFileSync(path.join(__dirname, 'mock_bkcal_pop.html'), 'utf8').replace(/^<!--[\s\S]*?-->\s*/, '');
const oldPage = fs.readFileSync(path.join(__dirname, 'mock_bkcal_en.html'), 'utf8');
const code = fs.readFileSync(path.join(__dirname, '..', 'chrome_extension', 'bkcal.js'), 'utf8');
const EN_M = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

function setup(html, opts = {}) {
  const dom = new JSDOM(html, { runScripts: 'outside-only', pretendToBeVisual: true, url: 'https://admin.booking.com/hotel/hoteladmin/extranet_ng/manage/calendar/index.html?hotel_id=16496275&lang=' + (opts.lang || 'vi') });
  const w = dom.window, d = w.document;
  const st0 = w.setTimeout.bind(w);
  w.setTimeout = (f, ms) => st0(f, Math.min(ms || 0, 2000) / 25);        // the waits of bkcal.js, 25× faster
  Object.defineProperty(w, 'innerWidth', { value: opts.width || 2400 });
  Object.defineProperty(w, 'innerHeight', { value: 5000 });
  w.Element.prototype.getClientRects = function () { return [{ width: 10, height: 10 }]; };
  w.document.elementFromPoint = () => null;
  const gcs = w.getComputedStyle.bind(w);
  w.getComputedStyle = (el) => { const c = gcs(el); return { visibility: c.visibility, display: c.display, opacity: c.opacity || '1', overflowX: 'visible' }; };
  // x of each day: the first saved box of that day's cells; y of a row: its first-cell label
  const X = {};
  d.querySelectorAll('[data-test-id^="cell-"]').forEach((c) => {
    const dd = (c.getAttribute('data-test-id').match(/^cell-(\d{4}-\d\d-\d\d)$/) || [])[1];
    const t = c.querySelector('[data-hp-r]');
    if (dd && t && X[dd] == null) { const [l, , wd] = t.getAttribute('data-hp-r').split(',').map(Number); X[dd] = l + wd / 2; }
  });
  const S = { off: 0 };                       // how far the grid is scrolled to the left
  const dayOf = (el) => { const c = el && el.closest && el.closest('[data-test-id^="cell-"]'); return c ? c.getAttribute('data-test-id').slice(5) : ''; };
  w.Element.prototype.scrollIntoView = function () { const dd = dayOf(this); if (dd && X[dd] != null) S.off = Math.max(0, X[dd] - 254); };
  const rowY = (el) => {
    const row = el.closest('[data-test-id="status-row"], [data-test-id="rooms-to-sell-row"], [data-test-id="net-booked-row"], [data-test-id="main-occupancy"]');
    const lab = row && row.querySelector('[data-test-id="first-cell"] [data-hp-r]');
    return lab ? +lab.getAttribute('data-hp-r').split(',')[1] : 100;
  };
  w.Element.prototype.getBoundingClientRect = function () {
    const box = (l, t, wd, h) => ({ left: l, top: t, width: wd, height: h, right: l + wd, bottom: t + h });
    const tid = this.getAttribute('data-test-id') || '';
    if (tid === 'scroll-sync') return box(0, 0, w.innerWidth, 5000);
    if (tid === 'first-cell') return box(0, 0, 216, 40);
    const dd = dayOf(this);
    if (dd && X[dd] != null) { const y = rowY(this); return box(X[dd] - 28 - S.off, y - 6, 56, 30); }
    const r = this.getAttribute('data-hp-r');
    if (r) { const [l, t, wd, h] = r.split(',').map(Number); return box(l, t, wd, h); }
    return box(0, 0, 0, 0);
  };
  return { w, d, X, S, dayOf };
}

// Booking, played on the new page
function run(job, opts = {}) {
  const { w, d, X, S, dayOf } = setup(page, opts);
  const vi = (opts.lang || 'vi') === 'vi';
  const fmt = (s) => { const [y, m, dd] = s.split('-').map(Number); return vi ? `${dd} tháng ${m}, ${y}` : `${dd} ${EN_M[m - 1]} ${y}`; };
  const out = { saved: [], cancels: 0, escs: 0, pops: 0 };
  const sel = {};
  const roomOf = (el) => { const b = el && el.closest && el.closest('[data-test-id^="room-"]'); return b ? b.getAttribute('data-test-id').slice(5) : ''; };
  const dayAtX = (x) => Object.keys(X).find((k) => Math.abs(X[k] - S.off - x) < 30);
  const show = () => {
    d.querySelectorAll('[data-test-id="bulk-popover"]').forEach((p) => p.remove());
    const box = d.createElement('div');
    box.innerHTML = popHtml;
    const p = box.firstElementChild;
    const blk = d.querySelector(`[data-test-id="room-${opts.wrongRoom || sel.rid}"]`);
    p.querySelector('.b08850ce41').textContent = blk.querySelector('.av-cal-list-room__title').textContent.replace(/\s*\(.*$/, '').trim();
    const rate = sel.rt ? sel.rt.querySelector('[data-test-id="expand-toggle"]').textContent.trim() : '';
    if (rate) p.querySelector('[data-test-id="rate-name"]').textContent = rate; else p.querySelector('[data-test-id="rate-name"]').remove();
    const b = opts.wrongDays ? sel.b === sel.a ? new Date(Date.parse(sel.a) + 864e5).toISOString().slice(0, 10) : sel.a : sel.b;
    p.querySelector('[data-test-id="dates-range"]').textContent = `${fmt(sel.a)} – ${fmt(b)}`;
    const price = p.querySelector('#bulk-price-input'), sell = p.querySelector('#bulk-rooms-to-sell-input');
    price.value = ''; price.setAttribute('value', '');
    if (sel.a === sel.b && sel.rt) { const c = sel.rt.querySelector(`[data-test-id="cell-${sel.a}"] [data-test-id="placeholder"]`); price.value = c ? c.getAttribute('title') : ''; }
    sell.value = '';
    p.querySelector('#bulk-price-open').checked = !opts.showClosed;
    p.querySelector('#bulk-price-closed').checked = !!opts.showClosed;
    if (vi) {
      p.querySelector('[data-test-id="submit-cta"] span span').textContent = 'Lưu';
      p.querySelector('[data-test-id="close-cta"] span span').textContent = 'Hủy';
      p.querySelector('label[for="bulk-price-open"] .b99b6ef58f span').textContent = 'Mở';
      p.querySelector('label[for="bulk-price-closed"] .b99b6ef58f span').textContent = 'Đóng';
    }
    const fsx = p.querySelector('fieldset'), cc = p.querySelector('[data-test-id="close-cta"]');
    fsx.setAttribute('disabled', ''); cc.setAttribute('disabled', '');
    w.setTimeout(() => { fsx.removeAttribute('disabled'); cc.removeAttribute('disabled'); }, 600);     // "loading" the days' values
    p.querySelector('[data-test-id="close-cta"]').addEventListener('click', () => { out.cancels += 1; p.remove(); });
    const sub = p.querySelector('[data-test-id="submit-cta"]');
    sub.setAttribute('type', 'button');                                    // jsdom cannot submit a form
    sub.addEventListener('click', () => {
      out.saved.push({ room: p.querySelector('.b08850ce41').textContent, rate: (p.querySelector('[data-test-id="rate-name"]') || {}).textContent || '',
        range: p.querySelector('[data-test-id="dates-range"]').textContent, price: price.value, sell: sell.value,
        open: p.querySelector('#bulk-price-open').checked, closed: p.querySelector('#bulk-price-closed').checked });
      p.remove();
    });
    d.body.appendChild(p);
    out.pops += 1;
  };
  d.addEventListener('keydown', (e) => { if (e.key === 'Escape') { const p = d.querySelector('[data-test-id="bulk-popover"]'); if (p) { out.escs += 1; p.remove(); } } }, true);
  d.addEventListener('mousedown', (e) => {
    const dd = dayOf(e.target), rid = roomOf(e.target);
    if (!dd || !rid || opts.noPopover) return;
    sel.rid = rid; sel.a = dd; sel.b = dd; sel.rt = e.target.closest('[data-test-id="rate"]'); sel.down = true;
  }, true);
  d.addEventListener('mouseup', (e) => {
    if (!sel.down) return;
    sel.down = false;
    const dd = dayAtX(e.clientX);                // jsdom has no hit test → the day of the mouse's x
    if (dd && dd >= sel.a) sel.b = dd;
    show();
  }, true);
  w.eval(code);
  const H = w.__hpCal;
  return H.applyPop(job, { dry: !!opts.dry, keep: opts.keep, beforeSave: async () => { out.before = (out.before || 0) + 1; } }).then((r) => {
    out.why = r.why || ''; out.ok = !!(r.saved || r.dryOk); out.parts = r.parts || [];
    out.left = !!d.querySelector('[data-test-id="bulk-popover"]');
    out.trace = H.trace();
    w.close();
    return out;
  });
}

(async () => {
  const o = {};
  const J = (k) => ({ room_id: '1649627501', room: 'Ban Công Hàng Bạc', from: '2026-12-15', to: '2026-12-15', open: null, to_sell: null, price: null, ...k });
  // the old page still has its panel; the new one not
  {
    const a = setup(oldPage); a.w.eval(code); o.oldUiOld = a.w.__hpCal.oldUi(); a.w.close();
    const b = setup(page); b.w.eval(code);
    const H = b.w.__hpCal, R = H.rowsOf('1649627501');
    o.oldUiNew = H.oldUi();
    o.rows = { name: R.name, base: R.base && R.base.name, rates: R.rates.map((r) => `${r.name}:${r.edit}`), status: !!R.status, sell: !!R.sell };
    o.grid = H.readTest().rooms.map((r) => [r.room_id, r.name, r.days.length]);
    o.dates = ['15 Dec 2026 – 19 Dec 2026', '15 tháng 12, 2026 – 19 tháng 12, 2026', '15 thg 12, 2026 – 19 thg 12, 2026', '15/12/2026 – 19/12/2026', 'Dec 15, 2026 – Dec 19, 2026', '15 Dec 2026']
      .map((t) => H.datesIn(t).join('|'));
    o.name = H.cutId('One-Bedroom Apartment (Room ID: 1786613401)Sync calendarBulk edit');
    b.w.close();
  }
  // job 165 exactly: Ban Công Hàng Bạc 15/12 → 650 000 (Vietnamese page)
  o.price1 = await run(J({ price: 650000 }), { keep: true });
  o.price3 = await run(J({ from: '2026-12-15', to: '2026-12-17', price: 820000 }), { keep: true, lang: 'en' });
  o.sell = await run(J({ room_id: '1649627502', room: 'Sofa Hàng Bạc', from: '2026-12-20', to: '2026-12-20', to_sell: 2 }), { keep: true });
  o.dry = await run(J({ price: 650000 }), { keep: true, dry: true });
  // anything not matching → Cancel, nothing saved
  o.wrongRoom = await run(J({ price: 650000 }), { keep: true, wrongRoom: '1649627502' });
  o.wrongDays = await run(J({ price: 650000 }), { keep: true, wrongDays: true });
  o.keepClosed = await run(J({ price: 650000 }), { keep: false });            // the days are closed, the popover says Open
  o.noPop = await run(J({ price: 650000 }), { keep: true, noPopover: true });
  o.openGuard = await run(J({ open: false }), { keep: true });               // Mở/Đóng waits for the dry run on the real page
  // a long range on a narrow screen: the days on screen first, then the grid moves on to the rest
  o.long = await run(J({ from: '2026-12-15', to: '2026-12-31', price: 700000 }), { keep: true, width: 1200 });
  process.stdout.write(JSON.stringify(o));
})().catch((e) => { console.error(e); process.exit(1); });
