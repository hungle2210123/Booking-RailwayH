// node tests/bkcal_cell_check.js — 1.81 "click the room's day cell" (owner Dec 14 00:25: "nhấp thẳng vào cái giá tiền của
// ngày hôm đó của phòng đó … nhiều ngày thì … nút màu xanh … kéo sang") on the REAL English page (tests/mock_bkcal_en.html,
// bk_cal_snaps 7). Booking's answer to a click is played here the way the real pages show it: a click on a room's day
// cell → the panel works on THAT room only (one inventory box av-management-inventory-input-<id>, one price box <id>-…)
// and that day; dragging the selection's grip-right to another day → the range. No layout in jsdom → boxes from the saved
// data-hp-r. Run by tests/test_bk_cal.py; prints JSON.
const fs = require('fs');
const path = require('path');
const { JSDOM } = require('jsdom');
const html = fs.readFileSync(path.join(__dirname, 'mock_bkcal_en.html'), 'utf8');
const code = fs.readFileSync(path.join(__dirname, '..', 'chrome_extension', 'bkcal.js'), 'utf8');

function run(job, opts = {}) {
  const dom = new JSDOM(html, { runScripts: 'outside-only', pretendToBeVisual: true, url: 'https://admin.booking.com/hotel/hoteladmin/extranet_ng/manage/calendar/index.html?hotel_id=16980252&lang=en' });
  const w = dom.window, d = w.document;
  const st0 = w.setTimeout.bind(w);
  w.setTimeout = (f, ms) => st0(f, Math.min(ms || 0, 2000) / 25);        // the waits of bkcal.js, 25× faster
  Object.defineProperty(w, 'innerWidth', { value: opts.width || 2400 });
  Object.defineProperty(w, 'innerHeight', { value: 5000 });
  w.Element.prototype.getClientRects = function () { return [{ width: 10, height: 10 }]; };
  w.Element.prototype.scrollIntoView = function () {};
  w.document.elementFromPoint = () => null;
  const gcs = w.getComputedStyle.bind(w);
  w.getComputedStyle = (el) => { const c = gcs(el); return { visibility: c.visibility, display: c.display, opacity: c.opacity || '1', overflowX: 'visible' }; };
  // day x from the first text of that day's cells; row y from the cell's own text
  const X = {};
  d.querySelectorAll('[data-test-id^="cell-"]').forEach((c) => {
    const dd = (c.getAttribute('data-test-id').match(/^cell-(\d{4}-\d\d-\d\d)$/) || [])[1];
    const t = c.querySelector('[data-hp-r]');
    if (dd && t && X[dd] == null) { const [l, , wd] = t.getAttribute('data-hp-r').split(',').map(Number); X[dd] = l + wd / 2; }
  });
  w.Element.prototype.getBoundingClientRect = function () {
    const box = (l, t, wd, h) => ({ left: l, top: t, width: wd, height: h, right: l + wd, bottom: t + h });
    const tid = this.getAttribute('data-test-id') || '';
    if (tid === 'scroll-sync') return box(0, 0, w.innerWidth, 5000);
    if (tid === 'first-cell') return box(0, 0, 200, 40);
    const r = this.getAttribute('data-hp-r');
    if (r) { const [l, t, wd, h] = r.split(',').map(Number); return box(l, t, wd, h); }
    const dd = (tid.match(/^cell-(\d{4}-\d\d-\d\d)$/) || [])[1];
    if (dd && X[dd] != null) { const t = this.querySelector('[data-hp-r]'); const y = t ? +t.getAttribute('data-hp-r').split(',')[1] : 100; return box(X[dd] - 28, y - 6, 56, 40); }
    return box(0, 0, 0, 0);
  };
  // Booking, played: the selection (room, from, to) drives the panel
  const EN = (s) => { const [y, m, dd] = s.split('-').map(Number); return `${dd} ${['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][m - 1]} ${y}`; };
  const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
  const sel = { rid: '', a: '', b: '' };
  const inv = d.querySelector('[id^="av-management-inventory-input-"]'), price = d.querySelector('input[data-test-id="price-input"]');
  const draw = () => {
    const rid = opts.wrongRoom ? '1698025204' : sel.rid;
    d.getElementById('list-av-management-date-selector').value = `${EN(sel.a)} – ${EN(sel.b)}`;
    inv.id = 'av-management-inventory-input-' + rid;
    price.id = rid + '-67888297-2';
    const ws = new Set();
    for (let t = Date.parse(sel.a); t <= Date.parse(sel.b) && ws.size < 7; t += 864e5) ws.add((new Date(t).getUTCDay() + 6) % 7);
    const wk = d.querySelector('[data-test-id="list-av-management-weekday-selector"]');
    wk.querySelector('span').textContent = ws.size === 7 ? 'Monday – Sunday' : [...ws].sort().map((k) => DAYS[k]).join(', ');
    // the blue grip of the selection at the right edge of the last selected day, in the room's row
    let g = d.querySelector('[data-test-id="grip-right"]');
    if (!g) { g = d.createElement('div'); g.setAttribute('data-test-id', 'grip-right'); d.querySelector(`[data-test-id="room-${sel.rid}"]`).appendChild(g); }
    const c = d.querySelector(`[data-test-id="room-${sel.rid}"] [data-test-id="main-occupancy"] [data-test-id="cell-${sel.b}"]`);
    const r = c.getBoundingClientRect();
    g.setAttribute('data-hp-r', [Math.round(r.right - 4), Math.round(r.top + 2), 8, 8].join(','));
  };
  let dragging = null;
  const dayOf = (el) => { const c = el && el.closest && el.closest('[data-test-id^="cell-"]'); return c ? c.getAttribute('data-test-id').slice(5) : ''; };
  const roomOf = (el) => { const b = el && el.closest && el.closest('[data-test-id^="room-"]'); return b ? b.getAttribute('data-test-id').slice(5) : ''; };
  d.addEventListener('mousedown', (e) => {
    if (e.target.getAttribute && e.target.getAttribute('data-test-id') === 'grip-right') { dragging = 'grip'; return; }
    const dd = dayOf(e.target), rid = roomOf(e.target);
    if (dd && rid && !opts.noSelect) { sel.rid = rid; sel.a = dd; sel.b = dd; dragging = 'cell'; draw(); }
  }, true);
  d.addEventListener('mouseup', (e) => {
    if (!dragging) return;
    // the drag ends where the mouse is: jsdom has no hit test → the x given → the day of that x
    const x = e.clientX, dd = Object.keys(X).find((k) => Math.abs(X[k] - x) < 30);
    if (dd && dd >= sel.a) { sel.b = dd; draw(); }
    dragging = null;
  }, true);
  const out = { saved: 0 };
  d.querySelector('[data-test-id="list-av-management-submit"]').setAttribute('type', 'button');   // jsdom cannot submit a form
  d.querySelector('[data-test-id="list-av-management-submit"]').addEventListener('click', () => {
    out.saved += 1;
    const a = d.createElement('div'); a.setAttribute('role', 'alert'); a.textContent = 'Saved'; d.body.appendChild(a);
  });
  w.eval(code);
  return w.__hpCal.applyPanel(job, [], async () => {}).then((r) => {
    out.why = r.why || ''; out.ok = !!r.saved;
    out.field = d.getElementById('list-av-management-date-selector').value;
    out.rooms = [...d.querySelectorAll('[id^="av-management-inventory-input-"]')].map((e) => e.id.slice(30));
    out.closed = d.querySelector('input[data-test-id="room-status-closed"]').checked;
    out.price = price.value;
    out.trace = w.__hpCal.trace();
    w.close();
    return out;
  });
}

(async () => {
  const o = {};
  o.close1 = await run({ room_id: '1698025203', room: '2 Giường Hội Vũ', from: '2026-12-14', to: '2026-12-14', open: false, to_sell: null, price: null });
  o.price3 = await run({ room_id: '1698025201', room: 'Deluxe King Studio', from: '2026-12-15', to: '2026-12-17', open: true, to_sell: null, price: 1500000 });
  // the last day right of the panel's edge → no drag; without DevTools no typing either → stops, nothing saved
  o.far = await run({ room_id: '1698025201', room: 'Deluxe King Studio', from: '2026-12-15', to: '2027-01-08', open: true, to_sell: null, price: 1500000 }, { width: 1200 });
  // Booking takes the click but works on ANOTHER room → stops before Lưu
  o.wrong = await run({ room_id: '1698025203', room: '2 Giường Hội Vũ', from: '2026-12-14', to: '2026-12-14', open: false, to_sell: null, price: null }, { wrongRoom: true });
  process.stdout.write(JSON.stringify(o));
})().catch((e) => { console.error(e); process.exit(1); });
