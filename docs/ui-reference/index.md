# Tham chiếu giao diện hệ thống hiện tại

Ảnh chụp desktop 1440x900 toàn trang từ production https://quantik.io.vn, chỉ gồm màn hình người dùng cuối. Không gồm trang quản trị.

| Màn hình | Route | Cần đăng nhập | Thành phần chính | Ghi chú tái xây dựng |
|---|---|---|---|---|
| Trang chủ | / | Không | Hero, canvas mô hình, báo cáo mẫu, bảng giá rút gọn | ĐÓNG BĂNG, cấm thay đổi |
| Đăng nhập | /login | Không | Form đăng nhập, Google | |
| Bảng giá | /plans | Không | Các gói, quota, nút mua | Chính sách giá giữ nguyên |
| Quét lọc | /screener | Có (board) | Bảng kết quả phiên, bộ lọc cột | Chụp trạng thái chưa đăng nhập |
| Phân tích | /analysis | Có | Form chọn mã, báo cáo quant | Chụp trạng thái chưa đăng nhập |
| Danh mục | /portfolio | Có | Danh mục, mô phỏng | Chụp trạng thái chưa đăng nhập |
| Phái sinh | /phai-sinh | Có (Pro) | Bàn phái sinh | Chụp trạng thái chưa đăng nhập |
| Tổng quan | /dashboard | Không rõ | Thẻ tổng quan | Dữ liệu mẫu ở bản cũ |
| Biểu đồ | /charts | Không rõ | Biểu đồ giá | Dữ liệu mẫu ở bản cũ |
| Tài khoản | /account | Có | Thông tin gói, quota | Chụp trạng thái chưa đăng nhập |
| Đơn hàng | /account/orders | Có | Danh sách đơn | Chụp trạng thái chưa đăng nhập |
| Thanh toán | /account/payments | Có | Lịch sử thanh toán | Chụp trạng thái chưa đăng nhập |
| Chi tiết đơn | /orders/[id] | Có | Chi tiết 1 đơn | Chụp với id mẫu, trạng thái chưa đăng nhập |

Màn hình cần tài khoản để chụp đầy đủ: screener, analysis, portfolio, phai-sinh, account, account/orders, account/payments, orders/[id].
