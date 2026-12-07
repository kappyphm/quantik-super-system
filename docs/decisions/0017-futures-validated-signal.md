# Tín hiệu hợp đồng tương lai chỉ phát hành chiến lược đã kiểm định

Tín hiệu giao dịch hợp đồng tương lai gửi tới người dùng chỉ đến từ chiến lược đã qua kiểm định ngoài mẫu trên lịch sử thật, sau phí và trượt giá. Hiện chỉ có phá biên mở cửa 15 phút (ORB15) trên nến 5 phút của hợp đồng tháng gần nhất VN30F (`app/futures/orb.py`).

- Mỗi chiến lược có giám sát edge: kỳ vọng và t Newey-West trên 250 phiên gần nhất. Khi t < 1 và kỳ vọng < 0,3 điểm/lệnh, chiến lược chuyển sang tạm dừng và không phát tín hiệu mới.
- Tín hiệu xu hướng ngày (`signals.py`) chưa vượt mua và giữ trong kiểm định, nên chỉ hiển thị như thông tin tham khảo, không phải tín hiệu giao dịch.
- VN100F chưa đủ lịch sử để kiểm định; chỉ hiển thị thông tin, không có tín hiệu ORB.
