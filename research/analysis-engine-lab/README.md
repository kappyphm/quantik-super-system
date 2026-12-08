# Phòng thí nghiệm engine phân tích

Nghiên cứu, kiểm thử và mô phỏng lại `services/analysis/app/deep.py` trên lịch sử cổ phiếu HOSE/HNX.

- `lab.py`: tập mã, mốc chấm (mỗi 10 phiên), kết quả 10 phiên, thước đo (rank IC, ngũ phân vị, chỉ số engine). Dữ liệu tải bằng `research/analysis-engine-validation/fetch.py` vào `LAB_DATA_DIR`, ngoài repo.
- Thiết kế và chọn tham số chỉ trên 2019–2022. Giai đoạn 2023–2026 là holdout bị khoá; `holdout.py` (người điều phối) chạy mỗi ứng viên một lần và ghi `results/holdout_log.jsonl`.
- Mỗi nhà nghiên cứu có thư mục riêng (`R01`…): `report.md`, code tái lập, ứng viên engine trong `candidate/app/`.
