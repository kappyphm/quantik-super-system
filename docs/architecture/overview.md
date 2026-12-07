# Kiến trúc tổng quan

## Hai hệ tách biệt
- Screening service: lịch chạy định kỳ, kho dữ liệu riêng, công bố board theo run_id.
- Analysis service: on-demand theo mã, không phụ thuộc snapshot của screening, cache ngắn hạn, single-flight theo mã, báo cáo lưu bền, dữ liệu trung gian không giữ.
- Futures service: phòng phái sinh VN30F cho gói Pro, tín hiệu tính ở backend, không lưu giá, DB riêng.
- Web app gọi API riêng của từng service; không trộn dữ liệu 2 hệ ở client.

## Ranh giới
- Không dùng chung DB/bảng giữa 2 service.
- Hợp đồng API nằm ở packages/contracts; đổi hợp đồng phải qua PR riêng được duyệt trước khi code.
- Logic chấm điểm/diễn giải chỉ ở backend; FE chỉ trình bày.
- Định dạng số, polling, API client: 1 helper chung mỗi loại.

## Identity service
- services/identity: tài khoản, gói đăng ký, quota, thanh toán PayOS. DB riêng.
- Screening và Analysis không tự quản lý user/gói; kiểm tra quyền dùng qua API của identity service.
- Chính sách gói, giá, quota giữ nguyên như production hiện tại.
