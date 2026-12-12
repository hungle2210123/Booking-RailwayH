/* 🔁 Lấy lại đặt phòng (owner Dec 12: "có lúc không lấy được đặt phòng mới — có nút nào, hoặc chụp màn hình tin Zalo bot báo
 * đặt phòng mới, hệ thống lấy lại chính xác những đặt phòng đó"). Redo.open() = a sheet: the Booking mails whose guest is not
 * (fully) in the app, + 📷 screenshots of the Zalo bot's messages (the server reads the booking numbers), + a typed number.
 * "Lấy lại" → /api/moi/redo → the computer's Chrome extension opens exactly those bookings on Booking and saves them. */
(() => {
  let ov = null, items = [], props = [], paused = '', picked = {}, hotels = {}, timer = 0, msg = '', busy = false;
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  function css() {
    if (document.getElementById('rd-css')) return;
    const s = document.createElement('style');
    s.id = 'rd-css';
    s.textContent = `
      .rd-ov{position:fixed;inset:0;z-index:99980;background:rgba(14,21,37,.48);display:flex;align-items:flex-end;justify-content:center}
      .rd{background:#fff;width:100%;max-width:600px;max-height:92vh;max-height:92dvh;overflow-y:auto;overscroll-behavior:contain;border-radius:24px 24px 0 0;
          padding:16px 18px calc(22px + env(safe-area-inset-bottom));color:#0E1525;box-shadow:0 -10px 40px rgba(14,21,37,.25);box-sizing:border-box}
      @media(min-width:700px){.rd-ov{align-items:center}.rd{border-radius:20px}}
      .rd-top{display:flex;align-items:center;gap:10px}.rd-top div{flex:1;min-width:0}
      .rd-t{font-size:20px;font-weight:800}.rd-s{font-size:12.5px;color:#475569;line-height:1.45;margin-top:2px}
      .rd-x{width:42px;height:42px;border-radius:12px;border:1px solid #E2E5EB;background:#fff;font-size:18px;font-weight:800;color:#0E1525;cursor:pointer;flex-shrink:0}
      .rd-add{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:8px;margin-top:12px}
      .rd-add label,.rd-add button{min-height:50px;border-radius:14px;border:1.5px dashed #94A3B8;background:#fff;display:flex;align-items:center;justify-content:center;gap:6px;
          font:inherit;font-size:14px;font-weight:800;color:#0E1525;cursor:pointer;text-align:center;line-height:1.25;padding:4px 8px}
      .rd-type{display:none;gap:8px;margin-top:8px}.rd-type.on{display:flex}
      .rd-type input{flex:1;min-width:0;min-height:46px;border-radius:12px;border:1.5px solid #E2E5EB;padding:0 12px;font:inherit;font-size:16px}
      .rd-type button{min-height:46px;border-radius:12px;border:none;background:#0E1525;color:#fff;font:inherit;font-size:14px;font-weight:800;padding:0 16px;cursor:pointer}
      .rd-h{font-size:11px;font-weight:800;letter-spacing:1px;color:#64748B;margin:16px 0 2px;text-transform:uppercase}
      .rd-row{display:flex;gap:10px;align-items:flex-start;border:1px solid #E4E7ED;border-radius:14px;padding:10px 12px;margin-top:8px;cursor:pointer}
      .rd-row.on{border-color:#0E1525;background:#F8FAFC}
      .rd-row input[type=checkbox]{width:22px;height:22px;margin:2px 0 0;flex-shrink:0;accent-color:#0E1525}
      .rd-row .m{flex:1;min-width:0;font-size:13px;line-height:1.45;color:#334155}.rd-row .m b{font-size:15px;color:#0E1525}
      .rd-row select{width:100%;min-height:42px;border-radius:10px;border:1.5px solid #F59E0B;background:#FFFBEB;font:inherit;font-size:14px;margin-top:6px;padding:0 8px}
      .rd-tag{display:inline-block;font-size:11.5px;font-weight:800;border-radius:999px;padding:2px 8px;margin:3px 4px 0 0}
      .rd-tag.red{background:#FEF2F2;color:#B91C1C}.rd-tag.amb{background:#FFFBEB;color:#92400E}.rd-tag.grn{background:#F0FDF4;color:#15803D}.rd-tag.gry{background:#F1F5F9;color:#475569}
      .rd-msg{margin-top:10px;font-size:13px;font-weight:700;color:#475569;line-height:1.45}.rd-msg.err{color:#B91C1C}
      .rd-empty{margin-top:10px;font-size:13px;color:#64748B;background:#F8FAFC;border-radius:12px;padding:10px 12px;line-height:1.5}
      .rd-go{position:sticky;bottom:0;width:100%;min-height:54px;border-radius:16px;border:none;background:#0E1525;color:#fff;font:inherit;font-size:15px;font-weight:800;margin-top:14px;cursor:pointer;box-shadow:0 -8px 0 #fff,0 6px 18px rgba(14,21,37,.25)}
      .rd-go:disabled{background:#94A3B8}`;
    document.head.appendChild(s);
  }
  const ST = { wait: ['⏳ Chờ máy tính', 'amb'], run: ['⏳ Máy tính đang mở trên Booking', 'amb'], done: ['✅ Đã lấy lại', 'grn'], fail: ['⚠️ Thử 3 lần chưa được — mở Booking xem', 'red'] };
  function row(it) {
    const on = !!picked[it.bid], tags = [];
    if (it.st) { const s = ST[it.st]; tags.push([s[0] + (it.st_at ? ' ' + it.st_at : ''), s[1]]); }
    if (it.cancel) tags.push(['Khách đã hủy', 'gry']);
    if (!it.in_app) tags.push(['Chưa có trong app', 'red']);
    else {
      if (!it.phone && !it.partner) tags.push(['Thiếu SĐT', 'amb']);
      if (!it.pic) tags.push(['Thiếu ảnh đặt phòng', 'amb']);
      if ((it.phone || it.partner) && it.pic) tags.push(['Đã đủ trong app', 'grn']);
    }
    if (!it.in_app && !it.mail) tags.push(['Không thấy thư Booking — xem lại số', 'gry']);
    const need = !it.hotel_id;
    const sel = need ? `<select onclick="event.stopPropagation()" onchange="Redo.hotel('${it.bid}', this.value)"><option value="">— Chỗ nghỉ Booking nào? —</option>${props.map((p) =>
      `<option value="${esc(p.hotel_id)}" ${hotels[it.bid] === p.hotel_id ? 'selected' : ''}>${esc(p.name)}</option>`).join('')}</select>` : '';
    const sub = [it.guest, it.stay, it.place].filter(Boolean).map(esc).join(' · ');
    return `<div class="rd-row ${on ? 'on' : ''}" onclick="Redo.tick('${it.bid}')"><input type="checkbox" ${on ? 'checked' : ''} tabindex="-1" aria-label="Chọn ${it.bid}">
      <div class="m"><b>Mã ${esc(it.bid)}</b>${sub ? '<br>' + sub : ''}${it.prop ? `<br><span style="color:#64748B">🏨 ${esc(it.prop)}</span>` : ''}
      <div>${tags.map(([t, c]) => `<span class="rd-tag ${c}">${esc(t)}</span>`).join('')}</div>${sel}</div></div>`;
  }
  function paint() {
    if (!ov) return;
    const n = Object.keys(picked).filter((b) => picked[b]).length;
    ov.querySelector('.rd-list').innerHTML = items.length ? items.map(row).join('')
      : '<div class="rd-empty">✅ Khách đến hôm nay mà Zalo đã báo đều đã có trong app. Cần lấy đặt phòng khác → chọn ảnh chụp tin Zalo hoặc gõ mã ở trên.</div>';
    const m = ov.querySelector('.rd-msg');
    m.innerHTML = (paused ? `<span style="color:#B91C1C">Booking đang chặn nên máy tính tạm dừng mở khách tới ${esc(paused.slice(11))}.</span><br>` : '') + msg;
    m.className = 'rd-msg' + (/^⚠️|Chưa/.test(msg) ? ' err' : '');
    const go = ov.querySelector('.rd-go');
    go.disabled = !n || busy;
    go.textContent = busy ? '⏳ Đang gửi…' : n ? `🔁 Lấy lại ${n} đặt phòng` : 'Chọn đặt phòng cần lấy lại';
  }
  function merge(list, tick) {
    list.forEach((it) => {
      const i = items.findIndex((x) => x.bid === it.bid);
      if (i >= 0) items[i] = it; else items.unshift(it);
      if (tick) picked[it.bid] = true;
    });
  }
  async function load(bids) {
    const j = await (await fetch('/api/moi/redo' + (bids ? '?bids=' + bids.join(',') : ''), { cache: 'no-store' })).json();
    if (!j.success) throw 0;
    if (j.props) props = j.props;
    paused = j.paused || '';
    return j.items || [];
  }
  function poll() {
    clearTimeout(timer);
    const live = items.filter((it) => it.st === 'wait' || it.st === 'run').map((it) => it.bid);
    if (!ov || !live.length) return;
    timer = setTimeout(async () => {
      try { merge(await load(live)); paint(); } catch (e) {}
      if (items.some((it) => live.includes(it.bid) && it.st === 'done') && window.Mai && window.Mai.onDone) window.Mai.onDone();
      poll();
    }, 10000);
  }
  async function pics(files) {
    files = [...files].filter((f) => /^image\//.test(f.type));
    if (!files.length) return;
    msg = `⏳ Đang đọc ${files.length} ảnh…`; paint();
    const fd = new FormData();
    files.slice(0, 8).forEach((f) => fd.append('img', f));
    try {
      const j = await (await fetch('/api/moi/redo/read', { method: 'POST', body: fd })).json();
      if (!j.success) throw new Error(j.error || '');
      merge(j.items || [], true);
      msg = j.items.length ? `Đọc được ${j.items.length} mã đặt phòng từ ảnh — đã chọn sẵn, xem lại rồi bấm Lấy lại.` : '⚠️ Không thấy mã đặt phòng trong ảnh. Chụp rõ dòng "Mã …" hoặc gõ mã.';
    } catch (e) { msg = '⚠️ ' + (e.message || 'Chưa đọc được ảnh, thử lại.'); }
    paint();
  }
  window.Redo = {
    async open() {
      css(); window.Redo.close();
      items = []; picked = {}; hotels = {}; msg = '⏳ Đang tải…';
      ov = document.createElement('div');
      ov.className = 'rd-ov';
      ov.innerHTML = `<div class="rd" role="dialog" aria-modal="true" aria-label="Lấy lại đặt phòng"><div class="rd-top"><div><div class="rd-t">🔁 Lấy lại đặt phòng</div>
        <div class="rd-s">Chọn đặt phòng cần lấy lại. Máy tính ở nhà (bật, Chrome mở) sẽ mở đúng đặt phòng đó trên Booking và lưu vào app, rồi báo Zalo.</div></div>
        <button type="button" class="rd-x" aria-label="Đóng" onclick="Redo.close()">✕</button></div>
        <div class="rd-add"><label>📷 Ảnh chụp tin Zalo<input type="file" accept="image/*" multiple hidden onchange="Redo.pics(this.files);this.value=''"></label>
          <button type="button" onclick="Redo.typing()">⌨️ Gõ mã đặt phòng</button></div>
        <div class="rd-type"><input inputmode="numeric" placeholder="VD: 6373767596" aria-label="Mã đặt phòng" onkeydown="if(event.key==='Enter')Redo.add()"><button type="button" onclick="Redo.add()">Thêm</button></div>
        <div class="rd-msg"></div><div class="rd-h">Khách đến hôm nay · Zalo đã báo · app chưa có</div><div class="rd-list"></div>
        <button type="button" class="rd-go" onclick="Redo.go()">Chọn đặt phòng cần lấy lại</button></div>`;
      document.body.appendChild(ov);
      ov.addEventListener('click', (e) => { if (e.target === ov) window.Redo.close(); });
      ov.addEventListener('paste', (e) => pics([...(e.clipboardData?.files || [])]));
      paint();
      try {
        items = await load();
        items.forEach((it) => { if (!it.in_app && !it.st && !it.cancel) picked[it.bid] = true; });   // not in the app → chosen already
        msg = '';
      } catch (e) { msg = '⚠️ Chưa tải được, đóng rồi mở lại.'; }
      paint(); poll();
    },
    close() { clearTimeout(timer); if (ov) ov.remove(); ov = null; },
    tick(b) { picked[b] = !picked[b]; paint(); },
    hotel(b, h) { hotels[b] = h; picked[b] = true; paint(); },
    typing() { const t = ov.querySelector('.rd-type'); t.classList.add('on'); t.querySelector('input').focus(); },
    async add() {
      const inp = ov.querySelector('.rd-type input');
      const bids = (inp.value.match(/\d[\d\s.]{7,14}\d/g) || []).map((x) => x.replace(/\D/g, '')).filter((x) => x.length >= 8 && x.length <= 12);
      if (!bids.length) { msg = '⚠️ Mã đặt phòng Booking là dãy 10 số.'; paint(); return; }
      try { merge(await load(bids), true); inp.value = ''; msg = ''; } catch (e) { msg = '⚠️ Chưa thêm được, thử lại.'; }
      paint();
    },
    pics,
    async go() {
      const bids = Object.keys(picked).filter((b) => picked[b]);
      const miss = bids.filter((b) => { const it = items.find((x) => x.bid === b); return it && !it.hotel_id && !hotels[b]; });
      if (miss.length) { msg = '⚠️ Chọn chỗ nghỉ Booking cho mã ' + miss.join(', ') + ' (ô màu vàng).'; paint(); return; }
      busy = true; paint();
      try {
        const j = await (await fetch('/api/moi/redo', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ bids, hotels }) })).json();
        if (!j.success) throw 0;
        merge(j.items || []);
        (j.queued || []).forEach((b) => { picked[b] = false; });
        msg = j.queued.length ? `Đã gửi ${j.queued.length} đặt phòng cho máy tính. Thường xong trong 1–5 phút; Zalo sẽ báo.` : '';
        if (j.need_hotel.length) msg += (msg ? '<br>' : '') + '⚠️ Chưa biết chỗ nghỉ Booking của ' + j.need_hotel.join(', ') + ' — chọn ở ô vàng.';
      } catch (e) { msg = '⚠️ Chưa gửi được, bấm lại.'; }
      busy = false; paint(); poll();
    },
  };
})();
