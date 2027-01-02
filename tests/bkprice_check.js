// node tests/bkprice_check.js — 💲 Giảm giá khách này (chrome_extension/bkprice.js) on a made-up copy of Booking's 3 windows
// (same words as the owner's screenshots of Dec 30; the LAST window is a guess). Run by tests/test_bk_price.py.
const fs = require('fs'), path = require('path'), assert = require('assert');
const { JSDOM } = require('jsdom');
const code = fs.readFileSync(path.join(__dirname, '..', 'chrome_extension', 'bkprice.js'), 'utf8');
const W = { en: ['Total price', 'Change reservation dates & prices', 'Check availability & change prices', 'Next', 'Save changes', 'Cancel'],
  vi: ['Tổng giá', 'Thay đổi ngày và giá đặt phòng', 'Kiểm tra phòng trống và thay đổi giá', 'Tiếp theo', 'Lưu thay đổi', 'Hủy'] };
async function run(o = {}) {
  const [T, OPEN, CHK, NEXT, SAVE, CX] = W[o.lang || 'en'], price = o.price || 'VND 512,640';
  const dom = new JSDOM(`<body><p>${T}</p><p>${price}</p><aside><button id="o">${OPEN}</button></aside></body>`, { runScripts: 'outside-only', pretendToBeVisual: true, url: 'https://admin.booking.com/booking.html?res_id=9990001234' });
  const w = dom.window, d = w.document, st = w.setTimeout.bind(w), log = [];
  w.setTimeout = (f, ms) => st(f, (ms || 0) / 60);
  w.Element.prototype.getClientRects = function () { return [{ width: 9, height: 9 }]; };
  const role = o.norole ? '' : 'role="dialog"';
  const win = (html, on) => { d.querySelector('#w')?.remove(); const e = d.createElement('div'); e.id = 'w';
    e.innerHTML = `<div ${role}><h2>${OPEN}</h2>${html}<button class="x">${CX}</button></div>`; d.body.append(e); e.querySelector('.x').onclick = () => { log.push('cancel'); e.remove(); }; on(e); };
  d.querySelector('#o').onclick = () => win(`${'<input type="checkbox" checked>'.repeat(o.units || 1)}<input value="7 December 2026"><button class="c">${CHK}</button>`, (e) => {
    e.querySelector('.c').onclick = () => win(`<s>Mon 7 Dec 2026 — Tue 8 Dec 2026</s><p>Mon ${o.moved ? 9 : 7} Dec 2026 — Tue 8 Dec 2026</p><s>VND 512640.00</s><input class="p" type="text" value="${o.inbox || '512640.00'}"><button class="n" disabled>${NEXT}</button>`, (e2) => {
      const i = e2.querySelector('.p'), n = e2.querySelector('.n'); i.oninput = () => { n.disabled = false; };
      n.onclick = () => { const v = i.value; log.push('next ' + v); win(`<p>VND ${(+v).toLocaleString('en-US')}</p><button class="s">${o.last || SAVE}</button>`, (e3) => { e3.querySelector('.s').onclick = () => { log.push('save ' + v); e3.remove(); }; }); }; }); });
  w.eval(code);
  const P = w.__hpPrice, old = P.pagePrice();
  const r = await P.change(old, old - (o.cut || 100000), () => {});
  return { r, log: log.join(','), old, P, w, d };
}
(async () => {
  for (const o of [{}, { norole: true }, { lang: 'vi', price: '512.640 VND' }]) {
    const x = await run(o); assert.equal(x.old, 512640); assert.deepEqual([x.r.ok, x.log], [true, 'next 412640,save 412640'], JSON.stringify([o, x.r, x.log]));
  }
  // anything unexpected → nothing saved, the window is closed
  for (const o of [{ units: 2 }, { moved: true }, { inbox: '700000.00' }]) { const x = await run(o); assert.equal(x.r.ok, false); assert.equal(x.log, 'cancel', JSON.stringify([o, x.r, x.log])); }
  const u = await run({ last: 'Do something new' });                // an unknown last window is left open, never pressed
  assert.deepEqual([u.r.ok, u.r.open, u.log], [false, true, 'next 412640']); assert(/do something new/.test(u.r.dlg));
  const { P, d, w } = u;
  // 1.95.3: the owner decides the price, nothing from the app blocks it
  for (const n of [100000, 399600, 699200]) assert.equal(P.why(799200, n), '');
  for (const n of [0, 100, 799200, 900000]) assert(P.why(799200, n));
  // the button: only on a reservation page, once, and our words are not in the page's own text
  P.draw(); P.draw(); assert.equal(d.querySelectorAll('#hp-price').length, 1); assert(!/Giảm giá/.test(d.body.textContent));
  const r = d.querySelector('#hp-price').shadowRoot, q = (i) => r.getElementById(i);
  q('a').onclick(); assert.equal(q('p').hidden, false); assert.equal(q('c').value, '100.000');
  assert.equal(q('go').disabled, false); assert.equal(q('go').textContent, 'Đổi thành 100.000đ');   // 1.95.4: ready to press
  q('c').value = '400000'; q('c').oninput(); assert.equal(q('go').textContent, 'Đổi thành 400.000đ');
  // 1.96.1: Enter = the button; a held key or a wrong price does nothing
  let hits = 0; const key = (o) => q('c').dispatchEvent(new w.KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true, ...o }));
  q('go').onclick = () => { hits++; };
  key({ repeat: true }); key({ key: 'a' }); assert.equal(hits, 0); key({}); assert.equal(hits, 1);
  q('c').value = '900000'; q('c').oninput(); key({}); assert.equal(hits, 1);
  console.log('OK'); process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
