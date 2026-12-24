# Báo cáo tổng quát và PDF của phân tích Quant

Trang `/analysis` có phần "Báo cáo tổng quát" sau báo cáo theo module, cho mọi báo cáo người dùng xem được. Nút "Tải PDF" cho file A4 cùng nội dung.

## Bố cục
1. Tổng quan: kết luận, chỉ số chính, thang điểm, radar 12 nhân tố chấm điểm, rủi ro cần xem trước, bảng kết quả của 16 module.
2. Mười sáu module, đánh số 01–16 theo thiết kế gốc: Hiệu suất, Phân phối, ARIMA, GARCH, HMM, Kỹ thuật, Alpha, Thị trường & ngành, Đồng thuận, Monte Carlo, Chi phí, Kế hoạch vị thế, Thanh khoản, Dữ liệu, Quyết định, Nhận định. Mỗi module nêu mô hình đo gì, toàn bộ kết quả mô hình trả về và biểu đồ khi có dữ liệu.
3. Phụ lục: 21 dấu hiệu giá và khối lượng; kiểm định và giới hạn.

Mỗi module kết thúc bằng phần lập luận: vì sao, hiểu thế nào, ảnh hưởng tới điểm. Bốn mặt 3D (cú sốc GARCH, phân phối Monte Carlo theo phiên, tỷ lệ hoà vốn của kế hoạch, độ nhạy của điểm) được tính từ kết quả đã công bố bằng công thức ghi dưới hình; trên web xoay được, trong PDF là góc nhìn cố định. Các phép suy ra nằm ở `insight.ts`.

Module không có kết quả vẫn giữ chỗ, ghi rõ là thiếu và vì sao. Radar để trống trục thiếu dữ liệu: engine tạm tính các nhân tố đó, và báo cáo nêu điều này ở module Quyết định.

Báo cáo này dựng từ lần phân tích của người dùng. Báo cáo tuần của ADR 0028 do người vận hành tạo và là sản phẩm riêng.

## Cách dựng
- `apps/web/src/full-report/model.ts` và `modules.ts` đổi `AnalysisReport` thành danh sách khối nội dung. Bản web (`report-view.tsx`) và bản PDF (`pdf.tsx`) chỉ vẽ lại danh sách đó, nên không lệch số hay lời.
- Biểu đồ mô tả bằng hình cơ bản trong `charts.ts`, vẽ theo bề rộng thật của màn hình hoặc trang giấy.
- PDF tạo trong trình duyệt bằng `@react-pdf/renderer`, chỉ tải thư viện và phông khi người dùng bấm nút. Chữ trong file chọn và tìm được. Máy chủ không tạo và không lưu PDF.
- Xem và tải không gọi API mới và không trừ quota. Hợp đồng API không đổi.

## Quy tắc nội dung
- Số lấy từ payload. Lời sinh bằng luật cố định, không dùng mô hình ngôn ngữ: cùng payload cho ra cùng báo cáo.
- Phần thiếu được bỏ khỏi bảng và nêu ở mục dữ liệu, không thay bằng số mẫu.
- Không nêu xác suất tăng giá vì chưa được hiệu chỉnh (ADR 0020).
- Kế hoạch giao dịch không hợp lệ thì chỉ nêu lý do, không nêu giá vào, dừng lỗ hay mục tiêu.
- `lock_risk_prob_loss_gt_3pct` là tỷ lệ kịch bản có giá giảm hơn 3% ở cuối kỳ mô phỏng 10 phiên, chưa tính phí, và được ghi đúng như vậy.
- Nón dự báo chỉ giãn P05 và P95 theo `band_scale`, khớp với dải 90% đã công bố. P25, P50, P75 giữ nguyên mô phỏng vì hệ số giãn chưa được kiểm định cho chúng.
- Kết quả kiểm định lịch sử chỉ hiện khi `policy` là `absolute-deep-2`, đúng phiên bản đã kiểm định trong `docs/analysis/analysis-engine-validation.md`. Đổi chính sách chấm điểm thì phải cập nhật phần này.
- Nội dung báo cáo bằng tiếng Việt; nút và nhãn quanh báo cáo theo ngôn ngữ người dùng chọn.

## Lý do
Lệnh in của trình duyệt không cho tải một chạm và khó dùng trên điện thoại. Tạo PDF ở máy chủ cần thêm trình duyệt không giao diện trong image và nơi giữ file. Dựng trong trình duyệt tránh cả hai và không đổi service nào.

## Mức bằng chứng
- Báo cáo không in tỷ lệ Kelly và kỳ vọng sau phí của kế hoạch giá: mô phỏng khớp lệnh đúng mức dừng lỗ nên kỳ vọng này cao hơn thực tế, và kế hoạch chưa được kiểm định sau phí. Khối lượng, giá trị vị thế và mức lỗ chỉ in khi kết luận là Tín hiệu tích cực, kèm vốn tham chiếu.
- Chỉ số Hurst không được dùng để kết luận xu hướng: trên mẫu ngắn nó thường vượt 0,5 cả khi giá đi ngẫu nhiên.
- Báo cáo không nêu lợi suất của các nhóm khuyến nghị. Phần kiểm định dùng số ngoài mẫu 2023–2026 và ghi rõ điều chưa chứng minh được.
- Điểm làm tròn xuống một chữ số thập phân ở mọi nơi, để điểm sát mốc không hiện như đã đạt mốc.
