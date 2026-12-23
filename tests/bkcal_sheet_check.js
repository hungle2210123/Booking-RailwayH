// node tests/bkcal_sheet_check.js — the phone sheet static/js/bkcal.js in jsdom with a fake /api/moi/bkcal answer.
// Run by tests/test_bk_cal.py (test_bkcal_sheet_counts_and_flags); prints JSON.
const fs = require('fs');
const path = require('path');
const { JSDOM } = require('jsdom');
const code = fs.readFileSync(path.join(__dirname, '..', 'static', 'js', 'bkcal.js'), 'utf8');
const dom = new JSDOM('<!DOCTYPE html><body></body>', { runScripts: 'outside-only', url: 'http://localhost/moi' });
const w = dom.window;
const T = '2031-03-10', D2 = '2031-03-11', D3 = '2031-03-12';
const day = (status, to_sell, booked, price) => ({ status, to_sell, booked, price, prices: {}, read_at: '10:00 10/03' });
const ans = {
  success: true, today: T, limits: { min: 300000, max: 8000000, days: 31 }, jobs: [],
  full: { 1: [{ d: T, bk: 1, free: 0, total: 2, queued: false }] },   // 🔒 v7 GET ?full=1 (the same fake answer)
  props: [{ hotel_id: '1', name: 'ZZ Prop', apt: 'ZZ Apt', rooms: [{ room_id: 'r1', name: 'Room 1' }, { room_id: 'r2', name: 'Room 2' }],
    read_at: '10:00 10/03', read_iso: new Date().toISOString() }],
  days: {
    r1: { [T]: day('open', 1, 1, 1000000), [D2]: day('closed', 1, 0, 1000000), [D3]: day('closed', 1, 0, 900000) },
    r2: { [T]: day('soldout', 0, 1, 1000000), [D2]: day('open', 1, 0, 1000000), [D3]: day('soldout', 0, 0, 900000) },
  },
  app: { apt: { id: 9, name: 'ZZ Apt', abbr: 'ZZ', total: 2, color: '#7B1FA2' }, rooms: [{ no: 1, name: '101' }, { no: 2, name: '102' }],
    guests: { g1: { name: 'ZZ Khách A', ci: '2031-03-08', co: T, nights: 2, room: 'Room 1', placed: true, no: 1, ok: true },
              g2: { name: 'ZZ Khách B', ci: '2031-03-09', co: D2, nights: 2, room: 'Room 2', placed: true, no: 2, ok: true, total: 2000000, per: 1000000, got: 0, paid: false },
              g3: { name: 'ZZ Khách C', ci: T, co: D2, nights: 1, room: 'Room 1', placed: true, no: 1, ok: true },
              g4: { name: 'ZZ Khách D', ci: D2, co: D3, nights: 1, room: 'Room 2', placed: false } },
    days: { [T]: { occ: 2, total: 2, free: 0, arr: ['g3'], dep: ['g1'], stay: ['g2', 'g3'], pend: [] },
            [D2]: { occ: 0, total: 2, free: 2, arr: ['g4'], dep: [], stay: [], pend: ['g4'] },
            [D3]: { occ: 0, total: 2, free: 2, arr: [], dep: [], stay: [], pend: [] } } },
  // 💲 1.82: what a guest pays (the real page of 15/12 for Room 1; Room 2 not offered on day 2 although open)
  pub: { r1: { [T]: { avail: true, price: 712800, was: 990000, left: 1, name: 'Suite with Terrace', read_at: '09:00 10/03', read_iso: new Date().toISOString(),
    rates: [{ plan: 'Saver', now: 712800, was: 990000, off: 28, deals: [{ n: 'Late Escape Deal' }, { n: 'Genius discount' }], nonref: true },
            { plan: 'Pay at Property', now: 792000, was: 1100000, off: 28, deals: [{ n: 'Late Escape Deal' }], pay_at: true }] } },
    r2: { [D2]: { avail: false, read_at: '09:00 10/03', read_iso: new Date().toISOString() } } },
};
w.fetch = async () => ({ json: async () => ans });
w.localStorage.setItem('bkcal_last', '1');
w.eval(code);
(async () => {
  w.BkCal.open();
  await new Promise((r) => setTimeout(r, 200));
  const d = w.document, row = (q) => d.querySelector('.bc-g tr' + q), rows = { 1: row('[data-row="app"]'), 2: row('[data-rid="r1"]'), 3: row('[data-rid="r2"]') };
  const cellsOf = (tr) => [...tr.querySelectorAll('.bc-c')];
  const out = {};
  // Booking cells of the first day for Room 1 / Room 2, then the second day
  out.cells = [cellsOf(rows[2])[0], cellsOf(rows[3])[0], cellsOf(rows[2])[1], cellsOf(rows[3])[1]].map((b) => b.querySelector('small').textContent);
  const ap = cellsOf(rows[1]).slice(0, 3);
  out.app = ap.map((b) => [b.querySelector('b').textContent, b.querySelector('small').textContent]);
  out.cls = ap.map((b) => (b.classList.contains('risk') ? 'risk' : b.classList.contains('gap') ? 'gap' : ''));
  out.att = (d.querySelector('.bc-att') || {}).textContent || '';
  out.full = (d.querySelector('.bc-full') || {}).textContent || '';
  out.dot = (d.querySelector('.bc-p .bc-dot') || {}).textContent || '';
  out.gp = [cellsOf(rows[2])[0], cellsOf(rows[3])[1]].map((b) => (b.querySelector('i') || {}).textContent || '');
  // 🛏️ v6: the app's rooms in their own 3-day block under the grid: 101 (A leaving, C arriving), 102 (B), unplaced D
  const tl = [...d.querySelectorAll('.bc-r3r.rm .bc-r3n, .bc-r3r.pd1 .bc-r3n')].map((x) => x.textContent.replace(/\s+/g, ' ').trim());
  out.hd = [...d.querySelectorAll('.bc-r3d button')].map((x) => [...x.children].map((c) => c.textContent).join('|'));
  out.free = [...d.querySelectorAll('.bc-r3r.rm')].map((x) => [...x.querySelectorAll('.bc-s3')].map((c) => c.textContent));
  out.inGrid = d.querySelectorAll('.bc-g .bc-bar').length;
  out.labels = [...d.querySelectorAll('.bc-g tr.lh')].map((td) => td.textContent.replace(/\s+/g, ' ').trim());
  out.dayFirst = (d.querySelector('.bc-dayc') || {}).textContent ? 'open' : '';             // today's details open by themselves
  out.chips = [...d.querySelectorAll('.bc-p')].map((b) => b.textContent);
  out.tl = tl;
  out.bars = [...d.querySelectorAll('.bc-r3 .bc-bar')].map((b) => [b.getAttribute('aria-label').split(' · ')[0], b.style.left, b.style.right, b.querySelector('b').textContent, b.querySelector('small').textContent, b.className.replace(/\s+/g, ' ').trim()]);
  w.BkCal.day(T); w.BkCal.day(T);                    // today was open: closed, opened again
  out.card = (d.querySelector('.bc-act') || {}).textContent || '';
  out.lines = [...d.querySelectorAll('.bc-act .bc-rl')].map((x) => x.textContent.replace(/\s+/g, ' ').trim());
  out.selSlots = d.querySelectorAll('.bc-s3.sel').length;
  out.selHead = [...d.querySelectorAll('.bc-r3d button.on')].map((x) => x.querySelector('b').textContent);
  out.bt = [...d.querySelectorAll('.bc-bt tr.t')].map((x) => [...x.children].map((c) => c.textContent.replace(/\s+/g, ' ').trim()));
  w.BkCal.g('g2');
  out.guest = (d.querySelector('.bc-act') || {}).textContent.replace(/\s+/g, ' ');
  w.BkCal.tap('r1', T);
  out.act = (d.querySelector('.bc-act') || {}).textContent.replace(/\s+/g, ' ');
  out.docked = !!d.querySelector('.bc-dock .bc-act');
  process.stdout.write(JSON.stringify(out));
  w.close();
})().catch((e) => { console.error(e); process.exit(1); });
