# Thư viện chiến lược futures và năm cổng kiểm định

Phòng phái sinh có thư viện chiến lược trong phiên cho VN30F (`services/analysis/app/futures/strategies.py`) để người dùng Pro theo dõi, tìm hiểu và backtest. QuanTik là công cụ theo dõi: người dùng tự đặt lệnh tại công ty chứng khoán, hệ thống không đặt lệnh.

## Năm cổng để gắn nhãn đã kiểm định
1. t Newey-West ≥ 3 trên giai đoạn phát triển.
2. Deflated Sharpe ≥ 0,95 với số lần thử thật của toàn bộ nghiên cứu.
3. PBO (CSCV, 16 khối) < 0,2.
4. Sharpe ≥ 1,0 khi khớp trễ 5 phút và trượt 2 bước, vì người dùng theo dõi và tự đặt lệnh.
5. Ngoài mẫu: Sharpe > 0, t ≥ 1,5, không dưới 40% Sharpe giai đoạn phát triển.

## Trạng thái trong thư viện
- `reference`: quy tắc tham chiếu, edge ngoài mẫu có thật nhưng chưa qua đủ năm cổng (ORB15).
- `experimental`: tốt hơn tham chiếu trên giai đoạn phát triển, chưa chứng minh được tốt hơn ngoài mẫu. Hiển thị với nhãn "chưa kiểm định".
- Chiến lược bị loại không chạy trong thư viện; bài học của chúng nằm trong thẻ phương pháp.

## Quy tắc
- Mọi chiến lược trong thư viện phải tái lập đúng chuỗi lãi lỗ của nghiên cứu trên cùng dữ liệu, và chỉ dùng thông tin đã có tại thời điểm quyết định. Khi định nghĩa trong nghiên cứu dùng thông tin tương lai, thư viện dùng bản nhân quả.
- Số liệu kiểm định hiển thị là kết quả cố định của nghiên cứu, tách khỏi backtest tính lại theo yêu cầu.
- Quy tắc và tham số đóng băng; nhãn chỉ được xét lại khi có đủ dữ liệu ngoài mẫu mới.
- Nghiên cứu nguồn: `research/2026-12-futures-committee` và `research/2026-12-futures`. Không lưu dữ liệu giá trong repo.
