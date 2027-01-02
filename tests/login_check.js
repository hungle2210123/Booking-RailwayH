// Ext 1.97 (owner Jan 2 2027: Booking locked the account) — background.js with a fake chrome: after "wrong password" / "locked"
// Booking is never reopened by itself, one Zalo line only; signed in again → the stop ends; the code page never clears cookies.
const fs = require('fs'), vm = require('vm'), path = require('path');
const src = fs.readFileSync(path.join(__dirname, '..', 'chrome_extension', 'background.js'), 'utf8');
const store = {}, sent = [], opened = [], cleared = [];
const ev = () => { const f = []; return { addListener: x => f.push(x), f }; };
const tabs = { 7: { id: 7, url: 'https://account.booking.com/sign-in' } };
const any = () => new Proxy(function () {}, { get: (t, k) => k === 'then' ? undefined : k === 'addListener' ? () => {} : any(), apply: () => Promise.resolve(undefined) });
const chrome = new Proxy({
  storage: { local: { get: async k => { const o = {}; for (const x of [].concat(k)) if (x in store) o[x] = store[x]; return o; }, set: async o => { Object.assign(store, o); },
    remove: async k => { for (const x of [].concat(k)) delete store[x]; } }, sync: { get: async () => ({ server: 'https://x.test', token: 't' }) }, onChanged: ev() },
  tabs: { get: async id => { if (!tabs[id]) throw new Error('no tab'); return tabs[id]; }, update: async (id, o) => { opened.push(o.url); return tabs[id]; }, create: async o => { opened.push(o.url); return { id: 9, ...o }; },
    query: async () => [], remove: async () => {}, onUpdated: ev(), onRemoved: ev(), onActivated: ev(), onCreated: ev() },
  runtime: { onMessage: ev(), onInstalled: ev(), onStartup: ev(), getURL: x => x, getManifest: () => ({ version: '0' }), reload() {}, id: 'x' },
  alarms: { onAlarm: ev(), create() {}, get: async () => null, clear: async () => {} },
  browsingData: { remove: async () => { cleared.push(1); } },
  windows: { create: async o => { opened.push([].concat(o.url)[0]); return { id: 1, tabs: [{ id: 9 }] }; }, get: async () => ({ focused: false }), getAll: async () => [], update: async () => ({}) },
}, { get: (t, k) => k in t ? t[k] : any() });
class D extends Date { getHours() { return 12; } }
const ctx = { chrome, console, URL, Date: D, crypto: { randomUUID: () => 'aaaaaaaa-1' }, AbortSignal: { timeout: () => undefined }, setInterval: () => 0, clearInterval() {}, clearTimeout() {},
  setTimeout: f => { setImmediate(f); return 0; },
  fetch: async (u, o) => { if (/login_needed/.test(u)) sent.push(JSON.parse(o.body)); return { json: async () => ({ success: true }) }; } };
ctx.self = ctx; ctx.globalThis = ctx;
vm.createContext(ctx);
vm.runInContext(src + '\n;globalThis.T = { loginRetry, loginBad, signedOutAlert };', ctx);
const ok = (c, m) => { if (!c) { console.error('FAIL', m, { sent, opened, store }); process.exit(1); } };
const idle = async n => { for (let i = 0; i < (n || 30); i++) await new Promise(r => setImmediate(r)); };
(async () => {
  const out = () => Date.now() + 8 * 3600000 - 60 * 60000;          // signed out an hour ago
  Object.assign(store, { hpPid: 'aaaaaaaa-1', hpHotels: ['1'], hpSignTab: 7, hpWaitLogin: out() });
  await ctx.T.loginRetry(store.hpWaitLogin);
  ok(opened.length === 1, 'signed out only → Booking is opened again');
  await ctx.T.loginBad('wrong'); await ctx.T.loginBad('wrong');
  ok(sent.length === 1 && sent[0].why === 'wrong' && sent[0].pid === 'aaaaaaaa-1' && sent[0].hotels[0] === '1', 'one message');
  delete store.hpLoginTry;
  await ctx.T.loginRetry(store.hpWaitLogin);
  ok(opened.length === 1, 'wrong password → never opened again by itself');
  await ctx.T.loginBad('locked');
  ok(sent.length === 2 && sent[1].why === 'locked', 'locked is told too');
  // a page without the session number / a signed-out page does not end the stop; a real extranet page does
  const fire = async url => { tabs[8] = { id: 8, url }; for (const f of chrome.tabs.onUpdated.f) f(8, { status: 'complete', url }, tabs[8]); await idle(); };
  await fire('https://admin.booking.com/hotel/hoteladmin/groups/home/index.html?lang=vi');
  ok(store.hpLoginStop, 'still stopped');
  await fire('https://admin.booking.com/hotel/hoteladmin/extranet_ng/manage/home.html?ses=abc&hotel_id=1');
  ok(!store.hpLoginStop && sent.some(x => x.why === 'in'), 'signed in → free again, told once');
  // at the verification code: 2nd try opens Booking but keeps the cookies
  opened.length = 0;
  Object.assign(store, { hpWaitLogin: out(), hpSignTab: 7, hpMfaAt: Date.now() - 3600000, hpLoginTry: { day: vm.runInContext('today()', ctx), n: 1, at: Date.now() - 3600000 } });
  await ctx.T.loginRetry(store.hpWaitLogin);
  ok(opened.length === 1 && !cleared.length, 'code page → no cookie clearing');
  console.log('LOGIN OK');
  process.exit(0);
})();
