# Tài khoản, gói, quota, thanh toán hiện tại

## Tài khoản (`service/identity.py`, `service/google_auth.py`, `service/demo.py`)
- Đăng nhập Google OAuth; phiên refresh lưu `refresh_sessions` (`models.py:51`), token đã dùng `used_refresh_tokens` (`:63`), chống dò mật khẩu `login_throttles` (`:69`).
- Tài khoản Demo bằng mã (`demo_codes`, `models.py:39`), admin cấp và thu hồi qua API admin.
- Hồ sơ người dùng: `GET /me`, `PATCH /me/profile` (`service/api.py:250-254`).

## Gói và quota (`service/billing.py:21` PlanInput)
- Gói có: giá VND, thời hạn, `analysis_quota`, `screening_quota`, `active_limit`, cờ tính năng screening/analysis (`billing.py:21-41`). Phiên bản gói ở `plan_versions` (`models.py:363`), thuê bao ở `subscriptions` (`:431`).
- Quota phân tích: `quota_buckets` + `daily_limits.py`; quota đọc quét: `screening_access.py` + `screening_usages`. Hoàn quota khi job lỗi: `quota_refunds`. Mọi lần dùng ghi `usage_ledger`.

## Thanh toán SePay + VietQR (`service/billing.py`)
- Tạo đơn: sinh mã tham chiếu + nội dung chuyển khoản (`billing.py:156-191`), lưu `purchase_orders` (`models.py:383`), ý định mua `purchase_intents` (`:404`).
- QR hiển thị từ `https://vietqr.app/img` (`billing.py:124`).
- SePay bắn webhook (`billing.py:47` model Webhook, xác thực API key `billing.py:86-90`), nhận tiền qua `receive` (`:281`), khớp đơn rồi cấp gói qua `grant` (`:207`), lệch tiền xử lý ở `mismatch` (`:247`), đối soát thủ công `reconcile` (`:323`). Tiền vào lưu `bank_payments` (`models.py:411`).

## Phạm vi cho hệ mới
- Giữ nguyên: chính sách gói, giá, quota, mô hình đơn, cấp gói, ledger, hoàn quota. Chuyển nguyên khối sang identity service.
- Đổi: tầng tạo QR/link thanh toán + webhook + đối soát từ SePay/VietQR sang PayOS trong cùng ranh giới billing; FE chỉ đổi cách hiển thị thanh toán và trạng thái chờ.
