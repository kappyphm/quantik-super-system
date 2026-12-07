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
Mã lỗi: SCREENING_QUOTA_EXCEEDED khi hết quota đọc.

## Hợp đồng tương lai chỉ số
- GET /api/v1/futures/{underlying}?start=&capital= (underlying VN30 hoặc VN100) -> FuturesSummary: hợp đồng gần nhất và ngày đáo hạn, basis so với chỉ số, ATR, biến động, tín hiệu xu hướng, khối lượng gợi ý theo vốn, kết quả backtest, 10 giao dịch gần nhất và tối đa 250 phiên giá gần nhất (không lưu). Chỉ gói Pro (gói khác nhận 403 PLAN_REQUIRED), trừ 1 quota analysis, hoàn lại khi không nạp được dữ liệu.
Mã lỗi: UNKNOWN_UNDERLYING, INVALID_RANGE, QUOTA_EXCEEDED, DNSE_CREDENTIAL_MISSING, PROVIDER_ERROR, NO_DATA.

## Chứng quyền có bảo đảm
- GET /api/v1/warrants/{symbol}?rate=&vol= (mã CW dạng C + 7 ký tự) -> WarrantSummary: điều khoản, giá CW gần nhất, giá đóng cửa cơ sở, cửa sổ thanh toán 5 phiên, giá lý thuyết theo bình quân 5 phiên và Black-Scholes, biến động hàm ý, Greeks, premium, hoà vốn, gearing và tối đa 120 phiên giá gần nhất của CW và cổ phiếu cơ sở (không lưu). Chỉ gói Pro (gói khác nhận 403 PLAN_REQUIRED), trừ 1 quota analysis, hoàn lại khi không nạp được dữ liệu.
- GET /api/v1/warrants?underlying= -> WarrantList: điều khoản các CW chưa qua ngày đáo hạn. Chỉ gói Pro, không trừ quota.
Mã lỗi: UNKNOWN_WARRANT, INVALID_UNDERLYING, QUOTA_EXCEEDED, SSI_CREDENTIAL_MISSING, DNSE_CREDENTIAL_MISSING, CW_TERMS_MISSING, PROVIDER_ERROR, NO_DATA.

## Thị trường, danh mục, gói
- GET /api/v1/instruments?cursor=&exchange=HOSE|HNX|UPCOM.
- GET market/latest, market/candles qua proxy FE (api-proxy allowlist); GET|PUT portfolio (portfolio_api.py).
- Plans/orders/payments qua billing_api.py: danh sách gói, tạo đơn, xem đơn, webhook SePay (đổi PayOS ở hệ mới).
- GET /health/live; GET /health/ready (kiểm tra schema_revision).

## Chưa xác định từ code
- Schema request/response đầy đủ từng endpoint nằm ở các model Pydantic trong api.py/billing_api.py/portfolio_api.py; bản này liệt kê đường dẫn và vai trò, khi cài đặt phải trích schema từ các model đó.
