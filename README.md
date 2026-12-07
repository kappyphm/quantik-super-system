# Quantik Super System

Hệ thống Quantik xây lại từ đầu. Production hiện tại (quantik.io.vn) là prototype tham chiếu.

## Cấu trúc
- `services/screening` — quét lọc toàn sàn (Long phụ trách docs + nghiệp vụ), DB riêng
- `services/analysis` — phân tích chuyên sâu theo yêu cầu từng mã (Khánh phụ trách), DB riêng
- `services/futures` — phòng phái sinh VN30F cho gói Pro, DB riêng
- `services/identity` — tài khoản, gói đăng ký, quota, thanh toán PayOS, DB riêng
- `apps/web` — frontend, giao diện giữ sát production hiện tại; trang chủ đóng băng, cấm thay đổi
- `packages/contracts` — hợp đồng API dùng chung, chỉ chứa schema
- `infra` — compose, deploy
- `docs` — tài liệu dự án

## Nguyên tắc
- Hai service không dùng chung DB, không đọc kho của nhau; giao tiếp duy nhất qua API trong contracts.
- Gói sử dụng, người dùng, cơ cấu giá: giữ nguyên chính sách dịch vụ hiện tại.
- Thanh toán: PayOS.
- Mọi việc qua issue -> branch -> PR -> CI xanh -> Khánh hoặc Long duyệt mới merge.
