# Dashboard bảng điện lấy trực tiếp từ AGR

Trang `/dashboard` của `apps/web` hiện 4 chỉ số (VN-INDEX, VN30, UPCOM, HNX-INDEX) và bảng điện toàn thị trường theo thiết kế `kwuangyong/QuanTik---Design`.

## Nguồn dữ liệu
- AGR (`trading.agr.vn`), được phép dùng cho sản phẩm QuanTik.
- Ảnh chụp ban đầu: route `GET /api/market/agr` của web gọi `datafeed/instruments` và `datafeed/indexsnaps`, trả nguyên dữ liệu với `Cache-Control: no-store`.
- Cập nhật realtime: trình duyệt kết nối websocket AGR (`wss://trading.agr.vn/market/socket.io`), đăng ký các sàn HOSE, HNX, UPCOM và 4 chỉ số.

## Ràng buộc
- Không lưu dữ liệu giá ở bất kỳ đâu: không DB, không cache phía server, không snapshot.
- Không qua screening, analysis hay identity; không cần hợp đồng trong `packages/contracts` vì không có API giữa các service.
- Trang công khai, không dùng lượt.
- Danh sách theo dõi lưu ở trình duyệt (`localStorage`).
- Không hiển thị nhóm ngành và bảng dòng tiền theo ngành cho tới khi có nguồn phân ngành thật.

## Lý do
Giao diện production có Dashboard bảng điện; dữ liệu AGR là dữ liệu thật nên không còn lý do cắt như khi Dashboard chạy dữ liệu mẫu.
