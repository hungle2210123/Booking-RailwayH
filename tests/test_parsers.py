"""Pure parsing helpers — no database writes. Each case is a real situation the owner hit."""
import pytest


# ── phone numbers typed / pasted by the owner (app_parts/p02 `_typed_phone`) ──────────────────────────────────
@pytest.mark.parametrize('raw, want', [
    ('0905 123 456', '+84905123456'),          # local VN → +84
    ('+33 6 12 34 56 78', '+33612345678'),     # foreign with country code
    ('0033612345678', '+33612345678'),         # 00 prefix
    ('090-512-3456', '+84905123456'),
    ('123', ''),                               # too short
    ('', ''),
])
def test_typed_phone(app_module, raw, want):
    assert app_module._typed_phone(raw) == want


def test_partner_phone_detected(app_module):
    # partner company number: same last 9 digits for every guest, only the country code changes
    assert app_module._phone_tail('+62 203 5640 799') in app_module.PARTNER_PHONE_TAILS
    assert app_module._real_guest_phone('+84 203 5640 799', True) == ''
    assert app_module._real_guest_phone('+84905123456', True) == '+84905123456'


# ── Booking app chat screenshot (OCR text) → guest + phone (`parse_chat_shot`) ─────────────────────────────────
CHAT_1 = """09:41
Tin nhắn
Mỹ Trân Ngô
22 thg 10 - 26 thg 10 2026 Chi tiết
Studio Hanoi Old Quarter - Steps to
09:17 Hôm nay
0765106017
Mình gửi nha"""

CHAT_2 = """09:42
< Tin nhắn Tin nhắn
Thành Đạt Hồ
22 thg 10 - 25 thg 10 2026 Chi tiết
Zalo
0896483669"""


def test_chat_shot_name_dates_phone(app_module):
    p = app_module.parse_chat_shot(CHAT_1)
    assert p['guest_name'] == 'Mỹ Trân Ngô'
    assert (p['checkin_date'], p['checkout_date']) == ('2026-10-22', '2026-10-26')
    assert p['phone'] == '+84765106017'
    p2 = app_module.parse_chat_shot(CHAT_2)
    assert p2['guest_name'] == 'Thành Đạt Hồ' and p2['phone'] == '+84896483669'


def test_chat_shot_skips_owner_and_booking_numbers(app_module):
    text = CHAT_1 + '\nMã đặt phòng 5210372665\nWhatsApp +84 365 773 410'
    p = app_module.parse_chat_shot(text, owner_tails={'365773410'})
    assert p['phone'] == '+84765106017'          # not the owner's number, not the reservation number


def test_chat_shot_year_wrap(app_module):
    p = app_module.parse_chat_shot('Anna Smith\n28 thg 12 - 3 thg 1 2027 Chi tiết\n+44 7700 900123')
    assert (p['checkin_date'], p['checkout_date']) == ('2026-12-28', '2027-01-03')


# ── Booking extranet detail page: several rooms (`room_blocks`) ─────────────────────────────────────────────────
from core.booking_page_parser import parse_reservation_page, room_blocks  # noqa: E402

TWO_ROOMS = """Mã số đặt phòng:
6180825357
1 Studio Có Giường Cỡ Queen (Phòng Thường Hội Vũ) Hủy bởi khách
VND 462.808
T4, 21 tháng 10 2026
T5, 22 tháng 10 2026
2 Studio Deluxe Có Giường Cỡ King
VND 524.892
T4, 21 tháng 10 2026
T5, 22 tháng 10 2026"""


def test_room_blocks_two_rooms_one_cancelled():
    rooms = parse_reservation_page({'url': 'https://admin.booking.com/x?res_id=6180825357', 'text': TWO_ROOMS})['rooms']
    assert [r['title'] for r in rooms] == ['Studio Có Giường Cỡ Queen (Phòng Thường Hội Vũ)', 'Studio Deluxe Có Giường Cỡ King']
    assert [r['cancelled'] for r in rooms] == [True, False]
    assert [r['price'] for r in rooms] == [462808.0, 524892.0]


def test_room_badge_on_its_own_line():
    rooms = room_blocks(TWO_ROOMS.replace(' Hủy bởi khách\n', '\nHủy bởi khách\n').splitlines())
    assert rooms[0]['cancelled'] is True and len(rooms) == 2


def test_rate_plan_line_is_not_a_room():
    lines = ['Studio Có Sân Hiên (101 - 103 TN)', 'VND 3.733.506', 'T3, 21 tháng 10 2026', 'T6, 24 tháng 10 2026',
             'Standard Rate, Country Rate: Domestic(20%), Basic Deal(17%), Giảm giá Genius 15%', 'VND 3.733.506',
             'T3, 21 tháng 10 2026']
    rooms = room_blocks(lines)
    assert len(rooms) == 1 and rooms[0]['title'] == 'Studio Có Sân Hiên (101 - 103 TN)'


def test_single_room_page_has_no_rooms_list():
    text = TWO_ROOMS.split('2 Studio')[0]
    assert parse_reservation_page({'url': 'x?res_id=1', 'text': text})['rooms'] == []


@pytest.mark.parametrize('line, want', [
    ('Gọi +91 79-04749633 bằng', '+917904749633'),        # owner, Oct 25: India number with a dash
    ('Goi 91 79-04749633 bang', '+917904749633'),         # OCR lost the "+"
    ('Gọi +84 90 4288459 bằng', '+84904288459'),
    ('Gọi 0904 288 459 bằng', '0904288459'),
    ('+44 7700 900123', '+447700900123'),
])
def test_pulse_call_dialog_phone(line, want):
    from core.booking_page_parser import parse_pulse_text
    assert parse_pulse_text(line)['phone'] == want


PULSE_DEC26 = """14:01 8) 5G GED
‹ Jana Seppelt (4
Ha Noi Apartment Thao
O
Thông tin của khách  Liên hệ khách. Gửi tin nhắn
%s
Ệ*~ 2 đêm Sofa Hoi Vu
RQ 1 ngudi lớn
1 phong
Sofa Hoi Vu
RQ 1người lớn
Tổng quan gia
Tổng gia tién dat phong VND 1.422.023
Số tién được tinh hoa hồng VND 1.422.023
Trangchủ Cácđặtphòng Phòngtrống Tin nhắn Khác"""


@pytest.mark.parametrize('dates, ci, co', [
    ('Nhận phòng Trả phòng\nT6, 4tháng 122026 _ CN, 6 thang\nChưa cho biết thời gian 122026', '2026-12-04', '2026-12-06'),
    ('Nhan phong Tra phong\nT6, 4 thang 122026 _ CN, 6 thang\nChua cho biết thời gian 12 2026', '2026-12-04', '2026-12-06'),
    ('Nhận phòng Trả phòng\nT5, 31 tháng CN, 2 tháng\n12 2026 1 2027\n14:00 - 15:00', '2026-12-31', '2027-01-02'),
    ('Nhận phòng Trả phòng\nT2, 14 tháng 12 T4, 16 tháng\n2026 12 2026', '2026-12-14', '2026-12-16'),
    ('Nhận phòng Trả phòng\nT6, 1 tháng 1 2027 CN, 3 tháng 1\nChưa cho biết thời gian 2027', '2027-01-01', '2027-01-03'),
])
def test_pulse_new_app_layout(dates, ci, co):
    """Owner, Dec 4 2026: the Booking app's new booking screen — name, dates and listing were not read any more."""
    from core.booking_page_parser import parse_pulse_text
    p = parse_pulse_text(PULSE_DEC26 % dates)
    assert (p['guest_name'], p['property_name'], p['listing']) == ('Jana Seppelt', 'Ha Noi Apartment Thao', 'Sofa Hoi Vu')
    assert (p['checkin_date'], p['checkout_date'], p['room_amount']) == (ci, co, 1422023)


def test_extension_alarms_not_restarted_on_every_wake():
    """Nov 22: 1.48 + 1.49 never loaded — background.js re-created its 5-minute self-update alarm at EVERY service
    worker wake (each minute), which restarts it, so it never fired. Repeating alarms go through ensureAlarm only."""
    import os, re
    src = open(os.path.join(os.path.dirname(__file__), '..', 'chrome_extension', 'background.js'), encoding='utf-8').read()
    bad = [l for l in src.splitlines() if re.match(r'chrome\.alarms\.create\(', l) and 'periodInMinutes' in l]
    assert not bad, bad
    assert "ensureAlarm('hp-selfupdate', 5)" in src and "ensureAlarm('hp-pending', 1)" in src
    assert "selfUpdate().then(r => { if (!r) pendingCheck(); })" in src
    # 1.51: the background reports the version written in its own script; it must match the manifest
    import json
    mv = json.load(open(os.path.join(os.path.dirname(__file__), '..', 'chrome_extension', 'manifest.json'), encoding='utf-8'))['version']
    assert f"const BG_VER = '{mv}';" in src
    opt = open(os.path.join(os.path.dirname(__file__), '..', 'chrome_extension', 'options.js'), encoding='utf-8').read()
    assert "type: 'bg-ver'" in opt and 'chrome.runtime.reload()' in opt


def test_extension_scripts_and_domshot_loaded_first():
    """Owner, Nov 22: pictures failed when the Booking tab was not on the screen → ext 1.48 draws the box from the page
    (domshot.js). It must load BEFORE content.js, and every extension script must parse."""
    import json, os, shutil, subprocess
    d = os.path.join(os.path.dirname(__file__), '..', 'chrome_extension')
    m = json.load(open(os.path.join(d, 'manifest.json'), encoding='utf-8'))
    js = next(c['js'] for c in m['content_scripts'] if 'content.js' in c['js'])
    assert js.index('domshot.js') < js.index('content.js')
    src = open(os.path.join(d, 'content.js'), encoding='utf-8').read()
    assert 'hpDomShot(p.area, host)' in src and 'await domAutoShot(' in src
    node = shutil.which('node')
    if node:
        for f in os.listdir(d):
            if f.endswith('.js'):
                assert subprocess.run([node, '--check', os.path.join(d, f)]).returncode == 0, f


def test_extension_reads_number_already_on_page():
    """Nov 22 (Sanka Silva 6437146610): an old booking arriving today shows the number with no "Hiển thị số" button —
    the extension must keep reading it (phoneWatch) and PHONE_FIND must catch '+1 555 010 0199' from that guest block."""
    import os, re, subprocess
    src = open(os.path.join(os.path.dirname(__file__), '..', 'chrome_extension', 'content.js'), encoding='utf-8').read()
    assert 'function phoneWatch()' in src and 'setTimeout(phoneWatch, 0)' in src and 'phoneSaved.bid !== bid' in src
    rx = re.search(r'const PHONE_FIND = (/.+?/g);', src).group(1)
    text = ("guest.123456@guest.booking.com\nKết nối với khách! … Quý vị chỉ cần gọi cho họ:\n+1 555 010 0199\n"
            "Quý vị cũng có thể email cho họ\nMã số đặt phòng:\n6437146610")
    js = f"const m = {{t: {text!r}}}.t.match({rx}); console.log(JSON.stringify(m));"
    out = subprocess.run(['node', '-e', js], capture_output=True, text=True, encoding='utf-8').stdout.strip()
    assert out == '["+1 555 010 0199"]', out


def test_room_picture_label_is_not_a_room():
    """Nov 23: morning runs saved 7 guests with the room "photo" (the room picture's label) → calendar "chưa rõ loại"."""
    from core.booking_page_parser import parse_reservation_page, looks_like_room
    assert not looks_like_room('photo') and not looks_like_room('Photos') and not looks_like_room('ảnh')
    lines = ['Reservation details', 'Check-in', 'Mon 23 Nov 2026', 'Check-out', 'Thu 26 Nov 2026', 'Guest name:',
             'ZZ TEST Guest', 'Booking number:', '9990001234', 'Total price', 'VND 1,792,956', 'Room', 'photo',
             'Standard Studio (Sofa Hàng Bạc)', 'Mon 23 Nov 2026', 'Thu 26 Nov 2026', 'VND 1,792,956']
    p = parse_reservation_page({'text': '\n'.join(lines), 'pairs': [['Room', 'photo']],
                                'url': 'https://admin.booking.com/x?res_id=9990001234'})
    assert p['listing'] == 'Standard Studio (Sofa Hàng Bạc)'
    lines2 = [l if l != 'Standard Studio (Sofa Hàng Bạc)' else 'Deluxe King Studio' for l in lines]
    p2 = parse_reservation_page({'text': chr(10).join(lines2), 'pairs': [['Room', 'photo']],
                                 'url': 'https://admin.booking.com/x?res_id=9990001234'})
    assert p2['listing'] == 'Deluxe King Studio'


def test_fill_room_number_token():
    """{so_phong} (owner Nov 27, 19 Thọ Nhuộm check-in): the placed room's number, nothing when not placed."""
    from core import journey as J
    assert J.fill('your room{so_phong} is', {'so': '102'}) == 'your room 102 is'
    assert J.fill('your room{so_phong} is', {}) == 'your room is'


def test_checkin_texts_take_room_number_from_placement(app, db):
    """Owner Dec 20: Hội Vũ's check-in text said "phòng 102" for every guest. Check-in texts must say
    "phòng{so_phong} của bạn" (number of the room the guest is placed in); the send sheet warns when it is missing."""
    import re
    from sqlalchemy import text
    import app as A
    t = {'content': 'to your room{so_phong}.', 'content_vi': ''}
    assert A._needs_room(t, {'so': '102'}) == ''
    assert A._needs_room(t, {}) == 'unplaced'
    assert A._needs_room(t, {'room_set': True}) == 'unnamed'
    assert A._needs_room({'content': 'Room 102', 'content_vi': ''}, {}) == ''
    rows = db.session.execute(text("""SELECT template_id, COALESCE(template_content, '') || ' ' || COALESCE(template_content_vi, '')
        FROM message_templates WHERE category LIKE '3 ·%'""")).fetchall()
    bad = [r[0] for r in rows if re.search(r'(?:phòng|[Rr]oom)\s*(?:number\s*)?\(?\d{3}', r[1]) and '{so_phong}' not in r[1]]
    assert not bad, f'check-in texts with a fixed room number: {bad}'


def test_list_with_so_dat_cho_header():
    """Owner Dec 2: Booking renamed the list column "Mã số đặt phòng" → "Số đặt chỗ"; the list was not recognised and
    clicked guests were no longer added to the messaging list."""
    import pathlib
    from core.booking_page_parser import is_reservation_list, _column_index
    h = ['Tên khách', 'Nhận phòng', 'Trả phòng', 'Phòng', 'Đã đặt vào', 'Trạng thái', 'Giá', 'Hoa hồng', 'Số đặt chỗ']
    idx = _column_index(h)
    assert idx['booking_id'] == 8 and idx['checkin'] == 1 and idx['booked_on'] == 4 and idx['room'] == 3
    assert is_reservation_list(h)
    src = (pathlib.Path(__file__).resolve().parents[1] / 'chrome_extension' / 'content.js').read_text(encoding='utf-8')
    assert "'so dat cho'" in src and '!(isResList() || askRows())' in src


def test_guest_picture_masks_english_commission():
    """Owner Dec 2: the picture sent to the guest showed "Estimated commission: VND 198,900" (English Booking page)."""
    import pathlib, re
    src = (pathlib.Path(__file__).resolve().parents[1] / 'chrome_extension' / 'content.js').read_text(encoding='utf-8')
    assert 'if (isMaskLabel(t)) {' in src
    words = re.search(r"const MASK_WORDS = /(.+?)/;", src).group(1)
    for label in ('estimated commission:', 'notepad (internal only)', 'hoa hong uoc tinh', 'iata/tids code'):
        assert re.search(words, label), label
    for label in ('guest name:', 'total price', 'preferred language', 'booking number:'):
        assert not re.search(words, label), label


def test_guest_picture_is_a_second_picture_with_private_parts_hidden():
    """Owner Dec 7 (elena bosio 5747723373, Khan Azam 6191332834): the white boxes landed BESIDE the text (page moved
    between measuring and the picture) → "Estimated commission" / "Hoa hồng ước tính" readable in the GUEST picture.
    1.71: the guest picture = a 2nd picture with the private parts HIDDEN on the page (visibility:hidden), measured again
    between the 2 pictures; used only if it differs from the 1st and nothing private came back, else drawn from the page.
    Visual check: tests/mock_shot_mask.html (launch.json "shot-mock")."""
    import pathlib, json
    root = pathlib.Path(__file__).resolve().parents[1] / 'chrome_extension'
    c = (root / 'content.js').read_text(encoding='utf-8')
    b = (root / 'background.js').read_text(encoding='utf-8')
    assert "msg?.type === 'shot-guest'" in c and 'reply(shotHide())' in c
    assert "setProperty('visibility', 'hidden', 'important')" in c
    assert 'finishShot(msg.dataUrl, msg.method, msg.guestUrl)' in c
    assert 'guestUrl && guestUrl !== dataUrl && shotSafe(p)' in c        # Chrome really drew the hidden page
    assert 'const h = shotHide(p);' in c                                  # no safe 2nd picture → drawn guest picture
    assert c.count('shotUnhide(') >= 4                                    # never left hidden (finish, error, cancel, timer)
    # 1.92 cdpBox: full picture → private parts hidden (refused when that fails) → guest picture → saved
    box = b[b.index('async function cdpBox('):b.index('async function cdpShot(')]
    order = [box.index(x) for x in ('const full = await cap()', "type: 'shot-guest'", 'if (!h?.ok) throw', 'const guest = await cap()', "type: 'shot-image'")]
    assert order == sorted(order) and 'guestUrl, auto, method' in b
    ver = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))['version']
    assert tuple(int(x) for x in ver.split('.')) >= (1, 71, 0)


def test_english_page_buttons_and_policy_are_not_a_cancellation():
    """Owner Dec 2: on the ENGLISH Booking page "Mark as a no-show" (button) and "If cancelled or modified … no fee"
    (policy) made 6 last-minute guests Báo hủy / refused as vắng mặt. Only a real status line counts."""
    from core.booking_page_parser import page_status, parse_reservation_page
    head = ['Reservation details', 'Check-in', 'Wed 2 Dec 2026', 'Check-out', 'Thu 3 Dec 2026', 'Guest name:', 'Trà Khánh',
            'Booking number:', '5406305544', 'Reservation actions', 'Print this page', 'Change reservation dates & prices',
            'Mark as a no-show', "Guest didn't show up?", 'What can I do now?',
            'If cancelled or modified up to 1 day before the date of arrival, no fee will be charged.',
            'Cancellation policy', 'Free cancellation until 1 Dec']
    assert page_status(head) == 'ok'
    assert parse_reservation_page({'url': 'x?res_id=5406305544', 'text': '\n'.join(head)})['status'] == 'ok'
    assert page_status(['Reservation details', 'Canceled', 'Check-in']) == 'cancelled'
    assert page_status(['Chi tiết đặt phòng', 'Đã hủy', 'Nhận phòng']) == 'cancelled'
    assert page_status(['Reservation details', 'Cancelled by guest']) == 'cancelled'
    assert page_status(['Reservation details', 'No-show']) == 'no_show'


def test_verify_page_known_by_address_in_any_language():
    """Dec 4: Booking's phone-check page in English was not recognised → signed out, no new guest fetched for hours."""
    import os
    src = open(os.path.join(os.path.dirname(__file__), '..', 'chrome_extension', 'verify.js'), encoding='utf-8').read()
    assert 'mfa-phone-challenge' in src and r'\b(text|sms|message)\b' in src and '\x08' not in src


def test_signed_out_extension_tries_again_by_itself():
    """Dec 4: one sign-out at 15:33 = no new guest until the owner opened Booking at 21:14. Now Booking is opened afresh
    15 / 30 / 60 / 120 min later, at most 4 times a day, never at night or while the bot waits for the SMS code."""
    import os, subprocess
    src = open(os.path.join(os.path.dirname(__file__), '..', 'chrome_extension', 'background.js'), encoding='utf-8').read()
    fn = src[src.index('const LOGIN_WAITS'):src.index('async function pendingCheck')]
    assert 'if (st.hpWaitLogin) { await loginRetry(' in src
    js = """
    let T = new Date(2026, 11, 4, 15, 33).getTime(); const R = Date, off = T + 8 * 3600000, opened = [];
    Date = class extends R { constructor(...a) { a.length ? super(...a) : super(T); } static now() { return T; } };
    const S = {}, today = () => 'd', GROUP_URL = 'g', stayAwake = () => {}, isSignIn = () => true, SIGN_RE = /x/; let clears = 0;
    const cleanAllowed = async () => !clears, cleanCount = async () => {}, clearWeb = async () => { clears++; }, cleanReport = async () => {};
    const openTab = async () => { opened.push(Math.round((T - off) / 60000) + 480); return { id: 1 }; };
    const chrome = { storage: { local: { get: async () => ({ ...S }), set: async (o) => Object.assign(S, o), remove: async (k) => { delete S[k]; } } },
      tabs: { get: async () => { throw 1; }, query: async () => [] }, alarms: { create() {} } };
    """ + fn + """
    (async () => { for (let i = 0; i < 600; i++) { T += 60000; if (i === 40) S.hpCodeAskAt = T; await loginRetry(off); }
      console.log(opened.join() + ' ' + clears); })();"""
    r = subprocess.run(['node', '-e', js], capture_output=True, text=True)
    assert r.stdout.strip() == '15,51,111,231 1', r.stdout + r.stderr      # 1.95: cookies cleared at the 2nd try


_VERIFY_HARNESS = r"""
const clicks = [], sent = [];
function el(text, extra) { return Object.assign({ innerText: text, offsetParent: {}, labels: [], getAttribute: () => '',
  getBoundingClientRect: () => ({ width: 80 }), click() { clicks.push(text); } }, extra || {}); }
const P = JSON.parse(process.argv[1]);
global.location = { hostname: 'account.booking.com', pathname: P.path, href: 'https://account.booking.com' + P.path };
const BUTTONS = P.buttons.map(t => el(t));
const INPUTS = P.inputs.map(i => el('', Object.assign({ type: 'text', value: '', placeholder: '', disabled: false, readOnly: false,
  maxLength: -1, autocomplete: '', inputMode: '' }, i)));
global.window = global;
global.document = { addEventListener() {}, hasFocus: () => false, querySelector: () => null, body: { innerText: P.text }, documentElement: { lang: 'en', appendChild() {} }, createElement: () => ({ style: {} }),
  querySelectorAll: sel => sel === 'input' ? INPUTS : BUTTONS };
global.chrome = { runtime: { id: 'x', sendMessage: async m => { sent.push((m.body && m.body.action) || m.path); return { success: true }; } },
  storage: { local: { get: async () => ({}), set: async () => {} } } };
if (!global.crypto) global.crypto = require('crypto').webcrypto;
""" 


def _run_verify(page):
    import json, os, shutil, subprocess
    node = shutil.which('node')
    if not node:
        pytest.skip('node not installed')
    src = open(os.path.join(os.path.dirname(__file__), '..', 'chrome_extension', 'verify.js'), encoding='utf-8').read()
    js = _VERIFY_HARNESS + src + "\nsetTimeout(() => { console.log(JSON.stringify({ clicks, sent })); process.exit(0); }, 5000);"
    r = subprocess.run([node, '-e', js, json.dumps(page)], capture_output=True, text=True, encoding='utf-8', timeout=60)
    return json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {'err': r.stderr[:400]}


def test_verify_english_page_at_another_address():
    """Owner Dec 6 (screenshot): "Further verification required · We'll text or call you with a code at: XXXXXXXX7322 ·
    Text me · Call me · Try another way" at an address that was not mfa-phone-challenge → nothing happened, could not
    sign in. Now the page is known by its words / its two buttons: "Text me" is clicked, the masked phone box is never
    taken for the code box (no Zalo question before an SMS was asked for)."""
    out = _run_verify({'path': '/sign-in/further-verification', 'buttons': ['Text me', 'Call me', 'Try another way'],
                       'inputs': [{'placeholder': 'XXXXXXXX7322'}],
                       'text': "Further verification required\nWe'll text or call you with a code at:\nText me\nCall me\nTry another way"})
    assert out.get('clicks') == ['Text me'] and 'ask' not in out.get('sent', []), out


def test_verify_code_page_is_not_taken_for_the_pick_page():
    """The code page may also show "Text me again" / "Call me": with a code box it is the code step → the Zalo bot is
    asked for the code, nothing is clicked."""
    out = _run_verify({'path': '/sign-in/further-verification', 'buttons': ['Verify', 'Text me again', 'Call me'],
                       'inputs': [{'maxLength': 6, 'inputMode': 'numeric'}],
                       'text': 'Further verification required\nEnter the verification code we sent to XXXXXXXX7322'})
    assert out.get('clicks') == [] and out.get('sent', [])[:1] == ['ask'], out


def test_verify_pulse_code_page_goes_to_sms():
    """Owner Jan 2 2027 (screenshots): "code from your authenticator or Pulse app" has a code box but no SMS was sent → the
    bot asked for an SMS that never came. Now: "Try another way", then "Use phone number" — never the Pulse choice."""
    out = _run_verify({'path': '/u/mfa-otp-challenge', 'buttons': ['Submit and sign in', 'Try another way'],
                       'inputs': [{'maxLength': 6, 'inputMode': 'numeric'}],
                       'text': "Further verification required\nVerify it’s you using the code from your authenticator or Pulse app\n"
                               "Enter the six-digit code\nSubmit and sign in\nTry another way"})
    assert (out.get('clicks') or [''])[0] == 'Try another way' and 'ask' not in out.get('sent', []), out
    out = _run_verify({'path': '/u/login-actions', 'buttons': ['Use authenticator or Pulse app', 'Use phone number'], 'inputs': [],
                       'text': "Let's sign you in\nChoose how you’d like to verify that it’s you.\nUse authenticator or Pulse app\nUse phone number"})
    assert out.get('clicks') == ['Use phone number'] and 'ask' not in out.get('sent', []), out


def test_reveal_signout_never_clicked_twice():
    """Owner Dec 26: 'bấm số điện thoại là bị lock out ra' → thrown out after the click = no 2nd click, picture, full clear."""
    js = open(os.path.join(ROOT, 'chrome_extension', 'content.js'), encoding='utf-8').read() if 'ROOT' in globals() \
        else open('chrome_extension/content.js', encoding='utf-8').read()
    fn = js.split('function autoRevealTry()')[1].split('function ')[0]
    assert 'revealSignedOut(bid)) return false' in fn and fn.index('sessionStorage.setItem(revealKey') < fn.index('el.click()')
    assert 'if (thrownOut) { logoutLoop(); return; }' in js
    assert "shot-image') {" in js and '.then(ok => reply(' in js        # success only after the picture is saved


def test_clean_cookie_button():
    """Owner Dec 26: 'một nút clear toàn bộ cookie all time' — popup + sign-in page, two taps, guest reopened once."""
    import os
    rd = lambda n: open(os.path.join(os.path.dirname(__file__), '..', 'chrome_extension', n), encoding='utf-8').read()
    bg = rd('background.js')
    fn = bg.split('async function cleanNow(req)')[1].split('\n}')[0]
    assert "'hpBlockUntil'" in fn and 'await clearWeb()' in fn and fn.index('tabs.remove') < fn.index('clearWeb()')
    assert 'since: 0' in bg.split('async function clearWeb()')[1].split('\n}')[0]
    back = bg.split('hpCleanBack: b')[1].split('});')[0]
    assert back.index("remove('hpCleanBack')") < back.index('tabs.update')
    assert 'id="clean"' in rd('options.html')
    for n in ('options.js', 'verify.js'):
        assert "type: 'clean-now'" in rd(n) and '> 6000' in rd(n)


def test_picture_is_checked_before_saving():
    """Owner Dec 26 ("lỗi cũng phải có cách fix được"): both pictures were cut with a position measured
    after the owner had scrolled → a strip of the chat was saved. ext 1.88 runs the real picture code on
    tests/mock_shot_place.html: moved / old screen / something over the box = refused, a right one = saved."""
    import pathlib, subprocess, sys, os, pytest
    pytest.importorskip('playwright')
    r = subprocess.run([sys.executable, str(pathlib.Path(__file__).with_name('shot_place_check.py'))], capture_output=True,
                       text=True, encoding='utf-8', env={**os.environ, 'PYTHONIOENCODING': 'utf-8'})
    if "Executable doesn't exist" in r.stderr:
        pytest.skip('no Chromium')
    assert r.stdout.strip().endswith('ALL OK'), r.stdout + r.stderr[-800:]


def test_dates_are_never_a_listing_name():
    """Dec 26: "14 - 15 Tháng 12" (the dates beside the search box) became the name of property 17144562 → the Booking mails
    of Thọ Nhuộm no longer matched it, so its new guests were not fetched."""
    from core.booking_page_parser import _property_ok, is_date_line
    for t in ('14 - 15 Tháng 12', '10 - 11 December', '24 – 25 Dec 2026', '30 Tháng 11 - 2 Tháng 12', '30 Nov - 2 Dec'):
        assert is_date_line(t) and _property_ok(t) is None, t
    for t in ("Cozy Homestay in Hanoi Center 'Le", 'The Bridgeview Loft - HaNoi Old Quarter', '2 Double Beds Heart of Hanoi Old Quarter',
              'Phin & Rail Hanoi - 3 Min Walk to Train Street - Hanoi Old Quarter'):
        assert _property_ok(t) == t


def test_owner_clicks_are_left_alone():
    """Owner Dec 29: "mỗi lần tôi bấm vào web nhảy lộn xộn quá" — a guest opened by hand: no reveal click, no save, no picture;
    inside a run everything as before. Signing in by hand never moves the owner's tab, the run gets its own."""
    import os, subprocess
    rd = lambda n: open(os.path.join(os.path.dirname(__file__), '..', 'chrome_extension', n), encoding='utf-8').read()
    c, b = rd('content.js'), rd('background.js')
    phone = c[c.index('  async function checkPhone()'):c.index('  // ⚡ Auto-capture of the reservation box')]
    reveal = c[c.index('  function autoRevealTry()'):c.index("  chrome.storage.sync.get({ hpAutoReveal: true })")]
    js = """
    let run = null, calls = 0, clicks = 0, timers = [];
    const runGet = () => run, chrome = { runtime: { id: 1 } }, location = { href: 'x' }, sessionStorage = { setItem() {} };
    let phoneBusy = false, busy = false, phoneSaved = {}, autoRevealOn = true, revealTimer = null;
    const phoneDone = new Set(), revealClicked = new Set(), digitsOf = x => x, esc = x => x, toast = () => {}, capture = () => ({});
    const isPartnerBooking = () => false, guestPhone = () => '123', revealedNow = () => false, shotAfterReveal = () => {}, resId = () => '1';
    const revealSignedOut = () => false, revealMissNote = () => {}, revealKey = x => x;
    const findRevealEl = () => ({ isConnected: true, click() { clicks++; } }), setTimeout = f => { timers.push(f); return 1; };
    const api = async () => { calls++; return { success: true, status: 'same' }; };
    """ + phone + reveal + """
    (async () => { const go = async () => { const s = autoRevealTry(); timers.splice(0).forEach(f => f()); await checkPhone(); return s; };
      const a = await go(); const one = [a, calls, clicks]; run = { items: [] }; const b = await go();
      console.log(JSON.stringify([one, [b, calls, clicks]])); })();"""
    r = subprocess.run(['node', '-e', js], capture_output=True, text=True, encoding='utf-8')
    assert r.stdout.strip() == '[[false,0,0],[true,1,1]]', r.stdout + r.stderr
    assert 'if (!runGet() || host.contains(e.target)) return;' in c
    assert 'me !== hpAutoTab' in c.split('async function autoMorning()')[1][:900]
    # signed in by hand in tab 5: tab 5 untouched, the run opens its own tab; in the extension's sign-in tab 9: goes on there
    fn = b[b.index('chrome.tabs.onUpdated.addListener(async (tabId, info, tab) => {'):b.index('chrome.runtime.onInstalled.addListener(scheduleMorning);')]
    js = """
    const go = async (id, signUrl) => { const S = { hpWaitLogin: Date.now() + 1e6, hpSignTab: 9 }, log = []; let cb;
      const GROUP_URL = 'g', isSignIn = u => u === 'login', openTab = async () => { log.push('open'); return { id: 77 }; };
      const autoTab = async i => { S.hpAutoTab = i; };
      const chrome = { storage: { local: { get: async () => ({ ...S }), set: async o => Object.assign(S, o), remove: async k => { delete S[k]; } } },
        tabs: { onUpdated: { addListener(f) { cb = f; } }, get: async () => { if (!signUrl) throw 1; return { url: signUrl }; },
          update: async i => { log.push('update' + i); return { id: i }; }, sendMessage: async () => {} } };
      """ + fn + """
      await cb(id, { status: 'complete' }, { url: 'https://admin.booking.com/x' }); return log.join('+') + ':' + S.hpAutoTab; };
    (async () => console.log([await go(5, ''), await go(5, 'login'), await go(9, 'admin')].join(' ')))();"""
    r = subprocess.run(['node', '-e', js], capture_output=True, text=True, encoding='utf-8')
    assert r.stdout.strip() == 'open:77 update9:9 update9:9', r.stdout + r.stderr


def test_bad_cookies_are_cleared_by_themselves():
    """Owner Dec 31: "nếu mà bị lỗi cookie thì phải xử lý được" — thrown out on every guest: full clear, again 5 h later
    (3 a day at most), a 6 h stop in between; also for a run of ONE guest, but never when Booking did not sign out."""
    import os, subprocess
    rd = lambda n: open(os.path.join(os.path.dirname(__file__), '..', 'chrome_extension', n), encoding='utf-8').read()
    b, c = rd('background.js'), rd('content.js')
    fn = b[b.index('async function cleanAllowed()'):b.index('// when Booking last threw')] + b[b.index('async function logoutLoop(tab)'):b.index('async function clearWeb()')]
    js = """
    let T = 1e12; Date.now = () => T; const S = {}, out = [];
    const chrome = { storage: { local: { get: async () => ({ ...S }), set: async o => Object.assign(S, o), remove: async k => { delete S[k]; } } },
      tabs: { remove: async () => {} }, alarms: { create() {} } };
    """ + fn + """
    (async () => { for (const h of [0, 1, 6, 1, 6, 6, 6]) { T += h * 3600000; const r = await logoutLoop({ id: 1 }); out.push(r.reset ? 'clear' : 'stop'); }
      console.log(out.join()); })();"""
    r = subprocess.run(['node', '-e', js], capture_output=True, text=True)
    assert r.stdout.strip() == 'clear,stop,clear,stop,clear,stop,clear', r.stdout + r.stderr      # hours 0 1 7 8 14 20 26
    step = c[c.index('  async function runStep()'):c.index('  // ⏰ 7:00 every morning')]
    js = """
    const setTimeout = f => { f(); return 1; }, wait = async () => {}, refreshRunBtn = () => {}, toast = () => {}, withSes = u => u;
    let q, loops, done, saw, resId = () => '', location = {};
    const runGet = () => q, runSet = x => { q = x; }, logoutLoop = () => { loops++; }, finishRun = () => { done++; };
    const chrome = { storage: { local: { set: async () => {}, get: async () => ({ hpSawSignIn: saw }) } } };
    """ + step + """
    (async () => { const out = [];
      for (const [n, s, log] of [[1, 1, []], [1, 0, []], [3, 1, [{ ok: true }]]]) {
        loops = done = 0; saw = s ? Date.now() : 0; q = { i: 0, log, items: Array.from({ length: n }, (_, i) => ({ bid: '' + i, url: 'u' })) };
        await runStep(); await runStep(); out.push(loops + '/' + done);
      }
      console.log(out.join(' ')); })();"""
    r = subprocess.run(['node', '-e', js], capture_output=True, text=True)
    assert r.stdout.strip() == '1/0 0/1 0/0', r.stdout + r.stderr


def test_run_waits_for_the_picture_being_taken():
    """Dec 31: 2 of 10 guests left without a picture, error 'busy' — the first picture was still being taken."""
    import os, subprocess
    c = open(os.path.join(os.path.dirname(__file__), '..', 'chrome_extension', 'content.js'), encoding='utf-8').read()
    part = c[c.index("          let r2 = null;\n".replace('\n', '\r\n' if '\r\n' in c else '\n')):c.index("          if (shotSavedFor !== p.booking_id || phoneSaved.bid")]
    js = """
    (async () => { const out = [];
      for (const seq of [['busy', 'busy', 'busy', 'ok'], ['busy', 'saved'], ['x', 'x', 'ok']]) {
        let T = 0, shotSavedFor = '', calls = 0; const Date = { now: () => T }, p = { booking_id: '1' }, runGet = () => 1, resId = () => '1';
        const wait = ms => { T += ms === 35000 ? 0 : ms; return ms === 35000 ? new Promise(() => {}) : Promise.resolve(); };
        const autoShot = async () => { const s = seq[calls++]; if (s === 'saved') { shotSavedFor = '1'; return null; } return s === 'ok' ? { success: true } : { error: s }; };
        """ + part + """
        out.push(calls + (shotSavedFor ? 'y' : 'n'));
      }
      console.log(out.join()); })();"""
    r = subprocess.run(['node', '-e', js], capture_output=True, text=True)
    assert r.stdout.strip() == '4y,2y,2n', r.stdout + r.stderr


def test_arrival_time_on_the_reservation_page():
    """Owner Dec 31: the arrival time the guest gave on Booking shows on the calendar by itself."""
    from core.booking_page_parser import parse_reservation_page
    read = lambda *l: parse_reservation_page({'url': 'x?res_id=1234567890', 'text': '\n'.join(l)})['arrival']
    assert read('Notepad (internal only)', 'Add your note here', 'Approximate arrival time', 'Between 5:00 PM and 6:00 PM') == '17:00-18:00'
    assert read('Thời gian đến dự kiến', 'Từ 7:00 AM đến 8:00 AM') == '07:00-08:00'
    assert read('Approximate arrival time', 'Between 11:00 PM and 12:00 AM') == '23:00-00:00'
    assert read('Approximate arrival time: 14:00 - 15:00') == '14:00-15:00'
    assert read('Approximate arrival time', "I don't know") is None
    assert read('Check-in', 'Thu 31 Dec 2026', 'Total guests:', '2 adults') is None
