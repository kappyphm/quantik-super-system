# Làm mới chiến lược trong phiên không trừ quota

`GET /api/v1/futures/{underlying}/intraday` trả trạng thái thư viện chiến lược trong phiên VN30F cho tài khoản gói Pro và không trừ quota. Đây là ngoại lệ của ADR 0003, chỉ áp dụng cho endpoint này.

- Người dùng theo dõi chiến lược trong giờ giao dịch cần trạng thái mới sau mỗi nến 5 phút; trừ quota mỗi lần làm mới khiến việc theo dõi không dùng được.
- Kết quả không phụ thuộc người gọi nên dùng chung cho mọi người dùng, giữ trong bộ nhớ `QUANTIK_FUTURES_INTRADAY_CACHE_TTL_SECONDS` (mặc định 60 giây) theo underlying và ngày giao dịch, có single-flight. Số lần gọi nguồn dữ liệu không tăng theo số người dùng.
- Vẫn bắt buộc gói Pro qua identity. Lần tải tóm tắt đầy đủ `GET /api/v1/futures/{underlying}` vẫn trừ quota như ADR 0003.
