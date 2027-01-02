// Talks to the Hotel Pro web app on behalf of the page script.
// Requests go ONLY to your own server — never to Booking.com.

const DEFAULTS = { server: 'https://web-production-8f671.up.railway.app', token: '' };

async function settings() {
  const s = await chrome.storage.sync.get(DEFAULTS);
  return { server: (s.server || DEFAULTS.server).replace(/\/+$/, ''), token: s.token || '' };
}

// ── 📸 Screenshot of the reservation box ─────────────────────────────────────
// Chrome only lets an extension capture a tab right after YOU invoke it (toolbar icon, right-click
// menu or keyboard shortcut — "activeTab"); a button inside the page does not count. So the
// capture is started from those three places. It captures only what is on your screen.
const BOOKING_RE = /^https:\/\/admin\.booking\.com\//;

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: 'hp-shot', title: '📸 Chụp ảnh đặt phòng (gửi khách)', contexts: ['page', 'selection', 'link', 'image'],
    documentUrlPatterns: ['https://admin.booking.com/*'],
  });
});
chrome.contextMenus.onClicked.addListener((info, tab) => { if (info.menuItemId === 'hp-shot') shoot(tab); });
chrome.commands.onCommand.addListener((cmd, tab) => { if (cmd === 'capture-booking') shoot(tab); });

// Always on (owner decision): <all_urls> lets the extension capture when a reservation opens and right
// after Booking's own "Hiển thị số điện thoại" is clicked (those do not grant activeTab).
const AUTO_SHOT_PERMISSION = { origins: ['<all_urls>'] };

async function shoot(tab, auto = false) {
  if (!tab || !BOOKING_RE.test(tab.url || '')) return { success: false, error: 'Mở một đặt phòng trên admin.booking.com trước' };
  const tell = msg => chrome.tabs.sendMessage(tab.id, msg).catch(() => null);
  const prep = await tell({ type: 'shot-prepare', auto });
  if (!prep?.ok) {
    if (!auto) await tell({ type: 'shot-error', error: prep?.error || 'Tải lại trang Booking (F5) rồi thử lại' });
    return { success: false, error: prep?.error };
  }
  await new Promise(r => setTimeout(r, 300));          // let the page settle after scrolling
  try {
    const now = await chrome.tabs.get(tab.id);
    if (!BOOKING_RE.test(now.url || '')) throw new Error('Trang Booking không còn mở');
    const win = await chrome.windows.get(now.windowId);
    let dataUrl = null, guestUrl = null, method = '';
    // 1.71 (owner Dec 7): 2 pictures — the owner's (everything), then the guest's with the private parts HIDDEN on the
    // page (content.js shotHide: commission, IATA, internal note…) — no more white boxes that can land beside the text
    // 1.88: the page moved since it was measured → this picture is worth nothing: stop, content.js takes it again
    let moved = '';
    const hide = async () => { const h = await tell({ type: 'shot-guest' }); if (!h?.ok) moved = h?.error || 'Trang Booking vừa thay đổi'; return h?.ok === true; };
    // 1) the owner is looking at it → the screen picture, as always
    // 1.91 (owner Dec 28 "không có hiện được … phòng loại nào"): only when the whole box fits in the window; a longer box
    // (a guest's note, a low window) → 2) where the tab is made high enough for it
    if (!prep.cut && now.active && win.focused && win.state !== 'minimized') {
      try { dataUrl = await chrome.tabs.captureVisibleTab(now.windowId, { format: 'png' }); method = 'screen'; } catch (e) {}
      if (dataUrl && await hide()) {
        await new Promise(r => setTimeout(r, 650));          // Chrome allows 2 screen pictures a second
        const still = await chrome.tabs.get(tab.id).catch(() => null);
        if (still?.active) { try { guestUrl = await chrome.tabs.captureVisibleTab(now.windowId, { format: 'png' }); } catch (e) {} }
        if (!guestUrl) guestUrl = (await cdpShot(tab.id))?.full || null;   // (content.js draws it from the page if still none)
      }
    }
    // 2) 1.49 (owner Nov 22 "tôi vẫn tin vào hình ảnh hơn"): Chrome draws the tab itself (DevTools protocol) — a REAL
    //    picture without the screen: window behind other apps / not focused / locked PC. Tested Nov 22 (Chrome 157):
    //    always works while the tab is the front tab of a NOT minimized window; minimized = never.
    if (!dataUrl) { const r = await cdpBox(tab.id, prep, tell, auto, 'cdp'); if (r) return r; }
    // 3) still nothing (minimized window / a tab behind another tab): bring it up WITHOUT taking the focus for half a
    //    second, take the picture, put everything back
    if (!dataUrl) {
      const prev = (await chrome.tabs.query({ windowId: now.windowId, active: true }))[0];
      const wasMin = win.state === 'minimized';
      try {
        if (wasMin) await chrome.windows.update(now.windowId, { state: 'normal', focused: false });
        if (!now.active) await chrome.tabs.update(tab.id, { active: true });
        await new Promise(r => setTimeout(r, 600));
        const r = await cdpBox(tab.id, prep, tell, auto, 'cdp-front'); if (r) return r;
      } finally {
        if (!now.active && prev && prev.id !== tab.id) chrome.tabs.update(prev.id, { active: true }).catch(() => {});
        if (wasMin) chrome.windows.update(now.windowId, { state: 'minimized' }).catch(() => {});
      }
    }
    if (!dataUrl) throw new Error('Chrome không vẽ được tab này');
    if (moved) throw new Error(moved);
    const saved = await tell({ type: 'shot-image', dataUrl, guestUrl, auto, method });
    if (saved && !saved.ok) return { success: false, error: saved.error || 'Ảnh chưa lưu được' };   // 1.85: → drawn from the page
    return { success: true, method };
  } catch (e) {
    await tell({ type: 'shot-error', error: 'Không chụp được: ' + e.message, auto });
    return { success: false, error: e.message };
  }
}
// One real picture through the DevTools protocol (permission "debugger"): attach, Page.captureScreenshot, detach at
// once (Chrome shows its "đang gỡ lỗi" bar only while attached). Only this command — nothing is read or run on the page.
// (the reservation box itself: cdpBox above)
let cdpBusy = false;
// 1.96 💲 (owner Dec 31: "bấm xong rồi qua một cái tab khác luôn mà vẫn chạy"): Chrome draws nothing in a tab behind another one, so
// Booking's price window never opens there. While bkprice.js works, its own tab is told it is still in front; nothing is clicked here.
const priceTabs = new Map();                                  // tab id → safety timer
async function priceAwake(tabId, on) {
  const t = { tabId };
  clearTimeout(priceTabs.get(tabId));
  if (!on) { if (priceTabs.delete(tabId) && tabId !== calDbgTab) { try { await chrome.debugger.detach(t); } catch (e) {} } return { ok: true }; }
  try { await chrome.debugger.attach(t, '1.3'); } catch (e) { if (!/already attached/i.test(e.message || '')) { priceTabs.delete(tabId); return { ok: false }; } }
  priceTabs.set(tabId, setTimeout(() => priceAwake(tabId, false), 4 * 60000));
  try { await chrome.debugger.sendCommand(t, 'Emulation.setFocusEmulationEnabled', { enabled: true }); return { ok: true }; } catch (e) { await priceAwake(tabId, false); return { ok: false }; }
}
// 1.92 (owner Dec 28: the room type was below the window's edge): the reservation box in one real picture whatever the
// window's size. The tab is drawn as if it were high enough (Emulation: same width, height = the box, 2x pixels; a clip
// beyond the window made Chrome drop the scroll bar → the page got 15 px wider → refused), the box measured again,
// 2 pictures taken + checked + saved, then the tab is as before. null = Chrome cannot draw this tab.
async function cdpBox(tabId, prep, tell, auto, method) {
  if (cdpBusy) return null;
  cdpBusy = true;
  const t = { tabId }, mine = tabId === calDbgTab || priceTabs.has(tabId);
  const cmd = (name, args) => Promise.race([chrome.debugger.sendCommand(t, name, args).catch(() => null), new Promise(res => setTimeout(() => res(null), 4000))]);
  const cap = async () => { const r = await cmd('Page.captureScreenshot', { format: 'png' }); return r?.data ? 'data:image/png;base64,' + r.data : null; };
  const pause = ms => new Promise(r => setTimeout(r, ms));
  try {
    if (!mine) { try { await chrome.debugger.attach(t, '1.3'); } catch (e) { if (!/already attached/i.test(e.message || '')) return null; } }
    let p = prep;
    for (let n = 0; n < 3 && (n === 0 || p.cut); n++) {
      await tell({ type: 'shot-error', auto: true });                     // forget the last measure
      await cmd('Emulation.setDeviceMetricsOverride', { width: p.vw, height: Math.max(p.vh, p.need), deviceScaleFactor: 2, mobile: false });
      await pause(500);
      p = await tell({ type: 'shot-prepare', auto });
      if (!p?.ok) return { success: false, error: p?.error || 'Trang Booking vừa thay đổi' };
    }
    await pause(300);
    const full = await cap();
    if (!full) return null;
    const h = await tell({ type: 'shot-guest' });
    if (!h?.ok) throw new Error(h?.error || 'Trang Booking vừa thay đổi');
    await pause(200);
    const guest = await cap();
    const saved = await tell({ type: 'shot-image', dataUrl: full, guestUrl: guest, auto, method });
    return saved?.ok ? { success: true, method } : { success: false, error: saved?.error || 'Ảnh chưa lưu được' };
  } catch (e) {
    await tell({ type: 'shot-error', error: 'Không chụp được: ' + e.message, auto });
    return { success: false, error: e.message };
  } finally {
    await cmd('Emulation.clearDeviceMetricsOverride', {});
    if (!mine) { try { await chrome.debugger.detach(t); } catch (e) {} }
    cdpBusy = false;
  }
}
async function cdpShot(tabId) {
  if (cdpBusy) return null;
  cdpBusy = true;
  const t = { tabId }, mine = tabId === calDbgTab || priceTabs.has(tabId);        // 1.79: a calendar job holds DevTools → never detach it here
  const cap = async () => {
    const r = await Promise.race([chrome.debugger.sendCommand(t, 'Page.captureScreenshot', { format: 'png' }).catch(() => null),
                                  new Promise(res => setTimeout(() => res(null), 4000))]);
    return r?.data ? 'data:image/png;base64,' + r.data : null;
  };
  try {
    if (!mine) { try { await chrome.debugger.attach(t, '1.3'); } catch (e) { if (!/already attached/i.test(e.message || '')) return null; } }
    const full = await cap();
    if (!full) return null;
    return { full };
  } finally {
    if (!mine) { try { await chrome.debugger.detach(t); } catch (e) {} }
    cdpBusy = false;
  }
}
// 1.79 🏷️ (owner Dec 13 23:19 "không thấy ngày 2026-12-14 trong lịch chọn ngày"): Booking's date-range calendar opens only
// on a REAL click (a script click does not focus the field). While bkcal.js fills the "Ngày & giá" panel it asks for
// DevTools on its own tab ('on'), real left clicks at CSS-pixel points of the page ('click'), then 'off'. Only the tab of
// the running calendar job (hpCal), only clicks.
let calDbgTab = null;
async function calDbg(msg, tabId) {
  const t = { tabId };
  const { hpCal } = await chrome.storage.local.get('hpCal');
  if (!hpCal || hpCal.tabId !== tabId) return { ok: false };
  if (msg.op === 'on') {
    try { await chrome.debugger.attach(t, '1.3'); } catch (e) { if (!/already attached/i.test(e.message || '')) return { ok: false, error: e.message }; }
    calDbgTab = tabId;
    return { ok: true };
  }
  if (msg.op === 'off') {
    if (calDbgTab === tabId) { calDbgTab = null; try { await chrome.debugger.detach(t); } catch (e) {} }
    return { ok: true };
  }
  // 1.80: real keys (Enter / Tab / select all) and typing into the focused field — the date field of the panel only
  if (msg.op === 'key' && calDbgTab === tabId && /^(Enter|Tab|SelectAll|Escape)$/.test(msg.key || '')) {
    const K = { Enter: { key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13, text: '\r' }, Tab: { key: 'Tab', code: 'Tab', windowsVirtualKeyCode: 9 },
                SelectAll: { key: 'a', code: 'KeyA', windowsVirtualKeyCode: 65, modifiers: 2, commands: ['selectAll'] },
                Escape: { key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 } }[msg.key];   // 1.83: close Booking's popover = cancel
    try {
      const { text, ...up } = K;
      await chrome.debugger.sendCommand(t, 'Input.dispatchKeyEvent', { type: text ? 'keyDown' : 'rawKeyDown', ...K });
      await chrome.debugger.sendCommand(t, 'Input.dispatchKeyEvent', { type: 'keyUp', ...up });
      return { ok: true };
    } catch (e) { return { ok: false, error: e.message }; }
  }
  if (msg.op === 'text' && calDbgTab === tabId && /^(\d{1,9}|[\d\s—–-]{10,40})$/.test(msg.text || '')) {   // 1.83: also a price / rooms number
    try { await chrome.debugger.sendCommand(t, 'Input.insertText', { text: msg.text }); return { ok: true }; } catch (e) { return { ok: false, error: e.message }; }
  }
  // 1.81: drag on Booking's calendar grid (the selection's blue grip → the last day): press, move in steps, release
  if (msg.op === 'drag' && calDbgTab === tabId && [msg.x1, msg.y1, msg.x2, msg.y2].every(Number.isFinite)) {
    const ev = (p) => chrome.debugger.sendCommand(t, 'Input.dispatchMouseEvent', p);
    try {
      await ev({ type: 'mouseMoved', x: msg.x1, y: msg.y1, button: 'none', buttons: 0 });
      await ev({ type: 'mousePressed', x: msg.x1, y: msg.y1, button: 'left', buttons: 1, clickCount: 1 });
      for (let i = 1; i <= 8; i++) {
        await new Promise(r => setTimeout(r, 50));
        await ev({ type: 'mouseMoved', x: Math.round(msg.x1 + (msg.x2 - msg.x1) * i / 8), y: Math.round(msg.y1 + (msg.y2 - msg.y1) * i / 8), button: 'left', buttons: 1 });
      }
      await new Promise(r => setTimeout(r, 80));
      await ev({ type: 'mouseReleased', x: msg.x2, y: msg.y2, button: 'left', buttons: 0, clickCount: 1 });
      return { ok: true };
    } catch (e) { return { ok: false, error: e.message }; }
  }
  if (msg.op === 'move' && calDbgTab === tabId && Number.isFinite(msg.x) && Number.isFinite(msg.y)) {
    try {
      await chrome.debugger.sendCommand(t, 'Input.dispatchMouseEvent', { type: 'mouseMoved', x: msg.x, y: msg.y, button: 'none', buttons: 0 });
      return { ok: true };
    } catch (e) { return { ok: false, error: e.message }; }
  }
  if (msg.op === 'click' && calDbgTab === tabId && Number.isFinite(msg.x) && Number.isFinite(msg.y)) {
    const at = { x: msg.x, y: msg.y };
    const send = (p) => chrome.debugger.sendCommand(t, 'Input.dispatchMouseEvent', { ...at, ...p });
    try {
      await send({ type: 'mouseMoved', button: 'none', buttons: 0 });
      await send({ type: 'mousePressed', button: 'left', buttons: 1, clickCount: 1 });
      await new Promise(r => setTimeout(r, 60));
      await send({ type: 'mouseReleased', button: 'left', buttons: 0, clickCount: 1 });
      return { ok: true };
    } catch (e) { return { ok: false, error: e.message }; }
  }
  return { ok: false };
}
chrome.debugger.onDetach.addListener((src) => { if (src.tabId === calDbgTab) calDbgTab = null; clearTimeout(priceTabs.get(src.tabId)); priceTabs.delete(src.tabId); });

// ── ⏰ Every morning (owner, 17/11/2026): open Booking's home page at 7:00 and let "▶ Mở từng khách"
// run by itself on the "Khách đến" list. PC off at 7:00 → it runs as soon as Chrome starts that day.
// Uses the owner's own open Booking session; never logs in. Login page (1.24) → the Zalo bot tells the owner,
// and as soon as the owner has signed in (any admin.booking.com page loads) the run starts by itself.
// 1.31 (owner 17/11/2026: 2 Booking accounts): each Chrome profile = one Booking account, with its own run time
// (popup "Giờ chạy", chrome.storage.local hpMorningAt, default 07:00) and name (hpAccount, shown in the Zalo messages).
// 1.33: open the overview of ALL properties (admin.booking.com/ opens the last property's home)
const GROUP_URL = 'https://admin.booking.com/hotel/hoteladmin/groups/home/index.html';
const today = () => new Date().toLocaleDateString('sv');          // YYYY-MM-DD, local time
async function morningTime() {
  const { hpMorningAt } = await chrome.storage.local.get('hpMorningAt');
  const m = /^(\d{1,2}):(\d{2})$/.exec(hpMorningAt || '');
  return m ? [Math.min(23, +m[1]), Math.min(59, +m[2])] : [7, 0];
}
async function scheduleMorning() {
  const [h, mi] = await morningTime();
  const next = new Date(); next.setHours(h, mi, 0, 0);
  if (next <= new Date()) next.setDate(next.getDate() + 1);
  chrome.alarms.create('hp-morning', { when: next.getTime() });
}
chrome.storage.onChanged.addListener((ch, area) => { if (area === 'local' && ch.hpMorningAt) scheduleMorning(); });
// 1.35: keep Windows awake from the extension itself while the morning run works (a PC woken by a timer goes back
// to sleep after ~2 min; this works in the owner's locked session too). Released 45 min later.
function stayAwake(minutes = 45) {
  try { chrome.power.requestKeepAwake('system'); } catch (e) {}
  chrome.alarms.create('hp-awake-off', { when: Date.now() + minutes * 60000 });
}
// 1.37: Chrome may be running with NO window (background mode, started by the task "HotelPro Giu Chrome" with
// --no-startup-window, or the owner closed every window) → a tab needs a window: open a minimized one.
// 1.38 (Nov 19: profile Booking2 had no window at 7:00 → no tab, the day counted as done): every way is tried.
// 1.49 (owner Nov 22: pictures need the guest drawn): a run opens in its OWN normal window that does not take the focus
// (was: a background tab / a minimized window — Chrome does not draw those, so no real picture)
async function openTab(url, active = false) {
  try { return (await chrome.windows.create({ url, focused: !!active, state: 'normal', width: 1280, height: 900 })).tabs[0]; } catch (e) {}
  try { return (await chrome.windows.create({ url, focused: !!active })).tabs[0]; } catch (e) {}
  return await chrome.tabs.create({ url, active });
}
// The morning run of the day. `force` = the watchdog (pendingCheck) retries a morning that never really began:
// no tab, tab closed, Chrome started late, the 7:00 alarm missed. hpMorningGo (content.js) = it began.
// 1.93: the tab of the automatic run — content.js autoMorning starts in this tab only
const autoTab = id => chrome.storage.local.set({ hpAutoTab: id });
async function morningRun(force = false) {
  const st = await chrome.storage.local.get(['hpLastMorning', 'hpMorningTry', 'hpBlockUntil']);
  if (st.hpBlockUntil && Date.now() < st.hpBlockUntil) return;     // 1.53 Booking block → wait
  const [h, mi] = await morningTime(), now = new Date();
  if (now.getHours() * 60 + now.getMinutes() < h * 60 + mi) return;
  if (!force && st.hpLastMorning === today()) return;
  const n = st.hpMorningTry?.day === today() ? st.hpMorningTry.n + 1 : 1;
  stayAwake();
  await chrome.storage.local.set({ hpLastMorning: today(), hpAutoRunUntil: Date.now() + 10 * 60000, hpMorningTry: { day: today(), n } });
  let tab;
  try { tab = await openTab(GROUP_URL, false); await autoTab(tab.id); } catch (e) {
    await chrome.storage.local.set({ hpAutoRunUntil: 0 });      // no tab → the 1-minute watchdog tries again
    return;
  }
  setTimeout(() => checkSignedOut(tab.id), 25000);
}
const isSignIn = url => !/^https:\/\/admin\.booking\.com\//i.test(url || '') || /sign-?in|login/i.test(url || '');
async function checkSignedOut(tabId) {
  let tab;
  try { tab = await chrome.tabs.get(tabId); } catch (e) { return; }  // tab closed
  if (!isSignIn(tab.url)) return;
  await chrome.storage.local.set({ hpWaitLogin: Date.now() + 8 * 3600000 });
  // 1.25: the owner's Tampermonkey script (tools/tu-dong-dang-nhap) usually signs in by itself within a minute →
  // only tell the owner on Zalo if the tab is STILL on the sign-in page 2 minutes later (CAPTCHA, wrong password)
  // 1.28: as an alarm (a service worker can be stopped during a long setTimeout)
  await chrome.storage.local.set({ hpSignTab: tabId });
  chrome.alarms.create('hp-signout', { when: Date.now() + 120000 });
}
async function signedOutAlert() {
  const { hpSignTab, hpWaitLogin, hpCodeAskAt } = await chrome.storage.local.get(['hpSignTab', 'hpWaitLogin', 'hpCodeAskAt']);
  let tab;
  try { tab = await chrome.tabs.get(hpSignTab); } catch (e) { return; }
  if (!hpWaitLogin || !isSignIn(tab.url)) return;          // signed in meanwhile → the run has started
  if (hpCodeAskAt && Date.now() - hpCodeAskAt < 600000) return;   // verify.js is already asking for the SMS code
  await loginSay('out');
}
// 1.97 (owner Jan 2 2027): which account + why ('out' | 'wrong' | 'locked' | 'in'); the server says each thing once per 3 h
async function loginSay(why) {
  const { hpAccount, hpPid, hpHotels } = await chrome.storage.local.get(['hpAccount', 'hpPid', 'hpHotels']);
  if (why !== 'in') await chrome.storage.local.set({ hpSaidOut: Date.now() });
  await apiCall('/api/ext/login_needed', { why, account: hpAccount || '', pid: hpPid || '', hotels: hpHotels || [] }).catch(() => {});
}
// 1.97: Booking said "wrong password" / "account locked" (verify.js read it) → Booking is not reopened by itself any more until
// somebody is signed in again (an extranet page with its session number), one day at most.
const LOGIN_STOP_MS = 24 * 3600000;
async function loginBad(why) {
  const { hpLoginStop: s, hpWaitLogin } = await chrome.storage.local.get(['hpLoginStop', 'hpWaitLogin']);
  await chrome.storage.local.set({ hpLoginStop: { why, at: Date.now() }, ...(hpWaitLogin ? {} : { hpWaitLogin: Date.now() + 8 * 3600000 }) });
  if (!s || s.why !== why || Date.now() - s.at > 3 * 3600000) await loginSay(why);
}
chrome.tabs.onUpdated.addListener(async (tabId, info, tab) => {
  if (info.status !== 'complete' || isSignIn(tab.url) || !/[?&]ses=\w/.test(tab.url || '') || /[?&]logout=1/.test(tab.url)) return;
  const { hpLoginStop, hpSaidOut } = await chrome.storage.local.get(['hpLoginStop', 'hpSaidOut']);
  if (!hpLoginStop && !hpSaidOut) return;
  await new Promise(r => setTimeout(r, 4000));                             // signed out → this page moves on to the sign-in page
  try { const t = await chrome.tabs.get(tabId); if (isSignIn(t.url) || /[?&]logout=1/.test(t.url)) return; } catch (e) { return; }
  await chrome.storage.local.remove(['hpLoginStop', 'hpSaidOut', 'hpMfaAt']);
  await loginSay('in');
});
// The owner signed in after the bot's message → start the morning run on the first Booking page that loads
chrome.tabs.onUpdated.addListener(async (tabId, info, tab) => {
  if (info.status !== 'complete' || isSignIn(tab.url)) return;
  const { hpWaitLogin, hpRunBusy, hpFetch, hpMonth, hpCleanBack } = await chrome.storage.local.get(['hpWaitLogin', 'hpRunBusy', 'hpFetch', 'hpMonth', 'hpCleanBack']);
  if (!hpWaitLogin) return;
  await chrome.storage.local.remove('hpWaitLogin');
  if (Date.now() > hpWaitLogin || hpCleanBack?.tabId === tabId) return;      // 1.87: 🧹 signed in again → not the whole day's run
  // 1.36: signed in again in the middle of a run / a new-guest tab → that tab carries on by itself (content.js)
  if ((hpRunBusy && Date.now() - hpRunBusy < 180000) || hpFetch?.tabId === tabId || (hpMonth?.one && hpMonth.tabId === tabId)) return;
  await chrome.storage.local.set({ hpAutoRunUntil: Date.now() + 10 * 60000 });
  // 1.93 (owner Dec 29 "web nhảy lộn xộn"): signed in by hand in the owner's own tab → that tab stays where it is, the run
  // goes to the extension's own tab (the one still on the sign-in page, else a new window behind)
  const { hpSignTab } = await chrome.storage.local.get('hpSignTab');
  if (tabId !== hpSignTab) {
    let own = null;
    try { if (isSignIn((await chrome.tabs.get(hpSignTab)).url)) own = await chrome.tabs.update(hpSignTab, { url: GROUP_URL }); } catch (e) {}
    try { if (!own) own = await openTab(GROUP_URL, false); await autoTab(own.id); } catch (e) { await chrome.storage.local.set({ hpAutoRunUntil: 0 }); }
    return;
  }
  await autoTab(tabId);
  const home = GROUP_URL;
  if (/\/hotel\/hoteladmin\/(extranet_ng\/manage\/home|groups\/)/i.test(tab.url)) chrome.tabs.sendMessage(tabId, { type: 'hp-morning-start' }).catch(() => {});
  else chrome.tabs.update(tabId, { url: home });       // home page shows the "Khách đến" list
});
chrome.runtime.onInstalled.addListener(scheduleMorning);
// 1.44 (owner Nov 19: the two profiles swapped Booking accounts): forget the learnt properties ONCE, relearnt from the
// pages this profile opens next (overview / property home)
chrome.runtime.onInstalled.addListener(async () => {
  const { hpHotelsReset } = await chrome.storage.local.get('hpHotelsReset');
  if (hpHotelsReset !== '1.44') await chrome.storage.local.set({ hpHotels: [], hpHotelsReset: '1.44' });
});
chrome.runtime.onStartup.addListener(() => { scheduleMorning(); setTimeout(morningRun, 60000); });   // + watchdog below
// ── 🔄 Tự nạp lại khi file trên đĩa đổi (1.29, owner 17/11/2026: "cập nhật là đồng bộ theo luôn") ──────────────
// Main PC: Chrome loads the extension straight from the project folder (git changes it). Other PCs: the hourly task
// "HotelPro Cap Nhat" (tools/cai-dat/cap-nhat.ps1) copies the new files into %LOCALAPPDATA%\HotelPro. Either way the
// manifest on disk gets a new version → reload. Never during a run (hpRunBusy < 3 min) or the 7:00 start window.
async function selfUpdate() {
  try {
    const m = await (await fetch(chrome.runtime.getURL('manifest.json'), { cache: 'no-store' })).json();
    if (!m.version || m.version === chrome.runtime.getManifest().version) return;
    const { hpAutoRunUntil, hpRunBusy, hpFetch, hpCal } = await chrome.storage.local.get(['hpAutoRunUntil', 'hpRunBusy', 'hpFetch', 'hpCal']);
    if ((hpAutoRunUntil && Date.now() < hpAutoRunUntil) || (hpRunBusy && Date.now() - hpRunBusy < 180000)) return;
    if (hpFetch && Date.now() - hpFetch.at < 12 * 60000) return;      // a new-guest fetch is open
    if (hpCal && Date.now() - hpCal.at < 12 * 60000) return;          // 1.83: a 🏷️ calendar job is running (Lưu → reload → check)
    chrome.runtime.reload();
    return true;
  } catch (e) {}
}
// 1.50 (Nov 22: 1.48 + 1.49 never loaded — both profiles stayed on 1.47 from 0:17 to noon): this line runs at EVERY
// wake of the service worker, and alarms.create with the same name RESTARTS the alarm. The worker sleeps after ~30 s and
// 'hp-pending' wakes it every minute → the 5-minute alarm was pushed back every minute and never fired. Create an
// alarm only when it is missing; selfUpdate also runs before each new-guest check (below).
function ensureAlarm(name, periodInMinutes) {
  chrome.alarms.get(name).then(a => { if (!a || a.periodInMinutes !== periodInMinutes) chrome.alarms.create(name, { periodInMinutes }); })
    .catch(() => chrome.alarms.create(name, { periodInMinutes }));
}
ensureAlarm('hp-selfupdate', 5);
// written in THIS script (getManifest() would give the new manifest even when the script is an old cached copy);
// tests/test_parsers.py checks it equals manifest.json
const BG_VER = '1.97.0';
// 1.51: the popup / options page asks which version the BACKGROUND runs (Nov 22: after a Chrome restart the manifest
// was new but Chrome kept the cached 1.47 background script — only a reload replaces it)
chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg?.type === 'bg-ver') { sendResponse({ ver: BG_VER }); return false; }
});

// ── 📥 Khách đặt trong ngày (1.36, owner 18/11/2026) ─────────────────────────────────────────────────────────────
// Booking's mail → server (p17) knows the new guest's number + property. Every minute (only while this PC is awake
// and Chrome open — no extra wake-ups, owner: "Zalo tự báo mà") ask the server for today's new guests of the
// properties of THIS profile's Booking account; open them in a background tab (content.js fetchJob: save + phone),
// then one Zalo line and the tab closes. The morning run of the day comes first. Each guest is tried 3 times at most.
async function apiCall(path, body) {
  const { server, token } = await settings();
  const res = await fetch(server + path, {
    method: body ? 'POST' : 'GET', signal: AbortSignal.timeout(30000),
    headers: { 'Content-Type': 'application/json', 'X-Hotel-Token': token },
    body: body ? JSON.stringify(body) : undefined,
  });
  return res.json();
}
// 1.66 (owner Dec 4: signed out at 15:33, the sign-in stuck on the phone page → NOTHING fetched until the owner opened
// Booking at 21:14, and that fresh page needed the password only): while signed out, open Booking afresh 15 min after the
// sign-out, then 30 min, 1 h, 2 h later (4 a day at most, 6:00–23:00). Signed in → onUpdated above starts the run.
const LOGIN_WAITS = [15, 30, 60, 120];
async function loginRetry(waitUntil) {
  const { hpLoginTry, hpCodeAskAt, hpSignTab, hpLoginStop, hpMfaAt } = await chrome.storage.local.get(['hpLoginTry', 'hpCodeAskAt', 'hpSignTab', 'hpLoginStop', 'hpMfaAt']);
  if (hpLoginStop && Date.now() - hpLoginStop.at < LOGIN_STOP_MS) return;    // 1.97: wrong password / locked → never try again by itself
  const n = hpLoginTry?.day === today() ? hpLoginTry.n : 0, h = new Date().getHours();
  const last = Math.max(waitUntil - 8 * 3600000, hpLoginTry?.at || 0);       // hpWaitLogin = the sign-out + 8 h
  if (n >= LOGIN_WAITS.length || h < 6 || h >= 23 || Date.now() - last < LOGIN_WAITS[n] * 60000) return;
  if (hpCodeAskAt && Date.now() - hpCodeAskAt < 600000) return;              // the bot is waiting for the SMS code
  await chrome.storage.local.set({ hpLoginTry: { day: today(), n: n + 1, at: Date.now() } });
  await chrome.storage.local.remove('hpFetch');                              // the run after the sign-in fetches every guest
  stayAwake(10);
  // 1.97: stuck at the verification code = not a bad cookie; clearing would make this PC a stranger to Booking again
  if (n >= 1 && !(hpMfaAt && Date.now() - hpMfaAt < 6 * 3600000)) await loginClean();
  let tab = null;
  try { if (isSignIn((await chrome.tabs.get(hpSignTab)).url)) tab = await chrome.tabs.update(hpSignTab, { url: GROUP_URL }); } catch (e) {}
  if (!tab) tab = await openTab(GROUP_URL, false);
  await chrome.storage.local.set({ hpSignTab: tab.id });
  chrome.alarms.create('hp-signout', { when: Date.now() + 120000 });         // still signed out → tell the owner again
}
// 1.95 (owner Dec 31: "nếu mà bị lỗi cookie thì phải xử lý được"): still signed out at the 2nd fresh try (~50 min) = the
// sign-in itself may be stuck on a bad cookie → the full clear before Booking is opened again. Never while the owner is
// on Booking's sign-in page, never twice in 5 hours.
async function loginClean() {
  try {
    if (!(await cleanAllowed())) return;
    const [cur] = await chrome.tabs.query({ active: true, lastFocusedWindow: true });
    if (cur && SIGN_RE.test(cur.url || '') && (await chrome.windows.get(cur.windowId)).focused) return;
    await cleanCount();
    await clearWeb();
    await cleanReport('done');
  } catch (e) {}
}
async function pendingCheck() {
  const st = await chrome.storage.local.get(['hpLastMorning', 'hpAutoRunUntil', 'hpRunBusy', 'hpFetch', 'hpHotels', 'hpAccount',
    'hpWaitLogin', 'hpResetJob', 'hpMorningGo', 'hpMorningTry', 'hpBlockUntil']);
  if (st.hpResetJob) return;
  // 1.68 (owner Dec 5): "Lấy khách hôm nay / ngày mai" tapped by hand works also while the automatic fetching is stopped
  // (signed out / Booking block): Booking is opened at once, the sign-in script signs in, the list is read
  if (st.hpWaitLogin || (st.hpBlockUntil && Date.now() < st.hpBlockUntil)) {
    try { MAI = (await apiCall('/api/ext/chat_jobs', { hotels: st.hpHotels || [], take: false }))?.mai || null; } catch (e) { MAI = null; }
    if (await maiCheck(st.hpHotels || [])) return;
  }
  if (st.hpBlockUntil && Date.now() < st.hpBlockUntil) return;     // 1.53 Booking block → no sign-in/out loop
  if (st.hpWaitLogin) { await loginRetry(st.hpWaitLogin); return; }
  if ((st.hpAutoRunUntil && Date.now() < st.hpAutoRunUntil) || (st.hpRunBusy && Date.now() - st.hpRunBusy < 180000)) return;
  if (st.hpFetch) {
    if (Date.now() - st.hpFetch.at < 12 * 60000) { try { await chrome.tabs.get(st.hpFetch.tabId); return; } catch (e) {} }
    try { await chrome.tabs.remove(st.hpFetch.tabId); } catch (e) {}           // stuck / closed → next try
    await chrome.storage.local.remove('hpFetch');
  }
  // 1.38 watchdog (owner Nov 19 "hôm nay hệ thống không tự chạy"): the morning run never really began → run it again,
  // 3 tries at most, until 4 hours after its time. New guests wait for it (they are part of it anyway).
  if (st.hpMorningGo !== today() && !(st.hpMorningTry?.day === today() && st.hpMorningTry.n >= 3)) {
    const [h, mi] = await morningTime(), now = new Date(), m = now.getHours() * 60 + now.getMinutes();
    if (m >= h * 60 + mi && m < h * 60 + mi + 240) { await morningRun(true); return; }
  }
  if (await chatCheck(st.hpHotels || [])) return;   // 📩 1.58: a "Hỏi WhatsApp" tapped on the phone comes first
  if (await calCheck(st.hpHotels || [])) return;    // 🏷️ 1.73: "Giá & phòng Booking" confirmed on the phone / computer
  if (await maiCheck(st.hpHotels || [])) return;    // 📥 1.67: "Lấy khách ngày mai" tapped on the phone / computer
  if (st.hpLastMorning !== today()) return;
  const hotels = st.hpHotels || [];
  if (!hotels.length) return;
  if (await monthCheck(hotels)) return;             // 📅 1.55: the whole month's list, once a day (open properties only)
  let r;
  // 1.43: this Chrome profile's own id — a guest saved WITHOUT a phone here is retried by ANOTHER profile at once
  // (owner Nov 19: Booking shows phone numbers only in the old profile 'Lộc', not in a new one)
  let { hpPid } = await chrome.storage.local.get('hpPid');
  if (!hpPid) { hpPid = crypto.randomUUID(); await chrome.storage.local.set({ hpPid }); }
  try { r = await apiCall('/api/ext/pending', { hotels, take: true, account: st.hpAccount || '', pid: hpPid,
                                                ver: chrome.runtime.getManifest().version }); } catch (e) { return; }
  if (!r?.items?.length) return;
  stayAwake(20);
  // 1.42 (owner Nov 19): a retry (the phone did not show in a hidden tab) opens in a VISIBLE window so Booking draws it
  let tab = null;
  if (r.items.some(i => i.retry)) { try { tab = (await chrome.windows.create({ url: GROUP_URL, focused: true, state: 'normal' })).tabs[0]; } catch (e) {} }
  if (!tab) tab = await openTab(GROUP_URL, false);
  await chrome.storage.local.set({ hpFetch: { at: Date.now(), tabId: tab.id, items: r.items } });
  setTimeout(() => checkSignedOut(tab.id), 25000);
}
// 📩 1.58 Hỏi WhatsApp từ điện thoại (owner Nov 27): the owner taps "Hỏi WhatsApp" on /moi for a guest without a
// number → the server keeps ONE job per tap → the profile whose Booking account has that property opens the reservation
// (content.js chatJob) in a visible window, types the 'Xin số …' message into Booking's chat box and presses Gửi,
// reports /api/ext/chat_done (→ Zalo) and the tab closes. One job at a time; a stuck tab is closed after 6 minutes.
let MAI = null;                                      // 1.67: the 'ngày mai' request that came with the last chat_jobs answer
async function chatCheck(hotels) {
  MAI = null;
  const { hpChat } = await chrome.storage.local.get('hpChat');
  if (hpChat) {
    if (Date.now() - hpChat.at < 6 * 60000) { try { await chrome.tabs.get(hpChat.tabId); return true; } catch (e) {} }
    try { await chrome.tabs.remove(hpChat.tabId); } catch (e) {}
    await chrome.storage.local.remove('hpChat');
  }
  if (!hotels.length) return false;
  let r, { hpPid } = await chrome.storage.local.get('hpPid');
  try { r = await apiCall('/api/ext/chat_jobs', { hotels, pid: hpPid || '' }); } catch (e) { return false; }
  MAI = r?.mai || null;
  const job = r?.jobs?.[0];
  if (!job) return false;
  stayAwake(10);
  let tab = null;
  try { tab = (await chrome.windows.create({ url: GROUP_URL, focused: true, state: 'normal' })).tabs[0]; } catch (e) {}
  if (!tab) tab = await openTab(GROUP_URL, true);
  await chrome.storage.local.set({ hpChat: { at: Date.now(), tabId: tab.id, job } });
  return true;
}
// 🏷️ 1.73 Giá & phòng Booking (owner Dec 13): ONE job the owner confirmed on /moi or /may-tinh (price / Mở-Đóng / Phòng
// trống of one room type for some days, or only "read the calendar") → the profile whose Booking account has that property
// opens the calendar in a visible window; bkcal.js fills the "Ngày & giá" panel, presses Lưu, reloads, reads the grid back,
// reports /api/ext/bkcal_done (→ Zalo) and the tab closes. One job at a time; a stuck tab is closed after 9 minutes.
// 1.78 (owner Dec 13 "tốc độ đọc khá là chậm" — read jobs waited 21 s … 3 min for the 1-minute check, behind a new-guest
// tab that may stay 12 min): its own 30-second alarm 'hp-cal' (below), not behind the other jobs; the calendar page is
// opened straight away (no group overview first); a read tab is given up after 3 min (a price job after 9).
let calBusy = false;
async function calCheck(hotels) {
  if (calBusy) return true;
  calBusy = true;
  try { return await calCheck2(hotels); } finally { calBusy = false; }
}
async function calCheck2(hotels) {
  const { hpCal } = await chrome.storage.local.get('hpCal');
  if (hpCal) {
    if (Date.now() - hpCal.at < (hpCal.job?.kind === 'read' ? 3 : hpCal.job?.kind === 'pub' ? 11 : 9) * 60000) { try { await chrome.tabs.get(hpCal.tabId); return true; } catch (e) {} }
    try { await chrome.tabs.remove(hpCal.tabId); } catch (e) {}
    await chrome.storage.local.remove('hpCal');
  }
  if (!hotels.length) return false;
  let r, { hpPid } = await chrome.storage.local.get('hpPid');
  try { r = await apiCall('/api/ext/bkcal_jobs', { hotels, pid: hpPid || '' }); } catch (e) { return false; }
  const job = r?.jobs?.[0];
  if (!job) return false;
  stayAwake(10);
  if (job.kind === 'pub') {
    // 1.82 💲 the prices a GUEST sees: the property's public page, one night after the other (bkpub.js reads, nothing is
    // clicked) — in a minimized window, out of the owner's way
    const url = pubUrl(job, job.from);
    let tab = null;
    try { tab = (await chrome.windows.create({ url, focused: false, state: 'minimized' })).tabs[0]; } catch (e) {}
    if (!tab) tab = await openTab(url, false);
    await chrome.storage.local.set({ hpCal: { at: Date.now(), tabId: tab.id, job } });
    return true;
  }
  // straight to the property's "Lịch" page (Booking adds its session itself, like the group page; bkcal.js goes on from
  // wherever Booking lands — the sign-in, the group page — with the session in hand)
  const url = `https://admin.booking.com/hotel/hoteladmin/extranet_ng/manage/calendar/index.html?hotel_id=${encodeURIComponent(job.hotel_id)}&lang=vi`;
  let tab = null;
  try { tab = (await chrome.windows.create({ url, focused: true, state: 'normal' })).tabs[0]; } catch (e) {}
  if (!tab) tab = await openTab(url, true);
  await chrome.storage.local.set({ hpCal: { at: Date.now(), tabId: tab.id, job } });
  return true;
}
function pubUrl(job, d) {
  const nx = new Date(Date.parse(d + 'T00:00:00Z') + 864e5).toISOString().slice(0, 10);
  const q = `checkin=${d}&checkout=${nx}&group_adults=2&no_rooms=1&group_children=0&selected_currency=VND&lang=en-us`;
  return job.pub_path ? `https://www.booking.com${job.pub_path}?${q}`
    : `https://www.booking.com/searchresults.html?dest_id=${encodeURIComponent(job.hotel_id)}&dest_type=hotel&${q}`;
}
// the 30-second check: only what must not run at the same time as a Booking job holds it back (signed out / blocked,
// the 7:00 run — its pages start on any Booking tab, a cookie reset)
async function calTick() {
  const st = await chrome.storage.local.get(['hpResetJob', 'hpWaitLogin', 'hpBlockUntil', 'hpAutoRunUntil', 'hpRunBusy', 'hpHotels']);
  if (st.hpResetJob || st.hpWaitLogin || (st.hpBlockUntil && Date.now() < st.hpBlockUntil)) return;
  if ((st.hpAutoRunUntil && Date.now() < st.hpAutoRunUntil) || (st.hpRunBusy && Date.now() - st.hpRunBusy < 180000)) return;
  await calCheck(st.hpHotels || []);
}
// 📅 1.55 (owner Nov 25: "lấy cả tháng … để có cái nhìn bao quát hơn về lịch"): once a day, after the morning run, read
// Booking's reservation LIST of every property of this profile (Nhận phòng from today → end of the month — the end of
// NEXT month when fewer than 7 days are left, status OK, every page) → /api/ext/month_sync adds the guests the web lacks.
// 1.57 (owner Nov 26: "đừng lấy tất cả khách tới cuối tháng … xếp sai rất nhiều … chỉ lấy khách 1 tới 2 ngày"):
// the daily list = arrivals TODAY and TOMORROW only
function monthRange() {
  const t = new Date(), tm = new Date(t.getFullYear(), t.getMonth(), t.getDate() + 1);
  return { from: today(), to: tm.toLocaleDateString('sv') };
}
// 1.89 (owner Dec 27: "có những căn hộ đã đóng rồi nhưng cũng phải check lại lượng khách tới"): a property closed on Booking
// still has guests who booked before → it is read too, after the open ones. Left out: only what the owner dropped for good.
const DROPPED = ['17941312'];                          // "căn đó bỏ đi" (Dec 25)
// 📥 1.67 Lấy khách ngày mai (owner Dec 4: "chỉ lấy một ngày thôi"): the list job above with ONE day; then the guests of that
// day still without phone / picture are opened like new guests (hpFetch). Only after the owner tapped the button.
async function maiCheck(hotels) {
  const { hpMonth } = await chrome.storage.local.get('hpMonth');
  if (hpMonth) {
    let open = true;
    try { await chrome.tabs.get(hpMonth.tabId); } catch (e) { open = false; }
    if (open && Date.now() - hpMonth.at < 12 * 60000) return !!hpMonth.one;      // the daily list is running → after it
    if (hpMonth.one) { try { await chrome.tabs.remove(hpMonth.tabId); } catch (e) {} await chrome.storage.local.remove('hpMonth'); }
  }
  if (!MAI || !hotels.length) return false;
  const r = await apiCall('/api/ext/mai', { id: MAI.id, hotels, st: 'run' }).catch(() => null);
  if (!r?.success) return false;
  stayAwake(20);
  const tab = await openTab(GROUP_URL, false);
  await chrome.storage.local.set({ hpMonth: { one: MAI.id, day: today(), at0: Date.now(), at: Date.now(), tabId: tab.id, i: 0, from: MAI.day, to: MAI.day,
    hotels: hotels.filter((id) => !DROPPED.includes(id)), created: [], gone: [], rows: 0, tries: 1 } });
  setTimeout(() => checkSignedOut(tab.id), 25000);
  return true;
}
async function maiListed(job) {
  const { hpHotels } = await chrome.storage.local.get('hpHotels');
  const r = await apiCall('/api/ext/mai', { id: job.one, hotels: hpHotels || [], st: 'list', rows: job.rows, created: job.created }).catch(() => null);
  if (!r?.items?.length) return;
  const tab = await openTab(GROUP_URL, false);
  await chrome.storage.local.set({ hpFetch: { at: Date.now(), tabId: tab.id, items: r.items, mai: job.one } });
}
async function monthCheck(hotels) {
  const { hpMonthDay, hpMonth } = await chrome.storage.local.get(['hpMonthDay', 'hpMonth']);
  if (hpMonthDay === today()) return false;
  let tries = 1;
  if (hpMonth && hpMonth.day === today()) {
    if (Date.now() - hpMonth.at < 15 * 60000) { try { await chrome.tabs.get(hpMonth.tabId); return true; } catch (e) {} }
    try { await chrome.tabs.remove(hpMonth.tabId); } catch (e) {}           // stuck / closed → try again (3 times a day)
    tries = (hpMonth.tries || 1) + 1;
    if (tries > 3) { await chrome.storage.local.set({ hpMonthDay: today() }); await chrome.storage.local.remove('hpMonth'); return false; }
  }
  const { from, to } = monthRange();
  const tab = await openTab(GROUP_URL, false);
  await chrome.storage.local.set({ hpMonth: { day: today(), at0: Date.now(), at: Date.now(), tabId: tab.id, i: 0, from, to,
    hotels: hotels.filter((id) => !DROPPED.includes(id)),
    created: [], gone: [], rows: 0, tries } });
  setTimeout(() => checkSignedOut(tab.id), 25000);
  return true;
}
ensureAlarm('hp-pending', 1);
ensureAlarm('hp-cal', 0.5);                            // 1.78 🏷️ Giá & phòng Booking: every 30 s (Chrome's shortest)
// Booking signs out each time a reservation opens (content.js logoutLoop): clear Booking's cookies of this profile
// (= what fixed it by hand on Nov 18), sign in again (Tampermonkey; SMS code via Zalo) and run again.
// 1.95: 3 times a day at most, 5 hours apart (was once a day: broken again in the evening = no guest until the next day).
const SIGN_RE = /^https:\/\/(account|auth)\.booking\.com\/|^https:\/\/[\w.-]*booking\.com\/.*[?&]logout=1/i;
async function cleanAllowed() {
  const { hpCleanLog } = await chrome.storage.local.get('hpCleanLog');
  const log = (hpCleanLog || []).filter(t => Date.now() - t < 24 * 3600000);
  return log.length < 3 && !log.some(t => Date.now() - t < 5 * 3600000);
}
async function cleanCount() {
  const { hpCleanLog } = await chrome.storage.local.get('hpCleanLog');
  await chrome.storage.local.set({ hpCleanLog: [...(hpCleanLog || []), Date.now()].slice(-10) });
}
// when Booking last threw a page of this profile out to its sign-in (content.js runStep: a real sign-out, not another page)
chrome.tabs.onUpdated.addListener((tabId, info) => {
  if (info.url && SIGN_RE.test(info.url)) chrome.storage.local.set({ hpSawSignIn: Date.now() });
});
async function logoutLoop(tab) {
  const { hpFetch } = await chrome.storage.local.get('hpFetch');
  // 1.53 (Nov 24: from 7:00 EVERY reservation page → ?logout=1 even after the cookies were cleared — Booking's own
  // block, not cookies; the 10-min retries kept signing in + out all day): a loop soon after a clear → no automatic
  // reservation opening for 6 hours (then one try; loops again → 6 more hours). The owner's own clicks are not touched.
  if (!(await cleanAllowed())) {
    await chrome.storage.local.set({ hpBlockUntil: Date.now() + 6 * 3600000 });
    try { await chrome.tabs.remove(tab?.id); } catch (e) {}
    await chrome.storage.local.remove('hpFetch');
    return { reset: false, paused: true };
  }
  await cleanCount();
  await chrome.storage.local.set({ hpResetJob: { tabId: tab?.id, fetch: hpFetch?.tabId === tab?.id } });
  chrome.alarms.create('hp-cookie-reset', { when: Date.now() + 30000 });   // let the tab send its Zalo report first
  return { reset: true };
}
async function clearWeb() {
  let keep = [];
  try { keep = [new URL((await settings()).server).origin]; } catch (e) {}
  await chrome.browsingData.remove({ since: 0, originTypes: { unprotectedWeb: true }, ...(keep.length ? { excludeOrigins: keep } : {}) }, {
    cookies: true, localStorage: true, cacheStorage: true, indexedDB: true, cache: true, serviceWorkers: true,
    fileSystems: true, webSQL: true });
}
// 🧹 1.86 (owner Dec 26: "mỗi khi bị lỗi thì có một nút clear toàn bộ cookie all time"): the owner's own button (popup +
// Booking's sign-in page). Same full clear as the automatic one, any number of times a day. Booking's tabs are closed
// first (an open page could write its bad session back; its sessionStorage is not cleared by Chrome) → one new tab →
// the sign-in script signs in → the guest who was open last is opened again, once (onUpdated below).
// 1.87 (owner Dec 26 "bấm trên app"): the same from the phone — cleanTick asks /api/ext/clean every 30 s, also while signed
// out / paused (that is when it is needed). `req` = the phone's request: no guest is opened by hand, the server gives today's
// guests without a number one more try. Both ways report, so the server's 6 h pause ends too.
async function cleanReport(st, req, error) {
  const { hpPid, hpHotels } = await chrome.storage.local.get(['hpPid', 'hpHotels']);
  await apiCall('/api/ext/clean', { st, id: req || '', error: error || '', pid: hpPid || '', hotels: hpHotels || [] }).catch(() => {});
}
async function cleanTick() {
  let { hpPid, hpHotels, hpAccount } = await chrome.storage.local.get(['hpPid', 'hpHotels', 'hpAccount']);
  if (!hpHotels?.length) return;                       // a profile that never opened Booking's extranet
  if (!hpPid) { hpPid = crypto.randomUUID(); await chrome.storage.local.set({ hpPid }); }
  let r = null;
  try { r = await apiCall('/api/ext/clean', { pid: hpPid, hotels: hpHotels, account: hpAccount || '' }); } catch (e) { return; }
  if (!r?.id) return;
  stayAwake(10);
  let x;
  try { x = await cleanNow(r.id); } catch (e) { x = { ok: false, error: String(e?.message || e) }; }
  if (!x.ok) await cleanReport('fail', r.id, x.error);
}
async function cleanNow(req) {
  const st = await chrome.storage.local.get(['hpLastGuest', 'hpCal']);
  if (st.hpCal && Date.now() - st.hpCal.at < 5 * 60000) return { ok: false, error: 'máy đang sửa giá / phòng trên Booking — chờ vài phút rồi bấm lại' };
  const old = await chrome.tabs.query({ url: ['https://admin.booking.com/*', 'https://account.booking.com/*', 'https://auth.booking.com/*'] });
  const tab = await openTab('about:blank', true);
  await chrome.storage.local.set({ hpRunBusy: Date.now() });               // no automatic opening for 3 minutes
  await chrome.storage.local.remove(['hpFetch', 'hpResetJob', 'hpMonth', 'hpChat', 'hpAutoRunUntil', 'hpWaitLogin', 'hpBlockUntil', 'hpLoginTry', 'hpCleanBack']);
  for (const n of ['hp-cookie-reset', 'hp-signout']) await chrome.alarms.clear(n);
  for (const t of old) { try { await chrome.tabs.remove(t.id); } catch (e) {} }
  let error = '';
  try { await clearWeb(); } catch (e) { error = String(e?.message || e); }
  if (!error) {
    const g = st.hpLastGuest, back = !req && g && Date.now() - g.at < 2 * 3600000 ? g.url : '';
    await cleanCount();
    await chrome.storage.local.set({ hpCleanBack: { tabId: tab.id, url: back, at: Date.now(), req: req || '' } });
    await cleanReport('done', req);
  }
  await chrome.tabs.update(tab.id, { url: GROUP_URL });
  if (!error) setTimeout(() => checkSignedOut(tab.id), 25000);              // still signed out 2 min later → Zalo
  return error ? { ok: false, error } : { ok: true };
}
chrome.tabs.onUpdated.addListener(async (tabId, info, tab) => {
  if (info.status !== 'complete' || !/^https:\/\/admin\.booking\.com\//i.test(tab.url || '') || isSignIn(tab.url)) return;
  const { hpCleanBack: b } = await chrome.storage.local.get('hpCleanBack');
  if (!b || b.tabId !== tabId) return;
  await new Promise(r => setTimeout(r, 2500));                             // signed out → this page moves on to the sign-in page
  try { tab = await chrome.tabs.get(tabId); } catch (e) { return; }
  if (isSignIn(tab.url) || !(await chrome.storage.local.get('hpCleanBack')).hpCleanBack) return;
  await chrome.storage.local.remove('hpCleanBack');                         // one time only — never a loop
  if (b.req) cleanReport('in', b.req);
  if (!b.url || Date.now() - b.at > 20 * 60000) return;
  const u = new URL(b.url), ses = new URL(tab.url).searchParams.get('ses');
  if (ses) u.searchParams.set('ses', ses);
  chrome.tabs.update(tabId, { url: u.href });
});
async function cookieReset() {
  const { hpResetJob } = await chrome.storage.local.get('hpResetJob');
  await chrome.storage.local.remove(['hpResetJob', 'hpFetch']);
  if (!hpResetJob) return;
  try { await chrome.tabs.remove(hpResetJob.tabId); } catch (e) {}
  try {
    // 1.54 (owner Nov 25: profile NgoTri kept being signed out even after clearing booking.com's cookies; clearing ALL the
    // profile's data fixed it — "cứ xóa toàn bộ cookie là tốt nhất"): every website's data of THIS profile, all time.
    // Only web pages (unprotectedWeb): extensions keep their own storage (Tampermonkey's saved account, this extension).
    // 1.69 (owner Dec 6: the web is PIN-locked since Dec 5, "mỗi lần vào đều phải nhập pin à bất tiện"): the hotel web's
    // own data (its 'hp_key' device cookie) is kept — clearing it asked this PC for the PIN again after every reset.
    await clearWeb();
    await cleanReport('done');                        // 1.95: this account's guests get another try (as with the 🧹 button)
  } catch (e) {}
  if (hpResetJob.fetch) return;                       // new guests: the 1-minute check opens them again
  stayAwake();
  await chrome.storage.local.set({ hpAutoRunUntil: Date.now() + 15 * 60000 });
  const tab = await openTab(GROUP_URL, false);
  await autoTab(tab.id);
  setTimeout(() => checkSignedOut(tab.id), 25000);
}
chrome.alarms.onAlarm.addListener(a => {
  if (a.name === 'hp-selfupdate') selfUpdate();
  if (a.name === 'hp-awake-off') { try { chrome.power.releaseKeepAwake(); } catch (e) {} }
  if (a.name === 'hp-morning') { scheduleMorning(); morningRun(); }
  if (a.name === 'hp-signout') signedOutAlert();
  if (a.name === 'hp-pending') selfUpdate().then(r => { if (!r) pendingCheck(); });   // new files first, then the check
  if (a.name === 'hp-cookie-reset') cookieReset();
  if (a.name === 'hp-cal') { cleanTick(); calTick(); }
});

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg?.type === 'morning-now') {                  // popup "▶ Chạy toàn bộ ngay" (1.26): the whole 7:00 chain, now
    stayAwake();
    (async () => {
      await chrome.storage.local.set({ hpLastMorning: today(), hpAutoRunUntil: Date.now() + 10 * 60000 });
      const tab = await openTab(GROUP_URL, true);
      await autoTab(tab.id);
      setTimeout(() => checkSignedOut(tab.id), 25000);
    })().then(() => sendResponse({ success: true }));
    return true;
  }
  if (msg?.type === 'price-awake') {                  // 1.96: bkprice.js, its own tab only
    if (!sender.tab || !/^https:\/\/admin\.booking\.com\//.test(sender.tab.url || sender.url || '')) { sendResponse({ ok: false }); return false; }
    priceAwake(sender.tab.id, !!msg.on).then(sendResponse);
    return true;
  }
  if (msg?.type === 'login-bad') { loginBad(msg.why === 'locked' ? 'locked' : 'wrong'); return false; }   // 1.97
  if (msg?.type === 'tab-id') { sendResponse({ id: sender.tab?.id ?? null }); return false; }   // 1.47: copied-tab check
  if (msg?.type === 'fetch-job') {                    // 1.36: is this tab the new-guest tab?
    chrome.storage.local.get('hpFetch').then(({ hpFetch }) =>
      sendResponse(hpFetch && hpFetch.tabId === sender.tab?.id ? { items: hpFetch.items } : null));
    return true;
  }
  if (msg?.type === 'chat-job') {                     // 1.58: is this tab the "Hỏi WhatsApp" tab?
    chrome.storage.local.get('hpChat').then(({ hpChat }) => sendResponse(hpChat && hpChat.tabId === sender.tab?.id ? hpChat.job : null));
    return true;
  }
  if (msg?.type === 'chat-done') {
    chrome.storage.local.get('hpChat').then(async ({ hpChat }) => {
      if (!hpChat || hpChat.tabId !== sender.tab?.id) return;
      await chrome.storage.local.remove('hpChat');
      setTimeout(() => chrome.tabs.remove(sender.tab.id).catch(() => {}), 4000);
    });
    return false;
  }
  if (msg?.type === 'cal-job') {                      // 1.73: is this tab the "Giá & phòng Booking" tab?
    chrome.storage.local.get('hpCal').then(({ hpCal }) => sendResponse(hpCal && hpCal.tabId === sender.tab?.id ? hpCal.job : null));
    return true;
  }
  if (msg?.type === 'cal-dbg') {
    if (sender.tab?.id == null) return false;
    calDbg(msg, sender.tab.id).then(sendResponse, () => sendResponse({ ok: false }));
    return true;
  }
  if (msg?.type === 'cal-render') {                   // 1.74: the calendar grid is drawn only when Chrome draws the tab
    (async () => { if (sender.tab?.id != null) await cdpShot(sender.tab.id); })().then(() => sendResponse({ ok: true }));
    return true;
  }
  if (msg?.type === 'cal-done') {
    chrome.storage.local.get('hpCal').then(async ({ hpCal }) => {
      if (!hpCal || hpCal.tabId !== sender.tab?.id) return;
      await chrome.storage.local.remove('hpCal');
      setTimeout(() => chrome.tabs.remove(sender.tab.id).catch(() => {}), 6000);
    });
    return false;
  }
  if (msg?.type === 'month-job') {                    // 1.55: is this tab the month-list tab?
    chrome.storage.local.get('hpMonth').then(({ hpMonth }) => sendResponse(hpMonth && hpMonth.tabId === sender.tab?.id ? hpMonth : null));
    return true;
  }
  if (msg?.type === 'month-hotels') {                 // the overview: open properties first, then the closed ones
    chrome.storage.local.get('hpMonth').then(async ({ hpMonth }) => {
      if (!hpMonth || hpMonth.tabId !== sender.tab?.id) return sendResponse(null);
      hpMonth.hotels = [...new Set(msg.open ? [...msg.open, ...(msg.closed || [])] : hpMonth.hotels)].filter((id) => !DROPPED.includes(id));
      hpMonth.checked = true; hpMonth.at = Date.now();
      await chrome.storage.local.set({ hpMonth });
      sendResponse(hpMonth);
    });
    return true;
  }
  if (msg?.type === 'month-step') {                   // one property read → the next one
    chrome.storage.local.get('hpMonth').then(async ({ hpMonth }) => {
      if (!hpMonth || hpMonth.tabId !== sender.tab?.id) return sendResponse(null);
      hpMonth.i += 1; hpMonth.at = Date.now(); hpMonth.rows += msg.rows || 0;
      hpMonth.created = [...hpMonth.created, ...(msg.created || [])].slice(0, 60);
      hpMonth.gone = [...hpMonth.gone, ...(msg.gone || [])].slice(0, 30);
      await chrome.storage.local.set({ hpMonth });
      sendResponse(hpMonth);
    });
    return true;
  }
  if (msg?.type === 'month-done') {
    chrome.storage.local.get('hpMonth').then(async ({ hpMonth }) => {
      if (hpMonth?.one && hpMonth.tabId === sender.tab?.id) {      // 1.67 one day: the daily list (hpMonthDay) is not touched
        await chrome.storage.local.remove('hpMonth');
        setTimeout(() => chrome.tabs.remove(sender.tab.id).catch(() => {}), 3000);
        return maiListed(hpMonth);
      }
      await chrome.storage.local.set({ hpMonthDay: today() });
      await chrome.storage.local.remove('hpMonth');
      setTimeout(() => chrome.tabs.remove(sender.tab.id).catch(() => {}), 3000);
    });
    return false;
  }
  if (msg?.type === 'fetch-done') {
    chrome.storage.local.get(['hpFetch', 'hpHotels']).then(({ hpFetch, hpHotels }) => {
      if (hpFetch?.mai) apiCall('/api/ext/mai', { id: hpFetch.mai, hotels: hpHotels || [], st: 'done' }).catch(() => {});
      return chrome.storage.local.remove('hpFetch');
    }).then(() => setTimeout(() => chrome.tabs.remove(sender.tab.id).catch(() => {}), 3000));
    return false;
  }
  if (msg?.type === 'clean-now') { cleanNow().then(sendResponse, e => sendResponse({ ok: false, error: String(e?.message || e) })); return true; }
  if (msg?.type === 'logout-loop') { logoutLoop(sender.tab).then(sendResponse); return true; }
  if (msg?.type === 'hotels') {                       // the properties of this profile's Booking account
    chrome.storage.local.get('hpHotels').then(({ hpHotels }) => {
      const all = msg.full ? [...new Set(msg.ids || [])].slice(-30) : [...new Set([...(hpHotels || []), ...(msg.ids || [])])].slice(-30);
      if (all.join() !== (hpHotels || []).join()) chrome.storage.local.set({ hpHotels: all });
    });
    return false;
  }
  if (msg?.type === 'shoot') {                        // from the toolbar popup
    chrome.tabs.query({ active: true, currentWindow: true }).then(([tab]) => shoot(tab)).then(sendResponse);
    return true;
  }
  if (msg?.type === 'auto-shot') {                    // the guest's phone was just revealed on this page
    chrome.permissions.contains(AUTO_SHOT_PERMISSION).then(ok => {
      if (!ok) return { success: false, reason: 'off' };
      return shoot(sender.tab, true);
    }).then(sendResponse);
    return true;
  }
  if (msg?.type !== 'api') return false;
  (async () => {
    try {
      const { server, token } = await settings();
      const res = await fetch(server + msg.path, {
        signal: AbortSignal.timeout(35000),
        method: msg.body ? 'POST' : 'GET',
        headers: { 'Content-Type': 'application/json', 'X-Hotel-Token': token },
        body: msg.body ? JSON.stringify(msg.body) : undefined,
      });
      let data;
      try { data = await res.json(); } catch (e) { data = { success: false, error: `Máy chủ trả lỗi ${res.status}` }; }
      sendResponse({ ...data, _server: server });
    } catch (e) {
      sendResponse({ success: false, error: 'Không kết nối được web Hotel Pro: ' + e.message });
    }
  })();
  return true; // keep the channel open for the async response
});
