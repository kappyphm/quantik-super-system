# Mua tiếp thì nối sau kỳ đang có

Kỳ mua mới của gói trả phí bắt đầu khi mọi kỳ trả phí tài khoản đang có kết thúc, nên khách không mất ngày còn lại. Đây là điều trang gói và trang chủ đã nêu.

## Quy tắc (identity)
- `valid_from` của kỳ mới bằng thời điểm muộn hơn giữa bây giờ và ngày hết của kỳ trả phí muộn nhất. Kỳ dùng thử (ADR 0025) là gói trả phí nên cũng được nối.
- Gói giá 0 không đẩy lùi kỳ trả phí. Khi một kỳ miễn phí và một kỳ trả phí cùng hiệu lực, gói trả phí được dùng.
- Kỳ chưa tới `valid_from` không cho quyền gì.
- Cấp gói khoá dòng tài khoản rồi đọc lại trạng thái đơn, nên hai thanh toán đến cùng lúc vẫn nối nhau và một đơn chỉ được cấp một lần. Webhook PayOS và đối soát tay dùng chung một hàm.
- `subscription.valid_until` trong `GET /api/v1/me` là ngày hết quyền của cả chuỗi kỳ đã mua. Tên và kiểu trường không đổi.

## Ngoài phạm vi
- Đổi giá, hạn mức, nâng hoặc hạ gói, hoàn tiền.
- Bù ngày cho các kỳ đã cấp trước khi có quy tắc này: do chủ sản phẩm quyết định.
