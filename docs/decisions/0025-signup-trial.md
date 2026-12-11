# Dùng thử gói cho tài khoản Google

Tài khoản Google, mới hay cũ, đăng nhập hoặc làm mới phiên trong khoảng ngày cấu hình nhận một kỳ gói dùng thử, mỗi tài khoản một lần.

## Cấu hình (identity)
Mặc định trong `services/identity/app/config.py`: tài khoản vào app ngày 2026-12-11 đến 2026-12-12 nhận gói `pro` trong 7 ngày thứ 2–6. Biến môi trường trong `infra/.env` ghi đè mặc định.

| Biến | Ý nghĩa |
|---|---|
| `QUANTIK_SIGNUP_TRIAL_FROM`, `QUANTIK_SIGNUP_TRIAL_UNTIL` | Ngày nhận theo giờ Việt Nam, `YYYY-MM-DD`, tính cả hai đầu. Đặt giá trị rỗng là tắt. |
| `QUANTIK_SIGNUP_TRIAL_PLAN` | Mã gói dùng thử, mặc định `pro`. |
| `QUANTIK_SIGNUP_TRIAL_WEEKDAYS` | Số ngày thứ 2–6, mặc định 7. |

## Quy tắc
- Chỉ tài khoản Google; không áp dụng tài khoản demo.
- Thời hạn tính từ lúc nhận, đếm theo ngày thứ 2–6 giờ Việt Nam, hết hạn lúc 0h ngày sau ngày thứ N. Đăng ký thứ 7, chủ nhật thì đếm từ thứ 2.
- Nhận khi đăng nhập Google hoặc khi phiên được làm mới trong khoảng ngày. Web làm mới phiên khi access token hết hạn (khoảng 1 giờ), nên người đang dùng app nhận trong vòng khoảng 1 giờ. Tài khoản không vào app trong khoảng ngày thì không nhận.
- Bỏ qua nếu tài khoản đang có gói còn hạn hoặc đã từng nhận dùng thử (`usage_ledger` có `ref_type = signup_trial`).
- Không tạo đơn hàng, không tính tiền; gói, giá và hạn mức đang bán không đổi.
