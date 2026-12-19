// node tests/bkover_check.js — chrome_extension/bkover.js (1.84) on the REAL English Booking "Calendar" page
// (tests/mock_bkcal_en.html, Hội Vũ 16980252, cells drawn): our 🏠 App / 💲 Khách thấy rows under every room type,
// one cell per Booking day column, red when Booking sells more than the app has free. Run by tests/test_bk_cal.py.
const fs = require('fs');
const path = require('path');
const { JSDOM } = require('jsdom');
const root = path.join(__dirname, '..');
const html = fs.readFileSync(path.join(__dirname, 'mock_bkcal_en.html'), 'utf8');
const dom = new JSDOM(html, { runScripts: 'outside-only',
  url: 'https://admin.booking.com/hotel/hoteladmin/extranet_ng/manage/calendar/index.html?hotel_id=16980252&lang=en' });
const w = dom.window;
w.eval(fs.readFileSync(path.join(root, 'chrome_extension', 'bkcal.js'), 'utf8'));
w.eval(fs.readFileSync(path.join(root, 'chrome_extension', 'bkover.js'), 'utf8'));
const d = w.document;
// screen boxes from the saved data-hp-r (jsdom draws nothing) — same stub as tests/bkcal_dom_check.js
const X = {};
d.querySelectorAll('[data-test-id^="cell-"]').forEach((c) => {
  const day = (c.getAttribute('data-test-id').match(/^cell-(\d{4}-\d\d-\d\d)$/) || [])[1];
  const t = c.querySelector('[data-hp-r]');
  if (day && t && X[day] == null) { const [l, , wd] = t.getAttribute('data-hp-r').split(',').map(Number); X[day] = l + wd / 2; }
});
w.Element.prototype.getBoundingClientRect = function () {
  const r = this.getAttribute('data-hp-r');
  if (r) { const [l, t, wd, h] = r.split(',').map(Number); return { left: l, top: t, width: wd, height: h, right: l + wd, bottom: t + h }; }
  const day = ((this.getAttribute('data-test-id') || '').match(/^cell-(\d{4}-\d\d-\d\d)$/) || [])[1];
  if (day && X[day] != null) return { left: X[day] - 30, right: X[day] + 30, width: 60, top: 0, bottom: 20, height: 20 };
  return { left: 0, top: 0, width: 0, height: 0, right: 0, bottom: 0 };
};
const g = w.__hpCal.readTest();
const sell = (day) => g.rooms.reduce((n, r) => { const x = r.days.find((y) => y.d === day); return n + (x && x.status === 'open' ? x.to_sell || 0 : 0); }, 0);
const allShut = g.rooms[0].days.map((x) => x.d).find((day) => g.rooms.every((r) => { const x = r.days.find((y) => y.d === day); return x && (x.status !== 'open' || !x.to_sell); }));
const days = {};
g.rooms[0].days.forEach((x) => { days[x.d] = { free: 2, total: 4, occ: 2, arr: 0, dep: 0, pend: 0, who: ['Anna', 'Tom'] }; });
days['2026-12-13'] = { free: 0, total: 4, occ: 4, arr: 1, dep: 0, pend: 0, who: ['A', 'B', 'C', 'D'] };
days['2026-12-14'] = { free: 9, total: 9, occ: 0, arr: 0, dep: 1, pend: 0, who: [] };
if (allShut) days[allShut] = { free: 1, total: 4, occ: 3, arr: 0, dep: 0, pend: 0, who: [] };
w.__hpOver.set({ success: true, today: '2026-12-13', apt: { id: 506, name: '25 Hội Vũ', abbr: 'HV' }, days,
  pub: { 1698025201: { '2026-12-13': { avail: true, price: 612000, was: 765000, left: 1, read_at: '08:31 13/12', rates: [{ plan: 'Saver', now: 612000, was: 765000 }] },
                       '2026-12-14': { avail: false, price: null, read_at: '08:31 13/12', rates: [] } } } });
w.__hpOver.draw();
const blocks = [...d.querySelectorAll('[data-test-id^="room-"]')].filter((b) => /^room-\d+$/.test(b.getAttribute('data-test-id')) && b.querySelector('[data-test-id="status-row"]'));
const out = {
  rooms: g.rooms.length,
  rows: blocks.map((b) => [b.querySelectorAll('.hp-ov-app').length, b.querySelectorAll('.hp-ov-pub').length]),
  cells: blocks[0].querySelectorAll('.hp-ov-app [data-hp-d]').length,
  bookingDays: g.rooms[0].days.length,
  sell13: sell('2026-12-13'),
  d13: (blocks[0].querySelector('.hp-ov-app [data-hp-d="2026-12-13"]') || {}).className || '',
  d13t: (blocks[0].querySelector('.hp-ov-app [data-hp-d="2026-12-13"]') || {}).textContent || '',
  d14: (blocks[0].querySelector('.hp-ov-app [data-hp-d="2026-12-14"]') || {}).className || '',
  shut: allShut || '',
  shutCls: allShut ? blocks[0].querySelector(`.hp-ov-app [data-hp-d="${allShut}"]`).className : '',
  pub13: blocks[0].querySelector('.hp-ov-pub [data-hp-d="2026-12-13"]').textContent,
  pub14: blocks[0].querySelector('.hp-ov-pub [data-hp-d="2026-12-14"]').textContent,
  pubOther: blocks[1].querySelector('.hp-ov-pub [data-hp-d="2026-12-13"]').textContent,
  label: blocks[0].querySelector('.hp-ov-app .hp-ov-l').textContent,
  sticky: /cell--sticky/.test(blocks[0].querySelector('.hp-ov-app .hp-ov-l').className),
  noTestIds: d.querySelectorAll('.hp-ov [data-test-id]').length,
};
// bkcal.js still reads exactly the same grid with our rows on the page
const g2 = w.__hpCal.readTest();
out.sameRead = JSON.stringify(g2.rooms.map((r) => r.days.length)) === JSON.stringify(g.rooms.map((r) => r.days.length));
// drawn twice → still one row of each per room type
w.__hpOver.draw();
out.twice = d.querySelectorAll('.hp-ov').length;
// every room type sold out on 15/12 while the app still has 2 free → amber "Bk đóng"
const real = w.__hpCal.readTest;
w.__hpCal.readTest = () => { const x = real(); x.rooms.forEach((r) => r.days.forEach((y) => { if (y.d === '2026-12-15') { y.status = 'soldout'; y.to_sell = 0; } })); return x; };
w.__hpOver.draw(true);
const c15 = d.querySelector('.hp-ov-app [data-hp-d="2026-12-15"]');
out.d15 = [c15.className.includes('warn'), c15.textContent, /mở bán/.test(c15.title)];
console.log(JSON.stringify(out));
