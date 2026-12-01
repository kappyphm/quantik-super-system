# Tổng quan hệ thống cũ (prototype production)

## Actors
- Khách chưa đăng nhập: xem trang chủ, trang giới thiệu gói.
- Người dùng đã đăng nhập (Google OAuth, `service/google_auth.py`, route `/api/v1/auth/google/start` tại `service/api.py:190`): theo gói Free/Pro, bị giới hạn quota phân tích và quota đọc kết quả quét.
- Tài khoản Demo (mã demo, `service/demo.py`, route `/api/v1/auth/demo/exchange` tại `service/api.py:215`): dùng thử, bị chặn một số thao tác (mã lỗi DEMO_ORDER_NOT_ALLOWED ở FE `lib/api/client.ts`).
- Admin: đăng nhập riêng (`/api/v1/admin/auth/login`, `service/api.py:158`), quản lý user, gói, đơn, đối soát, lịch chạy, tích hợp SePay/vnstock.

## Miền nghiệp vụ
1. Quét lọc toàn sàn: lịch chạy 2 phiên/ngày, cào dữ liệu, chấm điểm, snapshot, công bố board. Chi tiết: `screening-flow.md`.
2. Phân tích chuyên sâu (Quant): phân tích từng mã trên snapshot đã lọc. Chi tiết: `analysis-flow.md`.
3. Tài khoản, gói, quota: `service/identity.py`, `service/billing.py`, `service/daily_limits.py`, `service/screening_access.py`. Chi tiết: `identity-billing.md`.
4. Thanh toán: SePay + VietQR chuyển khoản (`service/billing.py:47-124`).
5. Danh mục đầu tư: giá thật + mô phỏng ở client, BE lưu trữ (`service/portfolio_api.py`).
6. Phái sinh: dữ liệu tĩnh, khoá theo gói Pro (FE `app/(workspace)/phai-sinh/page.tsx`).
7. Dữ liệu thị trường: vnstock nguồn DNSE (`service/vnstock_provider.py:34`), lưu lịch sử giá vào DB (xem `data-model.md`).

## Bản đồ màn hình FE <-> API BE
FE gọi BE qua proxy allowlist cố định `frontend/src/lib/server/api-proxy.ts:4-21`, không phải proxy tuỳ ý.

| Màn hình FE | Component | API BE |
|---|---|---|
| `/` trang chủ | `components/home/home-page.tsx` | không gọi API |
| `/login` | auth | `/api/v1/auth/google/*`, `/auth/exchange`, `/auth/demo/exchange` |
| `/screener` | `components/screener.tsx` | `GET /screenings/latest`, `GET /screenings/{run_id}/board`, `GET /screenings/{run_id}/results`, `GET /screenings/{run_id}/symbols/{symbol}` (`service/api.py:358-447`) |
| `/analysis` | `components/analysis.tsx`, `quant-request.tsx` | `POST /analyses` (202), `GET /analyses/options`, `GET /analyses/previous-session`, `GET /analyses/{job_id}`, `GET /reports/{report_id}` (`service/api.py:277-331`) |
| `/portfolio` | `components/portfolio-intelligence.tsx` | `GET /market/latest`, `GET /market/candles`, `GET|PUT /portfolio` (`service/portfolio_api.py:59-114`) |
| `/plans`, `/account/*`, `/orders/[id]` | `components/account/customer.tsx` | `plans`, `me`, `me/usage`, `subscription`, `orders`, `payments` (proxy allowlist dòng 13) |
| `/dashboard`, `/charts` | `dashboard.tsx`, `chart-workspace.tsx` | dữ liệu mẫu (mock), không gọi API thật |
| `/phai-sinh` | desk tĩnh | không gọi API thị trường thật |
| `/admin/*` | `components/admin/*` | nhóm `admin/*` trong proxy allowlist |
