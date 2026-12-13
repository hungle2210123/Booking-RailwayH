// node tests/bkcal_panel_check.js — bkcal.js on the REAL "Ngày & giá" panel (tests/mock_bkcal_panel.html, saved 13/12/2026
// 13:42). Owner Dec 13: (1) 21:21 "không chọn được ngày 2026-12-14" — the field is a range picker whose text turns into
// "2026-12-13 — 2027-01-12" while open; (2) 13:42 "Booking báo lỗi khi Lưu: Đã lưu" — the success toast is role=alert.
// The calendar is driven here like Booking's: 1st click = new start, 2nd click = end. Run by tests/test_bk_cal.py.
const fs = require('fs');
const path = require('path');
const { JSDOM } = require('jsdom');
const root = path.join(__dirname, '..');
const html = fs.readFileSync(path.join(__dirname, 'mock_bkcal_panel.html'), 'utf8');
const code = fs.readFileSync(path.join(root, 'chrome_extension', 'bkcal.js'), 'utf8');

const dom = new JSDOM(html, { runScripts: 'outside-only', pretendToBeVisual: true });
const w = dom.window, d = w.document;
w.Element.prototype.getClientRects = function () { return [{ width: 10, height: 10 }]; };
w.Element.prototype.scrollIntoView = function () {};
const gcs = w.getComputedStyle.bind(w);
w.getComputedStyle = (el) => { const c = gcs(el); return { visibility: c.visibility, display: c.display, opacity: c.opacity || '1' }; };
w.eval(code);
const H = w.__hpCal;
const inp = d.getElementById('list-av-management-date-selector');
const box = d.getElementById('list-av-management-date-selector__calendar');
const VI = (s) => { const [y, m, dd] = s.split('-').map(Number); return `${dd} tháng ${m}, ${y}`; };
const st = { start: '2026-12-13', end: '2027-01-12', clicks: 0 };
const draw = () => {
  box.querySelectorAll('[role="checkbox"][data-date]').forEach((c) => {
    const x = c.getAttribute('data-date');
    c.setAttribute('aria-checked', String(x >= st.start && x <= (st.end || st.start)));
  });
  inp.value = `${st.start} — ${st.end || st.start}`;       // while open Booking shows ISO dates
};
box.addEventListener('click', (e) => {
  const c = e.target.closest('[role="checkbox"][data-date]');
  if (!c || c.getAttribute('aria-disabled') === 'true') return;
  const x = c.getAttribute('data-date');
  st.clicks += 1;
  if (st.end || !st.start) { st.start = x; st.end = null; } else if (x < st.start) { st.end = st.start; st.start = x; } else st.end = x;
  draw();
});
// like the REAL page (job 88, Dec 13 23:52): the field takes the range only when the calendar is closed by a click
// beside it; Esc = cancel (back to the range before opening). Opening = focus / click on the field.
let before = { start: st.start, end: st.end };
const isOpen = () => box.style.display !== 'none';
const openBox = () => { if (!isOpen()) { before = { start: st.start, end: st.end }; box.style.display = ''; draw(); } };
inp.addEventListener('focus', openBox); inp.addEventListener('click', openBox);
d.addEventListener('click', (e) => {
  if (!isOpen() || box.contains(e.target) || e.target === inp) return;
  box.style.display = 'none';
  if (!st.end) st.end = st.start;
  inp.value = `${VI(st.start)} – ${VI(st.end)}`;
}, true);
d.addEventListener('keydown', (e) => {
  if (e.key !== 'Escape' || !isOpen()) return;
  box.style.display = 'none'; st.start = before.start; st.end = before.end;
  box.querySelectorAll('[role="checkbox"][data-date]').forEach((c) => { const x = c.getAttribute('data-date'); c.setAttribute('aria-checked', String(x >= st.start && x <= st.end)); });
  inp.value = `${VI(st.start)} – ${VI(st.end)}`;
}, true);

(async () => {
  const out = {};
  const before = inp.value;
  out.before = before;
  out.datesIn = [H.datesIn('13 tháng 12, 2026 – 12 tháng 1, 2027'), H.datesIn('2026-12-14 — 2026-12-14'),
    H.datesIn('Dec 14, 2026 - Dec 15, 2026'), H.datesIn('14 Dec 2026')];
  out.falseOld = H.dateOk(inp, '2026-12-13', '2026-12-13');     // the default range 13/12 → 12/1 is NOT "13/12"
  out.calStart = H.calRange();
  const panel = d.querySelector('[data-test-id="av-management"]');
  const one = await H.pickDates(panel, '2026-12-14', '2026-12-14');
  out.one = { why: one.why || '', value: inp.value, cal: H.calRange(), ok: H.dateOk(inp, '2026-12-14', '2026-12-14') };
  const two = await H.pickDates(panel, '2026-12-20', '2027-01-03');
  out.two = { why: two.why || '', value: inp.value, cal: H.calRange() };
  out.saved = [H.saidSaved('Đã lưu'), H.saidSaved('Saved'), H.saidSaved('Đã cập nhật'), H.saidSaved('Đã xảy ra lỗi. Vui lòng thử lại'),
    H.saidSaved([...d.querySelectorAll('[role="alert"]')].map((e) => e.textContent.trim()).find((t) => /lưu/i.test(t)) || '')];
  process.stdout.write(JSON.stringify(out));
  w.close();
})().catch((e) => { console.error(e); process.exit(1); });
