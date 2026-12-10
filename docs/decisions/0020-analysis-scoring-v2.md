# Chấm điểm phân tích chuyên sâu theo bằng chứng lịch sử (absolute-deep-2)

Báo cáo phân tích chuyên sâu dùng chính sách `absolute-deep-2` trong `services/analysis/app/deep.py`:

- Trọng số điểm cuối: rủi ro giảm giá (`lock_safety`) 0,25 và chất lượng xu hướng 0,15 là hai thành phần chính. Các đầu vào momentum ngắn hạn (`forecast_ret`, `alpha_composite`, `hmm_regime`, `cmf`) giữ trọng số nhỏ. Sharpe quá khứ, độ tin cậy dự báo và chất lượng phân phối gần như bằng 0. Thanh khoản 0,12 và chất lượng dữ liệu 0,10 giữ vai trò điều kiện nền.
- `BUY_NOW` cần đồng thời: điểm từ 80 (nhóm SWING BUY), chế độ VNINDEX không phải CRISIS, BEAR hay UNKNOWN, và kế hoạch giao dịch hợp lệ. Timing từ bỏ phiếu hướng không còn là điều kiện của `BUY_NOW`; nó vẫn dùng cho `AVOID`.
- Kế hoạch giao dịch hợp lệ khi đủ lô và kỳ vọng mô phỏng sau phí khứ hồi dương. Ngưỡng lợi nhuận ròng dự báo tối thiểu không còn chặn kế hoạch.
- Mô phỏng rủi ro dùng filtered historical simulation: phương sai GARCH(1,1) cập nhật theo phần dư chuẩn hoá lấy mẫu lại từ lịch sử của chính mã, mỗi phiên bị chặn theo biên độ sàn (HOSE 7%, HNX 10%, UPCOM 15%; mặc định HOSE khi không biết sàn). Dải p05–p95 được giãn theo hệ số conformal 1,28.
- `prob_up` là đại lượng mô hình, gắn cờ `prob_up_calibrated = false`.

Lý do: kiểm định trên lịch sử cổ phiếu HOSE/HNX 2019–2026 (`docs/analysis/analysis-engine-validation.md`) cho thấy:
- Các đầu vào momentum có rank IC ngoài mẫu 2023–2026 xấp xỉ 0.
- Thành phần rủi ro giảm giá giữ IC dương ổn định.
- Quy tắc `BUY_NOW` dựa trên dự báo momentum trên 2% chọn các mã vừa tăng nóng.

Giới hạn: các trọng số được chọn khi đã biết IC ngoài mẫu của từng thành phần. Vì vậy kết quả 2023–2026 của điểm cuối không phải kiểm định độc lập. Định hướng này phù hợp với nghiên cứu nhân tố cổ phiếu VN 11/2026 làm trên dữ liệu và quy trình riêng.
