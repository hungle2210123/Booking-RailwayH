# 📋 Điểm danh lớp học (p19, owner Dec 5 2026)

Replaces the Google Sheet "Class Attendance_Cô Linh" of the owner's girlfriend (PTE teacher). NOT part of the hotel app:
nothing of the hotel is read or shown, own tables, own page.

- Page `/diem-danh/<secret>` (`templates/diem_danh.html`, one inline script). The web has no login → the secret is the key
  (`moi_settings.dd_token`; "Đổi link riêng…" in the Lớp học tab makes a new one, the old one 404s). `noindex`.
  Home-screen icon `/dd-icon.png` (drawn by PIL). Give the owner the link by reading `dd_token` from the DB — never commit it.
- **Books (sổ, Dec 5)**: `dd_books` (name, teacher, token, archived) — each book = its own secret link; every class has
  `book_id`, every API resolves the book from `t` and checks the class belongs to it (`_dd_own`) → a link never reads /
  writes another book (test `test_books_never_see_each_other`). Book 1 "Cô Linh" = the first link (migrated from
  moi_settings dd_token). Book 2 "Học viên GV ngoài" (outside teachers): Ms Dung GT, Ms Vân Anh GT, Mr Nhựt 65+,
  Mrs Thương 36+, Phú PTE 42+ — one class each (1 kèm 1; class = the label, course = its tail `_dd_split_label`).
  Owner page **/so-diem-danh** (PIN-locked, links from /moi Thu tiền tab + /may-tinh sidebar): list, copy link, create
  (one class per student or one class), rename, Đổi link, Cất sổ. Classes may name their own teacher (`dd_classes.teacher`)
  → Tổng kết "Theo giáo viên" + Excel column. One-student classes hide "Cả lớp có mặt".
- Tables: `dd_classes` (name, course, days "0..6" = Thứ 2..CN, time_text, sort, archived), `dd_students` (class_id, name,
  sort, archived = "Nghỉ", history kept), `dd_sessions` (class_id, day, state ok|huy, note), `dd_marks` (student_id, day, v P|L|A).
- Legend = her sheet: P Có mặt · L Đi muộn · A Vắng · C Hủy (= session state 'huy', marks of that day deleted).
  A mark makes the lesson 'ok'; clearing the last mark of a lesson without a note deletes the lesson.
- Tabs: **Điểm danh** (one day: classes whose schedule has that weekday, or all when no class has a schedule; "Cả lớp có mặt"
  then tap the exceptions; Hủy buổi with Hoàn tác; note per lesson) · **Bảng tháng** (grid like the sheet, tap a cell)
  · **Tổng kết** (lessons taught/cancelled, attendance %, "Cần chú ý" = ≥2 vắng or ≥3 muộn, Excel, copy text for Zalo,
  lesson log) · **Lớp học** (add / edit / order classes, paste a list of students, all-time totals per student).
- ⚡ Quick add (owner Dec 5 "thêm học sinh mới … nhanh gọn nhất"): "＋ Thêm học viên" under every class (Điểm danh AND
  Lớp học tabs) → type a name → Enter → added, the field stays open + focused for the next name (the card is patched around
  the field, never re-rendered — iOS would drop the keyboard). A pasted list (one per line, "1." stripped) adds all at once.
  Same name as a student who left ("Nghỉ") → that student comes back with the history (`/api/dd/student`, `_dd_add_students`).
- Every change is shown at once and queued in localStorage (`dd_q_*`) → sent in order, retried every 6 s / when online.
- Excel `/api/dd/excel?m=YYYY-MM` (`dd_excel_bytes`): sheet "Điểm danh" in her old layout + "Tổng kết" + "Nhật ký buổi học".
- Data copied on Dec 5 from her sheet screenshot (Com 10, V26.24, Com 11, V26.37, DEMO 36; marks 1–5/12).
- Tests: `tests/test_diem_danh.py`.
