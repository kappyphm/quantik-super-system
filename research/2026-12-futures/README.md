# Kiểm định 20 chiến lược futures trên VN30F1M

Nghiên cứu, không phải khuyến nghị đầu tư. Mọi kết quả là mô phỏng trên dữ liệu lịch sử.

## Dữ liệu

- Nguồn: API chart công khai của DNSE (`api.dnse.com.vn/chart-api/v2/ohlcs/`), tải bằng `harness/fetch.py` vào thư mục cache ngoài repo (`VN_DATA_DIR`). Không lưu dữ liệu giá trong repo.
- VN30F1M, VN30F2M: 1D, 1H, 15, 5, 1 phút từ 2018-10. VN30 và VNINDEX: 1D, 15, 5, 1 phút. 30 mã VN30: 1D và 5 phút.
- Chuỗi liên tục VN30F1M: đổi hợp đồng ở phiên đầu tiên sau thứ Năm tuần thứ ba; điều chỉnh cộng dồn ngược theo chênh lệch đóng cửa F2M − F1M của phiên trước ngày đổi.
- Nến 5 phút 09:00–14:25 cộng nến ATC 14:45 (o = h = l = c = giá ATC). Bỏ nến lẻ 11:30 và 12:55.

## Quy ước mô phỏng (`harness/vnf.py`)

- Chiến lược là hàm `positions(data) -> pd.Series`: vị thế mục tiêu (số hợp đồng) quyết định tại giá đóng của mỗi nến 5 phút. Harness khớp ở giá mở của nến kế tiếp.
- Chi phí mỗi chiều: phí 0,057 điểm (5.700 VND) + trượt giá 1 bước (0,1 điểm). Kiểm tra độ nhạy 0 và 2 bước. Phí qua đêm 0,0255 điểm mỗi đêm lịch. Giữ vị thế qua ngày đổi hợp đồng tính thêm một vòng phí.
- 1 điểm = 100.000 VND một hợp đồng. Ký quỹ giả định 20% giá trị danh nghĩa.
- Sharpe: lợi nhuận ngày trên danh nghĩa (kể cả ngày không có vị thế) × √250. t Newey-West lag 5. Khoảng tin cậy 95% của Sharpe bằng stationary block bootstrap.

## Cửa sổ kiểm định

| Cửa sổ | Khoảng thời gian | Vai trò |
|---|---|---|
| PRE | 2018-10 → 2026-05-29 | Thiết kế, chọn tham số, huấn luyện |
| OOS6 | 2026-06-01 → phiên cuối | Mô phỏng liên tục 6 tháng, kết quả chính |
| OOS3 | 2026-09-01 → phiên cuối | 3 tháng gần nhất |

- Tham số chỉ được chọn bằng `vnf.dev_eval` (chỉ thấy PRE). `vnf.run` chạy cấu hình cuối một lần trên toàn bộ dữ liệu; mỗi lần gọi được ghi vào `results/run_log.jsonl`.
- Mô hình học máy chỉ được huấn luyện lại theo walk-forward bằng dữ liệu trước thời điểm quyết định.
- `vnf.check_lookahead` chạy lại chiến lược trên dữ liệu bị cắt tại nhiều thời điểm ngẫu nhiên (một nửa trong OOS) và yêu cầu vị thế trùng khớp tuyệt đối. Chiến lược trượt kiểm tra này bị loại.

## Cấu trúc

- `harness/`: tải dữ liệu, mô phỏng, thống kê, kiểm tra look-ahead.
- `strategies/sNN_*.py`: mỗi chiến lược một file; `s00_example_orb15.py` là mẫu.
- `results/SNN.json`, `results/SNN_daily.csv`: kết quả; `results/SNN_research.md`: tài liệu nghiên cứu của chiến lược.
- `REPORT.md`: tổng hợp và xếp hạng.
