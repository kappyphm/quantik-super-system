# Phòng phái sinh trên web là trang độc lập, chỉ cho gói Pro

Phòng phái sinh (giao diện từ bản thiết kế QuanTik) nằm trong apps/web: tệp tĩnh ở `apps/web/private/derivatives`, phục vụ qua route handler `/phai-sinh/desk/[[...asset]]`.

- Trang mở bằng điều hướng toàn trang, không nhúng iframe, vì gateway trả `X-Frame-Options: DENY` cho mọi phản hồi.
- `/phai-sinh` kiểm tra gói qua identity `GET /api/v1/me`. Với gói Pro, trang ghi cookie `quantik_desk` (access token, `Path=/phai-sinh/desk`, `SameSite=Strict`, hết hạn cùng token) rồi chuyển sang bàn. Route handler đọc cookie, hỏi lại identity (`IDENTITY_INTERNAL_URL`, mặc định `http://identity:8000`) và chỉ trả tệp cho gói Pro; gói khác nhận 403 kèm liên kết tới trang gói.
- Tệp tĩnh được tham chiếu bằng `new URL(..., import.meta.url)` để bản build mang theo trong `.next`, vì image production chỉ chép `.next`. Tệp CSS lưu đuôi `.css.txt` để bundler chép nguyên tệp thay vì biên dịch.
- Tab Hợp đồng tương lai gọi `GET /api/analysis/api/v1/futures/{VN30|VN100}` bằng token trong trình duyệt (mỗi lần mở bàn trừ 2 quota analysis). Khi có dữ liệu thật, bàn chỉ hiện hợp đồng thật; khi chưa có dữ liệu thật, bàn không hiện giá, biểu đồ hay kết quả mô hình nào mà báo chưa có dữ liệu, kèm nút Thử lại và Nạp CSV. Thử lại chỉ tải chỉ số còn thiếu. Phiên mẫu chỉ dùng để tạo tệp CSV mẫu.
- Mã lỗi kỹ thuật ghi ra console, không hiện trên màn hình.
