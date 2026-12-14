// node tests/bkpub_check.js — chrome_extension/bkpub.js (1.82 💲 giá khách thấy) on the trimmed REAL public page
// (tests/mock_bkpub_en.html) and on a "no availability" page. Run by tests/test_bk_cal.py; prints JSON.
const fs = require('fs');
const path = require('path');
const { JSDOM } = require('jsdom');
const code = fs.readFileSync(path.join(__dirname, '..', 'chrome_extension', 'bkpub.js'), 'utf8');
const page = fs.readFileSync(path.join(__dirname, 'mock_bkpub_en.html'), 'utf8');
function run(html, url) {
  const dom = new JSDOM(html, { runScripts: 'outside-only', url });
  dom.window.eval(code);
  return dom.window;
}
const w = run(page, 'https://www.booking.com/hotel/vn/cozy-homestay-in-hanoi-center-le.html?checkin=2026-12-15&checkout=2026-12-16');
const P = w.__hpPubRead;
const out = { rooms: JSON.parse(JSON.stringify(P.readPub())), hotel: P.pageHotel(), none: P.noRoom() };
const soldout = run(`<!DOCTYPE html><body><input type="hidden" name="hotel_id" value="17144562"><div id="availability_target">
  <div id="no_availability_msg" class="highlight_msg no_availability_msg_light">We have no availability here between Mon, Dec 14, 2026 and Tue, Dec 15, 2026.</div></div></body>`,
'https://www.booking.com/hotel/vn/cozy-homestay-in-hanoi-center-le.html?checkin=2026-12-14&checkout=2026-12-15');
out.soldout = { rooms: soldout.__hpPubRead.readPub().length, none: soldout.__hpPubRead.noRoom(), hotel: soldout.__hpPubRead.pageHotel() };
out.urls = [P.pubUrl({ hotel_id: '17144562', pub_path: '' }, '2026-12-31'),
  P.pubUrl({ hotel_id: '17144562', pub_path: '/hotel/vn/x.html' }, '2026-12-31')];
out.nights = P.nightsOf({ from: '2026-12-30', to: '2027-01-02' });
process.stdout.write(JSON.stringify(out));
