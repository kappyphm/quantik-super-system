# Báo cáo định lượng tuần cho từng cổ phiếu

Trạng thái: đề xuất, chờ Khánh hoặc Long duyệt.

Analysis phát hành báo cáo định lượng tuần cho từng cổ phiếu, khổ 16:9, chốt ở phiên cuối tuần. Nội dung chỉ gồm kết quả của engine phân tích; không có nhận định vĩ mô, ngành hay định giá cơ bản. Bản mẫu nằm ở `research/2026-12-weekly-quant-report/`.

## Nhịp phát hành
- Mỗi tuần một kỳ. Giữa hai tuần liền nhau, trung vị mức đổi điểm là 4,7 và 41% số lần đổi xếp hạng, nên mỗi kỳ có nội dung mới.
- Mức đổi dưới 5 điểm được ghi là chưa đáng kể. Khuyến nghị đổi ở 27% số tuần trong khi tầm dự báo là 10 phiên, nên báo cáo trình bày trạng thái và không trình bày việc đổi nhãn như một tín hiệu.
- Mỗi kỳ công khai kết quả các dải dự báo cũ đã đủ 10 phiên.

## Nội dung
- Mười một trang: bìa, tóm tắt, thay đổi trong tuần, sức mạnh tương đối, biến động, thanh khoản, dự báo 10 phiên, kiểm chứng dự báo, kịch bản, mức giá, phương pháp và giới hạn.
- Chữ sinh bằng luật cố định từ số liệu, không dùng mô hình ngôn ngữ. Cùng dữ liệu đầu vào cho ra cùng báo cáo.
- Xác suất tăng giá không xuất hiện vì chưa được hiệu chỉnh. Trang phương pháp nêu IC từng thành phần và giới hạn kiểm định.
- PDF chỉ được xuất khi qua bước soát chữ tự động.

## Dữ liệu
- Giá lấy trực tiếp từ nguồn chính thức cho mỗi lần dựng và xoá khi dựng xong.
- Biểu đồ giá thể hiện bằng lợi suất. Báo cáo chỉ nêu bằng đồng giá đóng cửa kỳ báo cáo và các mức giá.
- Kịch bản tuần tới dùng các khối 5 phiên có thật, không dùng đường giá đi đều vì đường đó hạ biến động và làm điểm tăng sai.

## Điều kiện trước khi làm trong service
- Hợp đồng API cho báo cáo tuần được duyệt qua PR riêng.
- Xác định báo cáo tuần thuộc gói nào và có trừ quota hay không, trong khuôn khổ chính sách dịch vụ hiện tại.
- Engine được kiểm định trên UPCOM trước khi phát hành cho mã UPCOM.
- Danh sách mã phát hành được chốt. ADV20 từ 5 tỷ đồng là ngưỡng của mẫu kiểm định.
