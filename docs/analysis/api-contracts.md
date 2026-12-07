# Hợp đồng API hiện tại (trích từ service/api.py và các *_api.py)

## Xác thực
- POST /api/v1/admin/auth/login | /refresh | /logout; GET /api/v1/admin/me.
- GET /api/v1/auth/google/start; GET /api/v1/auth/google/callback; POST /api/v1/auth/exchange; POST /api/v1/auth/demo/exchange; POST /api/v1/auth/refresh; POST /api/v1/auth/logout.
- Callback Google: trình duyệt (Accept text/html) nhận 302 về trang web /login/callback với access_token, refresh_token, expires_in, refresh_expires_in, account_id trong URL fragment; lỗi đăng nhập chuyển về /login?error=<mã lỗi>. Client API (không có Accept text/html hoặc ?format=json) nhận JSON token như cũ.
- GET /api/v1/me; PATCH /api/v1/me/profile; GET /api/v1/me/usage.
Phiên: cookie httpOnly, SameSite strict, secure ở production; lỗi xác thực trả AuthError có mã.

## Phân tích
- POST /api/v1/analyses -> 202, body AnalysisRequest (symbol, target_session tuỳ chọn, sizing tuỳ chọn), trả job.
- GET /api/v1/analyses/options?target_session= -> danh sách mã + phiên.
- GET /api/v1/analyses/previous-session?before=&symbol= (symbol khớp ^[A-Z0-9]{2,16}$).
- GET /api/v1/analyses?cursor= -> danh sách job của tài khoản.
- GET /api/v1/analyses/{job_id} -> trạng thái job.
- GET /api/v1/reports/{report_id} -> ReportResult.
Mã lỗi tiêu biểu: SYMBOL_SNAPSHOT_INELIGIBLE, SNAPSHOT_NOT_READY, SNAPSHOT_DEPENDENCY_CORRUPTED, SNAPSHOT_ENGINE_UNAVAILABLE, DATA_QUALITY_FAIL, hết quota phân tích.

## Quét lọc
- GET /api/v1/screenings/latest?slot=ALL|AM|PM -> header run đã công bố.
- GET /api/v1/screenings/{run_id}/board -> ScreeningBoard (1 lần gọi, FE ưu tiên).
- GET /api/v1/screenings/{run_id}/results?group=OVERALL|DISTRIBUTION -> ScreeningPage (fallback).
- GET /api/v1/screenings/{run_id}/symbols/{symbol} -> ScreeningDetail.
Tài khoản trừ quota lấy từ claim sub của access token trong header Authorization (RS256, cùng khoá công khai với Analysis); không có token thì là anonymous. Header X-Account-Id do client gửi không được dùng và bị cổng xoá.
Mã lỗi: SCREENING_QUOTA_EXCEEDED khi hết quota đọc; TOKEN_INVALID (401) khi có Authorization nhưng token không hợp lệ.

## Thị trường, danh mục, gói
- GET /api/v1/instruments?cursor=&exchange=HOSE|HNX|UPCOM.
- GET market/latest, market/candles qua proxy FE (api-proxy allowlist); GET|PUT portfolio (portfolio_api.py).
- Plans/orders/payments qua billing_api.py: danh sách gói, tạo đơn, xem đơn, webhook SePay (đổi PayOS ở hệ mới).
- GET /health/live; GET /health/ready (kiểm tra schema_revision).

## Chưa xác định từ code
- Schema request/response đầy đủ từng endpoint nằm ở các model Pydantic trong api.py/billing_api.py/portfolio_api.py; bản này liệt kê đường dẫn và vai trò, khi cài đặt phải trích schema từ các model đó.
