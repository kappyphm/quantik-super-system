# Kiểm định lịch sử bộ phân tích chuyên sâu

Chạy `services/analysis/app/deep.py` lùi trên lịch sử và đo các chỉ số trong `docs/analysis/analysis-engine-validation.md`.

1. `python3 fetch.py`: tải nến ngày của các mã trong `symbols.json` và VNINDEX vào `VALIDATION_DATA_DIR` (mặc định `/tmp/analysis-validation-data`, ngoài repo).
2. `python3 run_engine.py`: chấm mỗi 10 phiên từ 2019-03, ghi `engine_rows.parquet` vào thư mục dữ liệu. Cần `pandas`, `numpy`, `pyarrow`.
3. `python3 evaluate.py`: in rank IC, ngũ phân vị, nhóm khuyến nghị, hiệu chỉnh `prob_up`, độ phủ dải mô phỏng và kết quả kế hoạch giao dịch.

`symbols.json` là danh sách mã HOSE và HNX đang niêm yết kèm sàn.
