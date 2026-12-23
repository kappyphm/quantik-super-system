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

## Báo cáo định lượng tuần (ADR 0028)
- GET /api/v1/weekly-reports?symbol=&limit=&cursor= -> WeeklyReportList; GET /api/v1/weekly-reports/{report_id} -> WeeklyReportView. Chỉ gói Pro (gói khác nhận 403 PLAN_REQUIRED). Danh sách không trừ quota; mở báo cáo trừ 1 quota analysis một lần cho mỗi tài khoản, mã và tuần (hết quota nhận 403 QUOTA_EXCEEDED).
- POST /internal/weekly-reports (X-Internal-Token, body symbol) -> 202 WeeklyJob; GET /internal/weekly-reports/{job_id} -> WeeklyJob. Chỉ người vận hành gọi. Job SUCCEEDED là báo cáo đã phát hành.
- Trong báo cáo, `deep` là DeepReport tại phiên chốt tuần, khối `weekly` là WeeklyReport.
Mã lỗi của job: EXCHANGE_UNKNOWN, EXCHANGE_NOT_VALIDATED, INSUFFICIENT_HISTORY, NO_SESSION_IN_WEEK, DATA_QUALITY_FAIL, ANALYSIS_ERROR, mã lỗi của nguồn giá.

## Quét lọc
- GET /api/v1/screenings/latest?slot=ALL|AM|PM -> header run đã công bố.
- GET /api/v1/screenings/{run_id}/board -> ScreeningBoard (1 lần gọi, FE ưu tiên).
- GET /api/v1/screenings/{run_id}/results?group=OVERALL|DISTRIBUTION -> ScreeningPage (fallback).
- GET /api/v1/screenings/{run_id}/symbols/{symbol} -> ScreeningDetail.
Mã lỗi: SCREENING_QUOTA_EXCEEDED khi hết quota đọc.
- GET /api/v2/screenings/latest?slot=AM|PM|LATEST -> QuantLatest: header board quant đã công bố, không trừ quota. `unlocked` đúng khi tài khoản đã trừ quota cho board này, mở lại không tốn quota; sai khi chưa có board, không có danh tính hoặc mở board sẽ trừ quota.
- GET /api/v2/screenings/{board_id} -> QuantBoard: tối đa 5 mã Tốt và 5 mã Tránh. Người dùng cuối thấy thứ hạng và lý do (tối đa 3 factor kèm chiều tác động); dự báo lợi suất và dải dự báo không có trong board public. Mã Tránh mang điểm rủi ro holder, không bắt buộc có dự báo hay factor. Trừ quota một lần mỗi board mỗi tài khoản như board v1.
- Danh tính v2: gateway lấy account id từ token phiên đã xác thực và ghi đè header `x-account-id`, không nhận giá trị client gửi. Endpoint trừ quota từ chối thiếu danh tính hoặc `anonymous` bằng 401 và không trừ gì.
- Lỗi v2 cùng định dạng v1 (`{"detail": "<MÃ>"}`): 401 UNAUTHENTICATED, 402 SCREENING_QUOTA_EXCEEDED, 404 BOARD_NOT_FOUND.
- Board v2 thay v1 khi board public chuyển sang mô hình quant (ADR 0012); v1 được gỡ cùng 21 tiêu chí.

## Hợp đồng tương lai chỉ số
- GET /api/v1/futures/{underlying}?start=&capital= (underlying VN30 hoặc VN100) -> FuturesSummary: hợp đồng gần nhất và ngày đáo hạn, basis so với chỉ số, ATR, biến động, xu hướng ngày (bối cảnh chưa kiểm định), thư viện chiến lược trong phiên VN30F (`intraday`: trạng thái hôm nay, sức khoẻ edge, backtest, số liệu kiểm định), khối lượng gợi ý theo vốn, kết quả backtest, 10 giao dịch gần nhất và tối đa 250 phiên giá gần nhất (không lưu). Chỉ gói Pro (gói khác nhận 403 PLAN_REQUIRED), trừ 1 quota analysis, hoàn lại khi không tạo được kết quả vì bất kỳ lỗi nào (503 với mã lỗi nguồn hoặc FUTURES_UNAVAILABLE). Kết quả cache trong bộ nhớ 20 phút, cache hit vẫn trừ quota. Chỉ có hợp đồng tháng gần nhất, chưa có đường cong kỳ hạn.
- GET /api/v1/futures/{underlying}/intraday (chỉ VN30) -> FuturesIntraday: làm mới thư viện chiến lược trong phiên. Chỉ gói Pro (403 PLAN_REQUIRED), không trừ quota (ADR 0019). Kết quả dùng chung cho mọi người dùng, cache 60 giây theo underlying và ngày. VN100 trả 404 NO_INTRADAY_STRATEGIES; lỗi tính toán trả 503 FUTURES_UNAVAILABLE.
Mã lỗi: UNKNOWN_UNDERLYING, INVALID_RANGE, QUOTA_EXCEEDED, DNSE_CREDENTIAL_MISSING, PROVIDER_ERROR, NO_DATA.

## Thị trường, danh mục, gói
- GET /api/v1/instruments?cursor=&exchange=HOSE|HNX|UPCOM.
- GET market/latest, market/candles qua proxy FE (api-proxy allowlist); GET|PUT portfolio (portfolio_api.py).
- Plans/orders/payments qua billing_api.py: danh sách gói, tạo đơn, xem đơn, webhook SePay (đổi PayOS ở hệ mới).
- GET /health/live; GET /health/ready (kiểm tra schema_revision).

## Chưa xác định từ code
- Schema request/response đầy đủ từng endpoint nằm ở các model Pydantic trong api.py/billing_api.py/portfolio_api.py; bản này liệt kê đường dẫn và vai trò, khi cài đặt phải trích schema từ các model đó.
