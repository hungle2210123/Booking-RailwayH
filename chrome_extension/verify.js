// 🔐 Booking "Yêu cầu xác minh bổ sung" (owner decision 17/11/2026, ext 1.28) — runs on *.booking.com pages.
// 1) Page offers "Nhắn tin cho tôi" → click it (at most once per 3 minutes: no SMS flood).
// 2) Page asks "Nhập mã 6 chữ số" → ask Hotel Pro (/api/ext/login_code 'ask' + random nonce) → the Zalo booking bot
//    asks the owner for the SMS code → the owner answers in Zalo → poll 'get' every 4 s (10 min) → type it → "Gửi".
// Never types passwords; never overwrites a code the owner typed; does nothing on other pages.
(function () {
  if (window.__hpVerify) return;
  window.__hpVerify = true;
  // the extranet itself (guest pages, chat box…) is never touched — only its sign-in / verification addresses
  if (/^admin\.booking\.com$/i.test(location.hostname) && !/sign-?in|login|verif|2fa|auth/i.test(location.href)) return;
  const fold = t => String(t || '').normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd').replace(/Đ/g, 'D').toLowerCase();
  const txt = el => ((el && (el.innerText || el.textContent || el.value)) || '').trim();
  const vis = el => !!el && el.offsetParent !== null && el.getBoundingClientRect().width > 0;
  const wait = ms => new Promise(r => setTimeout(r, ms));
  // who asks: this Chrome profile (pid) + its properties → the Zalo question names the apartments
  const who = async () => {
    const { hpAccount, hpPid, hpHotels } = await chrome.storage.local.get(['hpAccount', 'hpPid', 'hpHotels']);
    return { account: hpAccount || '', pid: hpPid || '', hotels: hpHotels || [] };
  };
  const api = body => chrome.runtime.sendMessage({ type: 'api', path: '/api/ext/login_code', body }).catch(() => null);
  const newNonce = () => [...crypto.getRandomValues(new Uint8Array(16))].map(b => b.toString(16).padStart(2, '0')).join('');
  // one number for "asked for an SMS" and "type its code" (two pages); kept 10 min, so a reload asks nobody twice
  async function nonceOf(fresh) {
    const { hpCodeNonce: n } = await chrome.storage.local.get('hpCodeNonce');
    if (!fresh && n && Date.now() - n.at < 600000) return n.v;
    const v = newNonce();
    await chrome.storage.local.set({ hpCodeNonce: { v, at: Date.now() } });
    return v;
  }

  // 1.65 (owner Dec 4: new guests not fetched since 15:33): in ENGLISH Booking's page was not recognised, so nobody asked for
  // the SMS. Its address is the same in every language: auth.booking.com/u/mfa-phone-challenge → …/u/mfa-sms-challenge
  // 1.70 (owner Dec 6, screenshot "Further verification required · We'll text or call you with a code at: XXXXXXXX7322 ·
  // Text me · Call me"): that page came at ANOTHER address and its title was not in the list → nothing happened. The page
  // is now also known by its words and by its two buttons (text me + call me), whatever the address.
  const pageText = () => fold(document.body?.innerText || '').replace(/[’‘`]/g, "'");
  const button = re => [...document.querySelectorAll('button, a, [role="button"], input[type="submit"], input[type="button"]')]
    .find(b => vis(b) && txt(b).length < 40 && re.test(fold(txt(b))));
  const SMS = /^nhan tin cho toi$|^nhan tin$|^text me|^send (me )?(a )?text|^sms$/;
  const CALL = /^goi cho toi$|^goi dien|^call me|^phone call|^voice call/;
  // 1.97 (owner Jan 2 2027, screenshots): "Verify it's you using the code from your authenticator or Pulse app" has a code box
  // but NO SMS was sent → "Try another way" → "Use phone number" → "Text me". The bot asked for an SMS that never came.
  const OTHER = /^(try|use|choose) (another|a different|other) (way|method|option)s?$|^(thu |dung |su dung |chon )?(mot )?(cach|phuong thuc|phuong phap|tuy chon) khac$/;
  const PHONE = /^(use |with )?(my |your |a )?phone( number)?$|^(su dung |dung |qua )?(so )?dien thoai$/;
  const APP = /authenticator|pulse|ung dung xac thuc/;
  const isChoice = () => !codeInputs().length && !button(SMS) && !!button(PHONE) && !!button(APP);
  // the page's own words, without its buttons (an SMS page can offer "use the Pulse app" as a button)
  const plainText = () => [...document.querySelectorAll('button, a, [role="button"]')].filter(vis).map(b => fold(txt(b)))
    .filter(t => t.length > 3).reduce((t, w) => t.split(w).join(' '), pageText());
  const isAppCode = () => !/\/mfa-(sms|phone)/i.test(location.pathname) && !!codeInputs().length && APP.test(plainText()) &&
    !/\bsms\b|tin nhan|text message|(sent|texted) (you )?(a|the|your)/.test(plainText());
  const onPickAddress = () => /\/mfa-phone-challenge/i.test(location.pathname);
  // a page WITH a code box is never the "how do you want the code" page (its "Text me again / Call me" links included)
  const isPick = () => onPickAddress() || (!codeInputs().length &&
    (/text or call you|nhan tin hoac goi|goi hoac nhan tin/.test(pageText()) || (!!button(SMS) && !!button(CALL))));
  const isVerifyPage = () => /\/mfa-(phone|sms)-challenge/i.test(location.pathname) || isPick() || isChoice() ||
    /yeu cau xac minh|xac minh bo sung|ma xac minh|additional verification|further verification|verification (is )?required|verification code|verify (that )?(it'?s )?you/
    .test(pageText());
  // on the "how do you want the code" page: the text-message choice in any wording, never the phone call / back / help ones
  const smsButton = () => button(SMS) || (isPick() ? [...document.querySelectorAll('button, a, [role="button"], [role="radio"], label, input[type="submit"], input[type="button"]')]
    .find(b => { const t = fold(txt(b)); return vis(b) && t.length < 60 && /\b(text|sms|message)\b|nhan tin|tin nhan/.test(t) &&
      !/\b(call|voice|whatsapp|another|other|different|help|trouble|back|cancel|resend)\b|goi|cach khac|quay lai|tro giup|huy/.test(t); }) : null);
  const t00 = Date.now(); let missSent = false;
  const labelOf = i => [i.labels?.[0] && txt(i.labels[0]), i.placeholder, i.name, i.id, i.getAttribute('aria-label'), i.autocomplete].join(' ');
  // the code box(es): one box, or 6 one-digit boxes; never the grey "XXXXXXXX7322" phone box
  function codeInputs() {
    const ins = [...document.querySelectorAll('input')].filter(i => vis(i) && !i.disabled && !i.readOnly &&
      !/hidden|password|email|checkbox|radio|submit|button/.test(i.type) && !/x{3,}/i.test((i.value || '') + ' ' + (i.placeholder || '')));
    const boxes = ins.filter(i => i.maxLength === 1);
    if (boxes.length >= 4) return boxes;
    const one = ins.find(i => i.maxLength >= 4 && i.maxLength <= 8) ||
      ins.find(i => /one-time-code/.test(i.autocomplete || '') || i.inputMode === 'numeric') ||
      ins.find(i => /\bma\b|code|chu so|digit|otp|xac minh/.test(fold(labelOf(i))));
    return one ? [one] : [];
  }
  function setVal(i, v) {                       // React-friendly
    const set = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
    i.focus();
    set.call(i, v);
    i.dispatchEvent(new Event('input', { bubbles: true }));
    i.dispatchEvent(new Event('change', { bubbles: true }));
  }

  // 🧹 1.86: the same full-clear button as in the popup, on Booking's sign-in pages (= where a bad session throws the owner)
  if (/^(account|auth|admin)\.booking\.com$/i.test(location.hostname)) {
    const b = document.createElement('button'), T = '🧹 Bị đăng xuất hoài? Xóa sạch cookie';
    let armed = 0;
    b.type = 'button'; b.id = 'hp-clean'; b.textContent = T;
    b.style.cssText = 'position:fixed;left:14px;bottom:14px;z-index:2147483647;background:#b91c1c;color:#fff;border:0;cursor:pointer;' +
      'font:700 14px system-ui,sans-serif;padding:12px 16px;border-radius:10px;box-shadow:0 4px 14px rgba(0,0,0,.3)';
    b.onclick = async e => {
      if (!e.isTrusted) return;                   // only a real click of the owner
      if (Date.now() - armed > 6000) {
        armed = Date.now(); b.textContent = '⚠️ Các web khác cũng bị đăng xuất — bấm lần nữa để xóa';
        setTimeout(() => { if (!b.disabled) b.textContent = T; }, 6000);
        return;
      }
      b.disabled = true; b.textContent = '🧹 Đang xóa…';
      const r = await chrome.runtime.sendMessage({ type: 'clean-now' }).catch(() => null);   // this tab closes meanwhile
      if (r && !r.ok) { b.disabled = false; armed = 0; b.textContent = '❌ Chưa xóa được: ' + r.error; }
    };
    document.documentElement.appendChild(b);
  }

  let label = null;
  function say(t, color) {
    if (!label) {
      label = document.createElement('div');
      label.style.cssText = 'position:fixed;right:14px;bottom:14px;z-index:2147483647;background:#0f172a;color:#fff;' +
        'font:600 13px system-ui,sans-serif;padding:9px 12px;border-radius:10px;max-width:320px;box-shadow:0 4px 14px rgba(0,0,0,.3)';
      document.documentElement.appendChild(label);
    }
    label.style.background = color || '#0f172a';
    label.textContent = '🔐 Hotel Pro: ' + t;
  }

  // ── ⛔ 1.97 (owner Jan 2 2027: Booking locked the account after many failed sign-ins) ──────────────────────────────
  // "wrong password" still on the sign-in page after 45 s, or "your account is locked" → background: no more sign-in
  // tries by itself (loginRetry), one Zalo line that says what to do. Reads the page only, types nothing.
  if (/^(account|auth|admin)\.booking\.com$/i.test(location.hostname)) {
    const LOCKED = /account is (temporarily )?locked|locked your account|account (has been|was) (temporarily )?locked|tai khoan[^.\n]{0,40}(bi|da|tam) (tam )?(thoi )?khoa|khoa tai khoan[^.\n]{0,30}(tam thoi|bao mat)/;
    const WRONG = /mat khau (khong dung|khong chinh xac|sai)|sai mat khau|incorrect password|wrong password|password is incorrect|(combination|password)[^.\n]{0,60}(doesn't|don't|not) match|(combination|password)[^.\n]{0,60}(isn't|not) (right|correct|valid)/;
    let since = 0, was = '';
    const bad = setInterval(() => {
      if (!chrome.runtime?.id) { clearInterval(bad); return; }
      const t = pageText(), why = LOCKED.test(t) ? 'locked' : document.querySelector('input[type="password"]') && WRONG.test(t) ? 'wrong' : '';
      if (why !== was) { was = why; since = Date.now(); return; }
      if (!why || Date.now() - since < (why === 'locked' ? 5000 : 45000)) return;
      clearInterval(bad);
      chrome.runtime.sendMessage({ type: 'login-bad', why }).catch(() => null);
    }, 2000);
  }

  // the owner types the code by hand on this page → nothing is clicked or asked any more
  let byHand = false;
  document.addEventListener('keydown', e => { if (e.isTrusted && codeInputs().includes(e.target)) byHand = true; }, true);

  let smsDone = false, asking = false, otherDone = false, otherAt = 0, again = 0;
  async function step() {
    if (!chrome.runtime?.id || byHand || !isVerifyPage()) return;
    chrome.storage.local.set({ hpMfaAt: Date.now() });       // the password was right: no cookie clearing meanwhile
    if (isChoice()) {                             // "Use authenticator or Pulse app / Use phone number" → the phone
      if (otherDone) return;
      otherDone = true;
      say('đang chọn nhận mã qua số điện thoại…');
      await wait(1000 + Math.random() * 800);
      button(PHONE)?.click();
      setTimeout(() => { otherDone = false; }, 20000);
      return;
    }
    let kind = 'sms';
    if (isAppCode()) {
      const other = button(OTHER), { hpOtherAt } = await chrome.storage.local.get('hpOtherAt');
      // came back here within 3 min = the phone way does not work → the bot asks for the app's code
      if (other && !asking && !(hpOtherAt && Date.now() - hpOtherAt < 180000)) {
        if (!otherAt) otherAt = Date.now();
        const left = (document.hasFocus() ? 25000 : 2000) - (Date.now() - otherAt);       // the owner is looking at it → time to type
        if (left > 0) { if (left > 2000) say('đang hỏi mã app Pulse — tự gõ mã được luôn; ' + Math.ceil(left / 1000) + ' giây nữa máy chuyển sang mã SMS.'); return; }
        await chrome.storage.local.set({ hpOtherAt: Date.now() });
        say('đang chuyển sang nhận mã SMS…');
        other.click();
        return;
      }
      kind = 'app';
    }
    const boxes = onPickAddress() ? [] : codeInputs();   // the pick page only shows the (masked) phone number, no code box
    if (!boxes.length) {                          // step 1: choose "Nhắn tin cho tôi"
      if (smsDone) return;
      const sms = smsButton();
      if (!sms) {                                 // not found → the words of the buttons (nothing else) go to the server log
        if (isPick() && !missSent && Date.now() - t00 > 15000) {
          missSent = true;
          const words = [...document.querySelectorAll('button, a, [role="button"], label')].filter(vis).map(b => txt(b).slice(0, 50)).filter(Boolean).slice(0, 15);
          chrome.runtime.sendMessage({ type: 'api', path: '/api/ext/reveal_miss', body: { booking_id: 'mfa', lang: document.documentElement.lang, html: words.join(' | ') } }).catch(() => null);
        }
        return;
      }
      smsDone = true;
      const { hpSmsAt } = await chrome.storage.local.get('hpSmsAt');
      if (hpSmsAt && Date.now() - hpSmsAt < 180000) {          // asked < 3 min ago → this page asks again when the 3 min are over
        say('đã xin mã SMS cách đây chưa tới 3 phút — chờ chút rồi xin lại.');
        setTimeout(() => { smsDone = false; }, 180000 - (Date.now() - hpSmsAt));
        return;
      }
      // 5 SMS a day at most, and one Chrome profile at a time (the answer in Zalo must belong to ONE code)
      const day = new Date().toDateString(), { hpSmsDay } = await chrome.storage.local.get('hpSmsDay'), n = hpSmsDay?.day === day ? hpSmsDay.n : 0;
      if (n >= 5) { say('hôm nay đã xin 5 mã SMS — dừng để Booking không khóa. Hãy tự bấm.', '#b91c1c'); return; }
      const h = await api({ action: 'hold', nonce: await nonceOf(true), ...await who() });
      if (h?.busy) { say('hồ sơ Chrome kia đang chờ mã — chờ tới lượt…'); setTimeout(() => { smsDone = false; }, 15000); return; }
      await chrome.storage.local.set({ hpSmsAt: Date.now(), hpSmsDay: { day, n: n + 1 } });
      say('đang chọn "Nhắn tin cho tôi"…');
      await wait(1200 + Math.random() * 1000);
      sms.click();
      return;
    }
    if (asking) return;                           // step 2: get the code from Zalo
    asking = true;
    let nonce = await nonceOf(again > 0);
    const r = await api({ action: 'ask', nonce, kind, ...await who() });
    if (r?.busy) { say('hồ sơ Chrome kia đang chờ mã — chờ tới lượt…'); setTimeout(() => { asking = false; }, 15000); return; }
    if (!r?.success) { say('không gửi được yêu cầu tới Hotel Pro: ' + (r?.error || 'lỗi mạng') + ' — nhập mã bằng tay.', '#b91c1c'); return; }
    await chrome.storage.local.set({ hpCodeAskAt: Date.now() });
    say('đã nhờ bot Zalo hỏi mã — trả lời bot bằng mã 6 số trong ' + (kind === 'app' ? 'app Pulse.' : 'SMS.'));
    const t0 = Date.now();
    while (Date.now() - t0 < 600000) {
      await wait(4000);
      const now = codeInputs();
      if (!now.length) return;                    // page moved on (the owner typed it, or it was accepted)
      const g = await api({ action: 'get', nonce });
      if (g?.expired) break;
      if (!g?.code) continue;
      if (now.some(i => (i.value || '').trim())) { say('ô mã đã có chữ (bạn tự nhập?) — không ghi đè.'); return; }
      if (now.length === 1) setVal(now[0], g.code);
      else g.code.split('').slice(0, now.length).forEach((c, k) => setVal(now[k], c));
      say('đã điền mã ' + g.code + ', đang bấm Gửi…', '#15803d');
      await wait(500 + Math.random() * 500);
      const send = button(/^gui$|^submit$|^(submit|verify|confirm) and (sign|log) in$|^(gui|xac minh|xac nhan) va dang nhap$|^verify( code)?$|^xac minh$|^xac nhan$|^tiep tuc$|^tiep theo$|^continue$|^dang nhap$|^confirm$|^next$|^sign in$/);
      if (send) send.click(); else now[0].form?.requestSubmit?.();
      // still here 15 s later = Booking refused the code → asked again ONCE (never the same code twice)
      await wait(15000);
      const left = codeInputs();
      if (left.length && again < 1 && !byHand) { again++; left.forEach(i => setVal(i, '')); asking = false; say('Booking không nhận mã đó — hỏi lại 1 lần.', '#b45309'); }
      else if (left.length) say('mã không đúng 2 lần — dừng lại, hãy nhập bằng tay.', '#b91c1c');
      return;
    }
    say('hết 10 phút chưa có mã — nhập mã bằng tay, hoặc bấm "Gửi lại".', '#b45309');
  }
  const timer = setInterval(() => { step().catch(() => {}); }, 1500);
  setTimeout(() => clearInterval(timer), 30 * 60000);
})();
