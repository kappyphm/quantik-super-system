# Nhãn tín hiệu hợp đồng tương lai theo mức kiểm định

Chiến lược futures chỉ được trình bày như tín hiệu đã kiểm định khi qua đủ năm cổng kiểm định của ADR 0018. Hiện chưa có chiến lược nào đạt.

- Phá biên mở cửa 15 phút (ORB15) trên nến 5 phút của hợp đồng tháng gần nhất VN30F là quy tắc tham chiếu (`reference`): edge ngoài mẫu có thật nhưng chưa đạt Deflated Sharpe. Giao diện hiển thị trạng thái trong phiên kèm số liệu kiểm định và sức khoẻ edge, không gọi là tín hiệu đã kiểm định.
- Mỗi chiến lược có giám sát edge: kỳ vọng và t Newey-West trên 250 phiên gần nhất. Khi t < 1 và kỳ vọng < 0,3 điểm/lệnh, trạng thái là tạm dừng.
- Xu hướng ngày (`signals.py`) chưa vượt mua và giữ trong kiểm định nên chỉ là bối cảnh thị trường chưa kiểm định.
- VN100F chưa đủ lịch sử để nghiên cứu; chỉ có thông tin, không có chiến lược trong phiên.
