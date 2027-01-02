/* 📥 Lấy khách từ Booking (owner Dec 4–5): two buttons — khách HÔM NAY (by hand when the automatic way did not fetch a
 * last-minute booking) and khách NGÀY MAI. Tap → /api/moi/mai {d: 0|1} → the computer's Chrome extension reads Booking for that
 * one day. Orange = the mail of a booking for today arrived but the guest is not in the app.
 * Mai.html(style) = the card · Mai.onDone = reload the page's data when guests are in. */
(() => {
  let J = null, timer = 0, ended = '', err = '', first = true;
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const dm = (n) => { const d = new Date(Date.now() + 7 * 36e5 + n * 864e5); return d.getUTCDate() + '/' + (d.getUTCMonth() + 1); };
  const R = (d) => J && J.reqs && J.reqs[d];
  const live = (r) => !!r && r.age < 25;
  const busy = (r) => live(r) && r.accs.some((a) => a.st !== 'done');
  const one = (a) => `${esc(a.name)}: ${a.st === 'wait' ? 'chờ máy tính' : a.st === 'run' ? 'đang đọc…' : a.rows + ' khách' + (a.new ? ` (${a.new} mới)` : a.rows ? ' (đã có sẵn trong app)' : '') + (a.st === 'done' ? ' ✓' : ', đang lấy SĐT')}`;
  function inner() {
    const btn = (d, t) => `<button type="button" onclick="Mai.go(${d})" ${busy(R(d)) ? 'disabled' : ''} style="min-height:54px;line-height:1.3;padding:6px 8px;border-radius:12px;border:1px solid ${d ? '#D5DAE1' : '#0E1525'};background:${d ? '#fff' : '#0E1525'};color:${d ? '#0E1525' : '#fff'};font:inherit;font-size:14px;font-weight:800;cursor:pointer;${busy(R(d)) ? 'opacity:.55' : ''}">${busy(R(d)) ? '⏳' : '📥'} Lấy khách<br>${t} ${dm(d)}</button>`;
    const line = (d, t) => { const r = R(d); if (!live(r)) return '';
      const late = r.age > 4 && r.accs.some((a) => a.st === 'wait');
      return `<div style="font-size:12.5px;font-weight:600;color:#475569;margin-top:8px;line-height:1.45">${busy(r) ? '⏳' : '✅'} <b>${t}</b> · ${r.accs.map(one).join(' · ')}${late ? '<br><span style="color:#B91C1C">Máy tính chưa nhận: máy tắt / ngủ, hoặc Chrome đang bận việc khác.</span>' : ''}</div>`; };
    const miss = (J && J.missing) || [];
    return `${miss.length ? `<div style="font-size:13px;font-weight:700;color:#92400E;background:#FFFBEB;border:1px solid #FCD34D;border-radius:10px;padding:8px 10px;margin-bottom:8px">${miss.length} đặt phòng hôm nay chưa vào app${miss[0].apt ? ': ' + miss.map((m) => esc(m.apt)).join(', ') : ''}. Bấm "Lấy khách hôm nay".</div>` : ''}
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px">${btn(0, 'hôm nay')}${btn(1, 'ngày mai')}</div>
      ${window.Redo ? `<button type="button" onclick="Redo.open()" style="width:100%;min-height:48px;margin-top:8px;border-radius:12px;border:1px solid #D5DAE1;background:#fff;color:#0E1525;font:inherit;font-size:14px;font-weight:800;cursor:pointer">🔁 Lấy lại đặt phòng (mã / ảnh Zalo)${J && J.redo_n ? ` <span style="display:inline-block;margin-left:4px;background:#DC2626;color:#fff;border-radius:999px;padding:1px 8px;font-size:12.5px">${J.redo_n} chưa có trong app</span>` : ''}</button>` : ''}
      ${window.Clean ? `<button type="button" onclick="Clean.open()" style="width:100%;min-height:48px;margin-top:8px;border-radius:12px;border:1px solid #FCA5A5;background:#fff;color:#B91C1C;font:inherit;font-size:14px;font-weight:800;cursor:pointer">🧹 Booking bị đăng xuất → Xóa cookie</button>` : ''}${line(0, 'Hôm nay')}${line(1, 'Ngày mai')}
      ${err ? `<div style="font-size:12.5px;font-weight:700;color:#B91C1C;margin-top:8px">${err}</div>` : ''}`;
  }
  const paint = () => document.querySelectorAll('[data-mai]').forEach((b) => { b.innerHTML = inner(); });
  async function ask(d) {                       // d = 0 | 1 = tapped · undefined = only how far it is
    const tap = d === 0 || d === 1;
    try {
      const j = await (await fetch('/api/moi/mai', tap ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ d }) } : { cache: 'no-store' })).json();
      if (!j.success) throw 0;
      J = j; err = '';
    } catch (e) { if (tap) err = 'Chưa gửi được, bấm lại.'; }
    paint();
    const run = busy(R(0)) || busy(R(1));
    clearTimeout(timer);
    timer = setTimeout(ask, run ? 10000 : 300000);
    const k = [0, 1].map((x) => live(R(x)) ? R(x).accs.map((a) => a.st === 'list' || a.st === 'done' ? a.st : '').join() : '').join('|');   // a step further → fresh data
    if (ended !== '' && k !== ended && /[a-z]/.test(k) && window.Mai.onDone) window.Mai.onDone();
    ended = k || '-';
  }
  window.Mai = {
    onDone: null,
    go(d) { if (!busy(R(d))) ask(d); },
    html(style) { if (first) { first = false; setTimeout(ask, 1500); } return `<div data-mai style="${style || ''}">${inner()}</div>`; },
  };
})();
