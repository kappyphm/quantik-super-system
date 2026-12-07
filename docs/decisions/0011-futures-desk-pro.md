# Phòng giao dịch phái sinh VN30F cho gói Pro

Phái sinh hợp đồng tương lai chỉ số VN30 (VN30F) là tính năng của gói QuanTik Pro, chạy trong service riêng `services/futures` với DB riêng.

- Tín hiệu tính ở backend; frontend chỉ trình bày.
- Giá lấy trực tiếp từ nguồn dữ liệu khi cần, không lưu giá. Service chỉ lưu tín hiệu, lệnh giả lập và kết quả backtest theo run_id.
- Chỉ phát hành tín hiệu cho chiến lược đã qua kiểm định ngoài mẫu sau chi phí. Hiện chỉ có phá biên mở cửa (ORB) 15 phút. Mô hình chưa kiểm định chỉ hiển thị dạng thông tin, không phải tín hiệu.
- Mỗi chiến lược có quy tắc tạm dừng tự động khi edge suy giảm.
- Quyền truy cập kiểm tra qua identity service. Futures không gọi screening hay analysis.

Đặc tả nghiệp vụ: `docs/futures/spec.md`. Hợp đồng API: `packages/contracts/futures.openapi.yaml`.
