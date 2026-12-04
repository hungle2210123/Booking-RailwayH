/* 📥 Lấy khách ngày mai (owner, Dec 4: "riêng một cái nút để lấy riêng khách ngày mai, chỉ lấy một ngày") — its own button on
 * /moi and /may-tinh. Tap → /api/moi/mai → the computer's Chrome extension reads Booking for tomorrow only.
 * Mai.btn(cls, style) = the button's HTML · Mai.onDone = reload the page's data when the guests are in. */
(() => {
  let J = null, timer = 0, ended = '';
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const tmr = () => { const d = new Date(Date.now() + 7 * 36e5 + 864e5); return d.getUTCDate() + '/' + (d.getUTCMonth() + 1); };
  const busy = () => !!J && J.accs.some((a) => a.st !== 'done') && J.age < 25;
  function label() {
    const idle = `📥 Lấy khách ngày mai (${tmr()})`;
    if (J && J.err) return '⚠️ Chưa gửi được, bấm lại';
    if (!J || !J.day || J.age > 25) return idle;
    const one = (a) => `${esc(a.name)}: ${a.st === 'wait' ? 'chờ máy tính' : a.st === 'run' ? 'đang đọc…' : a.rows + ' khách' + (a.new ? ` (${a.new} mới)` : '') + (a.st === 'done' ? ' ✓' : ', đang lấy SĐT')}`;
    const late = J.age > 5 && J.accs.some((a) => a.st === 'wait');
    return `<span>${busy() ? '⏳' : '✅'} Khách ngày mai<small style="display:block;font-size:12px;font-weight:600;margin-top:2px">${J.accs.map(one).join(' · ')}`
      + `${late ? '<br>Máy tính chưa nhận: đang tắt, hoặc Booking đã đăng xuất' : ''}</small></span>`;
  }
  const paint = () => document.querySelectorAll('[data-mai]').forEach((b) => { b.innerHTML = label(); });
  async function ask(method) {
    try { J = await (await fetch('/api/moi/mai', { method, cache: 'no-store' })).json(); if (!J.success) J = { err: 1, accs: [] }; }
    catch (e) { if (method === 'POST') J = { err: 1, accs: [] }; }
    paint();
    clearTimeout(timer);
    if (busy()) timer = setTimeout(() => ask('GET'), 10000);
    const k = J && !J.err ? J.accs.map((a) => a.st === 'wait' || a.st === 'run' ? '' : a.st).join() : '';   // a step further → fresh data
    if (k !== ended && /[a-z]/.test(k) && window.Mai.onDone) window.Mai.onDone();
    ended = k;
  }
  window.Mai = {
    onDone: null,
    go() { if (busy() && J.age < 5) return; ended = ''; ask('POST'); },
    btn: (cls, style) => `<button type="button" data-mai class="${cls || ''}" style="${style || ''}" onclick="Mai.go()">${label()}</button>`,
  };
})();
