# Trang chủ theo repo thiết kế QuanTik---Design

Trang chủ (`/`) dùng thiết kế của repo `kwuangyong/QuanTik---Design`: `frontend/src/components/home/*`, `content/home-models.ts`, `content/pro-perks.ts`, `components/pro-perks.tsx`, `lib/analytics.ts`, `lib/tailwind.ts`, `lib/ui-classes.ts`. Code nằm ở `apps/web/src/components/home`, `apps/web/src/content`, `apps/web/src/lib/design`.

## Điều chỉnh khi đưa vào
- Giá và hạn mức gói lấy từ `GET /plans` của identity. Không hiển thị giá gạch ngang hay phần trăm giảm ghi cứng ở frontend.
- Liên kết tới trang không có trong app (`/dashboard`) trỏ sang `/screener`.
- Ô nhập mã dẫn tới `/analysis?symbol=...`; trang phân tích chỉ đọc báo cáo đã lưu, không tự dùng lượt.
- Token màu của trang chủ khai báo trong `@theme` của `apps/web/src/app/globals.css`.

## Phạm vi đóng băng
Quy tắc "Trang chủ: đóng băng" trong AGENTS.md áp dụng cho giao diện này: sau khi đưa vào, trang chủ lại đóng băng theo bản thiết kế trên.

## Lý do
Chủ sản phẩm yêu cầu thay trang chủ production cũ bằng trang chủ của repo thiết kế.
