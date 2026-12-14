// 💲 Giá khách thấy (1.82, owner Dec 14 2026: "có cách nào để lấy luôn cái giá mà được hiện tại đang hiển thị trên booking
// không? … lấy những cái giá như thế này và cũng là show lên") — runs on the PUBLIC Booking pages (www.booking.com/hotel/…,
// /searchresults…) ONLY in the tab of a "pub" job the owner's sheet asked for (bk_cal_jobs kind 'pub'; one tap = one
// job of at most 14 nights, never scheduled). Per night the property's own page for 1 night, 2 adults is opened and its
// room table READ (nothing is clicked, nothing typed): per room type (Booking's room id = the extranet's) every rate plan
// — the price a guest pays now, the struck original price, the deals (Genius, Late Escape …), non-refundable / free
// cancellation, "We have N left" → /api/ext/bkcal_pub. A property with no room that night says so (#no_availability_msg).
// The property's page is found once through Booking's search for its id, checked on the page's own hotel id, then kept.
// Read by Booking's data attributes (data-block-id, data-hotel-rounded-price, data-strikethrough-value, data-deals) —
// the same in every language.
(function () {
  if (window.__hpPub) return;
  const EXT = typeof chrome !== 'undefined' && !!chrome.runtime?.id;
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const api = (path, body) => EXT ? chrome.runtime.sendMessage({ type: 'api', path, body }) : Promise.resolve({ success: false });
  const num = (s) => { const v = String(s == null ? '' : s).replace(/[^\d.]/g, ''); return v ? Math.round(parseFloat(v)) : null; };
  const next = (d) => new Date(Date.parse(d + 'T00:00:00Z') + 864e5).toISOString().slice(0, 10);
  const nightsOf = (job) => { const o = []; for (let d = job.from; d && d <= job.to && o.length < 31; d = next(d)) o.push(d); return o; };
  function pubUrl(job, d, path) {
    const q = `checkin=${d}&checkout=${next(d)}&group_adults=2&no_rooms=1&group_children=0&selected_currency=VND&lang=en-us`;
    const p = path || job.pub_path;
    return p ? `https://www.booking.com${p}?${q}`
      : `https://www.booking.com/searchresults.html?dest_id=${encodeURIComponent(job.hotel_id)}&dest_type=hotel&${q}`;
  }
  const json = (el, attr) => { try { return JSON.parse((el && el.getAttribute(attr)) || '[]') || []; } catch (e) { return []; } };
  const text = (el) => (el ? (el.textContent || '').replace(/\s+/g, ' ').trim() : '');
  // the page's hotel id: its hidden form field, else the room ids (= hotel id + 2 digits)
  function pageHotel() {
    const i = document.querySelector('input[name="hotel_id"]');
    if (i && /^\d+$/.test(i.value)) return i.value;
    const r = document.querySelector('[data-room-id]');
    const v = r ? String(r.getAttribute('data-room-id') || '') : '';
    return /^\d{6,}$/.test(v) ? v.slice(0, -2) : '';
  }
  // the room table → [{room_id, name, left, rates: [{plan, now, was, off, deals, nonref, free, pay_at, occ, member}]}]
  function readPub(root) {
    const doc = root || document, rooms = {}, order = [];
    for (const tr of doc.querySelectorAll('tr[data-block-id]')) {
      const parts = String(tr.getAttribute('data-block-id') || '').split('_');
      const rid = /^\d+$/.test(parts[0]) ? parts[0] : '';
      if (!rid) continue;
      if (!rooms[rid]) { rooms[rid] = { room_id: rid, name: '', left: null, rates: [] }; order.push(rid); }
      const R = rooms[rid];
      const link = tr.querySelector('.hprt-roomtype-link, [id^="room_type_id_"]');
      if (link && !R.name) R.name = text(link);
      const lx = tr.querySelector('.only_x_left, .top_scarcity');
      if (lx && R.left == null) { const m = text(lx).match(/\d+/); if (m) R.left = +m[0]; }
      const now = num(tr.getAttribute('data-hotel-rounded-price')) ||
        num(text(tr.querySelector('.bui-price-display__value, .prco-valign-middle-helper')));
      if (!now) continue;
      const st = tr.querySelector('[data-strikethrough-value]');
      const was = st ? num(st.getAttribute('data-strikethrough-value')) : null;
      const box = tr.querySelector('[data-deals]');
      const deals = json(box, 'data-deals').map((d) => ({ t: d.b_type || '', n: d.b_copy || '', v: num(d.b_raw_value_user_currency_rounded ?? d.b_raw_value_user_currency) }))
        .filter((d) => d.n);
      const other = json(box, 'data-deals-other').map((d) => String(d.b_copy || ''));
      const offTxt = other.find((x) => /\d+\s*%/.test(x)) || '';
      const off = offTxt ? +offTxt.match(/(\d+)\s*%/)[1] : (was && was > now ? Math.round((1 - now / was) * 100) : null);
      const cond = tr.querySelector('.hprt-table-cell-conditions');
      const c = text(cond).toLowerCase();
      const plan = text(cond && cond.querySelector('.hprt-rate-title, .hprt-rate-title__button'));
      R.rates.push({
        plan, now, was: was && was > now ? was : null, off, deals,
        nonref: /non-?refundable|không hoàn tiền|khong hoan tien/.test(c),
        free: /free cancellation|miễn phí hủy|hủy miễn phí|huy mien phi|mien phi huy/.test(c),
        pay_at: /no prepayment|pay at the property|không cần thanh toán trước|thanh toán tại chỗ nghỉ/.test(c),
        occ: num(parts[2]) || null,
        member: !!tr.querySelector('.prd-genius-preview-rate-inline'),
      });
    }
    return order.map((k) => rooms[k]).filter((r) => r.rates.length);
  }
  const noRoom = (root) => !!(root || document).querySelector('#no_availability_msg, .no_availability_msg');
  async function tablePage(ms) {                 // the room table / "no availability" / nothing (challenge, other page)
    const end = Date.now() + ms;
    while (Date.now() < end) {
      if (document.querySelector('tr[data-block-id]') || noRoom()) { await wait(400); return true; }
      await wait(500);
    }
    return false;
  }
  async function pubJob() {
    if (!EXT) return;
    let job = null;
    try { job = await chrome.runtime.sendMessage({ type: 'cal-job' }); } catch (e) {}
    if (!job || job.kind !== 'pub') return;
    window.__hpPub = true;
    const key = 'hp_pub_' + job.job, nights = nightsOf(job);
    let st = {};
    try { st = JSON.parse(sessionStorage.getItem(key) || '{}'); } catch (e) {}
    st.i = st.i || 0;
    const save = () => { try { sessionStorage.setItem(key, JSON.stringify(st)); } catch (e) {} };
    const done = async (ok, why) => {
      await Promise.race([api('/api/ext/bkcal_done', { job: job.job, ok, why, final: true, checked: st.read || 0 }).catch(() => {}), wait(8000)]);
      try { sessionStorage.removeItem(key); } catch (e) {}
      chrome.runtime.sendMessage({ type: 'cal-done' }).catch(() => {});
    };
    const go = (url) => { st.nav = (st.nav || 0) + 1; save(); location.href = url; };
    if (!nights.length) return done(false, 'không có đêm nào để đọc');
    if ((st.nav || 0) > nights.length + 6) return done(!!st.read, st.read ? `đọc được ${st.read}/${nights.length} đêm (Booking mở chậm)` : 'Booking không mở được trang chỗ nghỉ');
    if (/\/searchresults/.test(location.pathname)) {         // find the property's own page (once; kept on the server)
      const end = Date.now() + 20000;
      let a = null;
      while (Date.now() < end && !a) { a = document.querySelector('[data-testid="property-card"] a[data-testid="title-link"], a[data-testid="title-link"]'); if (!a) await wait(600); }
      const p = a ? new URL(a.href, location.href).pathname : '';
      if (!/^\/hotel\/[a-z]{2}\/[\w.-]+\.html$/.test(p)) return done(false, 'không tìm thấy trang chỗ nghỉ trên Booking');
      st.path = p; save();
      return go(pubUrl(job, nights[st.i], p));
    }
    if (!/^\/hotel\//.test(location.pathname)) return;
    const d = nights[st.i];
    if (new URL(location.href).searchParams.get('checkin') !== d) return go(pubUrl(job, d, location.pathname));
    if (!(await tablePage(25000))) {
      st.miss = (st.miss || 0) + 1; save();
      if (st.miss <= 1) return go(pubUrl(job, d, location.pathname));    // a slow / challenged page: once more
    } else {
      const hid = pageHotel();
      if (hid && hid !== String(job.hotel_id)) return done(false, 'trang Booking mở ra là chỗ nghỉ khác — chưa đọc giá');
      const rooms = readPub(), none = !rooms.length && noRoom();
      if (rooms.length || none) {
        st.read = (st.read || 0) + 1;
        await api('/api/ext/bkcal_pub', { job: job.job, hotel_id: job.hotel_id, day: d, path: location.pathname, none, rooms,
          note: `đã đọc ${st.read}/${nights.length} đêm` }).catch(() => {});
      }
    }
    st.i += 1; st.miss = 0; save();
    if (st.i >= nights.length) return done(!!st.read, st.read ? `đọc giá khách thấy ${st.read}/${nights.length} đêm` : 'không đọc được bảng giá trên trang Booking');
    await wait(1200 + Math.random() * 1600);              // a person's pace between two nights
    go(pubUrl(job, nights[st.i], location.pathname));
  }
  window.__hpPubRead = { readPub, pageHotel, noRoom, pubUrl, nightsOf };
  if (EXT && /(^|\.)booking\.com$/.test(location.hostname)) setTimeout(() => { pubJob().catch(() => {}); }, 1500);
})();
