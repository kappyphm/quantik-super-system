# Phân tích hợp đồng tương lai chỉ số VN30 và VN100 thuộc Analysis

Phân tích hợp đồng tương lai chỉ số VN30 và VN100 niêm yết trên HNX thuộc phạm vi hệ thống và nằm trong services/analysis (`app/futures`). Phần này gồm: lịch đáo hạn, fair value và basis, cấu trúc kỳ hạn, tín hiệu xu hướng, khối lượng vị thế theo rủi ro và ký quỹ, backtest có chi phí.

Phần này theo nguyên tắc của Analysis: tính toán thuần trên dữ liệu được nạp cho một yêu cầu, dữ liệu giá chỉ nằm trong bộ nhớ (ADR 0002), không dùng chung dữ liệu hay tiền xử lý với screening. Thông số do cơ quan quản lý thay đổi theo thời gian (ký quỹ ban đầu, phí, thuế) là tham số đầu vào, không viết cứng.

Bàn phái sinh tĩnh trên giao diện giữ trạng thái Pro-gated cho đến khi có API phân tích hợp đồng tương lai theo hợp đồng trong packages/contracts.
