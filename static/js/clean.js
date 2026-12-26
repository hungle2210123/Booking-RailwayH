/* 🧹 Xóa sạch cookie Booking from the phone (owner Dec 26: "không có cách nào bấm trên điện thoại à? Bấm trên app").
 * Clean.open() = a sheet with one row per Booking account (= Chrome profile of the PC at home). Two taps → /api/moi/clean →
 * the extension of that profile clears everything, all time, and opens Booking again (Tampermonkey signs in). */
(() => {
  let ov = null, L = [], timer = 0, err = '', armed = '', armT = 0;
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const ST = { wait: ['⏳ Chờ máy tính nhận (khoảng 30 giây)…', '#92400E'], taken: ['⏳ Máy tính đang xóa…', '#92400E'],
    done: ['⏳ Đã xóa sạch, đang đăng nhập lại. Bot Zalo hỏi mã SMS thì trả lời bot.', '#92400E'], in: ['✅ Đã xóa sạch và đăng nhập lại xong', '#15803D'],
    slow: ['⚠️ Đã xóa sạch nhưng chưa đăng nhập lại được. Xem tin Zalo, hoặc mở máy tính.', '#B91C1C'] };
  function row(a) {
    const run = ['wait', 'taken', 'done'].includes(a.st), on = armed === a.pid;
    const s = a.st === 'fail' ? ['❌ Chưa xóa được: ' + a.err, '#B91C1C'] : ST[a.st];
    return `<div style="border:1px solid #E4E7ED;border-radius:14px;padding:12px;margin-top:10px">
      <div style="font-size:16px;font-weight:800">${esc(a.name)}</div>
      <div style="font-size:12.5px;color:${a.online ? '#15803D' : '#B91C1C'};margin-top:2px">${a.online ? '● Máy tính đang mở' : '○ Máy tính tắt hoặc Chrome này đang đóng (thấy lần cuối ' + esc(a.seen) + ')'}</div>
      ${s ? `<div style="font-size:13px;font-weight:700;color:${s[1]};margin-top:8px;line-height:1.45">${esc(s[0])}${a.at ? ' · ' + esc(a.at) : ''}</div>` : ''}
      <button type="button" data-pid="${esc(a.pid)}" ${run || !a.online ? 'disabled' : ''} style="width:100%;min-height:50px;margin-top:10px;border-radius:12px;border:0;background:${on ? '#7F1D1D' : '#B91C1C'};color:#fff;font:inherit;font-size:15px;font-weight:800;cursor:pointer;${run || !a.online ? 'opacity:.45' : ''}">${on ? '⚠️ Bấm lần nữa để xóa' : '🧹 Xóa sạch cookie'}</button></div>`;
  }
  function paint() {
    if (!ov) return;
    ov.firstElementChild.innerHTML = `<div style="display:flex;align-items:center;gap:10px"><div style="flex:1;font-size:20px;font-weight:800">🧹 Booking bị lỗi</div>
      <button type="button" data-x aria-label="Đóng" style="width:44px;height:44px;border-radius:12px;border:1px solid #E2E5EB;background:#fff;color:#0E1525;font-size:18px;font-weight:800">✕</button></div>
      <div style="font-size:13px;color:#475569;line-height:1.5;margin-top:4px">Dùng khi Booking trên máy tính cứ bị đăng xuất, không lấy được số. Máy tự xóa cookie mọi lúc rồi đăng nhập lại. Các web khác trong Chrome đó (Gmail…) cũng bị đăng xuất.</div>
      ${err ? `<div style="font-size:13px;font-weight:700;color:#B91C1C;margin-top:10px">${esc(err)}</div>` : ''}
      ${L.map(row).join('') || (err ? '' : '<div style="font-size:13px;color:#64748B;margin-top:12px">Chưa thấy máy tính nào. Mở Chrome trên máy tính, chờ vài phút rồi mở lại bảng này.</div>')}`;
  }
  async function ask(pid) {
    clearTimeout(timer);
    try {
      const j = await (await fetch('/api/moi/clean', pid ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ pid }) } : { cache: 'no-store' })).json();
      if (!j.success) throw 0;
      L = j.list; err = '';
    } catch (e) { err = pid ? 'Chưa gửi được, bấm lại.' : 'Chưa tải được, kiểm tra mạng.'; }
    paint();
    if (ov) timer = setTimeout(ask, 5000);
  }
  function close() { clearTimeout(timer); if (ov) ov.remove(); ov = null; armed = ''; }
  function click(e) {
    if (e.target === ov || e.target.closest('[data-x]')) return close();
    const b = e.target.closest('[data-pid]');
    if (!b || b.disabled) return;
    const pid = b.dataset.pid;
    clearTimeout(armT);
    if (armed !== pid) { armed = pid; armT = setTimeout(() => { armed = ''; paint(); }, 6000); return paint(); }
    armed = '';
    ask(pid);
  }
  window.Clean = {
    open() {
      close();
      ov = document.createElement('div');
      ov.style.cssText = 'position:fixed;inset:0;z-index:99980;background:rgba(14,21,37,.48);display:flex;align-items:flex-end;justify-content:center';
      ov.innerHTML = '<div style="background:#fff;color:#0E1525;width:100%;max-width:600px;max-height:92vh;overflow-y:auto;border-radius:24px 24px 0 0;padding:16px 18px calc(22px + env(safe-area-inset-bottom));box-sizing:border-box"></div>';
      ov.addEventListener('click', click);
      document.body.appendChild(ov);
      L = []; err = ''; paint(); ov.firstElementChild.lastElementChild.textContent = 'Đang xem máy tính…';
      ask();
    },
  };
})();
