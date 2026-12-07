# Đặc tả phòng phái sinh VN30F

## Người dùng và quyền
- Chỉ tài khoản QuanTik Pro còn hiệu lực. Futures service hỏi identity service mỗi yêu cầu (có cache ngắn theo token).
- Hạn mức backtest theo chính sách quota hiện tại của identity service.

## Dữ liệu
- Nguồn: nến OHLCV 5 phút và 1 ngày của hợp đồng VN30F cụ thể và chỉ số VN30, lấy trực tiếp khi cần. Không lưu giá vào DB.
- Múi giờ ICT (UTC+7). Phiên liên tục 09:00–11:30, 13:00–14:30; ATC 14:30–14:45.
- Hợp đồng gần (F1M) đổi sang hợp đồng kế tiếp vào phiên đầu tiên sau ngày đáo hạn (thứ Năm tuần thứ ba của tháng).

## Chiến lược phát hành tín hiệu: ORB 15 phút
- Biên mở cửa: cao nhất và thấp nhất của các nến 5 phút 09:00, 09:05, 09:10 (dùng high/low).
- Vào lệnh: nến 5 phút đầu tiên đóng trên cạnh trên thì Long, dưới cạnh dưới thì Short; khớp ở giá mở nến kế tiếp.
- Thoát: nến đóng quay qua cạnh đối diện của biên, khớp ở giá mở nến kế tiếp; nếu không thì đóng ở giá đóng nến 14:25.
- Một lệnh mỗi phiên, không vào lại, không vào sau 14:15, không giữ qua ATC.
- Chi phí mặc định mỗi hợp đồng: phí 5.700 VND mỗi chiều, trượt 1 bước giá (0,1 điểm) mỗi chiều. Hệ số nhân 100.000 VND/điểm.

## Giám sát edge và tạm dừng
- Mỗi phiên tính lại trên P&L lệnh ORB 250 phiên gần nhất: kỳ vọng (điểm/lệnh) và t-stat Newey-West (lag 5).
- Trạng thái `paused` khi t < 1 và kỳ vọng < 0,3 điểm/lệnh; khi tạm dừng không phát tín hiệu mới, giao diện hiển thị lý do.
- Trạng thái `active` trở lại khi cả hai điều kiện không còn thoả.

## Quản trị rủi ro hiển thị cho người dùng
- Ký quỹ tham chiếu 20% giá trị hợp đồng; khuyến nghị vốn tối thiểu 2,5–3 lần ký quỹ mỗi hợp đồng.
- Cảnh báo phiên chạm biên độ ±7%: dừng lỗ theo giá đóng không bảo vệ được.

## Mô hình thông tin (không phải tín hiệu)
- Basis F − VN30 và số ngày tới đáo hạn. Không có hướng Long/Short.

## Backtest
- Người dùng chọn khoảng thời gian, mức trượt (0–3 bước), số hợp đồng. Kết quả gồm danh sách lệnh, đường vốn, Sharpe, t Newey-West, tỉ lệ thắng, drawdown, P&L theo năm.
- Kết quả lưu theo run_id; dữ liệu giá dùng để tính xoá sau khi xong.

## Kiểm thử chấp nhận
- Engine ORB tái lập đúng danh sách lệnh tham chiếu của nghiên cứu (`trades_ORB15_opp_slip1.csv`) trên cùng dữ liệu: khớp ngày, chiều, giá vào, giá ra.
