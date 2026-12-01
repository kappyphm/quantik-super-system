# Đặc tả tài khoản, gói, quota, thanh toán

## Mô hình gói (billing.py:21 PlanInput)
Trường: name, price_vnd, duration_days, analysis_quota (1..100000, alias daily_request_limit), screening_quota (mặc định 5), active_limit, features {screening, analysis}, available, replaces_plan_id. plan_view bổ sung currency VND, renewal PREPAID_NEXT_PERIOD, quota_period DAY, quota_timezone Asia/Ho_Chi_Minh.

## Luồng đơn và cấp gói (billing.py)
1. create_order (dòng 156): tạo purchase_orders với mã tham chiếu + nội dung chuyển khoản, trạng thái chờ thanh toán, khoá idempotency theo key.
2. Thanh toán hiện tại: FE hiển thị QR VietQR (vietqr.app/img, dòng 124), người dùng chuyển khoản ngân hàng.
3. receive webhook SePay (dòng 281): xác thực API key (dòng 86), ghi bank_payments, khớp số tiền + nội dung với đơn.
4. grant (dòng 207): khớp đúng thì tạo subscriptions (valid_from/valid_until), quota_total = analysis_quota của gói, ghi usage_ledger/audit.
5. mismatch (dòng 247): lệch tiền/nội dung thì giữ đơn chờ đối soát; reconcile (dòng 323) cho admin khớp thủ công kèm lý do.
6. cancel_order (dòng 264): huỷ đơn chưa thanh toán.

## Quota
- Phân tích: quota_buckets theo subscription + ngày (daily_limits.py:22), daily_created đếm job tạo trong ngày; hoàn quota qua quota_refunds khi job lỗi hệ thống.
- Quét: screening_usages + screening_access.consume_view trừ mỗi lần đọc kết quả theo screening_quota của gói.

## Phạm vi đổi PayOS
Thay 3 điểm: tạo link/QR thanh toán, xác thực webhook, đối soát tự động. Giữ nguyên: mô hình đơn, cấp gói, quota, ledger, audit, đối soát thủ công. FE chỉ đổi phần hiển thị thanh toán và trạng thái chờ.

## Tài khoản
Đăng nhập Google OAuth (google_auth.py) + mã demo (demo.py, bảng demo_codes); refresh_sessions xoay vòng, used_refresh_tokens chống dùng lại; login_throttles giới hạn đăng nhập sai; audit_events ghi sự kiện nhạy cảm.
