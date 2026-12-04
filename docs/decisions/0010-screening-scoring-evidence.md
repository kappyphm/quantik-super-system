# Chấm điểm quét lọc dựa trên bằng chứng kiểm định

Trạng thái: đề xuất, chờ Khánh/Long duyệt.

Engine quét lọc tách hai lớp:
- Lớp mô tả: 21 tiêu chí tristate (MẠNH/TÍCH LŨY/PHÂN PHỐI) mô tả trạng thái giá–khối lượng, không trình bày như dự báo.
- Lớp xếp hạng: composite factor so chéo toàn sàn, chỉ dùng factor có bằng chứng ngoài mẫu trong nghiên cứu nội bộ 2016–2026 (biến động riêng, Amihud, MAX5, tần suất khoá trần mang dấu âm; độ gần đỉnh 52 tuần mang dấu dương). Momentum, khoảng cách MA, CMF, đảo chiều ngắn hạn không dùng để xếp hạng vì không qua kiểm định ngoài mẫu.

Mọi danh sách hiển thị cho khách gắn tier VERIFIED / EXPERIMENTAL / DESCRIPTIVE theo cổng kiểm định (Newey-West t, rank IC, Deflated Sharpe, PBO). Kiểm định chạy ngoài production; dữ liệu giá dùng cho kiểm định không lưu trong hệ thống production.
