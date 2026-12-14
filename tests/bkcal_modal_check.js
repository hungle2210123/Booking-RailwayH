// node tests/bkcal_modal_check.js — 1.83 the room's "Chỉnh sửa đồng loạt" (Bulk edit) window on Booking's NEW calendar:
// the REAL failure page (tests/mock_bkcal_new.html = bk_cal_snaps 56) + the REAL window (tests/mock_bkcal_modal.html =
// snap 60, opened by the dry run 173). Booking's answer is played: the room's Bulk edit button puts the window in the
// page with THAT room's tab and its base rate; the date fields drive every form's "Thay đổi sẽ được thực hiện cho khoảng
// thời gian: …" line; typing enables a form's "Lưu thay đổi" / "Hủy"; Lưu records what was sent. Run by tests/test_bk_cal.py.
const fs = require('fs');
const path = require('path');
const { JSDOM } = require('jsdom');
const page = fs.readFileSync(path.join(__dirname, 'mock_bkcal_new.html'), 'utf8');
const modalHtml = fs.readFileSync(path.join(__dirname, 'mock_bkcal_modal.html'), 'utf8').replace(/^<!--[\s\S]*?-->\s*/, '');
const popHtml = fs.readFileSync(path.join(__dirname, 'mock_bkcal_pop.html'), 'utf8').replace(/^<!--[\s\S]*?-->\s*/, '');
const code = fs.readFileSync(path.join(__dirname, '..', 'chrome_extension', 'bkcal.js'), 'utf8');

function run(job, opts = {}) {
  const dom = new JSDOM(page, { runScripts: 'outside-only', pretendToBeVisual: true, url: 'https://admin.booking.com/hotel/hoteladmin/extranet_ng/manage/calendar/index.html?hotel_id=16496275&lang=vi' });
  const w = dom.window, d = w.document;
  const st0 = w.setTimeout.bind(w);
  w.setTimeout = (f, ms) => st0(f, Math.min(ms || 0, 2000) / 25);
  Object.defineProperty(w, 'innerWidth', { value: 2400 });
  Object.defineProperty(w, 'innerHeight', { value: 5000 });
  w.Element.prototype.getClientRects = function () { return [{ width: 10, height: 10 }]; };
  w.Element.prototype.scrollIntoView = function () {};
  w.document.elementFromPoint = () => null;
  const gcs = w.getComputedStyle.bind(w);
  w.getComputedStyle = (el) => { const c = gcs(el); return { visibility: c.visibility, display: c.display, opacity: c.opacity || '1', overflowX: 'visible' }; };
  const X = {};
  d.querySelectorAll('[data-test-id^="cell-"]').forEach((c) => {
    const dd = (c.getAttribute('data-test-id').match(/^cell-(\d{4}-\d\d-\d\d)$/) || [])[1];
    const t = c.querySelector('[data-hp-r]');
    if (dd && t && X[dd] == null) { const [l, , wd] = t.getAttribute('data-hp-r').split(',').map(Number); X[dd] = l + wd / 2; }
  });
  const dayOf = (el) => { const c = el && el.closest && el.closest('[data-test-id^="cell-"]'); return c ? c.getAttribute('data-test-id').slice(5) : ''; };
  w.Element.prototype.getBoundingClientRect = function () {
    const box = (l, t, wd, h) => ({ left: l, top: t, width: wd, height: h, right: l + wd, bottom: t + h });
    const tid = this.getAttribute('data-test-id') || '';
    if (tid === 'scroll-sync') return box(0, 0, 2400, 5000);
    if (tid === 'first-cell') return box(0, 0, 216, 40);
    const dd = dayOf(this);
    if (dd && X[dd] != null) return box(X[dd] - 28, 600, 56, 30);
    const r = this.getAttribute('data-hp-r');
    if (r) { const [l, t, wd, h] = r.split(',').map(Number); return box(l, t, wd, h); }
    return box(0, 0, 0, 0);
  };
  const VI = (s) => { const [y, m, dd] = s.split('-').map(Number); return `${dd} tháng ${m}, ${y}`; };
  const out = { saved: [], resets: 0, closed: 0, pops: [] };
  const cont = d.querySelector('[data-test-id="general-modal"] [data-test-id="container"]');
  const roomOf = (el) => { const b = el && el.closest && el.closest('[data-test-id^="room-"]'); return b ? b.getAttribute('data-test-id').slice(5) : ''; };
  const openModal = (rid) => {
    cont.innerHTML = modalHtml;
    const blk = d.querySelector(`[data-test-id="room-${opts.wrongRoom || rid}"]`);
    const name = blk.querySelector('.av-cal-list-room__title').textContent.replace(/\s*\(.*$/, '').trim();
    cont.querySelector('#SINGLE-tab-trigger span span').textContent = opts.tabName || name;
    const sel = cont.querySelector('#price-select-0');
    sel.innerHTML = '<option disabled value="">Chọn loại giá</option><option value="66857711|0">Fully flexible</option>';
    sel.value = '66857711|0';
    const from = cont.querySelector('#date-from'), until = cont.querySelector('#date-until');
    const copy = () => cont.querySelectorAll('[data-test-id="date-copy"]').forEach((c) => {
      c.textContent = `Thay đổi sẽ được thực hiện cho khoảng thời gian: ${VI(from.value)} – ${VI(opts.copyOff ? '2027-01-13' : until.value)}`; });
    for (const f of [from, until]) {
      f.addEventListener('input', (e) => { if (opts.stuckDates) { e.target.value = e.target.defaultValue; return; } copy(); });
      f.addEventListener('change', () => { if (!opts.stuckDates) copy(); });
    }
    copy();
    cont.querySelectorAll('[data-test-id="accordion"]').forEach((a) => a.addEventListener('click', () => a.setAttribute('aria-expanded', a.getAttribute('aria-expanded') === 'true' ? 'false' : 'true')));
    cont.querySelectorAll('form').forEach((f) => {
      const sub = f.querySelector('button[type="submit"]'), res = f.querySelector('button[type="reset"]');
      const dirty = () => { sub.disabled = false; res.disabled = false; };
      f.addEventListener('input', dirty); f.addEventListener('change', dirty);
      f.addEventListener('submit', (e) => e.preventDefault());              // jsdom cannot send a form
      sub.addEventListener('click', () => {
        const val = f.querySelector('#single-rts-input, #price-input-0');
        const st = f.querySelector('input[name="room-status"]:checked');
        out.saved.push({ form: val ? val.id : 'status', value: val ? val.value : st ? st.value : '', rate: f.querySelector('#price-select-0') ? f.querySelector('#price-select-0').value : '',
          from: from.value, until: until.value, copy: f.querySelector('[data-test-id="date-copy"]').textContent,
          tab: cont.querySelector('[role="tab"][aria-selected="true"]').textContent.trim(),
          days: cont.querySelectorAll('[data-test-id^="weekday-selector-weekday-"]:checked').length });
        sub.disabled = true; res.disabled = true;
        const a = d.createElement('div'); a.setAttribute('role', 'status'); a.textContent = 'Đã lưu thay đổi'; d.body.appendChild(a);
      });
      res.addEventListener('click', () => { out.resets += 1; f.querySelectorAll('input').forEach((i) => { if (i.type === 'radio') i.checked = false; else if (i.id !== 'price-select-0') i.value = ''; }); sub.disabled = true; res.disabled = true; });
    });
    cont.querySelector('[data-test-id="close-button"]').addEventListener('click', () => { out.closed += 1; cont.innerHTML = '<!---->'; });
  };
  d.addEventListener('click', (e) => {
    const b = e.target.closest && e.target.closest('[data-test-id="general-modal-cta"]');
    if (b && roomOf(b) && !opts.noModal) openModal(roomOf(b));
  }, true);
  // the popover of a drag (for the fallback): the real popover, played the simple way
  const sel = {};
  d.addEventListener('mousedown', (e) => { const dd = dayOf(e.target); if (dd) { sel.a = dd; sel.rid = roomOf(e.target); sel.rt = e.target.closest('[data-test-id="rate"]'); sel.down = 1; } }, true);
  d.addEventListener('mouseup', (e) => {
    if (!sel.down) return;
    sel.down = 0;
    const b = Object.keys(X).find((k) => Math.abs(X[k] - e.clientX) < 30) || sel.a;
    if (b === sel.a) return;                                                  // a click = the in-cell editor, no popover
    const box = d.createElement('div'); box.innerHTML = popHtml; const p = box.firstElementChild;
    p.querySelector('.b08850ce41').textContent = d.querySelector(`[data-test-id="room-${sel.rid}"] .av-cal-list-room__title`).textContent.replace(/\s*\(.*$/, '').trim();
    p.querySelector('[data-test-id="rate-name"]').textContent = sel.rt.querySelector('[data-test-id="expand-toggle"]').textContent.trim();
    p.querySelector('[data-test-id="dates-range"]').textContent = `${VI(sel.a)} – ${VI(b)}`;
    p.querySelector('fieldset').removeAttribute('disabled'); p.querySelector('[data-test-id="close-cta"]').removeAttribute('disabled');
    const sub = p.querySelector('[data-test-id="submit-cta"]'); sub.setAttribute('type', 'button');
    sub.addEventListener('click', () => { out.pops.push({ range: p.querySelector('[data-test-id="dates-range"]').textContent, price: p.querySelector('#bulk-price-input').value }); p.remove(); });
    p.querySelector('[data-test-id="close-cta"]').addEventListener('click', () => p.remove());
    d.body.appendChild(p);
  }, true);
  w.eval(code);
  const H = w.__hpCal;
  return H.applyNew(job, { dry: !!opts.dry, keep: true, beforeSave: async () => { out.before = (out.before || 0) + 1; } }).then((r) => {
    out.why = r.why || ''; out.ok = !!(r.saved || r.dryOk); out.parts = r.parts || [];
    out.left = !!(cont.querySelector('#date-from'));
    out.trace = H.trace();
    w.close();
    return out;
  });
}

(async () => {
  const o = {};
  const J = (k) => ({ room_id: '1649627501', room: 'Ban Công Hàng Bạc', from: '2026-12-15', to: '2026-12-15', open: null, to_sell: null, price: null, ...k });
  o.price1 = await run(J({ price: 650000 }));                                                  // job 165 exactly
  o.close3 = await run(J({ from: '2026-12-20', to: '2026-12-22', open: false }));
  o.open1 = await run(J({ room_id: '1649627502', room: 'Sofa Hàng Bạc', from: '2027-01-20', to: '2027-01-20', open: true }));   // later than the window's end
  o.sell = await run(J({ to_sell: 2 }));
  o.dry = await run(J({ price: 650000, to_sell: 1, open: true }), { dry: true });
  o.wrongRoom = await run(J({ price: 650000 }), { wrongRoom: '1649627502' });
  o.copyOff = await run(J({ open: false }), { copyOff: true });
  // dry run 184: the window names the room the app's (English) way, the grid the Vietnamese way → still this room
  o.altName = await run(J({ room: 'Balcony Hang Bac', price: 650000 }), { tabName: 'Balcony Hang Bac' });
  o.otherName = await run(J({ room: 'Balcony Hang Bac', price: 650000 }), { tabName: 'VIP' });
  o.stuck1 = await run(J({ price: 650000 }), { stuckDates: true });                            // one day: nowhere else to go
  o.stuck3 = await run(J({ from: '2026-12-15', to: '2026-12-17', price: 650000 }), { stuckDates: true });   // → popover of a drag
  o.noModalClose = await run(J({ open: false }), { noModal: true });
  process.stdout.write(JSON.stringify(o));
})().catch((e) => { console.error(e); process.exit(1); });
