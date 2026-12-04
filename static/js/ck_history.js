/* 💳 Lịch sử chuyển khoản (owner, Dec 3: "một phần chỉ xem lịch sử chuyển khoản thôi") — the 3rd view of the deposit book on
 * /moi and /chi-tieu: ONLY the guests paid into Thảo Lê's account, every month, filter per pot, tap a month = its guests.
 * CkHist.mount(element, url) — url = /api/moi/deposits?ck=1 (or the shared page's /api/chi/nop?ck=1&t=…).
 * 💵 ?nop=1 = the same view with ONLY the money handed in, no transfers (owner, Dec 4: "để xem mỗi số tiền nộp thôi"). */
(() => {
  const S = { rows: null, nop: false, pot: '', open: null, el: null, url: '', err: false };
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const money = (n) => Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, '.') + 'đ';
  const POT = { tn: ['Thọ Nhuộm', '#2563EB'], chung: ['3 căn chung', '#8B5CF6'] };
  const sum = (L) => L.reduce((t, r) => t + r.amount, 0);
  const dot = (p) => `<i style="display:inline-block;flex:none;width:9px;height:9px;border-radius:3px;background:${POT[p][1]}"></i>`;
  const WIDE = matchMedia('(min-width:1000px)');      // computer: months on the left, the open month's guests on the right
  WIDE.addEventListener('change', () => draw());
  const row = (r) => `<div style="display:flex;align-items:center;gap:10px;padding:10px 12px;border-top:1px solid #F1F3F6;min-width:0">
            <span style="width:40px;font-size:13px;color:#475569;font-variant-numeric:tabular-nums">${r.day.slice(8)}/${r.day.slice(5, 7)}</span>${dot(r.pot)}
            <span style="flex:1;min-width:0"><b style="display:block;font-size:14px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(r.guest)}</b><small style="font-size:12px;color:#64748B">${esc(r.place)}</small></span>
            <b style="font-size:14px;font-variant-numeric:tabular-nums">${money(r.amount)}</b></div>`;
  function draw() {
    const el = S.el; if (!el || !el.isConnected) return;
    if (!S.rows) { el.innerHTML = `<div style="padding:30px 0;text-align:center;color:#64748B;font-weight:700">${S.err ? 'Chưa tải được — bấm lại nút ' + (S.nop ? 'Nộp tiền.' : 'Chuyển khoản.') : 'Đang tải…'}</div>`; return; }
    const L = S.pot ? S.rows.filter((r) => r.pot === S.pot) : S.rows, months = [...new Set(L.map((r) => r.day.slice(0, 7)))];
    if (S.open === null) S.open = months[0] || '';
    const first = months[months.length - 1] || '';
    const chip = (k, lbl) => `<button onclick="CkHist.pot('${k}')" style="display:flex;align-items:center;justify-content:center;gap:6px;flex:1;min-height:44px;padding:0 6px;border-radius:12px;font:inherit;font-size:13px;font-weight:700;white-space:nowrap;cursor:pointer;border:1px solid ${S.pot === k ? '#0E1525' : '#DDE1E7'};background:${S.pot === k ? '#0E1525' : '#fff'};color:${S.pot === k ? '#fff' : '#0E1525'}">${k ? dot(k) : ''}${lbl}</button>`;
    const U = S.nop ? 'lần' : 'khách', W = WIDE.matches, O = L.filter((r) => S.open && r.day.startsWith(S.open));
    el.innerHTML = `<div style="margin-top:12px;color:#0E1525;${W ? 'display:grid;grid-template-columns:400px minmax(0,1fr);gap:16px;align-items:start' : ''}"><div>
      <div style="background:#0E1525;color:#fff;border-radius:18px;padding:16px"><div style="font-size:12.5px;font-weight:600;color:#A7B0C0">${S.nop ? 'Tiền đã nộp' : 'Khách chuyển khoản'}${S.pot ? ' · ' + POT[S.pot][0] : ''} · ${S.nop ? 'không tính chuyển khoản' : 'Thảo Lê nhận'}</div>
        <div style="font-size:28px;font-weight:800;letter-spacing:-.02em;margin-top:2px;font-variant-numeric:tabular-nums">${money(sum(L))}</div>
        <div style="font-size:12.5px;color:#A7B0C0;margin-top:2px">${L.length} ${U}${first ? ` · từ tháng ${+first.slice(5)}/${first.slice(0, 4)}` : ''} · theo ngày ${S.nop ? 'nộp' : 'nhận phòng'}</div></div>
      <div style="display:flex;gap:6px;margin:10px 0">${chip('', 'Tất cả')}${chip('tn', POT.tn[0])}${chip('chung', POT.chung[0])}</div>
      <div style="background:#fff;border:1px solid #E7E9EE;border-radius:16px;overflow:hidden">${months.map((m, i) => {
        const M = L.filter((r) => r.day.startsWith(m)), on = S.open === m;
        return `<button onclick="CkHist.open('${m}')" aria-expanded="${on}" style="display:flex;align-items:center;gap:10px;width:100%;min-height:56px;padding:10px 12px;border:0;${i ? 'border-top:1px solid #E7E9EE;' : ''}background:${on ? '#F1F4F8' : '#fff'};text-align:left;font:inherit;color:inherit;cursor:pointer">
          <span style="flex:1"><b style="display:block;font-size:15px">Tháng ${+m.slice(5)}/${m.slice(0, 4)}</b><small style="font-size:12px;color:#64748B">${M.length} ${U}</small></span>
          <b style="font-size:15px;font-variant-numeric:tabular-nums">${money(sum(M))}</b><span style="width:14px;color:#64748B;font-size:12px">${W ? '›' : on ? '▲' : '▼'}</span></button>`
          + (on && !W ? M.map(row).join('') : '');
      }).join('') || `<div style="padding:24px;text-align:center;color:#64748B">${S.nop ? 'Chưa có lần nộp nào.' : 'Chưa có khách chuyển khoản.'}</div>`}</div></div>
      ${W ? `<div style="background:#fff;border:1px solid #E7E9EE;border-radius:16px;overflow:hidden">${O.length ? `<div style="display:flex;justify-content:space-between;padding:14px 12px;background:#F1F4F8;font-size:15px;font-weight:800"><span>Tháng ${+S.open.slice(5)}/${S.open.slice(0, 4)} · ${O.length} ${U}</span><span>${money(sum(O))}</span></div>
        <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr));column-gap:16px">${O.map(row).join('')}</div>` : `<div style="padding:24px;text-align:center;color:#64748B">Chọn một tháng để xem từng ${U}.</div>`}</div>` : ''}</div>`;
  }
  window.CkHist = {
    mount(el, url) {          // draws what is known at once, then the fresh list
      if (S.url !== url) Object.assign(S, { rows: null, open: null, pot: '', nop: url.includes('nop=1') });
      S.el = el; S.url = url; S.err = false; draw();
      fetch(url, { cache: 'no-store' }).then((r) => r.json()).then((j) => { if (S.url !== url) return; if (j.success) S.rows = j.ck_rows; else S.err = true; draw(); }).catch(() => { if (S.url === url) { S.err = true; draw(); } });
    },
    pot(k) { S.pot = k; S.open = null; draw(); },
    open(m) { S.open = S.open === m ? '' : m; draw(); },
  };
})();
