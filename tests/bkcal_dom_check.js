// node tests/bkcal_dom_check.js — chrome_extension/bkcal.js on the REAL Booking "Lịch" page (tests/mock_bkcal_real.html,
// saved by the extension on 13/12/2026 with its grid cells still empty). Run by tests/test_bk_cal.py; prints JSON.
const fs = require('fs');
const path = require('path');
const { JSDOM } = require('jsdom');
const root = path.join(__dirname, '..');
const html = fs.readFileSync(path.join(__dirname, 'mock_bkcal_real.html'), 'utf8');
const code = fs.readFileSync(path.join(root, 'chrome_extension', 'bkcal.js'), 'utf8');

function load(src) {
  const dom = new JSDOM(src, { runScripts: 'outside-only' });
  dom.window.eval(code);
  return dom.window;
}
const out = {};
// 1) as saved: cells empty → rooms known, `empty`
let w = load(html);
let g = w.__hpCal.readTest();
out.empty = { rooms: g.rooms.map((r) => [r.room_id, r.name, r.days.length]), empty: g.empty, from: g.from, to: g.to };
// panel parts the writer uses
const d = w.document;
out.panel = {
  submit: !!d.querySelector('[data-test-id="list-av-management-submit"]'),
  date: (d.getElementById('list-av-management-date-selector') || {}).value || '',
  roomBtn: !!d.querySelector('[data-test-id="list-av-management-room-selector"]'),
  title: (d.querySelector('[data-test-id="av-management-status-title"]') || {}).textContent || '',
  open: !!d.querySelector('input[data-test-id="room-status-open"]'), closed: !!d.querySelector('input[data-test-id="room-status-closed"]'),
  inv: ['1714456201', '1714456202', '1714456203'].map((id) => !!d.getElementById('av-management-inventory-input-' + id)),
  price: ['1714456201', '1714456202', '1714456203'].map((id) => [...d.querySelectorAll('input[data-test-id="price-input"]')].some((i) => i.id.startsWith(id + '-'))),
  dayCell: !!d.querySelector('[data-date="2026-12-20"]'),
};
// 2) the same page with the cells drawn (what the owner's screenshot shows): status text in a run's first cell, numbers,
//    "VND 1000000" prices → per-day values
const fill = new JSDOM(html).window.document;
fill.querySelectorAll('[data-test-id^="room-"]').forEach((b) => {
  const cells = (tid) => [...(b.querySelector(`[data-test-id="${tid}"]`) || { querySelectorAll: () => [] }).querySelectorAll('[data-test-id^="cell-"]')];
  cells('status-row').forEach((c, i) => { if (i === 0) c.innerHTML = '<div><span>Đặt được</span></div>'; if (i === 2) c.innerHTML = '<div><span>Đã bán hết</span></div>'; if (i === 3) c.innerHTML = '<div><span>Đặt được</span></div>'; });
  cells('rooms-to-sell-row').forEach((c) => { c.innerHTML = '<span>1</span>'; });
  cells('net-booked-row').forEach((c, i) => { if (i === 2) c.innerHTML = '<span class="pill">1</span>'; });
  b.querySelectorAll('[data-test-id="rate"]').forEach((rt, k) => {
    [...rt.querySelector('[data-test-id="main-occupancy"]').querySelectorAll('[data-test-id^="cell-"]')]
      .forEach((c, i) => { c.innerHTML = `<div>VND</div><div>${(i === 5 ? 1900000 : 1000000) - k * 100000}</div>`; });
  });
});
w = load('<!DOCTYPE html>' + fill.documentElement.outerHTML);
g = w.__hpCal.readTest();
const r = g.rooms.find((x) => x.room_id === '1714456203');
const day = (s) => r.days.find((x) => x.d === s);
out.filled = { empty: g.empty, n: r.days.length, d13: day('2026-12-13'), d14: day('2026-12-14'), d15: day('2026-12-15'), d18: day('2026-12-18') };
out.compare = w.__hpCal.compare({ room_id: '1714456203', from: '2026-12-13', to: '2026-12-14', open: true, to_sell: 1, price: 1000000 }, g);
out.compareBad = w.__hpCal.compare({ room_id: '1714456203', from: '2026-12-18', to: '2026-12-18', open: null, to_sell: null, price: 1250000 }, g);
// 3) the real page of 09:18 (cells drawn; status + booked are bars over the cells). jsdom has no layout → boxes come from
//    the saved data-hp-r (screen box of each text) and, for a day cell, the x of that day's header / first text in it
const html2 = fs.readFileSync(path.join(__dirname, 'mock_bkcal_real2.html'), 'utf8');
w = load(html2);
const X = {};
w.document.querySelectorAll('[data-test-id^="cell-"]').forEach((c) => {
  const d = (c.getAttribute('data-test-id').match(/^cell-(\d{4}-\d\d-\d\d)$/) || [])[1];
  const t = c.querySelector('[data-hp-r]');
  if (d && t && X[d] == null) { const [l, , wd] = t.getAttribute('data-hp-r').split(',').map(Number); X[d] = l + wd / 2; }
});
w.Element.prototype.getBoundingClientRect = function () {
  const r = this.getAttribute('data-hp-r');
  if (r) { const [l, t, wd, h] = r.split(',').map(Number); return { left: l, top: t, width: wd, height: h, right: l + wd, bottom: t + h }; }
  const d = ((this.getAttribute('data-test-id') || '').match(/^cell-(\d{4}-\d\d-\d\d)$/) || [])[1];
  if (d && X[d] != null) return { left: X[d] - 30, right: X[d] + 30, width: 60, top: 0, bottom: 20, height: 20 };
  return { left: 0, top: 0, width: 0, height: 0, right: 0, bottom: 0 };
};
g = w.__hpCal.readTest();
const r1 = g.rooms.find((x) => x.room_id === '1698025201');
out.real2 = { empty: g.empty, rooms: g.rooms.map((x) => [x.room_id, x.name, x.days.length]),
  days: r1.days.slice(0, 12).map((x) => [x.d.slice(5), x.status, x.to_sell, x.booked, x.prices['Standard Rate']]),
  rates: Object.keys(r1.days[0].prices),
  box: (() => { const i = w.document.querySelector('input[type="checkbox"][value="1698025201"]'); return i ? [i.checked, i.labels && i.labels[0] ? i.labels[0].textContent.trim() : ''] : null; })() };
// 4) owner Dec 13 "lúc tiếng Anh lúc tiếng Việt": the REAL page in ENGLISH (09:05, bk_cal_snaps 7) — Bookable / Sold out
//    bars, "(Room ID: …)", panel with ONE room chosen: title "Selected rooms" (not the name!), weekday box "Sunday"
//    (Booking narrows it to the days of the one-day range 13 Dec 2026), date "13 Dec 2026 – 13 Dec 2026"
const html3 = fs.readFileSync(path.join(__dirname, 'mock_bkcal_en.html'), 'utf8');
w = load(html3);
const X3 = {};
w.document.querySelectorAll('[data-test-id^="cell-"]').forEach((c) => {
  const d = (c.getAttribute('data-test-id').match(/^cell-(\d{4}-\d\d-\d\d)$/) || [])[1];
  const t = c.querySelector('[data-hp-r]');
  if (d && t && X3[d] == null) { const [l, , wd] = t.getAttribute('data-hp-r').split(',').map(Number); X3[d] = l + wd / 2; }
});
w.Element.prototype.getBoundingClientRect = function () {
  const r = this.getAttribute('data-hp-r');
  if (r) { const [l, t, wd, h] = r.split(',').map(Number); return { left: l, top: t, width: wd, height: h, right: l + wd, bottom: t + h }; }
  const d = ((this.getAttribute('data-test-id') || '').match(/^cell-(\d{4}-\d\d-\d\d)$/) || [])[1];
  if (d && X3[d] != null) return { left: X3[d] - 30, right: X3[d] + 30, width: 60, top: 0, bottom: 20, height: 20 };
  return { left: 0, top: 0, width: 0, height: 0, right: 0, bottom: 0 };
};
const H3 = w.__hpCal, d3 = w.document;
g = H3.readTest();
const e1 = g.rooms.find((x) => x.room_id === '1698025201');
const wkb = d3.querySelector('[data-test-id="list-av-management-weekday-selector"]');
const rmb = d3.querySelector('[data-test-id="list-av-management-room-selector"]');
out.en = { lang: H3.pageLang(), empty: g.empty, rooms: g.rooms.map((x) => [x.room_id, x.name, x.days.length]),
  days: e1.days.slice(0, 8).map((x) => [x.d.slice(5), x.status, x.to_sell, x.booked, x.prices['Standard Rate']]),
  date: H3.datesIn(d3.getElementById('list-av-management-date-selector').value),
  weekday: [H3.selText(wkb), H3.weekdaysIn(H3.selText(wkb)), H3.weekdaysOf('2026-12-13', '2026-12-13')],
  room: H3.selText(rmb), title: d3.querySelector('[data-test-id="av-management-status-title"]').textContent.trim(),
  radios: [!!d3.querySelector('input[data-test-id="room-status-open"]'), !!d3.querySelector('input[data-test-id="room-status-closed"]')],
  save: d3.querySelector('[data-test-id="list-av-management-submit"]').textContent.trim() };
out.words = ['Thứ 2 – Chủ Nhật', 'Monday – Sunday', 'Mon - Sun', 'Sunday', 'Chủ Nhật', 'Thứ 2, Thứ 4', 'Fri, Sat', 'Thứ 6 – Thứ 2', 'All days', 'Selected rooms']
  .map((t) => H3.weekdaysIn(t));
out.status = ['Đặt được', 'Đã bán hết', 'Bị nhiều giới hạn', 'Bookable', 'Sold out', 'Closed', 'Not bookable', 'Không đặt được', 'Đã đóng']
  .map((t) => H3.statusOf(H3.fold(t)));
// a price / Phòng trống order keeps each day's Mở / Đóng (Booking's panel has Mở ticked by default and Lưu applies it)
const day4 = (d, status) => ({ d, status });
const gk = { rooms: [{ room_id: '1', days: [day4('2026-12-13', 'open'), day4('2026-12-14', 'closed'), day4('2026-12-15', 'closed'), day4('2026-12-16', 'soldout')] }] };
const K = (from, to, before) => H3.keepStatus({ room_id: '1', from, to, before }, gk);
out.keep = [K('2026-12-14', '2026-12-15'), K('2026-12-13', '2026-12-13'), K('2026-12-16', '2026-12-16'), K('2026-12-13', '2026-12-14'),
  K('2026-12-20', '2026-12-21'), K('2026-12-20', '2026-12-21', { days: 2, of: 2, status: ['closed'] }),
  K('2026-12-20', '2026-12-21', { days: 1, of: 2, status: ['open'] })].map((k) => (k.why ? 'why' : k.open));
console.log(JSON.stringify(out));
