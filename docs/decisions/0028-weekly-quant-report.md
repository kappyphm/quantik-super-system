# Báo cáo định lượng tuần cho từng cổ phiếu

Trạng thái: đề xuất, chờ Khánh hoặc Long duyệt.

Analysis phát hành báo cáo định lượng tuần cho từng cổ phiếu, khổ 16:9, chốt ở phiên cuối tuần. Nội dung chỉ gồm kết quả của engine phân tích; không có nhận định vĩ mô, ngành hay định giá cơ bản. Bản mẫu nằm ở `research/2026-12-weekly-quant-report/`.

## Nhịp phát hành
- Mỗi tuần một kỳ. Giữa hai tuần liền nhau, trung vị mức đổi điểm là 4,7 và 41% số lần đổi xếp hạng, nên mỗi kỳ có nội dung mới.
- Mức đổi dưới 5 điểm được ghi là chưa đáng kể. Khuyến nghị đổi ở 27% số tuần trong khi tầm dự báo là 10 phiên, nên báo cáo trình bày trạng thái và không trình bày việc đổi nhãn như một tín hiệu.
- Mỗi kỳ công khai kết quả các dải dự báo cũ đã đủ 10 phiên.

## Nội dung
- Mười ba trang: bìa, tóm tắt, thay đổi trong tuần, sức mạnh tương đối, cổ phiếu cùng nhịp, biến động, thanh khoản, dự báo 10 phiên, kiểm chứng dự báo, phép thử quy luật lặp lại, kịch bản, mức giá, phương pháp và giới hạn.
- Nhóm cùng nhịp chọn bằng tương quan lợi suất sau khi trừ VN-Index, không dùng phân ngành. Phép đo này chỉ mô tả, không tham gia chấm điểm, nên không trái ADR 0004.
- Mùa vụ và giai đoạn tương tự không đạt kiểm chứng, nên chỉ xuất hiện như phép thử và không tham gia điểm số hay dự báo.
- Chữ sinh bằng luật cố định từ số liệu, không dùng mô hình ngôn ngữ. Cùng dữ liệu đầu vào cho ra cùng báo cáo.
- Xác suất tăng giá không xuất hiện vì chưa được hiệu chỉnh. Trang phương pháp nêu IC từng thành phần và giới hạn kiểm định.
- PDF chỉ được xuất khi qua bước soát chữ tự động.

## Dùng lại engine và hợp đồng phân tích
- Engine: gọi `build_deep_report` nguyên bản cho phiên chốt tuần này và tuần trước. Không có công thức chấm điểm thứ hai.
- Hợp đồng: phần lõi của mỗi kỳ là schema `DeepReport` hiện có, dùng lại bằng tham chiếu.

| Nội dung | Nguồn |
|---|---|
| Điểm, thành phần, trọng số, hệ số thị trường | `final_score` |
| Dải 10 phiên, phân bố cuối kỳ, VaR, CVaR | `research`, `simulation_risk` |
| Mức giảm từ đỉnh, biến động, GARCH, beta, dòng tiền, hỗ trợ, kháng cự | `research.drawdown`, `modules` |
| Thanh khoản, chi phí, kế hoạch giao dịch | `liquidity`, `cost`, `trade_plan` |
| Thay đổi trong tuần | Tính từ hai `DeepReport` |
| Điểm 26 tuần, dải cũ và kết quả thật, chuỗi lợi suất so với VN-Index, chuỗi biến động, giá trị giao dịch theo tuần, phát lại 5 phiên, bảng kỳ vọng dừng lỗ và mục tiêu, nhóm cùng nhịp, phép thử quy luật | Chưa có trong hợp đồng, cần khối mới |

- `research.cone` là phân vị mô phỏng gốc, còn `simulation_risk` đã giãn 1,28 lần. Báo cáo tuần giãn cả nón theo cùng hệ số để hai chỗ khớp nhau.
- Giá trị giao dịch theo tuần cần được duyệt riêng, vì ADR 0021 không cho dữ liệu khối lượng vào khối `research`.

## Dữ liệu
- Giá lấy trực tiếp từ nguồn chính thức cho mỗi lần dựng và xoá khi dựng xong.
- Biểu đồ giá thể hiện bằng lợi suất. Báo cáo chỉ nêu bằng đồng giá đóng cửa kỳ báo cáo và các mức giá.
- Kịch bản tuần tới dùng các khối 5 phiên có thật, không dùng đường giá đi đều vì đường đó hạ biến động và làm điểm tăng sai.

## Điều kiện trước khi làm trong service
- Hợp đồng API cho báo cáo tuần được duyệt qua PR riêng.
- Xác định báo cáo tuần thuộc gói nào và có trừ quota hay không, trong khuôn khổ chính sách dịch vụ hiện tại.
- Pipeline truyền sàn của mã vào engine. Pipeline hiện để trống nên mọi mã được tính theo biên độ và bước giá HOSE.
- Nguồn giá đáp ứng được khối lượng tải của nhóm cùng nhịp: khoảng 57 mã, 240 phiên mỗi mã, cho mỗi lần dựng. Các mã dựng trong cùng một lượt dùng chung dữ liệu trong bộ nhớ của lượt đó, không lưu lại.
- Engine được kiểm định trên UPCOM trước khi phát hành cho mã UPCOM.
- Danh sách mã phát hành được chốt. ADV20 từ 5 tỷ đồng là ngưỡng của mẫu kiểm định.
