# Báo cáo tổng quát và PDF của phân tích Quant

Trang `/analysis` có phần "Báo cáo tổng quát" sau báo cáo theo module, cho mọi báo cáo người dùng xem được. Phần này gồm chín mục: tóm tắt, cấu thành điểm, xu hướng và thị trường, rủi ro, dự báo 10 phiên, kế hoạch giao dịch, kiểm định thống kê, dấu hiệu kỹ thuật, dữ liệu và giới hạn. Nút "Tải PDF" cho file A4 cùng nội dung.

Báo cáo này dựng từ lần phân tích của người dùng. Báo cáo tuần của ADR 0028 do người vận hành tạo và là sản phẩm riêng.

## Cách dựng
- `apps/web/src/full-report/model.ts` đổi `AnalysisReport` thành danh sách khối nội dung. Bản web (`report-view.tsx`) và bản PDF (`pdf.tsx`) chỉ vẽ lại danh sách đó, nên không lệch số hay lời.
- Biểu đồ mô tả bằng hình cơ bản trong `charts.ts`, vẽ theo bề rộng thật của màn hình hoặc trang giấy.
- PDF tạo trong trình duyệt bằng `@react-pdf/renderer`, chỉ tải thư viện và phông khi người dùng bấm nút. Chữ trong file chọn và tìm được. Máy chủ không tạo và không lưu PDF.
- Xem và tải không gọi API mới và không trừ quota. Hợp đồng API không đổi.

## Quy tắc nội dung
- Số lấy từ payload. Lời sinh bằng luật cố định, không dùng mô hình ngôn ngữ: cùng payload cho ra cùng báo cáo.
- Phần thiếu được bỏ khỏi bảng và nêu ở mục dữ liệu, không thay bằng số mẫu.
- Không nêu xác suất tăng giá vì chưa được hiệu chỉnh (ADR 0020).
- Kế hoạch giao dịch không hợp lệ thì chỉ nêu lý do, không nêu giá vào, dừng lỗ hay mục tiêu.
- `lock_risk_prob_loss_gt_3pct` là khả năng lỗ quá 3% ở cuối kỳ mô phỏng 10 phiên và được ghi đúng như vậy.
- Nón dự báo giãn theo `band_scale` bằng công thức của ADR 0028 để khớp với dải 90% đã công bố.
- Kết quả kiểm định lịch sử chỉ hiện khi `policy` là `absolute-deep-2`, đúng phiên bản đã kiểm định trong `docs/analysis/analysis-engine-validation.md`. Đổi chính sách chấm điểm thì phải cập nhật phần này.
- Nội dung báo cáo bằng tiếng Việt; nút và nhãn quanh báo cáo theo ngôn ngữ người dùng chọn.

## Lý do
Lệnh in của trình duyệt không cho tải một chạm và khó dùng trên điện thoại. Tạo PDF ở máy chủ cần thêm trình duyệt không giao diện trong image và nơi giữ file. Dựng trong trình duyệt tránh cả hai và không đổi service nào.

## Mức bằng chứng
- Báo cáo không in tỷ lệ Kelly. Khối lượng, giá trị vị thế và mức lỗ chỉ in khi kết luận là Tín hiệu tích cực, kèm vốn tham chiếu.
- Báo cáo không nêu lợi suất của các nhóm khuyến nghị. Phần kiểm định dùng số ngoài mẫu 2023–2026 và ghi rõ điều chưa chứng minh được.
- Điểm làm tròn xuống một chữ số thập phân ở mọi nơi, để điểm sát mốc không hiện như đã đạt mốc.
