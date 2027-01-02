// ==UserScript==
// @name         Tự động đăng nhập (nhiều trang)
// @namespace    tu-dong-dang-nhap
// @version      3.1
// @description  Dán link trang vào danh sách -> trang đó tự đăng nhập lại khi hết phiên. Mỗi trang một tài khoản riêng.
// @match        *://*/*
// @grant        GM_getValue
// @grant        GM_setValue
// @grant        GM_deleteValue
// @grant        GM_registerMenuCommand
// @run-at       document-idle
// @updateURL    https://web-production-8f671.up.railway.app/tu-dong-dang-nhap.user.js
// @downloadURL  https://web-production-8f671.up.railway.app/tu-dong-dang-nhap.user.js
// ==/UserScript==
// CÁCH DÙNG (bấm biểu tượng Tampermonkey trên thanh Chrome):
//   • "➕ Dán link trang cần tự đăng nhập"  -> dán link bất kỳ của trang báo
//   • "✅ Bật cho trang đang mở"            -> dùng khi trang đăng nhập nằm ở tên miền khác (vd: sso.abc.com)
//   • "📋 Xem / xoá danh sách"
//   • "🔑 Đổi tài khoản của trang này"
// 2.8 (chủ nhà 20/11/2026): Chrome điền sẵn email của TÀI KHOẢN KHÁC vào ô tên đăng nhập -> đăng nhập mãi không được.
//   Tài khoản lưu trong Tampermonkey của hồ sơ Chrome này là CHUẨN: đợi Chrome điền xong rồi gõ đè, kiểm lại ngay trước
//   khi bấm Kế tiếp; tới bước mật khẩu mà trang đang hiện email khác -> bấm "chỉnh sửa" quay lại bước email để sửa.
// 2.9 (chủ nhà 2/1/2027: Booking khoá tài khoản vì đăng nhập sai nhiều lần): mật khẩu chỉ được bấm tối đa 3 lần / 24 giờ
//   (đăng nhập được thì đếm lại từ đầu). Booking báo sai mật khẩu hoặc báo khoá -> DỪNG HẲN ở hồ sơ Chrome này cho tới
//   khi chủ nhà bấm "🔑 Đổi tài khoản" (mật khẩu mới) hoặc "▶ Cho chạy lại".
// 3.0 (chủ nhà 2/1/2027: "phải nhập thật là chính xác"): khung nhập tài khoản thấy rõ mật khẩu + kiểm lỗi gõ; tự gõ tay mà vào
//   được thì script hỏi "💾 Lưu" đúng mật khẩu vừa vào được; đang tự gõ thì script không chen vào; nhiều tab mở cùng lúc chỉ
//   1 tab được bấm; tài khoản mới nhập chưa vào được lần nào chỉ thử 2 lần; qua tới bước hỏi mã = mật khẩu đúng, đếm lại.
// 3.1 (chủ nhà 2/1/2027: "làm sao biết mật khẩu lưu là chính xác"): menu "👁 Kiểm tra mật khẩu đang lưu" = ✅ đã vào được lúc nào /
//   ⚠️ chưa vào được lần nào / ❌ Booking báo sai, và nút Hiện để nhìn lại từng chữ.
// Script chạy trên mọi trang nhưng chỉ làm việc với trang có trong danh sách.

(function () {
  'use strict';

  const CFG = {
    userInput: 'input[type=email], input[autocomplete=username], input[name*=user i], input[name*=email i], input[name*=login i], #username',
    passInput: 'input[type=password]',
    nextText: /kế tiếp|tiếp tục|tiếp theo|next|continue/i,
    loginText: /đăng nhập|tiếp theo|kế tiếp|tiếp tục|sign in|log in|login|next|continue/i,
    // bước email: 4 lần / 5 phút · bước mật khẩu: 3 lần / 24 giờ (Booking có khi hỏi mật khẩu thêm 1 lần)
    limit: { user: { max: 4, ms: 5 * 60e3 }, pass: { max: 3, ms: 24 * 3600e3 } },
  };

  // ---------- Danh sách trang ----------
  const toDomain = s => {
    s = String(s || '').trim();
    if (!s) return '';
    if (!/^[a-z]+:\/\//i.test(s)) s = 'https://' + s;
    try { return new URL(s).hostname.replace(/^www\./, '').toLowerCase(); } catch { return ''; }
  };
  // Tên miền gốc: account.booking.com / auth.booking.com -> booking.com ; abc.com.vn -> abc.com.vn
  const base = h => {
    if (/^[\d.]+$/.test(h) || !h.includes('.')) return h;          // IP, localhost
    const p = h.split('.');
    const n = (p.length > 2 && p[p.length - 1].length === 2 && p[p.length - 2].length <= 3) ? 3 : 2;
    return p.slice(-n).join('.');
  };
  // 2.6: booking.com is in the list from the start (owner: "cài lại rất nhiều thứ") — nothing to paste on a new computer
  const getSites = () => GM_getValue('sites', ['booking.com']) || [];
  const setSites = a => GM_setValue('sites', [...new Set(a)].filter(Boolean));
  const here = location.hostname.replace(/^www\./, '').toLowerCase();
  // trang hiện tại thuộc mục nào trong danh sách (khớp cả tên miền con)
  // khớp theo tên miền gốc, nên trang đăng nhập ở tên miền con khác (auth.booking.com...) vẫn chạy
  const site = getSites().find(d => base(here) === base(d));

  GM_registerMenuCommand('➕ Dán link trang cần tự đăng nhập', () => {
    const links = prompt('Dán link trang (nhiều link thì cách nhau bằng dấu phẩy hoặc xuống dòng):');
    if (!links) return;
    const add = links.split(/[\s,]+/).map(toDomain).filter(Boolean).map(base);
    setSites(getSites().concat(add));
    alert('Đã thêm: ' + add.join(', ') + '\nMở trang đó, khi hiện màn hình đăng nhập script sẽ hỏi tài khoản 1 lần.');
  });
  GM_registerMenuCommand('✅ Bật cho trang đang mở (' + here + ')', () => {
    setSites(getSites().concat(base(here))); location.reload();
  });
  GM_registerMenuCommand('📋 Xem / xoá danh sách', () => {
    const list = getSites();
    const msg = list.length ? list.map((d, i) => (i + 1) + '. ' + d).join('\n') : '(trống)';
    const n = prompt('Các trang đang tự đăng nhập:\n' + msg + '\n\nGõ số thứ tự để xoá (để trống = đóng):');
    const i = parseInt(n, 10) - 1;
    if (list[i]) {
      GM_deleteValue('acc:' + list[i]); resetTries(list[i]);
      list.splice(i, 1); setSites(list); alert('Đã xoá.');
    }
  });
  const same = (a, b) => String(a || '').trim().toLowerCase() === String(b || '').trim().toLowerCase();
  const mask = u => String(u || '').replace(/^(.{3}).*(.{3}@)/, '$1…$2');
  const saved = site ? GM_getValue('acc:' + site) : null;
  function resetTries(s) { ['tries:' + s + ':user', 'tries:' + s + ':pass', 'hold:' + s, 'busy:' + s].forEach(k => GM_deleteValue(k)); }
  // (tài khoản cũ chỉ bị thay khi bấm Lưu — bấm nhầm menu không làm mất gì)
  if (site) GM_registerMenuCommand('🔑 Đổi tài khoản của ' + site + (saved ? ' (đang lưu: ' + mask(saved.user) + ')' : ''), () => askAcc(GM_getValue('acc:' + site), () => location.reload()));
  if (site) GM_registerMenuCommand('👁 Kiểm tra mật khẩu đang lưu', showAcc);
  if (site) GM_registerMenuCommand('▶ Cho chạy lại ' + site + ' (mật khẩu đã lưu vẫn đúng)', () => { resetTries(site); location.reload(); });

  // ---------- Khung nhập tài khoản (3.0, thay cho 2 ô hỏi của trình duyệt: gõ không thấy gì nên hay sai) ----------
  function box(html, corner) {
    document.getElementById('tdn-box')?.remove();
    const host = document.createElement('div');
    host.id = 'tdn-box';
    host.style.cssText = corner ? 'position:fixed;right:14px;top:14px;z-index:2147483647;filter:drop-shadow(0 6px 24px #0007)'
      : 'position:fixed;inset:0;z-index:2147483647;background:#0008;display:flex;align-items:center;justify-content:center';
    const root = host.attachShadow({ mode: 'closed' });      // trang web không đọc được ô bên trong
    root.innerHTML = '<style>.b{background:#fff;color:#111;font:15px/1.45 Segoe UI,Arial,sans-serif;padding:20px;border-radius:12px;width:min(430px,92vw);box-sizing:border-box}' +
      'h3{margin:0 0 6px;font-size:18px}p{margin:0 0 12px;color:#444}label{display:block;font-weight:600;margin:10px 0 4px}' +
      'input{width:100%;box-sizing:border-box;padding:10px;font:16px Consolas,monospace;border:1px solid #888;border-radius:8px}' +
      '.e{color:#b91c1c;font-weight:600;min-height:22px;margin:8px 0}.r{display:flex;gap:8px;justify-content:flex-end}' +
      'button{padding:10px 16px;border-radius:8px;border:1px solid #bbb;background:#fff;font:600 15px Segoe UI,Arial,sans-serif;cursor:pointer}.ok{background:#111;color:#fff;border-color:#111}</style><div class="b">' + html + '</div>';
    document.documentElement.appendChild(host);
    return { host, $: s => root.querySelector(s), close: () => host.remove() };
  }
  function showAcc() {
    const a = GM_getValue('acc:' + site), h = GM_getValue('hold:' + site);
    const when = t => new Date(t).toLocaleString('vi-VN', { hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit' });
    const st = !a ? ['#b45309', 'Hồ sơ Chrome này CHƯA lưu tài khoản nào. Tự gõ tay đăng nhập, vào được rồi bấm 💾 Lưu.']
      : h ? ['#b91c1c', '❌ Đang dừng: ' + h.why + (h.at > 1e12 ? ' (' + when(h.at) + ')' : '') + '. Tự gõ tay đăng nhập cho được rồi bấm 💾 Lưu.']
      : a.ok ? ['#15803d', '✅ ĐÚNG: đã đăng nhập được bằng mật khẩu này' + (a.ok > 1e12 ? ', lần gần nhất ' + when(a.ok) : '') + '.']
      : ['#b45309', '⚠️ CHƯA CHẮC: mật khẩu này chưa đăng nhập được lần nào (hoặc lưu từ bản cũ).'];
    const b = box('<h3>👁 Mật khẩu đang lưu – ' + site + '</h3><p class="s" style="font-weight:600"></p>' +
      (a ? '<label>Tên đăng nhập / email</label><input class="u" readonly><label>Mật khẩu</label><input class="p" type="password" readonly autocomplete="off"><p class="n" style="margin-top:6px"></p>' : '') +
      '<div class="r">' + (a ? '<button class="v">Hiện</button>' : '') + '<button class="ok">Đóng</button></div>');
    b.$('.s').textContent = st[1]; b.$('.s').style.color = st[0];
    b.$('.ok').onclick = b.close;
    if (!a) return;
    b.$('.u').value = a.user; b.$('.p').value = a.pass;
    b.$('.n').textContent = a.pass.length + ' ký tự' + (a.pass !== a.pass.trim() ? ' — có DẤU CÁCH ở đầu hoặc cuối' : '') + (/[à-ỹđ]/i.test(a.pass) ? ' — có CHỮ CÓ DẤU' : '');
    b.$('.v').onclick = () => { const p = b.$('.p'), s = p.type === 'password'; p.type = s ? 'text' : 'password'; b.$('.v').textContent = s ? 'Ẩn' : 'Hiện'; };
  }
  function askAcc(old, done) {
    const b = box('<h3>🔑 Tài khoản ' + site + '</h3><p>Chỉ dùng cho hồ sơ Chrome này. Mật khẩu hiện rõ để nhìn lại từng chữ trước khi lưu.</p>' +
      '<label>Tên đăng nhập / email</label><input class="u" autocomplete="off" spellcheck="false"><label>Mật khẩu</label><input class="p" type="text" autocomplete="off" spellcheck="false">' +
      '<div class="e"></div><div class="r"><button class="no">Bỏ qua</button><button class="ok">💾 Lưu</button></div>');
    const u = b.$('.u'), p = b.$('.p'), e = b.$('.e');
    u.value = old?.user || '';
    let warned = '';
    b.$('.no').onclick = () => { b.close(); done && done(null); };
    b.$('.ok').onclick = () => {
      const user = u.value.trim(), pass = p.value;
      if (!user || !pass) { e.textContent = 'Còn thiếu ' + (!user ? 'tên đăng nhập.' : 'mật khẩu.'); return; }
      if (/\s/.test(user) || (site === 'booking.com' && user.includes('@') && !/^[^@\s]+@[^@\s]+\.[a-z]{2,}$/i.test(user))) { e.textContent = 'Email gõ chưa đúng, xem lại.'; return; }
      const odd = pass !== pass.trim() ? 'Mật khẩu có DẤU CÁCH ở đầu hoặc cuối.' : /[à-ỹđ]/i.test(pass) ? 'Mật khẩu có CHỮ CÓ DẤU (bộ gõ tiếng Việt đang bật?).' : '';
      if (odd && warned !== pass) { warned = pass; e.textContent = odd + ' Đúng như vậy thì bấm Lưu lần nữa.'; return; }
      const acc = { user, pass };                            // chưa có "ok" = chưa vào được lần nào
      GM_setValue('acc:' + site, acc); resetTries(site); b.close(); done && done(acc);
    };
    (u.value ? p : u).focus();
  }

  if (!site) return;   // trang không có trong danh sách -> không làm gì

  ['typed:', 'typedu:'].forEach(k => { const t = GM_getValue(k + site); if (t && Date.now() - t.at > 15 * 60e3) GM_deleteValue(k + site); });
  // 2.9: đang ở trong trang quản lý Booking = đăng nhập được rồi -> đếm lại từ đầu (không gỡ "hold": chỉ chủ nhà gỡ)
  // 3.0: vừa tự gõ tay mà vào được -> hỏi lưu đúng mật khẩu đó (gỡ luôn "hold"); tài khoản đã lưu vào được thì đánh dấu "ok"
  const signedIn = () => {
    if (!(/\/hoteladmin\//.test(location.pathname) && /[?&]ses=\w/.test(location.search) && !/[?&]logout=1/.test(location.search))) return;
    if (document.querySelector('input[type=password]')) return;
    const t = GM_getValue('typed:' + site), acc = GM_getValue('acc:' + site), auto = GM_getValue('auto:' + site);
    const forget = () => ['typed:', 'typedu:'].forEach(k => GM_deleteValue(k + site));
    if (auto) GM_deleteValue('auto:' + site);
    if (t && Date.now() - t.at < 15 * 60e3) {
      if (acc && same(acc.user, t.user) && acc.pass === t.pass) { forget(); resetTries(site); GM_setValue('acc:' + site, { ...acc, ok: Date.now() }); return; }
      // chỉ ở tab chủ nhà đang nhìn (không che các tab tiện ích tự mở); chưa chọn thì trang sau hỏi lại, quá 15 phút thì quên
      if (!document.hasFocus()) { addEventListener('focus', () => setTimeout(signedIn, 800), { once: true }); return; }
      if (document.getElementById('tdn-box')) return;
      const b = box('<h3>💾 Lưu để lần sau tự đăng nhập?</h3><p>Vừa đăng nhập được bằng <b class="w"></b>.' + (acc ? ' Tài khoản đang lưu trong hồ sơ Chrome này sẽ được thay.' : '') +
        '</p><div class="r"><button class="no">Không</button><button class="ok">💾 Lưu</button></div>', true);
      b.$('.w').textContent = t.user;
      b.$('.no').onclick = () => { forget(); b.close(); };
      b.$('.ok').onclick = () => { forget(); GM_setValue('acc:' + site, { user: t.user, pass: t.pass, ok: Date.now() }); resetTries(site); b.close(); };
      return;
    }
    // (không gỡ "hold" ở đây: có thể chủ nhà vào bằng tài khoản khác)
    if (auto && Date.now() - auto < 15 * 60e3) { if (acc) GM_setValue('acc:' + site, { ...acc, ok: Date.now() }); GM_deleteValue('tries:' + site + ':pass'); }
  };
  if (location.hostname === 'admin.booking.com') setTimeout(signedIn, 4000);

  // Chỉ làm việc trên TRANG ĐĂNG NHẬP (account./auth.booking.com/sign-in, /login, /dang-nhap…).
  // Nhờ vậy trên admin.booking.com (nơi tiện ích Hotel Pro chạy) script không bao giờ điền vào
  // ô mật khẩu của trang cài đặt / đổi mật khẩu.
  const LOGIN_PAGE = /log-?in|sign-?in|sign_in|auth|account|sso|dang-?nhap/i;
  if (!LOGIN_PAGE.test(location.hostname + location.pathname)) return;

  // ---------- Đăng nhập ----------
  // "Thấy được thật": loại ô ẩn mà trang giấu sẵn (vd Booking có ô mật khẩu ẩn aria-hidden, nằm ngoài màn hình)
  function visible(el) {
    if (!el || el.disabled || el.offsetParent === null) return false;
    if (el.closest('[hidden]')) return false;
    // (Không dựa vào aria-hidden: Booking có thể để nhãn này cả trên ô mật khẩu thật. Ô ẩn thật bị đẩy ra ngoài trang -> loại ở dưới)
    // (Không loại theo tên "hidden": Booking dùng lại chính ô "hidden-password" làm ô mật khẩu thật ở bước 2)
    const r = el.getBoundingClientRect(), cs = getComputedStyle(el);
    if (r.width < 4 || r.height < 4 || cs.visibility === 'hidden' || +cs.opacity === 0) return false;
    if (r.bottom + scrollY < 0 || r.right + scrollX < 0) return false;   // đẩy ra ngoài trang
    return true;
  }
  const find = sel => [...document.querySelectorAll(sel)].find(visible);
  // Nút KHÔNG được bấm (quên mật khẩu, gặp trở ngại, tạo tài khoản, đăng nhập bằng Google...)
  // 2.7 (owner 17/11/2026, password step stopped after 4 tries): + "chỉnh sửa" (goes back to the e-mail step) and the
  // eye button "Hiển thị mật khẩu" — both are buttons inside the same form as "Tiếp theo" and were pressed instead of it
  const BAD = /quên|trở ngại|khôi phục|tạo tài khoản|đăng ký|chỉnh sửa|sửa|hiển thị|hiện|ẩn|forgot|trouble|recover|create|register|edit|change|show|hide|google|facebook|apple|passkey|khóa truy cập/i;
  const btnText = b => (b.innerText || b.value || b.getAttribute('aria-label') || '').trim();
  // a button that can be pressed: has its own words (icon buttons like the eye have none), short, no forbidden word
  const okBtn = b => { const t = btnText(b); return visible(b) && t.length > 0 && t.length <= 30 && !BAD.test(t); };
  function findBtn(el, re) {
    const scope = el.form || document;
    const all = sel => [...scope.querySelectorAll(sel)].filter(okBtn);
    // 1) the button whose words say it: "Tiếp theo" / "Kế tiếp" / "Đăng nhập" (same form first, then the page)
    return all('button, input[type=submit], [role=button]').find(b => re.test(btnText(b))) ||
      [...document.querySelectorAll('button, input[type=submit], [role=button]')].find(b => okBtn(b) && re.test(btnText(b))) ||
      // 2) else the form's real submit button (type=submit only — a button without a type can be an icon)
      all('button[type=submit], input[type=submit]')[0] || null;
  }

  function fill(el, v) {
    el.focus();
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, v);
    el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new Event('change', { bubbles: true }));
  }
  // email trang đang đăng nhập ở bước mật khẩu: ô email còn thấy, hoặc email in trong khung đăng nhập
  function shownEmail(user, pass) {
    if (user && user.value.trim()) return user.value.trim();
    const box = (pass && (pass.form || pass.closest('main, section, div'))) || document.body;
    const m = (box.innerText || '').match(/[\w.+-]+@[\w-]+(\.[\w-]+)+/);
    return m ? m[0] : '';
  }
  // Chờ một chút sau khi điền (trang React cần thời gian bật nút), rồi mới bấm.
  // check (2.8): kiểm lại ngay trước khi bấm (Chrome có thể điền đè email khác) — sai mà sửa không được thì không bấm
  function press(el, re, check) {
    setTimeout(() => {
      if (stopped || byHand) return;
      if (check && !check()) { status('ô tên đăng nhập bị điền email khác — thử lại'); return; }
      const b = findBtn(el, re);
      if (b) b.click();
      else if (el.form) el.form.requestSubmit ? el.form.requestSubmit() : el.form.submit();
      else el.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', keyCode: 13, bubbles: true }));
    }, 400);
  }

  // chưa lưu tài khoản: KHÔNG bật khung che trang — cứ tự đăng nhập, vào được rồi script hỏi lưu (hoặc bấm menu 🔑)
  const creds = () => GM_getValue('acc:' + site) || null;

  // 3.0: chủ nhà đang tự gõ -> script đứng ngoài trang này; nhớ lại (tối đa 15 phút) để hỏi lưu khi đã vào được
  let byHand = false, typedUser = '';
  const isLoginBox = t => t && t.matches && (t.matches(CFG.userInput) || t.matches(CFG.passInput));
  document.addEventListener('keydown', e => {
    if (!e.isTrusted || !isLoginBox(e.target) || /^(Tab|Shift|Control|Alt|Meta|CapsLock|F\d+)$/.test(e.key)) return;
    if (!byHand) { byHand = true; status('bạn đang tự gõ — script đứng ngoài'); badge.style.background = '#475569'; }
    if (e.key === 'Enter') keep();
  }, true);
  document.addEventListener('paste', e => { if (e.isTrusted && isLoginBox(e.target)) { byHand = true; status('bạn đang tự gõ — script đứng ngoài'); } }, true);
  document.addEventListener('click', e => { if (e.isTrusted && e.target.closest && e.target.closest('button, input[type=submit], [role=button]')) keep(); }, true);
  function keep() {
    const u = find(CFG.userInput), p = [...document.querySelectorAll('input')].find(i => visible(i) && (i.type === 'password' || (i.type === 'text' && /pass/i.test(i.name + i.id))));
    if (u && u !== p && u.value.trim()) { typedUser = u.value.trim(); if (!p) GM_setValue('typedu:' + site, { user: typedUser, at: Date.now() }); }
    if (!byHand || !p || !p.value) return;
    const last = GM_getValue('typedu:' + site);
    const user = shownEmail(u === p ? null : u, p) || typedUser || (last && Date.now() - last.at < 15 * 60e3 ? last.user : creds()?.user || '');
    if (user) GM_setValue('typed:' + site, { user, pass: p.value, at: Date.now() });
  }

  const triesOf = step => (GM_getValue('tries:' + site + ':' + step, []) || []).filter(t => Date.now() - t < CFG.limit[step].ms);
  const maxOf = (step, c) => step === 'pass' && !c.ok ? 2 : CFG.limit[step].max;      // chưa vào được lần nào -> chỉ 2 lần
  const canTry = (step, c) => triesOf(step).length < maxOf(step, c);
  // nhiều tab trang đăng nhập mở cùng lúc: chỉ 1 tab được bấm (mỗi tab bấm 1 lần là thành nhiều lần sai)
  // (chỉ tính bước mật khẩu; mã số của tab giữ nguyên khi trang tải lại)
  let ME = Math.random().toString(36).slice(2);
  try { ME = sessionStorage.getItem('tdn-tab') || ME; sessionStorage.setItem('tdn-tab', ME); } catch { /* trang chặn */ }
  function myTurn() {
    const b = GM_getValue('busy:' + site);
    if (b && b.id !== ME && Date.now() - b.at < 45000) return false;
    GM_setValue('busy:' + site, { id: ME, at: Date.now() });
    return true;
  }
  const noteTry = step => GM_setValue('tries:' + site + ':' + step, triesOf(step).concat(Date.now()));
  const HELP = ' Cách mở lại: tự gõ tay đăng nhập cho được, rồi bấm "💾 Lưu" ở khung hiện ra.';
  function red(msg) { stopped = true; status(msg); badge.style.background = '#c00'; }
  // dừng hẳn, nhớ qua các lần mở trang; hộp thông báo chỉ hiện 1 lần
  function hold(why) {
    const had = GM_getValue('hold:' + site);
    GM_setValue('hold:' + site, { why, at: Date.now() });
    red(why + ' — đã dừng hẳn');
    if (!had) alert('[Tự động đăng nhập] ' + site + ': ' + why + '. Script đã dừng hẳn để không bị khoá thêm.' + HELP);
  }

  // Nhãn nhỏ góc dưới phải: thấy nhãn = script đang chạy trên trang này
  let badge;
  function status(msg) {
    if (!badge) {
      badge = document.createElement('div');
      badge.style.cssText = 'position:fixed;right:10px;bottom:10px;z-index:2147483647;background:#1a7f37;color:#fff;' +
        'font:13px/1.3 Segoe UI,Arial,sans-serif;padding:6px 10px;border-radius:6px;box-shadow:0 2px 6px #0004;pointer-events:none';
      document.documentElement.appendChild(badge);
    }
    badge.textContent = '🔑 Tự đăng nhập (' + site + '): ' + msg;
    console.log('[Tự động đăng nhập]', site, msg);
  }

  const WRONG = /mật khẩu (không đúng|không chính xác|sai)|sai mật khẩu|incorrect password|wrong password|password is incorrect|không khớp|combination|(doesn.?t|don.?t|not) match|(isn.?t|not) (right|correct|valid)/i;
  const LOCKED = /account is locked|locked your account|account (has been|was) locked|tài khoản[^.\n]{0,40}(bị|đã|tạm) (tạm )?(thời )?kh(óa|oá)|kh(óa|oá) tài khoản[^.\n]{0,30}(tạm thời|bảo mật)/i;
  // (2.9: a new version no longer clears the password count — that gave a wrong password new tries)
  let lastStep = '', lastAt = 0, stopped = false, seenAt = 0, passOk = false;
  function tick() {
    if (stopped || byHand || document.getElementById('tdn-box')) return;
    const txt = document.body.innerText || '';
    if (LOCKED.test(txt)) { hold('Booking đang KHOÁ tài khoản này'); return; }
    const held = GM_getValue('hold:' + site);
    if (held) { if (find(CFG.passInput) || find(CFG.userInput)) red('đang dừng: ' + held.why + '.' + HELP); return; }
    const pass = find(CFG.passInput);
    const user = find(CFG.userInput);
    if (!pass && !user) {
      // trang hỏi mã xác minh = mật khẩu đã đúng -> không tính là lần sai
      if (!passOk && triesOf('pass').length && /\/mfa-|xác minh|verif(y|ication)|six-digit|6 chữ số/i.test(location.pathname + txt)) { passOk = true; GM_deleteValue('tries:' + site + ':pass'); }
      return;
    }
    const step = pass ? 'pass' : 'user';
    if (step === lastStep && Date.now() - lastAt < 10000) return;
    // 2.8: đợi 1,5 s sau khi ô hiện ra -> Chrome điền sẵn xong rồi mới gõ đè (gõ trước thì Chrome đè lại email khác)
    if (!seenAt) { seenAt = Date.now(); return; }
    if (Date.now() - seenAt < 1500) return;
    // Booking says the password is wrong → stop at once (more tries could lock the account)
    // (2.9: also when the page was loaded again after the press)
    if (triesOf('pass').some(t => Date.now() - t < 3 * 60e3) && WRONG.test(txt)) { hold('Booking báo SAI MẬT KHẨU'); return; }

    const c = creds();
    if (!c) { if (lastStep !== 'none') { lastStep = 'none'; status('chưa lưu tài khoản — cứ tự đăng nhập, vào được rồi bấm "💾 Lưu"'); badge.style.background = '#b45309'; } return; }
    if (step === 'pass' && !myTurn()) { status('tab khác đang đăng nhập — chờ'); return; }
    if (!canTry(step, c)) {
      if (step === 'pass') hold('đã bấm mật khẩu ' + maxOf(step, c) + ' lần mà không vào được');
      else red('đã dừng vì thử quá nhiều lần ở bước tên đăng nhập');
      return;
    }
    if (step === 'user') {
      noteTry('user');
      fill(user, c.user);
      press(user, CFG.nextText, () => same(user.value, c.user) || (fill(user, c.user), same(user.value, c.user)));
    } else {
      // bước mật khẩu nhưng trang đang dùng email KHÁC (Chrome / Booking đã bấm Kế tiếp với email sai) -> quay lại sửa
      const shown = shownEmail(user, pass);
      if (shown && !same(shown, c.user)) {
        const back = [...document.querySelectorAll('button, a, [role=button]')].find(b => visible(b) && btnText(b).length <= 20 && /^(chỉnh sửa|sửa|edit|change)$/i.test(btnText(b)));
        lastStep = step; lastAt = Date.now();
        if (back) { back.click(); status('trang đang dùng ' + shown + ' (sai) — quay lại sửa thành ' + c.user); seenAt = 0; }
        else status('trang đang dùng ' + shown + ', không phải ' + c.user + ' — không tìm thấy nút sửa');
        return;
      }
      if (user && !user.value) fill(user, c.user);
      fill(pass, c.pass);
      noteTry('pass');
      GM_setValue('auto:' + site, Date.now());
      press(pass, CFG.loginText);
    }
    lastStep = step; lastAt = Date.now();
    status(step === 'user' ? 'đã điền tên, bấm Kế tiếp' : 'đã điền mật khẩu, bấm Tiếp theo');
  }

  setInterval(tick, 700);
  tick();
})();
