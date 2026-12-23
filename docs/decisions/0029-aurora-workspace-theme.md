# Giao diện workspace dùng nền loang chuyển động của Phòng phái sinh

Mọi màn hình trừ trang chủ dùng chung một ngôn ngữ hình ảnh với Phòng phái sinh: nền loang cam đất và teal trên nền gần đen, chuyển động liên tục đủ nhanh để thấy ngay, thẻ gradient, vệt màu chạy trên đầu khung, màu nhấn cam `#ffad75`. Chủ sản phẩm yêu cầu, và yêu cầu này thay cho quy tắc giữ giao diện sát production đối với các màn hình trong phạm vi.

## Cách tổ chức
- `apps/web/public/aurora.css` là nguồn duy nhất của nền loang (`.aurora`), thẻ gradient (`.aurora-card`) và đầu khung (`.aurora-strip`). `globals.css` import file này, các trang của bàn phái sinh link trực tiếp, nên hai bên luôn giống nhau.
- `components/aurora.tsx` gắn nền vào `AppShell` và trang đăng nhập, neo chuyển động vào dòng thời gian của tài liệu để không chạy lại từ đầu khi chuyển trang.
- Token màu của workspace nằm trong `.terminal` ở `apps/web/src/app/globals.css`.

## Ràng buộc
- Chỉ chuyển động bằng `transform`, không dùng `filter` hay `backdrop-filter`.
- `prefers-reduced-motion: reduce` tắt chuyển động, giữ nguyên màu.
- Bảng, biểu đồ và biểu mẫu nằm trên panel nền đặc. Chữ đặt trực tiếp trên nền loang đạt tương phản tối thiểu 4,5:1 ở mọi thời điểm của chuyển động.
- Chế độ sáng dùng bản nhạt của cùng nền loang.

## Trang chủ
Trang chủ đóng băng theo ADR 0022 và không dùng các style này.
