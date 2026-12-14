# Lịch đáo hạn hợp đồng tương lai chỉ số

`GET /api/v1/futures/{underlying}/expiries` trả lịch bốn kỳ hạn đang niêm yết (F1M, F2M, F1Q, F2Q) của VN30F hoặc VN100F cho tài khoản gói Pro. Lịch tính từ quy tắc đáo hạn và danh sách ngày nghỉ, không dùng dữ liệu giá. Endpoint không trừ quota; đây là ngoại lệ của ADR 0003, chỉ áp dụng cho endpoint này.

- Lịch không phải phân tích theo yêu cầu: kết quả chỉ phụ thuộc thời điểm hỏi, không phụ thuộc người gọi hay nguồn giá. Gộp vào `GET /api/v1/futures/{underlying}` thì xem lịch phải tốn quota, và lịch mất theo mỗi lần nguồn giá lỗi.
- Vẫn bắt buộc gói Pro qua identity như các endpoint futures khác (ADR 0013).

## Quy tắc
- Ngày giao dịch cuối là thứ Năm thứ ba của tháng đáo hạn; nếu là ngày nghỉ thì lùi về ngày giao dịch liền trước. Ngày thanh toán là ngày giao dịch liền sau ngày giao dịch cuối. VN30F và VN100F dùng chung lịch.
- Bí danh kỳ hạn đổi theo ngày: trong ngày giao dịch cuối, hợp đồng đáo hạn vẫn là F1M; từ ngày giao dịch kế tiếp, F1M là hợp đồng tháng sau. Cách tính này khớp nhãn hợp đồng của chuỗi giá và `front_expiry` của tóm tắt futures.
- Mỗi kỳ hạn có trạng thái: `TRADING`; `LAST_TRADING_DAY` (ngày giao dịch cuối, trước 14:45 giờ Việt Nam); `CLOSED_PENDING_SETTLEMENT` (ngày giao dịch cuối, từ 14:45 giờ Việt Nam). Mốc 14:45 là giờ kết thúc phiên ATC của phái sinh, khai báo một chỗ trong mã.
- Số phiên còn lại tính cả phiên hôm nay khi hôm nay là ngày giao dịch và chưa tới 14:45.

## Nguồn ngày nghỉ
- Ngày nghỉ cố định (1/1, 30/4, 1/5, 2/9) và cuối tuần có sẵn trong mã.
- Ngày nghỉ khác (Tết, Giỗ Tổ, nghỉ bù) nằm trong `services/analysis/app/futures/market_holidays.json`, ghi theo từng năm: `confirmed`, `source`, `days`. `confirmed` chỉ là `true` khi danh sách đã đối chiếu thông báo lịch nghỉ chính thức của HNX hoặc HOSE, và `source` ghi số hiệu thông báo đó. Mỗi ngày trong file phải có nguồn: khai thừa một ngày giao dịch thật làm sai nhãn hợp đồng của chuỗi giá.
- Ngày trong `QUANTIK_MARKET_HOLIDAYS` được cộng thêm vào file, dùng cho ngày nghỉ đột xuất. Ngày đến từ biến này không làm năm thành `confirmed`.
- Mỗi kỳ hạn trả `holidays_confirmed`: năm của ngày giao dịch cuối và năm của ngày thanh toán đều `confirmed`. `calendar_status` là `UNCONFIRMED` khi có kỳ hạn chưa xác nhận, ngược lại `CONFIRMED`. Giao diện hiển thị trạng thái này cùng ngày đáo hạn.
- File được cập nhật khi sở công bố lịch nghỉ năm sau, qua PR có test.

## Ngoài phạm vi
Giá các kỳ hạn xa, đường cong kỳ hạn và chi phí roll cần nguồn giá F2M, F1Q, F2Q và là quyết định riêng. Mã giao dịch HNX của từng kỳ hạn chưa trả về cho tới khi quy tắc mã được xác nhận từ HNX.
