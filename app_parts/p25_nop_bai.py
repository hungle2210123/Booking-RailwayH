# p25_nop_bai — 📝 Nộp bài PTE (owner, Dec 23 2026: "Có thể tạo chung với trang web booking luôn … giống như cái sổ điểm danh").
#  · NOT part of the hotel app: everything lives in core/nop_bai.py (blueprint, own nb_* tables), docs/nop_bai.md.
#  · /nop-bai (behind the PIN) → the teacher's page; /nop-bai/co/<secret> teacher · /nop-bai/<secret> student (open, p20).
from core.nop_bai import bp as _nb_bp
app.register_blueprint(_nb_bp)
