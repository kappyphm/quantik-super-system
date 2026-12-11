# Từ điển chữ hiển thị của web tách theo khu vực

Chữ hiển thị của `apps/web` nằm trong `apps/web/src/lib/dictionary/`, mỗi khu vực một file:

| File | Khu vực |
|---|---|
| `common.ts` | Khung chung và chữ dùng ở nhiều trang |
| `account.ts` | Tài khoản, đăng nhập, đơn hàng |
| `analysis.ts` | Phân tích Quant |
| `plans.ts` | Gói dịch vụ |
| `portfolio.ts` | Danh mục |
| `screener.ts` | Quét toàn sàn |

`index.ts` gộp các file thành `DICTIONARY` và kiểu `DictionaryKey`. Code gọi chữ qua `t("key")` của `@/lib/i18n`.

## Quy tắc
- Chữ chỉ dùng ở một khu vực thì khai báo trong file của khu vực đó; chữ dùng ở nhiều khu vực thì khai báo trong `common.ts`.
- Mỗi key chỉ khai báo một lần. Trùng key giữa hai file làm `tsc` báo lỗi ở `index.ts` và `pnpm check:i18n` báo lỗi.
- Thêm khu vực mới: tạo file, thêm vào `index.ts` ở phần import, kiểu key, kiểm tra trùng và `DICTIONARY`.
- Mỗi chữ có bản `vi` và `en`, kiểm tra bằng `pnpm check:i18n`.

## Lý do
PR ở các trang khác nhau không sửa chung một file, nên không conflict ở từ điển khi chạy song song.
