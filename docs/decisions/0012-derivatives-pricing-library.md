# Thư viện định giá phái sinh trong engine phân tích

Trạng thái: đề xuất, chờ Khánh/Long duyệt. Liên quan 0008: phái sinh vẫn ngoài bản đầu về giao diện và API; thư viện này chỉ là lõi tính toán.

- Vị trí: `services/analysis/src/quantik_analysis/derivatives`, không có endpoint hay hợp đồng API.
- Phạm vi: giá lý thuyết hợp đồng tương lai chỉ số theo cost-of-carry với cổ tức rời rạc, basis và carry ngầm định; quyền chọn vanilla (BSM, Black-76, Merton jump) kèm Greeks và volatility ngầm định; chứng quyền có bảo đảm thanh toán theo bình quân 5 phiên; chiến lược phá vỡ biên độ mở cửa cho VN30F kèm thống kê kiểm định.
- Luật thị trường (hệ số nhân, ký quỹ, giá thanh toán cuối cùng, trần/sàn chứng quyền) là cấu hình, chưa xác minh từ văn bản gốc; lãi suất và cổ tức là đầu vào.
