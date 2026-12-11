# Hợp đồng báo cáo phân tích chuyên sâu và khối research

`GET /api/v1/analyses/{job_id}` trả `AnalysisJob`, `GET /api/v1/reports/{report_id}` trả `ReportView`. Cả hai mang `AnalysisReport` với `deep: DeepReport`, định nghĩa trong `packages/contracts/analysis.openapi.json`.

## Cấu trúc
- `DeepReport` mô tả đúng payload `build_deep_report` đang trả: chất lượng dữ liệu, thanh khoản, 14 module, mô phỏng, bối cảnh VNINDEX, đồng thuận, chi phí, kế hoạch vị thế, điểm, hành động, radar.
- Trường bổ sung đều tuỳ chọn. Báo cáo không có trường này vẫn hợp lệ, giao diện hiện trạng thái thiếu.
  - `modules.stats`: `max_drawdown`, `sortino`.
  - `modules.arima`: `bic`, `adf_p`, `forecast_path`.
  - `modules.garch`: `half_life`, `egarch`, `vol_forecast_path`.
  - `modules.hmm.probabilities` khi có mô hình HMM.
  - `modules.trend.r_squared`.
  - `trade_plan`: `tp1`, `tp2`, `kelly_fraction`.
  - `sector`: bối cảnh ngành.
  - `commentary`: nhận định bằng lời, sinh theo quy tắc từ chính các số trong báo cáo.
  - `research`: nón phân vị theo phiên, histogram lợi suất cuối kỳ và lịch sử, nhãn chế độ theo ngày, sụt giảm theo ngày, nhân tố chuẩn hoá, VaR/CVaR.

## Đơn vị
- Lợi suất, xác suất, biến động là tỷ lệ (0.01 = 1%). `slope_annualized_pct` là phần trăm. Chi phí là bps. Giá là VND.
- Phân vị nón thoả p05 ≤ p25 ≤ p50 ≤ p75 ≤ p95.

## Không chứa giá
`research` không có giá, khối lượng hay OHLC: chỉ lợi suất, phần trăm, nhãn trạng thái và ngày. Báo cáo không trở thành nơi lưu dữ liệu giá.

## Lý do
Giao diện báo cáo theo 16 module của thiết kế gốc cần các chuỗi biểu đồ và chỉ số trên. Trước đây phản hồi khai báo `schema: {}`, frontend phải suy cấu trúc từ code backend.
