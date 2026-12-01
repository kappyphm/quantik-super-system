# Quyết định dọn dẹp từ prototype

Bỏ hẳn: 5 component chết (industry-watchlist, quant-model-visual, quant-plots, quant-simple-report, sample-chart), glossary legacy, tools/preview xuất bản tĩnh, mock 2 tầng (backend/mock + mock-data), test kiểm tra dữ liệu mẫu.
Gộp: nhóm trình bày báo cáo quant về 1 bộ component, 1 helper định dạng số, 1 helper polling, 1 khung admin.
Viết lại theo miền: engines.py và screening_legacy.py của prototype không mang theo nguyên khối; tách theo miền khi rebuild.
Đóng băng: trang chủ (5 file home + ui-classes + site.ts) giữ nguyên giao diện.
Giữ nguyên: logic gói/giá/quota/user. Thanh toán đổi SePay/VietQR sang PayOS, giữ mô hình đơn + cấp gói.
