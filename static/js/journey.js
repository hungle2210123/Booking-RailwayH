// Guest journey "send" sheet: one guest, one step (👋 🕐 🛂 🧳 🔑 💳 ⭐) at a time — the message for the
// guest's apartment (editable), its pictures, and the ways to send it. Used by /messages and calendar_details.
//   Journey.open(bookingId, stepKey, {pickApt})   stepKey '__more' = pick any Mẫu Câu template,
//                                                 'cat:<group>' = a pinned template group, pickApt = open the apartment list
// wa.me links carry text only, so a step with pictures is sent through the phone's share sheet
// (pictures + text together); the text is also copied, in case the app drops it.
(function () {
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  let st = null;            // { bid, data, step, text, files, more: {template, text, images} }

  function css() {
    if (document.getElementById('jr-css')) return;
    const s = document.createElement('style');
    s.id = 'jr-css';
    s.textContent = `
      .jr-ov{position:fixed;inset:0;height:100vh;height:100dvh;z-index:99990;background:rgba(15,23,42,.55);display:flex;
          align-items:flex-end;justify-content:center;overscroll-behavior:contain;}
      .jr{background:#fff;width:100%;max-width:560px;max-height:88vh;max-height:calc(100dvh - 28px);overflow:auto;
          overscroll-behavior:contain;-webkit-overflow-scrolling:touch;border-radius:18px 18px 0 0;
          box-shadow:0 -10px 40px rgba(0,0,0,.3);padding:0 14px calc(18px + env(safe-area-inset-bottom));font-family:inherit;}
      body.jr-lock{overflow:hidden;}
      @media(min-width:700px){.jr-ov{align-items:center}.jr{border-radius:18px}}
      @media(min-width:992px){.jr{max-width:760px;padding:20px 24px}.jr-name{font-size:1.25rem}.jr-ta{font-size:1rem;min-height:190px}
        .jr-imgs img{height:150px}.jr-steps button{font-size:.92rem}}
      .jr-h{position:sticky;top:0;background:#fff;padding:12px 0 8px;z-index:2;border-bottom:1px solid #f1f5f9;}
      .jr-top{display:flex;align-items:center;gap:8px;}
      .jr-name{flex:1;min-width:0;font-weight:800;font-size:1.02rem;color:#0f172a;overflow-wrap:anywhere;}
      .jr-name .jr-apt{display:table;margin:4px 0 0;}
      .jr-x{border:none;background:#e2e8f0;height:40px;min-width:40px;padding:0 13px;border-radius:999px;font-weight:800;
          font-size:.9rem;color:#0f172a;cursor:pointer;flex-shrink:0;font-family:inherit;}
      .jr-x::after{content:' Đóng';font-size:.82rem;}
      .jr-meta{font-size:.78rem;color:#64748b;margin-top:2px;}
      .jr-apt{display:inline-block;font-size:.72rem;font-weight:800;border-radius:999px;padding:2px 9px;background:#e0f2fe;color:#075985;
          margin-left:6px;border:1px solid #7dd3fc;cursor:pointer;font-family:inherit;}
      .jr-pick button.cur{background:#f59e0b;color:#fff;}
      .jr-pick button.clear{border-color:#cbd5e1;color:#64748b;}
      .jr-edit{border:none;background:none;color:#2563eb;font-weight:800;font-size:.74rem;cursor:pointer;padding:0;font-family:inherit;}
      .jr-editbox{background:#fefce8;border:1px solid #fde68a;border-radius:12px;padding:9px;margin-top:8px;}
      .jr-editbox .jr-ta{min-height:200px;background:#fff;}
      .jr-save{background:#2563eb;} .jr-cancel{background:#94a3b8;}
      .jr-pick{margin-top:6px;padding:7px 8px;background:#fffbeb;border:1px solid #fde68a;border-radius:10px;font-size:.78rem;color:#92400e;}
      .jr-pick button{margin:4px 4px 0 0;border:1.5px solid #f59e0b;background:#fff;color:#92400e;font-weight:800;border-radius:9px;padding:5px 9px;cursor:pointer;font-family:inherit;font-size:.78rem;}
      .jr-steps{display:flex;gap:6px;overflow-x:auto;padding:8px 0 2px;scrollbar-width:none;}
      .jr-steps::-webkit-scrollbar{display:none}
      .jr-steps button{flex-shrink:0;border:1.5px solid #e2e8f0;background:#f8fafc;border-radius:999px;padding:5px 10px;
          font-size:.76rem;font-weight:700;color:#334155;cursor:pointer;font-family:inherit;white-space:nowrap;}
      .jr-steps button.on{background:#0f172a;color:#fff;border-color:#0f172a;}
      .jr-tpl{font-size:.74rem;color:#64748b;margin:10px 0 4px;}
      .jr-tpl b{color:#334155;}
      .jr-ta{width:100%;min-height:150px;border:1.5px solid #e2e8f0;border-radius:12px;padding:9px;font-size:.9rem;line-height:1.45;
          font-family:inherit;resize:vertical;box-sizing:border-box;}
      .jr-imgs{display:flex;gap:7px;overflow-x:auto;margin-top:8px;}
      .jr-imgs img{height:96px;border-radius:9px;border:1px solid #e2e8f0;cursor:zoom-in;flex-shrink:0;background:#f8fafc;}
      .jr-noimg{font-size:.74rem;color:#94a3b8;margin-top:6px;}
      .jr-btns{display:grid;grid-template-columns:1fr 1fr;gap:7px;margin-top:11px;}
      .jr-btns a,.jr-btns button{display:flex;align-items:center;justify-content:center;gap:5px;border:none;border-radius:12px;
          padding:12px 6px;font-weight:800;font-size:.9rem;cursor:pointer;text-decoration:none;font-family:inherit;color:#fff;text-align:center;}
      .jr-btns .wide{grid-column:1/-1;font-size:1rem;}
      .jr-lang{display:flex;gap:6px;flex-wrap:wrap;margin:6px 0;font-size:13px;color:#64748b;}
      .jr-lang button{border:1px solid #cbd5e1;background:#fff;border-radius:999px;padding:6px 12px;font-weight:700;color:#334155;}
      .jr-lang button.on{background:#0f172a;border-color:#0f172a;color:#fff;}
      .jr-copyvi{background:#e0ecff !important;color:#0b4fd6 !important;border:1.5px solid #0068ff !important;}
      .jr-ask{background:#fffbeb;border:2px solid #f59e0b;border-radius:14px;padding:10px 12px;margin:0 0 10px;}
      .jr-ask-q{font-size:.9rem;color:#0f172a;line-height:1.4;}
      .jr-ask-b{display:flex;gap:8px;margin-top:8px;flex-wrap:wrap;}
      .jr-ask-b button{flex:1;min-width:120px;border:none;border-radius:10px;padding:11px 8px;font-weight:800;font-size:.92rem;font-family:inherit;}
      .jr-ask .ok{background:#16a34a;color:#fff;} .jr-ask .no{background:#fff;color:#b91c1c;border:1.5px solid #fca5a5;}
      .jr-ask .mark{background:#0f172a;color:#fff;} .jr-ask .skip{background:#fff;color:#475569;border:1.5px solid #cbd5e1;}
      .jr-ask .askwa{background:#16a34a;color:#fff;font-size:1rem;padding:13px 8px;} .jr-ask .askwa:disabled{opacity:.85;}
      .jr-ask-st:not(:empty){font-size:.85rem;color:#166534;font-weight:700;margin-top:6px;}
      .jr-ask-tip{font-size:.78rem;color:#64748b;margin-top:6px;}
      .jr-nochan{margin-left:6px;border:1px solid #fcd34d;background:#fffbeb;color:#92400e;border-radius:999px;padding:2px 9px;font-size:.74rem;font-weight:800;font-family:inherit;}
      .jr-dim{opacity:.45;}
      .jr-share{background:#16a34a;} .jr-wa{background:#25d366;} .jr-zalo{background:#0068ff;} .jr-sms{background:#2563eb;}
      .jr-copy{background:#475569;} .jr-imgonly{background:#7c3aed;}
      .jr-sharetext{background:#16a34a;}
      .jr-stepl{font-size:.8rem;font-weight:700;color:#334155;margin:12px 0 4px;}
      .jr-imgact{display:flex;gap:8px;margin-top:8px;}
      .jr-imgact button{border:none;border-radius:12px;padding:13px 10px;font-weight:800;font-size:.95rem;font-family:inherit;color:#fff;}
      .jr-imgsend{flex:2;background:#7c3aed;} .jr-imgcopy{flex:1;background:#475569;}
      .jr-imgsend.off{opacity:.55;pointer-events:none;}
      .jr-btns .off{opacity:.45;pointer-events:none;}
      .jr-note{font-size:.76rem;color:#64748b;margin-top:8px;line-height:1.45;}
      .jr-warn{font-size:.82rem;color:#92400e;background:#fffbeb;border:1px solid #fde68a;border-radius:10px;padding:9px 10px;margin-top:10px;}
      .jr-search{width:100%;border:1.5px solid #e2e8f0;border-radius:10px;padding:8px 10px;font-size:.9rem;margin-top:10px;box-sizing:border-box;font-family:inherit;}
      .jr-cat{font-size:.74rem;font-weight:800;color:#64748b;margin:10px 0 4px;}
      .jr-t{display:block;width:100%;text-align:left;border:1px solid #e2e8f0;background:#fff;border-radius:10px;padding:8px 10px;margin-bottom:5px;
          font-size:.84rem;font-weight:600;color:#0f172a;cursor:pointer;font-family:inherit;}
      .jr-t small{color:#7c3aed;font-weight:800;}
      .jr-big{display:flex;flex-direction:column;gap:8px;margin-top:8px;}
      .jr-big img{width:100%;border-radius:12px;border:1px solid #e2e8f0;cursor:zoom-in;min-height:120px;background:#f1f5f9;}
      .jr-row{display:flex;gap:5px;align-items:stretch;}
      .jr-pins{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:4px;}
      .jr-steps .ic,.jr-pins .ic{filter:grayscale(1);}
      .jr-pins button{border:1.5px solid #fdba74;background:#fff7ed;color:#9a3412;font-weight:800;border-radius:12px;padding:9px 12px;
          font-size:.88rem;cursor:pointer;font-family:inherit;}
      .jr-who{display:flex;align-items:center;gap:8px;margin-top:6px;font-size:.78rem;font-weight:700;color:#475569;}
      .jr-who select{flex:1;min-width:0;border:1.5px solid #e2e8f0;border-radius:9px;padding:6px;font-family:inherit;font-size:.85rem;}
      .jr-back{border:none;background:#f1f5f9;border-radius:9px;width:32px;height:30px;font-size:1.2rem;font-weight:800;cursor:pointer;}
      .jr-row .jr-t{flex:1;min-width:0;}
      .jr-pin{flex-shrink:0;border:1px solid #e2e8f0;background:#fff;border-radius:10px;width:40px;margin-bottom:5px;cursor:pointer;font-size:.95rem;filter:grayscale(1);opacity:.5;}
      .jr-pin.on{filter:none;opacity:1;background:#fff7ed;border-color:#fdba74;}
      .jr-cath{display:flex;align-items:center;justify-content:space-between;gap:8px;}
      .jr-catpin{border:1px solid #e2e8f0;background:#fff;border-radius:999px;padding:3px 9px;font-size:.7rem;font-weight:800;color:#64748b;cursor:pointer;font-family:inherit;margin-top:6px;}
      .jr-catpin.on{background:#ffedd5;border-color:#fdba74;color:#9a3412;}
      .jr-hint{font-size:.74rem;color:#9a3412;background:#fff7ed;border-radius:9px;padding:6px 9px;margin-top:8px;}
      .jr-zoom{position:fixed;inset:0;z-index:99995;background:rgba(0,0,0,.88);display:flex;flex-direction:column;align-items:center;justify-content:center;padding:14px;gap:10px;}
      .jr-zoom img{max-width:100%;max-height:78vh;border-radius:8px;}
      .jr-zoom div{display:flex;gap:8px;}
      .jr-zoom button,.jr-zoom a{border:none;border-radius:10px;padding:10px 14px;font-weight:800;cursor:pointer;font-family:inherit;text-decoration:none;color:#0f172a;background:#fff;font-size:.88rem;}
      .jr-toast{position:fixed;left:50%;bottom:22px;transform:translateX(-50%);background:#0f172a;color:#fff;font-size:.85rem;padding:9px 16px;
          border-radius:999px;z-index:99999;opacity:0;transition:opacity .2s;pointer-events:none;}
      .jr-toast.show{opacity:1;}`;
    document.head.appendChild(s);
  }

  function toast(msg) {
    let t = document.querySelector('.jr-toast');
    if (!t) { t = document.createElement('div'); t.className = 'jr-toast'; document.body.appendChild(t); }
    t.textContent = msg; t.classList.add('show');
    clearTimeout(t._h); t._h = setTimeout(() => t.classList.remove('show'), 2400);
  }
  // Synchronous copy (iPhone: a readonly textarea selected with setSelectionRange) — done before the page leaves
  // for the Zalo app, so the text is on the clipboard when the chat opens
  function copyNow(text) {
    const ta = document.createElement('textarea');
    ta.value = text; ta.setAttribute('readonly', '');
    ta.style.cssText = 'position:fixed;top:0;left:0;opacity:0;font-size:16px;';
    document.body.appendChild(ta);
    ta.focus(); ta.select(); ta.setSelectionRange(0, text.length);
    let ok = false;
    try { ok = document.execCommand('copy'); } catch (e) {}
    ta.remove();
    if (!ok) copyText(text);
    return ok;
  }
  function copyText(text) {
    const fallback = () => {
      const ta = document.createElement('textarea'); ta.value = text; document.body.appendChild(ta);
      ta.select(); try { document.execCommand('copy'); } catch (e) {} ta.remove();
    };
    try { return navigator.clipboard.writeText(text).catch(fallback); } catch (e) { fallback(); return Promise.resolve(); }
  }

  // ── open / load ──────────────────────────────────────────────────────────────
  const cache = new Map();          // bid → { p: promise of the guest data, at }
  function fetchGuest(bid, all) {          // all = every message, also for a guest already marked arrived
    const k = bid + (all ? '|all' : ''), c = cache.get(k);
    if (c && Date.now() - c.at < 20000) return c.p;
    const p = fetch('/api/journey/guest/' + encodeURIComponent(bid) + (all ? '?all=1' : '')).then(r => r.json());
    cache.set(k, { p, at: Date.now() });
    p.catch(() => cache.delete(k));
    return p;
  }
  // start loading while the finger is still on the chip (saves the network wait on tap)
  document.addEventListener('pointerdown', e => {
    const chip = e.target.closest && e.target.closest('.jchip[data-bid], .guest-journey[data-bid]');
    if (chip) fetchGuest(chip.dataset.bid);
  }, { passive: true });

  async function open(bid, step, opts) {
    css();
    close('reopen');
    const ov = document.createElement('div');
    ov.className = 'jr-ov';
    ov.innerHTML = '<div class="jr"><div style="padding:30px;text-align:center;font-weight:700;color:#334155">⏳ Đang tải…</div></div>';
    ov.addEventListener('click', e => { if (e.target === ov) close(); });
    document.body.appendChild(ov);
    sheetOpened();
    try {
      const all = !!(opts && opts.all);
      const data = await fetchGuest(bid, all);
      if (!data.success) { cache.delete(bid); cache.delete(bid + '|all'); throw new Error(data.error || 'Lỗi tải dữ liệu'); }
      const want = step && data.steps.concat(data.favorites || []).some(s => s.key === step) ? step : null;   // a step hidden for arrived guests
      st = { bid, data, step: want || data.recommended || data.steps[0].key, ov, pickApt: !!(opts && opts.pickApt) };
      render();
    } catch (e) {
      ov.querySelector('.jr').innerHTML = `<div style="padding:24px;text-align:center;color:#b91c1c;font-weight:700">❌ ${esc(e.message)}</div>`;
    }
  }
  // The sheet takes one history entry: swiping back (or the browser's ‹) closes it instead of leaving the page
  function sheetOpened() {
    document.body.classList.add('jr-lock');
    if (!(history.state && history.state.jrSheet)) {
      try { history.pushState({ ...(history.state || {}), jrSheet: 1 }, ''); } catch (e) {}
    }
  }
  window.addEventListener('popstate', () => {
    if (document.querySelector('.jr-ov, .jr-zoom') && !(history.state && history.state.jrSheet)) {
      document.querySelectorAll('.jr-zoom').forEach(z => z.remove());
      close(true);
    }
  });
  function close(fromHistory) {
    const open_ = document.querySelector('.jr-ov');
    document.querySelectorAll('.jr-ov').forEach(o => o.remove());
    document.body.classList.remove('jr-lock');
    if (open_ && fromHistory !== true && fromHistory !== 'reopen' && history.state && history.state.jrSheet) {
      try { history.back(); } catch (e) {}
    }
    const reload = st && st.pinsChanged && document.querySelector('.jstrip');
    const had = !!st;
    st = null;
    if (reload) location.reload();
    else if (had && window.MsgLive) setTimeout(window.MsgLive.refresh, 700);   // ✅ Đã nhắn on the card
  }
  const curStep = () => st.data.steps.find(s => s.key === st.step);

  // ── render ───────────────────────────────────────────────────────────────────
  function render() {
    const b = st.data.booking;
    const box = st.ov.querySelector('.jr');
    const showPick = !b.apt || st.pickApt;
    const pick = !showPick ? '' : `<div class="jr-pick">${b.apt ? 'Đổi căn cho khách:' : '⚠️ Khách chưa xếp căn — chọn căn để gửi đúng địa chỉ & hướng dẫn:'}<br>
        ${b.apartments.map(a => `<button type="button" data-apt="${a.id}" class="${b.apt && b.apt.id === a.id ? 'cur' : ''}">${esc(a.name)}</button>`).join('')}
        ${b.apt ? '<button type="button" data-apt="" class="clear">✕ Bỏ xếp căn</button>' : ''}</div>`;
    box.innerHTML = `
      <div class="jr-h">
        <div class="jr-top"><div class="jr-name">${esc(b.name)}${b.apt ? `<button type="button" class="jr-apt" title="Đổi căn">🏠 ${esc(b.apt.name)} · ✏️ đổi căn</button>` : ''}</div>
          <button type="button" class="jr-x" aria-label="Đóng">✕</button></div>
        <div class="jr-meta">${esc(b.nhan)} → ${esc(b.tra)}${b.phong ? ' · ' + esc(b.phong) : ''}
          ${b.partner ? ' · 🤝 qua đối tác' : (b.phone ? ' · 📞 ' + esc(b.phone) : ' · chưa có số')}</div>
        ${pick}
        <div class="jr-steps"></div>
      </div>
      <div class="jr-body"></div>`;
    box.querySelector('.jr-x').onclick = () => close();
    drawTabs();
    box.querySelectorAll('.jr-pick button').forEach(btn => btn.onclick = () => setApartment(btn.dataset.apt));
    const aptBtn = box.querySelector('.jr-apt');
    if (aptBtn) aptBtn.onclick = () => { st.pickApt = !st.pickApt; render(); };
    const body = box.querySelector('.jr-body');
    if (st.step === '__more') renderMore(body);
    else if (st.step.startsWith('cat:')) renderMore(body, st.step.slice(4));
    else if (st.step.startsWith('fav:')) renderFav(body, (st.data.favorites || []).find(f => f.key === st.step));
    else renderStep(body, curStep());
    drawNoChannel();
  }

  // step tabs = steps the owner shows + pinned templates / groups + ➕
  function drawTabs() {
    const wrap = st.ov.querySelector('.jr-steps');
    const hidden = st.data.hidden || [];
    const tabs = st.data.steps.filter(s => !hidden.includes(s.key) || s.key === st.step).concat(st.data.favorites || []);
    wrap.innerHTML = tabs.map(s => `<button type="button" data-k="${esc(s.key)}"
        class="${s.key === st.step ? 'on' : ''}"><span class="ic">${s.emoji}</span> ${esc(s.label)}</button>`).join('')
      + (st.data.arrived_only      // guest already arrived: only the money messages (owner, Nov 12) — the rest one tap away
        ? `<button type="button" data-k="__all" style="border-style:dashed;color:#64748b">⋯ Hiện tất cả tin</button>`
        : `<button type="button" data-k="__more" class="${st.step === '__more' ? 'on' : ''}">➕ Tin khác</button>`);
    wrap.querySelectorAll('button').forEach(btn => btn.onclick = () => {
      if (btn.dataset.k === '__all') return open(st.bid, null, { all: true });
      st.step = btn.dataset.k; st.more = null; render(); });
    const on = wrap.querySelector('.on');
    if (on) on.scrollIntoView({ inline: 'center', block: 'nearest' });
  }

  function renderStep(body, s) {
    if (s.needs_apt) {
      body.innerHTML = `<div class="jr-warn">Bước <b>${s.emoji} ${esc(s.label)}</b> khác nhau theo căn — chọn căn của khách ở trên trước.</div>`;
      return;
    }
    if (!s.template) {
      body.innerHTML = `<div class="jr-warn">Chưa chọn mẫu tin cho bước này${st.data.booking.apt ? ' ở căn ' + esc(st.data.booking.apt.name) : ''}.
        Vào <a href="/journey">⚙️ Tin &amp; ảnh</a> để chọn.</div>`;
      return;
    }
    if (s.images_only) imagesOnly(body, s); else editor(body, s.template, s.text, s.images, s);
    // owner Dec 20: check-in texts fill the room number by themselves — say so when it is still missing
    if (s.needs_room && !s.images_only) body.insertAdjacentHTML('afterbegin', `<div class="jr-warn">⚠ ${s.needs_room === 'unnamed'
      ? 'Phòng của khách chưa có số (vào Lịch → bấm tên phòng → đặt số, ví dụ 101).'
      : 'Khách chưa được xếp phòng — tin chỉ ghi "phòng của bạn".'} Có số phòng rồi tin sẽ tự ghi đúng số.</div>`);
  }

  // Check-in: only the guide picture(s) — no text (the picture has every detail)
  function imagesOnly(body, step) {
    const b = st.data.booking, L = b.links, images = step.images;
    const shareOk = !!navigator.canShare;
    body.innerHTML = `
      <div class="jr-tpl">Chỉ gửi ảnh hướng dẫn${b.apt ? ' · ' + esc(b.apt.name) : ''} — ảnh đã có đủ chi tiết</div>
      <div class="jr-big">${images.map(im => `<img alt="" data-url="${esc(im.url)}">`).join('')}</div>
      <div class="jr-btns">
        ${shareOk ? `<button type="button" class="jr-share wide off">⏳ Đang tải ${images.length} ảnh…</button>` : ''}
        ${L ? `<a class="jr-wa" target="_blank" rel="noopener" href="https://wa.me/${L.wa}">🟢 Mở chat WhatsApp</a>
               <a class="jr-zalo" target="_blank" rel="noopener" href="https://zalo.me/${L.zalo}">🔵 Mở chat Zalo</a>` : ''}
        <button type="button" class="jr-copy ${L ? 'wide' : ''}">📋 Sao chép ảnh</button>
      </div>
      <div class="jr-note">${shareOk
        ? 'Bấm <b>📤 Gửi ảnh</b> → chọn WhatsApp (hoặc Zalo) → chọn khách → Gửi. Khách mới chưa có trong danh bạ: bấm <b>Mở chat WhatsApp</b> trước.'
        : 'Trên máy tính: bấm <b>Mở chat WhatsApp</b>, rồi <b>Sao chép ảnh</b> và dán (Ctrl+V) vào chat.'}</div>`;
    const btns = body.querySelector('.jr-btns'), note = body.querySelector('.jr-note');
    const wa = btns.querySelector('.jr-wa'), za = btns.querySelector('.jr-zalo');
    if (wa) wa.addEventListener('click', () => askSent(body, step, 'whatsapp'));
    if (za) za.addEventListener('click', () => askSent(body, step, 'zalo'));
    const imgs = body.querySelectorAll('.jr-big img');
    imgs.forEach(img => img.onclick = () => zoom(img.dataset.url));
    const blobs = Promise.all(images.map((im, i) => fetch(im.url).then(r => r.ok ? r.blob() : null).then(bl => {
      if (bl && imgs[i]) imgs[i].src = URL.createObjectURL(bl);
      return bl;
    }).catch(() => null)));
    blobs.then(list => {
      if (!st || !shareOk) return;
      const files = list.map((bl, i) => bl && new File([bl], `checkin-guide-${i + 1}.${bl.type === 'image/png' ? 'png' : 'jpg'}`,
        { type: bl.type || 'image/jpeg' })).filter(Boolean);
      const share = btns.querySelector('.jr-share');
      if (!files.length || !navigator.canShare({ files })) { share.textContent = 'Máy này không gửi ảnh trực tiếp được'; return; }
      share.classList.remove('off');
      share.textContent = `📤 Gửi ${files.length > 1 ? files.length + ' ảnh' : 'ảnh'} hướng dẫn`;
      share.onclick = () => navigator.share({ files }).then(() => markSent(step, true)).catch(e => {
        if (e.name !== 'AbortError') note.textContent = '❌ ' + e.message;
      });
    });
    // copy the (first) picture as PNG — paste straight into WhatsApp Web / Zalo PC
    btns.querySelector('.jr-copy').onclick = async e => {
      try {
        const png = blobs.then(list => toPng(list.find(Boolean)));
        await navigator.clipboard.write([new ClipboardItem({ 'image/png': png })]);
        e.target.textContent = '✅ Đã chép ảnh'; askSent(body, step, 'copy');
      } catch (err) { e.target.textContent = 'Không chép được — giữ ảnh để lưu'; }
    };
  }
  function toPng(bl) {
    return bl.type === 'image/png' ? Promise.resolve(bl) : new Promise((res, rej) => {
      const u = URL.createObjectURL(bl), im = new Image();
      im.onload = () => { const c = document.createElement('canvas'); c.width = im.naturalWidth; c.height = im.naturalHeight;
        c.getContext('2d').drawImage(im, 0, 0); URL.revokeObjectURL(u); c.toBlob(b => b ? res(b) : rej(), 'image/png'); };
      im.onerror = rej; im.src = u;
    });
  }

  // The editable message + pictures + send buttons (a step, or a template picked in "Tin khác")
  function editor(body, template, text, images, step) {
    const b = st.data.booking, L = b.links;
    // English for WhatsApp / SMS, Vietnamese for Zalo (and by default for Vietnamese guests)
    const texts = { en: text, vi: template.text_vi || '' };
    let lang = b.vn && texts.vi ? 'vi' : 'en';
    st.text = texts[lang]; st.files = null;
    const shareOk0 = !!navigator.canShare;
    body.innerHTML = `
      <div class="jr-tpl">Mẫu: <b>${esc(template.name)}</b> · ô dưới sửa được cho lần gửi này (vd. số phòng) ·
        <button type="button" class="jr-edit">✏️ Sửa mẫu gốc</button></div>
      <div class="jr-lang">${texts.vi
        ? `<button type="button" data-l="en">🇬🇧 English</button><button type="button" data-l="vi">🇻🇳 Tiếng Việt · Zalo</button>`
        : `<span>🇻🇳 Mẫu này chưa có bản tiếng Việt cho Zalo — bấm <b>✏️ Sửa mẫu gốc</b> để thêm.</span>`}</div>
      ${images.length ? '<div class="jr-stepl">① Gửi <b>chữ</b></div>' : ''}
      <textarea class="jr-ta">${esc(st.text)}</textarea>
      <div class="jr-btns"></div>
      ${images.length ? `<div class="jr-stepl">② Gửi <b>${images.length} ảnh</b> riêng — WhatsApp không gửi được chữ + ảnh cùng lúc</div>
        <div class="jr-imgs">${images.map(im => `<img alt="" data-url="${esc(im.url)}">`).join('')}</div>
        <div class="jr-imgact">
          ${shareOk0 ? `<button type="button" class="jr-imgsend off">⏳ Đang tải ${images.length} ảnh…</button>` : ''}
          <button type="button" class="jr-imgcopy">📋 Sao chép ảnh</button>
        </div>`
                      : '<div class="jr-noimg">Bước này chưa có ảnh — thêm ở ⚙️ Tin &amp; ảnh.</div>'}
      <div class="jr-note"></div>`;
    const ta = body.querySelector('.jr-ta');
    ta.addEventListener('input', () => { st.text = texts[lang] = ta.value; refreshLinks(); });
    const setLang = l => {
      lang = l; st.text = ta.value = texts[l];
      body.querySelectorAll('.jr-lang button').forEach(x => x.classList.toggle('on', x.dataset.l === l));
      refreshLinks();
    };
    body.querySelectorAll('.jr-lang button').forEach(x => x.onclick = () => setLang(x.dataset.l));
    body.querySelector('.jr-edit').onclick = () => editTemplate(body, template);
    body.querySelectorAll('.jr-imgs img').forEach(img => img.onclick = () => zoom(img.dataset.url));
    const btns = body.querySelector('.jr-btns');
    const note = body.querySelector('.jr-note');
    const shareOk = !!(navigator.canShare);
    const sent = () => step && markSent(step, true);
    const ask = ch => step && askSent(body, step, ch);      // opened a chat: ask when back whether it was sent

    if (L) {
      btns.insertAdjacentHTML('beforeend', `
        <a class="jr-wa wide" target="_blank" rel="noopener">🟢 WhatsApp${images.length ? ' (chữ)' : ''}</a>
        <a class="jr-zalo" target="_blank" rel="noopener">🔵 Zalo${texts.vi ? ' · tự chép tin Việt' : ''}</a>
        <a class="jr-sms">💬 SMS</a>`);
    }
    // no guest picked (⚡ Tin nhanh / Mẫu Câu): one tap → the phone's share sheet with the text (WhatsApp → chat → Gửi)
    if (!L && navigator.share) {
      btns.insertAdjacentHTML('beforeend', `<button type="button" class="jr-sharetext wide">📤 Gửi chữ — chọn WhatsApp / Zalo</button>`);
      btns.querySelector('.jr-sharetext').onclick = () => navigator.share({ text: st.text }).catch(() => {});
    }
    if (texts.vi) btns.insertAdjacentHTML('beforeend', `<button type="button" class="jr-copyvi">📋 Chép tin tiếng Việt (Zalo)</button>`);
    btns.insertAdjacentHTML('beforeend', `<button type="button" class="jr-copy">📋 Chép tin${texts.vi ? ' đang hiện' : ''}</button>`);

    function refreshLinks() {
      if (!L) return;
      const enc = encodeURIComponent(st.text);
      btns.querySelector('.jr-wa').href = `https://wa.me/${L.wa}?text=${enc}`;
      btns.querySelector('.jr-zalo').href = `https://zalo.me/${L.zalo}`;
      btns.querySelector('.jr-sms').href = `sms:${L.sms}?&body=${enc}`;
    }
    setLang(lang);
    if (L) {
      btns.querySelector('.jr-wa').addEventListener('click', () => ask('whatsapp'));
      btns.querySelector('.jr-sms').addEventListener('click', () => ask('sms'));
      // Zalo cannot pre-fill a message (unlike WhatsApp): the text is copied in the same tap, then paste it in the chat
      btns.querySelector('.jr-zalo').addEventListener('click', () => {
        if (texts.vi) setLang('vi');               // Zalo = Vietnamese guests → the Vietnamese text
        copyNow(st.text);
        toast(texts.vi ? 'Đã chép tin tiếng Việt — trong Zalo giữ ô nhập → Dán' : 'Mẫu chưa có tiếng Việt — đã chép bản tiếng Anh');
        ask('zalo');
      });
    }
    const cvi = btns.querySelector('.jr-copyvi');
    if (cvi) cvi.onclick = () => {
      setLang('vi');
      copyNow(st.text);
      cvi.textContent = '✅ Đã chép tin tiếng Việt';
      toast('Đã chép — mở Zalo, giữ ô nhập tin → Dán');
      setTimeout(() => { if (cvi.isConnected) cvi.textContent = '📋 Chép tin tiếng Việt (Zalo)'; }, 2500);
    };
    btns.querySelector('.jr-copy').onclick = () => { copyText(st.text); toast('Đã chép tin nhắn'); };

    note.innerHTML = b.partner
      ? '🤝 Khách đặt qua đối tác: chép tin rồi dán vào khung chat Booking (trên máy tính có nút 💬 Điền tin).'
      : (images.length
          ? '① Bấm <b>WhatsApp (chữ)</b> → mở đúng chat của khách với tin soạn sẵn → Gửi. ② Quay lại, bấm <b>📤 Gửi ảnh cho khách</b> → chọn WhatsApp → chọn khách → Gửi'
            + (shareOk ? '' : ' (trên máy tính: <b>📋 Sao chép ảnh</b> rồi dán Ctrl+V vào chat)') + '.'
          : (L ? 'Bấm <b>WhatsApp</b> → mở đúng chat của khách với tin soạn sẵn → Gửi.' : 'Khách chưa có số: chép tin để gửi qua kênh khác.'))
      + (L && texts.vi ? '<br>🔵 <b>Zalo</b> không cho điền sẵn tin: bấm Zalo là tin tiếng Việt <b>đã được chép</b> → trong Zalo <b>giữ ô nhập tin → Dán</b> → Gửi.' : '');

    // Pictures are downloaded once: shown as thumbnails and kept ready, so the share sheet can open
    // straight from the tap
    const thumbs = body.querySelectorAll('.jr-imgs img');
    if (images.length) {
      Promise.all(images.map((im, i) => fetch(im.url).then(r => r.ok ? r.blob() : null).then(bl => {
        if (!bl) return null;
        if (thumbs[i]) thumbs[i].src = URL.createObjectURL(bl);
        return new File([bl], `${(template.name || 'guide').replace(/[^\w-]+/g, '_').slice(0, 30)}-${i + 1}.${bl.type === 'image/png' ? 'png' : 'jpg'}`, { type: bl.type || 'image/jpeg' });
      }).catch(() => null)))
        .then(files => {
          if (!st) return;
          st.files = files.filter(Boolean);
          const copy = body.querySelector('.jr-imgcopy');
          if (copy) copy.onclick = async e => {
            try {
              await navigator.clipboard.write([new ClipboardItem({ 'image/png': toPng(st.files[0]) })]);
              e.target.textContent = '✅ Đã chép ảnh' + (st.files.length > 1 ? ' (ảnh 1)' : '');
            } catch (err) { e.target.textContent = 'Không chép được — giữ ảnh để lưu'; }
          };
          const send = body.querySelector('.jr-imgsend');
          if (!send) return;
          if (!st.files.length || !navigator.canShare({ files: st.files })) {
            send.textContent = 'Máy này không gửi ảnh trực tiếp được'; return;
          }
          send.classList.remove('off');
          send.textContent = `📤 Gửi ${st.files.length > 1 ? st.files.length + ' ảnh' : 'ảnh'} cho khách`;
          send.onclick = () => navigator.share({ files: st.files }).then(sent).catch(e => {
            if (e.name !== 'AbortError') note.textContent = '❌ ' + e.message;
          });
        });
    }
  }

  // A pinned template ("Check in trễ", "Nhắc để chìa"…): filled in for this guest, tracked like a step
  async function renderFav(body, fav) {
    if (!fav) { body.innerHTML = '<div class="jr-warn">Mẫu ghim này không còn — chỉnh ở ⚙️ Nút, tin &amp; ảnh.</div>'; return; }
    st.favCache = st.favCache || {};
    let c = st.favCache[fav.key];
    if (!c) {
      body.innerHTML = '<div style="padding:16px;color:#64748b">⏳ Đang tải…</div>';
      c = await fetch(`/api/journey/compose?booking_id=${encodeURIComponent(st.bid)}&template_id=${fav.id}`).then(x => x.json()).catch(() => null);
      if (!c || !c.success) { body.innerHTML = '<div class="jr-warn">Không tải được mẫu.</div>'; return; }
      st.favCache[fav.key] = c;
    }
    if (!st || st.step !== fav.key) return;
    editor(body, c.template, c.text, c.images, fav);
  }

  // Edit the template's own text (with {ten} {nhan} {tra} {phong} {can}) — saved for every guest
  async function editTemplate(body, template) {
    const [r, rv] = await Promise.all([
      fetch('/api/templates/' + template.id).then(x => x.json()).catch(() => null),
      fetch('/api/journey/vi/' + template.id).then(x => x.json()).catch(() => null)]);
    if (!r || !r.success) { toast('Không tải được mẫu'); return; }
    const box = document.createElement('div');
    box.className = 'jr-editbox';
    box.innerHTML = `<div class="jr-tpl" style="margin-top:0">✏️ Sửa mẫu gốc <b>${esc(template.name)}</b> — lưu là dùng cho <b>mọi khách</b>.
        Tự thay: {ten} tên · {nhan} ngày nhận · {tra} ngày trả · {phong} (phòng) · {can} tên căn · {cho} tên chỗ nghỉ trên Booking · {so_phong} số phòng đã xếp</div>
      <div class="jr-cat">🇬🇧 English (WhatsApp / SMS)</div>
      <textarea class="jr-ta">${esc(r.template.Message || '')}</textarea>
      <div class="jr-cat">🇻🇳 Tiếng Việt (Zalo) — để trống nếu không cần</div>
      <textarea class="jr-ta jr-ta-vi">${esc((rv && rv.text_vi) || '')}</textarea>
      <div class="jr-btns"><button type="button" class="jr-cancel">Huỷ</button><button type="button" class="jr-save">💾 Lưu mẫu</button></div>`;
    body.innerHTML = '';
    body.appendChild(box);
    box.querySelector('.jr-cancel').onclick = () => (st.quick ? renderQuick() : render());
    box.querySelector('.jr-save').onclick = async () => {
      const content = box.querySelector('.jr-ta').value.trim();
      if (!content) { toast('Mẫu không được để trống'); return; }
      const res = await fetch('/api/templates/' + template.id, { method: 'PUT', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ Message: content }) }).then(x => x.json()).catch(() => null);
      if (!res || !res.success) { toast('❌ ' + ((res && res.error) || 'Không lưu được')); return; }
      const resVi = await fetch('/api/journey/vi/' + template.id, { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text_vi: box.querySelector('.jr-ta-vi').value }) }).then(x => x.json()).catch(() => null);
      if (!resVi || !resVi.success) { toast('❌ Chưa lưu được bản tiếng Việt'); return; }
      toast('✅ Đã lưu mẫu');
      if (st.quick) { pickTemplate(template.id); return; }
      const bid = st.bid, keep = st.step;
      cache.delete(bid);
      if (st.favCache) delete st.favCache[keep];
      if (keep === '__more') {                   // refresh the picked template too
        const c = await fetch(`/api/journey/compose?booking_id=${encodeURIComponent(bid)}&template_id=${template.id}`).then(x => x.json());
        await open(bid, keep);
        if (st && c.success) { st.more = c; render(); }
      } else {
        await open(bid, keep);
      }
    };
  }

  // ── "➕ Tin khác": any template from Mẫu Câu ───────────────────────────────────
  async function renderMore(body, cat) {
    if (st.more) { editor(body, st.more.template, st.more.text, st.more.images, null); return; }
    body.innerHTML = '<div style="padding:16px;color:#64748b">⏳ Đang tải mẫu…</div>';
    if (!tplList) {
      const r = await fetch('/api/journey/templates').then(x => x.json()).catch(() => null);
      if (!r || !r.success) { body.innerHTML = '<div class="jr-warn">Không tải được danh sách mẫu.</div>'; return; }
      tplList = r.templates;
    }
    if (!st) return;
    const favs = () => (st.data.favorites || []);
    const pinnedT = id => favs().some(f => f.id === id);
    const pinnedC = c => favs().some(f => f.cat === c);
    const all = cat ? tplList.filter(t => (t.category || '') === cat) : tplList;
    const draw = q => {
      const f = s => (s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd');
      const list = all.filter(t => !q || f(t.name + ' ' + t.category).includes(f(q)));
      const groups = {};
      list.forEach(t => (groups[t.category || ''] = groups[t.category || ''] || []).push(t));
      return Object.keys(groups).sort((a, b) => a.localeCompare(b, 'vi', { numeric: true })).map(c =>
        (cat ? '' : `<div class="jr-cath"><div class="jr-cat">${esc(c || 'Khác')}</div>${c ? `<button type="button" class="jr-catpin ${pinnedC(c) ? 'on' : ''}"
            data-cat="${esc(c)}">📌 ${pinnedC(c) ? 'Đã ghim nhóm' : 'Ghim nhóm'}</button>` : ''}</div>`)
        + groups[c].map(t => `<div class="jr-row"><button type="button" class="jr-t" data-id="${t.id}">${esc(t.name)}${t.images ? ` <small>🖼${t.images}</small>` : ''}</button>
            <button type="button" class="jr-pin ${pinnedT(t.id) ? 'on' : ''}" data-pin="${t.id}" title="Ghim mẫu này thành nút trên thẻ khách">📌</button></div>`).join('')).join('')
        || '<div class="jr-noimg">Không có mẫu nào khớp.</div>';
    };
    const pins = cat ? [] : favs();
    body.innerHTML = (pins.length ? `<div class="jr-cat">📌 Hay dùng</div><div class="jr-pins">${pins.map(f =>
          `<button type="button" data-fid="${f.id || ''}" data-fcat="${esc(f.cat || '')}"><span class="ic">${esc(f.emoji)}</span> ${esc(f.label)}</button>`).join('')}</div>` : '')
      + (cat ? `<div class="jr-cath"><div class="jr-cat">${esc(cat)}</div>
          <button type="button" class="jr-catpin on" data-cat="${esc(cat)}">📌 Đã ghim nhóm</button></div>` : '')
      + `<input class="jr-search" placeholder="🔎 Tìm mẫu: check in trễ, taxi, giặt, chìa khoá…"><div class="jr-list">${draw('')}</div>`
      + (cat ? '' : '<div class="jr-hint">📌 = ghim thành nút trên thẻ khách (một mẫu, hoặc cả nhóm như CHANGE / Xin hủy). Bấm lại để bỏ ghim.</div>');
    const list = body.querySelector('.jr-list');
    const bind = () => {
      body.querySelectorAll('.jr-t').forEach(btn => btn.onclick = () => pickTemplate(btn.dataset.id));
      body.querySelectorAll('.jr-pins button').forEach(btn => btn.onclick = () => {
        if (btn.dataset.fid) pickTemplate(btn.dataset.fid);
        else renderMore(body, btn.dataset.fcat);
      });
      body.querySelectorAll('.jr-pin').forEach(btn => btn.onclick = () => togglePin({ id: +btn.dataset.pin }, () => list.innerHTML = draw(q()) , bind));
      body.querySelectorAll('.jr-catpin').forEach(btn => btn.onclick = () => togglePin({ cat: btn.dataset.cat }, () => {
        if (cat) { st.step = '__more'; render(); } else list.innerHTML = draw(q());
      }, bind));
    };
    const q = () => body.querySelector('.jr-search').value;
    body.querySelector('.jr-search').addEventListener('input', () => { list.innerHTML = draw(q()); bind(); });
    bind();
  }
  let tplList = null;

  // a short button for a pinned group: "CHANGE" → 🔁 Change, "7 · Xin hủy & Giảm giá" → ❌ Xin hủy
  function catButton(cat) {
    if (/change/i.test(cat)) return { cat, emoji: '🔁', label: 'Change' };
    if (/sự cố/i.test(cat)) return { cat, emoji: '🛠️', label: 'Sự cố phòng' };
    if (/hủy/i.test(cat)) return { cat, emoji: '❌', label: 'Xin hủy' };
    return { cat, emoji: '📂', label: '' };
  }

  // 📌 pin / unpin a template ({id}) or a whole group ({cat}) as a button on every guest card
  async function togglePin(item, redraw, rebind) {
    const prefs = await fetch('/api/journey/prefs').then(x => x.json()).catch(() => null);
    if (!prefs || !prefs.success || !st) { toast('Không lưu được'); return; }
    const same = f => (item.id && f.id === item.id) || (item.cat && f.cat === item.cat);
    const had = prefs.prefs.favorites.some(same);
    const favorites = had ? prefs.prefs.favorites.filter(f => !same(f))
      : prefs.prefs.favorites.concat([item.cat ? catButton(item.cat) : { id: item.id }]);
    const r = await fetch('/api/journey/prefs', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ hidden: prefs.prefs.hidden, favorites }) }).then(x => x.json()).catch(() => null);
    if (!r || !r.success || !st) { toast('Không lưu được'); return; }
    const old = {};
    (st.data.favorites || []).forEach(f => old[f.key] = f.sent_at);
    st.data.favorites = r.favorites.map(f => Object.assign(f, { sent_at: old[f.key] || null }));
    st.pinsChanged = true;
    cache.delete(st.bid);
    toast(had ? 'Đã bỏ ghim' : '📌 Đã ghim — nút hiện trong ⚡ Tin nhanh');
    if (!st.quick) drawTabs();
    redraw();
    rebind();
  }

  // ── "Đã gửi được chưa?" — opening WhatsApp / Zalo / SMS is not proof of sending (a guest without WhatsApp
  //    gets nothing), so the step is logged only when the owner says so ──
  const CH = { whatsapp: 'WhatsApp', zalo: 'Zalo', sms: 'SMS', copy: 'ảnh đã chép' };
  function askSent(body, step, ch) {
    const old = body.querySelector('.jr-ask');
    if (old) old.remove();
    const bar = document.createElement('div');
    bar.className = 'jr-ask';
    const draw = () => {
      bar.innerHTML = `<div class="jr-ask-q">Tin <b>${esc(step.label || 'này')}</b> đã gửi được cho khách qua <b>${CH[ch] || ch}</b> chưa?</div>
        <div class="jr-ask-b"><button type="button" class="ok">✅ Đã gửi</button><button type="button" class="no">❌ Không gửi được</button></div>`;
      bar.querySelector('.ok').onclick = async () => {
        await markSent(step, true);
        bar.innerHTML = '<div class="jr-ask-q">✅ Đã ghi: đã nhắn khách.</div>';
        setTimeout(() => bar.remove(), 2500);
      };
      bar.querySelector('.no').onclick = () => {
        const chan = ch === 'whatsapp' || ch === 'zalo' ? ch : null;
        // 📩 owner Dec 18: "không gửi được → hiện nút Hỏi WhatsApp luôn ngay tại đây" (Booking reservations only —
        // the PC at home types the 'Hỏi WhatsApp qua Booking' Mẫu Câu into Booking's chat, same as /moi M.askWa)
        const bk = st && /^\d{6,12}$/.test(String(st.bid || ''));
        bar.innerHTML = `<div class="jr-ask-q">Không ghi là đã nhắn.${chan ? ` Khách không dùng <b>${CH[chan]}</b>?` : ''}</div>
          ${bk ? `<div class="jr-ask-b"><button type="button" class="askwa">📩 Hỏi ${askApp()} qua Booking</button></div>
          <div class="jr-ask-st"></div>` : ''}
          <div class="jr-ask-b">${chan ? `<button type="button" class="mark">📌 Ghi nhớ: khách không có ${CH[chan]}</button>` : ''}
            <button type="button" class="skip">Bỏ qua</button></div>
          <div class="jr-ask-tip">${bk ? '📩 = máy tính ở nhà nhắn khách trong Booking xin ${askApp()}, Zalo báo khi xong. ' : ''}Hoặc thử <b>${ch === 'zalo' ? 'WhatsApp' : 'Zalo'}</b> / <b>SMS</b> ở dưới.</div>`;
        const aw = bar.querySelector('.askwa');
        if (aw) aw.onclick = () => askWaHere(aw, bar.querySelector('.jr-ask-st'));
        const m = bar.querySelector('.mark');
        if (m) m.onclick = async () => {
          await setNoChannel(chan, true);
          bar.innerHTML = `<div class="jr-ask-q">📌 Đã ghi nhớ: khách không dùng ${CH[chan]} — lần sau dùng ${chan === 'whatsapp' ? 'Zalo / SMS' : 'WhatsApp / SMS'}.</div>`;
          setTimeout(() => bar.remove(), 3500);
        };
        bar.querySelector('.skip').onclick = () => bar.remove();
      };
    };
    draw();
    const at = body.querySelector('.jr-btns');          // right above the send buttons, where the finger is
    if (at) at.before(bar); else body.prepend(bar);
    bar.scrollIntoView({ block: 'center' });
  }
  // owner Dec 27: Chinese guests are asked for WeChat (the server picks the message the same way)
  const askApp = () => (st && st.data && st.data.booking && st.data.booking.zh ? 'WeChat' : 'WhatsApp');
  async function askWaHere(btn, out, again) {
    if (!st) return;
    btn.disabled = true; btn.textContent = '⏳ Đang gửi lệnh…';
    const j = await fetch('/api/moi/ask_wa', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ booking_id: st.bid, again: !!again }) }).then(x => x.json()).catch(() => null);
    btn.disabled = false; btn.textContent = `📩 Hỏi ${askApp()} qua Booking`;
    if (j && j.already) { if (confirm(j.error)) askWaHere(btn, out, true); return; }
    if (!j || !j.success) { if (out) out.textContent = '⚠️ Chưa gửi lệnh: ' + ((j && j.error) || 'lỗi mạng'); return; }
    btn.textContent = `✅ Đã gửi lệnh hỏi ${askApp()}`; btn.disabled = true;
    if (out) out.textContent = j.queued ? `Đã có lệnh lúc ${j.job.at} — máy tính đang nhắn, Zalo sẽ báo.`
      : '📩 Máy tính ở nhà nhắn khách qua Booking trong 1–2 phút, Zalo báo khi xong.';
  }
  async function setNoChannel(ch, on) {
    if (!st) return;
    const bid = st.bid, key = 'no_' + ch;
    await fetch('/api/journey/sent', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ booking_id: bid, step: key, sent: on }) }).catch(() => {});
    cache.delete(bid);
    if (st && st.data && st.data.booking) { st.data.booking[key] = on; drawNoChannel(); }
  }
  // "⚠️ Khách không dùng WhatsApp" on the sheet, with the matching button dimmed (tap the note to take it back)
  function drawNoChannel() {
    const b = st && st.data && st.data.booking;
    const meta = st && st.ov && st.ov.querySelector('.jr-meta');
    if (!b || !meta) return;
    meta.querySelectorAll('.jr-nochan').forEach(x => x.remove());
    ['whatsapp', 'zalo'].forEach(ch => {
      if (!b['no_' + ch]) return;
      const t = document.createElement('button');
      t.type = 'button'; t.className = 'jr-nochan';
      t.textContent = `⚠️ Khách không dùng ${CH[ch]} · bỏ`;
      t.onclick = () => setNoChannel(ch, false);
      meta.appendChild(t);
    });
    st.ov.querySelectorAll('.jr-wa').forEach(a => a.classList.toggle('jr-dim', !!b.no_whatsapp));
    st.ov.querySelectorAll('.jr-zalo').forEach(a => a.classList.toggle('jr-dim', !!b.no_zalo));
  }

  // ── actions ──────────────────────────────────────────────────────────────────
  // Sending from the sheet is recorded quietly — it only feeds the card's 🔴 Chưa nhắn / ✅ Đã nhắn line
  async function markSent(step, sent) {
    if (!st || !step) return;
    const bid = st.bid;
    step.sent_at = sent ? new Date().toISOString() : null;
    cache.delete(bid);
    await fetch('/api/journey/sent', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ booking_id: bid, step: step.key, sent }) }).catch(() => {});
    cache.delete(bid);
  }

  async function setApartment(aptId) {
    const bid = st.bid, step = st.step;
    const r = await fetch('/api/set_actual_apartment', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ booking_id: bid, actual_apartment: String(aptId || '') }) }).then(x => x.json()).catch(() => null);
    if (!r || r.success === false) { toast('Không lưu được căn'); return; }
    toast(aptId ? 'Đã xếp căn' : 'Đã bỏ xếp căn');
    cache.delete(bid);
    await open(bid, step);
    const apt = st && st.data.booking.apt;
    document.querySelectorAll(`.card[data-bid="${CSS.escape(bid)}"] .apt`).forEach(el => {
      el.textContent = apt ? apt.name : 'chưa xếp căn';
      el.classList.toggle('none', !apt);
    });
  }

  // 📸 owner Dec 26 ("khi lỗi cũng phải có cách fix được"): a wrong / missing Booking picture → the computer opens that
  // reservation again and takes it anew (/api/moi/redo, the same list as "Lấy lại"); the button follows the request.
  const shotOf = url => { const m = /\/api\/booking_screenshot\/([^?]+)/.exec(url || ''); return m ? decodeURIComponent(m[1]) : ''; };
  async function reshot(bid, btn) {
    const id = String(bid).replace(/-p?\d+$/, ''), say = t => { btn.textContent = t; };
    btn.disabled = true; say('Đang gửi yêu cầu…');
    let r = null;
    try { r = await (await fetch('/api/moi/redo', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ bids: [id] }) })).json(); } catch (e) {}
    if (!r?.queued?.length) { btn.disabled = false; say(r?.need_hotel?.length ? 'Chưa biết chỗ nghỉ Booking của khách này' : 'Chưa gửi được · bấm lại'); return; }
    say('Máy tính đang mở lại Booking… (1–3 phút)');
    const t0 = Date.now(), was = r.items?.[0]?.pic_at || 0;         // the picture before → done = a NEWER one is saved
    const look = async () => {
      if (!btn.isConnected) return;
      let j = null, it = null;
      try { j = await (await fetch('/api/moi/redo?bids=' + id, { cache: 'no-store' })).json(); it = j.items?.[0]; } catch (e) {}
      if (it?.pic_at > was) {
        say('✅ Đã có ảnh mới');
        document.querySelectorAll('img[src*="/api/booking_screenshot/' + id + '"], img[data-url*="/api/booking_screenshot/' + id + '"]').forEach(i => {
          const u = (i.getAttribute('src') || i.dataset.url).replace(/&s=\d+/, '') + '&s=' + it.pic_at;
          i.src = u; if (i.dataset.url) i.dataset.url = u;
        });
        return;
      }
      if (j?.paused) { btn.disabled = false; say('Booking đang đăng xuất · bấm "Xóa sạch cookie" trước rồi thử lại'); return; }
      if (it?.st === 'fail') { btn.disabled = false; say('Thử 3 lần chưa được · bấm thử lại'); return; }
      if (Date.now() - t0 > 6 * 60000) { btn.disabled = false; say('Chưa xong · máy tính có bật Chrome không? Bấm thử lại'); return; }
      setTimeout(look, 8000);
    };
    setTimeout(look, 15000);
  }

  // url = the picture sent to guests; fullUrl = the owner's full one (fullFirst: open on it — the guest card)
  function zoom(url, fullUrl, fullFirst) {
    css();
    const z = document.createElement('div');
    z.className = 'jr-zoom';
    const first = fullFirst && fullUrl ? fullUrl : url;
    z.innerHTML = `<img src="${esc(first)}" alt=""><div><a href="${esc(url)}" download>⬇️ Tải ảnh</a>
      <button type="button" class="c">📋 Sao chép ảnh</button>
      ${fullUrl ? `<button type="button" class="f">${first === fullUrl ? 'Xem bản gửi khách' : 'Xem bản đầy đủ'}</button>` : ''}
      <button type="button" class="x">Đóng</button></div>
      ${shotOf(url) ? '<div><button type="button" class="again">Ảnh sai? Chụp lại từ Booking</button></div>' : ''}`;
    if (z.querySelector('.again')) z.querySelector('.again').onclick = e => reshot(shotOf(url), e.currentTarget);
    z.addEventListener('click', e => { if (e.target === z) z.remove(); });
    z.querySelector('.x').onclick = () => z.remove();
    const f = z.querySelector('.f');
    if (f) f.onclick = () => {                     // owner check only — the guest gets the covered version
      const img = z.querySelector('img'), toFull = img.getAttribute('src') !== fullUrl;
      img.setAttribute('src', toFull ? fullUrl : url);
      f.textContent = toFull ? 'Xem bản gửi khách' : 'Xem bản đầy đủ';
    };
    const png = fetch(url).then(r => r.blob()).then(bl => bl.type === 'image/png' ? bl : new Promise((res, rej) => {
      const u = URL.createObjectURL(bl), im = new Image();
      im.onload = () => { const c = document.createElement('canvas'); c.width = im.naturalWidth; c.height = im.naturalHeight;
        c.getContext('2d').drawImage(im, 0, 0); URL.revokeObjectURL(u); c.toBlob(b => b ? res(b) : rej(), 'image/png'); };
      im.onerror = rej; im.src = u;
    }));
    png.catch(() => {});
    z.querySelector('.c').onclick = async e => {
      try { await navigator.clipboard.write([new ClipboardItem({ 'image/png': png })]); e.target.textContent = '✅ Đã chép'; }
      catch (err) { e.target.textContent = 'Không chép được'; }
    };
    document.body.appendChild(z);
  }

  // ⚡ Tin nhanh: any Mẫu Câu template without opening a guest — pinned buttons first, then every group.
  // Text + pictures go out together through the phone's share sheet. A guest can be picked to fill the name.
  async function quick(templateId) {
    css();
    close('reopen');
    const ov = document.createElement('div');
    ov.className = 'jr-ov';
    ov.innerHTML = '<div class="jr"><div style="padding:30px;text-align:center;font-weight:700;color:#334155">⏳ Đang tải…</div></div>';
    ov.addEventListener('click', e => { if (e.target === ov) close(); });
    document.body.appendChild(ov);
    sheetOpened();
    const prefs = await fetch('/api/journey/prefs').then(r => r.json()).catch(() => null);
    st = { bid: '', quick: true, ov, step: '__more', more: null,
           data: { booking: { name: '', links: null, partner: false, apartments: [] }, steps: [],
                   favorites: (prefs && prefs.favorites) || [] } };
    renderQuick();
    if (templateId) pickTemplate(templateId);
  }
  function renderQuick() {
    const box = st.ov.querySelector('.jr');
    const guests = [...document.querySelectorAll('.card[data-bid]')].map(c => ({ bid: c.dataset.bid,
      name: ((c.querySelector('.ctop b') || {}).textContent || '').trim() })).filter(g => g.name);
    box.innerHTML = `
      <div class="jr-h">
        <div class="jr-top"><div class="jr-name">${st.more ? '<button type="button" class="jr-back">‹</button> ' : ''}⚡ Tin nhanh</div>
          <button type="button" class="jr-x" aria-label="Đóng">✕</button></div>
        ${guests.length ? `<label class="jr-who">Điền tên khách:
          <select><option value="">— không chọn —</option>${guests.map(g => `<option value="${esc(g.bid)}" ${g.bid === st.bid ? 'selected' : ''}>${esc(g.name)}</option>`).join('')}</select>
        </label>` : ''}
      </div>
      <div class="jr-body"></div>`;
    box.querySelector('.jr-x').onclick = () => close();
    const back = box.querySelector('.jr-back');
    if (back) back.onclick = () => { st.more = null; renderQuick(); };
    const sel = box.querySelector('.jr-who select');
    if (sel) sel.onchange = async () => {
      st.bid = sel.value;
      if (st.bid) {
        const d = await fetchGuest(st.bid).catch(() => null);
        if (d && d.success) st.data.booking = d.booking;
      } else st.data.booking = { name: '', links: null, partner: false, apartments: [] };
      if (st.more) pickTemplate(st.more.template.id); else renderQuick();
    };
    renderMore(box.querySelector('.jr-body'));
  }
  async function pickTemplate(id) {
    const c = await fetch(`/api/journey/compose?booking_id=${encodeURIComponent(st.bid || '')}&template_id=${id}`).then(x => x.json()).catch(() => null);
    if (!st) return;
    if (!c || !c.success) { toast((c && c.error) || 'Không tải được mẫu'); return; }
    st.more = c;
    if (st.quick) renderQuick(); else editor(st.ov.querySelector('.jr-body'), c.template, c.text, c.images, null);
  }

  window.Journey = { open, close, zoom, quick, reshot };
})();
