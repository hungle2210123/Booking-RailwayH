// 💲 Giảm giá khách này (1.94, owner Dec 30 2026: "những khách tôi đã giảm giá phòng … bấm tay 3 bước rất lâu … một cái nút để
// tôi bấm những khách nào mà tôi giảm giá thôi"; he types the NEW price).
// One button under Booking's own "Change reservation dates & prices" on ONE reservation page. Only the owner's click starts it:
// never in a run, never several guests, never scheduled. It walks Booking's own window: open → check availability → price → next →
// save, dates untouched. Every step is checked first (one unit, same dates, the price in the box = the price on the page); anything
// unexpected BEFORE the last button → Cancel, Booking unchanged. The last screen is not recognised → it stays open for the owner.
// After saving the page is loaded again and the price READ back → /api/ext/price_done.
// 1.95.3 (owner Dec 31: 'không cần phải check với app, đây là một cái phần mà tôi muốn làm riêng'): nothing is asked of the app and no
// rule from it blocks a price; he decides it. Only Booking's own window is checked (one unit, dates, price in the box).
(function () {
  if (window.__hpPrice) return;
  const EXT = typeof chrome !== 'undefined' && !!chrome.runtime?.id;
  const fold = (t) => String(t || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/đ/g, 'd').replace(/Đ/g, 'D').toLowerCase().replace(/\s+/g, ' ').trim();
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const shown = (e) => { if (!e || !e.getClientRects().length) return false; const s = getComputedStyle(e); return s.visibility !== 'hidden' && s.display !== 'none'; };
  const fmt = (n) => Math.round(n).toLocaleString('vi-VN') + 'đ';
  // "VND 512,640" · "512.640 ₫" · "512640.00" → 512640
  const money = (t) => { const m = String(t || '').match(/\d[\d.,]*/); return m ? +m[0].replace(/[.,]\d{1,2}$/, '').replace(/\D/g, '') || 0 : 0; };
  const api = async (path, body) => { try { return EXT ? await chrome.runtime.sendMessage({ type: 'api', path, body }) : { success: false }; } catch (e) { return { success: false, error: 'Bấm F5 tải lại trang rồi thử lại.' }; } };
  // 1.96: keep this tab working while the owner is in another one (background.js priceAwake); the result is also in the tab's title
  const awake = async (on) => { try { return !!(EXT && (await chrome.runtime.sendMessage({ type: 'price-awake', on }))?.ok); } catch (e) { return false; } };
  const title = (t) => { document.title = t + ' · ' + document.title.replace(/^(⏳|✅|⚠️)[^·]*· /u, ''); };
  const resId = () => { const q = new URL(location.href).searchParams; return (q.get('res_id') || q.get('reservation_id') || '').replace(/\D/g, ''); };
  const btns = (root) => [...root.querySelectorAll('button, a, [role="button"], input[type="submit"]')].filter(shown);
  const lbl = (e) => fold(e.textContent || e.value || e.getAttribute('aria-label'));
  const OPEN = /^(change|edit|modify|thay doi|doi|sua|chinh sua)\b.*\b(dates?|ngay)\b.*\b(prices?|rates?|gia)\b/;
  const CHECK = /^(check availability|kiem tra)\b/;
  const NEXT = /^(next|continue|tiep theo|tiep tuc|tiep)$/;
  const SAVE = /^(save|save changes|confirm|confirm changes|apply|apply changes|submit|change price|change prices|update|luu|luu thay doi|xac nhan|xac nhan thay doi|ap dung|cap nhat|thay doi gia)$/;
  const CANCEL = /^(cancel|huy|huy bo|bo qua)$/;
  const openBtn = () => btns(document).find((b) => { const t = lbl(b); return t.length < 70 && OPEN.test(t) && !dlgOf(b); });
  function dlgOf(e) { return e.closest('[role="dialog"], [aria-modal="true"], .bui-modal'); }
  function dialog() {
    const d = [...document.querySelectorAll('[role="dialog"], [aria-modal="true"], .bui-modal')].filter(shown).filter((x) => btns(x).some((b) => CANCEL.test(lbl(b))));
    if (d.length) return d[d.length - 1];
    // no dialog role on the window: climb from its Cancel button to the box that also has the title
    for (const c of btns(document).filter((b) => CANCEL.test(lbl(b)))) {
      for (let p = c.parentElement, i = 0; p && p !== document.body && i < 12; p = p.parentElement, i++) {
        if ([...p.querySelectorAll('h1,h2,h3,h4,header,div,span')].some((h) => h.childElementCount === 0 && OPEN.test(fold(h.textContent)))) return p;
      }
    }
    return null;
  }
  // the total of the reservation: the VND amount right after the label "Total price" / "Tổng giá"
  function pagePrice() {
    const L = [...document.querySelectorAll('body *')].filter((e) => e.childElementCount === 0 && !dlgOf(e) && (e.textContent || '').trim());
    const i = L.findIndex((e) => /^(total price|tong gia|tong so tien|tong tien|gia tong cong)\b/.test(fold(e.textContent)) && fold(e.textContent).length < 40);
    if (i < 0) return 0;
    const t = L.slice(i, i + 4).map((e) => e.textContent).join(' ');
    return /vnd|₫|đ/i.test(t) ? money(t.replace(/^[^\d]*/, '')) : 0;
  }
  function setVal(el, v) {
    el.focus();
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, v);
    el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new Event('change', { bubbles: true }));
    el.blur();
  }
  async function until(f, ms) { for (let t = 0; t <= ms; t += 300) { const x = f(); if (x) return x; await wait(300); } return null; }
  const off = (b) => b.disabled || b.getAttribute('aria-disabled') === 'true';
  const priceBox = (d) => [...d.querySelectorAll('input')].filter((i) => shown(i) && !/checkbox|radio|hidden|date/.test(i.type) && /^\d[\d.,]*$/.test(i.value.trim()) && money(i.value) >= 1000);

  // → {ok: true, saved: true} · {ok: false, why, open: true = the last window is left for the owner}
  async function change(old, neu, say) {
    const stop = (why) => { const d = dialog(), c = d && btns(d).find((b) => CANCEL.test(lbl(b))); if (c) c.click(); return { ok: false, why }; };
    const o = openBtn();
    if (!o) return { ok: false, why: 'Không thấy nút đổi ngày và giá của Booking trên trang này.' };
    unmark(); say('1/3 Mở khung đổi giá…'); o.click();
    let d = await until(dialog, 12000);
    if (!d) return { ok: false, why: 'Booking không mở khung đổi giá.' };
    let box = priceBox(d);
    if (!box.length) {                                             // step 1: the unit + its dates (left as they are)
      const units = [...d.querySelectorAll('input[type="checkbox"]')];
      if (units.length > 1) return stop('Đơn này có nhiều phòng, Booking sẽ chia đều giá. Đơn này cần sửa tay.');
      if (units.length && !units[0].checked) return stop('Phòng trong khung chưa được chọn.');
      const b = await until(() => { const x = dialog(), y = x && btns(x).find((e) => CHECK.test(lbl(e))); return y && !off(y) && y; }, 6000);
      if (!b) return stop('Không thấy nút kiểm tra phòng trống.');
      say('2/3 Kiểm tra phòng…'); b.click();
      box = await until(() => { const x = dialog(), y = x ? priceBox(x) : []; return y.length && y; }, 20000) || [];
      d = dialog();
    }
    if (!d || box.length !== 1) return stop('Không thấy đúng một ô giá trong khung của Booking.');
    if (Math.abs(money(box[0].value) - old) > 1) return stop(`Giá trong khung (${fmt(money(box[0].value))}) khác giá trên trang (${fmt(old)}).`);
    const days = new Set([...d.querySelectorAll('*')].filter((e) => e.childElementCount === 0 && (e.textContent.match(/\b20\d\d\b/g) || []).length === 2).map((e) => fold(e.textContent)));
    if (days.size > 1) return stop('Ngày ở trong khung bị đổi.');
    say('3/3 Điền giá mới…'); setVal(box[0], String(neu)); await wait(500);
    if (money((priceBox(d)[0] || {}).value) !== neu) return stop('Ô giá không nhận số mới.');
    const n = await until(() => { const x = dialog(), y = x && btns(x).find((e) => NEXT.test(lbl(e)) || SAVE.test(lbl(e))); return y && !off(y) && y; }, 8000);
    if (!n) return stop('Nút tiếp theo của Booking không bấm được.');
    const last = SAVE.test(lbl(n));
    if (last) mark(old, neu);
    n.click();
    if (last) return { ok: true };
    // the last window: must show the new price and have ONE known save button
    const s = await until(() => { const x = dialog(); if (!x || priceBox(x).length) return null; const L = btns(x).filter((e) => SAVE.test(lbl(e)) && !off(e));
      const seen = (x.textContent.match(/\d[\d.,]*/g) || []).some((t) => money(t) === neu); return L.length === 1 && seen && L[0]; }, 12000);
    if (!s) {
      const x = dialog(); mark(old, neu);
      return { ok: false, open: !!x, why: x ? 'Bước cuối của Booking em chưa nhận ra. Khung vẫn mở, anh/chị xem giá rồi bấm nút cuối.' : 'Khung của Booking tự đóng, đang xem lại giá…', dlg: x ? btns(x).map(lbl).join(' | ') + ' ## ' + x.textContent.replace(/\s+/g, ' ').slice(0, 1200) : '' };
    }
    say('Đang lưu…'); mark(old, neu); s.click();
    return { ok: true };
  }
  // what is being changed, kept over the page reload that checks it
  const KEY = 'hpPrice';
  const mark = (old, neu, more) => { try { sessionStorage.setItem(KEY, JSON.stringify({ bid: resId(), old, neu, t: Date.now(), ...more })); } catch (e) { /* private window */ } };
  const marked = () => { try { const m = JSON.parse(sessionStorage.getItem(KEY) || 'null'); return m && m.bid === resId() && Date.now() - m.t < 10 * 60000 ? m : null; } catch (e) { return null; } };
  const unmark = () => { try { sessionStorage.removeItem(KEY); } catch (e) { /* same */ } };

  const FIRST = 100000;                                            // 1.95.4 (owner Dec 31): filled in, selected → typing replaces it
  function why(old, neu) {
    if (!(neu > 0)) return 'Gõ giá mới khách trả.';
    if (neu < 1000) return 'Giá mới quá nhỏ, gõ đủ số, ví dụ 400.000.';
    if (neu >= old) return 'Giá mới phải thấp hơn giá Booking.';
    return '';
  }

  let host = null, busy = false;
  function draw() {
    const o = openBtn(), bid = resId();
    if (!bid || !o) { if (host && !busy) { host.remove(); host = null; } return; }
    if (host && host.isConnected && host.dataset.bid === bid) return;
    if (host) host.remove();
    host = document.createElement('div'); host.id = 'hp-price'; host.dataset.bid = bid; host.style.cssText = 'display:block;margin:10px 0';
    const r = host.attachShadow({ mode: 'open' });                 // shadow: our words never reach the page readers of content.js
    r.innerHTML = `<style>*{box-sizing:border-box;font-family:system-ui,"Segoe UI",sans-serif}button{width:100%;min-height:42px;border-radius:8px;border:0;background:#0f172a;color:#fff;font-size:14px;font-weight:800;cursor:pointer}
      button:disabled{opacity:.45;cursor:default}.p{border:1.5px solid #cbd5e1;border-radius:10px;padding:12px;background:#fff;color:#0f172a;font-size:14px;line-height:1.5}.l{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px}
      input{width:130px;padding:8px;border:1.5px solid #94a3b8;border-radius:8px;font-size:15px;font-weight:700;text-align:right}.m{margin-top:8px;font-size:13px;font-weight:600}.e{color:#b91c1c}.g{color:#15803d}[hidden]{display:none}</style>
      <button id="a" type="button">💲 Giảm giá khách này</button>
      <div class="p" id="p" hidden><div class="l"><span>Giá Booking</span><b id="o"></b></div><div class="l"><label for="c">Giá mới khách trả</label><input id="c" inputmode="numeric" autocomplete="off"></div><button id="go" type="button"></button></div><div class="m" id="m" role="status"></div>`;
    o.insertAdjacentElement('afterend', host);
    const $ = (i) => r.getElementById(i), msg = (t, c) => { $('m').className = 'm ' + (c || ''); $('m').textContent = t || ''; };
    const val = () => +$('c').value.replace(/\D/g, '') || 0;
    let old = 0;
    const paint = () => { const w = why(old, val()); $('o').textContent = fmt(old);
      $('go').textContent = w ? 'Đổi giá' : `Đổi thành ${fmt(val())}`; $('go').disabled = !!w || busy; msg(w, 'e'); };
    $('c').oninput = () => { const n = val(); $('c').value = n ? n.toLocaleString('vi-VN') : ''; paint(); };
    // 1.96.1 (owner Jan 2): Enter in the box = the button (a held key counts once, a locked button stays locked)
    $('c').onkeydown = (e) => { if (e.key !== 'Enter') return; e.preventDefault(); e.stopPropagation(); if (!e.repeat && !e.isComposing) $('go').click(); };
    $('a').onclick = () => {
      old = pagePrice();
      if (!old) { msg('Không đọc được giá VND trên trang này.', 'e'); return; }
      $('a').hidden = true; $('p').hidden = false; $('c').value = old > FIRST ? FIRST.toLocaleString('vi-VN') : ''; paint(); $('c').focus(); $('c').select();
    };
    $('go').onclick = async () => {
      if (busy || why(old, val())) return;
      const neu = val();
      busy = true; $('go').disabled = true; $('c').disabled = true;
      const free = await awake(true) ? ' Sang tab khác được.' : ' Giữ tab này mở.';
      title('⏳ Đổi giá');
      let R;
      try { R = await change(old, neu, (t) => msg('⏳ ' + t + free)); } catch (e) { R = { ok: false, why: 'Lỗi: ' + e.message }; }
      busy = false;
      if (R.ok || (!R.open && marked())) { 
        msg('⏳ Đã bấm lưu, đang chờ Booking…' + free);
        // what Booking's window says while it saves (a refusal stays there) is kept for the report; no reload in the middle of a save
        let said = '';
        await until(() => { const x = dialog(); if (x) said = x.textContent.replace(/\s+/g, ' ').trim().slice(0, 600); return !x; }, 30000);
        if (marked()) mark(old, neu, { said: dialog() ? said : '' });
        await wait(4000); api_reload(); return;
      }
      awake(false); title('⚠️ Chưa đổi giá');
      $('c').disabled = false; $('go').disabled = false; msg('⚠️ ' + R.why, 'e');
      api('/api/ext/price_done', { booking_id: bid, old, new: neu, ok: false, why: R.why, dlg: R.dlg || '' });
    };
    const m = marked();                                            // the page after saving: is the new price really there?
    if (m) until(pagePrice, 8000).then(async (now) => {
      if (!now) return;                                            // not readable yet: stays marked, checked on the next load
      if (Math.abs(now - m.neu) > 1 && !m.again) {                 // Booking may show the old price for a moment: look once more
        msg('⏳ Booking chưa hiện giá mới, đang xem lại…'); title('⏳ Đổi giá'); await wait(6000); mark(m.old, m.neu, { said: m.said, again: 1 }); api_reload(); return;
      }
      unmark(); awake(false);
      title(Math.abs(now - m.neu) > 1 ? '⚠️ Chưa đổi giá' : '✅ ' + fmt(m.neu));
      if (Math.abs(now - m.neu) > 1) { msg(`⚠️ Giá trên Booking vẫn là ${fmt(now)}, chưa đổi thành ${fmt(m.neu)}.` + (m.said ? ` Khung của Booking ghi: ${m.said.slice(0, 200)}` : ''), 'e'); api('/api/ext/price_done', { booking_id: bid, old: m.old, new: m.neu, ok: false, why: 'Tải lại trang, giá chưa đổi', dlg: m.said || '' }); return; }
      const j = await api('/api/ext/price_done', { booking_id: bid, old: m.old, new: m.neu, ok: true });
      msg(`✅ Đã đổi từ ${fmt(m.old)} thành ${fmt(m.neu)}.` + (j && j.success ? '' : ' App chưa ghi được giá mới.'), 'g');
    });
  }
  let api_reload = () => location.reload();
  window.__hpPrice = { money, pagePrice, change, why, draw, dialog, openBtn, onReload: (f) => { api_reload = f; } };
  setInterval(draw, 1500); draw();
})();
