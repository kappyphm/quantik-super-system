# Tham chiếu giao diện hệ thống hiện tại

Chụp từ https://quantik.io.vn ngày 2026-12-01, desktop 1440x900 và mobile 390x844, toàn trang, chưa đăng nhập.
Mỗi màn hình có 2 file: <ten>-desktop.png và <ten>-mobile.png trong thư mục screens/.

| Màn hình | Route | Cần đăng nhập | Thành phần chính | Ghi chú tái xây dựng |
|---|---|---|---|---|
| Trang chủ | / | Không | Hero kiểm định cổ phiếu, cách hoạt động, báo cáo mẫu, bảng giá | ĐÓNG BĂNG: cấm thay đổi giao diện |
| Bảng giá | /plans | Không | Danh sách gói phân tích theo thời hạn và giới hạn yêu cầu/ngày | Chính sách giá giữ nguyên |
| Đăng nhập | /login | Không | Đăng nhập Google, mã demo | |
| Quét toàn sàn | /screener | Có (nội dung) | Hai bảng xếp hạng theo bản quét gần nhất | Chụp ở trạng thái chưa đăng nhập; cần tài khoản để chụp board đầy đủ |
| Phân tích Quant | /analysis | Có (chạy phân tích) | Form yêu cầu phân tích theo mã | Cần tài khoản để chụp báo cáo kết quả |
| Portfolio Intelligence | /portfolio | Có (dữ liệu cá nhân) | Lab danh mục, nguồn rủi ro | Cần tài khoản để chụp danh mục thật |
| Phòng phái sinh | /phai-sinh | Có + gói Pro | Bàn phái sinh | Chụp ở trạng thái chưa xác nhận phiên; cần tài khoản Pro |
| Dashboard | /dashboard | Không | Chỉ số VN-INDEX/VN30/UPCOM, bảng điện AGR | Dữ liệu mẫu + AGR thật theo audit |
| Biểu đồ | /charts | Không | Chọn mã, biểu đồ giá | Dữ liệu mẫu theo audit |
| Tài khoản | /account | Có | Quản lý tài khoản, mua gói | Chụp ở trạng thái cần đăng nhập |

## Màn hình cần tài khoản để chụp đầy đủ
- /screener (board kết quả), /analysis (báo cáo), /portfolio (danh mục thật), /phai-sinh (cần Pro), /account (trang quản lý sau đăng nhập).
