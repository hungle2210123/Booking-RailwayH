# Tự động đăng nhập Booking (userscript Tampermonkey)

Công cụ riêng trên Chrome, **không thuộc web app** (không deploy lên Railway, không nằm trong Dockerfile)
và **không sửa tiện ích "Gửi về Hotel Pro"**. Phiên Booking hết hạn → trang đòi đăng nhập lại → script tự
điền email → Kế tiếp → mật khẩu → Tiếp theo (kể cả khi Booking hỏi mật khẩu 2 lần) → quay lại extranet.

## Cài (1 lần)
1. Cài tiện ích **Tampermonkey** từ Chrome Web Store.
2. `chrome://extensions` → bật **Chế độ nhà phát triển** (Chrome mới cần bước này để userscript chạy).
3. Mở `https://web-production-8f671.up.railway.app/tu-dong-dang-nhap.user.js` (hoặc /may-tinh → Tiện ích Chrome →
   **🔑 Cài script Tự đăng nhập**) → Tampermonkey hiện trang cài → **Cài đặt**. Từ 2.6: booking.com có sẵn trong danh sách,
   và Tampermonkey tự cập nhật bản mới từ địa chỉ đó (@updateURL) — không phải dán lại code.
4. (Không cần nữa từ 2.6: "Dán link booking.com".)
5. Lần đầu gặp trang đăng nhập, script hỏi tên đăng nhập + mật khẩu (chủ nhà tự gõ). Lưu trong Tampermonkey trên máy này,
   không nằm trong code hay git. Máy thứ 2: làm lại từ bước 1.

## Menu Tampermonkey
➕ Dán link · ✅ Bật cho trang đang mở · 📋 Xem / xoá danh sách · 🔑 Đổi tài khoản (khi đổi mật khẩu).
Dùng được cho trang khác (báo...): dán link trang đó, mỗi trang một tài khoản riêng.

## An toàn
- Chỉ điền trên **trang đăng nhập** (địa chỉ có login / sign-in / auth / account / sso / dang-nhap). Trên
  `admin.booking.com` (nơi tiện ích Hotel Pro chạy) script không làm gì.
- Khớp theo tên miền gốc: account. / auth. / admin.booking.com = `booking.com`.
- Bước email tối đa 4 lần / 5 phút. Bước **mật khẩu tối đa 3 lần / 24 giờ** (2.9, 2/1/2027: Booking khoá tài khoản vì sai
  nhiều lần); vào được trang quản lý thì đếm lại. Booking báo sai mật khẩu / khoá tài khoản / hết 3 lần → **dừng hẳn**
  (nhãn đỏ, `hold:<trang>` trong Tampermonkey của hồ sơ đó) tới khi bấm "🔑 Đổi tài khoản" hoặc "▶ Cho chạy lại".
- **3.1:** menu "👁 Kiểm tra mật khẩu đang lưu": ✅ đã vào được (kèm giờ gần nhất) / ⚠️ chưa vào được lần nào / ❌ đang dừng; nút Hiện.
- **3.0 (2/1/2027, chủ nhà: "phải nhập thật là chính xác"):** cách nạp tài khoản CHUẨN NHẤT = tự gõ tay đăng nhập cho được → vào tới
  trang quản lý, thẻ "💾 Lưu để lần sau tự đăng nhập?" hiện ở góc trên phải → Lưu = đúng mật khẩu vừa vào được (gỡ luôn
  "đã dừng hẳn"). Chưa lưu gì thì script không hỏi, không làm gì. Menu "🔑 Đổi tài khoản" mở khung thấy rõ mật khẩu, báo dấu cách
  thừa / chữ có dấu; bỏ qua thì tài khoản cũ còn nguyên; tên menu ghi email đang lưu. Đang tự gõ → script đứng ngoài trang đó.
  Nhiều tab: chỉ 1 tab được bấm mật khẩu. Tài khoản chưa vào được lần nào: 2 lần / 24 giờ. Tới trang hỏi mã = mật khẩu đúng → đếm lại.
  Bản nhớ tạm của chữ vừa gõ (`typed:`) nằm trong kho Tampermonkey của hồ sơ, tối đa 15 phút.
- Không bấm: quên mật khẩu, gặp trở ngại, tạo tài khoản, đăng nhập Google/Facebook/Apple.
- CAPTCHA / mã xác minh email-SMS / passkey: chủ nhà tự làm.
- Nhãn xanh góc dưới phải `🔑 Tự đăng nhập (booking.com): …` = script đang chạy.

## Kết hợp với tiện ích Hotel Pro
Lúc 7:00 tiện ích mở `admin.booking.com` và chạy "▶ Mở từng khách" trong 10 phút (`hpAutoRunUntil`, background.js).
Nếu Booking đã đăng xuất: script đăng nhập lại → Booking đưa về extranet → lượt chạy sáng tiếp tục được.
Tiện ích vẫn không bao giờ tự đăng nhập; việc đăng nhập là của script này.

Quy trình đầy đủ (tiện ích 1.25): 7:00 mở Booking → (hết phiên → script này đăng nhập) → trang tổng quan nhiều chỗ nghỉ →
tiện ích mở lần lượt các căn có khách đến (cột "Đến trong 48 giờ tới" > 0) → ở mỗi căn "▶ Mở từng khách" (bấm hiện số,
lưu về Hotel Pro) → căn kế tiếp → về tổng quan, báo tổng kết. Nếu sau 2 phút vẫn kẹt ở trang đăng nhập (CAPTCHA, mã xác
minh) → bot Zalo nhắn chủ nhà; đăng nhập tay xong là tự chạy tiếp.
Booking đòi "Yêu cầu xác minh bổ sung" (tiện ích 1.28): tiện ích tự chọn "Nhắn tin cho tôi" → bot Zalo đặt phòng hỏi mã →
chủ nhà trả lời bot đúng mã 6 số trong SMS → tiện ích tự điền và bấm Gửi. Script này không đụng trang đó.

## Bẫy của Booking (đừng sửa ngược)
1. Bước email có ô mật khẩu ẩn `#hidden-password` (aria-hidden, nằm ở y≈-2169px). Loại ô **ngoài trang**, KHÔNG loại theo
   tên "hidden" / aria-hidden — bước 2 (auth.booking.com, Auth0 `/u/login/password`) có thể dùng lại chính ô đó.
2. Bấm nút submit cùng form trước, rồi mới tìm theo chữ (≤30 ký tự), luôn loại các chữ "quên / trở ngại / …".
3. Điền bằng native value setter + sự kiện input/change (React), đợi 400 ms rồi mới bấm.
4. (2.7, chủ nhà 17/11/2026: bước mật khẩu dừng sau 4 lần) Bước mật khẩu có nút **"chỉnh sửa"** (quay về bước email) và
   nút **con mắt** "Hiển thị mật khẩu" trong cùng form, trước "Tiếp theo". Bản cũ lấy nút submit/không-type đầu tiên → bấm
   nhầm. Nay: tìm nút theo CHỮ trước ("Tiếp theo"…), bỏ nút không có chữ, BAD có "chỉnh sửa / hiển thị / edit / show".
   Thử lại cùng bước sau 10 s (Booking kiểm mật khẩu chậm); trang báo "sai mật khẩu" → dừng ngay; đổi phiên bản script →
   xoá bộ đếm lần thử cũ. Mock `mock/login.html` có đủ 2 nút bẫy này.

## Thử trên trang giả lập
`python -m http.server 8765` trong thư mục này → mở `http://127.0.0.1:8765/mock/index.html`
(tài khoản thử `demo@example.com` / `matkhau123`; phiên 45 giây; có đủ các bẫy của Booking: ô ẩn, nút "gặp trở ngại",
hỏi mật khẩu 2 lần). Trong Tampermonkey: ➕ Dán link `127.0.0.1`.
5. (2.8, chủ nhà 20/11/2026: đăng nhập mãi không được) Chrome điền sẵn vào ô tên đăng nhập email của **tài khoản khác**
   (mỗi hồ sơ Chrome là một tài khoản Booking riêng, nhưng Chrome nhớ cả hai). Tài khoản lưu trong Tampermonkey của hồ sơ
   là CHUẨN: đợi 1,5 s cho Chrome điền xong rồi gõ đè, kiểm lại ngay trước khi bấm Kế tiếp; tới bước mật khẩu mà trang
   hiện email khác → bấm "chỉnh sửa" quay lại bước email để sửa. Mock: `login.html?autofill=sai@x.com` và `?step2=sai@x.com`.
