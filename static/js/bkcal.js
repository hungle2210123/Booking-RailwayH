/* 🏷️ Giá & phòng Booking (owner Dec 13 2026: "một nút gọn, đa năng: đổi giá, mở/đóng phòng, chọn loại phòng, phòng trống
 * còn mấy … cho từng căn"). BkCal.button() = the one button (/moi day view, /may-tinh) · BkCal.open() = the sheet:
 * chỗ nghỉ → loại phòng → ngày → what Booking shows now (read from the calendar by the PC) → Mở/Đóng, Phòng trống, Giá →
 * "trước → sau" → confirm (read-back; a big price jump asks twice) → /api/moi/bkcal → the home PC's Chrome extension does
 * it on Booking's "Lịch" page, reads the calendar back and the Zalo bot reports. Jobs below with their state. */
(() => {
  let ov = null, D = null, S = {}, days = {}, timer = 0, busy = false, msg = '', err = false, manage = false;
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const vnd = (n) => n == null || n === '' ? '' : Number(n).toLocaleString('vi-VN').replace(/,/g, '.') + 'đ';
  const pd = (s) => { const [y, m, d] = s.split('-').map(Number); return new Date(Date.UTC(y, m - 1, d)); };
  const ymd = (t) => t.toISOString().slice(0, 10);
  const add = (s, n) => ymd(new Date(pd(s).getTime() + n * 864e5));
  const dm = (s) => s ? +s.slice(8) + '/' + +s.slice(5, 7) : '';
  const WDN = ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7'];
  const wd = (s) => WDN[pd(s).getUTCDay()];
  const nDays = () => S.from && S.to ? Math.round((pd(S.to) - pd(S.from)) / 864e5) + 1 : 0;
  const ST = { open: ['Đặt được', 'grn'], soldout: ['Đã bán hết', 'red'], closed: ['Đóng', 'gry'] };
  function css() {
    if (document.getElementById('bc-css')) return;
    const s = document.createElement('style');
    s.id = 'bc-css';
    s.textContent = `
      .bc-ov{position:fixed;inset:0;z-index:99980;background:rgba(14,21,37,.48);display:flex;align-items:flex-end;justify-content:center}
      .bc{background:#fff;width:100%;max-width:620px;max-height:94vh;max-height:94dvh;overflow-y:auto;overscroll-behavior:contain;border-radius:24px 24px 0 0;
          padding:16px 16px calc(22px + env(safe-area-inset-bottom));color:#0E1525;box-shadow:0 -10px 40px rgba(14,21,37,.25);box-sizing:border-box}
      @media(min-width:700px){.bc-ov{align-items:center}.bc{border-radius:20px}}
      .bc-top{display:flex;align-items:center;gap:10px}.bc-top div{flex:1;min-width:0}
      .bc-t{font-size:20px;font-weight:800}.bc-s{font-size:12.5px;color:#475569;line-height:1.45;margin-top:2px}
      .bc-x{width:42px;height:42px;border-radius:12px;border:1px solid #E2E5EB;background:#fff;font-size:18px;font-weight:800;color:#0E1525;cursor:pointer;flex-shrink:0}
      .bc-h{font-size:11px;font-weight:800;letter-spacing:1px;color:#64748B;margin:16px 0 6px;text-transform:uppercase;display:flex;justify-content:space-between;gap:8px}
      .bc-h a{letter-spacing:0;text-transform:none;color:#1D4ED8;font-weight:700;cursor:pointer}
      .bc-chips{display:flex;flex-wrap:wrap;gap:6px}
      .bc-c{min-height:44px;border-radius:12px;border:1.5px solid #E2E5EB;background:#fff;color:#0E1525;font:inherit;font-size:14px;font-weight:700;padding:6px 12px;cursor:pointer;text-align:left;line-height:1.25}
      .bc-c small{display:block;font-size:11.5px;font-weight:600;color:#64748B}
      .bc-c.on{border-color:#0E1525;background:#0E1525;color:#fff}.bc-c.on small{color:#CBD5E1}
      .bc-c.wide{flex:1 1 100%}
      .bc-dates{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:8px}
      .bc-dates label{font-size:11.5px;font-weight:700;color:#64748B;display:flex;flex-direction:column;gap:3px}
      .bc-dates input,.bc-price input{min-height:46px;border-radius:12px;border:1.5px solid #E2E5EB;padding:0 10px;font:inherit;font-size:16px;color:#0E1525;background:#fff;width:100%;box-sizing:border-box}
      .bc-tbl{width:100%;border-collapse:collapse;font-size:12.5px;margin-top:2px}
      .bc-tbl th{font-size:10.5px;color:#64748B;font-weight:700;text-align:left;padding:4px 4px;border-bottom:1px solid #E4E7ED}
      .bc-tbl td{padding:5px 4px;border-bottom:1px solid #F1F5F9;white-space:nowrap}.bc-tbl td.n{text-align:right;font-variant-numeric:tabular-nums}
      .bc-tag{display:inline-block;font-size:11.5px;font-weight:800;border-radius:999px;padding:2px 8px}
      .bc-tag.red{background:#FEF2F2;color:#B91C1C}.bc-tag.amb{background:#FFFBEB;color:#92400E}.bc-tag.grn{background:#F0FDF4;color:#15803D}.bc-tag.gry{background:#F1F5F9;color:#475569}
      .bc-row{border:1px solid #E4E7ED;border-radius:14px;padding:10px 12px;margin-top:8px}
      .bc-row b{font-size:14px}.bc-row .bc-chips{margin-top:6px}
      .bc-price{display:flex;gap:8px;margin-top:6px;align-items:center}.bc-price input{font-size:18px;font-weight:800}
      .bc-hint{font-size:12px;color:#64748B;margin-top:5px;line-height:1.4}
      .bc-sum{background:#F8FAFC;border:1px solid #E2E8F0;border-radius:14px;padding:10px 12px;margin-top:12px;font-size:13.5px;line-height:1.6}
      .bc-sum b{color:#0E1525}.bc-sum .up{color:#B91C1C;font-weight:800}.bc-sum .dn{color:#15803D;font-weight:800}
      .bc-empty{font-size:13px;color:#64748B;background:#F8FAFC;border-radius:12px;padding:10px 12px;line-height:1.5}
      .bc-msg{margin-top:10px;font-size:13px;font-weight:700;color:#15803D;line-height:1.45}.bc-msg.err{color:#B91C1C}
      .bc-go{position:sticky;bottom:0;width:100%;min-height:54px;border-radius:16px;border:none;background:#0E1525;color:#fff;font:inherit;font-size:15px;font-weight:800;margin-top:12px;cursor:pointer;box-shadow:0 -8px 0 #fff,0 6px 18px rgba(14,21,37,.25)}
      .bc-go:disabled{background:#94A3B8}
      .bc-job{display:flex;gap:8px;align-items:flex-start;border:1px solid #E4E7ED;border-radius:12px;padding:8px 10px;margin-top:6px;font-size:12.5px;line-height:1.45;color:#334155}
      .bc-job div{flex:1;min-width:0}.bc-job b{color:#0E1525}
      .bc-job button{min-height:36px;border-radius:10px;border:1px solid #E2E5EB;background:#fff;font:inherit;font-size:12.5px;font-weight:800;padding:0 10px;cursor:pointer}
      .bc-warn{font-size:12px;color:#92400E;background:#FFFBEB;border:1px solid #FCD34D;border-radius:10px;padding:7px 10px;margin-top:10px;line-height:1.45}`;
    document.head.appendChild(s);
  }
  // owner Dec 13: closed properties (server list bkcal_hidden) are hidden; "Chỗ nghỉ đã đóng (n)" shows / unhides them
  const live = () => (D && D.props || []).filter((p) => !p.hidden);
  const prop = () => live().find((p) => p.hotel_id === S.hid);
  const room = () => (prop() && prop().rooms || []).find((r) => r.room_id === S.rid);
  const short = (n) => String(n || '').length > 30 ? String(n).slice(0, 29) + '…' : String(n || '');
  function rangeDays() {
    const out = [];
    if (!S.from || !S.to || S.to < S.from) return out;
    for (let s = S.from; s <= S.to && out.length < 62; s = add(s, 1)) out.push(s);
    return out;
  }
  const cur = () => rangeDays().map((d) => (days[S.rid] || {})[d]).filter(Boolean);
  function nowLine() {                                 // what Booking shows now for the chosen days, in one line each
    const c = cur(), ps = c.map((x) => x.price).filter(Boolean), sells = [...new Set(c.map((x) => x.to_sell).filter((x) => x != null))];
    const sts = [...new Set(c.map((x) => x.status).filter(Boolean))];
    return { n: c.length, pmin: ps.length ? Math.min(...ps) : null, pmax: ps.length ? Math.max(...ps) : null, sells, sts };
  }
  const priceNum = () => { const v = String(S.price || '').replace(/[^\d]/g, ''); return v ? +v : null; };
  function changes() {
    const out = [], c = nowLine();
    if (S.open != null) out.push(['Trạng thái', c.sts.map((s) => ST[s] ? ST[s][0] : s).join(' / ') || '?', S.open ? 'Mở bán' : 'Đóng']);
    if (S.sell != null) out.push(['Phòng trống', c.sells.join(' / ') || '?', String(S.sell)]);
    const p = priceNum();
    if (p != null) {
      const was = c.pmin == null ? '?' : c.pmin === c.pmax ? vnd(c.pmin) : vnd(c.pmin) + ' – ' + vnd(c.pmax);
      let pct = '';
      if (c.pmin) { const k = Math.round((p - c.pmin) / c.pmin * 100); pct = k ? ` <span class="${k > 0 ? 'up' : 'dn'}">(${k > 0 ? '+' : ''}${k}%)</span>` : ''; }
      out.push(['Giá / đêm', was, vnd(p) + pct]);
    }
    return out;
  }
  function problem() {
    if (!S.hid) return 'Chọn chỗ nghỉ';
    if (!S.rid) return 'Chọn loại phòng';
    if (!S.from || !S.to) return 'Chọn ngày';
    if (S.to < S.from) return 'Ngày cuối phải sau ngày đầu';
    if (S.from < D.today) return 'Không sửa được ngày đã qua';
    if (nDays() > D.limits.days) return `Tối đa ${D.limits.days} ngày một lần`;
    const p = priceNum();
    if (S.price && (p < D.limits.min || p > D.limits.max)) return `Giá phải từ ${vnd(D.limits.min)} đến ${vnd(D.limits.max)}`;
    if (S.open === false && S.sell) return 'Đóng phòng thì không đặt Phòng trống';
    if (S.open == null && S.sell == null && p == null) return 'Chọn điều cần đổi: Mở/Đóng, Phòng trống hoặc Giá';
    return '';
  }
  function jobLine(j) {
    const p = (D.props || []).find((x) => x.hotel_id === j.hotel_id);
    const tag = j.status === 'wait' ? ['⏳ Chờ máy tính', 'amb'] : j.status === 'taken' ? ['⏳ Máy tính đang làm', 'amb']
      : j.status === 'done' ? [j.kind === 'read' ? '✅ Đã đọc' : j.result && j.result.checked ? '✅ Xong — đã đọc lại lịch, khớp' : '✅ Đã Lưu', 'grn']
      : j.status === 'cancel' ? ['Đã hủy', 'gry'] : ['⚠️ Chưa được', 'red'];
    const what = j.kind === 'read' ? `📖 Đọc lịch <b>${esc(short(p ? p.name : j.hotel_id))}</b>`
      : `🏷️ <b>${esc(j.room)}</b> · ${esc(j.range)} · ${esc(j.changes)}<br><span style="color:#64748B">${esc(short(p ? p.name : j.hotel_id))}</span>`;
    return `<div class="bc-job"><div>${what}<br><span class="bc-tag ${tag[1]}">${tag[0]}</span> <span style="color:#94A3B8">${esc(j.at)}</span>
      ${j.note && (j.status === 'fail' || j.kind === 'read') ? `<br><span style="color:${j.status === 'fail' ? '#B91C1C' : '#64748B'}">${esc(j.note)}</span>` : ''}</div>
      ${j.status === 'wait' ? `<button type="button" onclick="BkCal.cancel(${j.id})">Hủy</button>` : ''}</div>`;
  }
  function paint() {
    if (!ov) return;
    const box = ov.querySelector('.bc'), keep = box.scrollTop;
    if (!D) { box.innerHTML = '<div class="bc-empty">Đang tải…</div>'; return; }
    const p = prop(), r = room(), c = nowLine(), pr = problem();
    let h = `<div class="bc-top"><div><div class="bc-t">🏷️ Giá & phòng Booking</div>
      <div class="bc-s">Máy tính ở nhà sửa trên lịch Booking, đọc lại để kiểm tra rồi báo Zalo. Sửa thật trên Booking — xem kỹ trước khi gửi.</div></div>
      <button class="bc-x" type="button" onclick="BkCal.close()" aria-label="Đóng">✕</button></div>`;
    h += '<div class="bc-h">1 · Chỗ nghỉ Booking</div><div class="bc-chips">' + live().map((x) =>
      `<button type="button" class="bc-c ${x.hotel_id === S.hid ? 'on' : ''}" onclick="BkCal.hid('${esc(x.hotel_id)}')">${esc(short(x.name))}<small>${x.rooms.length ? x.rooms.map((y) => esc(y.name)).join(' · ') : 'chưa đọc lịch'}</small></button>`).join('') + '</div>';
    if (!live().length) h += '<div class="bc-empty">Chưa biết chỗ nghỉ Booking nào đang kinh doanh — mở một đặt phòng trên máy tính trước.</div>';
    const nh = (D.props || []).filter((x) => x.hidden).length;
    h += `<div style="margin-top:6px"><a onclick="BkCal.manage()" style="font-size:12.5px;font-weight:700;color:#64748B;cursor:pointer;text-decoration:underline">${manage ? 'Xong' : (nh ? `Hiện chỗ nghỉ đã đóng (${nh})` : 'Ẩn chỗ nghỉ đã đóng')}</a></div>`;
    if (manage) {
      h += '<div class="bc-empty" style="margin-top:6px">Chỗ nghỉ đã đóng thì ẩn đi: không hiện ở đây, máy tính không đọc / sửa lịch của nó. Không xóa gì.</div>' +
        (D.props || []).map((x) => `<div class="bc-job"><div><b>${esc(x.name)}</b><br><span class="bc-tag ${x.hidden ? 'gry' : 'grn'}">${x.hidden ? 'Đã ẩn (đã đóng)' : 'Đang kinh doanh'}</span></div>
          <button type="button" onclick="BkCal.hide('${esc(x.hotel_id)}', ${!x.hidden})">${x.hidden ? 'Hiện lại' : 'Ẩn'}</button></div>`).join('');
    }
    if (p) {
      if (!p.rooms.length) {
        h += `<div class="bc-empty" style="margin-top:10px">Chưa đọc lịch của chỗ nghỉ này nên chưa biết các loại phòng.<br>Bấm nút dưới: máy tính mở trang <b>Lịch</b> trên Booking và đọc (không sửa gì).</div>
          <button type="button" class="bc-c wide" style="margin-top:8px;text-align:center" onclick="BkCal.read()">📖 Đọc lịch Booking</button>`;
      } else {
        h += `<div class="bc-h">2 · Loại phòng<a onclick="BkCal.read()">↻ Đọc lại lịch${p.read_at ? ' (' + esc(p.read_at) + ')' : ''}</a></div><div class="bc-chips">` + p.rooms.map((y) =>
          `<button type="button" class="bc-c ${y.room_id === S.rid ? 'on' : ''}" onclick="BkCal.rid('${esc(y.room_id)}')">${esc(y.name)}</button>`).join('') + '</div>';
      }
    }
    if (r) {
      const t = D.today, sat = add(t, (6 - pd(t).getUTCDay() + 7) % 7), fri = add(sat, -1) < t ? t : add(sat, -1);
      const q = [['Hôm nay', t, t], ['Ngày mai', add(t, 1), add(t, 1)], ['Cuối tuần', fri, sat], ['7 ngày tới', t, add(t, 6)]];
      h += '<div class="bc-h">3 · Ngày (đêm ở)</div><div class="bc-chips">' + q.map(([l, a, b]) =>
        `<button type="button" class="bc-c ${S.from === a && S.to === b ? 'on' : ''}" onclick="BkCal.dates('${a}','${b}')">${l}<small>${a === b ? wd(a) + ' ' + dm(a) : wd(a) + ' ' + dm(a) + ' – ' + wd(b) + ' ' + dm(b)}</small></button>`).join('') + '</div>';
      h += `<div class="bc-dates"><label>Từ đêm<input type="date" value="${esc(S.from || '')}" min="${D.today}" onchange="BkCal.dates(this.value, null)"></label>
        <label>Đến đêm<input type="date" value="${esc(S.to || '')}" min="${esc(S.from || D.today)}" onchange="BkCal.dates(null, this.value)"></label></div>`;
      const rd = rangeDays();
      if (rd.length) {
        h += `<div class="bc-h">Đang là trên Booking<span style="text-transform:none;letter-spacing:0;font-weight:600">${c.n ? 'đọc lúc ' + esc(cur()[0].read_at) : ''}</span></div>`;
        if (!c.n) h += '<div class="bc-empty">Chưa có số đọc từ Booking cho những ngày này (lịch chỉ đọc được những ngày đang hiện trên trang Lịch). Vẫn gửi lệnh được.</div>';
        else {
          h += '<table class="bc-tbl"><tr><th>Đêm</th><th>Trạng thái</th><th style="text-align:right">Còn bán</th><th style="text-align:right">Đã đặt</th><th style="text-align:right">Giá</th></tr>' +
            rd.slice(0, 31).map((d) => { const x = (days[S.rid] || {})[d] || {}; const st = ST[x.status];
              return `<tr><td>${wd(d)} ${dm(d)}</td><td>${st ? `<span class="bc-tag ${st[1]}">${st[0]}</span>` : '<span style="color:#94A3B8">—</span>'}</td><td class="n">${x.to_sell ?? '—'}</td><td class="n">${x.booked ?? '—'}</td><td class="n">${x.price ? vnd(x.price) : '—'}</td></tr>`; }).join('') + '</table>';
        }
        const maxSell = Math.max(3, ...c.sells.map((x) => x + 1));
        h += `<div class="bc-h">4 · Đổi gì (chọn một hoặc nhiều)</div>
          <div class="bc-row"><b>Mở / Đóng phòng</b><div class="bc-chips">${[[null, 'Giữ nguyên'], [true, 'Mở bán'], [false, 'Đóng phòng']].map(([v, l]) =>
            `<button type="button" class="bc-c ${S.open === v ? 'on' : ''}" onclick="BkCal.set('open', ${v})">${l}</button>`).join('')}</div></div>
          <div class="bc-row"><b>Phòng trống (số phòng để bán)</b><div class="bc-chips"><button type="button" class="bc-c ${S.sell == null ? 'on' : ''}" onclick="BkCal.set('sell', null)">Giữ nguyên</button>${
            Array.from({ length: Math.min(10, maxSell) + 1 }, (_, i) => `<button type="button" class="bc-c ${S.sell === i ? 'on' : ''}" style="min-width:46px;text-align:center" onclick="BkCal.set('sell', ${i})">${i}</button>`).join('')}</div>
            ${c.sells.length ? `<div class="bc-hint">Đang là: ${c.sells.join(' / ')}</div>` : ''}</div>
          <div class="bc-row"><b>Giá / đêm (VND)</b><div class="bc-price"><input id="bcPrice" inputmode="numeric" placeholder="Giữ nguyên" value="${esc(S.price ? vnd(priceNum()).replace('đ', '') : '')}" oninput="BkCal.price(this)">
            ${S.price ? '<button type="button" class="bc-c" onclick="BkCal.set(\'price\', \'\')">Xóa</button>' : ''}</div>
            <div class="bc-hint">${c.pmin ? `Đang là ${c.pmin === c.pmax ? vnd(c.pmin) : vnd(c.pmin) + ' – ' + vnd(c.pmax)} (giá Standard Rate; các giá khác Booking tự tính theo).` : 'Chưa biết giá hiện tại.'}</div></div>`;
        const ch = changes();
        if (ch.length) {
          h += `<div class="bc-sum"><b>${esc(r.name)}</b> · ${dm(S.from)}${S.to !== S.from ? ' – ' + dm(S.to) : ''} (${nDays()} đêm)<br>` +
            ch.map(([k, a, b]) => `${k}: ${esc(a)} → <b>${b}</b>`).join('<br>') + '</div>';
        }
      }
    }
    if (msg) h += `<div class="bc-msg ${err ? 'err' : ''}">${msg}</div>`;
    if (r && S.from) h += `<button type="button" class="bc-go" ${pr || busy ? 'disabled' : ''} onclick="BkCal.go()">${busy ? '⏳ Đang gửi…' : pr ? esc(pr) : 'Gửi lệnh cho máy tính'}</button>`;
    const jobs = (D.jobs || []);
    if (jobs.length) h += '<div class="bc-h">Lệnh gần đây</div>' + jobs.map(jobLine).join('');
    box.innerHTML = h;
    box.scrollTop = keep;
  }
  async function load(withDays) {
    try {
      const a = S.from || (D ? D.today : ''), b = S.to || (D ? add(D.today, 31) : '');
      const q = S.hid && withDays ? `?hotel_id=${encodeURIComponent(S.hid)}&from=${a}&to=${b}` : '';
      const j = await (await fetch('/api/moi/bkcal' + q, { cache: 'no-store' })).json();
      if (!j.success) throw 0;
      const had = D;
      D = j;
      if (withDays) days = j.days || {};
      if (!had && !S.hid && live().length === 1) S.hid = live()[0].hotel_id;
      if (S.hid && !prop()) { S = {}; days = {}; }
    } catch (e) { msg = 'Không tải được — kiểm tra mạng rồi mở lại.'; err = true; }
    paint();
    clearTimeout(timer);
    const run = D && (D.jobs || []).some((x) => x.status === 'wait' || x.status === 'taken');
    if (ov && run) timer = setTimeout(async () => {
      const before = JSON.stringify((D.jobs || []).map((x) => x.status));
      await load(false);
      if (before !== JSON.stringify((D.jobs || []).map((x) => x.status)) && S.hid) load(true);   // a job finished → fresh numbers
    }, 8000);
  }
  async function post(path, body) {
    return (await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })).json();
  }
  window.BkCal = {
    button: (style) => `<button type="button" onclick="BkCal.open()" style="width:100%;min-height:52px;border-radius:12px;border:1px solid #D5DAE1;background:#fff;color:#0E1525;font:inherit;font-size:15px;font-weight:800;cursor:pointer;line-height:1.25;${style || ''}">🏷️ Giá & phòng Booking<br><span style="font-size:12px;font-weight:600;color:#64748B">đổi giá · mở / đóng · phòng trống</span></button>`,
    open() {
      css();
      if (ov) ov.remove();
      ov = document.createElement('div');
      ov.className = 'bc-ov';
      ov.innerHTML = '<div class="bc" role="dialog" aria-label="Giá & phòng Booking"></div>';
      ov.addEventListener('click', (e) => { if (e.target === ov) BkCal.close(); });
      document.body.appendChild(ov);
      msg = ''; err = false;
      paint();
      load(!!S.hid).then(() => { if (S.hid && !Object.keys(days).length) load(true); });
    },
    close() { clearTimeout(timer); if (ov) ov.remove(); ov = null; },
    hid(h) { if (S.hid !== h) { S = { hid: h }; days = {}; } msg = ''; paint(); load(true); },
    rid(r) { S.rid = r; msg = ''; if (!S.from) { S.from = D.today; S.to = D.today; } paint(); },
    dates(a, b) {
      if (a) { S.from = a; if (!S.to || S.to < a) S.to = a; }
      if (b) S.to = b;
      msg = ''; paint(); load(true);
    },
    set(k, v) { S[k] = v; msg = ''; paint(); },
    price(el) {
      const v = el.value.replace(/[^\d]/g, '').slice(0, 9);
      S.price = v;
      const pos = el.value.length - el.selectionStart;
      paint();
      const i = document.getElementById('bcPrice');
      if (i) { i.focus(); const p = Math.max(0, i.value.length - pos); i.setSelectionRange(p, p); }
    },
    async read() {
      if (!S.hid) return;
      const j = await post('/api/moi/bkcal', { hotel_id: S.hid, read: true }).catch(() => null);
      msg = j && j.success ? '📖 Đã gửi: máy tính sẽ mở trang Lịch Booking và đọc (1–2 phút).' : 'Chưa gửi được, bấm lại.';
      err = !(j && j.success);
      load(true);
    },
    async go(sure) {
      const pr = problem();
      if (pr || busy) return;
      const r = room(), ch = changes().map(([k, a, b]) => `${k}: ${a} → ${b.replace(/<[^>]+>/g, '')}`).join('\n');
      if (!sure && !confirm(`Sửa trên Booking?\n\n${prop().name}\n${r.name} · ${dm(S.from)}${S.to !== S.from ? ' – ' + dm(S.to) : ''} (${nDays()} đêm)\n${ch}\n\nMáy tính ở nhà sẽ bấm Lưu trên Booking.`)) return;
      busy = true; msg = ''; paint();
      const p = priceNum();
      const j = await post('/api/moi/bkcal', { hotel_id: S.hid, room_id: S.rid, from: S.from, to: S.to, open: S.open,
        to_sell: S.sell, price: p, sure: !!sure }).catch(() => null);
      busy = false;
      if (j && j.need_sure) { paint(); if (confirm('⚠️ ' + j.error)) return BkCal.go(true); return; }
      if (j && j.success) {
        msg = j.queued ? 'Lệnh này đã gửi rồi, đang chờ máy tính.' : '✅ Đã gửi. Máy tính ở nhà làm trong 1–2 phút, xong bot Zalo báo.';
        err = false;
        S.open = null; S.sell = null; S.price = '';
      } else { msg = (j && j.error) || 'Chưa gửi được, bấm lại.'; err = true; }
      load(false);
    },
    manage() { manage = !manage; paint(); },
    async hide(h, yes) {
      const j = await post('/api/moi/bkcal/hide', { hotel_id: h, hide: yes }).catch(() => null);
      msg = j && j.success ? '' : 'Chưa lưu được, bấm lại.';
      err = !(j && j.success);
      load(false);
    },
    async cancel(id) {
      const j = await post('/api/moi/bkcal/cancel', { id }).catch(() => null);
      msg = j && j.success ? 'Đã hủy lệnh.' : (j && j.error) || 'Chưa hủy được.';
      err = !(j && j.success);
      load(false);
    },
  };
})();
